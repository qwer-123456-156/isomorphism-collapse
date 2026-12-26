#!/usr/bin/env python3
"""Multilingual-embedder control for V3: same model on AG News and TNEWS.

Post-hoc control; pre-registration hash is checked before encoding.
Writes only inside v3_multilingual_control_20261226/.
"""
from __future__ import annotations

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
EXPECTED_PREREG = "f5412c87315af04bf60507b13488dcb912045780998880a10363febb54432491"
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_COMMIT = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
CACHE = ZH / "hf_cache"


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
    pre = HERE / "preregistration_multilingual_control_20261226.md"
    got = sha256(pre)
    if got != EXPECTED_PREREG:
        raise SystemExit(f"preregistration hash mismatch: {got}")
    print("preregistration verified", got)

    # data
    ag_rows = list(csv.DictReader((REPO / "data" / "real" / "agnews_2000.csv").open(encoding="utf-8-sig")))
    zh_rows = list(csv.DictReader((ZH / "data" / "tnews_zh_2000.csv").open(encoding="utf-8-sig")))
    D = {
        "AG": {"texts": [r["text"] for r in ag_rows],
               "labels": np.array([TOPICS.index(r["label_name"]) for r in ag_rows], dtype=int),
               "lengths": np.array([len(r["text"].split()) for r in ag_rows], dtype=float),
               "unit": "word_count"},
        "TNEWS": {"texts": [r["sentence"] for r in zh_rows],
                  "labels": np.array([int(r["topic_id"]) for r in zh_rows], dtype=int),
                  "lengths": np.array([len(r["sentence"]) for r in zh_rows], dtype=float),
                  "unit": "char_count"},
    }
    if np.bincount(D["AG"]["labels"]).tolist() != [477, 338, 408, 777] or np.bincount(D["TNEWS"]["labels"]).tolist() != [500, 500, 500, 500]:
        raise SystemExit("unexpected label counts")
    print("data loaded", [(k, len(v["texts"])) for k, v in D.items()])

    # encode both with the same multilingual model
    paths = {k: DATA / f"{k.lower()}_2000_paraphrase_multilingual.npy" for k in D}
    t0 = time.time()
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL_NAME, cache_folder=str(CACHE), device="cpu")
    emb = {}
    for k in ["AG", "TNEWS"]:
        if paths[k].exists():
            emb[k] = np.load(paths[k]).astype(np.float64)
            print("loaded existing", k, emb[k].shape)
        else:
            arr = np.asarray(model.encode(D[k]["texts"], batch_size=64, normalize_embeddings=True,
                                          convert_to_numpy=True, show_progress_bar=False), dtype=np.float64)
            np.save(paths[k], arr.astype(np.float32))
            emb[k] = arr
            print("encoded", k, arr.shape)
    enc_seconds = time.time() - t0
    for k, e in emb.items():
        nrm = np.linalg.norm(e, axis=1)
        print(k, "norm", float(nrm.min()), float(nrm.max()))

    snap = CACHE / "models--sentence-transformers--paraphrase-multilingual-MiniLM-L12-v2" / "snapshots" / MODEL_COMMIT
    manifest = {
        "date": "2026-12-26", "prereg_sha256": got, "model_name": MODEL_NAME,
        "model_commit": MODEL_COMMIT, "model_license": "Apache-2.0",
        "model_safetensors_sha256": sha256(snap / "model.safetensors"),
        "model_safetensors_bytes": (snap / "model.safetensors").stat().st_size,
        "embedding_dim": int(emb["AG"].shape[1]),
        "embedding_files_sha256": {k: sha256(p) for k, p in paths.items()},
        "data_files_sha256": {"AG": sha256(REPO / "data/real/agnews_2000.csv"),
                              "TNEWS": sha256(ZH / "data/tnews_zh_2000.csv")},
        "encoding_seconds": round(enc_seconds, 3),
        "vocab_note": "default SentenceTransformer encode; normalize_embeddings=True; no query/passage prompts; CPU; batch_size=64.",
    }
    (HERE / "data_manifest_multilingual_20261226.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    spec = importlib.util.spec_from_file_location("v3_real_ml", REPO / "v3_real_validation.py")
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
        meta[k] = {"q": q, "edges": edges, "weights": w, "unit": d["unit"]}

    summary = {"generated": "2026-12-26", "prereg_sha256": got, "model": {"name": MODEL_NAME, "commit": MODEL_COMMIT},
               "manifest": manifest, "cells": {}, "common_calibrated_seeds": []}
    all_seed = []; all_topic = []; all_len = []; okseeds = {}
    t1 = time.time()
    for k in ["AG", "TNEWS"]:
        lbl = D[k]["labels"]; lens = D[k]["lengths"]; q = meta[k]["q"]; edges = meta[k]["edges"]; weights = meta[k]["weights"]
        Earr = emb[k]; rows = []; fails = []; lrows = []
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
                fails.append({"seed": seed, "max_train_precision_tp50": best})
                continue
            met = v3.evaluate_at(s_te, y_te, th)
            iu = np.triu_indices(len(te), 1); li, lj = lbl[te][iu[0]], lbl[te][iu[1]]
            same = li == lj; acc = s_te >= th; av = (lens[te][iu[0]] + lens[te][iu[1]]) / 2.0
            row = {"data": k, "model": "multilingual-MiniLM", "seed": seed, "threshold": float(th),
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
            all_topic.append({"data": k, "seed": seed, **{f"recall_{t}": safe(rec[t]) for t in TOPICS},
                              **{f"std_recall_{t}": safe(recstd[t]) for t in TOPICS}, "worst_topic": worst})
            lr = {"data": k, "seed": seed}
            for j in range(4):
                sm = same & (av > edges[j]) & (av <= edges[j + 1]); cm = (~same) & (av > edges[j]) & (av <= edges[j + 1])
                sn = int(sm.sum()); stp = int((acc & sm).sum()); cn = int(cm.sum()); cfp = int((acc & cm).sum())
                lr[f"Q{j+1}_same_recall"] = safe(stp / sn if sn else None)
                lr[f"Q{j+1}_cross_far"] = safe(cfp / cn if cn else None)
            lrows.append(lr); all_len.append(lr)

        okseeds[k] = [r["seed"] for r in rows]
        if rows:
            def vals(key): return [float(r[key]) for r in rows]
            cell = {"n_calibrated": len(rows), "calibrated_seeds": okseeds[k], "failed": fails,
                    "seed_metrics": {key: {"mean": fmean(vals(key)), "min": min(vals(key)), "max": max(vals(key)),
                                             "median": statistics.median(vals(key))}
                                     for key in ["threshold", "precision", "recall_coverage", "false_accept_conditional", "accepted"]},
                    "n_precision_below_80": sum(r["precision"] < .80 for r in rows),
                    "topic_recall_raw_mean": {t: fmean([r[f"recall_{t}"] for r in rows]) for t in TOPICS},
                    "topic_recall_std_mean": {t: fmean([r[f"std_recall_{t}"] for r in rows]) for t in TOPICS},
                    "worst_topic_counts": dict(Counter(r["worst_topic"] for r in rows)),
                    "length_q_mean_recall": {f"Q{j+1}": fmean([r[f"Q{j+1}_same_recall"] for r in lrows]) for j in range(4)},
                    "length_q_far_mean": {f"Q{j+1}": fmean([r[f"Q{j+1}_cross_far"] for r in lrows]) for j in range(4)},
                    "length_quartile_cutoffs": q, "length_unit": meta[k]["unit"]}
            summary["cells"][k] = cell
            print("\nCELL", k, "ncal", len(rows), "failed", [f["seed"] for f in fails])
            print(" metrics", {kk: {a: round(b, 5) for a, b in vv.items()} for kk, vv in cell["seed_metrics"].items()})
            print(" prec<80", cell["n_precision_below_80"], "worst", cell["worst_topic_counts"])
            print(" topic", {t: round(v, 5) for t, v in cell["topic_recall_raw_mean"].items()})
            print(" length", {a: round(b, 5) for a, b in cell["length_q_mean_recall"].items()})
        else:
            summary["cells"][k] = {"n_calibrated": 0, "failed": fails, "note": "no calibrated seed"}
            print("\nCELL", k, "ncal 0")

    write_rows(OUT / "seed_metrics_2cells_multilingual_20261226.csv", all_seed)
    write_rows(OUT / "topic_recall_by_seed_2cells_multilingual_20261226.csv", all_topic)
    write_rows(OUT / "length_by_seed_2cells_multilingual_20261226.csv", all_len)

    inter = sorted(set(okseeds["AG"]) & set(okseeds["TNEWS"]))
    summary["common_calibrated_seeds"] = inter
    summary["notes"] = "Post-hoc control; same multilingual model on both datasets; overlapping splits dependent; descriptive only."
    (OUT / "summary_multilingual_20261226.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("common", inter, "elapsed", round(time.time() - t1, 1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
