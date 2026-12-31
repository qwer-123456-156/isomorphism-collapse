# -*- coding: utf-8 -*-
"""Flatten primary endpoint results into CSV files without changing metrics."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from classeval_common import HERE

SUMMARY = json.loads((HERE / "results" / "summary_metrics.json").read_text(encoding="utf-8"))


def main() -> None:
    rows = []
    for model, data in SUMMARY["models"].items():
        for endpoint in ("B1", "coverage", "precision", "zero_pass_acceptance"):
            b = data["bootstrap"][endpoint]
            rows.append({
                "model": model,
                "endpoint": endpoint,
                "numerator": data["primary"][endpoint]["num"],
                "denominator": data["primary"][endpoint]["den"],
                "estimate": data["primary"][endpoint]["estimate"],
                "ci95_low": b["ci95_low"],
                "ci95_high": b["ci95_high"],
                "bootstrap_resamples": b["n_resamples"],
                "bootstrap_na": b["n_na"],
            })
    out = HERE / "results" / "primary_metrics.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"out": str(out), "n_rows": len(rows)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
