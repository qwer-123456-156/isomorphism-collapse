# -*- coding: utf-8 -*-
"""Recalculate V2 false-reject metrics with explicit denominators.

Replays the frozen V2 population/sample/evaluation for all five scenarios and
verifies the old group-B false_reject_rate matches the saved noise_results.json.
Writes only new files under this folder.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = HERE
sys.path.insert(0, str(ROOT / ".v3deps"))
sys.path.insert(0, str(REPO))

import isomorphism_collapse_noisy as noisy  # noqa: E402

OLD = json.loads((REPO / "data" / "noise_results.json").read_text(encoding="utf-8"))


def main():
    rows = []
    checks = []
    for name, spec in noisy.scenario_specs().items():
        pop = noisy.build_population(spec)
        sample = noisy.sample_pairs(pop, spec)
        res = noisy.evaluate(pop, sample, spec)
        for scope, mask in [("group_b", res.group == "B"), ("overall", np.ones(res.candidate.size, dtype=bool))]:
            same = res.same_schema[mask]
            cand = res.candidate[mask]
            acc = res.accepted[mask]
            fr = res.false_reject[mask]
            n = int(mask.sum()); ns = int(same.sum()); nc = int((same & cand).sum()); nfr = int(fr.sum())
            n_acc_same = int((same & acc).sum())
            rows.append({
                "scenario": name, "scope": scope, "n_pairs": n, "same_schema_pairs": ns,
                "same_and_candidate": nc, "same_and_accepted": n_acc_same,
                "old_false_reject_count": nfr,
                "no_candidate_same": int((same & ~cand).sum()),
                "full_miss_same": int((same & ~acc).sum()),
                "old_metric_false_reject_over_all": nfr / n if n else None,
                "candidate_check_fail_rate": nfr / nc if nc else None,
                "no_candidate_share_of_same": int((same & ~cand).sum()) / ns if ns else None,
                "full_miss_rate_given_same": int((same & ~acc).sum()) / ns if ns else None,
                "accepted_recall_given_same": n_acc_same / ns if ns else None,
            })
            if scope == "group_b":
                oldstored = OLD["scenarios"][name]["group_b"]["false_reject_rate"]
                checks.append({"scenario": name, "stored_old": oldstored, "recomputed_old": nfr / n if n else None,
                               "equal": abs(oldstored - nfr / n) < 1e-15 if n else False})

    out = HERE / "data"
    out.mkdir(exist_ok=True)
    with (out / "noise_false_reject_recalculated.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (out / "noise_false_reject_old_metric_checks.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    print(json.dumps(checks, indent=2))
    for r in rows:
        if r["scope"] == "group_b":
            print(r["scenario"], "n", r["n_pairs"], "same", r["same_schema_pairs"], "cand_same", r["same_and_candidate"],
                  "oldfr", r["old_false_reject_count"], "checkfail", round(r["candidate_check_fail_rate"] or 0, 4),
                  "fullmiss", round(r["full_miss_rate_given_same"] or 0, 4), "no_cand_share", round(r["no_candidate_share_of_same"] or 0, 4))


if __name__ == "__main__":
    main()
