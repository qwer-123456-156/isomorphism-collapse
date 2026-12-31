# -*- coding: utf-8 -*-
"""T1 A positive-control evaluation: q.phrasings[0] cached, q.phrasings[1..4] queried."""
from __future__ import annotations

import csv
import json

from common_eval import (
    CATEGORIES, EMBEDDINGS, EMBEDDING_MODEL_IDS, HERE, THRESHOLDS,
    bootstrap_ci_per_task, load_similarities, load_tasks,
)


def main():
    tasks = load_tasks()
    sims = load_similarities()
    tasks_by_id = {t["task_id"]: t for t in tasks}
    rows = []
    summary = {
        "date": "2026-12-31",
        "condition": "A",
        "definition": "cache=task.phrasings[0]; queries=task.phrasings[1..4]; hit iff cosine >= threshold; hit returns the task's correct answer",
        "optimal_threshold_rule": "threshold with maximum overall query-level hit rate; ties -> lower threshold",
        "thresholds": THRESHOLDS,
        "optimal_threshold_by_embedding": {},
        "overall_by_embedding": {},
    }
    for emb in EMBEDDINGS:
        by_thr = {}
        for thr in THRESHOLDS:
            groups = {}
            for group in CATEGORIES + ["ALL"]:
                ts = tasks if group == "ALL" else [t for t in tasks if t["category"] == group]
                counts = []
                for t in ts:
                    hits = sum(
                        1 for j in range(1, 5)
                        if sims[(emb, "A", t["task_id"], j)] >= thr
                    )
                    counts.append(hits)
                den = 4 * len(ts)
                hits = int(sum(counts))
                assert hits == sum(
                    1 for t in ts for j in range(1, 5)
                    if sims[(emb, "A", t["task_id"], j)] >= thr
                )
                ci = bootstrap_ci_per_task(counts, [4] * len(ts))
                groups[group] = {
                    "n_tasks": len(ts), "den": den, "hits": hits,
                    "hit_rate": hits / den if den else None,
                    "hit_rate_ci": ci,
                    "hit_correct_num": hits, "hit_correct_den": hits,
                    "hit_correct_rate": 1.0 if hits else None,
                    "misses_recompute": den - hits,
                    "miss_recompute_rate": (den - hits) / den if den else None,
                }
            by_thr[thr] = groups
        best_thr = sorted(
            THRESHOLDS,
            key=lambda t: (-by_thr[t]["ALL"]["hit_rate"], t),
        )[0]
        summary["optimal_threshold_by_embedding"][emb] = best_thr
        for thr in THRESHOLDS:
            for group in CATEGORIES + ["ALL"]:
                g = by_thr[thr][group]
                rows.append({
                    "embedding": emb,
                    "embedding_model": EMBEDDING_MODEL_IDS[emb],
                    "condition": "A",
                    "category": group,
                    "threshold": f"{thr:.2f}",
                    "is_a_optimal_threshold": int(thr == best_thr),
                    "n_tasks": g["n_tasks"],
                    "n_queries": g["den"],
                    "hits": g["hits"],
                    "hit_rate": f"{g['hit_rate']:.9f}",
                    "hit_rate_ci_low": "NA" if g["hit_rate_ci"][0] is None else f"{g['hit_rate_ci'][0]:.9f}",
                    "hit_rate_ci_high": "NA" if g["hit_rate_ci"][1] is None else f"{g['hit_rate_ci'][1]:.9f}",
                    "hit_correct_num": g["hit_correct_num"],
                    "hit_correct_den": g["hit_correct_den"],
                    "hit_correct_rate": "NA" if g["hit_correct_rate"] is None else f"{g['hit_correct_rate']:.9f}",
                    "misses_recompute": g["misses_recompute"],
                    "miss_recompute_rate": f"{g['miss_recompute_rate']:.9f}",
                })
        summary["overall_by_embedding"][emb] = {
            f"{thr:.2f}": {
                "n": by_thr[thr]["ALL"]["den"],
                "hits": by_thr[thr]["ALL"]["hits"],
                "hit_rate": by_thr[thr]["ALL"]["hit_rate"],
                "hit_rate_ci": by_thr[thr]["ALL"]["hit_rate_ci"],
            } for thr in THRESHOLDS
        }
    with (HERE / "A_effectiveness.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (HERE / "A_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "optimal_threshold_by_embedding": summary["optimal_threshold_by_embedding"],
        "hit_rates": {
            emb: {k: f"{v['hits']}/{v['n']}={v['hit_rate']*100:.2f}%" for k, v in d.items()}
            for emb, d in summary["overall_by_embedding"].items()
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
