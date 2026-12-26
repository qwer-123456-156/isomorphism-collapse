#!/usr/bin/env python3
"""Post-hoc 2x2 control for V3: data (AG News/TNEWS) x embedding (MiniLM/BGE-zh).

Pre-registration hash is checked before encoding the two missing cells.
Writes only inside v3_2x2_control_20261226/.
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
from itertools import combinations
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
EXPECTED_PREREG = "5a746b7e846313ab6078d927d6f178522626522e60b664d34da6a4715128672d"
MODEL_COMMIT_BGE = "7999e1d3359715c523056ef9478215996d62a620"
MODEL_COMMIT_MINILM = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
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
    pre = HERE / "preregistration_2x2_20261226.md"
    got = sha256(pre)
    if got != EXPECTED_PREREG:
        raise SystemExit(f"preregistration hash mismatch: {got}")
    print("preregistration verified", got)

    # ---------- data ----------
    ag_rows = list(csv.DictReader((REPO / "data" / "real" / "agnews_2000.csv").open(encoding="utf-8-sig")))
    ag_texts = [r["text"] for r in ag_rows]
    ag_labels = np.array([TOPICS.index(r["label_name"]) for r in ag_rows], dtype=int)
    if np.bincount(ag_labels).tolist() != [477, 338, 408, 777]:
        raise SystemExit(f"AG label mapping unexpected: {np.bincount(ag_labels).tolist()}")
    zh_rows = list(csv.DictReader((ZH / "data" / "tnews_zh_2000.csv").open(encoding="utf-8-sig")))
    zh_texts = [r["sentence"] for r in zh_rows]
    zh_labels = np.array([int(r["topic_id"]) for r in zh_rows], dtype=int)
    if np.bincount(zh_labels).tolist() != [500, 500, 500, 500]:
        raise SystemExit("TNEWS label counts unexpected")
    print("data loaded", len(ag_texts), len(zh_texts), "AG counts", np.bincount(ag_labels).tolist())

    # ---------- embeddings, reuse existing 2 cells, encode missing 2 ----------
    emb_paths = {
        ("AG", "MiniLM"): REPO / "data" / "real" / "embeddings_384.npy",
        ("AG", "BGE"): DATA / "agnews_2000_bge_small_zh.npy",
        ("TNEWS", "BGE"): ZH / "data" / "tnews_zh_2000_bge_small_zh.npy",
        ("TNEWS", "MiniLM"): DATA / "tnews_zh_2000_minilm.npy",
    }
    E = {}
    for k, p in emb_paths.items():
        if p.exists():
            E[k] = np.load(p).astype(np.float64)
            print("loaded", k, E[k].shape)
        else:
            from sentence_transformers import SentenceTransformer
            if k == ("AG", "BGE"):
                model_name = "BAAI/bge-small-zh-v1.5"; texts = ag_texts
            elif k == ("TNEWS", "MiniLM"):
                model_name = "sentence-transformers/all-MiniLM-L6-v2"; texts = zh_texts
            else:
                raise SystemExit("unexpected missing cell " + str(k))
            t0 = time.time()
            model = SentenceTransformer(model_name, cache_folder=str(CACHE), device="cpu")
            arr = np.asarray(model.encode(texts, batch_size=64, normalize_embeddings=True,
                                          convert_to_numpy=True, show_progress_bar=False), dtype=np.float64)
            np.save(p, arr.astype(np.float32))
            E[k] = arr
            print("encoded", k, arr.shape, "sec", round(time.time() - t0, 2))

    for k, a in E.items():
        norms = np.linalg.norm(a, axis=1)
        print(k, "norm range", float(norms.min()), float(norms.max()))

    manifest = {
        "date": "2026-12-26", "prereg_sha256": got,
        "AG_news_csv_sha256": sha256(REPO / "data/real/agnews_2000.csv"),
        "TNEWS_sample_csv_sha256": sha256(ZH / "data/tnews_zh_2000.csv"),
        "embedding_files_sha256": {f"{d}_{m}": sha256(p) for (d, m), p in emb_paths.items()},
        "models": {
            "MiniLM": {"name": "sentence-transformers/all-MiniLM-L6-v2", "commit": MODEL_COMMIT_MINILM,
                       "safetensors_sha256": sha256(CACHE / "models--sentence-transformers--all-MiniLM-L6-v2" / "snapshots" / MODEL_COMMIT_MINILM / "model.safetensors")},
            "BGE": {"name": "BAAI/bge-small-zh-v1.5", "commit": MODEL_COMMIT_BGE,
                    "safetensors_sha256": sha256(CACHE / "models--BAAI--bge-small-zh-v1.5" / "snapshots" / MODEL_COMMIT_BGE / "model.safetensors")},
        },
        "cells": [f"{d}_{m}" for d in ["AG", "TNEWS"] for m in ["MiniLM", "BGE"]],
        "note": "post-hoc 2x2; two cells reused from prior analyses. BGE-zh on English AG and MiniLM on Chinese TNEWS are cross-lingual mismatches, not pure model comparisons.",
    }
    (HERE / "data_manifest_2x2_20261226.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # original V3 functions
    spec = importlib.util.spec_from_file_location("v3_real_original_4cells", REPO / "v3_real_validation.py")
    v3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v3)
    N = 2000

    datasets = {
        "AG": {"labels": ag_labels, "texts": ag_texts, "lengths": np.array([len(t.split()) for t in ag_texts], float), "unit": "word_count"},
        "TNEWS": {"labels": zh_labels, "texts": zh_texts, "lengths": np.array([len(t) for t in zh_texts], float), "unit": "char_count"},
    }
    # per-dataset global length quartile cutoffs and within-topic weights
    lmeta = {}
    for dn, ds in datasets.items():
        lbl = ds["labels"]; lens = ds["lengths"]
        alliu = np.triu_indices(N, 1)
        av = (lens[alliu[0]] + lens[alliu[1]]) / 2.0
        q = [float(x) for x in np.quantile(av, [0.25, 0.5, 0.75])]
        edges = [-math.inf, *q, math.inf]
        w = {}
        for c, t in enumerate(TOPICS):
            m = (lbl[alliu[0]] == c) & (lbl[alliu[1]] == c)
            avc = av[m]
            w[t] = [float(np.mean((avc > edges[k]) & (avc <= edges[k + 1]))) for k in range(4)]
        lmeta[dn] = {"q": q, "edges": edges, "weights": w}

    start = time.time()
    cells = {}
    all_seed_rows, all_topic_rows, all_len_rows = [], [], []
    for dn in ["AG", "TNEWS"]:
        lbl = datasets[dn]["labels"]; lens = datasets[dn]["lengths"]
        q = lmeta[dn]["q"]; edges = lmeta[dn]["edges"]; weights = lmeta[dn]["weights"]
        for mn in ["MiniLM", "BGE"]:
            key = f"{dn}_{mn}"; Earr = E[(dn, mn)]
            cell = {"data": dn, "model": mn, "n_calibrated": 0, "calibrated_seeds": [], "failed": []}
            seed_rows = []
            for seed in SEEDS:
                tr, te = train_test_split(np.arange(N), test_size=0.30, stratify=lbl, random_state=seed)
                s_tr, y_tr = v3.pair_arrays(Earr, lbl, tr)
                s_te, y_te = v3.pair_arrays(Earr, lbl, te)
                try:
                    th, _ = v3.calibrate_threshold(s_tr, y_tr, target_precision=0.80, min_hits=50)
                except RuntimeError as e:
                    best = None
                    for gt in np.linspace(0.05, 0.90, 171):
                        gp = s_tr >= gt; tp0 = int((gp & y_tr).sum()); fp0 = int((gp & ~y_tr).sum())
                        if tp0 >= 50:
                            pr0 = tp0 / max(tp0 + fp0, 1)
                            if best is None or pr0 > best[0]: best = (float(pr0), float(gt))
                    cell["failed"].append({"seed": seed, "max_train_precision_tp50": best})
                    continue
                met = v3.evaluate_at(s_te, y_te, th)
                iu = np.triu_indices(len(te), 1)
                li, lj = lbl[te][iu[0]], lbl[te][iu[1]]
                same = li == lj; acc = s_te >= th
                av = (lens[te][iu[0]] + lens[te][iu[1]]) / 2.0

                row = {"data": dn, "model": mn, "seed": seed, "threshold": float(th),
                       "accepted": met["predictions"], "tp": met["tp"], "fp": met["fp"],
                       "fn": met["fn"], "tn": met["tn"], "precision": met["precision"],
                       "recall_coverage": met["recall_coverage"],
                       "false_accept_conditional": met["false_accept_conditional"]}
                rec = {}; rec_std = {}
                for c, t in enumerate(TOPICS):
                    base = (li == c) & (lj == c); n = int(base.sum()); tp = int((acc & base).sum())
                    rec[t] = tp / n if n else None
                    row[f"recall_{t}"] = safe(rec[t])
                    qrs = []
                    for k in range(4):
                        mm = base & (av > edges[k]) & (av <= edges[k + 1])
                        qn = int(mm.sum()); qtp = int((acc & mm).sum()); qrs.append(qtp / qn if qn else None)
                    rec_std[t] = sum(weights[t][k] * qrs[k] for k in range(4)) if all(v is not None for v in qrs) else None
                    row[f"std_recall_{t}"] = safe(rec_std[t])
                worst = min(TOPICS, key=lambda x: rec[x]); row["worst_topic"] = worst
                row["worst_topic_recall"] = safe(rec[worst])
                seed_rows.append(row)
                all_seed_rows.append(row)
                all_topic_rows.append({"data": dn, "model": mn, "seed": seed,
                    **{f"recall_{t}": safe(rec[t]) for t in TOPICS},
                    **{f"std_recall_{t}": safe(rec_std[t]) for t in TOPICS}, "worst_topic": worst})

                # overall length quartile (same pairs) + cross FAR
                lrow = {"data": dn, "model": mn, "seed": seed}
                for k in range(4):
                    smask = same & (av > edges[k]) & (av <= edges[k + 1])
                    cmask = (~same) & (av > edges[k]) & (av <= edges[k + 1])
                    sn = int(smask.sum()); stp = int((acc & smask).sum())
                    cn = int(cmask.sum()); cfp = int((acc & cmask).sum())
                    lrow[f"Q{k+1}_same_recall"] = safe(stp / sn if sn else None)
                    lrow[f"Q{k+1}_cross_far"] = safe(cfp / cn if cn else None)
                all_len_rows.append(lrow)

            cell["n_calibrated"] = len(seed_rows)
            cell["calibrated_seeds"] = [r["seed"] for r in seed_rows]
            cell["failed"] = cell["failed"]
            if not seed_rows:
                cell["note"] = "0/21 seeds met training precision>=0.80 with TP>=50; no primary metrics computed (rule unchanged)."
                cell["seed_metrics"] = None
                cell["topic_recall_raw_mean"] = None
                cell["topic_recall_std_mean"] = None
                cell["worst_topic_counts"] = {}
                cell["length_q_mean_recall"] = None
                cell["length_q_far_mean"] = None
                cell["length_quartile_cutoffs"] = q
                cell["length_unit"] = datasets[dn]["unit"]
                cells[key] = cell
                print("\nCELL", key, "calibrated 0; all failed; no primary metrics")
                continue

            def vals(k):
                return [float(r[k]) for r in seed_rows]
            cell["seed_metrics"] = {k: {"mean": fmean(vals(k)), "min": min(vals(k)), "max": max(vals(k)),
                                         "median": statistics.median(vals(k))}
                                    for k in ["threshold", "precision", "recall_coverage",
                                              "false_accept_conditional", "accepted"]}
            cell["n_precision_below_80"] = sum(float(r["precision"]) < 0.80 for r in seed_rows)
            cell["topic_recall_raw_mean"] = {t: fmean([r[f"recall_{t}"] for r in seed_rows]) for t in TOPICS}
            cell["topic_recall_std_mean"] = {t: fmean([r[f"std_recall_{t}"] for r in seed_rows]) for t in TOPICS}
            cell["worst_topic_counts"] = dict(Counter(r["worst_topic"] for r in seed_rows))
            cell["topic_recall_raw_range"] = {t: [min(r[f"recall_{t}"] for r in seed_rows),
                                                   max(r[f"recall_{t}"] for r in seed_rows)] for t in TOPICS}
            lrows = [r for r in all_len_rows if r["data"] == dn and r["model"] == mn]
            cell["length_q_mean_recall"] = {f"Q{k+1}": fmean([r[f"Q{k+1}_same_recall"] for r in lrows]) for k in range(4)}
            cell["length_q_far_mean"] = {f"Q{k+1}": fmean([r[f"Q{k+1}_cross_far"] for r in lrows]) for k in range(4)}
            cell["length_quartile_cutoffs"] = q
            cell["length_unit"] = datasets[dn]["unit"]
            cells[key] = cell
            print("\nCELL", key, "calibrated", cell["n_calibrated"], "failed", [x["seed"] for x in cell["failed"]])
            print(" threshold", {k: round(v, 4) for k, v in cell["seed_metrics"]["threshold"].items()})
            print(" precision", {k: round(v, 4) for k, v in cell["seed_metrics"]["precision"].items()})
            print(" recall", {k: round(v, 5) for k, v in cell["seed_metrics"]["recall_coverage"].items()})
            print(" worst", cell["worst_topic_counts"])
            print(" topic raw", {k: round(v, 5) for k, v in cell["topic_recall_raw_mean"].items()})

    write_rows(OUT / "seed_metrics_4cells_20261226.csv", all_seed_rows)
    write_rows(OUT / "topic_recall_by_seed_4cells_20261226.csv", all_topic_rows)
    write_rows(OUT / "length_by_seed_4cells_20261226.csv", all_len_rows)

    # common calibrated seeds across all cells
    common = set(SEEDS)
    for c in cells.values():
        common &= set(c["calibrated_seeds"])
    common = sorted(common)
    ccommon = {}
    if common:
        for key, c in cells.items():
            sr = [r for r in all_seed_rows if f"{r['data']}_{r['model']}" == key and r["seed"] in common]
            ccommon[key] = {"n": len(sr),
                "precision_mean": fmean([r["precision"] for r in sr]),
                "recall_mean": fmean([r["recall_coverage"] for r in sr]),
                "threshold_mean": fmean([r["threshold"] for r in sr]),
                "topic_raw": {t: fmean([r[f"recall_{t}"] for r in sr]) for t in TOPICS},
                "worst_topic_counts": dict(Counter(r["worst_topic"] for r in sr))}

    summary = {
        "generated": "2026-12-26", "prereg_sha256": got, "common_calibrated_seeds": common,
        "common_seed_summary": ccommon, "cells": cells,
        "manifest": manifest,
        "notes": "Post-hoc 2x2; all means over each cell's calibrated seeds. Common-seed summary uses only seeds calibrated in all 4 cells. No p-values, overlapping splits, joint language/model mismatch.",
    }
    (OUT / "summary_4cells_20261226.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "data_manifest_2x2_20261226.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nCOMMON calibrated seeds:", common)
    print("wrote", OUT, "elapsed", round(time.time() - start, 1))


if __name__ == "__main__":
    main()
