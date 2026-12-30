# -*- coding: utf-8 -*-
"""Run a fully synthetic VerifyKit smoke test.

This is a mechanics demo only. It does NOT call models, run candidate code,
or create real review evidence. It leaves its temporary output in the system
temp directory and prints the path so you can inspect every generated file.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

KITROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KITROOT))

from verifykit.core import build_run, write_analysis, write_json  # noqa: E402


def answer(verdict: str) -> dict[str, str]:
    if verdict == "violates":
        return {
            "verdict": "violates",
            "failed_requirement": "The candidate must implement the stated function.",
            "counterexample": "A simple valid input exposes a wrong result.",
            "reason": "The code contradicts the explicit requirement on that input.",
        }
    if verdict == "satisfies":
        return {"verdict": "satisfies", "failed_requirement": "", "counterexample": "", "reason": "The stated requirement holds."}
    return {"verdict": "uncertain", "failed_requirement": "", "counterexample": "", "reason": "The statement leaves the intended behavior open."}


def main() -> int:
    items_path = KITROOT / "examples" / "smoke" / "items.jsonl"
    out = Path(tempfile.mkdtemp(prefix="verifykit-smoke-")) / "run"
    build_run(items_path, out, reviewers=["reviewer-a", "reviewer-b", "reviewer-c"], seed=20261230, experiment_name="synthetic-smoke")
    jobs = json.loads((out / "review_jobs.json").read_text(encoding="utf-8"))["jobs"]
    calls = json.loads((out / "call_manifest.json").read_text(encoding="utf-8"))["calls"]
    for job in jobs:
        # Item-specific mock answers: bad add -> violates; correct identity -> satisfies;
        # is_even item has a deliberate split for reviewer-a.
        if job["item_id"] == "smoke-add-1":
            verdict_for_all = "violates"
        elif job["item_id"] == "smoke-id-1":
            verdict_for_all = "satisfies"
        else:
            verdict_for_all = "violates"
        for call in calls:
            if call["job_token"] != job["job_token"]:
                continue
            verdict = verdict_for_all
            if job["item_id"] == "smoke-even-1" and call["reviewer"] == "reviewer-a" and job["order"] == "code_first":
                verdict = "uncertain"
            write_json(out / call["output_file"], answer(verdict))
    analysis = write_analysis(out)
    print(json.dumps({
        "demo": "synthetic mechanics only; not evidence",
        "output_dir": str(out),
        "candidate_level": analysis["candidate_level"],
        "task_level": analysis["task_level"],
        "calls": analysis["calls"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
