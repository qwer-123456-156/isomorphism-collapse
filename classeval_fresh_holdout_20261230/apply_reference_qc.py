# -*- coding: utf-8 -*-
"""Remove reference-QC failures from the task file without changing test semantics."""
from __future__ import annotations

import json
from pathlib import Path

from classeval_common import HERE, sha256_file, sha256_text

IN = HERE / "data" / "classeval_tasks_91.json"
QC = HERE / "results" / "reference_qc_91.json"
OUT = HERE / "data" / "classeval_tasks_87.json"

REASONS = {
    "ClassEval_17": "reference dependency on current clock; fixed 2024 upcoming-event tests are time-dependent",
    "ClassEval_25": "tests depend on cookies.json written by another test class; split groups are order-dependent",
    "ClassEval_31": "official test requires exact equality for a float 4e-16 away under the official solution",
    "ClassEval_51": "official solution uses numpy.mat, removed in the frozen NumPy 2.x environment",
}


def main() -> None:
    data = json.loads(IN.read_text(encoding="utf-8"))
    qc = json.loads(QC.read_text(encoding="utf-8"))
    qc_by_id = {r["task_id"]: r for r in qc["results"]}
    failed_ids = sorted(r["task_id"] for r in qc["results"] if not r["reference_passed"])
    if set(failed_ids) != set(REASONS):
        raise SystemExit(f"reference-QC failure set changed: {failed_ids}")
    kept = []
    excluded = []
    for t in data["tasks"]:
        if t["task_id"] in REASONS:
            excluded.append({
                "task_id": t["task_id"],
                "class_name": t["class_name"],
                "reason": REASONS[t["task_id"]],
                "qc_result": qc_by_id[t["task_id"]],
            })
            continue
        t = dict(t)
        t["task_index"] = len(kept)
        kept.append(t)
    payload = dict(data)
    payload["n_tasks_before_reference_qc"] = data["n_tasks"]
    payload["n_reference_qc_excluded"] = len(excluded)
    payload["reference_qc_excluded"] = excluded
    payload["n_tasks"] = len(kept)
    payload["tasks"] = kept
    payload["reference_qc_rule"] = (
        "Exclude any task whose pinned official solution fails any frozen public/private "
        "test group; do not repair tests, code, or floating comparisons."
    )
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "n_tasks": len(kept),
        "excluded": failed_ids,
        "out_sha256": sha256_text(OUT.read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
