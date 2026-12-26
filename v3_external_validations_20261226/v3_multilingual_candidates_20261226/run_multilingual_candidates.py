#!/usr/bin/env python3
"""Fixed two-candidate multilingual control: multilingual-E5-small and BGE-M3.

Usage: python run_multilingual_candidates.py [e5small|bgem3]
If no arg, runs both in that fixed order. Pre-registration hash is verified first.
Writes only inside v3_multilingual_candidates_20261226/.
"""
from __future__ import annotations

import gc
import csv
import hashlib
import importlib.util
import json
import math
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE.parent
REPO = WS / "isomorphism_collapse"
ZH = WS / "v3_chinese_validation_20261226"
OUT = HERE / "results"
DATA = HERE / "data"
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)
if (WS / ".v3deps").exists():
    sys.path.insert(0, str(WS / ".v3deps"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import numpy as np
from sklearn.model_selection import train_test_split

TOPICS = ["World", "Sports", "Business", "Sci/Tech"]
SEEDS = list(range(20)) + [42]
EXPECTED_PREREG = "ab07a1f9e97e4bbfba902c647182131bc1a44c12fe6e388f59915ee388acdce2"
CACHE = ZH / "hf_cache"
CANDIDATES = {
    "e5small": {"id": "intfloat/multilingual-e5-small", "commit": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
                "prefix": "query: ", "license": "MIT"},
    "bgem3": {"id": "BAAI/bge-m3", "commit": "5617a9f61b028005a4858fdac845db406aefb181",
              "prefix": "", "license": "MIT"},
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def fmean(a):
    return float(np.mean(np.asarray(a, dtype=float)))


def write_rows(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


def main():
    pre = HERE / "preregistration_multilingual_candidates_20261226.md"
    got = sha256(pre)
    if got != EXPECTED_PREREG:
        raise SystemExit(f"preregistration hash mismatch: {got}")
    print("preregistration verified", got)

    which = sys.argv[1].lower() if len(sys.argv) > 1 else None
    if which is not None and which not in CANDIDATES:
        raise SystemExit("candidate must be e5small or bgem3")

    ag_rows = list(csv.DictReader((REPO / "data" / "real" / "agnews_2000.csv").open(encoding="utf-8-sig")))
    zh_rows = list(csv.DictReader((ZH / "data" / "tnews_zh_2000.csv").open(encoding="utf-8-sig")))
    D = {
        "AG": {"texts": [r["text"] for r in ag_rows],
               "labels": np.array([TOPICS.index(r["label_name"]) for r in ag_rows], dtype=int),
               "lengths": np.array([len(r["text"].split()) for r in ag_rows], dtype=float), "unit": "word_count"},
        "TNEWS": {"texts": [r["sentence"] for r in zh_rows],
                  "labels": np.array([int(r["topic_id"]) for r in zh_rows], dtype=int),
                  "lengths": np.array([len(r["sentence"]) for r in zh_rows], dtype=float), "unit": "char_count"},
    }
    if np.bincount(D["AG"]["labels"]).tolist() != [477, 338, 408, 777] or np.bincount(D["TNEWS"]["labels"]).tolist() != [500, 500, 500, 500]:
        raise SystemExit("unexpected labels")

    spec = importlib.util.spec_from_file_location("v3_real_ml_candidates", REPO / "v3_real_validation.py")
    v3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v3)
    N = 2000

    meta = {}
    for k, d in D.items():
        lbl = d["labels"]; lens = d["lengths"]; alliu = np.triu_indices(N, 1)
        av = (lens[alliu[0]] + lens[alliu[1]]) / 2.0
        q = [float(x) for x in np.quantile(av, [.25, .5, .75])]; edges = [-math.inf, *q, math.inf]
        w = {}
        for c, t in enumerate(TOPICS):
            mm = (lbl[alliu[0]] == c) & (lbl[alliu[1]] == c); avc = av[mm]
            w[t] = [float(np.mean((avc > edges[j]) & (avc <= edges[j + 1]))) for j in range(4)]
        meta[k] = {"q": q, "edges": edges, "weights": w}

    manifest_path = HERE / "data_manifest_multilingual_candidates_20261226.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"date": "2026-12-26", "prereg_sha256": got, "candidates": {}}

    from sentence_transformers import SentenceTransformer
    for cname, cspec in CANDIDATES.items():
        if which is not None and cname != which:
            continue
        print("\n=== CANDIDATE", cname, cspec["id"], "===", flush=True)
        t0 = time.time()
        emb = {}
        for dn in ["AG", "TNEWS"]:
            p = DATA / f"{dn.lower()}_2000_{cname}.npy"
            if p.exists() and p.stat().st_size > 0:
                emb[dn] = np.load(p).astype(np.float64)
                print("loaded", dn, emb[dn].shape, flush=True)
                continue
            texts = [cspec["prefix"] + t for t in D[dn]["texts"]]
            model = SentenceTransformer(cspec["id"], cache_folder=str(CACHE), device="cpu")
            arr = np.asarray(model.encode(texts, batch_size=64, normalize_embeddings=True,
                                          convert_to_numpy=True, show_progress_bar=False), dtype=np.float64)
            np.save(p, arr.astype(np.float32))
            emb[dn] = arr
            print("encoded", dn, arr.shape, "sec", round(time.time() - t0, 1), flush=True)
            del model
            gc.collect()

        # model snapshot & manifest
        snaproot = CACHE / ("models--" + cspec["id"].replace("/", "--")) / "snapshots" / cspec["commit"]
        weights = None
        for wf in ["model.safetensors", "pytorch_model.bin"]:
            wp = snaproot / wf
            if wp.exists():
                weights = wp; break
        embfiles = {dn: str(DATA / f"{dn.lower()}_2000_{cname}.npy") for dn in ["AG", "TNEWS"]}
        manifest["candidates"][cname] = {"id": cspec["id"], "commit": cspec["commit"], "license": cspec["license"],
            "prefix": cspec["prefix"], "weights_file": str(weights.relative_to(WS)) if weights else None,
            "weights_sha256": sha256(weights) if weights else None,
            "embedding_dim": int(emb["AG"].shape[1]),
            "embedding_files_sha256": {dn: sha256(DATA / f"{dn.lower()}_2000_{cname}.npy") for dn in ["AG", "TNEWS"]},
            "encoding_seconds": round(time.time() - t0, 1)}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        # eval both datasets
        all_seed = []; all_topic = []; all_len = []
        result = {"candidate": cname, "id": cspec["id"], "commit": cspec["commit"], "prefix": cspec["prefix"], "cells": {}}
        for dn in ["AG", "TNEWS"]:
            lbl = D[dn]["labels"]; lens = D[dn]["lengths"]; q = meta[dn]["q"]; edges = meta[dn]["edges"]; weights = meta[dn]["weights"]
            Earr = emb[dn]; rows = []; fails = []; lrows = []
            for seed in SEEDS:
                tr, te = train_test_split(np.arange(N), test_size=.30, stratify=lbl, random_state=seed)
                s_tr, y_tr = v3.pair_arrays(Earr, lbl, tr); s_te, y_te = v3.pair_arrays(Earr, lbl, te)
                try:
                    th, _ = v3.calibrate_threshold(s_tr, y_tr, target_precision=.80, min_hits=50)
                except RuntimeError as e:
                    best = None
                    for gt in np.linspace(.05, .90, 171):
                        gp = s_tr >= gt; tp0 = int((gp & y_tr).sum()); fp0 = int((gp & ~y_tr).sum())
                        if tp0 >= 50:
                            pr0 = tp0 / max(tp0 + fp0, 1)
                            if best is None or pr0 > best[0]: best = (float(pr0), float(gt))
                    fails.append({"seed": seed, "max_train_precision_tp50": best}); continue
                met = v3.evaluate_at(s_te, y_te, th)
                iu = np.triu_indices(len(te), 1); li, lj = lbl[te][iu[0]], lbl[te][iu[1]]
                same = li == lj; acc = s_te >= th; av = (lens[te][iu[0]] + lens[te][iu[1]]) / 2.0
                row = {"candidate": cname, "data": dn, "seed": seed, "threshold": float(th),
                       "accepted": met["predictions"], "tp": met["tp"], "fp": met["fp"], "fn": met["fn"], "tn": met["tn"],
                       "precision": met["precision"], "recall_coverage": met["recall_coverage"],
                       "false_accept_conditional": met["false_accept_conditional"]}
                rec = {}; recstd = {}
                for c, t in enumerate(TOPICS):
                    base = (li == c) & (lj == c); n = int(base.sum()); tp = int((acc & base).sum())
                    rec[t] = tp / n if n else None; row[f"recall_{t}"] = safe(rec[t])
                    qr = []
                    for j in range(4):
                        mm = base & (av > edges[j]) & (av <= edges[j + 1]); qn = int(mm.sum()); qtp = int((acc & mm).sum())
                        qr.append(qtp / qn if qn else None)
                    recstd[t] = sum(weights[t][j] * qr[j] for j in range(4)) if all(v is not None for v in qr) else None
                    row[f"std_recall_{t}"] = safe(recstd[t])
                worst = min(TOPICS, key=lambda x: rec[x]); row["worst_topic"] = worst; row["worst_topic_recall"] = safe(rec[worst])
                rows.append(row); all_seed.append(row)
                all_topic.append({"candidate": cname, "data": dn, "seed": seed,
                    **{f"recall_{t}": safe(rec[t]) for t in TOPICS}, **{f"std_recall_{t}": safe(recstd[t]) for t in TOPICS},
                    "worst_topic": worst})
                lr = {"candidate": cname, "data": dn, "seed": seed}
                for j in range(4):
                    sm = same & (av > edges[j]) & (av <= edges[j + 1]); cm = (~same) & (av > edges[j]) & (av <= edges[j + 1])
                    sn = int(sm.sum()); stp = int((acc & sm).sum()); cn = int(cm.sum()); cfp = int((acc & cm).sum())
                    lr[f"Q{j+1}_same_recall"] = safe(stp / sn if sn else None)
                    lr[f"Q{j+1}_cross_far"] = safe(cfp / cn if cn else None)
                lrows.append(lr); all_len.append(lr)
            if rows:
                def vals(key): return [float(r[key]) for r in rows]
                cell = {"n_calibrated": len(rows), "calibrated_seeds": [r["seed"] for r in rows],
                        "failed": fails,
                        "seed_metrics": {key: {"mean": fmean(vals(key)), "min": min(vals(key)), "max": max(vals(key)),
                                                 "median": statistics.median(vals(key))}
                                         for key in ["threshold", "precision", "recall_coverage", "false_accept_conditional", "accepted"]},
                        "n_precision_below_80": sum(r["precision"] < .80 for r in rows),
                        "topic_recall_raw_mean": {t: fmean([r[f"recall_{t}"] for r in rows]) for t in TOPICS},
                        "topic_recall_std_mean": {t: fmean([r[f"std_recall_{t}"] for r in rows]) for t in TOPICS},
                        "worst_topic_counts": dict(Counter(r["worst_topic"] for r in rows)),
                        "length_q_mean_recall": {f"Q{j+1}": fmean([r[f"Q{j+1}_same_recall"] for r in lrows]) for j in range(4)},
                        "length_q_far_mean": {f"Q{j+1}": fmean([r[f"Q{j+1}_cross_far"] for r in lrows]) for j in range(4)},
                        "length_quartile_cutoffs": q, "length_unit": D[dn]["unit"]}
            else:
                cell = {"n_calibrated": 0, "calibrated_seeds": [], "failed": fails,
                        "note": "0/21 seeds met training precision>=0.80 with TP>=50; no primary metrics computed (rule unchanged)."}
            result["cells"][dn] = cell
            print("RESULT", cname, dn, "ncal", cell["n_calibrated"], flush=True)
            if rows:
                print(" metrics", {k: {a: round(b, 5) for a, b in v.items()} for k, v in cell["seed_metrics"].items()}, flush=True)
                print(" worst", cell["worst_topic_counts"], "prec<80", cell["n_precision_below_80"], flush=True)
            else:
                mm = [v["max_train_precision_tp50"][0] for v in fails if v["max_train_precision_tp50"]]
                print(" failed maxprec", min(mm), max(mm), flush=True)

        result["common_calibrated_seeds"] = sorted(set(result["cells"]["AG"].get("calibrated_seeds", [])) &
                                                     set(result["cells"]["TNEWS"].get("calibrated_seeds", [])))
        (OUT / f"summary_{cname}_20261226.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        # write per-candidate csv immediately (keep earlier candidate if later fails)
        if all_seed:
            write_rows(OUT / f"seed_metrics_{cname}_20261226.csv", all_seed)
            write_rows(OUT / f"topic_recall_by_seed_{cname}_20261226.csv", all_topic)
            write_rows(OUT / f"length_by_seed_{cname}_20261226.csv", all_len)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", cname, "elapsed", round(time.time() - t0, 1), flush=True)
        del emb; gc.collect()

    print("DONE")


if __name__ == "__main__":
    main()
