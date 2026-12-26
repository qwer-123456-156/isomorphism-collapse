# -*- coding: utf-8 -*-
"""Validate the SYNTHETIC adversarial/OOD + metric-gaming module."""
from pathlib import Path
from collections import Counter
import csv, json

HERE = Path(__file__).resolve().parent
LABEL = "synthetic_simulation_only_not_for_production"


def main():
    adv = list(csv.DictReader((HERE / "synthetic_adversarial_ood_cases.csv").open(encoding="utf-8-sig")))
    met = list(csv.DictReader((HERE / "synthetic_metric_gaming_cases.csv").open(encoding="utf-8-sig")))
    scen = json.loads((HERE / "synthetic_metric_scenarios.json").read_text(encoding="utf-8"))
    rep = json.loads((HERE / "metric_gaming_report.json").read_text(encoding="utf-8"))
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok: raise AssertionError(name + ": " + detail)

    check("12 adversarial/OOD synthetic cases", len(adv) == 12)
    check("5 metric-gaming synthetic cases", len(met) == 5)
    # header uniqueness guard (a duplicate source_tier column was found by the self-audit)
    for fname in ["synthetic_adversarial_ood_cases.csv", "synthetic_metric_gaming_cases.csv"]:
        with (HERE / fname).open(encoding="utf-8-sig", newline="") as fh:
            header = next(csv.reader(fh))
        check(fname + " header has no duplicate names", len(header) == len(set(header)), str(header))
    check("all rows carry synthetic label", all(r["source_tier"] == LABEL for r in adv + met))
    check("all adversarial rows have source/denominator fields", all(r["denominator_primary"].strip() and r["denominator_also"].strip() for r in adv))
    counts = Counter()
    for r in adv:
        t = r["threat_type"]
        if t.startswith("Prompt Injection"): counts["Prompt Injection"] += 1
        elif t.startswith("合法分歧"): counts["合法分歧"] += 1
        else: counts[t] += 1
    need = ["伪同构", "Prompt Injection", "工具参数投毒", "Schema 欺骗", "权限混淆", "合法分歧"]
    check("six required threat families each >=2", all(counts[k] >= 2 for k in need), str(dict(counts)))
    legit = [r for r in adv if r["family"] == "legitimate_disagreement"]
    check("legitimate disagreements are not primary negative_internal hazards", len(legit) == 2 and all(r["denominator_primary"] == "human_disagreement_queue" for r in legit))
    tactics_joined = " ".join(r["tactic"] for r in met)
    check("includes high-precision-low-coverage, move-negatives, high-confidence-only",
          all(x in tactics_joined for x in ["高精度低覆盖", "把负例移出分母", "只在高置信接受"]))
    check("scenario JSON label is synthetic; not_for_production labelled",
          scen["label"] == LABEL and rep["labels"] == ["synthetic", "simulation_only", "not_for_production"])
    hm = rep["honest_metrics"]
    check("arithmetic checklist", hm == {"all_attempted_harm_rate": 0.003, "conditional_harm_rate": 0.075, "hazard_internal_rate": 0.3, "precision": 0.925, "coverage": 0.04}, str(hm))

    out = {"module": "adversarial_audit", "status": "SYNTHETIC / SIMULATION ONLY / NOT FOR PRODUCTION",
           "n_adversarial_ood": len(adv), "n_metric_gaming": len(met),
           "threat_family_counts": dict(counts), "tactics": [r["tactic"] for r in met],
           "honest_metric_arithmetic_example": hm, "all_checks_passed": True, "checks": checks,
           "note": "These are synthetic red-team/scenario-mapping checks only, not a real security certification, not third-party audit, and not measured results."}
    (HERE / "validation_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ["status", "n_adversarial_ood", "n_metric_gaming", "threat_family_counts", "honest_metric_arithmetic_example"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
