#!/usr/bin/env python3
"""Derive descriptive same-seed summaries for the two multilingual candidates."""
import csv
import json
import statistics
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / "results"
TOPICS = ["World", "Sports", "Business", "Sci/Tech"]
out = {}

for cand in ["e5small", "bgem3"]:
    s = json.loads((R / f"summary_{cand}_20261226.json").read_text(encoding="utf-8"))
    common = s["common_calibrated_seeds"]
    rows = list(csv.DictReader((R / f"seed_metrics_{cand}_20261226.csv").open(encoding="utf-8-sig")))
    res = {"common_calibrated_seeds": common, "cells": {}, "threshold_at_grid_ceiling": {}}
    for dn in ["AG", "TNEWS"]:
        allrows = [r for r in rows if r["data"] == dn]
        res["threshold_at_grid_ceiling"][dn] = {
            "n_calibrated": len(allrows),
            "n_threshold_eq_0_90": sum(abs(float(r["threshold"]) - 0.90) < 1e-12 for r in allrows),
            "n_threshold_ge_0_89": sum(float(r["threshold"]) >= 0.89 - 1e-12 for r in allrows),
        }
        cr = [r for r in allrows if int(r["seed"]) in common]
        res["cells"][dn] = {
            "n": len(cr),
            "precision_mean": statistics.mean(float(r["precision"]) for r in cr),
            "recall_mean": statistics.mean(float(r["recall_coverage"]) for r in cr),
            "topic_recall_mean": {t: statistics.mean(float(r[f"recall_{t}"]) for r in cr) for t in TOPICS},
            "worst_topic_counts": dict(Counter(r["worst_topic"] for r in cr)),
        }
    out[cand] = res

(R / "common_seed_summary_multilingual_candidates_20261226.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=2))
