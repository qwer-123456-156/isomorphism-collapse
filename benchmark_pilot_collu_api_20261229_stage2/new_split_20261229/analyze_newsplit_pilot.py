# -*- coding: utf-8 -*-
"""Read-only diagnostics for the independent new-split hosted-API pilot.

Reads saved records for deepseek-v4-pro and deepseek-flash. It does not call a
model or modify any prior experiment. Analyses beyond the preregistered
capability gate are explicitly exploratory/post hoc.
"""
from __future__ import annotations

import collections
import csv
import json
import random
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
BOOT_N = 10000
BOOT_SEED = 20261229
LETTERS = ["A", "B", "C"]


def cluster_bootstrap_ci(values: list[float], n_boot: int = BOOT_N, seed: int = BOOT_SEED) -> dict:
    vals = [float(x) for x in values]
    n = len(vals)
    point = sum(vals) / n if n else None
    if not n:
        return {"point": None, "ci_low": None, "ci_high": None, "n_tasks": 0}
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        total = 0.0
        for _j in range(n):
            total += vals[rng.randrange(n)]
        boots.append(total / n)
    boots.sort()
    return {
        "point": point,
        "ci_low": boots[int(0.025 * (n_boot - 1))],
        "ci_high": boots[int(0.975 * (n_boot - 1))],
        "n_tasks": n, "n_boot": n_boot, "seed": seed,
    }


def percentile_ci(values: list[float]) -> dict:
    vals = sorted(values)
    n = len(vals)
    return {
        "ci_low": vals[int(0.025 * (n - 1))],
        "ci_high": vals[int(0.975 * (n - 1))],
        "n_boot": n, "seed": BOOT_SEED,
    }


def load_policy_counts(model: str, policies: list[str]) -> dict:
    """Per-task [accepted_correct, accepted_wrong, reviewed, total] from predictions.csv."""
    with (HERE / "results" / model / "predictions.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    counts = {p: collections.defaultdict(lambda: [0, 0, 0, 0]) for p in policies}
    for r in rows:
        p = r["policy"]
        if p not in counts:
            continue
        ti = int(r["task_index"])
        reviewed = str(r["review"]).lower() == "true"
        correct = str(r["candidate_correct"]).lower() == "true"
        v = counts[p][ti]
        v[3] += 1
        if reviewed:
            v[2] += 1
        elif correct:
            v[0] += 1
        else:
            v[1] += 1
    return counts


def metric_from_counts(v: list[int]) -> dict:
    ac, aw, reviewed, n = v
    accepted = ac + aw
    return {
        "precision": (ac / accepted) if accepted else None,
        "coverage": (accepted / n) if n else None,
        "review_fraction": (reviewed / n) if n else None,
    }


def policy_bootstrap(model: str) -> dict:
    """Post-hoc uncertainty for the preregistered policies, clustered by task."""
    policies = ["i1", "i2", "b2_matched", "b6_random_review"]
    counts = load_policy_counts(model, policies)
    tasks = sorted(counts["i1"])
    observed = {}
    for p in policies:
        total = [0, 0, 0, 0]
        for ti in tasks:
            for j in range(4):
                total[j] += counts[p][ti][j]
        observed[p] = metric_from_counts(total)
    traces = {p: {"precision": [], "coverage": [], "review_fraction": []} for p in policies}
    diff_traces = {
        "i1_minus_b2_matched_precision": [],
        "i1_minus_b6_random_review_precision": [],
    }
    rng = random.Random(BOOT_SEED)
    for _ in range(BOOT_N):
        sampled = [tasks[rng.randrange(len(tasks))] for _ in range(len(tasks))]
        cur = {}
        for p in policies:
            total = [0, 0, 0, 0]
            for ti in sampled:
                v = counts[p][ti]
                for j in range(4):
                    total[j] += v[j]
            cur[p] = metric_from_counts(total)
            for k in traces[p]:
                if cur[p][k] is not None:
                    traces[p][k].append(cur[p][k])
        if cur["i1"]["precision"] is not None:
            for key, other in [
                ("i1_minus_b2_matched_precision", "b2_matched"),
                ("i1_minus_b6_random_review_precision", "b6_random_review"),
            ]:
                if cur[other]["precision"] is not None:
                    diff_traces[key].append(cur["i1"]["precision"] - cur[other]["precision"])
    out = {
        "note": "Post-hoc task-cluster bootstrap (all 160 new-split tasks, all 3 runs per sampled task, 10,000 resamples). The preregistered gate is separately in capability_gate; these intervals are uncertainty summaries, not extra decision gates.",
        "policies": {},
        "differences": {},
    }
    for p in policies:
        out["policies"][p] = {
            "precision": {"point": observed[p]["precision"], **percentile_ci(traces[p]["precision"])},
            "coverage": {"point": observed[p]["coverage"], **percentile_ci(traces[p]["coverage"])},
            "review_fraction": {"point": observed[p]["review_fraction"], **percentile_ci(traces[p]["review_fraction"])},
        }
    for key, other in [
        ("i1_minus_b2_matched_precision", "b2_matched"),
        ("i1_minus_b6_random_review_precision", "b6_random_review"),
    ]:
        out["differences"][key] = {
            "point": (observed["i1"]["precision"] - observed[other]["precision"])
            if observed["i1"]["precision"] is not None and observed[other]["precision"] is not None else None,
            **percentile_ci(diff_traces[key]),
        }
    return out


def paired_inter_model_bootstrap() -> dict:
    """Post-hoc comparison of the secondary Flash model against primary V4-Pro."""
    policies = ["b1", "i1"]
    counts = {m: load_policy_counts(m, policies) for m in MODELS}
    tasks = sorted(counts[MODELS[0]]["b1"])

    def observed(model: str, policy: str) -> dict:
        total = [0, 0, 0, 0]
        for ti in tasks:
            for j in range(4):
                total[j] += counts[model][policy][ti][j]
        return metric_from_counts(total)

    obs = {m: {p: observed(m, p) for p in policies} for m in MODELS}
    b1_diff, i1_diff = [], []
    rng = random.Random(BOOT_SEED)
    for _ in range(BOOT_N):
        sampled = [tasks[rng.randrange(len(tasks))] for _ in range(len(tasks))]
        vals = {}
        for m in MODELS:
            for p in policies:
                total = [0, 0, 0, 0]
                for ti in sampled:
                    v = counts[m][p][ti]
                    for j in range(4):
                        total[j] += v[j]
                vals[(m, p)] = metric_from_counts(total)
        b1_diff.append(vals[("deepseek-flash", "b1")]["precision"] - vals[("deepseek-v4-pro", "b1")]["precision"])
        if vals[("deepseek-flash", "i1")]["precision"] is not None and vals[("deepseek-v4-pro", "i1")]["precision"] is not None:
            i1_diff.append(vals[("deepseek-flash", "i1")]["precision"] - vals[("deepseek-v4-pro", "i1")]["precision"])
    return {
        "note": "Post-hoc paired task-cluster bootstrap (same 160 sampled tasks for both models). Pre-registered primary remains deepseek-v4-pro; this does not change that.",
        "b1_accuracy_flash_minus_v4pro": {
            "point": obs["deepseek-flash"]["b1"]["precision"] - obs["deepseek-v4-pro"]["b1"]["precision"],
            **percentile_ci(b1_diff),
        },
        "i1_precision_flash_minus_v4pro": {
            "point": (obs["deepseek-flash"]["i1"]["precision"] - obs["deepseek-v4-pro"]["i1"]["precision"]),
            **percentile_ci(i1_diff),
        },
    }


def analyze_model(model: str, data: dict, tasks: list[dict]) -> tuple[dict, dict]:
    d = HERE / "results" / model
    recs = json.loads((d / "records_all.json").read_text(encoding="utf-8"))
    summary = json.loads((d / "summary_metrics.json").read_text(encoding="utf-8"))
    by_task = collections.defaultdict(list)
    for r in recs:
        by_task[r["task_index"]].append(r)
    tbi = {t["task_index"]: t for t in tasks}

    # Task-cluster bootstrap for the preregistered B1 capability gate.
    per_task_b1 = [statistics.mean(1.0 if r["top1_correct"] else 0.0 for r in by_task[ti])
                   for ti in sorted(by_task)]
    b1_ci = cluster_bootstrap_ci(per_task_b1)
    capability_gate = {
        "preregistered": True,
        "definition": "pooled B1 top1 >= 45.0% AND task-cluster bootstrap 95% CI lower bound > 33.3%",
        "point": b1_ci["point"], "ci_low": b1_ci["ci_low"], "ci_high": b1_ci["ci_high"],
        "n_tasks": b1_ci["n_tasks"], "n_boot": BOOT_N, "seed": BOOT_SEED,
        "threshold_point": 0.45, "threshold_ci_low": 1.0 / 3.0,
        "passed": bool(b1_ci["point"] >= 0.45 and b1_ci["ci_low"] > 1.0 / 3.0),
        "summary_file_value": summary.get("capability_gate"),
    }

    # Calibration: confidence is p_top1; y is whether top1 is correct.
    brier_terms = []
    bins = collections.defaultdict(lambda: {"n": 0, "correct": 0, "sum_conf": 0.0})
    for r in recs:
        conf = float(r["p_top1"])
        y = 1.0 if r["top1_correct"] else 0.0
        brier_terms.append((conf - y) ** 2)
        b = min(9, int(conf * 10.0))
        bins[b]["n"] += 1
        bins[b]["correct"] += int(y)
        bins[b]["sum_conf"] += conf
    ece = 0.0
    bin_rows = []
    for b, v in sorted(bins.items()):
        if not v["n"]:
            continue
        acc = v["correct"] / v["n"]
        mean_conf = v["sum_conf"] / v["n"]
        ece += (v["n"] / len(recs)) * abs(acc - mean_conf)
        bin_rows.append({
            "bin": f"[{b/10:.1f},{(b+1)/10:.1f}{']' if b == 9 else ')'}",
            "n": v["n"], "accuracy": acc, "mean_confidence": mean_conf,
        })
    calibration = {
        "n": len(recs),
        "mean_confidence": statistics.mean(float(r["p_top1"]) for r in recs),
        "accuracy": statistics.mean(1.0 if r["top1_correct"] else 0.0 for r in recs),
        "brier": statistics.mean(brier_terms),
        "ece_10bin": ece,
        "bins": bin_rows,
    }

    # Position / order diagnostics.
    pos_acc = collections.defaultdict(lambda: [0, 0])
    gold_counts = collections.Counter()
    top1_counts = collections.Counter()
    for r in recs:
        pos = r["correct_presentation_position"]
        pos_acc[pos][1] += 1
        pos_acc[pos][0] += int(bool(r["top1_correct"]))
        gold_counts[pos] += 1
        top1_counts[r["top1_presentation_position"]] += 1
    position_balanced = None
    if pos_acc:
        position_balanced = statistics.mean(v[0] / v[1] for v in pos_acc.values() if v[1])
    position = {
        "correct_position_counts": {str(k): gold_counts[k] for k in sorted(gold_counts)},
        "top1_selection_position_counts": {str(k): top1_counts[k] for k in sorted(top1_counts)},
        "accuracy_by_correct_position": {
            str(k): {"correct": v[0], "n": v[1], "accuracy": v[0] / v[1] if v[1] else None}
            for k, v in sorted(pos_acc.items())
        },
        "position_balanced_accuracy_equal_weight": position_balanced,
        "note": "Post-hoc robustness summary; not part of the preregistered capability gate.",
    }

    # Source/style diagnostics.
    selected_source = collections.Counter()
    for r in recs:
        opt = tbi[r["task_index"]]["options"][r["top1_candidate"]]
        selected_source["correct" if opt["is_correct"] else str(opt.get("source_model") or "unknown")] += 1
    # Rank of the correct candidate under the model's normalized A/B/C probabilities.
    ranks = collections.Counter()
    for r in recs:
        t = tbi[r["task_index"]]
        correct = next(i for i, o in enumerate(t["options"]) if o["is_correct"])
        p = r["p_by_candidate"]
        ranks[1 + sum(1 for v in p if v > p[correct])] += 1
    # Forced binary preference derived from existing three-option probabilities.
    # This is a post-hoc analysis; a real 2-option experiment would be needed to confirm it.
    all_sources = sorted({str(o.get("source_model") or "unknown") for t in tasks for o in t["options"] if not o["is_correct"]})
    pair_tasks = {s: collections.defaultdict(list) for s in all_sources}
    pair_ties = collections.Counter()
    for r in recs:
        t = tbi[r["task_index"]]
        correct = next(i for i, o in enumerate(t["options"]) if o["is_correct"])
        p = r["p_by_candidate"]
        for i, o in enumerate(t["options"]):
            if o["is_correct"]:
                continue
            src = str(o.get("source_model") or "unknown")
            if src not in pair_tasks:
                continue
            vals = pair_tasks[src]
            if p[correct] == p[i]:
                pair_ties[src] += 1
                vals[r["task_index"]].append(0.5)
            else:
                vals[r["task_index"]].append(1.0 if p[correct] > p[i] else 0.0)
    paired = {}
    for src, per_task in pair_tasks.items():
        task_vals = [statistics.mean(v) for denom, v in per_task.items() if v]
        ci = cluster_bootstrap_ci(task_vals)
        paired[src] = {
            "wins_against_wrong": sum(1 for v in task_vals if v > 0.5),
            "losses_to_wrong": sum(1 for v in task_vals if v < 0.5),
            "ties": sum(1 for v in task_vals if v == 0.5),
            "task_count": len(task_vals),
            "per_task_mean_win_rate": ci["point"],
            "ci_low": ci["ci_low"],
            "ci_high": ci["ci_high"],
            "n_boot": BOOT_N,
            "note": "Post-hoc comparison p(correct)>p(wrong_source) using existing 3-option probabilities; not a true 2-option experiment.",
        }
    sources = {
        "top1_selected_source": dict(selected_source),
        "correct_candidate_rank_by_model_probability": {str(k): v for k, v in sorted(ranks.items())},
        "forced_binary_preference_from_3option_probs": paired,
        "forced_binary_ties_run_level": dict(pair_ties),
    }

    # Selected-source gate signal on all 225 candidates (same for both models).
    gate_counts = collections.Counter()
    gate_by_source = collections.defaultdict(collections.Counter)
    for t in tasks:
        for o in t["options"]:
            label = "correct" if o["pass_full"] else "wrong"
            gate = "pass" if o["pass_visible"] else "fail"
            gate_counts[(label, gate)] += 1
            gate_by_source[str(o.get("source_model") or "canonical")][(label, gate)] += 1
    gate_signal = {
        "candidate_count": sum(gate_counts.values()),
        "by_label_and_gate": {f"{a}:{b}": n for (a, b), n in sorted(gate_counts.items())},
        "by_source_model": {
            src: {f"{a}:{b}": n for (a, b), n in sorted(cnt.items())}
            for src, cnt in gate_by_source.items()
        },
        "note": "Deterministic visible-test gate on the frozen candidates; identical across selector models.",
    }
    cp = gate_counts[("correct", "pass")]; cf = gate_counts[("correct", "fail")]
    wp = gate_counts[("wrong", "pass")]; wf = gate_counts[("wrong", "fail")]
    gate_signal["gate_self_metrics"] = {
        "correct_pass": cp, "correct_fail": cf, "wrong_pass": wp, "wrong_fail": wf,
        "precision_pass_is_correct": cp / (cp + wp) if (cp + wp) else None,
        "recall_correct_pass": cp / (cp + cf) if (cp + cf) else None,
        "specificity_wrong_blocked": wf / (wp + wf) if (wp + wf) else None,
        "wrong_leaked_visible_pass": wp,
        "correct_misclassified_as_fail": cf,
        "wrong_leak_rate": wp / (wp + wf) if (wp + wf) else None,
        "note": "Candidate-level deterministic gate against official full-test labels; labels are not human-certified.",
    }

    # Dataset split and selection variation.
    by_dataset = collections.defaultdict(lambda: [0, 0])
    for r in recs:
        by_dataset[r["dataset"]][1] += 1
        by_dataset[r["dataset"]][0] += int(bool(r["top1_correct"]))
    top1_by_task = collections.defaultdict(set)
    for r in recs:
        top1_by_task[r["task_index"]].add(r["top1_candidate"])
    variation = {
        "top1_distinct_candidates_per_task": dict(collections.Counter(len(v) for v in top1_by_task.values())),
        "tasks_with_top1_varying": sum(len(v) > 1 for v in top1_by_task.values()),
        "n_tasks": len(tasks),
        "accuracy_by_dataset": {
            k: {"correct": v[0], "n": v[1], "accuracy": v[0] / v[1]} for k, v in sorted(by_dataset.items())
        },
    }
    seed_acc = {}
    for seed in sorted({r["run_seed"] for r in recs}):
        rs = [r for r in recs if r["run_seed"] == seed]
        seed_acc[str(seed)] = sum(int(bool(r["top1_correct"])) for r in rs) / len(rs)
    vals = list(seed_acc.values())
    task_ind = collections.defaultdict(list)
    for r in recs:
        task_ind[r["task_index"]].append(1.0 if r["top1_correct"] else 0.0)
    per_task_var = [statistics.pvariance(v) for v in task_ind.values() if len(v) > 1]
    variation["cross_seed"] = {
        "per_seed_top1_accuracy": seed_acc,
        "seed_accuracy_mean": statistics.mean(vals),
        "seed_accuracy_sample_std": statistics.stdev(vals) if len(vals) > 1 else 0.0,
        "seed_accuracy_range": max(vals) - min(vals),
        "mean_per_task_top1_indicator_variance": statistics.mean(per_task_var) if per_task_var else None,
        "tasks_all_three_seeds_correct": sum(1 for v in task_ind.values() if sum(v) == len(v)),
        "tasks_zero_seeds_correct": sum(1 for v in task_ind.values() if sum(v) == 0),
    }

    # Confidence by correctness.
    conf_by_correct = {}
    for c in (True, False):
        ps = [float(r["p_top1"]) for r in recs if r["top1_correct"] == c]
        conf_by_correct[str(c)] = {
            "n": len(ps),
            "mean": statistics.mean(ps) if ps else None,
            "median": statistics.median(ps) if ps else None,
        }

    # Measurement details and actual cost.
    api_costs = [float(r["api_call"]["cost_cny"]) for r in recs]
    missing_counts = collections.Counter(tuple(r.get("missing_letters") or []) for r in recs)
    generated_letter = []
    generated_match = 0
    for r in recs:
        token = str(r.get("generated_token") or "").strip()
        top_letter = LETTERS[r["top1_presentation_position"]]
        generated_letter.append(token)
        generated_match += int(token == top_letter)
    measurement = {
        "n_calls": len(recs),
        "missing_letters_counts": {str(list(k)): v for k, v in missing_counts.items()},
        "generated_letter_counts": dict(collections.Counter(generated_letter)),
        "generated_letter_matches_argmax": generated_match,
        "total_api_cost_cny": sum(api_costs),
        "mean_api_cost_cny": statistics.mean(api_costs) if api_costs else None,
        "total_prompt_tokens": sum(int(r["api_call"]["usage"].get("prompt_tokens") or 0) for r in recs),
        "total_completion_tokens": sum(int(r["api_call"]["usage"].get("completion_tokens") or 0) for r in recs),
        "returned_models": dict(collections.Counter(str(r["api_call"].get("model_returned")) for r in recs)),
        "finish_reasons": dict(collections.Counter(str(r.get("finish_reason")) for r in recs)),
    }

    out = {
        "note": "Capability gate and primary policy metrics are preregistered; calibration, position/source diagnostics and forced-binary preferences are post hoc.",
        "model": model,
        "capability_gate": capability_gate,
        "calibration": calibration,
        "position_order": position,
        "source_style": sources,
        "gate_signal_quality": gate_signal,
        "selection_variation": variation,
        "confidence_by_correctness": conf_by_correct,
        "measurement_and_cost": measurement,
        "policy_uncertainty_bootstrap": policy_bootstrap(model),
        "summary_metrics": {
            "pooled_b1": summary["pooled"]["b1"],
            "pooled_i1": summary["pooled"]["i1"],
            "pooled_i2": summary["pooled"]["i2"],
            "pooled_b2_matched": summary["pooled"]["b2_matched"],
            "pooled_b6_random_review": summary["pooled"]["b6_random_review"],
        },
    }
    (d / "posthoc_diagnostics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out, summary


def main() -> None:
    data = json.loads((HERE / "data" / "collu_newsplit_160.json").read_text(encoding="utf-8"))
    tasks = data["tasks"]
    all_out = {}
    for model in MODELS:
        out, _ = analyze_model(model, data, tasks)
        all_out[model] = out
    cross = {"models": all_out, "inter_model_posthoc": paired_inter_model_bootstrap()}
    (HERE / "results" / "new_split_cross_model_diagnostics.json").write_text(
        json.dumps(cross, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for model, out in all_out.items():
        print("===", model)
        print("gate", json.dumps(out["capability_gate"], ensure_ascii=False))
        print("calibration", json.dumps({k: v for k, v in out["calibration"].items() if k != "bins"}, ensure_ascii=False))
        print("position balanced", out["position_order"]["position_balanced_accuracy_equal_weight"])
        print("selected source", json.dumps(out["source_style"]["top1_selected_source"], ensure_ascii=False))
        print("forced binary", json.dumps(out["source_style"]["forced_binary_preference_from_3option_probs"], ensure_ascii=False))
        print("measurement", json.dumps(out["measurement_and_cost"], ensure_ascii=False))
        print("policy uncertainty", json.dumps(out["policy_uncertainty_bootstrap"], ensure_ascii=False))
    print("inter-model posthoc", json.dumps(cross["inter_model_posthoc"], ensure_ascii=False))


if __name__ == "__main__":
    main()
