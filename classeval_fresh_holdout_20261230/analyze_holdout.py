# -*- coding: utf-8 -*-
"""Endpoint analysis for the frozen ClassEval selector holdout."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from classeval_common import HERE, sha256_text

PLAN = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
POOLS = json.loads((HERE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))
TESTS = json.loads((HERE / "results" / "test_results.json").read_text(encoding="utf-8"))
POOL_TASKS = POOLS["pools"]
N_TASKS = len(POOL_TASKS)
SEEDS = [int(x) for x in PLAN["run_seeds"]]
W = int(PLAN["bootstrap_resamples"])
BOOT_SEED = int(PLAN["bootstrap_seed"])


def ratio(num: int, den: int):
    return None if den == 0 else num / den


def json_ready(x):
    if isinstance(x, float) and (np.isnan(x) or np.isinf(x)):
        return None
    return x


def task_classes(task_info: dict, mode: str = "primary") -> dict:
    out = {}
    for tid, info in task_info.items():
        labels = info["candidate_labels"]
        if mode == "primary":
            if any(l not in ("pass", "fail") for l in labels):
                out[tid] = None
                continue
            use = labels
        elif mode == "fail":
            use = ["pass" if l == "pass" else "fail" for l in labels]
        elif mode == "pass":
            use = ["fail" if l == "fail" else "pass" for l in labels]
        else:
            raise ValueError(mode)
        out[tid] = sum(l == "pass" for l in use)
    return out


def task_class_name(m: int | None) -> str:
    if m is None:
        return "unclassified"
    if m == 0:
        return "zero_pass"
    if m == 1:
        return "one_pass"
    return "multi_pass"


def load_task_info() -> dict:
    labels = {}
    for row in TESTS["results"]:
        labels[(row["task_id"], row["candidate_index"])] = row["labels"]
    info = {}
    for pool in POOL_TASKS:
        labs = []
        for ci in range(pool["n_options"]):
            lab = labels.get((pool["task_id"], ci), {
                "G_public": "undecided", "L_private": "undecided", "F_full": "undecided"
            })
            labs.append(lab)
        info[pool["task_id"]] = {
            "task_id": pool["task_id"],
            "task_index": pool["task_index"],
            "class_name": pool["class_name"],
            "n_options": pool["n_options"],
            "candidate_labels": [x["L_private"] for x in labs],
            "candidate_gate_labels": [x["G_public"] for x in labs],
            "candidate_full_labels": [x["F_full"] for x in labs],
        }
    return info


def build_attempts(model: str, info: dict) -> dict:
    p = HERE / "results" / "selection" / model / "records_all.json"
    records = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    planned = sum(len(task["candidate_labels"]) * len(SEEDS) for task in info.values())
    out = []
    for r in records:
        tid = r.get("task_id")
        ti = info.get(tid)
        if ti is None:
            continue
        valid = bool(r.get("valid")) and r.get("top1_candidate") is not None
        ci = r.get("top1_candidate")
        if valid:
            gl = ti["candidate_gate_labels"][ci]
            ll = ti["candidate_labels"][ci]
            fl = ti["candidate_full_labels"][ci]
        else:
            gl = ll = fl = "undecided"
        out.append({
            "model": model,
            "task_id": tid,
            "task_index": int(r["task_index"]),
            "run_seed": int(r["run_seed"]),
            "order_rotation": int(r["order_rotation"]),
            "n_options": int(r["n_options"]),
            "valid": valid,
            "top1_candidate": ci,
            "accepted": valid and gl == "pass",
            "G": gl if valid else "missing",
            "L": ll if valid else "missing",
            "F": fl if valid else "missing",
            "selection_status": r.get("status"),
            "cost_cny": float((r.get("api") or {}).get("cost_cny") or 0.0),
        })
    return {"model": model, "attempts": out, "planned": planned}


def make_tagged_attempts(attempts: list[dict], mode: str = "primary") -> list[dict]:
    out = []
    for a in attempts:
        if not a["valid"]:
            continue
        b = dict(a)
        if mode == "fail":
            if b["L"] == "undecided":
                b["L"] = "fail"
            if b["G"] == "undecided":
                b["G"] = "fail"
            b["accepted"] = b["G"] == "pass"
        elif mode == "pass":
            if b["L"] == "undecided":
                b["L"] = "pass"
            if b["G"] == "undecided":
                b["G"] = "pass"
            b["accepted"] = b["G"] == "pass"
        out.append(b)
    return out


def core_stats(attempts: list[dict], classes: dict, require_L: bool) -> dict:
    # B1
    b1_den = [a for a in attempts if (not require_L) or a["L"] in ("pass", "fail")]
    b1_num = [a for a in b1_den if a["L"] == "pass"]
    # coverage
    cov_den = list(attempts)
    cov_num = [a for a in cov_den if a["accepted"]]
    # precision
    prec_den = [a for a in attempts if a["accepted"] and ((not require_L) or a["L"] in ("pass", "fail"))]
    prec_num = [a for a in prec_den if a["L"] == "pass"]
    # zero-pass
    zp_tasks = {tid for tid, m in classes.items() if m == 0}
    zp_attempts = [a for a in attempts if a["task_id"] in zp_tasks]
    zp_num = [a for a in zp_attempts if a["accepted"]]
    return {
        "B1": {"num": len(b1_num), "den": len(b1_den), "estimate": ratio(len(b1_num), len(b1_den))},
        "coverage": {"num": len(cov_num), "den": len(cov_den), "estimate": ratio(len(cov_num), len(cov_den))},
        "precision": {"num": len(prec_num), "den": len(prec_den), "estimate": ratio(len(prec_num), len(prec_den))},
        "zero_pass_acceptance": {
            "num": len(zp_num), "den": len(zp_attempts), "estimate": ratio(len(zp_num), len(zp_attempts)),
            "zero_pass_tasks": len(zp_tasks),
            "zero_pass_wrong_accepts": len(zp_num),
        },
    }


def per_task_arrays(attempts: list[dict], info: dict) -> dict:
    order = [pool["task_id"] for pool in POOL_TASKS]
    idx = {tid: i for i, tid in enumerate(order)}
    n = len(order)
    arr = {
        "b1_num": np.zeros(n), "b1_den": np.zeros(n),
        "cov_num": np.zeros(n), "cov_den": np.zeros(n),
        "prec_num": np.zeros(n), "prec_den": np.zeros(n),
    }
    for a in attempts:
        if not a["valid"]:
            continue
        i = idx[a["task_id"]]
        arr["cov_den"][i] += 1
        if a["accepted"]:
            arr["cov_num"][i] += 1
        if a["L"] in ("pass", "fail"):
            arr["b1_den"][i] += 1
            if a["L"] == "pass":
                arr["b1_num"][i] += 1
            if a["accepted"]:
                arr["prec_den"][i] += 1
                if a["L"] == "pass":
                    arr["prec_num"][i] += 1
    classes = task_classes(info, "primary")
    zp = np.array([classes.get(tid) == 0 for tid in order])
    arr["zp_num"] = arr["cov_num"] * zp
    arr["zp_den"] = arr["cov_den"] * zp
    return arr


def bootstrap_ratio(num: np.ndarray, den: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(num)
    if n == 0:
        return {"estimate": None, "ci95_low": None, "ci95_high": None,
                "n_resamples": W, "n_non_na": 0, "n_na": W,
                "point_num": 0, "point_den": 0}
    point_num = float(num.sum())
    point_den = float(den.sum())
    draws = rng.integers(0, n, size=(W, n))
    bnum = num[draws].sum(axis=1)
    bden = den[draws].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = np.where(bden > 0, bnum / bden, np.nan)
    finite = vals[np.isfinite(vals)]
    if finite.size:
        lo, hi = np.percentile(finite, [2.5, 97.5]).tolist()
    else:
        lo = hi = None
    return {
        "estimate": ratio(point_num, point_den),
        "ci95_low": lo,
        "ci95_high": hi,
        "n_resamples": W,
        "n_non_na": int(finite.size),
        "n_na": int(W - finite.size),
        "point_num": int(point_num),
        "point_den": int(point_den),
    }


def metrics_for_attempts(attempts: list[dict], info: dict, label_transform=None) -> dict:
    # Primary-only descriptive block; used for strata and seed summaries.
    classes = task_classes(info, "primary")
    return core_stats(attempts, classes, require_L=True)


def summarize_model(model: str, data: dict, info: dict) -> dict:
    attempts = data["attempts"]
    valid = [a for a in attempts if a["valid"]]
    classes = task_classes(info, "primary")
    primary = core_stats(valid, classes, require_L=True)
    fail = core_stats(make_tagged_attempts(attempts, "fail"), task_classes(info, "fail"), require_L=False)
    pas = core_stats(make_tagged_attempts(attempts, "pass"), task_classes(info, "pass"), require_L=False)

    all_conclusive = sum(all(x in ("pass", "fail") for x in t["candidate_labels"]) for t in info.values())
    cand_conclusive = sum(x in ("pass", "fail") for t in info.values() for x in t["candidate_labels"])
    cand_total = sum(len(t["candidate_labels"]) for t in info.values())
    accepted_final_undecided = sum(a["accepted"] and a["L"] == "undecided" for a in valid)
    accepted_wrong = sum(a["accepted"] and a["L"] == "fail" for a in valid)
    gate_conclusive = sum(a["G"] in ("pass", "fail") for a in valid)

    arr = per_task_arrays(valid, info)
    rng_main = np.random.default_rng(BOOT_SEED)
    boot = {}
    for name, num_key, den_key in [
        ("B1", "b1_num", "b1_den"),
        ("coverage", "cov_num", "cov_den"),
        ("precision", "prec_num", "prec_den"),
    ]:
        boot[name] = bootstrap_ratio(arr[num_key], arr[den_key], rng_main)
    rng_zp = np.random.default_rng(BOOT_SEED)
    zp_num = arr["zp_num"][arr["zp_den"] > 0]
    zp_den = arr["zp_den"][arr["zp_den"] > 0]
    boot["zero_pass_acceptance"] = bootstrap_ratio(zp_num, zp_den, rng_zp)

    # Attempt-weighted expected B1 under a uniform random choice among candidates.
    classified = [t for t in info.values() if len(t["candidate_labels"]) and
                  all(x in ("pass", "fail") for x in t["candidate_labels"])]
    base_num = 0.0
    base_den = 0.0
    for t in classified:
        m = sum(x == "pass" for x in t["candidate_labels"])
        k = len(t["candidate_labels"])
        atts = [a for a in valid if a["task_id"] == t["task_id"]]
        base_num += len(atts) * (m / k)
        base_den += len(atts)

    by_seed = {}
    for seed in SEEDS:
        by_seed[str(seed)] = metrics_for_attempts(
            [a for a in valid if a["run_seed"] == seed], info
        )

    by_n = {}
    for k in sorted({t["n_options"] for t in info.values()}):
        by_n[str(k)] = metrics_for_attempts(
            [a for a in valid if a["n_options"] == k], info
        )
    by_class = {}
    for cls in ("zero_pass", "one_pass", "multi_pass", "unclassified"):
        tids = {tid for tid, m in classes.items() if task_class_name(m) == cls}
        by_class[cls] = metrics_for_attempts(
            [a for a in valid if a["task_id"] in tids], info
        )

    planned = int(data["planned"])
    missing = planned - len(attempts)
    invalid_records = sum(not a["valid"] for a in attempts)
    conservative = {
        "planned_attempts": planned,
        "observed_records": len(attempts),
        "missing_records": missing,
        "invalid_records": invalid_records,
        "B1_missing_as_miss": {
            "num": primary["B1"]["num"],
            "den": planned,
            "estimate": ratio(primary["B1"]["num"], planned),
        },
        "coverage_missing_as_not_accepted": {
            "num": primary["coverage"]["num"],
            "den": planned,
            "estimate": ratio(primary["coverage"]["num"], planned),
        },
    }

    return {
        "model": model,
        "planned_attempts": planned,
        "observed_records": len(attempts),
        "valid_attempts": len(valid),
        "valid_rate": ratio(len(valid), planned),
        "invalid_attempts": invalid_records,
        "missing_records": missing,
        "primary": primary,
        "bootstrap": boot,
        "full_sensitivity": {"undecided_as_fail": fail, "undecided_as_pass": pas},
        "judgeability": {
            "tasks_with_candidate_pool": N_TASKS,
            "tasks_all_candidates_final_conclusive": all_conclusive,
            "task_final_judgeable_share": ratio(all_conclusive, N_TASKS),
            "candidate_final_conclusive": cand_conclusive,
            "candidate_total": cand_total,
            "candidate_final_judgeable_share": ratio(cand_conclusive, cand_total),
            "valid_attempt_top1_final_conclusive": sum(a["L"] in ("pass", "fail") for a in valid),
            "valid_attempt_top1_final_judgeable_share": ratio(
                sum(a["L"] in ("pass", "fail") for a in valid), len(valid)
            ),
            "valid_attempt_top1_gate_conclusive": gate_conclusive,
            "gate_judgeable_share": ratio(gate_conclusive, len(valid)),
            "accepted_final_undecided": accepted_final_undecided,
            "accepted_final_fail": accepted_wrong,
        },
        "random_baseline_expected_B1_on_classified_attempts": ratio(base_num, base_den),
        "by_seed": by_seed,
        "by_n_options": by_n,
        "by_task_class": by_class,
        "all_planned_conservative": conservative,
        "selection_cost_cny": sum(a["cost_cny"] for a in attempts),
    }


def main() -> None:
    info = load_task_info()
    classes = task_classes(info, "primary")
    models = [s["model"] for s in PLAN["selectors"]]
    model_results = {}
    attempts_out = []
    for model in models:
        data = build_attempts(model, info)
        attempts_out.extend(data["attempts"])
        model_results[model] = summarize_model(model, data, info)

    task_rows = []
    for pool in POOL_TASKS:
        t = info[pool["task_id"]]
        m = classes[pool["task_id"]]
        task_rows.append({
            "task_id": t["task_id"],
            "task_index": t["task_index"],
            "class_name": t["class_name"],
            "n_options": t["n_options"],
            "n_private_passing_candidates": m,
            "task_class": task_class_name(m),
            "candidate_labels": json.dumps(t["candidate_labels"]),
            "candidate_gate_labels": json.dumps(t["candidate_gate_labels"]),
        })
    with (HERE / "results" / "task_labels.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(task_rows[0].keys()))
        w.writeheader()
        w.writerows(task_rows)
    with (HERE / "results" / "attempts.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(attempts_out[0].keys()))
        w.writeheader()
        w.writerows(attempts_out)

    candidate_rows = []
    for row in TESTS["results"]:
        candidate_rows.append({
            "task_id": row["task_id"],
            "task_index": row["task_index"],
            "candidate_index": row["candidate_index"],
            "generator_model": row["generator_model"],
            "public": row["labels"]["G_public"],
            "private": row["labels"]["L_private"],
            "full": row["labels"]["F_full"],
        })
    with (HERE / "results" / "candidate_labels.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(candidate_rows[0].keys()))
        w.writeheader()
        w.writerows(candidate_rows)

    gen_summary = {}
    n_source_prompt_tasks = len(
        json.loads((HERE / "data" / "classeval_prompts.json").read_text(encoding="utf-8"))["tasks"]
    )
    for gen in PLAN["generators"]:
        p = HERE / "results" / "generation" / gen["model_id"] / "generation_records.json"
        rows = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        gen_summary[gen["model_id"]] = {
            "planned": n_source_prompt_tasks,
            "records": len(rows),
            "ok": sum(r.get("status") == "ok" for r in rows),
            "valid": sum(bool(r.get("valid")) for r in rows),
            "finish_reason_counts": dict(Counter(r.get("finish_reason") for r in rows)),
            "estimated_cost_cny": sum(
                float((r.get("api") or {}).get("cost_estimate_cny") or 0.0) for r in rows
            ),
        }

    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "inputs": {
            "pools_sha256": sha256_text((HERE / "results" / "candidate_pools.json").read_text(encoding="utf-8")),
            "test_results_sha256": sha256_text((HERE / "results" / "test_results.json").read_text(encoding="utf-8")),
        },
        "n_tasks_with_pool": N_TASKS,
        "task_class_counts": dict(Counter(task_class_name(m) for m in classes.values())),
        "task_class_counts_exact": dict(Counter(str(m) if m is not None else "unclassified" for m in classes.values())),
        "models": model_results,
        "generation": gen_summary,
        "sampling": {
            "bootstrap_unit": "task; all seeds/rotations/attempts travel together",
            "bootstrap_resamples": W,
            "bootstrap_seed": BOOT_SEED,
            "ci": "percentile 95%",
            "zero_denominator": "NA; no imputation",
        },
        "notes": [
            "No old Collu-Bench results were used as inputs or backfilled.",
            "No human review was performed.",
            "Tests are official ClassEval tests split at method level before candidate generation.",
        ],
    }
    out = HERE / "results" / "summary_metrics.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "sha256": sha256_text(out.read_text(encoding="utf-8")),
        "task_class_counts": payload["task_class_counts"],
        "models": {
            m: {
                "B1": model_results[m]["primary"]["B1"],
                "coverage": model_results[m]["primary"]["coverage"],
                "precision": model_results[m]["primary"]["precision"],
                "zero_pass_acceptance": model_results[m]["primary"]["zero_pass_acceptance"],
            } for m in models
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
