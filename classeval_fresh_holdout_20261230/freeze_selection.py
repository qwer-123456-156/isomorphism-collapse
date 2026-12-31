# -*- coding: utf-8 -*-
"""Validate completeness and freeze both selector record sets before candidate tests."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from classeval_common import HERE, sha256_file, sha256_text

PLAN = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
POOLS = json.loads((HERE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))
OUT = HERE / "results" / "selection_frozen.json"


def main() -> None:
    seeds = [int(x) for x in PLAN["run_seeds"]]
    expected = set()
    for pool in POOLS["pools"]:
        for seed in seeds:
            for rot in range(pool["n_options"]):
                expected.add((pool["task_id"], seed, rot))
    model_summary = {}
    for selector in PLAN["selectors"]:
        model = selector["model"]
        outdir = HERE / "results" / "selection" / model
        rows = []
        per_seed_hash = {}
        for seed in seeds:
            p = outdir / f"records_{seed}.json"
            data = json.loads(p.read_text(encoding="utf-8"))
            rows.extend(data)
            per_seed_hash[p.name] = sha256_file(p)
        seen = {}
        for r in rows:
            key = (r["task_id"], int(r["run_seed"]), int(r["order_rotation"]))
            if key in seen:
                raise SystemExit(f"duplicate selection record in {model}: {key}")
            seen[key] = r
        missing = expected - set(seen)
        extra = set(seen) - expected
        if missing or extra:
            raise SystemExit(f"selection coverage mismatch for {model}: missing={len(missing)} extra={len(extra)}")
        summary_path = outdir / "summary_selection.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if int(summary["n_records"]) != len(seen):
            raise SystemExit(f"summary count mismatch for {model}")
        model_summary[model] = {
            "role": selector["role"],
            "planned_calls": len(expected),
            "n_records": len(seen),
            "n_valid": sum(bool(r.get("valid")) for r in rows),
            "n_invalid": sum(not bool(r.get("valid")) for r in rows),
            "n_api_errors": sum(r.get("status") == "api_error" for r in rows),
            "n_missing_probability_letter_records": sum(bool(r.get("missing_letters")) for r in rows),
            "cost_cny": sum(float((r.get("api") or {}).get("cost_cny") or 0.0) for r in rows),
            "records_all_sha256": sha256_file(outdir / "records_all.json"),
            "summary_selection_sha256": sha256_file(summary_path),
            "per_seed_sha256": per_seed_hash,
        }
    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "status": "SELECTION_RECORDS_FROZEN_BEFORE_CANDIDATE_TESTS",
        "pools_sha256": sha256_file(HERE / "results" / "candidate_pools.json"),
        "seeds": seeds,
        "expected_task_seed_rotation_records_per_model": len(expected),
        "models": model_summary,
        "note": "No candidate tests were executed before this seal; run_candidate_tests.py checks this file.",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "models": {m: {k: v for k, v in x.items() if k in ("n_records", "n_valid", "n_invalid", "cost_cny")}
                   for m, x in model_summary.items()},
        "sha256": sha256_text(OUT.read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
