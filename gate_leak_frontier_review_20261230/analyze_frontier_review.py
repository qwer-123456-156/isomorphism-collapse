# -*- coding: utf-8 -*-
"""Analyze the preregistered strong-model, two-order review.

No model calls. Reads raw JSON answer files and outputs summaries.
Primary classification (candidate level), per preregistration:
  each model x item requires its two order calls to be valid and agree;
  A = all three model item verdicts are violates;
  C = all three model item verdicts are satisfies;
  B = everything else (including split or uncertain).
"""
from __future__ import annotations

import collections
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERDICTS = ("satisfies", "violates", "uncertain")
ORDERS = ("spec_first", "code_first")
REQUIRED_KEYS = {"verdict", "failed_requirement", "counterexample", "reason"}
ACTION = {
    "A": "priority_verify_counterexample",
    "B": "keep_for_author_or_external_review",
    "C": "check_statement_and_hidden_fairness",
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def parse_call_output(path: Path):
    result = {
        "file_present": path.exists(),
        "valid": False,
        "errors": [],
        "parsed": None,
        "verdict": None,
    }
    if not path.exists():
        result["errors"].append("missing_output_file")
        return result
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except Exception as exc:
        result["errors"].append(f"read_error:{type(exc).__name__}")
        return result
    result["file_bytes"] = len(raw.encode("utf-8"))
    result["file_sha256"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    try:
        obj = json.loads(raw)
    except Exception as exc:
        result["errors"].append(f"json_parse_error:{type(exc).__name__}:{exc}")
        return result
    result["parsed"] = obj
    if not isinstance(obj, dict):
        result["errors"].append("not_a_json_object")
        return result
    keys = set(obj.keys())
    if keys != REQUIRED_KEYS:
        result["errors"].append(
            "wrong_keys:missing=" + ",".join(sorted(REQUIRED_KEYS - keys))
            + ";extra=" + ",".join(sorted(keys - REQUIRED_KEYS))
        )
        return result
    if not all(isinstance(obj[k], str) for k in REQUIRED_KEYS):
        result["errors"].append("non_string_field")
        return result
    verdict = obj["verdict"]
    if verdict not in VERDICTS:
        result["errors"].append("invalid_verdict")
        return result
    result["verdict"] = verdict
    if not obj["reason"].strip():
        result["errors"].append("empty_reason")
    if verdict == "violates":
        if not obj["failed_requirement"].strip():
            result["errors"].append("empty_failed_requirement_for_violation")
        if not obj["counterexample"].strip():
            result["errors"].append("empty_counterexample_for_violation")
    else:
        if obj["failed_requirement"].strip():
            result["errors"].append("nonempty_failed_requirement_for_nonviolation")
        if obj["counterexample"].strip():
            result["errors"].append("nonempty_counterexample_for_nonviolation")
    result["valid"] = not result["errors"]
    return result


def majority(counts: dict[str, int], total_valid: int):
    if total_valid == 0:
        return "split"
    verdict, n = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
    return verdict if n * 2 > total_valid else "split"


def main() -> None:
    manifest = load_json(HERE / "call_manifest.json")
    job_map = {j["job_token"]: j for j in load_json(HERE / "review_jobs.json")["jobs"]}
    models = manifest["models"]
    model_ids = [m["model_id"] for m in models]
    model_labels = {m["model_id"]: m["label"] for m in models}
    blind_items = load_json(HERE / "blind_items.json")["items"]
    blind_ids = [it["blind_id"] for it in blind_items]

    prior_path = HERE.parent / "gate_leak_blind_review_20261230" / "results" / "review_analysis.json"
    prior = {}
    prior_available = prior_path.exists()
    if prior_available:
        prior = {r["blind_id"]: r for r in load_json(prior_path)["items"]}

    calls = []
    for spec in manifest["calls"]:
        out_path = HERE / spec["output_file"]
        parsed = parse_call_output(out_path)
        row = dict(spec)
        row.update(
            {
                "file_present": parsed["file_present"],
                "valid": parsed["valid"],
                "errors": parsed["errors"],
                "parsed": parsed["parsed"],
                "verdict": parsed["verdict"],
                "file_bytes": parsed.get("file_bytes"),
                "file_sha256": parsed.get("file_sha256"),
            }
        )
        calls.append(row)

    by_key = collections.defaultdict(list)
    for c in calls:
        by_key[(c["model_id"], c["blind_id"])].append(c)

    items = []
    for bid in blind_ids:
        per_model = {}
        for mid in model_ids:
            cs = sorted(by_key[(mid, bid)], key=lambda c: ORDERS.index(c["order"]))
            if len(cs) == 2 and all(c["valid"] for c in cs) and cs[0]["verdict"] == cs[1]["verdict"]:
                mv = cs[0]["verdict"]
            else:
                mv = "split"
            per_model[mid] = {
                "item_verdict": mv,
                "calls": [
                    {
                        "call_id": c["call_id"],
                        "order": c["order"],
                        "valid": c["valid"],
                        "verdict": c["verdict"],
                        "errors": c["errors"],
                        "output_file": c["output_file"],
                    }
                    for c in cs
                ],
            }
        valid_calls = [c for c in calls if c["blind_id"] == bid and c["valid"]]
        counts = {v: 0 for v in VERDICTS}
        for c in valid_calls:
            counts[c["verdict"]] += 1
        pooled_majority = majority(counts, len(valid_calls))
        if all(per_model[mid]["item_verdict"] == "violates" for mid in model_ids):
            category = "A"
        elif all(per_model[mid]["item_verdict"] == "satisfies" for mid in model_ids):
            category = "C"
        else:
            category = "B"
        pr = prior.get(bid, {})
        items.append(
            {
                "blind_id": bid,
                "leak_id": pr.get("leak_id"),
                "task_key": pr.get("task_key"),
                "prior_harness_verdict": pr.get("prior_harness_verdict"),
                "prior_local_category": pr.get("category"),
                "per_model": per_model,
                "pooled_counts": counts,
                "pooled_valid_calls": len(valid_calls),
                "pooled_majority": pooled_majority,
                "strong_category": category,
                "action": ACTION[category],
            }
        )

    cat_counts = dict(collections.Counter(i["strong_category"] for i in items))
    pooled_counts_candidates = dict(collections.Counter(i["pooled_majority"] for i in items))

    tasks = []
    if prior_available:
        grouped = collections.defaultdict(list)
        for it in items:
            if it["task_key"] is not None:
                grouped[it["task_key"]].append(it)
        for task_key in sorted(grouped):
            its = grouped[task_key]
            cats = [x["strong_category"] for x in its]
            if all(c == "A" for c in cats):
                tcat = "A"
            elif all(c == "C" for c in cats):
                tcat = "C"
            else:
                tcat = "B"
            tasks.append(
                {
                    "task_key": task_key,
                    "n_candidate_leaks": len(its),
                    "leak_ids": [x["leak_id"] for x in its],
                    "candidate_categories": cats,
                    "task_category": tcat,
                    "action": ACTION[tcat],
                    "task_has_any_A": "A" in cats,
                    "task_has_any_C": "C" in cats,
                    "blind_ids": [x["blind_id"] for x in its],
                }
            )
    task_counts = dict(collections.Counter(t["task_category"] for t in tasks))

    # Model x order counts and validity.
    call_audit = {}
    overall_valid = sum(1 for c in calls if c["valid"])
    overall_present = sum(1 for c in calls if c["file_present"])
    for mid in model_ids:
        mc = [c for c in calls if c["model_id"] == mid]
        by_order = {}
        for order in ORDERS:
            oc = [c for c in mc if c["order"] == order]
            by_order[order] = {
                "planned": len(oc),
                "present": sum(1 for c in oc if c["file_present"]),
                "valid": sum(1 for c in oc if c["valid"]),
                "verdicts": dict(collections.Counter(c["verdict"] for c in oc if c["valid"])),
            }
        call_audit[mid] = {
            "label": model_labels[mid],
            "calls": len(mc),
            "present": sum(1 for c in mc if c["file_present"]),
            "valid": sum(1 for c in mc if c["valid"]),
            "invalid": sum(1 for c in mc if not c["valid"]),
            "verdicts": dict(collections.Counter(c["verdict"] for c in mc if c["valid"])),
            "by_order": by_order,
            "invalid_errors": dict(collections.Counter(e for c in mc if not c["valid"] for e in c["errors"])),
        }

    # Pairwise exact agreement for matched (blind_id, order) cells where both valid.
    pairs = []
    for i in range(len(model_ids)):
        for j in range(i + 1, len(model_ids)):
            a, b = model_ids[i], model_ids[j]
            cells = []
            for bid in blind_ids:
                for order in ORDERS:
                    ca = next(c for c in calls if c["model_id"] == a and c["blind_id"] == bid and c["order"] == order)
                    cb = next(c for c in calls if c["model_id"] == b and c["blind_id"] == bid and c["order"] == order)
                    if ca["valid"] and cb["valid"]:
                        cells.append((order, ca["verdict"] == cb["verdict"]))
            by_order = {}
            for order in ORDERS:
                oc = [x for x in cells if x[0] == order]
                by_order[order] = {
                    "n": len(oc),
                    "same": sum(1 for x in oc if x[1]),
                    "agreement": (sum(1 for x in oc if x[1]) / len(oc)) if oc else None,
                }
            pairs.append(
                {
                    "pair": f"{a}__vs__{b}",
                    "n_matched_valid_cells": len(cells),
                    "n_same": sum(1 for x in cells if x[1]),
                    "exact_agreement": (sum(1 for x in cells if x[1]) / len(cells)) if cells else None,
                    "by_order": by_order,
                }
            )

    intra = {}
    for mid in model_ids:
        same = 0
        n = 0
        item_details = []
        for bid in blind_ids:
            a = next(c for c in calls if c["model_id"] == mid and c["blind_id"] == bid and c["order"] == "spec_first")
            b = next(c for c in calls if c["model_id"] == mid and c["blind_id"] == bid and c["order"] == "code_first")
            if a["valid"] and b["valid"]:
                n += 1
                eq = a["verdict"] == b["verdict"]
                same += int(eq)
                item_details.append({"blind_id": bid, "same": eq, "spec_first": a["verdict"], "code_first": b["verdict"]})
        intra[mid] = {
            "paired_items": n,
            "same": same,
            "order_agreement": (same / n) if n else None,
            "items": item_details,
        }

    # Prior comparison crosstab.
    crosstab = {}
    if prior_available:
        for metric, key in (("prior_local_category", "prior_local_category"), ("prior_harness_verdict", "prior_harness_verdict")):
            table = collections.Counter((i["strong_category"], i.get(key) or "missing") for i in items)
            crosstab[metric] = [
                {"strong_category": sc, "prior_value": pv, "n": n} for (sc, pv), n in sorted(table.items())
            ]

    a_items = []
    for it in items:
        if it["strong_category"] == "A":
            evidences = []
            for mid in model_ids:
                for c in calls:
                    if c["model_id"] == mid and c["blind_id"] == it["blind_id"] and c["valid"]:
                        evidences.append(
                            {
                                "call_id": c["call_id"],
                                "model_id": mid,
                                "order": c["order"],
                                "failed_requirement": c["parsed"]["failed_requirement"],
                                "counterexample": c["parsed"]["counterexample"],
                                "reason": c["parsed"]["reason"],
                            }
                        )
            a_items.append(
                {
                    "blind_id": it["blind_id"],
                    "leak_id": it["leak_id"],
                    "task_key": it["task_key"],
                    "evidences": evidences,
                }
            )

    analysis = {
        "experiment": "gate_leak_frontier_review_20261230",
        "primary_rule": "per model x item requires two valid order calls with same verdict; A=all three model item verdicts violates; C=all three satisfies; else B",
        "calls": {
            "planned": len(manifest["calls"]),
            "files_present": overall_present,
            "valid": overall_valid,
            "invalid": len(calls) - overall_valid,
        },
        "candidate_level": {
            "n_candidates": len(items),
            "category_counts": cat_counts,
            "action_counts": dict(collections.Counter(ACTION[k] for k in cat_counts for _ in range(cat_counts[k]))),
            "pooled_majority_counts": pooled_counts_candidates,
        },
        "task_level": {
            "n_unique_tasks": len(tasks),
            "category_counts": task_counts,
        },
        "tasks": tasks,
        "items": items,
        "call_audit": call_audit,
        "intra_model_order": intra,
        "prior_crosstab": crosstab,
        "note": "LLM sensitivity results only. No real human review; agent-mediated calls are context-exposed and not fully blind. Not benchmark accuracy.",
    }

    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "review_analysis.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (HERE / "results" / "pairwise_agreement.json").write_text(
        json.dumps(
            {
                "experiment": "gate_leak_frontier_review_20261230",
                "pairwise": pairs,
                "intra_model_order": intra,
                "call_audit": call_audit,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (HERE / "results" / "a_item_counterexamples.json").write_text(
        json.dumps({"A_items": a_items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    with (HERE / "results" / "category_table.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "blind_id",
                "leak_id",
                "task_key",
                "prior_harness_verdict",
                "prior_local_category",
                "strong_category",
                "action",
                "kimi_verdict",
                "qwen_verdict",
                "deepseek_verdict",
                "pooled_majority",
                "pooled_counts",
            ]
        )
        for it in items:
            writer.writerow(
                [
                    it["blind_id"],
                    it["leak_id"],
                    it["task_key"],
                    it["prior_harness_verdict"],
                    it["prior_local_category"],
                    it["strong_category"],
                    it["action"],
                    it["per_model"][model_ids[0]]["item_verdict"],
                    it["per_model"][model_ids[1]]["item_verdict"],
                    it["per_model"][model_ids[2]]["item_verdict"],
                    it["pooled_majority"],
                    json.dumps(it["pooled_counts"], ensure_ascii=False),
                ]
            )

    with (HERE / "results" / "task_category_table.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["task_key", "n_candidate_leaks", "leak_ids", "blind_ids", "candidate_categories", "task_category", "action"]
        )
        for t in tasks:
            writer.writerow(
                [
                    t["task_key"],
                    t["n_candidate_leaks"],
                    "|".join(t["leak_ids"] or []),
                    "|".join(t["blind_ids"]),
                    "|".join(t["candidate_categories"]),
                    t["task_category"],
                    t["action"],
                ]
            )

    print(
        json.dumps(
            {
                "calls": analysis["calls"],
                "candidate_counts": cat_counts,
                "task_counts": task_counts,
                "pooled_majority_counts": pooled_counts_candidates,
                "call_audit": {k: {"calls": v["calls"], "valid": v["valid"], "verdicts": v["verdicts"]} for k, v in call_audit.items()},
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
