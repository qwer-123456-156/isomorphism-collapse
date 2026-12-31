# -*- coding: utf-8 -*-
"""Summarize frozen generation records without executing candidate tests."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from classeval_common import HERE, sha256_text

PLAN = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
OUT = HERE / "results" / "generation_summary.json"


def median(values):
    if not values:
        return None
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def main() -> None:
    rows = {}
    for gen in PLAN["generators"]:
        model = gen["model_id"]
        p = HERE / "results" / "generation" / model / "generation_records.json"
        recs = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        ok = [r for r in recs if r.get("status") == "ok"]
        valid = [r for r in ok if r.get("valid")]
        lengths = [len(r.get("extracted_code") or "") for r in ok]
        usage_prompt = [
            int((r.get("api") or {}).get("usage", {}).get("prompt_tokens") or 0) for r in ok
        ]
        usage_completion = [
            int((r.get("api") or {}).get("usage", {}).get("completion_tokens") or 0) for r in ok
        ]
        elapsed = [float((r.get("api") or {}).get("elapsed_seconds") or 0.0) for r in ok]
        cost = sum(float((r.get("api") or {}).get("cost_estimate_cny") or 0.0) for r in recs)
        rows[model] = {
            "role": "generator",
            "vendor": gen["vendor"],
            "family": gen["family"],
            "planned": 87,
            "records": len(recs),
            "status_counts": dict(Counter(r.get("status") for r in recs)),
            "valid": len(valid),
            "valid_share_of_ok": (len(valid) / len(ok)) if ok else None,
            "finish_reason_counts": dict(Counter(r.get("finish_reason") for r in ok)),
            "validation_error_counts": dict(Counter(r.get("validation_error") for r in ok if not r.get("valid"))),
            "code_chars_min": min(lengths) if lengths else None,
            "code_chars_median": median(lengths),
            "code_chars_max": max(lengths) if lengths else None,
            "prompt_tokens_sum": sum(usage_prompt),
            "completion_tokens_sum": sum(usage_completion),
            "elapsed_seconds_sum": sum(elapsed),
            "estimated_cost_cny": cost,
            "budget_cap_cny": gen["budget_cap_cny"],
            "records_file_sha256": sha256_text(p.read_text(encoding="utf-8")) if p.exists() else None,
        }
    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "source_tasks": 87,
        "sample_instruction": "one sample per generator per task",
        "generation": rows,
        "total_estimated_cost_cny": sum(v["estimated_cost_cny"] for v in rows.values()),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
