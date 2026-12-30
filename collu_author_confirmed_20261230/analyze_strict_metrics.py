# -*- coding: utf-8 -*-
"""Compare strict confirmed labels with broad L3 using the same saved choices."""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FRESH = ROOT / "collu_fresh_holdout_20261230"
NORM = ROOT / "collu_interface_normalization_20261230"
ORDER = ROOT / "collu_order_balanced_20261230"
PILOT = ROOT / "collu_contract_pilot_20261230"
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
SEEDS = [20261230, 20261231, 20270101]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def frac(num: int, den: int):
    return {"num": num, "den": den, "value": (num / den) if den else None}


def labels_from_csv(path: Path, visible_col: str, hidden_col: str):
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["task_key"], int(row["candidate_index"]))
            out[key] = {
                "visible": row[visible_col].strip().lower() == "true",
                "hidden": row[hidden_col].strip().lower() == "true",
            }
    return out


def labels_from_pilot_l3(path: Path):
    out = {}
    for row in load_json(path):
        out[(row["task_key"], int(row["candidate_index"]))] = {
            "visible": bool(row["visible_pass"]),
            "hidden": bool(row["hidden_pass"]),
        }
    return out


def task_label_summary(tasks, labels):
    hidden_counts = {}
    visible_counts = {}
    classes = collections.Counter()
    matrix = collections.Counter()
    zero = []
    for task in tasks:
        key = task["task_key"]
        nh = nv = 0
        for option in task["options"]:
            ci = option["candidate_index"]
            lab = labels[(key, ci)]
            nh += int(lab["hidden"])
            nv += int(lab["visible"])
            matrix[(lab["visible"], lab["hidden"])] += 1
        hidden_counts[key] = nh
        visible_counts[key] = nv
        classes[nh] += 1
        if nh == 0:
            zero.append(key)
    return {
        "n_tasks": len(tasks),
        "n_candidates": sum(len(t["options"]) for t in tasks),
        "task_classes_hidden": {str(k): v for k, v in sorted(classes.items())},
        "zero_pass_tasks": sorted(zero),
        "hidden_pass_count_by_task": hidden_counts,
        "visible_pass_count_by_task": visible_counts,
        "candidate_visible_hidden_matrix": {
            f"visible_{str(v).lower()}_hidden_{str(h).lower()}": n
            for (v, h), n in sorted(matrix.items())
        },
    }


def compute_metrics(tasks, labels, records):
    by_model = {}
    zero_keys = {
        t["task_key"]
        for t in tasks
        if all(
            not labels[(t["task_key"], o["candidate_index"])]["hidden"]
            for o in t["options"]
        )
    }
    for model in MODELS:
        rows = [r for r in records if r.get("model") == model]
        accepted = accepted_correct = accepted_wrong = 0
        b1 = false_rejects = 0
        zero_attempts = zero_accept = 0
        for r in rows:
            key = r["task_key"]
            ci = r["top1_candidate"]
            lab = labels[(key, ci)]
            v = lab["visible"]
            h = lab["hidden"]
            b1 += int(h)
            if v:
                accepted += 1
                accepted_correct += int(h)
                accepted_wrong += int(not h)
            else:
                false_rejects += int(h)
            if key in zero_keys:
                zero_attempts += 1
                zero_accept += int(v)
        by_model[model] = {
            "n_attempts": len(rows),
            "b1_hit": frac(b1, len(rows)),
            "coverage": frac(accepted, len(rows)),
            "precision": frac(accepted_correct, accepted),
            "accepted_correct": frac(accepted_correct, len(rows)),
            "accepted_wrong": frac(accepted_wrong, len(rows)),
            "top1_false_reject": frac(false_rejects, len(rows)),
            "zero_pass_attempts": zero_attempts,
            "zero_pass_accept": frac(zero_accept, zero_attempts),
        }
    return by_model


def flatten_metrics(selection_name, label_name, by_model):
    rows = []
    for model, m in by_model.items():
        row = {"selection_set": selection_name, "labels": label_name, "model": model}
        for metric in (
            "b1_hit", "coverage", "precision", "accepted_correct", "accepted_wrong",
            "top1_false_reject",
        ):
            row[f"{metric}_num"] = m[metric]["num"]
            row[f"{metric}_den"] = m[metric]["den"]
            row[f"{metric}_value"] = m[metric]["value"]
        row["n_attempts"] = m["n_attempts"]
        row["zero_pass_attempts"] = m["zero_pass_attempts"]
        row["zero_pass_accept_num"] = m["zero_pass_accept"]["num"]
        row["zero_pass_accept_den"] = m["zero_pass_accept"]["den"]
        rows.append(row)
    return rows


def label_changes(tasks, old_labels, new_labels, old_name, new_name):
    rows = []
    by_task = []
    for task in tasks:
        key = task["task_key"]
        changed_hidden = changed_visible = 0
        for option in task["options"]:
            ci = option["candidate_index"]
            a = old_labels[(key, ci)]
            b = new_labels[(key, ci)]
            if a["hidden"] != b["hidden"]:
                changed_hidden += 1
            if a["visible"] != b["visible"]:
                changed_visible += 1
            if a != b:
                rows.append({
                    "task_key": key,
                    "candidate_index": ci,
                    "source": (
                        option.get("source")
                        or "+".join(option.get("source_models") or [])
                    ),
                    "source_model": (
                        option.get("source_model")
                        or "+".join(option.get("source_models") or [])
                    ),
                    "code_sha256": option.get("code_sha256") or "",
                    f"{old_name}_visible": a["visible"],
                    f"{old_name}_hidden": a["hidden"],
                    f"{new_name}_visible": b["visible"],
                    f"{new_name}_hidden": b["hidden"],
                    "hidden_pass_lost": bool(a["hidden"] and not b["hidden"]),
                    "hidden_pass_gained": bool(b["hidden"] and not a["hidden"]),
                    "visible_pass_lost": bool(a["visible"] and not b["visible"]),
                    "visible_pass_gained": bool(b["visible"] and not a["visible"]),
                })
        by_task.append({
            "task_key": key,
            f"{old_name}_hidden_pass": sum(
                old_labels[(key, o["candidate_index"])]["hidden"] for o in task["options"]
            ),
            f"{new_name}_hidden_pass": sum(
                new_labels[(key, o["candidate_index"])]["hidden"] for o in task["options"]
            ),
            f"{old_name}_visible_pass": sum(
                old_labels[(key, o["candidate_index"])]["visible"] for o in task["options"]
            ),
            f"{new_name}_visible_pass": sum(
                new_labels[(key, o["candidate_index"])]["visible"] for o in task["options"]
            ),
            "hidden_changed_candidates": changed_hidden,
            "visible_changed_candidates": changed_visible,
        })
    return rows, by_task


def write_csv(path: Path, rows, fieldnames=None):
    fields = fieldnames or (list(rows[0].keys()) if rows else None)
    if not fields:
        return
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    tasks_by_key = {t["task_key"]: t for t in data["tasks"]}
    contracts = load_json(HERE / "strict_contracts.json")["tasks"]
    old_tasks = [tasks_by_key[k] for k in contracts]
    pools = load_json(PILOT / "results" / "candidate_pools.json")["pools"]
    generated_tasks = []
    for pool in pools:
        task = dict(tasks_by_key[pool["task_key"]])
        task["options"] = pool["options"]
        generated_tasks.append(task)
    old_keys = {t["task_key"] for t in old_tasks}
    generated_keys = {t["task_key"] for t in generated_tasks}

    strict_old = labels_from_csv(
        HERE / "results" / "old_candidate_labels.csv",
        "visible_pass",
        "hidden_pass",
    )
    strict_generated = labels_from_csv(
        HERE / "results" / "generated_candidate_labels.csv",
        "visible_pass",
        "hidden_pass",
    )
    l3_old = labels_from_csv(
        NORM / "results" / "repair_candidate_labels.csv",
        "L3_precision_edge_visible",
        "L3_precision_edge_hidden",
    )
    l3_generated = labels_from_pilot_l3(
        PILOT / "results" / "generated_candidate_labels.json"
    )

    labels_old = {"strict": strict_old, "L3": l3_old}
    labels_generated = {"strict": strict_generated, "L3": l3_generated}
    label_summaries = {
        "old_35": {
            name: task_label_summary(old_tasks, labels)
            for name, labels in labels_old.items()
        },
        "generated_32": {
            name: task_label_summary(generated_tasks, labels)
            for name, labels in labels_generated.items()
        },
    }

    old_original_records = []
    old_balanced_records = []
    for model in MODELS:
        original = [
            r for r in load_json(FRESH / "results" / model / "records_all.json")
            if r["task_key"] in old_keys
        ]
        extra = [
            r for r in load_json(ORDER / "results" / model / "records_extra_all.json")
            if r["task_key"] in old_keys
        ]
        old_original_records += [dict(r, model=model) for r in original]
        old_balanced_records += [dict(r, model=model) for r in original + extra]
        print(model, "old original", len(original), "extra", len(extra), "balanced", len(original) + len(extra))
    generated_records = []
    for model in MODELS:
        rows = []
        for seed in SEEDS:
            rows += load_json(
                PILOT / "results" / "selection" / model / f"records_{seed}.json"
            )
        generated_records += [dict(r, model=model) for r in rows if r["task_key"] in generated_keys]
        print(model, "generated pilot", len([r for r in rows if r["task_key"] in generated_keys]))

    selections = {
        "old_original_rotation0": old_original_records,
        "old_all_order_balanced": old_balanced_records,
        "generated_pilot_balanced": generated_records,
    }
    labels_by_dataset = {"old_35": labels_old, "generated_32": labels_generated}
    metric_rows = []
    metrics = {}
    for selection_name, records in selections.items():
        dataset = "old_35" if selection_name.startswith("old_") else "generated_32"
        metrics[selection_name] = {}
        for label_name, labels in labels_by_dataset[dataset].items():
            by_model = compute_metrics(
                old_tasks if dataset == "old_35" else generated_tasks,
                labels,
                records,
            )
            metrics[selection_name][label_name] = by_model
            metric_rows += flatten_metrics(selection_name, label_name, by_model)

    # Supplementary post-hoc application: exclude mbpp/743 and use the strict
    # confirmed labels on the 35 repaired tasks, leaving the other 84 tasks on
    # their frozen official labels.  This is a label sensitivity, not a new
    # preregistered benchmark.
    fresh_official = load_json(FRESH / "results" / "test_results.json")["results"]
    final_labels = {}
    final_tasks = []
    for task in data["tasks"]:
        key = task["task_key"]
        if key == "mbpp/743":
            continue
        final_tasks.append(task)
        for option in task["options"]:
            ci = option["candidate_index"]
            if key in contracts:
                final_labels[(key, ci)] = strict_old[(key, ci)]
            else:
                final_official = fresh_official[f"{task['task_index']}:{ci}"]
                final_labels[(key, ci)] = {
                    "visible": (
                        final_official["visible"]["status"] == "ok"
                        and all(final_official["visible"]["results"])
                    ),
                    "hidden": (
                        final_official["hidden"]["status"] == "ok"
                        and all(final_official["hidden"]["results"])
                    ),
                }
    label_summaries["fresh_119_final"] = {"strict35_plus_official84": task_label_summary(final_tasks, final_labels)}
    final_keys = {t["task_key"] for t in final_tasks}
    final_original_records = []
    final_balanced_records = []
    for model in MODELS:
        original = [
            r for r in load_json(FRESH / "results" / model / "records_all.json")
            if r["task_key"] in final_keys
        ]
        extra = [
            r for r in load_json(ORDER / "results" / model / "records_extra_all.json")
            if r["task_key"] in final_keys
        ]
        final_original_records += [dict(r, model=model) for r in original]
        final_balanced_records += [dict(r, model=model) for r in original + extra]
    for selection_name, records in {
        "fresh119_original_rotation0": final_original_records,
        "fresh119_all_order_balanced": final_balanced_records,
    }.items():
        by_model = compute_metrics(final_tasks, final_labels, records)
        metrics[selection_name] = {"strict35_plus_official84": by_model}
        metric_rows += flatten_metrics(
            selection_name, "strict35_plus_official84", by_model
        )

    old_changes, old_task_changes = label_changes(
        old_tasks, l3_old, strict_old, "L3", "strict"
    )
    generated_changes, generated_task_changes = label_changes(
        generated_tasks, l3_generated, strict_generated, "L3", "strict"
    )
    write_csv(HERE / "results" / "metrics_strict_vs_L3.csv", metric_rows)
    write_csv(HERE / "results" / "label_changes_old.csv", old_changes)
    write_csv(
        HERE / "results" / "label_changes_generated.csv",
        generated_changes,
        [
            "task_key", "candidate_index", "source", "source_model", "code_sha256",
            "L3_visible", "L3_hidden", "strict_visible", "strict_hidden",
            "hidden_pass_lost", "hidden_pass_gained",
            "visible_pass_lost", "visible_pass_gained",
        ],
    )
    write_csv(HERE / "results" / "task_label_changes_old.csv", old_task_changes)
    write_csv(HERE / "results" / "task_label_changes_generated.csv", generated_task_changes)

    def change_counts(rows):
        return {
            "n_changed_candidates": len(rows),
            "hidden_pass_lost": sum(r["hidden_pass_lost"] for r in rows),
            "hidden_pass_gained": sum(r["hidden_pass_gained"] for r in rows),
            "visible_pass_lost": sum(r["visible_pass_lost"] for r in rows),
            "visible_pass_gained": sum(r["visible_pass_gained"] for r in rows),
        }

    out = {
        "experiment": "collu_author_confirmed_20261230",
        "description": (
            "Strict confirmed labels vs broad frozen L3, using the same saved "
            "top-1 choices within each selection set. No API calls."
        ),
        "label_summaries": label_summaries,
        "candidate_label_changes": {
            "old_35": change_counts(old_changes),
            "generated_32": change_counts(generated_changes),
        },
        "metrics": metrics,
        "selection_record_counts": {
            **{k: len(v) for k, v in selections.items()},
            "fresh119_original_rotation0": len(final_original_records),
            "fresh119_all_order_balanced": len(final_balanced_records),
        },
        "notes": [
            "Old original selections are rotation 0 only; balanced adds cyclic rotations.",
            "Generated pilot selections use order-balanced rotations for the 32 pools.",
            "Selections are unchanged between L3 and strict; differences are label effects.",
            "Strict labels are project-owner-confirmed, not independent validation.",
            "mbpp/743 is excluded.",
            "fresh119_* is a supplementary post-hoc label sensitivity: mbpp/743 excluded, strict labels on the 35 confirmed tasks, frozen official labels on the other 84.",
        ],
    }
    (HERE / "results" / "metrics_strict_vs_L3.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("label summaries", json.dumps(label_summaries, ensure_ascii=False, indent=2))
    print("changes old", change_counts(old_changes))
    print("changes generated", change_counts(generated_changes))
    for s in metrics:
        for lab in metrics[s]:
            print(s, lab, {
                m: {
                    "n": x["n_attempts"],
                    "b1": x["b1_hit"]["num"],
                    "cov": x["coverage"]["num"],
                    "prec": (x["precision"]["num"], x["precision"]["den"]),
                }
                for m, x in metrics[s][lab].items()
            })


if __name__ == "__main__":
    main()
