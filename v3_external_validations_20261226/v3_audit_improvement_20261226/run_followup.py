#!/usr/bin/env python3
"""Pre-registered follow-up: V3 audit visibility on new split seeds 43–62.

Does not modify the original V3 repository. The expected SHA-256 of the frozen
pre-registration is checked before any new-seed computation.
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
OLD_SEEDS = list(range(20)) + [42]
NEW_SEEDS = list(range(43, 63))
BUDGETS = [0.05, 0.10, 0.20, 0.30, 0.50]
PAIR_TYPES = [f"{TOPICS[a]}-{TOPICS[b]}" for a, b in combinations(range(4), 2)]
EXPECTED_PREREG_SHA = "d90ff705ebc362f800f7060fc25d6413b6565fe8b73026d9724a0b4d0205fec8"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_rows(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


def safe(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def mean(a):
    return float(sum(a) / len(a))


def main():
    prereg = HERE / "preregistration_new_seeds_43_62_20261226.md"
    got = sha256(prereg)
    if got != EXPECTED_PREREG_SHA:
        raise SystemExit(f"Pre-registration hash changed: {got} != {EXPECTED_PREREG_SHA}")
    print("pre-registration hash verified:", got)

    spec = importlib.util.spec_from_file_location("v3_real_original2", REPO / "v3_real_validation.py")
    v3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v3)
    data = v3.ensure_real_data()
    E, labels, texts = data["E"], data["labels"], data["texts"]
    N = len(E)

    # Fixed length quartile cutoffs (same definition as stage 1).
    lens = np.array([len(t.split()) for t in texts], dtype=float)
    alliu = np.triu_indices(N, 1)
    avall = (lens[alliu[0]] + lens[alliu[1]]) / 2.0
    lq = [float(x) for x in np.quantile(avall, [0.25, 0.50, 0.75])]
    ledges = [-math.inf, *lq, math.inf]

    # Global length weights *within each true topic*, for direct standardization.
    len_weights = {}
    for c, tn in enumerate(TOPICS):
        m = (labels[alliu[0]] == c) & (labels[alliu[1]] == c)
        av = avall[m]
        w = []
        for k in range(4):
            w.append(float(np.mean((av > ledges[k]) & (av <= ledges[k + 1]))))
        len_weights[tn] = w
        print("length weights", tn, [round(x, 4) for x in w], "global_same_pairs", int(m.sum()))

    def run(seeds, tag):
        seed_rows, topic_rows, length_detail = [], [], []
        audit_rows = []
        unique_fp = {t: set() for t in PAIR_TYPES}
        for seed in seeds:
            tr, te = train_test_split(np.arange(N), test_size=0.30, stratify=labels, random_state=seed)
            s_tr, y_tr = v3.pair_arrays(E, labels, tr)
            s_te, y_te = v3.pair_arrays(E, labels, te)
            th, _ = v3.calibrate_threshold(s_tr, y_tr, target_precision=0.80, min_hits=50)
            met = v3.evaluate_at(s_te, y_te, th)
            iu = np.triu_indices(len(te), 1)
            li, lj = labels[te][iu[0]], labels[te][iu[1]]
            same = li == lj
            acc = s_te >= th
            av = (lens[te][iu[0]] + lens[te][iu[1]]) / 2.0
            fpidx = np.where(acc & ~same)[0]
            for i in fpidx:
                ga, gb = sorted((int(te[iu[0][i]]), int(te[iu[1][i]])))
                gt = f"{TOPICS[min(int(li[i]), int(lj[i]))]}-{TOPICS[max(int(li[i]), int(lj[i]))]}"
                unique_fp[gt].add((ga, gb))

            trrow = {"seed": seed}
            topic_rec = {}
            for c, tn in enumerate(TOPICS):
                base = (li == c) & (lj == c)
                n = int(base.sum()); tp = int((acc & base).sum())
                rec = tp / n if n else None
                topic_rec[tn] = rec
                trrow[f"recall_{tn}"] = rec
                qs = []
                for k in range(4):
                    m = base & (av > ledges[k]) & (av <= ledges[k + 1])
                    qn = int(m.sum()); qtp = int((acc & m).sum())
                    qrec = qtp / qn if qn else None
                    qs.append(qrec)
                    length_detail.append({"set": tag, "seed": seed, "topic": tn, "quartile": k + 1,
                                           "same_n": qn, "same_tp": qtp, "same_recall": qrec})
                trrow[f"std_recall_{tn}"] = (sum(len_weights[tn][k] * qs[k] for k in range(4))
                                             if all(q is not None for q in qs) else None)
            worst = min(TOPICS, key=lambda x: topic_rec[x])
            trrow["worst_topic"] = worst
            trrow["worst_topic_recall"] = topic_rec[worst]
            trrow.update({"threshold": th, "accepted": met["predictions"], "tp": met["tp"],
                          "fp": met["fp"], "fn": met["fn"], "tn": met["tn"],
                          "precision": met["precision"], "recall_coverage": met["recall_coverage"],
                          "false_accept_conditional": met["false_accept_conditional"]})
            seed_rows.append(trrow); topic_rows.append(trrow.copy())

            # Budget simulation: accepted pairs only, lowest cosine first.
            accepted_idx = np.where(acc)[0]
            order = accepted_idx[np.argsort(s_te[accepted_idx], kind="stable")]
            for B in BUDGETS:
                k = int(round(B * len(accepted_idx)))
                picked = set(map(int, order[:k]))
                def caught(i):
                    return int(i) in picked
                audited_fp = int(sum(caught(i) for i in fpidx))
                row = {"seed": seed, "budget": B, "accepted_n": int(len(accepted_idx)),
                       "k_audited": k, "total_fp": int(len(fpidx)), "audited_fp": audited_fp,
                       "overall_audit_recall": safe(audited_fp / len(fpidx) if len(fpidx) else None)}
                for a, b in combinations(range(4), 2):
                    tn = f"{TOPICS[a]}-{TOPICS[b]}"
                    ids = [int(i) for i in fpidx if {int(li[i]), int(lj[i])} == {a, b}]
                    row[f"{tn}_fp"] = len(ids)
                    row[f"{tn}_audited"] = sum(caught(i) for i in ids)
                    row[f"{tn}_D"] = safe(sum(caught(i) for i in ids) / len(ids) if ids else None)
                audit_rows.append(row)
        return seed_rows, topic_rows, length_detail, audit_rows, {t: len(s) for t, s in unique_fp.items()}

    old_sr, old_tr, old_len, old_aud, old_unique = run(OLD_SEEDS, "old21")
    new_sr, new_tr, new_len, new_aud, new_unique = run(NEW_SEEDS, "new20")

    write_rows(OUT / "followup_old_topic_recall_std_20261226.csv", old_tr)
    write_rows(OUT / "followup_new_seed_metrics_20261226.csv", new_sr)
    write_rows(OUT / "followup_new_topic_recall_std_20261226.csv", new_tr)
    write_rows(OUT / "followup_within_topic_length_20261226.csv", old_len + new_len)
    write_rows(OUT / "followup_new_review_budget_by_seed_20261226.csv", new_aud)
    # --- evaluate pre-registered criteria on new seeds only ---
    def stat_new(key):
        v = [float(r[key]) for r in new_sr]
        return {"mean": mean(v), "min": min(v), "max": max(v), "median": statistics.median(v),
                "min_seed": NEW_SEEDS[v.index(min(v))], "max_seed": NEW_SEEDS[v.index(max(v))]}

    h1_count = sum(r["worst_topic"] == "Sci/Tech" for r in new_sr)
    mean_sci = mean([r["recall_Sci/Tech"] for r in new_sr])
    mean_world = mean([r["recall_World"] for r in new_sr])
    mean_business = mean([r["recall_Business"] for r in new_sr])
    h1a = h1_count >= 16
    h1b = mean_sci < 0.60 * mean_world and mean_sci < 0.60 * mean_business

    # H2 standardized mean on new; compare with world/business
    std_means = {t: mean([r[f"std_recall_{t}"] for r in new_sr]) for t in TOPICS}
    raw_means = {t: mean([r[f"recall_{t}"] for r in new_sr]) for t in TOPICS}
    h2 = std_means["Sci/Tech"] < std_means["World"] and std_means["Sci/Tech"] < std_means["Business"]
    h2_change = mean([r["std_recall_Sci/Tech"] - r["recall_Sci/Tech"] for r in new_sr])

    # H3 pooled new budgets; pre-registered B=10%.
    pooled_budgets = {}
    pooled_rows = []
    for B in BUDGETS:
        rb = [r for r in new_aud if r["budget"] == B]
        tfp = sum(r["total_fp"] for r in rb); aud = sum(r["audited_fp"] for r in rb)
        e = {"total_fp": tfp, "audited_fp": aud,
             "overall_audit_recall": safe(aud / tfp if tfp else None),
             "per_seed_audit_recall_min": min(r["overall_audit_recall"] for r in rb),
             "per_seed_audit_recall_max": max(r["overall_audit_recall"] for r in rb),
             "per_seed_n_below_B": sum(r["overall_audit_recall"] < B for r in rb), "types": {}}
        for tn in PAIR_TYPES:
            n = sum(r[f"{tn}_fp"] for r in rb); c = sum(r[f"{tn}_audited"] for r in rb)
            e["types"][tn] = {"fp": n, "audited": c, "D": safe(c / n if n else None), "random_expected_D": B}
            pooled_rows.append({"budget": B, "type": tn, "fp": n, "audited": c,
                                "D": safe(c / n if n else None), "random_expected_D": B,
                                "overall_audit_recall": safe(aud / tfp if tfp else None)})
        pooled_budgets[str(B)] = e
    b10 = pooled_budgets["0.1"]; wst = b10["types"]["World-Sci/Tech"]
    h3_events = wst["fp"]; h3_D = wst["D"]; h3_overall = b10["overall_audit_recall"]
    h3_status = ("insufficient_data" if h3_events < 12 else
                 "supported" if (h3_overall is not None and h3_overall > 0.10 and h3_D is not None and h3_D < 0.10)
                 else "not_reproduced")

    summary = {
        "generated": "2026-12-26",
        "preregistration_sha256": got,
        "preregistration_file": prereg.name,
        "new_seeds": NEW_SEEDS, "old_seeds": OLD_SEEDS,
        "length_quartile_cutoffs_wordcount": lq,
        "length_weights_within_topic": len_weights,
        "new20_seed_metrics": {k: stat_new(k) for k in ["threshold", "precision", "recall_coverage",
                                                         "false_accept_conditional", "accepted"]},
        "new20_topic_recall_raw": raw_means,
        "new20_topic_recall_standardized": std_means,
        "new20_worst_topic_counts": dict(Counter(r["worst_topic"] for r in new_sr)),
        "old21_cross_topic_unique_fp_pairs": old_unique,
        "new20_cross_topic_unique_fp_pairs": new_unique,
        "H1": {"criterion": "Sci/Tech lowest-recall topic in >=16/20 new seeds; mean Sci/Tech < .60*mean World and <.60*mean Business",
               "sci_lowest_count": h1_count, "mean_sci": mean_sci, "mean_world": mean_world, "mean_business": mean_business,
               "count_ok": h1a, "ratio_ok": h1b, "supported": bool(h1a and h1b)},
        "H2": {"criterion": "After direct standardization to within-topic global length-quartile weights on new20 seeds, mean Sci/Tech < mean World and < mean Business",
               "std_means": std_means, "raw_means": raw_means,
               "mean_std_minus_raw_SciTech": h2_change, "supported": bool(h2)},
        "H3": {"criterion_pre_registered": "At B=10% new seeds pooled: overall audit recall>10%, World-Sci/Tech D<10%, events>=12",
               "events_World_SciTech": h3_events, "D_World_SciTech": h3_D,
               "overall_audit_recall": h3_overall, "status": h3_status},
        "review_budget_new20_pooled": pooled_budgets,
        "note": "Same dataset, new split seeds; not external validation. Overlapping holdouts dependent. Only accepted pairs; heuristic lowest-cosine-first; descriptive, no p-values.",
    }
    write_rows(OUT / "followup_new_review_budget_pooled_20261226.csv", pooled_rows)
    (OUT / "followup_summary_20261226.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                       encoding="utf-8")

    print("\n=== PREREGISTERED NEW SEEDS 43–62 RESULTS ===")
    for k, v in summary["new20_seed_metrics"].items():
        print(k, {a: (round(b, 5) if isinstance(b, float) else b) for a, b in v.items()})
    print("raw topic means", {t: round(v, 6) for t, v in raw_means.items()})
    print("std topic means", {t: round(v, 6) for t, v in std_means.items()})
    print("worst-topic counts", summary["new20_worst_topic_counts"])
    print("H1", summary["H1"]); print("H2", summary["H2"]); print("H3", summary["H3"])
    print("pooled budget types:", {B: {k: (round(v["D"], 4) if v["D"] is not None else None) for k, v in e["types"].items()}
                                    for B, e in pooled_budgets.items()})
    print("wrote", OUT)


if __name__ == "__main__":
    main()
