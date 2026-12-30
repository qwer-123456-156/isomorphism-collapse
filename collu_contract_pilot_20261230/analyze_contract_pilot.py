# -*- coding: utf-8 -*-
"""Analyze the contract-repaired development pilot."""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
SEEDS = [20261230, 20261231, 20270101]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def success_vals(labels):
    return {
        (r["task_key"], r["candidate_index"]): {
            "visible": bool(r["visible_pass"]),
            "hidden": bool(r["hidden_pass"]),
        }
        for r in labels
    }


def frac(num: int, den: int):
    return {"num": num, "den": den, "value": (num / den) if den else None}


def main():
    pools_doc = load_json(HERE / "results" / "candidate_pools.json")
    pools = pools_doc["pools"]
    labels = success_vals(load_json(HERE / "results" / "generated_candidate_labels.json"))
    generation_summaries = {
        m: load_json(HERE / "results" / "generation" / m / "summary_generation.json")
        for m in MODELS
    }
    selection = {}
    selection_summaries = {}
    for model in MODELS:
        records = []
        for seed in SEEDS:
            records += load_json(
                HERE / "results" / "selection" / model / f"records_{seed}.json"
            )
        selection[model] = records
        selection_summaries[model] = load_json(
            HERE / "results" / "selection" / model / "summary_selection.json"
        )
    gen_quality = list(csv.DictReader(
        (HERE / "results" / "generation_quality.csv").open(encoding="utf-8")
    ))

    pool_by_key = {p["task_key"]: p for p in pools}
    # Candidate labels and task classes.
    task_rows = []
    for p in pools:
        key = p["task_key"]
        hidden_n = sum(labels[(key, o["candidate_index"])]["hidden"] for o in p["options"])
        task_rows.append(
            {
                "task_key": key,
                "n_options": p["n_options"],
                "hidden_pass_candidates": hidden_n,
                "zero_pass": hidden_n == 0,
                "source_models": ";".join(
                    sorted({"+".join(o["source_models"]) for o in p["options"]})
                ),
            }
        )
    task_class_dist = dict(sorted(collections.Counter(
        r["hidden_pass_candidates"] for r in task_rows
    ).items()))
    zero_tasks = [r["task_key"] for r in task_rows if r["zero_pass"]]
    model_metrics = {}
    for model in MODELS:
        rows = selection[model]
        n = len(rows)
        b1 = accepted = accepted_correct = accepted_wrong = 0
        for r in rows:
            lab = labels[(r["task_key"], r["top1_candidate"])]
            b1 += int(lab["hidden"])
            if lab["visible"]:
                accepted += 1
                if lab["hidden"]:
                    accepted_correct += 1
                else:
                    accepted_wrong += 1
        source_hist = collections.Counter(
            "+".join(r["top1_generator_sources"]) for r in rows
        )
        model_metrics[model] = {
            "n_calls": n,
            "b1_hit": frac(b1, n),
            "coverage": frac(accepted, n),
            "precision": frac(accepted_correct, accepted),
            "accepted_correct": frac(accepted_correct, n),
            "accepted_wrong": frac(accepted_wrong, n),
            "top1_source_histogram": dict(sorted(source_hist.items())),
        }

    # Per-task top-1 correctness by model under balanced order.
    task_top1 = {}
    for model in MODELS:
        by_task = collections.defaultdict(list)
        for r in selection[model]:
            by_task[r["task_key"]].append(r)
        for key, rows in by_task.items():
            task_top1.setdefault(key, {})[model] = {
                "n_calls": len(rows),
                "b1": sum(labels[(key, r["top1_candidate"])]["hidden"] for r in rows),
                "accepted": sum(labels[(key, r["top1_candidate"])]["visible"] for r in rows),
                "accepted_correct": sum(
                    labels[(key, r["top1_candidate"])]["visible"]
                    and labels[(key, r["top1_candidate"])]["hidden"]
                    for r in rows
                ),
            }

    # Self/source preference: every candidate in a balanced pool has equal
    # position exposure. Compare selection rates by source relationship to
    # the selector, and candidate-level hidden pass by source.
    self_pref = {}
    conditional_pref = {}
    for selector_model in MODELS:
        rows = selection[selector_model]
        cand_exposure = collections.Counter()
        cand_selected = collections.Counter()
        cand_hidden = collections.Counter()
        for r in rows:
            for ci in range(r["n_options"]):
                src = "+".join(sorted(pool_by_key[r["task_key"]]["options"][ci]["source_models"]))
                if src == selector_model:
                    cat = "own_only"
                elif src == ("deepseek-flash" if selector_model == "deepseek-v4-pro" else "deepseek-v4-pro"):
                    cat = "other_only"
                else:
                    cat = "both"
                cand_exposure[cat] += 1
                if r["top1_candidate"] == ci:
                    cand_selected[cat] += 1
                if labels[(r["task_key"], ci)]["hidden"]:
                    cand_hidden[cat] += 1
        self_pref[selector_model] = {
            cat: {
                "candidate_position_exposures": cand_exposure[cat],
                "selected": cand_selected[cat],
                "selection_rate": (cand_selected[cat] / cand_exposure[cat])
                if cand_exposure[cat] else None,
                "hidden_passing_exposures": cand_hidden[cat],
            }
            for cat in ("own_only", "other_only", "both")
        }
        other_model = "deepseek-flash" if selector_model == "deepseek-v4-pro" else "deepseek-v4-pro"
        groups = collections.defaultdict(list)
        for r in rows:
            groups[(r["run_seed"], r["task_key"])].append(r)
        both_available_groups = 0
        own_pick = other_pick = 0
        for (seed, key), group_rows in groups.items():
            pool = pool_by_key[key]
            own_idx = []
            other_idx = []
            for o in pool["options"]:
                ci = o["candidate_index"]
                if labels[(key, ci)]["hidden"]:
                    if o["source_models"] == [selector_model]:
                        own_idx.append(ci)
                    elif o["source_models"] == [other_model]:
                        other_idx.append(ci)
            if own_idx and other_idx:
                both_available_groups += 1
                for r in group_rows:
                    if r["top1_candidate"] in own_idx:
                        own_pick += 1
                    elif r["top1_candidate"] in other_idx:
                        other_pick += 1
        conditional_pref[selector_model] = {
            "interpretation": (
                "Only seed-task groups where at least one own-only and one other-only "
                "candidate both pass hidden; the candidate pool is still mostly correct, "
                "so this does not isolate self-preference from quality."
            ),
            "seed_task_groups_with_both": both_available_groups,
            "seed_task_groups_total": len(groups),
            "top1_own_only_candidates": own_pick,
            "top1_other_only_candidates": other_pick,
        }

    # Candidate-level pass rates by generator source.
    source_quality = {}
    for source in ("deepseek-v4-pro", "deepseek-flash", "both"):
        if source == "both":
            keys = {
                (p["task_key"], o["candidate_index"])
                for p in pools for o in p["options"]
                if len(o["source_models"]) > 1
            }
        else:
            keys = {
                (p["task_key"], o["candidate_index"])
                for p in pools for o in p["options"]
                if o["source_models"] == [source]
            }
        source_quality[source] = {
            "n_candidates": len(keys),
            "visible_pass": sum(
                labels[key]["visible"]
                for key in keys
            ),
            "hidden_pass": sum(
                labels[key]["hidden"]
                for key in keys
            ),
        }

    # Position selection and top-1 order stability.
    position_rows = []
    order_stability = {}
    for model in MODELS:
        rows = selection[model]
        for pos in (0, 1, 2):
            rr = [r for r in rows if pos < r["n_options"]]
            if not rr:
                continue
            selected = sum(1 for r in rr if r["top1_presentation_position"] == pos)
            position_rows.append(
                {
                    "model": model,
                    "presentation_position": pos,
                    "calls_where_position_exists": len(rr),
                    "selected_count": selected,
                    "selection_rate_given_position_exists": selected / len(rr),
                }
            )
        grouped = collections.defaultdict(list)
        for r in rows:
            grouped[(r["run_seed"], r["task_key"])].append(r)
        uni = collections.Counter()
        same = pairs = agree = 0
        for group in grouped.values():
            tops = [r["top1_candidate"] for r in sorted(group, key=lambda x: x["order_rotation"])]
            uni[len(set(tops))] += 1
            same += int(len(set(tops)) == 1)
            for i in range(len(tops)):
                for j in range(i + 1, len(tops)):
                    pairs += 1
                    agree += int(tops[i] == tops[j])
        order_stability[model] = {
            "seed_task_groups": len(grouped),
            "unique_top1_distribution": dict(sorted(uni.items())),
            "all_conditions_same_top1": frac(same, len(grouped)),
            "pairwise_order_agreement": frac(agree, pairs),
        }

    order_balance_errors = []
    for model in MODELS:
        groups = collections.defaultdict(list)
        for r in selection[model]:
            groups[(r["run_seed"], r["task_key"])].append(r)
        for (seed, key), rows in groups.items():
            n = pool_by_key[key]["n_options"]
            base = rows[0]["base_order"]
            counts = collections.Counter()
            for r in rows:
                if r["option_order"] != base[r["order_rotation"]:] + base[:r["order_rotation"]]:
                    order_balance_errors.append(
                        {"model": model, "seed": seed, "task_key": key, "issue": "order"}
                    )
                for pos, ci in enumerate(r["option_order"]):
                    counts[(ci, pos)] += 1
            if len(rows) != n or any(counts[(ci, pos)] != 1 for ci in range(n) for pos in range(n)):
                order_balance_errors.append(
                    {"model": model, "seed": seed, "task_key": key, "issue": "exposure"}
                )

    # Persist per-task and positional tables.
    for row in task_rows:
        row.update(task_top1.get(row["task_key"], {}))
    with (HERE / "results" / "pilot_task_metrics.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        # Flatten only the simple fields for CSV consumers.
        fields = [
            "task_key", "n_options", "hidden_pass_candidates", "zero_pass", "source_models"
        ]
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(task_rows)
    with (HERE / "results" / "pilot_position_effects.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(position_rows[0].keys()))
        writer.writeheader()
        writer.writerows(position_rows)

    summary = {
        "experiment": "collu_contract_pilot_20261230",
        "status": "COMPLETE",
        "date": "2026-12-30",
        "design": "35 contract-repaired tasks; DeepSeek V4-Pro/Flash generate 2 samples each; test-independent pools of 2-3; repaired-L3 labels; order-balanced selection",
        "n_contract_tasks": 35,
        "n_pool_tasks": len(pools),
        "excluded_tasks": pools_doc.get("excluded", []),
        "generation_quality_csv": "results/generation_quality.csv",
        "generation_quality": {
            m: {
                "n_records": generation_summaries[m]["n_records"],
                "n_valid": generation_summaries[m]["n_valid"],
                "total_cost_cny": generation_summaries[m]["total_cost_cny"],
                "api_model_returned": generation_summaries[m]["api_model_returned"],
            }
            for m in MODELS
        },
        "candidate_pool_sizes": dict(sorted(collections.Counter(
            p["n_options"] for p in pools
        ).items())),
        "candidate_pass_rates": {
            "visible": sum(1 for v in labels.values() if v["visible"]),
            "hidden": sum(1 for v in labels.values() if v["hidden"]),
            "n_candidates": len(labels),
        },
        "task_classes_hidden": task_class_dist,
        "zero_pass_tasks": zero_tasks,
        "by_model": model_metrics,
        "source_quality": source_quality,
        "self_preference": self_pref,
        "self_preference_conditional_on_both_hidden_pass": conditional_pref,
        "order_stability": order_stability,
        "selection_order_balance_errors": order_balance_errors,
        "selection_cost": {m: selection_summaries[m]["total_cost_cny"] for m in MODELS},
        "selection_missing_letters": {m: selection_summaries[m]["missing_letter_records"] for m in MODELS},
        "costs": {
            "generation_total_cny": sum(
                generation_summaries[m]["total_cost_cny"] for m in MODELS
            ),
            "selection_total_cny": sum(
                selection_summaries[m]["total_cost_cny"] for m in MODELS
            ),
            "total_cny": sum(
                generation_summaries[m]["total_cost_cny"]
                + selection_summaries[m]["total_cost_cny"]
                for m in MODELS
            ),
        },
        "notes": [
            "Candidate generation never saw tests or labels.",
            "Candidate pools were selected only by validity and code SHA-256, never by test outcomes.",
            "Labels use the post hoc L3 repaired tests, not official Collu-Bench labels.",
            "Generators and selectors are all DeepSeek models; self/source preference is reported but not eliminated.",
            "All results are development-pilot evidence, not independent confirmation, not human review, and not a new benchmark.",
        ],
    }
    (HERE / "results" / "pilot_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("pools", len(pools), "excluded", len(pools_doc.get("excluded", [])))
    print("candidate pass", summary["candidate_pass_rates"], "classes", task_class_dist, "zero", zero_tasks)
    print("metrics", json.dumps(model_metrics, ensure_ascii=False))
    print("self pref", json.dumps(self_pref, ensure_ascii=False))
    print("costs", summary["selection_cost"])


if __name__ == "__main__":
    main()
