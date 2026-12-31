# -*- coding: utf-8 -*-
"""Offline, author-side extraction of full failure evidence for zero-pass tasks.

This script only reads the frozen ClassEval-holdout artifacts and re-executes
the already frozen candidates against the already frozen test split. It does
not call any model API and does not modify the primary experiment files.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "classeval_fresh_holdout_20261230"
sys.path.insert(0, str(PARENT))
from classeval_common import run_test_group  # noqa: E402

RAW = HERE / "raw"
RESULTS = HERE / "results"
WORK = HERE / "workdirs"


def parse_failure_headers(stdout: str) -> list[str]:
    return [
        line.strip()
        for line in stdout.splitlines()
        if line.startswith("FAIL: ") or line.startswith("ERROR: ")
    ]


def run_audit_group(task: dict, code: str, methods: list[dict], workdir: Path, timeout: float) -> dict:
    """Re-run exactly the frozen candidate+tests, retaining full stdout/stderr."""
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    # Use the same runner and environment as the primary evaluation, but capture
    # full stdout (the parent helper truncates to its last 2000 chars).
    payload = [[m["test_class"], m["test_method"]] for m in methods]
    full_source = (
        "# -*- coding: utf-8 -*-\n"
        + "\n".join(task.get("imports") or [])
        + "\n\n# ---- candidate code (do not modify) ----\n"
        + code
        + "\n\n# ---- frozen ClassEval tests (do not modify) ----\n"
        + task["test_code"]
        + "\n"
    )
    candidate_path = workdir / "candidate_under_test.py"
    candidate_path.write_text(full_source, encoding="utf-8")
    env = {
        "SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"),
        "PATH": os.environ.get("PATH", r"C:\Windows\System32"),
        "TEMP": str(workdir),
        "TMP": str(workdir),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONHASHSEED": "0",
    }
    cmd = [
        sys.executable, "-I", str(PARENT / "run_selected_tests.py"),
        str(candidate_path.resolve()), json.dumps(payload, ensure_ascii=False),
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=str(workdir.resolve()), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
        return {
            "timed_out": False, "returncode": proc.returncode,
            "stdout": proc.stdout, "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        def dec(v):
            if v is None:
                return ""
            return v.decode("utf-8", errors="replace") if isinstance(v, bytes) else v
        return {
            "timed_out": True, "returncode": None,
            "stdout": dec(exc.stdout), "stderr": dec(exc.stderr),
        }


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    plan = json.loads((PARENT / "model_plan.json").read_text(encoding="utf-8"))
    tasks = {
        t["task_id"]: t
        for t in json.loads((PARENT / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))["tasks"]
    }
    pools = {
        p["task_id"]: p
        for p in json.loads((PARENT / "results" / "candidate_pools.json").read_text(encoding="utf-8"))["pools"]
    }
    frozen_tests = json.loads((PARENT / "results" / "test_results.json").read_text(encoding="utf-8"))["results"]
    frozen_by = {(r["task_id"], r["candidate_index"]): r for r in frozen_tests}
    with (PARENT / "results" / "zero_pass_tasks.csv").open(encoding="utf-8") as fh:
        zero_rows = list(csv.DictReader(fh))
    zero_ids = [r["task_id"] for r in zero_rows]
    timeout = float(plan["test_group_timeout_seconds"])
    evidence = []
    raw_index = []
    mismatches = []

    for tid in zero_ids:
        task = tasks[tid]
        pool = pools[tid]
        for ci, cand in enumerate(pool["options"]):
            frozen = frozen_by[(tid, ci)]
            row = {
                "task_id": tid, "task_index": pool["task_index"],
                "class_name": pool["class_name"], "candidate_index": ci,
                "generator_model": cand["generator_model"],
                "code_sha256": cand["code_sha256"],
                "sides": {},
            }
            for side, frozen_key in (("public", "G_public"), ("private", "L_private")):
                methods = [m for m in task["test_methods"] if m["side"] == side]
                wd = WORK / f"{tid}_c{ci}_{side}"
                res = run_audit_group(task, cand["code"], methods, wd, timeout)
                marker_present = "__CLASSEVAL_RESULT__" in res["stdout"]
                # Mirror the primary evaluator: timeout, non-zero exit, or failure
                # to import/run the candidate (no unittest result marker) is fail.
                status = "pass" if (
                    res["returncode"] == 0 and res["timed_out"] is False and marker_present
                ) else "fail"
                result_obj = None
                for line in res["stdout"].splitlines():
                    if line.startswith("__CLASSEVAL_RESULT__"):
                        try:
                            result_obj = json.loads(line[len("__CLASSEVAL_RESULT__"):])
                        except Exception:
                            pass
                if status != frozen["labels"][frozen_key]:
                    mismatches.append({
                        "task_id": tid, "candidate_index": ci, "side": side,
                        "frozen": frozen["labels"][frozen_key], "rerun": status,
                        "timed_out": res["timed_out"], "returncode": res["returncode"],
                    })
                failures = parse_failure_headers(res["stdout"])
                raw_path = RAW / f"{tid}_c{ci}_{side}.json"
                raw_path.write_text(json.dumps({
                    **{k: v for k, v in row.items() if k != "sides"},
                    "side": side, "status": status,
                    "timed_out": res["timed_out"], "returncode": res["returncode"],
                    "result": result_obj, "stdout": res["stdout"], "stderr": res["stderr"],
                    "frozen_label": frozen["labels"][frozen_key],
                }, ensure_ascii=False, indent=2), encoding="utf-8")
                row["sides"][side] = {
                    "status": status, "timed_out": res["timed_out"],
                    "returncode": res["returncode"], "result": result_obj,
                    "failure_headers": failures,
                    "raw_path": str(raw_path.relative_to(HERE)),
                }
                raw_index.append({
                    "task_id": tid, "candidate_index": ci, "side": side,
                    "raw_path": str(raw_path.relative_to(HERE)),
                    "failure_headers": failures,
                })
            evidence.append(row)
            print(tid, ci, row["sides"]["public"]["status"], row["sides"]["private"]["status"], flush=True)

    with (RESULTS / "failure_evidence.jsonl").open("w", encoding="utf-8") as f:
        for row in evidence:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with (RESULTS / "failure_evidence_raw_index.json").open("w", encoding="utf-8") as f:
        json.dump(raw_index, f, ensure_ascii=False, indent=2)
    summary = {
        "experiment": "classeval_zero_pass_audit_20261231",
        "status": "OFFLINE_FAILURE_EVIDENCE_EXTRACTED",
        "n_tasks": len(zero_ids),
        "n_candidates": len(evidence),
        "n_test_groups_rerun": 2 * len(evidence),
        "label_mismatches_vs_frozen": mismatches,
        "status_counts": {
            "public": dict(Counter(r["sides"]["public"]["status"] for r in evidence)),
            "private": dict(Counter(r["sides"]["private"]["status"] for r in evidence)),
        },
        "tasks_with_no_failure_headers": [
            r["task_id"] for r in evidence
            if not r["sides"]["private"]["failure_headers"]
        ],
        "note": "No API calls; only frozen candidates, tests, spec and label records were used.",
    }
    (RESULTS / "failure_evidence_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if mismatches:
        raise SystemExit("Frozen-label mismatch found; semantic audit must stop and report before continuing.")


if __name__ == "__main__":
    main()
