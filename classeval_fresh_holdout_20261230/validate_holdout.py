# -*- coding: utf-8 -*-
"""Post-run integrity checks for the frozen ClassEval holdout."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from classeval_common import HERE, sha256_file, sha256_text


def check(name: str, condition: bool, detail: str = "") -> dict:
    return {"name": name, "pass": bool(condition), "detail": detail}


def main() -> None:
    checks = []
    manifest = json.loads((HERE / "preregistration_manifest.json").read_text(encoding="utf-8"))
    amendment = json.loads((HERE / "amendments" / "amendment_01.json").read_text(encoding="utf-8"))
    plan = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
    tasks = json.loads((HERE / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))
    prompts = json.loads((HERE / "data" / "classeval_prompts.json").read_text(encoding="utf-8"))["tasks"]
    qc = json.loads((HERE / "results" / "reference_qc_87.json").read_text(encoding="utf-8"))
    overlap = json.loads((HERE / "results" / "overlap_audit.json").read_text(encoding="utf-8"))
    pools = json.loads((HERE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))
    tests = json.loads((HERE / "results" / "test_results.json").read_text(encoding="utf-8"))
    metrics = json.loads((HERE / "results" / "summary_metrics.json").read_text(encoding="utf-8"))
    seal = json.loads((HERE / "results" / "selection_frozen.json").read_text(encoding="utf-8"))
    tasks_by_id = {t["task_id"]: t for t in tasks["tasks"]}
    prompts_by_id = {t["task_id"]: t for t in prompts}
    test_by = {(r["task_id"], r["candidate_index"]): r["labels"] for r in tests["results"]}
    zero_pass_ids = {
        p["task_id"] for p in pools["pools"]
        if all(test_by[(p["task_id"], i)]["L_private"] == "fail" for i in range(p["n_options"]))
    }

    checks.append(check("tasks_87", len(tasks["tasks"]) == 87 and len(prompts_by_id) == 87))
    checks.append(check("reference_qc_87", qc["n_reference_passed"] == 87 and qc["n_reference_failed"] == 0))
    checks.append(check("overlap_zero", not any([
        overlap["new_task_id_overlap"], overlap["new_task_key_overlap"],
        overlap["class_name_vs_old_task_id_overlap"], overlap["exact_normalized_spec_overlap"],
    ])))
    checks.append(check("public_private_minimums", all(
        t["n_public_tests"] >= 2 and t["n_private_tests"] >= 4 for t in tasks["tasks"]
    )))
    checks.append(check("selection_seal_matches_pools",
                        seal["pools_sha256"] == sha256_file(HERE / "results" / "candidate_pools.json")))

    # Frozen files except the documented model-plan amendment and the README status document.
    changed = []
    for rel, expected in manifest["files_sha256"].items():
        if rel in ("model_plan.json", "README.md"):
            continue
        p = (HERE / rel).resolve()
        actual = sha256_file(p) if p.exists() else None
        if actual != expected:
            changed.append({"file": rel, "expected": expected, "actual": actual})
    checks.append(check("frozen_file_hashes_except_documented_amendments", not changed, str(changed[:5])))
    checks.append(check("model_plan_matches_amendment",
                        sha256_file(HERE / "model_plan.json") == amendment["amended_model_plan_sha256"]))

    # Generation records.
    expected_gen_models = [g["model_id"] for g in plan["generators"]]
    checks.append(check("generator_families_distinct_from_selectors", len({
        g["family"] for g in plan["generators"]
    }) == 3 and not ({g["family"] for g in plan["generators"]} & {"DeepSeek"})))
    gen_meta = {}
    for model in expected_gen_models:
        path = HERE / "results" / "generation" / model / "generation_records.json"
        rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        ids = [r["task_id"] for r in rows]
        ok = sum(r.get("status") == "ok" for r in rows)
        valid = sum(bool(r.get("valid")) for r in rows)
        no_test = all(
            tasks_by_id.get(r["task_id"], {}).get("test_code", "__missing__") not in (r.get("prompt_text") or "")
            for r in rows
        )
        no_solution = all(
            tasks_by_id.get(r["task_id"], {}).get("source_solution", "__missing__") not in (r.get("prompt_text") or "")
            for r in rows
        )
        cap = next(g["budget_cap_cny"] for g in plan["generators"] if g["model_id"] == model)
        cost = sum(float((r.get("api") or {}).get("cost_estimate_cny") or 0.0) for r in rows)
        gen_meta[model] = {"n": len(rows), "ok": ok, "valid": valid, "cost": cost}
        checks.append(check(f"generation_{model}_87_unique_tasks", len(rows) == 87 and len(set(ids)) == 87))
        checks.append(check(f"generation_{model}_all_ok", ok == 87))
        checks.append(check(f"generation_{model}_no_test_or_solution_in_prompt", no_test and no_solution))
        checks.append(check(f"generation_{model}_within_budget", cost <= cap + 1e-9))

    checks.append(check("pools_2_or_3", all(p["n_options"] in (2, 3) for p in pools["pools"])))
    checks.append(check("pool_options_unique_hashes", all(
        len({o["code_sha256"] for o in p["options"]}) == p["n_options"] for p in pools["pools"]
    )))
    checks.append(check("pool_candidate_count_matches_tests",
                        tests["n_candidates"] == sum(p["n_options"] for p in pools["pools"]) and
                        tests["n_tasks"] == len(pools["pools"])))
    checks.append(check("task_labels_cover_pool",
                        set(t["task_id"] for t in tasks["tasks"]) >= set(p["task_id"] for p in pools["pools"])))
    checks.append(check("pool_sources_known", all(
        o["generator_model"] in expected_gen_models for p in pools["pools"] for o in p["options"]
    )))

    # Selection records.
    seeds = [int(s) for s in plan["run_seeds"]]
    expected = {(p["task_id"], s, r) for p in pools["pools"] for s in seeds for r in range(p["n_options"])}
    for selector in plan["selectors"]:
        model = selector["model"]
        rows = json.loads((HERE / "results" / "selection" / model / "records_all.json").read_text(encoding="utf-8"))
        keys = {(r["task_id"], int(r["run_seed"]), int(r["order_rotation"])) for r in rows}
        valid = sum(bool(r.get("valid")) for r in rows)
        cost = sum(float((r.get("api") or {}).get("cost_cny") or 0.0) for r in rows)
        no_test = all(
            tasks_by_id.get(r["task_id"], {}).get("test_code", "__missing__") not in (r.get("prompt_text") or "")
            for r in rows
        )
        no_meta = all(
            ("generator_model" not in (r.get("prompt_text") or "")) and
            ("source_solution" not in (r.get("prompt_text") or ""))
            for r in rows
        )
        checks.append(check(f"selection_{model}_complete", keys == expected and len(rows) == len(expected)))
        checks.append(check(
            f"selection_{model}_valid_counts",
            valid == seal["models"][model]["n_valid"] and len(rows) == seal["models"][model]["n_records"],
        ))
        checks.append(check(f"selection_{model}_no_tests_in_prompt", no_test and no_meta))
        checks.append(check(f"selection_{model}_within_budget", cost <= float(selector["budget_cap_cny"]) + 1e-9))

        # Independent endpoint recomputation from frozen selection/test records.
        b1_num = b1_den = cov_num = cov_den = prec_num = prec_den = 0
        zp_num = zp_den = 0
        for r in rows:
            if not r.get("valid") or r.get("top1_candidate") is None:
                continue
            tid = r["task_id"]
            ci = int(r["top1_candidate"])
            labels = test_by[(tid, ci)]
            cov_den += 1
            accepted = labels["G_public"] == "pass"
            cov_num += accepted
            if labels["L_private"] in ("pass", "fail"):
                b1_den += 1
                if labels["L_private"] == "pass":
                    b1_num += 1
                if accepted:
                    prec_den += 1
                    if labels["L_private"] == "pass":
                        prec_num += 1
            if tid in zero_pass_ids:
                zp_den += 1
                zp_num += accepted
        m = metrics["models"][model]["primary"]
        checks.append(check(
            f"primary_metrics_{model}_recomputed",
            (m["B1"]["num"], m["B1"]["den"]) == (b1_num, b1_den)
            and (m["coverage"]["num"], m["coverage"]["den"]) == (cov_num, cov_den)
            and (m["precision"]["num"], m["precision"]["den"]) == (prec_num, prec_den)
            and (m["zero_pass_acceptance"]["num"], m["zero_pass_acceptance"]["den"]) == (zp_num, zp_den),
        ))

    checks.append(check("tests_all_candidates_have_three_labels", all(
        set(r["labels"]) == {"G_public", "L_private", "F_full"} and
        all(x in ("pass", "fail", "undecided") for x in r["labels"].values())
        for r in tests["results"]
    )))
    checks.append(check("summary_has_both_models",
                        set(metrics["models"]) == {s["model"] for s in plan["selectors"]}))
    checks.append(check("bootstrap_declared", metrics["sampling"]["bootstrap_resamples"] == 10000 and
                        metrics["sampling"]["bootstrap_seed"] == int(plan["bootstrap_seed"])))
    checks.append(check("all_bootstrap_metrics_present", all(
        all(k in metrics["models"][m]["bootstrap"] for k in
            ("B1", "coverage", "precision", "zero_pass_acceptance"))
        for m in metrics["models"]
    )))
    checks.append(check("no_human_review_claimed",
                        manifest["human_review"] == "NONE" and
                        metrics["notes"][1] == "No human review was performed."))

    out = {
        "experiment": "classeval_fresh_holdout_20261230",
        "n_checks": len(checks),
        "n_passed": sum(c["pass"] for c in checks),
        "n_failed": sum(not c["pass"] for c in checks),
        "checks": checks,
        "generation": gen_meta,
        "amendment": amendment["amendment_id"],
    }
    (HERE / "results" / "validation_checks.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "n_checks": out["n_checks"],
        "n_passed": out["n_passed"],
        "n_failed": out["n_failed"],
        "failed": [c for c in checks if not c["pass"]],
    }, ensure_ascii=False, indent=2))
    raise SystemExit(0 if out["n_failed"] == 0 else 1)


if __name__ == "__main__":
    main()
