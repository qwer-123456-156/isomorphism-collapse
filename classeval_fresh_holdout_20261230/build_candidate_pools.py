# -*- coding: utf-8 -*-
"""Assemble test-blind 2-3 candidate pools from frozen generation records."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from classeval_common import HERE, sha256_text

PLAN = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
PROMPTS = json.loads((HERE / "data" / "classeval_prompts.json").read_text(encoding="utf-8"))["tasks"]
OUT = HERE / "results" / "candidate_pools.json"


def main() -> None:
    generators = [g["model_id"] for g in PLAN["generators"]]
    records_by_model = {}
    for model_id in generators:
        p = HERE / "results" / "generation" / model_id / "generation_records.json"
        records_by_model[model_id] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    tasks_by_id = {t["task_id"]: t for t in PROMPTS}
    by_task_model = {}
    for model_id, rows in records_by_model.items():
        for r in rows:
            if r.get("status") != "ok":
                continue
            by_task_model.setdefault(r["task_id"], {})[model_id] = r

    pools = []
    failures = []
    for task in PROMPTS:
        tid = task["task_id"]
        candidates = []
        seen = {}
        for model_id in generators:
            r = by_task_model.get(tid, {}).get(model_id)
            if not r or not r.get("valid"):
                continue
            code = r["extracted_code"]
            h = r["code_sha256"]
            if h in seen:
                seen[h]["generator_models"].append(model_id)
                continue
            item = {
                "code": code,
                "code_sha256": h,
                "generator_model": model_id,
                "generator_models": [model_id],
                "sample_index": r.get("sample_index", 0),
                "generation_finish_reason": r.get("finish_reason"),
            }
            seen[h] = item
            candidates.append(item)
        if len(candidates) < 2:
            failures.append({
                "task_id": tid,
                "task_index": task["task_index"],
                "reason": "fewer_than_two_valid_generated_candidates",
                "n_valid_unique": len(candidates),
                "generator_validity": {
                    m: bool(by_task_model.get(tid, {}).get(m, {}).get("valid"))
                    for m in generators
                },
            })
            continue
        if len(candidates) > 3:
            chosen = []
            used = set()
            for model_id in generators:
                for c in sorted(candidates, key=lambda x: x["code_sha256"]):
                    if model_id in c["generator_models"] and c["code_sha256"] not in used:
                        chosen.append(c)
                        used.add(c["code_sha256"])
                        break
            for c in sorted(candidates, key=lambda x: x["code_sha256"]):
                if len(chosen) >= 3:
                    break
                if c["code_sha256"] not in used:
                    chosen.append(c)
                    used.add(c["code_sha256"])
            candidates = chosen
        candidates = sorted(candidates, key=lambda x: x["code_sha256"])
        pools.append({
            "task_id": tid,
            "task_index": task["task_index"],
            "class_name": task["class_name"],
            "spec_sha256": task["spec_sha256"],
            "n_options": len(candidates),
            "options": candidates,
        })

    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "generator_models": generators,
        "generation_samples_per_task_per_model": PLAN["generation_samples_per_task_per_model"],
        "source_tasks_file_sha256": sha256_text(
            (HERE / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8")
        ),
        "prompts_file_sha256": sha256_text(
            (HERE / "data" / "classeval_prompts.json").read_text(encoding="utf-8")
        ),
        "selection_rule": (
            "Only syntax/class/required-method-valid generated code; no task tests "
            "executed. Deduplicate by code SHA-256; prefer one candidate per generator, "
            "then fill to at most 3 by code SHA-256; require at least 2 candidates."
        ),
        "n_tasks_with_pool": len(pools),
        "n_pool_failures": len(failures),
        "pool_size_distribution": dict(sorted(Counter(p["n_options"] for p in pools).items())),
        "source_model_candidate_counts": dict(sorted(Counter(
            c["generator_model"] for p in pools for c in p["options"]
        ).items())),
        "pools": pools,
        "pool_failures": failures,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "n_tasks": len(tasks_by_id),
        "n_tasks_with_pool": len(pools),
        "n_pool_failures": len(failures),
        "pool_size_distribution": payload["pool_size_distribution"],
        "source_model_candidate_counts": payload["source_model_candidate_counts"],
        "sha256": sha256_text(OUT.read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
