# -*- coding: utf-8 -*-
"""Post-hoc, exploratory format-prefix invariance check (2026-12-27).

Same 2000 TNEWS sample, same labels, same splits and same threshold protocol as
v3_chinese_validation_20261226, but text is prefixed with "新闻标题：" (does not
change truth-conditional content). One local BGE-small-zh-v1.5, CPU.

This is ONLY a format-prefix sensitivity check, not a paraphrase experiment and
not a provider/LLM judge test. Not pre-registered. No old result files modified.
"""
from __future__ import annotations
import csv, hashlib, importlib.util, json, os, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]                    # .../isomorphism_collapse
WS = REPO.parent
DATA_DIR = Path(os.environ.get("TNEWS_DATA_DIR", str(REPO / "v3_external_validations_20261226/v3_chinese_validation_20261226/data")))
CACHE = Path(os.environ.get("BGE_CACHE_DIR", str(REPO / "v3_external_validations_20261226/v3_chinese_validation_20261226/hf_cache")))
OUT = HERE / "results"; OUT.mkdir(exist_ok=True)
if (WS / ".v3deps").exists(): sys.path.insert(0, str(WS / ".v3deps"))
from sklearn.model_selection import train_test_split

PREFIX = "新闻标题："
SEEDS = list(range(20)) + [42]
TOPICS = ["World","Sports","Business","Sci/Tech"]
MODEL_SNAP = CACHE / "models--BAAI--bge-small-zh-v1.5/snapshots/7999e1d3359715c523056ef9478215996d62a620"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def safe(x): return None if x is None else float(x)

def main():
    from sentence_transformers import SentenceTransformer
    # original v3 real validation helper
    spec = importlib.util.spec_from_file_location("v3_real_validation", REPO / "v3_real_validation.py")
    v3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v3)
    rows=list(csv.DictReader((DATA_DIR/"tnews_zh_2000.csv").open(encoding="utf-8-sig")))
    texts=[r["sentence"] for r in rows]; labels=np.array([int(r["topic_id"]) for r in rows],dtype=int)
    n=len(texts); print("loaded",n,"model snapshot exists",MODEL_SNAP.exists(),flush=True)
    E0=np.load(DATA_DIR/"tnews_zh_2000_bge_small_zh.npy")
    print("baseline embedding",E0.shape,"norms",float(np.linalg.norm(E0,axis=1).mean()),flush=True)
    t0=time.time()
    model=SentenceTransformer(str(MODEL_SNAP),device="cpu")
    E1=np.asarray(model.encode([PREFIX+t for t in texts],batch_size=64,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False),dtype=np.float64)
    print("prefix embedded",E1.shape,"seconds",round(time.time()-t0,1),flush=True)
    np.save(OUT/"tnews_zh_2000_prefix_embedded.npy",E1.astype(np.float32))
    outrows=[]; details=[]
    for seed in SEEDS:
        tr,te=train_test_split(np.arange(n),test_size=.30,stratify=labels,random_state=seed)
        rec={}
        for name,E in [("baseline",E0),("prefix",E1)]:
            str_,ytr=v3.pair_arrays(E,labels,tr); ste,yte=v3.pair_arrays(E,labels,te)
            try: th,_=v3.calibrate_threshold(str_,ytr,target_precision=.80,min_hits=50)
            except RuntimeError as e: rec[name]={"seed":seed,"error":str(e)}; continue
            m=v3.evaluate_at(ste,yte,th)
            iu=np.triu_indices(len(te),1); li,lj=labels[te][iu[0]],labels[te][iu[1]]; acc=ste>=th
            rr={}
            for ci,tn in enumerate(TOPICS):
                base=(li==ci)&(lj==ci); nbase=int(base.sum()); rr[tn]=float((acc&base).sum()/nbase) if nbase else None
            worst=min(TOPICS,key=lambda t: rr[t] if rr[t] is not None else 9)
            rec[name]={"seed":seed,"threshold":float(th),"accepted":int(m["predictions"]),"precision":safe(m["precision"]),"false_accept_conditional":safe(m["false_accept_conditional"]),"recall_coverage":safe(m["recall_coverage"]),"worst_topic":worst,"worst_topic_recall":safe(rr[worst]),**{f"recall_{t}":safe(rr[t]) for t in TOPICS}}
        if "error" in rec["baseline"] or "error" in rec["prefix"]: details.append({"seed":seed,"error":True,"base":rec["baseline"],"prefix":rec["prefix"]}); continue
        d={"seed":seed}
        for k in ["threshold","accepted","precision","false_accept_conditional","recall_coverage","worst_topic_recall"]:
            b,p=rec["baseline"][k],rec["prefix"][k]
            d[k+"_baseline"]=b; d[k+"_prefix"]=p; d[k+"_delta"]=(p-b if b is not None and p is not None else None)
        d["worst_topic_baseline"]=rec["baseline"]["worst_topic"]; d["worst_topic_prefix"]=rec["prefix"]["worst_topic"]
        outrows.append(d); details.append({"seed":seed,"baseline":rec["baseline"],"prefix":rec["prefix"]})
    with (OUT/"format_prefix_seed_metrics_20261227.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(outrows[0])); w.writeheader(); w.writerows(outrows)
    def s(col): 
        v=[r[col] for r in outrows if r[col] is not None]; return {"n":len(v),"mean":float(np.mean(v)),"median":float(np.median(v)),"min":float(np.min(v)),"max":float(np.max(v))}
    summary={"date":"2026-12-27","prefix":PREFIX,"n":n,"seeds":SEEDS,"n_seeds_with_both":len(outrows),"protocol":"same 70/30 stratified seed split; calibrate threshold target_precision=.80 min_hits=50 on train; evaluate test; same bge-small-zh-v1.5 snapshot","not":"only format prefix; not paraphrase; not pre-registered; not a new external validation","baseline_embedding_file":"TNEWS_DATA_DIR/tnews_zh_2000_bge_small_zh.npy (data not redistributed)","prefix_embedding_file":"results/tnews_zh_2000_prefix_embedded.npy",
      "hash":{"tnews_csv":sha(DATA_DIR/"tnews_zh_2000.csv"),"original_embedding":sha(DATA_DIR/"tnews_zh_2000_bge_small_zh.npy"),"prefix_script":sha(Path(__file__))},
      "means_baseline":{k:s(k+"_baseline") for k in ["threshold","accepted","precision","false_accept_conditional","recall_coverage","worst_topic_recall"]},
      "means_prefix":{k:s(k+"_prefix") for k in ["threshold","accepted","precision","false_accept_conditional","recall_coverage","worst_topic_recall"]},
      "delta_means":{k:float(np.mean([r[k+"_delta"] for r in outrows if r[k+"_delta"] is not None])) for k in ["threshold","accepted","precision","false_accept_conditional","recall_coverage","worst_topic_recall"]},
      "n_delta_positive":{k:int(sum((r[k+"_delta"]>0) for r in outrows if r[k+"_delta"] is not None)) for k in ["threshold","accepted","precision","false_accept_conditional","recall_coverage","worst_topic_recall"]},
      "n_worst_topic_changed":sum(r["worst_topic_baseline"]!=r["worst_topic_prefix"] for r in outrows),
      "topics":TOPICS}
    (OUT/"format_prefix_seed_details_20261227.json").write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"format_prefix_summary_20261227.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False)[:5000])
if __name__=="__main__": main()
