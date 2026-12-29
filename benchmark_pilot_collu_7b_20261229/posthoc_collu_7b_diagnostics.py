# -*- coding: utf-8 -*-
"""Post-hoc diagnostics for the stronger-selector (7B GGUF) pilot.

Reads only the fixed data and the saved task/run records.  It does NOT call a
model.  All split-sensitivity numbers here are post-hoc, not the preregistered
primary analysis.
"""
from __future__ import annotations

import collections
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORKSPACE = REPO.parent
PREV = REPO / "benchmark_pilot_collu_20261229"
sys.path.insert(0, str(WORKSPACE / ".v3deps"))
sys.path.insert(0, str(HERE))

# Reuse the frozen metric definitions from the 1.5B pilot for a like-for-like
# comparison; no previous results are modified.
sys.path.insert(0, str(PREV))
import run_collu_acceptance_pilot as rp  # noqa: E402


def main() -> None:
    data = json.loads((HERE / "data" / "collu_selected_tasks.json").read_text(encoding="utf-8"))
    tasks = data["tasks"]
    tbi = {t["task_index"]: t for t in tasks}
    records = json.loads((HERE / "results" / "records_all.json").read_text(encoding="utf-8"))

    # 1) gate signal quality on every option (correctness is full-test truth)
    gate_counts = collections.Counter()
    by_model = collections.defaultdict(collections.Counter)
    for t in tasks:
        for o in t["options"]:
            label = "correct" if o["pass_full"] else "wrong"
            gate = "pass" if o["pass_visible"] else "fail"
            gate_counts[(label, gate)] += 1
            by_model[o.get("source_model") or "canonical"][(label, gate)] += 1
    correct_total = gate_counts[("correct", "pass")] + gate_counts[("correct", "fail")]
    wrong_total = gate_counts[("wrong", "pass")] + gate_counts[("wrong", "fail")]
    gate_signal = {
        "correct_total": correct_total,
        "wrong_total": wrong_total,
        "correct_gate_pass": gate_counts[("correct", "pass")],
        "correct_gate_fail": gate_counts[("correct", "fail")],
        "wrong_gate_pass": gate_counts[("wrong", "pass")],
        "wrong_gate_fail": gate_counts[("wrong", "fail")],
        "gate_sensitivity_to_correct": gate_counts[("correct", "pass")] / correct_total if correct_total else None,
        "gate_false_accept_wrong": gate_counts[("wrong", "pass")] / wrong_total if wrong_total else None,
        "by_source_model": {
            k: {f"{label}:{gate}": n for (label, gate), n in v.items()}
            for k, v in by_model.items()
        },
    }

    # 2) does top-1 / SC selection vary when option order changes?
    by_task_top = collections.defaultdict(set)
    by_task_sc = collections.defaultdict(set)
    for r in records:
        by_task_top[r["task_index"]].add(r["top1_candidate"])
        by_task_sc[r["task_index"]].add(r["sc_winner"])
    selection_variation = {
        "top1_distinct_candidates_per_task": dict(collections.Counter(len(v) for v in by_task_top.values())),
        "sc_distinct_candidates_per_task": dict(collections.Counter(len(v) for v in by_task_sc.values())),
        "tasks_with_top1_varying": sum(len(v) > 1 for v in by_task_top.values()),
        "tasks_with_sc_varying": sum(len(v) > 1 for v in by_task_sc.values()),
        "n_tasks": len(tasks),
    }

    # 3) top-1 correctness by dataset
    by_ds = collections.defaultdict(lambda: [0, 0])
    for r in records:
        by_ds[r["dataset"]][1] += 1
        if r["top1_correct"]:
            by_ds[r["dataset"]][0] += 1
    accuracy_by_dataset = {
        k: {"correct": v[0], "n": v[1], "accuracy": v[0] / v[1] if v[1] else None}
        for k, v in sorted(by_ds.items())
    }

    # 3b) order-wise evidence: average the model's candidate probabilities
    # across the three independently shuffled runs, then take the argmax.
    # This is post-hoc and not one of the preregistered baselines.
    by_task = collections.defaultdict(list)
    for r in records:
        by_task[r["task_index"]].append(r)
    order_ensemble_correct = 0
    for ti, rs in by_task.items():
        p_avg = [
            sum(r["p_by_candidate"][i] for r in rs) / len(rs)
            for i in range(len(rs[0]["p_by_candidate"]))
        ]
        pred = max(range(len(p_avg)), key=lambda i: p_avg[i])
        corr = next(i for i, o in enumerate(tbi[ti]["options"]) if o["is_correct"])
        order_ensemble_correct += pred == corr
    selected_source = collections.Counter()
    for r in records:
        o = tbi[r["task_index"]]["options"][r["top1_candidate"]]
        selected_source[o.get("source_model") if not o["is_correct"] else "correct"] += 1
    confidence_by_correct = {}
    for c in (True, False):
        ps = [r["p_top1"] for r in records if r["top1_correct"] == c]
        confidence_by_correct[str(c)] = {
            "n": len(ps),
            "mean": sum(ps) / len(ps) if ps else None,
            "median": sorted(ps)[len(ps) // 2] if ps else None,
        }
    order_evidence = {
        "note": "Post-hoc position/order evidence; not preregistered baselines.",
        "top1_accuracy_by_run": {
            str(seed): {
                "correct": sum(r["top1_correct"] for r in records if r["run_seed"] == seed),
                "n": sum(1 for r in records if r["run_seed"] == seed),
                "accuracy": (
                    sum(r["top1_correct"] for r in records if r["run_seed"] == seed)
                    / sum(1 for r in records if r["run_seed"] == seed)
                ),
            }
            for seed in sorted({r["run_seed"] for r in records})
        },
        "order_ensemble_top1_correct": order_ensemble_correct,
        "order_ensemble_top1_accuracy": order_ensemble_correct / len(by_task) if by_task else None,
        "always_first_position_accuracy": (
            sum(r["correct_presentation_position"] == 0 for r in records) / len(records)
        ),
        "top1_selected_source_or_correct": dict(selected_source),
        "top1_p_top1_by_correctness": confidence_by_correct,
    }

    # 4) specific post-hoc cases
    def find_record(seed, task_index):
        for r in records:
            if r["run_seed"] == seed and r["task_index"] == task_index:
                return r
        return None

    wrong_gate_miss = [
        {"run_seed": r["run_seed"], "task_index": r["task_index"], "task_key": r["task_key"], "p_top1": r["p_top1"]}
        for r in records
        if (not r["top1_correct"]) and r["gate_top1_pass"]
    ]
    correct_gate_reject = [
        {"run_seed": r["run_seed"], "task_index": r["task_index"], "task_key": r["task_key"], "p_top1": r["p_top1"]}
        for r in records
        if r["top1_correct"] and (not r["gate_top1_pass"])
    ]
    sc_fix = [
        {"run_seed": r["run_seed"], "task_index": r["task_index"], "task_key": r["task_key"],
         "p_top1": r["p_top1"], "sc_support": r["sc_support"]}
        for r in records if (not r["top1_correct"]) and r["sc_winner_correct"]
    ]
    sc_break = [
        {"run_seed": r["run_seed"], "task_index": r["task_index"], "task_key": r["task_key"],
         "p_top1": r["p_top1"], "sc_support": r["sc_support"]}
        for r in records if r["top1_correct"] and (not r["sc_winner_correct"])
    ]
    threshold_false_reject = [
        {"run_seed": r["run_seed"], "task_index": r["task_index"], "task_key": r["task_key"], "p_top1": r["p_top1"]}
        for r in records if r["top1_correct"] and r["p_top1"] < rp.P_THRESHOLD
    ]

    # 5) post-hoc split sensitivity: same random permutations, but visible = ceil(n/2)
    by_run_alt = {}
    for r in records:
        t = tbi[r["task_index"]]
        n = len(t["options"][0]["full_test_results"])
        idx = list(range(n))
        random.Random(t["test_split_seed"]).shuffle(idx)
        alt_visible = set(idx[: (n + 1) // 2])
        fr_top = t["options"][r["top1_candidate"]]["full_test_results"]
        fr_sc = t["options"][r["sc_winner"]]["full_test_results"]
        r["_alt_gate_top1"] = all(fr_top[i] for i in alt_visible)
        r["_alt_gate_sc"] = all(fr_sc[i] for i in alt_visible)
        r["_alt_visible_n"] = len(alt_visible)

    alt_rows = {p: [] for p in ("i1", "i2")}
    for r in records:
        for p, chosen, gate_pass in (
            ("i1", r["top1_candidate"], r["_alt_gate_top1"]),
            ("i2", r["sc_winner"], r["_alt_gate_sc"]),
        ):
            alt_rows[p].append({
                "run_seed": r["run_seed"], "task_index": r["task_index"], "task_key": r["task_key"],
                "dataset": r["dataset"], "task_id": r["task_id"], "policy": p,
                "candidate": chosen, "review": not gate_pass, "reason": "posthoc_ceil_visible_split",
                "p_top1": r["p_top1"], "top1_candidate": r["top1_candidate"],
                "sc_winner": r["sc_winner"], "sc_support": r["sc_support"],
            })
    alt_metrics = {
        p: rp.compute_metrics(rows, tbi) for p, rows in alt_rows.items()
    }
    alt_by_run = {}
    for seed in sorted({r["run_seed"] for r in records}):
        alt_by_run[str(seed)] = {
            p: rp.compute_metrics([x for x in rows if x["run_seed"] == seed], tbi)
            for p, rows in alt_rows.items()
        }
    alt_visible_test_counts = collections.Counter(r["_alt_visible_n"] for r in records)

    out = {
        "note": "Post-hoc diagnostics; primary preregistered analysis is in summary_metrics.json.",
        "gate_signal_quality": gate_signal,
        "selection_variation_across_option_orders": selection_variation,
        "accuracy_by_dataset": accuracy_by_dataset,
        "order_evidence": order_evidence,
        "posthoc_cases": {
            "i1_wrong_top1_passes_gate_count": len(wrong_gate_miss),
            "i1_correct_top1_rejected_by_gate_count": len(correct_gate_reject),
            "sc_fixes_top1_error_count": len(sc_fix),
            "sc_breaks_top1_correct_count": len(sc_break),
            "b2_threshold_rejects_correct_top1_count": len(threshold_false_reject),
            "i1_wrong_top1_passes_gate": wrong_gate_miss[:30],
            "i1_correct_top1_rejected_by_gate": correct_gate_reject[:30],
            "sc_fixes_top1_error": sc_fix[:30],
            "sc_breaks_top1_correct": sc_break[:30],
            "b2_threshold_rejects_correct_top1": threshold_false_reject[:30],
        },
        "posthoc_split_sensitivity": {
            "note": "Same option orders/model outputs; only the visible-test half is changed from floor(n/2) to ceil(n/2). Not preregistered.",
            "visible_test_count_distribution": {str(k): v for k, v in sorted(alt_visible_test_counts.items())},
            "pooled": alt_metrics,
            "by_run": alt_by_run,
        },
    }
    (HERE / "results" / "posthoc_diagnostics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("gate_signal_quality", "selection_variation_across_option_orders", "accuracy_by_dataset", "posthoc_cases")}, ensure_ascii=False, indent=2))
    print("alt split pooled:", json.dumps(alt_metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
