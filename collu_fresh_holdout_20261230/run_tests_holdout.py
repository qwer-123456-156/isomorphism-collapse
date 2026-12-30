# -*- coding: utf-8 -*-
"""Execute visible, hidden, and full official tests for every fresh-holdout candidate.

This script is separate from the selector runner. It writes only test results;
the selector records are already frozen and contain no test information.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED_DATA_SHA256 = "22f8a38b63a39f0569c0c91f52ea0d41957faeefbe1c1b29e365616ac603aebf"
sys.path.insert(0, str(HERE))
from collu_common import execute_tests  # noqa: E402


def full_tests_of(task: dict) -> list[str]:
    n = len(task["visible_tests"]) + len(task["hidden_tests"])
    full = [None] * n
    for i, t in zip(task["visible_test_indices"], task["visible_tests"]):
        full[int(i)] = t
    for i, t in zip(task["hidden_test_indices"], task["hidden_tests"]):
        full[int(i)] = t
    if any(x is None for x in full):
        raise RuntimeError(f"cannot reconstruct full test list for {task['task_key']}")
    return full


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data" / "collu_fresh_holdout_120.json"))
    ap.add_argument("--out", default=str(HERE / "results" / "test_results.json"))
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    data_path = Path(args.data)
    data_sha = hashlib.sha256(data_path.read_bytes()).hexdigest()
    if data_sha != EXPECTED_DATA_SHA256:
        raise SystemExit(f"data SHA mismatch: {data_sha} != {EXPECTED_DATA_SHA256}")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    work = []
    for task in tasks:
        full = full_tests_of(task)
        for opt in task["options"]:
            for split, tests in (
                ("visible", task["visible_tests"]),
                ("hidden", task["hidden_tests"]),
                ("full", full),
            ):
                work.append({
                    "task_index": task["task_index"],
                    "task_key": task["task_key"],
                    "candidate_index": opt["candidate_index"],
                    "code_sha256": opt["code_sha256"],
                    "split": split,
                    "code": opt["code"],
                    "tests": tests,
                    "setup": task["test_setup_code"],
                })
    print(f"test work items: {len(work)} for {len(tasks)} tasks", flush=True)
    results = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(execute_tests, w["code"], w["tests"], w["setup"], args.timeout): w
            for w in work
        }
        done = 0
        for f in as_completed(futs):
            w = futs[f]
            try:
                rr = f.result()
            except Exception as e:
                rr = {"results": [False] * len(w["tests"]), "status": "error", "returncode": None, "stderr_tail": repr(e)[-500:]}
            key = f"{w['task_index']}:{w['candidate_index']}"
            results.setdefault(key, {})[w["split"]] = rr
            done += 1
            if done % 50 == 0 or done == len(work):
                print(f"tests {done}/{len(work)} elapsed {time.time()-t0:.1f}s", flush=True)

    status_counts = collections.Counter()
    all_ok = True
    for key, splits in results.items():
        for split, rr in splits.items():
            status_counts[rr.get("status")] += 1
            if rr.get("status") != "ok":
                all_ok = False
    out = {
        "experiment": "collu_fresh_holdout_20261230",
        "date": "2026-12-30",
        "data_file": str(args.data),
        "data_sha256": data_sha,
        "n_tasks": len(tasks),
        "n_candidates": sum(len(t["options"]) for t in tasks),
        "n_work_items": len(work),
        "timeout": args.timeout,
        "workers": args.workers,
        "seconds": time.time() - t0,
        "status_counts": dict(status_counts),
        "all_status_ok": all_ok,
        "results": results,
        "note": "Visible tests are gate-only. Hidden tests are the primary final-evaluation labels. Full tests are a secondary sensitivity check. No human review.",
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("n_tasks", "n_candidates", "n_work_items", "seconds", "status_counts", "all_status_ok")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
