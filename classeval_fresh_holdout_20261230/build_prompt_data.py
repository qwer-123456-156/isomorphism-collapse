# -*- coding: utf-8 -*-
"""Create the test-blind view used by candidate generation and selection."""
from __future__ import annotations

import json
from pathlib import Path

from classeval_common import HERE, TASKS_DATA, sha256_text

OUT = HERE / "data" / "classeval_prompts.json"


def main() -> None:
    data = json.loads(TASKS_DATA.read_text(encoding="utf-8"))
    rows = []
    for t in data["tasks"]:
        rows.append({
            "task_id": t["task_id"],
            "task_index": t["task_index"],
            "class_name": t["class_name"],
            "spec": t["spec"],
            "spec_sha256": t["spec_sha256"],
            "required_methods": t["required_methods"],
        })
    payload = {
        "dataset": data["dataset"],
        "source_commit": data["source_commit"],
        "source_tasks_file": TASKS_DATA.name,
        "source_tasks_file_sha256": sha256_text(TASKS_DATA.read_text(encoding="utf-8")),
        "note": "Test-blind view: no test code, test result, official solution, or source label is present.",
        "tasks": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "n_tasks": len(rows),
        "sha256": sha256_text(OUT.read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
