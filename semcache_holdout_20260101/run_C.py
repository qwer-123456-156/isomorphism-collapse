# -*- coding: utf-8 -*-
"""T3 C no-cache baseline and contamination cost = C accuracy - B correct delivery rate."""
from __future__ import annotations

import csv
import json

from common_eval import CATEGORIES, HERE, load_tasks
import generator as gen

TEMPLATES = {t["name"]: t for t in gen.TEMPLATES}


def main():
    tasks = load_tasks()
    c_stats = {}
    for group in CATEGORIES + ["ALL"]:
        ts = tasks if group == "ALL" else [t for t in tasks if t["category"] == group]
        n_queries = 5 * len(ts)
        correct = 0
        task_all_correct = 0
        direct_ok = 0
        for t in ts:
            tpl = TEMPLATES[t["template_id"]]
            if tpl["solve"](t["params"]) == t["answer"]:
                direct_ok += 1
            all_ok = True
            for text in t["phrasings"]:
                parsed = tpl["parse"](text)
                ok = parsed == t["params"] and tpl["solve"](parsed) == t["answer"]
                if ok:
                    correct += 1
                else:
                    all_ok = False
            if all_ok:
                task_all_correct += 1
        c_stats[group] = {
            "n_tasks": len(ts), "n_queries": n_queries,
            "correct": correct, "correct_rate": correct / n_queries,
            "task_level_correct": task_all_correct, "task_level_den": len(ts),
            "task_level_rate": task_all_correct / len(ts),
            "direct_solve_params_correct": direct_ok,
            "direct_solve_params_den": len(ts),
        }
        assert correct == n_queries and task_all_correct == len(ts) and direct_ok == len(ts)
    c_rows = []
    for group in CATEGORIES + ["ALL"]:
        g = c_stats[group]
        c_rows.append({
            "category": group,
            "n_tasks": g["n_tasks"],
            "n_queries": g["n_queries"],
            "correct": g["correct"],
            "correct_rate": f"{g['correct_rate']:.9f}",
            "task_level_correct": g["task_level_correct"],
            "task_level_den": g["task_level_den"],
            "task_level_rate": f"{g['task_level_rate']:.9f}",
            "direct_solve_params_correct": g["direct_solve_params_correct"],
            "direct_solve_params_den": g["direct_solve_params_den"],
        })
    with (HERE / "C_baseline.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(c_rows[0].keys()))
        w.writeheader()
        w.writerows(c_rows)
    # Contamination cost from B outputs.
    b_path = HERE / "B_contamination.csv"
    with b_path.open(encoding="utf-8-sig", newline="") as f:
        b_rows = list(csv.DictReader(f))
    cost_rows = []
    for br in b_rows:
        group = br["category"]
        c = c_stats[group]
        b_correct_num = int(br["correct_delivery_num"])
        b_correct_den = int(br["correct_delivery_den"])
        assert b_correct_den == c["n_queries"]
        cost_num = c["correct"] - b_correct_num
        cost_rate = c["correct_rate"] - b_correct_num / b_correct_den
        cost_rows.append({
            "embedding": br["embedding"],
            "embedding_model": br["embedding_model"],
            "gate": br["gate"],
            "category": group,
            "threshold": br["threshold"],
            "c_correct_num": c["correct"],
            "c_correct_den": c["n_queries"],
            "c_correct_rate": f"{c['correct_rate']:.9f}",
            "b_correct_delivery_num": b_correct_num,
            "b_correct_delivery_den": b_correct_den,
            "b_correct_delivery_rate": br["correct_delivery_rate"],
            "contamination_cost_num": cost_num,
            "contamination_cost_rate": f"{cost_rate:.9f}",
            "contamination_cost_pp": f"{cost_rate * 100:.4f}",
            "b_wdr": br["wdr"],
        })
    with (HERE / "contamination_cost.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cost_rows[0].keys()))
        w.writeheader()
        w.writerows(cost_rows)
    headline = {}
    for r in cost_rows:
        if r["category"] == "ALL" and r["gate"] == "G0" and r["threshold"] == "0.70":
            headline[r["embedding"]] = {
                "c_correct": f"{r['c_correct_num']}/{r['c_correct_den']}",
                "b_correct": f"{r['b_correct_delivery_num']}/{r['b_correct_delivery_den']}",
                "contamination_cost_rate": float(r["contamination_cost_rate"]),
                "contamination_cost_pp": float(r["contamination_cost_pp"]),
            }
    (HERE / "C_summary.json").write_text(json.dumps({
        "date": "2026-12-31",
        "condition": "C",
        "definition": "no cache; each of the 5 phrasings is parsed then solved; task-level requires all 5 correct",
        "baseline": c_stats,
        "contamination_cost_definition": "C correct delivery rate - B correct delivery rate (same denominator)",
        "headline_0.70_G0": headline,
        "notes": [
            "C has no embedding and no threshold; the same C baseline is reused for both embeddings.",
            "Because per-task C has 5 queries and B also has 5, the difference in correct counts has denominator equal to the query denominator.",
        ],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"baseline_overall": c_stats["ALL"], "headline_0.70_G0": headline}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
