# -*- coding: utf-8 -*-
"""Build test-independent candidate pools from generated code."""
from __future__ import annotations

import collections
import csv
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
FRESH = HERE.parent / "collu_fresh_holdout_20261230"
MODELS = ["deepseek-v4-pro", "deepseek-flash"]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    tasks = {t["task_key"]: t for t in data["tasks"]}
    contracts = load_json(HERE / "contract_specs.json")["tasks"]
    generation = {
        model: load_json(HERE / "results" / "generation" / model / "generation_records.json")
        for model in MODELS
    }
    per_task = collections.defaultdict(list)
    for model in MODELS:
        for rec in generation[model]:
            if rec["task_key"] in contracts:
                per_task[rec["task_key"]].append(rec)

    pools = []
    quality_rows = []
    excluded = []
    for task_key in contracts:
        recs = per_task.get(task_key, [])
        by_code = collections.defaultdict(list)
        for rec in recs:
            if rec["valid"]:
                by_code[rec["code_sha256"]].append(rec)
        unique_codes = []
        for code_sha in sorted(by_code):
            entries = by_code[code_sha]
            unique_codes.append(
                {
                    "code_sha256": code_sha,
                    "code": entries[0]["extracted_code"],
                    "sources": sorted({e["generator_model"] for e in entries}),
                    "samples": [
                        {
                            "generator_model": e["generator_model"],
                            "sample_index": e["sample_index"],
                        }
                        for e in entries
                    ],
                }
            )
        chosen = unique_codes[:3]
        quality = {
            "task_key": task_key,
            "n_generation_records": len(recs),
            "n_valid_records": sum(1 for r in recs if r["valid"]),
            "n_distinct_valid_codes": len(unique_codes),
            "n_candidates": len(chosen) if len(chosen) >= 2 else 0,
            "candidate_pool_included": len(chosen) >= 2,
            "exclusion_reason": "" if len(chosen) >= 2 else "fewer_than_2_distinct_valid_codes",
        }
        quality_rows.append(quality)
        if len(chosen) < 2:
            excluded.append({"task_key": task_key, "reason": quality["exclusion_reason"]})
            continue
        options = []
        for ci, entry in enumerate(chosen):
            options.append(
                {
                    "candidate_index": ci,
                    "code": entry["code"],
                    "code_sha256": entry["code_sha256"],
                    "source_models": entry["sources"],
                    "generation_samples": entry["samples"],
                }
            )
        t = tasks[task_key]
        pools.append(
            {
                "task_key": task_key,
                "task_index": t["task_index"],
                "fn_name": t["fn_name"],
                "n_options": len(options),
                "options": options,
                "source_models_by_candidate": [
                    o["source_models"] for o in options
                ],
            }
        )

    out = {
        "experiment": "collu_contract_pilot_20261230",
        "selection_rule": "valid distinct generated code, sorted by code_sha256, take up to 3, require at least 2; no test labels used",
        "generators": MODELS,
        "n_contract_tasks": len(contracts),
        "n_pool_tasks": len(pools),
        "excluded": excluded,
        "pools": pools,
    }
    (HERE / "results" / "candidate_pools.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (HERE / "results" / "generation_quality.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(quality_rows[0].keys()))
        writer.writeheader()
        writer.writerows(quality_rows)
    print("pools", len(pools), "excluded", len(excluded))
    print("pool size distribution", dict(sorted(collections.Counter(p["n_options"] for p in pools).items())))
    print("source sets", dict(sorted(collections.Counter(
        "+".join(p["options"][i]["source_models"])
        for p in pools for i in range(p["n_options"])
    ).items())))


if __name__ == "__main__":
    main()
