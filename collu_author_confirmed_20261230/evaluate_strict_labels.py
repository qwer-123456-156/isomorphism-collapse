# -*- coding: utf-8 -*-
"""Recompute strict labels for old and generated candidates (no API calls)."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FRESH = ROOT / "collu_fresh_holdout_20261230"
PILOT = ROOT / "collu_contract_pilot_20261230"
sys.path.insert(0, str(HERE))
import strict_eval as se  # noqa: E402


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flatten(candidate_rows, path: Path):
    if not candidate_rows:
        return
    fields = list(candidate_rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(candidate_rows)


def main():
    started = time.time()
    contract_doc = load_json(HERE / "strict_contracts.json")
    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    all_tasks = {t["task_key"]: t for t in data["tasks"]}
    contracts = contract_doc["tasks"]
    old_tasks = [all_tasks[k] for k in contracts]

    old_labels = {}
    old_candidate_rows = []
    old_task_rows = []
    for task in old_tasks:
        key = task["task_key"]
        labels = se.labels_for_task(task, contract_doc)
        old_labels[key] = labels
        for option in task["options"]:
            ci = option["candidate_index"]
            lab = labels[ci]
            old_candidate_rows.append({
                "task_key": key,
                "candidate_index": ci,
                "source": option.get("source"),
                "source_model": option.get("source_model") or "",
                "code_sha256": option.get("code_sha256") or "",
                "return_type": contracts[key]["return_type"],
                "visible_pass": se.success(lab["visible"]),
                "hidden_pass": se.success(lab["hidden"]),
                "visible_status": lab["visible"]["status"],
                "hidden_status": lab["hidden"]["status"],
                "visible_results": json.dumps(lab["visible"]["results"]),
                "hidden_results": json.dumps(lab["hidden"]["results"]),
            })
        old_task_rows.append({
            "task_key": key,
            "fn_name": task["fn_name"],
            "return_type": contracts[key]["return_type"],
            "n_candidates": len(task["options"]),
            **{
                f"hidden_pass_candidates": sum(
                    se.success(labels[o["candidate_index"]]["hidden"])
                    for o in task["options"]
                ),
                "visible_pass_candidates": sum(
                    se.success(labels[o["candidate_index"]]["visible"])
                    for o in task["options"]
                ),
            },
        })

    old_task_summary = se.summarize_tasks(old_tasks, old_labels)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "old_candidate_labels.json").write_text(
        json.dumps(old_labels, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (HERE / "results" / "old_task_labels.json").write_text(
        json.dumps(old_task_summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    flatten(old_candidate_rows, HERE / "results" / "old_candidate_labels.csv")
    flatten(old_task_rows, HERE / "results" / "old_task_labels.csv")

    pool_doc = load_json(PILOT / "results" / "candidate_pools.json")
    pools = pool_doc["pools"]
    generated_tasks = []
    for pool in pools:
        task = dict(all_tasks[pool["task_key"]])
        task["options"] = pool["options"]
        generated_tasks.append(task)
    generated_labels = {}
    generated_candidate_rows = []
    generated_task_rows = []
    for task in generated_tasks:
        key = task["task_key"]
        labels = se.labels_for_task(task, contract_doc)
        generated_labels[key] = labels
        for option in task["options"]:
            ci = option["candidate_index"]
            lab = labels[ci]
            generated_candidate_rows.append({
                "task_key": key,
                "candidate_index": ci,
                "source_models": "+".join(option.get("source_models") or []),
                "code_sha256": option.get("code_sha256") or "",
                "return_type": contracts[key]["return_type"],
                "visible_pass": se.success(lab["visible"]),
                "hidden_pass": se.success(lab["hidden"]),
                "visible_status": lab["visible"]["status"],
                "hidden_status": lab["hidden"]["status"],
                "visible_results": json.dumps(lab["visible"]["results"]),
                "hidden_results": json.dumps(lab["hidden"]["results"]),
            })
        generated_task_rows.append({
            "task_key": key,
            "fn_name": task["fn_name"],
            "return_type": contracts[key]["return_type"],
            "n_candidates": len(task["options"]),
            "hidden_pass_candidates": sum(
                se.success(labels[o["candidate_index"]]["hidden"])
                for o in task["options"]
            ),
            "visible_pass_candidates": sum(
                se.success(labels[o["candidate_index"]]["visible"])
                for o in task["options"]
            ),
        })
    generated_task_summary = se.summarize_tasks(generated_tasks, generated_labels)
    (HERE / "results" / "generated_candidate_labels.json").write_text(
        json.dumps(generated_labels, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (HERE / "results" / "generated_task_labels.json").write_text(
        json.dumps(generated_task_summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    flatten(generated_candidate_rows, HERE / "results" / "generated_candidate_labels.csv")
    flatten(generated_task_rows, HERE / "results" / "generated_task_labels.csv")

    summary = {
        "experiment": "collu_author_confirmed_20261230",
        "description": (
            "Strict labels for the 35 project-owner-confirmed contracts. "
            "Old candidates from the fresh holdout and test-independent "
            "generated candidates from the contract pilot. No API calls."
        ),
        "contracts_sha256": sha(HERE / "strict_contracts.json"),
        "fresh_data_sha256": sha(FRESH / "data" / "collu_fresh_holdout_120.json"),
        "pilot_pools_sha256": sha(PILOT / "results" / "candidate_pools.json"),
        "evaluator_sha256": sha(HERE / "strict_eval.py"),
        "old_candidates": old_task_summary,
        "generated_candidates": generated_task_summary,
        "adapter_smoke_checks": se.assert_adapter_behavior(contract_doc),
        "seconds": round(time.time() - started, 3),
        "notes": [
            "mbpp/743 is excluded and not evaluated.",
            "Generated candidate pools exclude mbpp/285, mbpp/751, mbpp/777 because they had fewer than two distinct valid codes; their old candidates are still evaluated.",
            "No L2/L2b return-type leniency is used. Test-side mapping is applied only after a strict native-type check.",
            "Code is unchanged; tests use the three confirmed adjustments for mbpp/137, 626 and 742.",
            "Timeout/error labels count as failure, not pass.",
        ],
    }
    (HERE / "results" / "strict_labels_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("old", json.dumps(old_task_summary, ensure_ascii=False))
    print("generated", json.dumps(generated_task_summary, ensure_ascii=False))
    print("seconds", summary["seconds"])


if __name__ == "__main__":
    main()
