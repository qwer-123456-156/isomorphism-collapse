# -*- coding: utf-8 -*-
"""Create the pre-API freeze manifest. Refuses to run if result artifacts exist."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from classeval_common import HERE, sha256_file, sha256_text

BJ = ZoneInfo("Asia/Shanghai")
FORBIDDEN = [
    HERE / "results" / "candidate_pools.json",
    HERE / "results" / "test_results.json",
    HERE / "results" / "summary_metrics.json",
    HERE / "results" / "generation" / "kimi-k3.1-pro" / "generation_records.json",
    HERE / "results" / "generation" / "qwen4-max" / "generation_records.json",
    HERE / "results" / "generation" / "gemma-2-2b-it-q4km" / "generation_records.json",
    HERE / "results" / "selection" / "deepseek-v4-pro" / "records_all.json",
    HERE / "results" / "selection" / "deepseek-flash" / "records_all.json",
]


def main() -> None:
    existing = [str(p.relative_to(HERE)) for p in FORBIDDEN if p.exists()]
    if existing:
        raise SystemExit(f"refusing to freeze: result artifacts already exist: {existing}")
    data = json.loads((HERE / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))
    qc = json.loads((HERE / "results" / "reference_qc_87.json").read_text(encoding="utf-8"))
    overlap = json.loads((HERE / "results" / "overlap_audit.json").read_text(encoding="utf-8"))
    prompts = json.loads((HERE / "data" / "classeval_prompts.json").read_text(encoding="utf-8"))
    plan = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
    if data["n_tasks"] != 87 or qc["n_reference_passed"] != 87 or qc["n_reference_failed"] != 0:
        raise SystemExit("freeze consistency check failed")
    if overlap["new_task_id_overlap"] or overlap["new_task_key_overlap"] or overlap["exact_normalized_spec_overlap"]:
        raise SystemExit("overlap audit is not zero")
    if len(prompts["tasks"]) != 87:
        raise SystemExit("prompt tasks count mismatch")
    for t in prompts["tasks"]:
        if "test" in t or "solution" in t:
            raise SystemExit(f"test-blind prompt view has forbidden fields: {t['task_id']}")

    rel_files = [
        "experiment_spec.md",
        "model_plan.json",
        "README.md",
        "classeval_common.py",
        "api_helpers.py",
        "run_selected_tests.py",
        "build_tasks.py",
        "build_prompt_data.py",
        "apply_reference_qc.py",
        "run_reference_qc.py",
        "overlap_audit.py",
        "run_generation.py",
        "build_candidate_pools.py",
        "run_selection.py",
        "run_candidate_tests.py",
        "analyze_holdout.py",
        "make_prereg_manifest.py",
        "data/ClassEval_data.json",
        "data/LICENSE",
        "data/classeval_tasks_87.json",
        "data/classeval_tasks_91.json",
        "data/classeval_prompts.json",
        "results/reference_qc_87.json",
        "results/reference_qc_91.json",
        "results/overlap_audit.json",
        "../collu_fresh_holdout_20261230/run_selector_holdout.py",
    ]
    files = {}
    for rel in rel_files:
        p = (HERE / rel).resolve()
        if not p.is_file():
            raise SystemExit(f"missing freeze input: {rel}")
        files[rel] = sha256_file(p)

    budgets = {
        g["model_id"]: {"kind": "generation", "budget_cap_cny": float(g["budget_cap_cny"])}
        for g in plan["generators"]
    }
    for s in plan["selectors"]:
        budgets[s["model"]] = {"kind": "selection", "budget_cap_cny": float(s["budget_cap_cny"])}
    total_cap = sum(v["budget_cap_cny"] for v in budgets.values())

    manifest = {
        "experiment": "classeval_fresh_holdout_20261230",
        "status": "PREREGISTERED_BEFORE_ANY_GENERATION_OR_SELECTION_CALL",
        "created_at_beijing": datetime.now(BJ).isoformat(timespec="seconds"),
        "user_instruction": "user said 开始吧 on 2026-12-30 after the new-holdout design draft",
        "measurement_status_at_manifest": {
            "generation_calls": 0,
            "selection_calls": 0,
            "candidate_tests_executed": 0,
            "candidate_pass_labels_stored": 0,
            "human_review": False,
        },
        "design_reference": {
            "path": "../new_holdout_design_20261230/PROTOCOL_DRAFT_20261230.md",
            "status_at_freeze": "design draft adapted by the frozen experiment_spec.md",
            "frozen_changes": [
                "new source selected: ClassEval commit b65913a7980a8a59f77a1f2b97f7bca78c2d0909",
                "target reduced to all 87 eligible tasks",
                "generation changed to one sample per generator per task for budget control",
                "two local/API non-DeepSeek generators plus one local generator selected",
            ],
        },
        "source": {
            "name": "ClassEval",
            "repo": "FudanSELab/ClassEval",
            "commit": "b65913a7980a8a59f77a1f2b97f7bca78c2d0909",
            "commit_date_utc": data["source_commit_date_utc"],
            "license": "MIT",
            "source_file": "data/ClassEval_data.json",
            "source_file_sha256": sha256_file(HERE / "data" / "ClassEval_data.json"),
            "n_source_tasks": 100,
            "n_tasks_frozen": 87,
            "excluded_initial": data["excluded"],
            "excluded_reference_qc": data["reference_qc_excluded"],
            "test_split_rule": (
                "method-level stable SHA-256 order; visible=max(2,floor(n/3)); "
                "remaining methods private; no assertion edits"
            ),
            "n_public_test_methods": sum(t["n_public_tests"] for t in data["tasks"]),
            "n_private_test_methods": sum(t["n_private_tests"] for t in data["tasks"]),
            "reference_qc": {
                "tasks_passed": qc["n_reference_passed"],
                "tasks_failed": qc["n_reference_failed"],
            },
            "exact_overlap_with_prior_355_tasks": {
                "task_id": 0,
                "task_key": 0,
                "class_name_vs_old_task_id": 0,
                "normalized_spec": 0,
            },
        },
        "models": {
            "generation_models": [
                {
                    "model_id": g["model_id"],
                    "vendor": g["vendor"],
                    "family": g["family"],
                    "budget_cap_cny": g["budget_cap_cny"],
                } for g in plan["generators"]
            ],
            "selector_models": [
                {
                    "model": s["model"],
                    "role": s["role"],
                    "budget_cap_cny": s["budget_cap_cny"],
                } for s in plan["selectors"]
            ],
        },
        "planned_calls": {
            "generation": 87 * 3 * 1,
            "selection_max_per_model": 87 * 3 * 3,
            "selection_max_total": 87 * 3 * 3 * 2,
            "candidate_test_groups_max": 87 * 3 * 2,
        },
        "budgets_cny": budgets,
        "budget_total_cap_cny": total_cap,
        "run_seeds": plan["run_seeds"],
        "bootstrap_seed": plan["bootstrap_seed"],
        "bootstrap_resamples": plan["bootstrap_resamples"],
        "candidate_pool": {
            "generation_samples_per_task_per_model": 1,
            "max_candidates_per_task": 3,
            "min_candidates_per_task": 2,
            "selection_rule": (
                "syntax/class/required-methods valid only; no task tests; dedupe by code SHA-256; "
                "prefer one per generator then fill to 3 by code SHA-256"
            ),
        },
        "primary_endpoints": [
            "B1 hit = top-1 L=pass / valid attempts with top-1 L conclusive",
            "I1 coverage = accepted / all valid attempts",
            "I1 precision = accepted and L=pass / accepted with L conclusive",
            "zero-pass acceptance = accepted / all valid attempts on fully judgeable zero-pass tasks",
            "judgeable shares and accepted-undecided counts",
        ],
        "sensitivity": [
            "all L/G undecided treated as fail",
            "all L/G undecided treated as pass",
            "missing planned selection records: B1=0, coverage=not accepted",
        ],
        "task_cluster_bootstrap": "tasks resampled with all seeds/rotations/attempts; percentile 95%; denominator zero => NA",
        "no_ability_gate": True,
        "no_old_results_backfilled": True,
        "human_review": "NONE",
        "limitations_at_freeze": [
            "ClassEval is public and may be in model pretraining data",
            "ClassEval tests are split deterministically rather than natively public/private",
            "Kimi K3.1 Pro cannot disable thinking; reasoning_effort=low is frozen",
            "no external model replication or independent human blind review",
            "two of three generator candidates are local small models; CPU time is not monetized",
        ],
        "files_sha256": files,
    }
    out = HERE / "preregistration_manifest.json"
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "status": manifest["status"],
        "n_files_hashed": len(files),
        "n_tasks": 87,
        "planned_calls": manifest["planned_calls"],
        "budget_total_cap_cny": total_cap,
        "manifest_sha256": sha256_text(out.read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
