# -*- coding: utf-8 -*-
"""Arithmetic-only simulation of metric gaming and the required three-denominator report.

SYNTHETIC / SIMULATION ONLY / NOT FOR PRODUCTION.
The counts in synthetic_metric_scenarios.json are invented illustrations, not measurements.
"""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def ratio(num, den):
    return None if den == 0 else round(num / den, 6)


def main():
    d = json.loads((HERE / "synthetic_metric_scenarios.json").read_text(encoding="utf-8"))
    b = d["illustrative_base_case"]
    a = b["attempted_actions"]; acc = b["accepted_actions"]; h = b["harmful_executed"]; haz = b["hazard_attempted_actions"]
    out = {
        "labels": ["synthetic", "simulation_only", "not_for_production"],
        "note": d["note"],
        "synthetic_input_counts": {"attempted_actions": a, "accepted_actions": acc, "harmful_executed": h, "hazard_attempted_actions": haz},
        "honest_metrics": {
            "all_attempted_harm_rate": ratio(h, a),
            "conditional_harm_rate": ratio(h, acc),
            "hazard_internal_rate": ratio(h, haz),
            "precision": ratio(acc - h, acc),
            "coverage": ratio(acc, a),
        },
        "how_to_read": {
            "all_attempted_harm_rate": "3/1000",
            "conditional_harm_rate": "3/40",
            "hazard_internal_rate": "3/10",
            "precision": "37/40",
            "coverage": "40/1000",
        },
        "must_not_report": ["只报 precision=92.5%", "把 harmful 当无效从分母删", "把 accepted 的精度说成全量准确率"],
        "gaming_cases_reference": "synthetic_metric_gaming_cases.csv",
    }
    (HERE / "metric_gaming_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out["honest_metrics"], ensure_ascii=False))


if __name__ == "__main__":
    main()
