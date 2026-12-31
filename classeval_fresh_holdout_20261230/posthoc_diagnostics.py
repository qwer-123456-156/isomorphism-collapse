# -*- coding: utf-8 -*-
"""Post hoc descriptive diagnostics; never modifies primary labels or endpoints."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from classeval_common import HERE, sha256_text

PLAN = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
POOLS = json.loads((HERE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))
TESTS = json.loads((HERE / "results" / "test_results.json").read_text(encoding="utf-8"))
MODELS = [s["model"] for s in PLAN["selectors"]]


def main() -> None:
    test_by = {(r["task_id"], r["candidate_index"]): r for r in TESTS["results"]}
    pool_by = {p["task_id"]: p for p in POOLS["pools"]}

    label_confusion = Counter()
    by_source = defaultdict(Counter)
    zero_tasks = []
    for tid, pool in pool_by.items():
        passing = 0
        for ci, cand in enumerate(pool["options"]):
            row = test_by[(tid, ci)]
            g = row["labels"]["G_public"]
            l = row["labels"]["L_private"]
            f = row["labels"]["F_full"]
            label_confusion[(g, l, f)] += 1
            by_source[cand["generator_model"]][f"G_{g}"] += 1
            by_source[cand["generator_model"]][f"L_{l}"] += 1
            by_source[cand["generator_model"]][f"F_{f}"] += 1
            passing += l == "pass"
        if passing == 0:
            zero_tasks.append({
                "task_id": tid,
                "task_index": pool["task_index"],
                "class_name": pool["class_name"],
                "n_options": pool["n_options"],
                "sources": [o["generator_model"] for o in pool["options"]],
            })

    source_summary = {}
    for src, counts in sorted(by_source.items()):
        n = counts["L_pass"] + counts["L_fail"]
        source_summary[src] = {
            "candidates": n,
            "public_pass": counts["G_pass"],
            "private_pass": counts["L_pass"],
            "full_pass": counts["F_pass"],
            "public_pass_rate": counts["G_pass"] / n if n else None,
            "private_pass_rate": counts["L_pass"] / n if n else None,
            "full_pass_rate": counts["F_pass"] / n if n else None,
        }

    model_diag = {}
    zero_ids = {x["task_id"] for x in zero_tasks}
    for model in MODELS:
        rows = json.loads(
            (HERE / "results" / "selection" / model / "records_all.json").read_text(encoding="utf-8")
        )
        rows = [r for r in rows if r.get("valid") and r.get("top1_candidate") is not None]
        by_task = defaultdict(list)
        for r in rows:
            by_task[r["task_id"]].append(r)
        all_same = 0
        seed_same = 0
        seed_total = 0
        modal_share_sum = 0.0
        for tid, rs in by_task.items():
            chosen = [int(r["top1_candidate"]) for r in rs]
            if len(set(chosen)) == 1:
                all_same += 1
            c = Counter(chosen)
            modal_share_sum += c.most_common(1)[0][1] / len(chosen)
            by_seed = defaultdict(list)
            for r in rs:
                by_seed[int(r["run_seed"])].append(int(r["top1_candidate"]))
            for seed_vals in by_seed.values():
                seed_total += 1
                if len(set(seed_vals)) == 1:
                    seed_same += 1
        pos = defaultdict(Counter)
        for r in rows:
            pos[str(r["n_options"])][int(r["top1_presentation_position"])] += 1
        pos_summary = {}
        for k, counts in pos.items():
            total = sum(counts.values())
            pos_summary[k] = {
                str(p): {"count": counts[p], "share": counts[p] / total}
                for p in range(int(k))
            }
        top1_sources = Counter()
        top1_source_pass = defaultdict(Counter)
        full_b1 = 0
        accepted = 0
        accepted_full = 0
        private_pass_visible_fail = 0
        accepted_wrong = 0
        zero_attempts = zero_accepted = zero_correct = 0
        nonzero_attempts = nonzero_accepted = nonzero_top1_private_pass = nonzero_accepted_correct = 0
        for r in rows:
            pool = pool_by[r["task_id"]]
            ci = int(r["top1_candidate"])
            src = pool["options"][ci]["generator_model"]
            labels = test_by[(r["task_id"], ci)]["labels"]
            label = labels["L_private"]
            top1_sources[src] += 1
            top1_source_pass[src][label] += 1
            full_b1 += labels["F_full"] == "pass"
            accepted += labels["G_public"] == "pass"
            accepted_full += (labels["G_public"] == "pass" and labels["F_full"] == "pass")
            private_pass_visible_fail += (label == "pass" and labels["G_public"] == "fail")
            accepted_wrong += (labels["G_public"] == "pass" and label == "fail")
            if r["task_id"] in zero_ids:
                zero_attempts += 1
                zero_accepted += labels["G_public"] == "pass"
                zero_correct += label == "pass"
            else:
                nonzero_attempts += 1
                nonzero_accepted += labels["G_public"] == "pass"
                nonzero_top1_private_pass += label == "pass"
                nonzero_accepted_correct += (labels["G_public"] == "pass" and label == "pass")
        total_rows = len(rows)
        model_diag[model] = {
            "n_valid_records": total_rows,
            "all_calls_same_top1_tasks": all_same,
            "all_calls_same_top1_share": all_same / len(by_task) if by_task else None,
            "within_seed_all_rotations_same_top1": seed_same,
            "within_seed_rotation_groups": seed_total,
            "within_seed_all_rotations_same_share": seed_same / seed_total if seed_total else None,
            "mean_modal_top1_concentration": modal_share_sum / len(by_task) if by_task else None,
            "top1_position_distribution": pos_summary,
            "top1_by_generator": dict(sorted(top1_sources.items())),
            "top1_by_generator_private_label": {
                src: dict(sorted(c.items())) for src, c in sorted(top1_source_pass.items())
            },
            "secondary_full_label": {
                "B1_num": full_b1,
                "B1_den": total_rows,
                "B1": full_b1 / total_rows if total_rows else None,
                "precision_num": accepted_full,
                "precision_den": accepted,
                "precision": accepted_full / accepted if accepted else None,
            },
            "visible_false_reject_among_private_pass_top1": {
                "num": private_pass_visible_fail,
                "den": sum(1 for r in rows if test_by[(r["task_id"], int(r["top1_candidate"]))]["labels"]["L_private"] == "pass"),
            },
            "accepted_wrong": accepted_wrong,
            "zero_pass_context": {
                "attempts": zero_attempts,
                "accepted": zero_accepted,
                "correct_accepted": zero_correct,
                "wrong_accepted": zero_accepted - zero_correct,
            },
            "nonzero_pass_context": {
                "attempts": nonzero_attempts,
                "accepted": nonzero_accepted,
                "top1_private_pass": nonzero_top1_private_pass,
                "accepted_correct": nonzero_accepted_correct,
                "B1": nonzero_top1_private_pass / nonzero_attempts if nonzero_attempts else None,
                "coverage": nonzero_accepted / nonzero_attempts if nonzero_attempts else None,
                "precision": nonzero_accepted_correct / nonzero_accepted if nonzero_accepted else None,
            },
        }

    confusion_rows = []
    for (g, l, f), n in sorted(label_confusion.items()):
        confusion_rows.append({"public": g, "private": l, "full": f, "n": n})
    with (HERE / "results" / "label_confusion.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["public", "private", "full", "n"])
        w.writeheader()
        w.writerows(confusion_rows)
    with (HERE / "results" / "zero_pass_tasks.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["task_id", "task_index", "class_name", "n_options", "sources"])
        w.writeheader()
        for row in zero_tasks:
            w.writerow({**row, "sources": ";".join(row["sources"])})

    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "status": "POST_HOC_DESCRIPTIVE_ONLY",
        "candidate_label_confusion": confusion_rows,
        "candidate_by_generator": source_summary,
        "zero_pass_tasks": zero_tasks,
        "selection_stability": model_diag,
        "note": (
            "Post hoc diagnostics do not change the frozen primary labels, endpoints, bootstrap, "
            "or model claims."
        ),
    }
    out = HERE / "results" / "posthoc_diagnostics.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "label_confusion": confusion_rows,
        "candidate_by_generator": source_summary,
        "n_zero_pass_tasks": len(zero_tasks),
        "stability": {
            m: {k: v[k] for k in (
                "all_calls_same_top1_share", "within_seed_all_rotations_same_share",
                "mean_modal_top1_concentration",
            )}
            for m, v in model_diag.items()
        },
        "sha256": sha256_text(out.read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
