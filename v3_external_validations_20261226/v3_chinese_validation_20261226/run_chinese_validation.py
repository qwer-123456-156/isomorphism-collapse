#!/usr/bin/env python3
"""Second external validation for V3: Chinese TNEWS + BAAI/bge-small-zh-v1.5.

Frozen pre-registration is checked by SHA-256 before any sampling or embedding.
This script writes only inside v3_chinese_validation_20261226/ and never modifies
the original V3 repository.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import math
import os
import random
import re
import statistics
import sys
import time
import zipfile
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE.parent
REPO = WS / "isomorphism_collapse"
DATA = HERE / "data"
OUT = HERE / "results"
OUT.mkdir(parents=True, exist_ok=True)
if (WS / ".v3deps").exists():
    sys.path.insert(0, str(WS / ".v3deps"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import numpy as np
from sklearn.model_selection import train_test_split

TOPICS = ["World", "Sports", "Business", "Sci/Tech"]
TOPIC_DESC = ["news_world", "news_sports", "news_finance", "news_tech"]
SEEDS = list(range(20)) + [42]
BUDGETS = [0.05, 0.10, 0.20, 0.30, 0.50]
PAIR_TYPES = [f"{TOPICS[a]}-{TOPICS[b]}" for a, b in combinations(range(4), 2)]
EXPECTED_PREREG_SHA = "466529a442e6516ddb64ce5cf9c076e978d691dc69f553a7960a10176ef8995b"
SAMPLE_SEED = 20261226
SAMPLE_PER_CLASS = 500
ZIP_NAME = "tnews_public.zip"
MODEL_NAME = "BAAI/bge-small-zh-v1.5"
MODEL_COMMIT_EXPECTED = "7999e1d3359715c523056ef9478215996d62a620"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_rows(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def safe(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def fmean(a):
    return float(np.mean(np.asarray(a, dtype=float)))


def main():
    prereg = HERE / "preregistration_chinese_tnews_bge_20261226.md"
    got = sha256(prereg)
    if got != EXPECTED_PREREG_SHA:
        raise SystemExit(f"Pre-registration hash changed: {got} != {EXPECTED_PREREG_SHA}")
    print("pre-registration hash verified:", got)

    # ---------- 1. data preparation / deterministic sample ----------
    zpath = DATA / ZIP_NAME
    z = zipfile.ZipFile(zpath)
    raw = [json.loads(line) for line in z.read("train.json").decode("utf-8-sig").splitlines() if line.strip()]
    for i, r in enumerate(raw):
        r["source_row"] = i
        r["norm"] = re.sub(r"\s+", " ", r["sentence"]).strip()
    counts = Counter(r["norm"] for r in raw)
    # Drop any sentence that repeats anywhere in train (including conflicting-label repeats).
    unique = [r for r in raw if counts[r["norm"]] == 1 and r["label_desc"] in TOPIC_DESC]
    rng = random.Random(SAMPLE_SEED)
    picks = []
    for desc in TOPIC_DESC:
        cands = [r for r in unique if r["label_desc"] == desc]
        if len(cands) < SAMPLE_PER_CLASS:
            raise SystemExit(f"not enough unique candidates for {desc}: {len(cands)}")
        picks.extend(rng.sample(cands, SAMPLE_PER_CLASS))
    picks.sort(key=lambda r: r["source_row"])
    labels = np.array([TOPIC_DESC.index(r["label_desc"]) for r in picks], dtype=int)
    texts = [r["sentence"] for r in picks]
    assert len(picks) == 2000 and len(set(r["norm"] for r in picks)) == 2000
    assert np.bincount(labels).tolist() == [500, 500, 500, 500]

    sample_path = DATA / "tnews_zh_2000.csv"
    with sample_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "sentence", "topic_id", "topic", "source_row"])
        for i, (r, y) in enumerate(zip(picks, labels)):
            w.writerow([i, r["sentence"], int(y), TOPICS[int(y)], r["source_row"]])
    print("sample written", len(picks), "label counts", np.bincount(labels).tolist(), "unique_ok", True)

    snap = HERE / "hf_cache" / "models--BAAI--bge-small-zh-v1.5" / "snapshots" / MODEL_COMMIT_EXPECTED
    if not snap.exists():
        raise SystemExit("model snapshot missing: " + str(snap))
    manifest = {
        "date": "2026-12-26",
        "data_source": "CLUE TNEWS public zip https://storage.googleapis.com/cluebenchmark/tasks/tnews_public.zip",
        "data_license_note": "Public benchmark; TFDS marks license unknown; raw text kept local only, not redistributed; only aggregate metrics released.",
        "tnews_zip_sha256": sha256(zpath),
        "sample_csv_sha256": sha256(sample_path),
        "sample_seed": SAMPLE_SEED,
        "sample_per_class": SAMPLE_PER_CLASS,
        "sample_topics": dict(zip(TOPICS, [int(x) for x in np.bincount(labels)])),
        "prereg_sha256": got,
        "model_name": MODEL_NAME,
        "model_snapshot_commit": MODEL_COMMIT_EXPECTED,
        "model_safetensors_sha256": sha256(snap / "model.safetensors"),
        "tnews_train_rows": len(raw),
        "unique_normalized_train_rows": len(set(r["norm"] for r in raw)),
        "duplicate_groups": sum(1 for v in Counter(counts.values()).items() if v[0] > 1),
        "model_load_evidence": "snapshot + safetensors hash recorded",
    }
    (HERE / "data_manifest_20261226.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 2. embedding ----------
    import torch
    import sentence_transformers
    import transformers

    t0 = time.time()
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL_NAME, cache_folder=str(HERE / "hf_cache"), device="cpu")
    E = np.asarray(model.encode(texts, batch_size=64, normalize_embeddings=True,
                                convert_to_numpy=True, show_progress_bar=False), dtype=np.float64)
    enc_seconds = time.time() - t0
    print("embedded", E.shape, "dim", E.shape[1], "sec", round(enc_seconds, 2))
    np.save(DATA / "tnews_zh_2000_bge_small_zh.npy", E.astype(np.float32))
    norms = np.linalg.norm(E, axis=1)
    print("norms", float(norms.min()), float(norms.max()), "mean", float(norms.mean()))

    manifest["embedding_dim"] = int(E.shape[1])
    manifest["embedding_file_sha256"] = sha256(DATA / "tnews_zh_2000_bge_small_zh.npy")
    manifest["encoding_seconds"] = round(enc_seconds, 3)
    manifest["versions"] = {"torch": torch.__version__, "transformers": transformers.__version__,
                             "sentence_transformers": sentence_transformers.__version__}
    (HERE / "data_manifest_20261226.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 3. original V3 functions ----------
    spec = importlib.util.spec_from_file_location("v3_real_original_zh", REPO / "v3_real_validation.py")
    v3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v3)
    N = len(E)

    # lengths in Chinese characters per text; pair mean; global quartile cutoffs
    clen = np.array([len(t) for t in texts], dtype=float)
    alliu = np.triu_indices(N, 1)
    avall = (clen[alliu[0]] + clen[alliu[1]]) / 2.0
    lq = [float(x) for x in np.quantile(avall, [0.25, 0.50, 0.75])]
    ledges = [-math.inf, *lq, math.inf]

    # global within-topic length weights for direct standardization
    len_weights = {}
    for c, tn in enumerate(TOPICS):
        m = (labels[alliu[0]] == c) & (labels[alliu[1]] == c)
        av = avall[m]
        len_weights[tn] = [float(np.mean((av > ledges[k]) & (av <= ledges[k + 1]))) for k in range(4)]

    seed_rows, topic_rows, length_detail, audit_rows = [], [], [], []
    calib_fail = []
    unique_fp = {tn: set() for tn in PAIR_TYPES}
    fp_events_by_type = Counter()

    for seed in SEEDS:
        tr, te = train_test_split(np.arange(N), test_size=0.30, stratify=labels, random_state=seed)
        s_tr, y_tr = v3.pair_arrays(E, labels, tr)
        s_te, y_te = v3.pair_arrays(E, labels, te)
        try:
            th, _ = v3.calibrate_threshold(s_tr, y_tr, target_precision=0.80, min_hits=50)
        except RuntimeError as e:
            # Diagnostic only; the pre-registered rule is not changed or bypassed.
            best = None
            for grid_th in np.linspace(0.05, 0.90, 171):
                gp = s_tr >= grid_th
                gtp = int(np.sum(gp & y_tr)); gfp = int(np.sum(gp & ~y_tr))
                if gtp >= 50:
                    gprec = gtp / max(gtp + gfp, 1)
                    if best is None or gprec > best["precision"]:
                        best = {"precision": float(gprec), "threshold": float(grid_th),
                                "tp": gtp, "fp": gfp}
            calib_fail.append({"seed": seed, "error": str(e),
                               "max_train_precision_with_tp50_on_grid": best})
            continue
        met = v3.evaluate_at(s_te, y_te, th)
        iu = np.triu_indices(len(te), 1)
        li, lj = labels[te][iu[0]], labels[te][iu[1]]
        same = li == lj
        acc = s_te >= th
        av = (clen[te][iu[0]] + clen[te][iu[1]]) / 2.0
        fpidx = np.where(acc & ~same)[0]
        for i in fpidx:
            gi, gj = sorted((int(te[iu[0][i]]), int(te[iu[1][i]])))
            gtype = f"{TOPICS[min(int(li[i]), int(lj[i]))]}-{TOPICS[max(int(li[i]), int(lj[i]))]}"
            unique_fp[gtype].add((gi, gj)); fp_events_by_type[gtype] += 1

        row = {"seed": seed, "threshold": float(th), "accepted": met["predictions"],
               "tp": met["tp"], "fp": met["fp"], "fn": met["fn"], "tn": met["tn"],
               "precision": met["precision"], "recall_coverage": met["recall_coverage"],
               "false_accept_conditional": met["false_accept_conditional"]}
        rec = {}
        for c, tn in enumerate(TOPICS):
            base = (li == c) & (lj == c)
            n = int(base.sum()); tp = int((acc & base).sum())
            rec[tn] = tp / n if n else None
            row[f"recall_{tn}"] = safe(rec[tn])
            qrecs = []
            for k in range(4):
                m = base & (av > ledges[k]) & (av <= ledges[k + 1])
                qn = int(m.sum()); qtp = int((acc & m).sum())
                qr = qtp / qn if qn else None
                qrecs.append(qr)
                length_detail.append({"seed": seed, "topic": tn, "quartile": k + 1,
                                       "same_n": qn, "same_tp": qtp, "same_recall": qr,
                                       "cross_n": None, "cross_fp": None, "cross_far": None})
            row[f"std_recall_{tn}"] = safe(sum(len_weights[tn][k] * qrecs[k] for k in range(4))
                                            if all(q is not None for q in qrecs) else None)
        worst = min(TOPICS, key=lambda k: rec[k])
        row["worst_topic"] = worst
        row["worst_topic_recall"] = safe(rec[worst])
        seed_rows.append(row)
        topic_rows.append({"seed": seed, **{f"recall_{t}": safe(rec[t]) for t in TOPICS},
                           **{f"std_recall_{t}": row[f"std_recall_{t}"] for t in TOPICS},
                           "worst_topic": worst})
        for k in range(4):
            m = (~same) & (av > ledges[k]) & (av <= ledges[k + 1])
            cn = int(m.sum()); cfp = int((acc & m).sum())
            # fill cross data into separate rows keyed by quartile
            length_detail.append({"seed": seed, "topic": "CROSS", "quartile": k + 1,
                                   "same_n": None, "same_tp": None, "same_recall": None,
                                   "cross_n": cn, "cross_fp": cfp,
                                   "cross_far": (cfp / cn if cn else None)})

        accepted_idx = np.where(acc)[0]
        order = accepted_idx[np.argsort(s_te[accepted_idx], kind="stable")]
        for B in BUDGETS:
            k = int(round(B * len(accepted_idx)))
            picked = set(map(int, order[:k]))
            audited_fp = int(sum(int(i) in picked for i in fpidx))
            arow = {"seed": seed, "budget": B, "accepted_n": int(len(accepted_idx)),
                    "k_audited": k, "total_fp": int(len(fpidx)), "audited_fp": audited_fp,
                    "overall_audit_recall": safe(audited_fp / len(fpidx) if len(fpidx) else None)}
            for a, b in combinations(range(4), 2):
                tn = f"{TOPICS[a]}-{TOPICS[b]}"
                ids = [int(i) for i in fpidx if {int(li[i]), int(lj[i])} == {a, b}]
                c = sum(int(i) in picked for i in ids)
                arow[f"{tn}_fp"] = len(ids); arow[f"{tn}_audited"] = c
                arow[f"{tn}_D"] = safe(c / len(ids) if ids else None)
            audit_rows.append(arow)

    print("seeds calibrated:", len(seed_rows), "failed:", len(calib_fail))
    if calib_fail:
        print("calibration failures:", calib_fail[:10])
    if not seed_rows:
        raise SystemExit("No seed could be calibrated; cannot proceed.")

    write_rows(OUT / "zh_seed_metrics_20261226.csv", seed_rows)
    write_rows(OUT / "zh_topic_recall_std_by_seed_20261226.csv", topic_rows)
    write_rows(OUT / "zh_within_topic_length_20261226.csv", length_detail)
    write_rows(OUT / "zh_review_budget_by_seed_20261226.csv", audit_rows)

    # ---------- 4. summary ----------
    def sv(key):
        return [float(r[key]) for r in seed_rows]

    def stat(key):
        v = sv(key); seeds_used = [r["seed"] for r in seed_rows]
        return {"mean": fmean(v), "min": min(v), "max": max(v), "median": statistics.median(v),
                "min_seed": seeds_used[v.index(min(v))], "max_seed": seeds_used[v.index(max(v))]}

    summary = {
        "generated": "2026-12-26",
        "prereg_sha256": got,
        "data": {"source": "CLUE TNEWS public train.json", "n": 2000, "classes": TOPICS,
                 "topic_desc": TOPIC_DESC, "sample_seed": SAMPLE_SEED},
        "model": {"name": MODEL_NAME, "commit": MODEL_COMMIT_EXPECTED, "dim": int(E.shape[1])},
        "length_quartiles_chars": lq,
        "length_weights_within_topic": len_weights,
        "n_seeds_calibrated": len(seed_rows),
        "calibration_failures": calib_fail,
        "calibrated_seed_ids": [r["seed"] for r in seed_rows],
        "false_accept_events_by_type": dict(fp_events_by_type),
        "unique_false_accept_pairs_by_type": {t: len(s) for t, s in unique_fp.items()},
        "seed_metrics": {k: stat(k) for k in ["threshold", "precision", "recall_coverage",
                                               "false_accept_conditional", "accepted"]},
        "n_seeds_precision_below_0_80": sum(r["precision"] < 0.80 for r in seed_rows),
        "topic_recall_raw": {t: {"mean": fmean([r[f"recall_{t}"] for r in seed_rows]),
                                   "min": min(r[f"recall_{t}"] for r in seed_rows),
                                   "max": max(r[f"recall_{t}"] for r in seed_rows)} for t in TOPICS},
        "topic_recall_standardized": {t: fmean([r[f"std_recall_{t}"] for r in seed_rows]) for t in TOPICS},
        "worst_topic_counts": dict(Counter(r["worst_topic"] for r in seed_rows)),
        "n_unique_sampled_sentences": len(set(texts)),
        "review_budget": {},
        "AG_reference": {"threshold": [0.58, 0.73], "precision": [0.7225, 0.8537],
                         "recall_coverage": [0.00205, 0.00581], "n_seeds": 21},
    }

    pooled = []
    for B in BUDGETS:
        rb = [r for r in audit_rows if r["budget"] == B]
        total_fp = sum(r["total_fp"] for r in rb); aud = sum(r["audited_fp"] for r in rb)
        e = {"total_fp": total_fp, "audited_fp": aud,
             "overall_audit_recall": safe(aud / total_fp if total_fp else None),
             "per_seed_audit_recall_min": min(r["overall_audit_recall"] for r in rb),
             "per_seed_audit_recall_max": max(r["overall_audit_recall"] for r in rb),
             "per_seed_n_below_B": sum(r["overall_audit_recall"] < B for r in rb), "types": {}}
        for tn in PAIR_TYPES:
            n = sum(r[f"{tn}_fp"] for r in rb); c = sum(r[f"{tn}_audited"] for r in rb)
            e["types"][tn] = {"fp": n, "audited": c, "D": safe(c / n if n else None), "random_expected_D": B}
            pooled.append({"budget": B, "type": tn, "fp": n, "audited": c, "D": safe(c / n if n else None),
                           "random_expected_D": B, "overall_audit_recall": e["overall_audit_recall"]})
        summary["review_budget"][str(B)] = e
    write_rows(OUT / "zh_review_budget_pooled_20261226.csv", pooled)

    # aggregate length details: per topic, quartile mean recall across seeds (CROSS separate)
    ltab = {}
    for tn in TOPICS:
        ltab[tn] = {}
        for k in range(4):
            vals = [r["same_recall"] for r in length_detail
                    if r["topic"] == tn and r["quartile"] == k + 1 and r["same_recall"] is not None]
            ltab[tn][f"Q{k+1}"] = float(np.mean(vals)) if vals else None
    ctab = {}
    for k in range(4):
        num = sum(r["cross_fp"] or 0 for r in length_detail if r["topic"] == "CROSS" and r["quartile"] == k + 1)
        den = sum(r["cross_n"] or 0 for r in length_detail if r["topic"] == "CROSS" and r["quartile"] == k + 1)
        ctab[f"Q{k+1}"] = {"pooled_far": float(num / den) if den else None}
    summary["length_within_topic_mean_recall"] = ltab
    summary["length_cross_far_pooled"] = ctab
    summary["data_manifest"] = manifest
    (OUT / "zh_summary_20261226.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")

    print("=== ZH TNEWS + BGE SUMMARY ===")
    for k, v in summary["seed_metrics"].items():
        print(k, {kk: (round(vv, 5) if isinstance(vv, float) else vv) for kk, vv in v.items()})
    print("n_prec_below80", summary["n_seeds_precision_below_0_80"])
    print("raw topic", {t: round(v["mean"], 6) for t, v in summary["topic_recall_raw"].items()})
    print("std topic", {t: round(v, 6) for t, v in summary["topic_recall_standardized"].items()})
    print("worst topic", summary["worst_topic_counts"])
    print("length quartiles chars", lq)
    print("within-topic length mean recall", ltab)
    print("cross FAR", ctab)
    for B, e in summary["review_budget"].items():
        print("B", B, "overall", round(e["overall_audit_recall"], 4) if e["overall_audit_recall"] is not None else None,
              "types", {t: (round(v["D"], 4) if v["D"] is not None else None) for t, v in e["types"].items()})
    print("wrote", OUT)


if __name__ == "__main__":
    main()
