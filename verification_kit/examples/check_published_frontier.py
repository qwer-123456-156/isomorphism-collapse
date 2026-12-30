# -*- coding: utf-8 -*-
"""Reproduce the published 19-item gate-leak category counts with VerifyKit.

Read-only compatibility check: it reads the published review data, builds a new
VerifyKit run in a temporary directory, copies the existing answer JSON into the
new layout, and asserts the generic analyzer reproduces A=15/B=4/C=0 and
task-level A=14/B=3/C=0. It does not call any model or modify the published data.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

KITROOT = Path(__file__).resolve().parents[1]
REPO = KITROOT.parent
SOURCE = REPO / "gate_leak_frontier_review_20261230"
sys.path.insert(0, str(KITROOT))

from verifykit.core import build_run, write_analysis  # noqa: E402


def main() -> int:
    blind = json.loads((SOURCE / "blind_items.json").read_text(encoding="utf-8"))["items"]
    published = json.loads((SOURCE / "results" / "review_analysis.json").read_text(encoding="utf-8"))
    task_by_item = {it["blind_id"]: it["task_key"] for it in published["items"]}
    items = [
        {
            "item_id": x["blind_id"],
            "task_id": task_by_item[x["blind_id"]],
            "problem_statement": x["problem_statement"],
            "candidate_code": x["candidate_code"],
        }
        for x in blind
    ]
    tmp = Path(tempfile.mkdtemp(prefix="verifykit-frontier-check-"))
    try:
        items_path = tmp / "items.jsonl"
        items_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n", encoding="utf-8")
        run = tmp / "run"
        reviewers = ["kimi-k3.1-pro", "qwen4-max", "deepseek-v4-pro"]
        build_run(items_path, run, reviewers, seed=20261230, experiment_name="gate_leak_frontier_compat_check")
        old_jobs = json.loads((SOURCE / "review_jobs.json").read_text(encoding="utf-8"))["jobs"]
        old_token = {(j["blind_id"], j["order"]): j["job_token"] for j in old_jobs}
        calls = json.loads((run / "call_manifest.json").read_text(encoding="utf-8"))["calls"]
        for call in calls:
            token = old_token[(call["item_id"], call["order"])]
            src = SOURCE / "results" / "raw" / call["reviewer"] / f"{token}.json"
            dst = run / call["output_file"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
        analysis = write_analysis(run)
        expected_items = {"A": 15, "B": 4, "C": 0}
        expected_tasks = {"A": 14, "B": 3, "C": 0}
        got_items = analysis["candidate_level"]["category_counts"]
        got_tasks = analysis["task_level"]["category_counts"]
        assert got_items == expected_items, (got_items, expected_items)
        assert got_tasks == expected_tasks, (got_tasks, expected_tasks)
        published_categories = {it["blind_id"]: it["strong_category"] for it in published["items"]}
        got_categories = {it["item_id"]: it["category"] for it in analysis["items"]}
        assert got_categories == published_categories
        print(json.dumps({"candidate_level": got_items, "task_level": got_tasks, "same_item_categories": True, "note": "Read-only compatibility check with the published 19-item review; this is not new evidence."}, ensure_ascii=False, indent=2))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
