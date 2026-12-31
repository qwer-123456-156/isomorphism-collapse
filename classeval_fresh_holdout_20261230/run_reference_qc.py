# -*- coding: utf-8 -*-
"""Run the official ClassEval solutions against the frozen public/private splits."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from classeval_common import HERE, TASKS_DATA, run_test_group, sha256_file

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(TASKS_DATA))
    ap.add_argument("--out", default=str(HERE / "results" / "reference_qc_87.json"))
    args = ap.parse_args()
    data_path = Path(args.data)
    out_path = Path(args.out)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    results = []
    for i, task in enumerate(tasks):
        row = {"task_id": task["task_id"], "task_index": task["task_index"], "groups": {}}
        for side in ("public", "private"):
            methods = [m for m in task["test_methods"] if m["side"] == side]
            workdir = HERE / "workdirs" / "reference" / f"t{task['task_index']:03d}_{side}"
            res = run_test_group(task, task["source_solution"], methods, workdir, timeout_seconds=60.0)
            row["groups"][side] = {
                "status": res["status"],
                "reason": res["reason"],
                "timed_out": res["timed_out"],
                "returncode": res["returncode"],
                "result": res["result"],
                "tests_run": res["result"]["tests_run"] if res["result"] else None,
            }
        row["reference_passed"] = all(
            row["groups"][s]["status"] == "pass" for s in ("public", "private")
        )
        results.append(row)
        print(
            f"[{i+1}/{len(tasks)}] {task['task_id']} reference_passed={row['reference_passed']} "
            f"public={row['groups']['public']['status']} private={row['groups']['private']['status']}",
            flush=True,
        )
    payload = {
        "dataset": data["dataset"],
        "source_commit": data["source_commit"],
        "tasks_file_sha256": sha256_file(data_path),
        "n_tasks": len(tasks),
        "n_reference_passed": sum(r["reference_passed"] for r in results),
        "n_reference_failed": sum(not r["reference_passed"] for r in results),
        "results": results,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("n_tasks", "n_reference_passed", "n_reference_failed")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
