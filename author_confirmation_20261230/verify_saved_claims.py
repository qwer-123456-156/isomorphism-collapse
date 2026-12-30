# -*- coding: utf-8 -*-
"""Offline consistency checks for the reported fresh-holdout follow-ups.

This checks saved artifacts and hashes. It does not re-run model calls and does
not validate semantic choices; those require human judgement.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FRESH = ROOT / "collu_fresh_holdout_20261230"
NORM = ROOT / "collu_interface_normalization_20261230"
ORDER = ROOT / "collu_order_balanced_20261230"
PILOT = ROOT / "collu_contract_pilot_20261230"
results = []


def check(name: str, ok: bool, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS" if ok else "FAIL"), name, detail)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_input(rel: str):
    for base in (FRESH, NORM, ROOT):
        p = base / rel
        if p.exists():
            return p
    return None


def main():
    # Input and frozen-file hashes.
    fresh_manifest = load(FRESH / "preregistration_manifest.json")
    for rel, expected in fresh_manifest["files_sha256"].items():
        check(f"fresh hash {rel}", sha(FRESH / rel) == expected)

    norm_manifest = load(NORM / "repair_manifest.json")
    for rel, expected in norm_manifest["inputs_sha256"].items():
        p = resolve_input(rel)
        check(f"normalization input {rel}", p is not None and sha(p) == expected)
    for rel, expected in norm_manifest.get("analysis_files_sha256", {}).items():
        check(f"normalization file {rel}", sha(NORM / rel) == expected)

    order_manifest = load(ORDER / "order_manifest.json")
    for rel, expected in order_manifest["inputs_sha256"].items():
        p = resolve_input(rel)
        check(f"order input {rel}", p is not None and sha(p) == expected)
    for rel, expected in order_manifest.get("analysis_files_sha256", {}).items():
        check(f"order file {rel}", sha(ORDER / rel) == expected)

    pilot_manifest = load(PILOT / "pilot_manifest.json")
    for rel, expected in pilot_manifest["inputs_sha256"].items():
        p = resolve_input(rel)
        check(f"pilot input {rel}", p is not None and sha(p) == expected)
    for rel, expected in pilot_manifest.get("analysis_files_sha256", {}).items():
        check(f"pilot file {rel}", sha(PILOT / rel) == expected)

    # Fresh holdout facts.
    data = load(FRESH / "data" / "collu_fresh_holdout_120.json")
    tests = load(FRESH / "results" / "test_results.json")
    summary = load(FRESH / "results" / "summary_metrics.json")
    check("fresh 120 tasks", data["n_tasks"] == 120)
    check("fresh dataset counts", data["dataset_counts"] == {"humaneval": 20, "mbpp": 100})
    check("fresh candidate counts", data["candidate_count_distribution"] == {"2": 82, "3": 38})
    check("fresh all 834 tests ok", tests["n_work_items"] == 834 and tests["all_status_ok"])
    check("fresh task classes", summary["task_classes_hidden"] == {"0": 36, "1": 50, "2": 25, "3": 9})
    for model, b1, cov, pc, pd in [
        ("deepseek-v4-pro", 202, 207, 194, 207),
        ("deepseek-flash", 217, 222, 211, 222),
    ]:
        ov = summary["by_model"][model]["primary_hidden"]["overall"]
        check(
            f"fresh endpoint {model}",
            ov["b1_hit"]["num"] == b1
            and ov["i1_coverage"]["num"] == cov
            and ov["i1_precision"]["num"] == pc
            and ov["i1_precision"]["den"] == pd,
        )

    # Audit facts.
    audit = load(FRESH / "results" / "zero_pass_audit_summary.json")
    check("audit primary 33/3/0/0", audit["zero_pass"]["primary_counts"] == {
        "题面/测试有毛病": 33, "hidden测试过严": 3, "候选生成全错": 0, "模型选择器全错": 0
    })
    check("audit canonical visible 2", audit["zero_pass"]["canonical"]["visible_pass_tasks"] == 2)
    check("audit canonical hidden 0", audit["zero_pass"]["canonical"]["hidden_pass_tasks"] == 0)

    # Interface-normalization sensitivity.
    norm = load(NORM / "results" / "repair_sensitivity_summary.json")
    check("normalization identity mismatch 0", not norm["identity_harness_check"]["identity_mismatch"])
    check("L1 zero-pass 13", len(norm["by_level"]["L1_api"]["zero_pass_tasks"]) == 13)
    check("L3 zero-pass only 743", norm["by_level"]["L3_precision_edge"]["zero_pass_tasks"] == ["mbpp/743"])
    l1p = norm["by_level"]["L1_api"]["by_model"]["deepseek-v4-pro"]
    l1f = norm["by_level"]["L1_api"]["by_model"]["deepseek-flash"]
    check("L1 coverage 262/276", (l1p["coverage"]["num"], l1f["coverage"]["num"]) == (262, 276))
    l3p = norm["by_level"]["L3_precision_edge"]["by_model"]["deepseek-v4-pro"]
    l3f = norm["by_level"]["L3_precision_edge"]["by_model"]["deepseek-flash"]
    check("L3 coverage 295/313", (l3p["coverage"]["num"], l3f["coverage"]["num"]) == (295, 313))
    check("L3 precision 279/295 and 300/313",
          (l3p["precision"]["num"], l3p["precision"]["den"], l3f["precision"]["num"], l3f["precision"]["den"]) == (279, 295, 300, 313))

    # Order-balanced extension.
    order = load(ORDER / "results" / "order_balance_summary.json")
    check("order balance errors 0", all(
        v["exposure_ok"] and not v["errors"] for v in order["order_balance_check"].values()
    ))
    op = order["metrics"]["official"]["all_balanced_by_model"]["deepseek-v4-pro"]
    of = order["metrics"]["official"]["all_balanced_by_model"]["deepseek-flash"]
    check("order official B1 463/481", (op["b1_hit"]["num"], of["b1_hit"]["num"]) == (463, 481))
    check("order official coverage 481/496", (op["coverage"]["num"], of["coverage"]["num"]) == (481, 496))
    check("order L3 coverage 701/717",
          (order["metrics"]["repaired_l3_post_hoc"]["all_balanced_by_model"]["deepseek-v4-pro"]["coverage"]["num"],
           order["metrics"]["repaired_l3_post_hoc"]["all_balanced_by_model"]["deepseek-flash"]["coverage"]["num"]) == (701, 717))
    check("order extra cost 0.4174695", abs(order["extra_cost_total_cny"] - 0.4174695) < 1e-9)

    # Contract-repaired pilot.
    pilot = load(PILOT / "results" / "pilot_summary.json")
    check("pilot generation 70 valid per model", all(
        pilot["generation_quality"][m]["n_records"] == 70
        and pilot["generation_quality"][m]["n_valid"] == 70
        for m in ("deepseek-v4-pro", "deepseek-flash")
    ))
    check("pilot 32 pools", pilot["n_pool_tasks"] == 32)
    check("pilot exclusions 285/751/777",
          [x["task_key"] for x in pilot["excluded_tasks"]] == ["mbpp/285", "mbpp/751", "mbpp/777"])
    check("pilot zero-pass none", pilot["zero_pass_tasks"] == [])
    check("pilot task classes 1/9/22", pilot["task_classes_hidden"] == {"1": 1, "2": 9, "3": 22})
    pp = pilot["by_model"]["deepseek-v4-pro"]
    pf = pilot["by_model"]["deepseek-flash"]
    check("pilot B1 267/269", (pp["b1_hit"]["num"], pf["b1_hit"]["num"]) == (267, 269))
    check("pilot precision 100%", pp["precision"]["value"] == 1.0 and pf["precision"]["value"] == 1.0)
    check("pilot order balance errors 0", pilot["selection_order_balance_errors"] == [])
    check("pilot cost 0.60901072", abs(pilot["costs"]["total_cny"] - 0.60901072) < 1e-9)

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    if failed:
        print("FAILED:", failed)
        sys.exit(1)
    print("All saved-artifact consistency checks passed.")
    print("This does not validate the semantic repair decisions or replace human review.")


if __name__ == "__main__":
    main()
