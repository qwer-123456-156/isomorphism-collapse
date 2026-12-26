#!/usr/bin/env python3
"""V3 audit-visibility analysis (2026-12-26).

Read-only analysis on top of the original V3 real-data validation.
It does NOT modify isomorphism_collapse/, its V3 results, or any core hash.

Outputs (results/):
  v3_seed_metrics_20261226.csv
  v3_topic_recall_by_seed_20261226.csv
  v3_length_recall_by_seed_20261226.csv
  v3_cross_topic_far_by_seed_20261226.csv
  v3_review_budget_by_seed_20261226.csv
  v3_review_budget_pooled_20261226.csv
  v3_audit_summary_20261226.json
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import statistics
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE.parent
REPO = WS / "isomorphism_collapse"
OUT = HERE / "results"
OUT.mkdir(parents=True, exist_ok=True)
if (WS / ".v3deps").exists():
    sys.path.insert(0, str(WS / ".v3deps"))
import numpy as np
from sklearn.model_selection import train_test_split

TOPICS = ["World", "Sports", "Business", "Sci/Tech"]
SEEDS = list(range(20)) + [42]
BUDGETS = [0.05, 0.10, 0.20, 0.30, 0.50]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_rows(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def load_v3():
    spec = importlib.util.spec_from_file_location("v3_real_original", REPO / "v3_real_validation.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def safe(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def main():
    v3 = load_v3()
    data = v3.ensure_real_data()
    E, labels, texts = data["E"], data["labels"], data["texts"]
    names = TOPICS
    N = len(E)
    lens = np.array([len(t.split()) for t in texts], dtype=float)

    # Length strata are defined from all 1,999,000 document pairs, independent of
    # train/test split and labels: quartiles of mean word count (two documents).
    all_iu = np.triu_indices(N, 1)
    all_avglen = (lens[all_iu[0]] + lens[all_iu[1]]) / 2.0
    lq = [float(x) for x in np.quantile(all_avglen, [0.25, 0.50, 0.75])]
    ledges = [-math.inf, *lq, math.inf]

    seed_rows, topic_rows, length_rows, cross_rows, audit_rows = [], [], [], [], []
    unique_fp_by_type = {f"{TOPICS[a]}-{TOPICS[b]}": set() for a, b in combinations(range(4), 2)}

    for seed in SEEDS:
        tr, te = train_test_split(np.arange(N), test_size=0.30, stratify=labels, random_state=seed)
        s_tr, y_tr = v3.pair_arrays(E, labels, tr)
        s_te, y_te = v3.pair_arrays(E, labels, te)
        th, _ = v3.calibrate_threshold(s_tr, y_tr, target_precision=0.80, min_hits=50)
        met = v3.evaluate_at(s_te, y_te, th)

        iu = np.triu_indices(len(te), 1)
        li, lj = labels[te][iu[0]], labels[te][iu[1]]
        same = li == lj
        acc = s_te >= th
        fpidx = np.where(acc & ~same)[0]

        # 1) Topic-level recall on same-topic pairs.
        topic_rec = {}
        for c, name in enumerate(names):
            mask = (li == c) & (lj == c)
            n = int(mask.sum())
            tp = int((acc & mask).sum())
            rec = tp / n if n else None
            topic_rec[name] = {"n": n, "tp": tp, "recall": safe(rec)}
        worst_name = min(TOPICS, key=lambda k: topic_rec[k]["recall"])
        worst_rec = topic_rec[worst_name]["recall"]
        topic_rows.append({"seed": seed, **{f"recall_{n}": topic_rec[n]["recall"] for n in TOPICS}})

        # 2) Length strata (mean word count of the two documents).
        avglen = (lens[te][iu[0]] + lens[te][iu[1]]) / 2.0
        length_row = {"seed": seed}
        for k in range(4):
            mask = same & (avglen > ledges[k]) & (avglen <= ledges[k + 1])
            cmask = (~same) & (avglen > ledges[k]) & (avglen <= ledges[k + 1])
            sn, stp = int(mask.sum()), int((acc & mask).sum())
            cn, cfp = int(cmask.sum()), int((acc & cmask).sum())
            length_row |= {f"Q{k+1}_same_n": sn, f"Q{k+1}_same_tp": stp,
                           f"Q{k+1}_same_recall": safe(stp / sn if sn else None),
                           f"Q{k+1}_cross_n": cn, f"Q{k+1}_cross_fp": cfp,
                           f"Q{k+1}_cross_far": safe(cfp / cn if cn else None)}
        length_rows.append(length_row)

        # 3) Cross-topic false-accept rates for all six unordered pairs.
        cr = {"seed": seed}
        for a, b in combinations(range(4), 2):
            mask = ((li == a) & (lj == b)) | ((li == b) & (lj == a))
            n = int(mask.sum()); fp = int((acc & mask).sum())
            cr[f"{names[a]}-{names[b]}_n"] = n
            cr[f"{names[a]}-{names[b]}_fp"] = fp
            cr[f"{names[a]}-{names[b]}_far"] = safe(fp / n if n else None)
        cross_rows.append(cr)
        for k in fpidx:
            ga, gb = sorted((int(te[iu[0][k]]), int(te[iu[1][k]])))
            gt = f"{TOPICS[min(int(li[k]), int(lj[k]))]}-{TOPICS[max(int(li[k]), int(lj[k]))]}"
            unique_fp_by_type[gt].add((ga, gb))

        # 4) Exploratory review-budget simulation on accepted pairs.
        #    Rank accepted pairs by LOWEST cosine similarity (closest to threshold).
        #    This is a plausible heuristic, not a trained likelihood-ratio monitor.
        accepted_idx = np.where(acc)[0]
        order = accepted_idx[np.argsort(s_te[accepted_idx], kind="stable")]
        for B in BUDGETS:
            k = int(round(B * len(accepted_idx)))
            picked = set(map(int, order[:k]))
            audited_fp = int(sum(int(i) in picked for i in fpidx))
            base = {"seed": seed, "budget": B, "accepted_n": int(len(accepted_idx)),
                    "k_audited": k, "total_fp": int(len(fpidx)), "audited_fp": audited_fp,
                    "overall_audit_recall": safe(audited_fp / len(fpidx) if len(fpidx) else None)}
            for a, b in combinations(range(4), 2):
                tname = f"{names[a]}-{names[b]}"
                idx_t = [int(i) for i in fpidx if {int(li[i]), int(lj[i])} == {a, b}]
                n_t = len(idx_t); caught = sum(i in picked for i in idx_t)
                base[f"{tname}_fp"] = n_t
                base[f"{tname}_audited"] = caught
                base[f"{tname}_D"] = safe(caught / n_t if n_t else None)
            audit_rows.append(base)

        seed_rows.append({
            "seed": seed, "threshold": th, "accepted": met["predictions"],
            "tp": met["tp"], "fp": met["fp"], "fn": met["fn"], "tn": met["tn"],
            "precision": met["precision"], "recall_coverage": met["recall_coverage"],
            "false_accept_conditional": met["false_accept_conditional"],
            "worst_topic": worst_name, "worst_topic_recall": worst_rec,
            **{f"recall_{n}": topic_rec[n]["recall"] for n in TOPICS},
        })

    write_rows(OUT / "v3_seed_metrics_20261226.csv", seed_rows)
    write_rows(OUT / "v3_topic_recall_by_seed_20261226.csv", topic_rows)
    write_rows(OUT / "v3_length_recall_by_seed_20261226.csv", length_rows)
    write_rows(OUT / "v3_cross_topic_far_by_seed_20261226.csv", cross_rows)
    write_rows(OUT / "v3_review_budget_by_seed_20261226.csv", audit_rows)

    # ---------- summaries ----------
    def series(key):
        return [float(r[key]) for r in seed_rows]

    def minmax(key):
        v = series(key)
        i, j = min(range(len(v)), key=v.__getitem__), max(range(len(v)), key=v.__getitem__)
        return {"min": v[i], "min_seed": SEEDS[i], "max": v[j], "max_seed": SEEDS[j],
                "mean": statistics.mean(v), "median": statistics.median(v)}

    summary = {
        "generated": "2026-12-26",
        "scope": "21 stratified train/test splits (seeds 0-19,42), original V3 pipeline; AG News 2000 + all-MiniLM-L6-v2; 4 topic labels used as coarse proxy; NOT new validation of semantics. No retraining, no new data.",
        "seed_metrics": {k: minmax(k) for k in ["threshold", "precision", "recall_coverage", "false_accept_conditional", "accepted"]},
        "worst_seed_worst_topic": {"min": min(series("worst_topic_recall")), "min_seed": SEEDS[int(np.argmin(series("worst_topic_recall")))],
                                    "median": statistics.median(series("worst_topic_recall")),
                                    "max": max(series("worst_topic_recall"))},
        "worst_topic_counts": dict(Counter(r["worst_topic"] for r in seed_rows)),
        "topic_recall": {n: {"mean": statistics.mean([r[f"recall_{n}"] for r in seed_rows]),
                              "min": min(r[f"recall_{n}"] for r in seed_rows),
                              "max": max(r[f"recall_{n}"] for r in seed_rows)} for n in TOPICS},
        "length_quartiles_mean_word_pair": lq,
        "length_groups_mean_across_seeds": {
            f"Q{k+1}": {"same_recall_mean": statistics.mean(r[f"Q{k+1}_same_recall"] for r in length_rows),
                         "same_recall_min": min(r[f"Q{k+1}_same_recall"] for r in length_rows),
                         "same_recall_max": max(r[f"Q{k+1}_same_recall"] for r in length_rows),
                         "cross_far_pooled": sum(r[f"Q{k+1}_cross_fp"] for r in length_rows) / sum(r[f"Q{k+1}_cross_n"] for r in length_rows)}
            for k in range(4)},
        "cross_topic_far": {f"{TOPICS[a]}-{TOPICS[b]}": {
            "total_pairs": sum(r[f"{TOPICS[a]}-{TOPICS[b]}_n"] for r in cross_rows),
            "false_accept_events_sum_over_seeds": sum(r[f"{TOPICS[a]}-{TOPICS[b]}_fp"] for r in cross_rows),
            "unique_false_accept_pairs": len(unique_fp_by_type[f"{TOPICS[a]}-{TOPICS[b]}"]),
            "seeds_with_fp": sum(r[f"{TOPICS[a]}-{TOPICS[b]}_fp"] > 0 for r in cross_rows),
            "far_pooled": sum(r[f"{TOPICS[a]}-{TOPICS[b]}_fp"] for r in cross_rows) / max(1, sum(r[f"{TOPICS[a]}-{TOPICS[b]}_n"] for r in cross_rows)),
            "far_max_per_seed": max((r[f"{TOPICS[a]}-{TOPICS[b]}_far"] or 0.0) for r in cross_rows)}
            for a, b in combinations(range(4), 2)},
        "reproduction_check_vs_published_21_seed_ranges": {
            "published": {"threshold": [0.58, 0.73], "precision": [0.7225, 0.8537],
                          "recall_coverage": [0.00205, 0.00581], "seeds_precision_below_0_80": 13},
            "observed": {"threshold": [min(series("threshold")), max(series("threshold"))],
                         "precision": [min(series("precision")), max(series("precision"))],
                         "recall_coverage": [min(series("recall_coverage")), max(series("recall_coverage"))],
                         "seeds_precision_below_0_80": sum(r["precision"] < 0.80 for r in seed_rows)},
            "matches_published_rounding": None,  # filled by the exact range check below
        },
        "review_budget": {
            "definition": "Budget B = fraction of ACCEPTED pairs reviewed; policy = accepted pairs sorted by lowest cosine similarity (closest to threshold); B is same as random expected audit rate under uniform random review. Violation type = unordered pair of true topic labels for false accepts. This is a heuristic simulation, NOT an optimal likelihood-ratio monitor, NOT causal, duplicates across seeds are dependent.",
            "budgets": {}
        },
        "inputs_sha256": {
            "agnews_2000.csv": sha256(REPO / "data/real/agnews_2000.csv"),
            "embeddings_384.npy": sha256(REPO / "data/real/embeddings_384.npy"),
            "v3_real_validation.py": sha256(REPO / "v3_real_validation.py"),
        },
        "data_note": "sums over 21 seeds include overlapping held-out documents; treat as descriptive across the same data, not independent samples or a CI."
    }
    pooled = []
    for B in BUDGETS:
        rows_b = [r for r in audit_rows if r["budget"] == B]
        total_fp = sum(r["total_fp"] for r in rows_b)
        aud = sum(r["audited_fp"] for r in rows_b)
        entry = {"total_fp": total_fp, "audited_fp": aud, "overall_audit_recall": safe(aud / total_fp if total_fp else None),
                 "per_seed_audit_recall_min": min(r["overall_audit_recall"] for r in rows_b),
                 "per_seed_audit_recall_max": max(r["overall_audit_recall"] for r in rows_b),
                 "per_seed_n_below_B": sum(r["overall_audit_recall"] < B for r in rows_b),
                 "types": {}}
        for a, b in combinations(range(4), 2):
            tname = f"{TOPICS[a]}-{TOPICS[b]}"
            n = sum(r[f"{tname}_fp"] for r in rows_b); caught = sum(r[f"{tname}_audited"] for r in rows_b)
            entry["types"][tname] = {"fp": n, "audited": caught, "D": safe(caught / n if n else None),
                                     "random_expected_D": B}
            pooled.append({"budget": B, "type": tname, "fp": n, "audited": caught,
                           "D": safe(caught / n if n else None), "random_expected_D": B, "overall_audit_recall": safe(aud / total_fp)})
        summary["review_budget"]["budgets"][str(B)] = entry

    write_rows(OUT / "v3_review_budget_pooled_20261226.csv", pooled)
    chk = summary["reproduction_check_vs_published_21_seed_ranges"]
    obs, pub = chk["observed"], chk["published"]
    chk["matches_published_rounding"] = (
        abs(obs["threshold"][0] - pub["threshold"][0]) < 1e-9
        and abs(obs["threshold"][1] - pub["threshold"][1]) < 1e-9
        and abs(obs["precision"][0] - pub["precision"][0]) < 5e-5
        and abs(obs["precision"][1] - pub["precision"][1]) < 5e-5
        and abs(obs["recall_coverage"][0] - pub["recall_coverage"][0]) < 5e-6
        and abs(obs["recall_coverage"][1] - pub["recall_coverage"][1]) < 5e-6
        and obs["seeds_precision_below_0_80"] == pub["seeds_precision_below_0_80"]
    )
    (OUT / "v3_audit_summary_20261226.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Compact terminal summary for verification
    print("==== V3 audit visibility: compact summary ====")
    for k, v in summary["seed_metrics"].items():
        print(k, {kk: round(vv, 5) if isinstance(vv, float) else vv for kk, vv in v.items()})
    print("worst_topic_counts", summary["worst_topic_counts"])
    for n in TOPICS:
        print("topic_recall", n, {kk: round(vv, 6) for kk, vv in summary["topic_recall"][n].items()})
    for k, v in summary["length_groups_mean_across_seeds"].items():
        print("length", k, {kk: (round(vv, 6) if isinstance(vv, float) else vv) for kk, vv in v.items()})
    print("cross FAR", {k: {"events": v["false_accept_events_sum_over_seeds"], "unique": v["unique_false_accept_pairs"], "pooled": round(v["far_pooled"], 7)} for k, v in summary["cross_topic_far"].items()})
    for B, e in summary["review_budget"]["budgets"].items():
        print("B", B, "overall", round(e["overall_audit_recall"], 4), "belowB", e["per_seed_n_below_B"])
        print("   types", {t: (round(v["D"], 4) if v["D"] is not None else None) for t, v in e["types"].items()})
    print("wrote", OUT)


if __name__ == "__main__":
    main()
