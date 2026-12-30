# -*- coding: utf-8 -*-
"""Evaluate contract-pilot candidates with the frozen L3 repaired tests."""
from __future__ import annotations

import collections
import csv
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
FRESH = HERE.parent / "collu_fresh_holdout_20261230"
NORM = HERE.parent / "collu_interface_normalization_20261230"
sys.path.insert(0, str(FRESH))
sys.path.insert(0, str(NORM))
from collu_common import execute_tests  # noqa: E402
import run_repair_sensitivity as repair  # noqa: E402


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def success(split_result: dict) -> bool:
    return split_result["status"] == "ok" and all(split_result["results"])


def main():
    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    tasks = {t["task_key"]: t for t in data["tasks"]}
    pools = load_json(HERE / "results" / "candidate_pools.json")["pools"]
    rules = load_json(NORM / "repair_rules.json")["rules"]
    labels = []
    task_rows = []
    status_counts = collections.Counter()
    for pool in pools:
        key = pool["task_key"]
        task = tasks[key]
        rule = rules[key]
        visible, hidden = repair.adjusted_tests(task, "L3_precision_edge")
        adapter = repair.adapter_code(task, rule, "L3_precision_edge")
        per_task = []
        for option in pool["options"]:
            code = option["code"] + "\n" + adapter
            vis = execute_tests(code, visible, timeout=8.0)
            hid = execute_tests(code, hidden, timeout=8.0)
            labels.append(
                {
                    "task_key": key,
                    "candidate_index": option["candidate_index"],
                    "source_models": ";".join(option["source_models"]),
                    "code_sha256": option["code_sha256"],
                    "visible_pass": success(vis),
                    "hidden_pass": success(hid),
                    "visible_status": vis["status"],
                    "hidden_status": hid["status"],
                    "visible_results": vis["results"],
                    "hidden_results": hid["results"],
                }
            )
            per_task.append(success(hid))
            status_counts[f"visible:{vis['status']}"] += 1
            status_counts[f"hidden:{hid['status']}"] += 1
        task_rows.append(
            {
                "task_key": key,
                "n_candidates": pool["n_options"],
                "hidden_pass_candidates": sum(per_task),
                "zero_pass": not any(per_task),
            }
        )

    labels_path = HERE / "results" / "generated_candidate_labels.json"
    labels_path.write_text(json.dumps(labels, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (HERE / "results" / "generated_candidate_labels.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        fields = [
            "task_key", "candidate_index", "source_models", "code_sha256",
            "visible_pass", "hidden_pass", "visible_status", "hidden_status",
        ]
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(labels)
    with (HERE / "results" / "generated_task_labels.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(task_rows[0].keys()))
        writer.writeheader()
        writer.writerows(task_rows)

    summary = {
        "experiment": "collu_contract_pilot_20261230",
        "label_source": "repair_sensitivity L3_precision_edge",
        "n_tasks": len(task_rows),
        "n_candidates": len(labels),
        "visible_pass_candidates": sum(1 for r in labels if r["visible_pass"]),
        "hidden_pass_candidates": sum(1 for r in labels if r["hidden_pass"]),
        "zero_pass_tasks": [r["task_key"] for r in task_rows if r["zero_pass"]],
        "task_hidden_class_distribution": dict(sorted(collections.Counter(
            r["hidden_pass_candidates"] for r in task_rows
        ).items())),
        "status_counts": dict(sorted(status_counts.items())),
        "candidate_labels": "results/generated_candidate_labels.json",
    }
    (HERE / "results" / "generated_labels_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
