# -*- coding: utf-8 -*-
"""Analysis of the preregistered true binary source-balanced diagnostic.

Reads the saved records (no model calls). All intervals use paired task-level
bootstrap over the 75 frozen tasks (10,000 resamples, seed 20261229).
"""
from __future__ import annotations

import collections
import json
import random
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
CONDITIONS = ["gpt4o_mini", "llama3_8b"]
SEEDS = [20261229, 20261230, 20261231, 20261232]
BOOT_N = 10000
BOOT_SEED = 20261229


def ci(values, paired_values=None, n_boot=BOOT_N, seed=BOOT_SEED):
    vals = [float(x) for x in values]
    n = len(vals)
    if paired_values is None:
        paired = False
        n2 = n
        point = sum(vals) / n
    else:
        paired = True
        vals2 = [float(x) for x in paired_values]
        n2 = len(vals2)
        point = sum(vals) / n - sum(vals2) / n2
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        m = sum(vals[i] for i in idx) / n
        if paired:
            m = m - sum(vals2[i] for i in idx) / n
        boots.append(m)
    boots.sort()
    lo = boots[int(0.025 * (n_boot - 1))]
    hi = boots[int(0.975 * (n_boot - 1))]
    return {"mean": point, "ci_low": lo, "ci_high": hi, "n_tasks": n}


def load(model):
    p = HERE / "results" / model / "records_all.json"
    return json.loads(p.read_text(encoding="utf-8"))


def analyze_model(model, recs, data):
    tasks = [t["task_key"] for t in data["tasks"]]
    assert len(tasks) == 75 and len(set(tasks)) == 75
    assert len(recs) == 600, len(recs)
    assert {(r["task_key"], r["condition"], r["run_seed"]) for r in recs} and \
        len({(r["task_key"], r["condition"], r["run_seed"]) for r in recs}) == 600
    for t in tasks:
        for c in CONDITIONS:
            sub = [r for r in recs if r["task_key"] == t and r["condition"] == c]
            assert len(sub) == 4
            assert sorted(r["position_label"] for r in sub) == ["A", "A", "B", "B"]
            assert all(r["correct_position"] == (0 if r["position_label"] == "A" else 1) for r in sub)

    # Per-task source-level aggregates (4 slots per task).
    def task_stat(condition):
        mean_p = {}
        top1 = {}
        pos_a = {}
        pos_b = {}
        for t in tasks:
            sub = [r for r in recs if r["task_key"] == t and r["condition"] == condition]
            mean_p[t] = sum(float(r["p_correct"]) for r in sub) / 4.0
            top1[t] = sum(1.0 if r["top1_correct"] else 0.0 for r in sub) / 4.0
            a = [r for r in sub if r["position_label"] == "A"]
            b = [r for r in sub if r["position_label"] == "B"]
            pos_a[t] = sum(1.0 if r["top1_correct"] else 0.0 for r in a) / len(a)
            pos_b[t] = sum(1.0 if r["top1_correct"] else 0.0 for r in b) / len(b)
        return mean_p, top1, pos_a, pos_b

    stats = {c: task_stat(c) for c in CONDITIONS}
    out = {"model": model, "n_tasks": 75, "n_records": len(recs), "conditions": {}}
    for c in CONDITIONS:
        sub = [r for r in recs if r["condition"] == c]
        mean_p, top1, pos_a, pos_b = stats[c]
        pcs = [mean_p[t] for t in tasks]
        tas = [top1[t] for t in tasks]
        pcis = ci(pcs)
        tcis = ci(tas)
        pos_bal = [0.5 * (pos_a[t] + pos_b[t]) for t in tasks]
        out["conditions"][c] = {
            "n_records": len(sub),
            "mean_p_correct": pcis["mean"], "mean_p_correct_ci95": [pcis["ci_low"], pcis["ci_high"]],
            "top1_accuracy": tcis["mean"], "top1_accuracy_ci95": [tcis["ci_low"], tcis["ci_high"]],
            "position_balanced_top1": sum(pos_bal) / len(pos_bal),
            "top1_by_correct_position": {
                "A": sum(pos_a.values()) / len(tasks),
                "B": sum(pos_b.values()) / len(tasks),
            },
            "mean_p_correct_by_position": {
                "A": sum(float(r["p_correct"]) for r in sub if r["position_label"] == "A") / len([r for r in sub if r["position_label"] == "A"]),
                "B": sum(float(r["p_correct"]) for r in sub if r["position_label"] == "B") / len([r for r in sub if r["position_label"] == "B"]),
            },
            "mean_p_correct_by_dataset": {
                ds: sum(float(r["p_correct"]) for r in sub if r["dataset"] == ds) / len([r for r in sub if r["dataset"] == ds])
                for ds in sorted({t["dataset"] for t in data["tasks"]})
            },
            "task_level_sd_p_correct": statistics.stdev(pcs),
        }
    pg = [stats["gpt4o_mini"][0][t] for t in tasks]
    pl = [stats["llama3_8b"][0][t] for t in tasks]
    diff_ci = ci(pg, paired_values=pl)
    out["H1"] = {
        "contrast": "mean p_correct(GPT4o-mini condition) - mean p_correct(Llama condition)",
        "point": diff_ci["mean"], "ci95": [diff_ci["ci_low"], diff_ci["ci_high"]],
        "n_tasks": 75, "n_boot": BOOT_N, "bootstrap_seed": BOOT_SEED,
        "note": "Negative supports H1. Paired task-cluster bootstrap.",
    }
    gpt_ci = ci(pg)
    out["H2"] = {
        "contrast": "mean p_correct(GPT4o-mini condition) versus 0.5",
        "point": gpt_ci["mean"],
        "ci95": [gpt_ci["ci_low"], gpt_ci["ci_high"]],
        "threshold": 0.5,
        "note": "Below 0.5 supports H2; report point and 95% CI, no binary gate.",
    }
    # Secondary: Flash - Pro per condition (same 75 tasks, record-level).
    out["_task_vectors"] = {
        "p_gpt": pg, "p_llama": pl,
        "top1_gpt": [stats["gpt4o_mini"][1][t] for t in tasks],
        "top1_llama": [stats["llama3_8b"][1][t] for t in tasks],
    }
    # Data-quality diagnostics.
    missing = collections.Counter(tuple(r["missing_letters"]) for r in recs)
    gen = collections.Counter(str(r["generated_token"]) for r in recs)
    finish = collections.Counter(str(r["finish_reason"]) for r in recs)
    models_ret = collections.Counter(str(r["api_call"]["model_returned"]) for r in recs)
    attempts = collections.Counter(int(r["api_call"].get("attempts") or 0) for r in recs)
    pcs = [float(r["p_correct"]) for r in recs]
    out["quality"] = {
        "missing_letter_patterns": {str(list(k)): v for k, v in missing.items()},
        "A_or_B_missing_count": sum(1 for r in recs if "A" in r["missing_letters"] or "B" in r["missing_letters"]),
        "C_missing_count": sum(1 for r in recs if "C" in r["missing_letters"]),
        "generated_tokens": dict(gen),
        "finish_reasons": dict(finish),
        "models_returned": dict(models_ret),
        "attempts": dict(attempts),
        "tie_count": sum(1 for r in recs if r["tie"]),
        "p_correct_min": min(pcs), "p_correct_max": max(pcs),
        "perfect_probability_records": sum(1 for p in pcs if p <= 0 or p >= 1),
        "mean_p_letter_C": sum(float(r["p_letter_C"]) for r in recs) / len(recs),
        "total_cost_cny": sum(float(r["api_call"]["cost_cny"]) for r in recs),
        "total_input_tokens": sum(int(r["input_tokens"]) for r in recs),
        "total_api_seconds": sum(float(r["api_seconds"]) for r in recs),
        "max_attempts": max(int(r["api_call"].get("attempts") or 0) for r in recs),
    }
    out["per_seed"] = {}
    for seed in SEEDS:
        sub = [r for r in recs if r["run_seed"] == seed]
        out["per_seed"][str(seed)] = {
            "gpt4o_mini": {"mean_p_correct": sum(float(r["p_correct"]) for r in sub if r["condition"] == "gpt4o_mini") / 150,
                           "top1": sum(1.0 if r["top1_correct"] else 0.0 for r in sub if r["condition"] == "gpt4o_mini") / 150},
            "llama3_8b": {"mean_p_correct": sum(float(r["p_correct"]) for r in sub if r["condition"] == "llama3_8b") / 150,
                          "top1": sum(1.0 if r["top1_correct"] else 0.0 for r in sub if r["condition"] == "llama3_8b") / 150},
        }
    return out


def main():
    data = json.loads((HERE.parent.parent / "benchmark_pilot_collu_api_20261229" / "data" / "collu_selected_tasks.json").read_text(encoding="utf-8"))
    out = {"experiment": "benchmark_pilot_collu_binary_source_20261229",
           "status": "DONE (frozen-75-task mechanism diagnostic; not a fresh holdout)",
           "n_tasks": 75, "seeds": SEEDS, "conditions": CONDITIONS,
           "statistical_unit": "task (75 tasks; 4 paired slots per task and condition); 600 calls per model are not 600 independent tasks",
           "bootstrap": {"n_boot": BOOT_N, "seed": BOOT_SEED, "paired_by_task": True},
           "models": {}}
    vecs = {}
    for m in MODELS:
        recs = load(m)
        out["models"][m] = analyze_model(m, recs, data)
        vecs[m] = out["models"][m].pop("_task_vectors")
    # Between-model comparisons (same tasks), secondary.
    out["model_comparison"] = {}
    for key, label in [("p_gpt", "p_correct_gpt4o"), ("p_llama", "p_correct_llama"), ("top1_gpt", "top1_gpt4o"), ("top1_llama", "top1_llama")]:
        d = ci(vecs["deepseek-flash"][key], paired_values=vecs["deepseek-v4-pro"][key])
        out["model_comparison"][label] = {"flash_minus_v4pro": d["mean"], "ci95": [d["ci_low"], d["ci_high"]]}
    (HERE / "results" / "binary_analysis.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for m in MODELS:
        x = out["models"][m]
        print("===", m)
        for c in CONDITIONS:
            y = x["conditions"][c]
            print(c, "p_correct", round(y["mean_p_correct"], 4), [round(v, 4) for v in y["mean_p_correct_ci95"]],
                  "top1", round(y["top1_accuracy"], 4), [round(v, 4) for v in y["top1_accuracy_ci95"]],
                  "posbal", round(y["position_balanced_top1"], 4))
        print("H1", round(x["H1"]["point"], 4), [round(v, 4) for v in x["H1"]["ci95"]])
        print("H2", round(x["H2"]["point"], 4), [round(v, 4) for v in x["H2"]["ci95"]])
        print("quality", x["quality"])
    print("comparison", json.dumps(out["model_comparison"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
