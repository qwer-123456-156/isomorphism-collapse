# -*- coding: utf-8 -*-
"""Build the frozen 95-task ClassEval holdout with deterministic test splits."""
from __future__ import annotations

import hashlib
import json
import ast
from collections import Counter
from pathlib import Path

from classeval_common import (
    HERE,
    RAW_DATA,
    external_imports,
    required_method_names,
    sha256_file,
    sha256_text,
    split_methods,
    task_imports,
    test_class_methods,
)

OUT = HERE / "data" / "classeval_tasks_91.json"


def main() -> None:
    raw = json.loads(RAW_DATA.read_text(encoding="utf-8"))
    if len(raw) != 100:
        raise SystemExit(f"expected 100 ClassEval tasks, got {len(raw)}")
    raw.sort(key=lambda x: x["task_id"])
    eligible = []
    excluded = []
    for task in raw:
        malformed = []
        for field in ("skeleton", "test", "solution_code"):
            try:
                ast.parse(task[field])
            except Exception as exc:
                malformed.append({
                    "field": field,
                    "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                })
        if malformed:
            excluded.append({
                "task_id": task["task_id"],
                "class_name": task["class_name"],
                "reason": "malformed_source_code",
                "detail": malformed,
            })
            continue
        missing = external_imports(task)
        if missing:
            excluded.append({
                "task_id": task["task_id"],
                "class_name": task["class_name"],
                "reason": "missing_nonstandard_imports",
                "missing_imports": missing,
            })
            continue
        methods = test_class_methods(task["test"], task["test_classes"])
        try:
            split = split_methods(task["task_id"], methods)
        except Exception as exc:
            excluded.append({
                "task_id": task["task_id"],
                "class_name": task["class_name"],
                "reason": "insufficient_test_methods",
                "detail": str(exc),
            })
            continue
        if not any(m["side"] == "public" for m in split) or not any(m["side"] == "private" for m in split):
            raise SystemExit("split missing a side")
        try:
            req = required_method_names(task["skeleton"], task["class_name"])
        except Exception as exc:
            excluded.append({
                "task_id": task["task_id"],
                "class_name": task["class_name"],
                "reason": "skeleton_class_unusable",
                "detail": str(exc),
            })
            continue
        spec = task["skeleton"].strip()
        imports = task_imports(task)
        eligible.append({
            "task_id": task["task_id"],
            "task_index": len(eligible),
            "class_name": task["class_name"],
            "class_description": task["class_description"],
            "spec": spec,
            "spec_sha256": sha256_text(spec),
            "imports": imports,
            "skeleton": spec,
            "test_code": task["test"],
            "test_code_sha256": sha256_text(task["test"]),
            "test_classes": task["test_classes"],
            "test_methods": split,
            "n_tests": len(split),
            "n_public_tests": sum(m["side"] == "public" for m in split),
            "n_private_tests": sum(m["side"] == "private" for m in split),
            "required_methods": req,
            "source_solution": task["solution_code"],
            "source_solution_sha256": sha256_text(task["solution_code"]),
            "source_fields": sorted(task.keys()),
        })
    payload = {
        "dataset": "ClassEval",
        "source_url": "https://github.com/FudanSELab/ClassEval",
        "source_commit": "b65913a7980a8a59f77a1f2b97f7bca78c2d0909",
        "source_commit_date_utc": "2026-12-27T08:05:08Z",
        "source_license": "MIT",
        "source_file_sha256": sha256_file(RAW_DATA),
        "selection_rule": (
            "all 100 ClassEval tasks; exclude only tasks whose skeleton/solution/test "
            "imports are not available in the frozen standard-library-only environment; "
            "require >=6 unittest methods; split deterministically at method level "
            "with visible=max(2, floor(n/3)) and hidden=n-visible using SHA-256 "
            "of 'classeval-split|<task_id>|<test_class>|<test_method>'."
        ),
        "n_source_tasks": len(raw),
        "n_tasks": len(eligible),
        "n_excluded": len(excluded),
        "excluded": excluded,
        "test_split_seed": "stable-sha256-method-hash-v1",
        "public_rule": "visible gate; no candidate generation or selector prompt includes test code",
        "private_rule": "primary final label; all selected methods must pass",
        "tasks": eligible,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "n_source_tasks": payload["n_source_tasks"],
        "n_tasks": len(eligible),
        "n_excluded": len(excluded),
        "excluded_ids": [x["task_id"] for x in excluded],
        "task_sha256": sha256_text(OUT.read_text(encoding="utf-8")),
        "public_private": {
            "public_total": sum(t["n_public_tests"] for t in eligible),
            "private_total": sum(t["n_private_tests"] for t in eligible),
        },
        "test_count_distribution": dict(sorted(Counter(t["n_tests"] for t in eligible).items())),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
