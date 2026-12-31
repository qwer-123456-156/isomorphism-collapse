# -*- coding: utf-8 -*-
"""Audit exact task-id and normalized-spec overlap with prior Collu-Bench sets."""
from __future__ import annotations

import json
import re
from pathlib import Path

from classeval_common import HERE, sha256_text

OLD = [
    HERE.parent / "benchmark_pilot_collu_api_20261229" / "data" / "collu_selected_tasks.json",
    HERE.parent / "benchmark_pilot_collu_api_20261229_stage2" / "new_split_20261229" / "data" / "collu_newsplit_160.json",
    HERE.parent / "collu_fresh_holdout_20261230" / "data" / "collu_fresh_holdout_120.json",
]


def norm(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"[ \t]+", " ", text).strip()


def main() -> None:
    new = json.loads((HERE / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))["tasks"]
    old_rows = []
    for p in OLD:
        d = json.loads(p.read_text(encoding="utf-8"))
        for t in d["tasks"]:
            old_rows.append({
                "source": p.name,
                "task_key": t.get("task_key"),
                "task_id": t.get("task_id"),
                "spec_norm_sha256": sha256_text(norm(t.get("spec", ""))),
            })
    new_ids = {t["task_id"] for t in new}
    new_class = {t["class_name"] for t in new}
    new_spec_hashes = {sha256_text(norm(t["spec"])): t["task_id"] for t in new}
    old_keys = {str(r["task_key"]) for r in old_rows}
    id_overlap = sorted(new_ids & {str(r["task_id"]) for r in old_rows})
    key_overlap = sorted(new_ids & old_keys)
    class_overlap = sorted(new_class & {str(r["task_id"]) for r in old_rows})
    spec_overlap = [
        {"new_task_id": new_spec_hashes[r["spec_norm_sha256"]], "old_source": r["source"], "old_task_key": r["task_key"]}
        for r in old_rows if r["spec_norm_sha256"] in new_spec_hashes
    ]
    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "method": (
            "Compare ClassEval task IDs and class names with prior task_key/task_id values; "
            "compare exact normalized ClassEval spec SHA-256 with exact normalized Collu-Bench spec SHA-256. "
            "This is an exact-overlap audit, not a semantic duplicate detector."
        ),
        "old_sources": [str(p) for p in OLD],
        "n_new_tasks": len(new),
        "n_old_tasks": len(old_rows),
        "new_task_id_overlap": id_overlap,
        "new_task_key_overlap": key_overlap,
        "class_name_vs_old_task_id_overlap": class_overlap,
        "exact_normalized_spec_overlap": spec_overlap,
        "n_exact_spec_overlap": len(spec_overlap),
    }
    p = HERE / "results" / "overlap_audit.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(p),
        "n_new_tasks": len(new),
        "n_old_tasks": len(old_rows),
        "id_overlap": len(id_overlap),
        "key_overlap": len(key_overlap),
        "class_overlap": len(class_overlap),
        "exact_spec_overlap": len(spec_overlap),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
