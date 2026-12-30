# -*- coding: utf-8 -*-
"""Analyze the cyclic candidate-order balance extension."""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path


BASE = Path(__file__).resolve().parent
FRESH = BASE.parent / "collu_fresh_holdout_20261230"
NORM = BASE.parent / "collu_interface_normalization_20261230"
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
SEEDS = [20261230, 20261231, 20270101]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def success(split_result: dict) -> bool:
    return split_result["status"] == "ok" and all(split_result["results"])


def frac(num: int, den: int):
    return {"num": num, "den": den, "value": (num / den) if den else None}


def main():
    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    tasks = data["tasks"]
    tasks_by_index = {t["task_index"]: t for t in tasks}
    tests = load_json(FRESH / "results" / "test_results.json")["results"]

    official = {}
    for t in tasks:
        for o in t["options"]:
            ci = o["candidate_index"]
            r = tests[f"{t['task_index']}:{ci}"]
            official[(t["task_index"], ci)] = {
                "visible": success(r["visible"]),
                "hidden": success(r["hidden"]),
            }

    repaired = {}
    with (NORM / "results" / "repair_candidate_labels.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            repaired[(r["task_key"], int(r["candidate_index"]))] = {
                "visible": r["L3_precision_edge_visible"] == "True",
                "hidden": r["L3_precision_edge_hidden"] == "True",
            }

    records = {}
    extra_metas = {}
    for model in MODELS:
        original = load_json(FRESH / "results" / model / "records_all.json")
        extra = load_json(BASE / "results" / model / "records_extra_all.json")
        extra_metas[model] = load_json(BASE / "results" / model / "summary_extra.json")
        assert len(original) == 360, (model, len(original))
        assert len(extra) == 474, (model, len(extra))
        for r in original:
            r = dict(r)
            r.setdefault("order_rotation", 0)
            r.setdefault("order_condition", "original_rotation_0")
        combined = []
        for r in original:
            r = dict(r)
            r["order_rotation"] = 0
            r["order_condition"] = "original_rotation_0"
            combined.append(r)
        combined += extra
        records[model] = combined

    # Verify order conditions and candidate-position exposure.
    balance = {
        model: {
            "records": len(records[model]),
            "conditions": {},
            "exposure_ok": True,
            "errors": [],
        }
        for model in MODELS
    }
    for model in MODELS:
        grouped = collections.defaultdict(list)
        for r in records[model]:
            grouped[(r["run_seed"], r["task_index"])].append(r)
        for (seed, ti), rows in grouped.items():
            t = tasks_by_index[ti]
            n = len(t["options"])
            base_order = next(
                r["option_order"] for r in rows if r.get("order_rotation") == 0
            )
            counts = collections.Counter()
            for r in rows:
                rot = r["order_rotation"]
                expected = base_order[rot:] + base_order[:rot]
                if r["option_order"] != expected:
                    balance[model]["errors"].append(
                        {"seed": seed, "task_index": ti, "issue": "order_mismatch", "rotation": rot}
                    )
                for pos, ci in enumerate(r["option_order"]):
                    counts[(ci, pos)] += 1
            if len(rows) != n:
                balance[model]["errors"].append(
                    {"seed": seed, "task_index": ti, "issue": "condition_count", "n": len(rows)}
                )
            if any(counts[(ci, pos)] != 1 for ci in range(n) for pos in range(n)):
                balance[model]["errors"].append(
                    {"seed": seed, "task_index": ti, "issue": "exposure_not_once_each"}
                )
            balance[model]["exposure_ok"] &= not any(
                e["seed"] == seed and e["task_index"] == ti
                for e in balance[model]["errors"]
            )
        balance[model]["conditions"] = {
            f"n={n},rotation={rot}": count
            for (n, rot), count in sorted(collections.Counter(
                (r["n_options"], r["order_rotation"]) for r in records[model]
            ).items())
        }
        balance[model]["api_model_returned"] = dict(sorted(collections.Counter(
            r["api_call"].get("model_returned") for r in records[model]
        ).items()))
        balance[model]["api_fingerprint"] = dict(sorted(collections.Counter(
            r["api_call"].get("system_fingerprint") for r in records[model]
        ).items()))

    def label_for(rec, kind):
        t = tasks_by_index[rec["task_index"]]
        key = (t["task_key"], rec["top1_candidate"])
        if kind == "official":
            return official[(rec["task_index"], rec["top1_candidate"])]
        if kind == "repaired_l3":
            if key in repaired:
                return repaired[key]
            return official[(rec["task_index"], rec["top1_candidate"])]
        raise ValueError(kind)

    def aggregate(rows, kind):
        n = len(rows)
        b1 = accepted = accepted_correct = accepted_wrong = 0
        for r in rows:
            lab = label_for(r, kind)
            b1 += int(lab["hidden"])
            if lab["visible"]:
                accepted += 1
                if lab["hidden"]:
                    accepted_correct += 1
                else:
                    accepted_wrong += 1
        return {
            "n_calls": n,
            "b1_hit": frac(b1, n),
            "coverage": frac(accepted, n),
            "precision": frac(accepted_correct, accepted),
            "accepted_correct": frac(accepted_correct, n),
            "accepted_wrong": frac(accepted_wrong, n),
        }

    original_rows = {model: [r for r in records[model] if r["order_rotation"] == 0] for model in MODELS}
    metrics = {
        "official": {
            "original_rotation_0": {
                model: aggregate(original_rows[model], "official")
                for model in MODELS
            },
            "all_balanced_by_model": {
                model: aggregate(records[model], "official") for model in MODELS
            },
        },
        "repaired_l3_post_hoc": {
            "original_rotation_0": {
                model: aggregate(original_rows[model], "repaired_l3") for model in MODELS
            },
            "all_balanced_by_model": {
                model: aggregate(records[model], "repaired_l3") for model in MODELS
            },
        },
    }
    per_rotation = {}
    for kind in ("official", "repaired_l3"):
        per_rotation[kind] = {}
        for model in MODELS:
            per_rotation[kind][model] = {}
            for rot in (0, 1, 2):
                rows = [r for r in records[model] if r["order_rotation"] == rot]
                if rows:
                    per_rotation[kind][model][f"rotation_{rot}"] = aggregate(rows, kind)

    # Position exposure and selection under balanced conditions.
    position_rows = []
    for model in MODELS:
        for kind in ("official", "repaired_l3"):
            for n in (2, 3):
                rows = [r for r in records[model] if r["n_options"] == n]
                for pos in range(n):
                    exposure = selected = selected_correct = 0
                    for r in rows:
                        if pos >= len(r["option_order"]):
                            continue
                        exposure += 1
                        ci_at_pos = r["option_order"][pos]
                        if ci_at_pos == r["top1_candidate"]:
                            selected += 1
                            t = tasks_by_index[r["task_index"]]
                            key = (t["task_key"], ci_at_pos)
                            lab = (
                                official[(r["task_index"], ci_at_pos)]
                                if kind == "official"
                                else repaired.get(key, official[(r["task_index"], ci_at_pos)])
                            )
                            selected_correct += int(lab["hidden"])
                    position_rows.append(
                        {
                            "model": model,
                            "label_source": kind,
                            "n_options": n,
                            "presentation_position": pos,
                            "candidate_exposures": exposure,
                            "selected_count": selected,
                            "selection_rate_given_exposure": (selected / exposure) if exposure else None,
                            "selected_and_hidden_pass": selected_correct,
                            "hidden_pass_given_selected": (selected_correct / selected) if selected else None,
                        }
                    )

    # Order stability per model/seed/task.
    stability_rows = []
    stability_summary = {}
    for model in MODELS:
        grouped = collections.defaultdict(list)
        for r in records[model]:
            grouped[(r["run_seed"], r["task_index"])].append(r)
        unique_dist = collections.Counter()
        all_same = 0
        pair_total = pair_agree = 0
        for (seed, ti), rows in grouped.items():
            t = tasks_by_index[ti]
            n = len(t["options"])
            rows = sorted(rows, key=lambda x: x["order_rotation"])
            tops = [r["top1_candidate"] for r in rows]
            uniq = len(set(tops))
            unique_dist[uniq] += 1
            all_same += int(uniq == 1)
            for i in range(len(tops)):
                for j in range(i + 1, len(tops)):
                    pair_total += 1
                    pair_agree += int(tops[i] == tops[j])
            stability_rows.append(
                {
                    "model": model,
                    "run_seed": seed,
                    "task_index": ti,
                    "task_key": t["task_key"],
                    "n_options": n,
                    "order_rotations": ";".join(str(r["order_rotation"]) for r in rows),
                    "top1_candidates": ";".join(str(x) for x in tops),
                    "unique_top1_candidates": uniq,
                }
            )
        stability_summary[model] = {
            "seed_task_groups": len(grouped),
            "unique_top1_distribution": dict(sorted(unique_dist.items())),
            "all_conditions_same_top1": frac(all_same, len(grouped)),
            "pairwise_order_agreement": frac(pair_agree, pair_total),
        }
        by_n = {}
        for n in (2, 3):
            subset = [
                row for row in stability_rows
                if row["model"] == model and row["n_options"] == n
            ]
            if subset:
                dist = collections.Counter(int(r["unique_top1_candidates"]) for r in subset)
                by_n[str(n)] = {
                    "seed_task_groups": len(subset),
                    "unique_top1_distribution": dict(sorted(dist.items())),
                    "all_conditions_same_top1": frac(
                        sum(int(r["unique_top1_candidates"]) == 1 for r in subset),
                        len(subset),
                    ),
                }
        stability_summary[model]["by_n_options"] = by_n

    # Persist tables.
    results = BASE / "results"
    position_csv = results / "order_position_effects.csv"
    with position_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(position_rows[0].keys()))
        writer.writeheader()
        writer.writerows(position_rows)
    stability_csv = results / "order_task_stability.csv"
    with stability_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(stability_rows[0].keys()))
        writer.writeheader()
        writer.writerows(stability_rows)

    summary = {
        "experiment": "collu_order_balanced_20261230",
        "status": "COMPLETE",
        "date": "2026-12-30",
        "design": "All cyclic rotations of the original order per model/seed/task; each candidate appears once in each presentation position.",
        "models": MODELS,
        "seeds": SEEDS,
        "n_tasks": len(tasks),
        "n_original_records_per_model": 360,
        "n_extra_records_per_model": 474,
        "n_balanced_records_per_model": 834,
        "order_balance_check": balance,
        "metrics": metrics,
        "per_rotation_metrics": per_rotation,
        "position_effects_csv": "results/order_position_effects.csv",
        "stability_csv": "results/order_task_stability.csv",
        "order_stability": stability_summary,
        "extra_cost_cny": {
            model: extra_metas[model]["total_cost_cny"] for model in MODELS
        },
        "extra_cost_total_cny": sum(extra_metas[m]["total_cost_cny"] for m in MODELS),
        "original_selection_cost_cny": {
            model: load_json(FRESH / "results" / model / "summary_run.json").get("total_cost_cny")
            for model in MODELS
        },
        "notes": [
            "Official labels are the primary analysis; repaired L3 labels are a secondary post hoc sensitivity.",
            "The balanced design targets candidate presentation-position exposure; task order and model run order remain fixed.",
            "No new tasks, candidates, prompts, tests, or human/external model calls were used.",
            "Original rotation-0 records are included once and are not re-requested.",
        ],
    }
    (results / "order_balance_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", position_csv)
    print("wrote", stability_csv)
    print("wrote", results / "order_balance_summary.json")
    print("balance errors", {m: len(balance[m]["errors"]) for m in MODELS})
    for kind in ("official", "repaired_l3_post_hoc"):
        print(kind, json.dumps(metrics[kind]["all_balanced_by_model"], ensure_ascii=False))
    print("extra cost", summary["extra_cost_total_cny"])
    print("order stability", json.dumps(stability_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
