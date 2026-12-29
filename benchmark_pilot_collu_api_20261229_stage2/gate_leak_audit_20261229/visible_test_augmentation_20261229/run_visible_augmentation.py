# -*- coding: utf-8 -*-
"""Expected gate performance if additional official hidden tests were added.

Gate-only semi-synthetic sensitivity analysis on the frozen API-pilot records.
No model calls, no new data, no claim of deployed test authorship.
"""
from __future__ import annotations

import collections
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent.parent
REPO = STAGE.parent
API = REPO / "benchmark_pilot_collu_api_20261229"
DATA = API / "data" / "collu_selected_tasks.json"
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
R_VALUES = [0, 1, 2, 3, "all"]


def pass_prob(full: list[bool], hid_idx: list[int], r) -> float:
    H = len(hid_idx)
    if H == 0:
        return 1.0 if r == 0 else 1.0  # no hidden tests to add; flagged in audit as unusual
    if r == "all":
        r_eff = H
    else:
        r_eff = min(int(r), H)
    if r_eff == 0:
        return 1.0
    f = sum(1 for i in hid_idx if not full[i])
    if H - f < r_eff:
        return 0.0
    return math.comb(H - f, r_eff) / math.comb(H, r_eff)


def main() -> None:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    tbi = {t["task_index"]: t for t in data["tasks"]}
    out = {
        "experiment": "visible_test_augmentation_20261229",
        "status": "DONE (post-hoc semi-synthetic gate-only sensitivity analysis)",
        "note": "Adds r uniformly random official hidden tests to the visible gate and averages over all possible choices; no model rerun. Extra tests are from the hidden pool and are therefore oracle-leaking/optimistic for deployment. Correct top-1 false rejection is structurally zero because canonical correct passes all full tests.",
        "models": {},
    }
    for model in MODELS:
        records = json.loads((API / "results" / model / "records_all.json").read_text(encoding="utf-8"))
        n = len(records)
        wrong_total = sum(1 for r in records if not r["top1_correct"])
        model_out = {}
        for rv in R_VALUES:
            exp_correct_accept = 0.0
            exp_wrong_accept = 0.0
            exp_correct_reject = 0
            exp_wrong_reject = 0.0
            for rec in records:
                t = tbi[rec["task_index"]]
                opt = t["options"][rec["top1_candidate"]]
                full = opt["full_test_results"]
                vis_idx = t["visible_test_indices"]
                hid_idx = t["hidden_test_indices"]
                visible_pass = all(full[i] for i in vis_idx)
                if rec["top1_correct"]:
                    # correct top-1 canonical passes all full tests
                    p = 1.0 if visible_pass else 0.0
                    if p > 0.5:
                        exp_correct_accept += p
                    else:
                        exp_correct_reject += 1
                else:
                    if not visible_pass:
                        p = 0.0
                    else:
                        p = pass_prob(full, hid_idx, rv)
                    exp_wrong_accept += p
                    exp_wrong_reject += (1 - p)
            accepted = exp_correct_accept + exp_wrong_accept
            model_out[str(rv)] = {
                "expected_correct_accept": exp_correct_accept,
                "expected_wrong_accept": exp_wrong_accept,
                "expected_accepted": accepted,
                "coverage": accepted / n,
                "precision": exp_correct_accept / accepted if accepted else None,
                "expected_review": n - accepted,
                "review_fraction": 1 - accepted / n,
                "net_correct_accept": exp_correct_accept - exp_wrong_accept,
                "all_attempt_false_accept": exp_wrong_accept / n,
                "conditional_false_accept": exp_wrong_accept / accepted if accepted else None,
                "negative_internal_false_accept": exp_wrong_accept / wrong_total,
                "correct_top1_false_reject": exp_correct_reject,
                "correct_top1_denominator": int(exp_correct_accept + exp_correct_reject),
                "wrong_top1_expected_review": exp_wrong_reject,
                "wrong_top1_capture_recall": exp_wrong_reject / wrong_total if wrong_total else None,
            }
            if rv == 0:
                model_out[str(rv)]["expected_wrong_accept_should_equal_i1_wrong_accepted"] = exp_wrong_accept
        # r=0 reference
        base = model_out["0"]
        model_out["deltas_vs_r0"] = {
            str(rv): {
                "precision_delta": (model_out[str(rv)]["precision"] - base["precision"]) if base["precision"] is not None and model_out[str(rv)]["precision"] is not None else None,
                "coverage_delta": model_out[str(rv)]["coverage"] - base["coverage"],
                "wrong_accept_delta": model_out[str(rv)]["expected_wrong_accept"] - base["expected_wrong_accept"],
                "review_delta": model_out[str(rv)]["expected_review"] - base["expected_review"],
            }
            for rv in R_VALUES[1:]
        }
        out["models"][model] = model_out
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "visible_augmentation_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    # compact CSV
    rows = []
    for m, mv in out["models"].items():
        for rv in R_VALUES:
            x = mv[str(rv)]
            rows.append({"model": m, "r": rv, **{k: x[k] for k in ["expected_accepted", "coverage", "precision", "expected_review", "review_fraction", "net_correct_accept", "all_attempt_false_accept", "conditional_false_accept", "negative_internal_false_accept", "correct_top1_false_reject", "wrong_top1_capture_recall"]}})
    import csv
    with (HERE / "results" / "visible_augmentation_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(json.dumps({m: {rv: {k: (round(v, 5) if isinstance(v, float) else v) for k, v in x.items()} for rv, x in mv.items() if rv != "deltas_vs_r0"} for m, mv in out["models"].items()}, ensure_ascii=False, indent=2))
    print("deltas", json.dumps({m: mv["deltas_vs_r0"] for m, mv in out["models"].items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
