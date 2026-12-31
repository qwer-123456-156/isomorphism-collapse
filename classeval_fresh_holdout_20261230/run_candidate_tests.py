# -*- coding: utf-8 -*-
"""Run frozen public/private tests on frozen candidate pools; no API calls."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from classeval_common import HERE, run_test_group, sha256_text

PLAN = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
POOLS = json.loads((HERE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))
TASKS = json.loads((HERE / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))["tasks"]
OUT = HERE / "results" / "test_results.json"
SEAL = HERE / "results" / "selection_frozen.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit-tasks", type=int, default=0)
    ap.add_argument("--skip-selection-seal", action="store_true")
    args = ap.parse_args()
    pools = POOLS["pools"]
    if args.limit_tasks:
        pools = pools[: args.limit_tasks]
    if not args.skip_selection_seal and not args.dry_run and not SEAL.exists():
        raise SystemExit(f"selection seal missing: {SEAL}")

    tasks_by_id = {t["task_id"]: t for t in TASKS}
    if args.dry_run:
        missing_dirs = []
        for pool in pools:
            for ci in range(pool["n_options"]):
                for side in ("public", "private"):
                    wd = HERE / "workdirs" / "eval" / (
                        f"t{pool['task_index']:03d}_c{ci}_{side}"
                    )
                    if not wd.is_dir():
                        missing_dirs.append(str(wd))
        print(json.dumps({
            "n_pool_tasks": len(pools),
            "planned_test_groups": sum(2 * p["n_options"] for p in pools),
            "timeout_seconds_per_group": PLAN["test_group_timeout_seconds"],
            "missing_workdirs": len(missing_dirs),
            "first_missing": missing_dirs[:3],
        }, ensure_ascii=False, indent=2))
        return

    rows = []
    for pool in pools:
        task = tasks_by_id[pool["task_id"]]
        for ci, cand in enumerate(pool["options"]):
            row = {
                "task_id": pool["task_id"],
                "task_index": pool["task_index"],
                "class_name": pool["class_name"],
                "candidate_index": ci,
                "code_sha256": cand["code_sha256"],
                "generator_model": cand["generator_model"],
                "groups": {},
            }
            for side in ("public", "private"):
                methods = [m for m in task["test_methods"] if m["side"] == side]
                wd = HERE / "workdirs" / "eval" / (
                    f"t{pool['task_index']:03d}_c{ci}_{side}"
                )
                res = run_test_group(
                    task,
                    cand["code"],
                    methods,
                    wd,
                    timeout_seconds=float(PLAN["test_group_timeout_seconds"]),
                )
                row["groups"][side] = {
                    "status": res["status"],
                    "reason": res["reason"],
                    "timed_out": res["timed_out"],
                    "returncode": res["returncode"],
                    "result": res["result"],
                    "stderr_tail": res["stderr_tail"],
                    "stdout_tail": res["stdout_tail"],
                }
            g = row["groups"]
            if all(g[s]["status"] == "pass" for s in ("public", "private")):
                full = "pass"
            elif any(g[s]["status"] == "fail" for s in ("public", "private")):
                full = "fail"
            else:
                full = "undecided"
            row["labels"] = {
                "G_public": g["public"]["status"],
                "L_private": g["private"]["status"],
                "F_full": full,
            }
            rows.append(row)
            print(
                f"{pool['task_id']} c{ci} G={row['labels']['G_public']} "
                f"L={row['labels']['L_private']} F={full}",
                flush=True,
            )

    by_task = {}
    for row in rows:
        by_task.setdefault(row["task_id"], []).append(row)
    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "pools_sha256": sha256_text((HERE / "results" / "candidate_pools.json").read_text(encoding="utf-8")),
        "selection_seal_sha256": sha256_text(SEAL.read_text(encoding="utf-8")) if SEAL.exists() else None,
        "n_tasks": len(pools),
        "n_candidates": len(rows),
        "label_counts": {
            "public": dict(Counter(r["labels"]["G_public"] for r in rows)),
            "private": dict(Counter(r["labels"]["L_private"] for r in rows)),
            "full": dict(Counter(r["labels"]["F_full"] for r in rows)),
        },
        "task_class_counts": dict(Counter(
            str(sum(r["labels"]["L_private"] == "pass" for r in rs))
            for rs in by_task.values()
        )),
        "results": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "n_tasks": len(pools),
        "n_candidates": len(rows),
        "label_counts": payload["label_counts"],
        "task_class_counts": payload["task_class_counts"],
        "sha256": sha256_text(OUT.read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
