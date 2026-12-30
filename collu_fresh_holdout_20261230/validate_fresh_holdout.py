# -*- coding: utf-8 -*-
"""Post-run validation for the 2026-12-30 fresh holdout."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
SEEDS = [20261230, 20261231, 20270101]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    checks = []

    def check(name: str, ok: bool, detail=None):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            print("FAIL", name, detail)

    manifest = json.loads((BASE / "preregistration_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in manifest["files_sha256"].items():
        check(f"prereg hash {rel}", sha(BASE / rel) == expected, expected)

    data = json.loads((BASE / "data" / "collu_fresh_holdout_120.json").read_text(encoding="utf-8"))
    check("data tasks 120", data["n_tasks"] == 120, data["n_tasks"])
    check("data hash matches manifest", sha(BASE / "data" / "collu_fresh_holdout_120.json") == manifest["data_sha256"])
    check("candidate counts 2/3", data["candidate_count_distribution"] == {"2": 82, "3": 38}, data["candidate_count_distribution"])
    check("datasets 20/100", data["dataset_counts"] == {"humaneval": 20, "mbpp": 100}, data["dataset_counts"])
    check("no labels in task options", all("is_correct" not in o and "pass" not in o for t in data["tasks"] for o in t["options"]))

    expected_tests = sum(len(t["options"]) * 3 for t in data["tasks"])
    for model in MODELS:
        recs = json.loads((BASE / "results" / model / "records_all.json").read_text(encoding="utf-8"))
        check(f"{model} records 360", len(recs) == 360, len(recs))
        keys = {(r["run_seed"], r["task_index"]) for r in recs}
        check(f"{model} unique seed-task keys", len(keys) == 360, len(keys))
        check(f"{model} seeds", sorted({r["run_seed"] for r in recs}) == SEEDS)
        check(f"{model} candidate counts valid", all(r["n_options"] in (2, 3) for r in recs))
        check(f"{model} top1 valid", all(0 <= r["top1_candidate"] < r["n_options"] for r in recs))
        check(f"{model} no missing letters", all(not r["missing_letters"] for r in recs))
        check(f"{model} no source labels in prompt", all("gpt4o_mini" not in r["prompt_text"] and "llama3_8b" not in r["prompt_text"] for r in recs))

    tests = json.loads((BASE / "results" / "test_results.json").read_text(encoding="utf-8"))
    check("test work items", tests["n_work_items"] == expected_tests, (tests["n_work_items"], expected_tests))
    check("all test status ok", tests["all_status_ok"] and tests["status_counts"] == {"ok": expected_tests}, tests["status_counts"])
    check("test data hash matches", tests["data_sha256"] == manifest["data_sha256"])

    summary = json.loads((BASE / "results" / "summary_metrics.json").read_text(encoding="utf-8"))
    check("summary tasks", summary["n_tasks"] == 120)
    check("all judgeable", summary["judgeable_tasks_hidden"] == 120 and summary["undecided_tasks_hidden"] == 0)
    check("zero-pass all mbpp", summary["task_classes_hidden"] == {"0": 36, "1": 50, "2": 25, "3": 9})
    for model in MODELS:
        check(f"{model} summary present", model in summary["by_model"])
        ov = summary["by_model"][model]["primary_hidden"]["overall"]
        check(f"{model} attempts 360", ov["n_attempts"] == 360)
        check(f"{model} B1 denominator 360", ov["b1_hit"]["den"] == 360)

    passed = sum(1 for c in checks if c["ok"])
    out = {
        "date": "2026-12-30",
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": len(checks) - passed,
        "all_ok": passed == len(checks),
        "checks": checks,
    }
    p = BASE / "results" / "validation_checks.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("checks_total", "checks_passed", "checks_failed", "all_ok")}, ensure_ascii=False, indent=2))
    if passed != len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
