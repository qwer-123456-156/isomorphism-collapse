# -*- coding: utf-8 -*-
"""Offline consistency checks for the confirmed strict-label artefacts."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
checks = []


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(name: str, ok: bool, detail=""):
    checks.append((name, bool(ok), detail))
    print(("PASS" if ok else "FAIL"), name, detail)


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    contracts = load(HERE / "strict_contracts.json")
    check("35 confirmed contracts", len(contracts["tasks"]) == 35)
    check("mbpp/743 excluded", "mbpp/743" not in contracts["tasks"] and "mbpp/743" in contracts["excluded_tasks"])
    types = {}
    for task in contracts["tasks"].values():
        types[task["return_type"]] = types.get(task["return_type"], 0) + 1
    check(
        "return-type distribution",
        types == {
            "bool": 13, "int": 17, "numeric_not_bool": 3,
            "tuple2_int_or_none": 1, "str_even_odd": 1,
        },
        str(types),
    )

    with (ROOT / "author_confirmation_20261230" / "author_review_form.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        review = list(csv.DictReader(f))
    decisions = {r["task_key"]: r["your_decision"] for r in review}
    check("36 signed review rows", len(review) == 36)
    check("35 accepts", sum(v == "accept" for v in decisions.values()) == 35)
    check("743 excluded in signed form", decisions.get("mbpp/743") == "exclude")
    check(
        "sign-off identity recorded",
        all(
            "project owner" in r["reviewer"] and "not an MBPP author" in r["reviewer"]
            for r in review
        ),
    )

    summary = load(HERE / "results" / "strict_labels_summary.json")
    old = summary["old_candidates"]
    gen = summary["generated_candidates"]
    check("old 35 tasks / 88 candidates", (old["n_tasks"], old["n_candidates"]) == (35, 88))
    check("old strict zero-pass 737/787/794", old["zero_pass_tasks"] == ["mbpp/737", "mbpp/787", "mbpp/794"])
    check("old strict hidden classes", old["task_classes_hidden"] == {"0": 3, "1": 25, "2": 6, "3": 1})
    check("generated 32 pools / 90 candidates", (gen["n_tasks"], gen["n_candidates"]) == (32, 90))
    check("generated strict zero-pass none", gen["zero_pass_tasks"] == [])
    check("generated strict hidden classes", gen["task_classes_hidden"] == {"1": 1, "2": 9, "3": 22})
    check("contracts hash frozen", summary["contracts_sha256"] == sha(HERE / "strict_contracts.json"))
    check("fresh data hash frozen", summary["fresh_data_sha256"] == sha(ROOT / "collu_fresh_holdout_20261230" / "data" / "collu_fresh_holdout_120.json"))
    check("pilot pools hash frozen", summary["pilot_pools_sha256"] == sha(ROOT / "collu_contract_pilot_20261230" / "results" / "candidate_pools.json"))
    check("evaluator hash frozen", summary["evaluator_sha256"] == sha(HERE / "strict_eval.py"))

    metrics = load(HERE / "results" / "metrics_strict_vs_L3.json")
    l3_old = metrics["label_summaries"]["old_35"]["L3"]
    strict_old = metrics["label_summaries"]["old_35"]["strict"]
    check("old L3 zero-pass none", l3_old["zero_pass_tasks"] == [])
    check("old L3 hidden classes", l3_old["task_classes_hidden"] == {"1": 21, "2": 9, "3": 5})
    check("old strict hidden classes match", strict_old["task_classes_hidden"] == old["task_classes_hidden"])
    check("old L3->strict changes 18", metrics["candidate_label_changes"]["old_35"]["n_changed_candidates"] == 18)
    check("old hidden pass lost 14", metrics["candidate_label_changes"]["old_35"]["hidden_pass_lost"] == 14)
    check("old visible pass lost 18", metrics["candidate_label_changes"]["old_35"]["visible_pass_lost"] == 18)
    check("generated labels unchanged", metrics["candidate_label_changes"]["generated_32"]["n_changed_candidates"] == 0)
    counts = metrics["selection_record_counts"]
    check("selection record counts", counts == {
        "old_original_rotation0": 210,
        "old_all_order_balanced": 528,
        "generated_pilot_balanced": 540,
        "fresh119_original_rotation0": 714,
        "fresh119_all_order_balanced": 1656,
    }, str(counts))

    expected = {
        "old_original_rotation0": {
            "L3": (("deepseek-v4-pro", 105, 87, 94, 85, 94), ("deepseek-flash", 105, 89, 97, 89, 97)),
            "strict": (("deepseek-v4-pro", 105, 73, 74, 71, 74), ("deepseek-flash", 105, 73, 78, 73, 78)),
        },
        "old_all_order_balanced": {
            "L3": (("deepseek-v4-pro", 264, 215, 237, 212, 237), ("deepseek-flash", 264, 221, 239, 218, 239)),
            "strict": (("deepseek-v4-pro", 264, 177, 183, 174, 183), ("deepseek-flash", 264, 185, 194, 182, 194)),
        },
        "generated_pilot_balanced": {
            "L3": (("deepseek-v4-pro", 270, 267, 267, 267, 267), ("deepseek-flash", 270, 269, 269, 269, 269)),
            "strict": (("deepseek-v4-pro", 270, 267, 267, 267, 267), ("deepseek-flash", 270, 269, 269, 269, 269)),
        },
        "fresh119_original_rotation0": {
            "strict35_plus_official84": (
                ("deepseek-v4-pro", 357, 275, 275, 265, 275),
                ("deepseek-flash", 357, 290, 294, 284, 294),
            ),
        },
        "fresh119_all_order_balanced": {
            "strict35_plus_official84": (
                ("deepseek-v4-pro", 828, 640, 647, 623, 647),
                ("deepseek-flash", 828, 666, 672, 648, 672),
            ),
        },
    }
    for selection, label_sets in expected.items():
        for label_name, wanted in label_sets.items():
            actual = metrics["metrics"][selection][label_name]
            for model, n, b1, cov, correct, accepted in wanted:
                m = actual[model]
                got = (
                    m["n_attempts"], m["b1_hit"]["num"], m["coverage"]["num"],
                    m["precision"]["num"], m["precision"]["den"],
                )
                check(
                    f"{selection} {label_name} {model}",
                    got == (n, b1, cov, correct, accepted),
                    str(got),
                )
    final = metrics["label_summaries"]["fresh_119_final"]["strict35_plus_official84"]
    check("119-task classes", final["task_classes_hidden"] == {"0": 3, "1": 75, "2": 31, "3": 10})
    check("119-task zero-pass", final["zero_pass_tasks"] == ["mbpp/737", "mbpp/787", "mbpp/794"])

    passed = sum(ok for _, ok, _ in checks)
    print(f"\n{passed}/{len(checks)} checks passed")
    if passed != len(checks):
        raise SystemExit("STRICT VERIFIER FAILED: " + str([x for x in checks if not x[1]]))
    print("Strict artifact consistency checks passed.")
    print("This does not add independent review or validate semantics beyond the recorded sign-off.")


if __name__ == "__main__":
    main()
