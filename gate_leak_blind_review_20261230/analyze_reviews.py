# -*- coding: utf-8 -*-
"""Analyze the preregistered blinded multi-LLM review.

Reads only saved results and the analysis-only blind mapping. No model calls.
Primary classification:
  per model x item: verdict with >=3 of the 4 expected calls (strict majority);
  A = all three models' majority is violates;
  C = all three models' majority is satisfies;
  B = anything else (split, uncertain, missing disagreement).
"""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["qwen2.5-coder-7b-instruct-q4km", "gemma-2-2b-it-q4km", "phi-3.5-mini-instruct-q4km"]
ORDERS = ["spec_first", "code_first"]
SEEDS = [20261230, 20261231]
VERDICTS = ["satisfies", "violates", "uncertain"]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path):
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def majority(values, threshold=3):
    counts = collections.Counter(v for v in values if v in VERDICTS)
    if not counts:
        return "no_valid_calls", counts
    verdict, n = counts.most_common(1)[0]
    if n >= threshold:
        return verdict, counts
    return "split", counts


def call_verdict(row):
    if row is None or row.get("error"):
        return None
    if not row.get("parse_ok"):
        return None
    parsed = row.get("parsed") or {}
    v = parsed.get("verdict")
    return v if v in VERDICTS else None


def main():
    prompt = load_json(HERE / "prompts" / "prompt_template.json")
    items = load_json(HERE / "blind_items.json")["items"]
    mapping = load_json(HERE / "blind_mapping.json")["mapping"]
    denom = load_json(HERE / "denominators.json")
    manifest = load_json(HERE / "models_manifest.json")
    vendors = {m["model_id"]: m["vendor"] for m in manifest["models"]}

    raw = {}
    for m in MODELS:
        rows = read_jsonl(HERE / "results" / "raw" / f"{m}.jsonl")
        raw[m] = {r["call_id"]: r for r in rows}
    all_rows = [r for m in MODELS for r in raw[m].values()]
    expected_calls = len(MODELS) * len(items) * len(ORDERS) * len(SEEDS)

    # Per-model item aggregation.
    per_model_item = {}
    for m in MODELS:
        per_model_item[m] = {}
        for it in items:
            bid = it["blind_id"]
            calls = []
            for order in ORDERS:
                for seed in SEEDS:
                    cid = f"{m}::{bid}::{order}::{seed}"
                    row = raw[m].get(cid)
                    calls.append({
                        "call_id": cid, "order": order, "seed": seed,
                        "row": row,
                        "verdict": call_verdict(row),
                    })
            valid = [c["verdict"] for c in calls if c["verdict"]]
            maj, counts = majority(valid, threshold=3)
            errors = [c["row"].get("parse_error") if c["row"] else "missing" for c in calls]
            per_model_item[m][bid] = {
                "calls": [{"order": c["order"], "seed": c["seed"], "verdict": c["verdict"],
                           "parse_ok": c["row"].get("parse_ok") if c["row"] else None,
                           "parse_error": c["row"].get("parse_error") if c["row"] else "missing",
                           "warnings": c["row"].get("format_warnings") if c["row"] else None} for c in calls],
                "valid_count": len(valid),
                "expected_count": len(ORDERS) * len(SEEDS),
                "verdict_counts": dict(counts),
                "majority": maj,
                "errors": [e for e in errors if e],
            }

    # Item-level pooled majority and primary classification.
    item_results = []
    for it in items:
        bid = it["blind_id"]
        mp = mapping[bid]
        pooled = [per_model_item[m][bid]["verdict_counts"] for m in MODELS]
        total_counts = collections.Counter()
        for c in pooled:
            total_counts.update(c)
        total_valid = sum(total_counts.values())
        pooled_majority, _ = majority(
            [v for v, n in total_counts.items() for _ in range(n)],
            threshold=(total_valid // 2 + 1) if total_valid else 1,
        )
        model_majorities = {m: per_model_item[m][bid]["majority"] for m in MODELS}
        if all(v == "violates" for v in model_majorities.values()):
            category = "A"
            action = "add_visible_assertions"
        elif all(v == "satisfies" for v in model_majorities.values()):
            category = "C"
            action = "inspect_hidden_statement_fairness"
        else:
            category = "B"
            action = "leave_disputed_human_or_author_review"
        item_results.append({
            "blind_id": bid, "leak_id": mp["leak_id"], "task_key": mp["task_key"],
            "dataset": mp["dataset"], "source_model": mp["source_model"],
            "active_selected_by_model_top1_or_sc": mp["active_selected_by_model_top1_or_sc"],
            "prior_harness_verdict": mp["harness_verdict"], "prior_category": mp["category"],
            "category": category, "action": action,
            "per_model_majority": model_majorities,
            "per_model_valid_counts": {m: per_model_item[m][bid]["valid_count"] for m in MODELS},
            "pooled_counts": dict(total_counts), "pooled_valid_total": total_valid,
            "pooled_majority": pooled_majority,
            "model_call_details": {m: per_model_item[m][bid]["calls"] for m in MODELS},
        })

    # Task-level roll-up, with conservative rules for tasks with 2 candidate leaks.
    task_groups = collections.defaultdict(list)
    for r in item_results:
        task_groups[r["task_key"]].append(r)
    task_results = []
    for task_key, rows in sorted(task_groups.items()):
        cats = [r["category"] for r in rows]
        if all(c == "A" for c in cats):
            tcat = "A"; action = "add_visible_assertions"
        elif all(c == "C" for c in cats):
            tcat = "C"; action = "inspect_hidden_statement_fairness"
        else:
            tcat = "B"; action = "leave_disputed_human_or_author_review"
        task_results.append({
            "task_key": task_key, "n_candidate_leaks": len(rows),
            "leak_ids": [r["leak_id"] for r in rows],
            "candidate_categories": cats, "task_category": tcat, "action": action,
            "task_has_any_A": any(c == "A" for c in cats),
            "task_has_any_C": any(c == "C" for c in cats),
        })

    # Pairwise agreement on matched call cells.
    pairwise = {}
    for i, m1 in enumerate(MODELS):
        for m2 in MODELS[i + 1:]:
            cells = []
            for it in items:
                bid = it["blind_id"]
                for order in ORDERS:
                    for seed in SEEDS:
                        v1 = call_verdict(raw[m1].get(f"{m1}::{bid}::{order}::{seed}"))
                        v2 = call_verdict(raw[m2].get(f"{m2}::{bid}::{order}::{seed}"))
                        if v1 and v2:
                            cells.append((bid, order, seed, v1, v2))
            n = len(cells)
            same = sum(a == b for _, _, _, a, b in cells)
            by_order = {}
            for order in ORDERS:
                oc = [x for x in cells if x[1] == order]
                by_order[order] = {"n": len(oc), "same": sum(a == b for _, _, _, a, b in oc),
                                   "agreement": (sum(a == b for _, _, _, a, b in oc) / len(oc)) if oc else None}
            by_seed = {}
            for seed in SEEDS:
                sc = [x for x in cells if x[2] == seed]
                by_seed[str(seed)] = {"n": len(sc), "same": sum(a == b for _, _, _, a, b in sc),
                                      "agreement": (sum(a == b for _, _, _, a, b in sc) / len(sc)) if sc else None}
            confusion = {f"{a}->{b}": 0 for a in VERDICTS for b in VERDICTS}
            for _, _, _, a, b in cells:
                confusion[f"{a}->{b}"] += 1
            pairwise[f"{m1}__vs__{m2}"] = {
                "n_matched_valid_cells": n, "n_same": same,
                "exact_agreement": same / n if n else None,
                "by_order": by_order, "by_seed": by_seed,
                "confusion": confusion,
                "human_readable": f"{vendors[m1]} vs {vendors[m2]}",
            }

    # Intra-model consistency across order swaps and sampling seeds.
    consistency = {}
    for m in MODELS:
        cells = []
        for it in items:
            bid = it["blind_id"]
            for seed in SEEDS:
                a = call_verdict(raw[m].get(f"{m}::{bid}::spec_first::{seed}"))
                b = call_verdict(raw[m].get(f"{m}::{bid}::code_first::{seed}"))
                if a and b:
                    cells.append((bid, seed, a, b))
        order_same = sum(a == b for _, _, a, b in cells)
        order_n = len(cells)
        seed_cells = []
        for it in items:
            bid = it["blind_id"]
            for order in ORDERS:
                a = call_verdict(raw[m].get(f"{m}::{bid}::{order}::20261230"))
                b = call_verdict(raw[m].get(f"{m}::{bid}::{order}::20261231"))
                if a and b:
                    seed_cells.append((bid, order, a, b))
        seed_same = sum(a == b for _, _, a, b in seed_cells)
        consistency[m] = {
            "order_swap_pairs_n": order_n, "order_swap_same": order_same,
            "order_swap_agreement": order_same / order_n if order_n else None,
            "seed_pairs_n": len(seed_cells), "seed_same": seed_same,
            "seed_agreement": seed_same / len(seed_cells) if seed_cells else None,
        }

    # Prior harness-label cross-tab, retrospective only.
    crosstab = {}
    for cat in ["A", "B", "C"]:
        rows = [r for r in item_results if r["category"] == cat]
        crosstab[cat] = {
            "n": len(rows),
            "by_prior_harness": dict(collections.Counter(r["prior_harness_verdict"] for r in rows)),
            "by_active": {"active": sum(bool(r["active_selected_by_model_top1_or_sc"]) for r in rows),
                          "latent": sum(not bool(r["active_selected_by_model_top1_or_sc"]) for r in rows)},
        }

    # Raw output audit summary by model.
    model_audit = {}
    for m in MODELS:
        rows = list(raw[m].values())
        model_audit[m] = {
            "calls_present": len(rows),
            "valid_calls": sum(1 for r in rows if call_verdict(r)),
            "errors": sum(1 for r in rows if r.get("error")),
            "parse_failures": sum(1 for r in rows if r.get("error") is None and not r.get("parse_ok")),
            "verdict_distribution": dict(collections.Counter(v for r in rows if (v := call_verdict(r)))),
            "format_warning_calls": sum(1 for r in rows if r.get("format_warnings")),
            "total_seconds": sum(float(r.get("elapsed_seconds") or 0) for r in rows),
        }

    results = {
        "experiment": "gate_leak_blind_review_20261230",
        "status": "ANALYSIS ONLY — multi-LLM sensitivity; NOT human gold standard",
        "expected_calls": expected_calls,
        "calls_present": len(all_rows),
        "models": [{"model_id": m, "vendor": vendors[m]} for m in MODELS],
        "primary_rules": {
            "per_model_item_majority": "same verdict in at least 3 of the 4 expected calls (2 orders x 2 seeds); otherwise split",
            "A_consistent_violation": "all 3 models' item majorities = violates",
            "C_consistent_satisfaction": "all 3 models' item majorities = satisfies",
            "B_split_or_uncertain": "everything else, including uncertain, missing or split",
            "task_level": "A if all candidate leaks in task are A; C if all are C; otherwise B",
            "pooled_majority": "strict majority of all valid calls across models (out of at most 12); otherwise split",
        },
        "model_audit": model_audit,
        "candidate_level": {
            "n_candidates": len(item_results),
            "category_counts": dict(collections.Counter(r["category"] for r in item_results)),
            "action_counts": dict(collections.Counter(r["action"] for r in item_results)),
            "by_prior_harness": crosstab,
        },
        "task_level": {
            "n_unique_tasks": len(task_results),
            "category_counts": dict(collections.Counter(r["task_category"] for r in task_results)),
            "action_counts": dict(collections.Counter(r["action"] for r in task_results)),
        },
        "pairwise": pairwise,
        "intra_model_consistency": consistency,
        "denominators": denom,
        "items": item_results,
        "tasks": task_results,
    }
    outdir = HERE / "results"
    (outdir / "review_analysis.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (outdir / "pairwise_agreement.json").write_text(json.dumps({"pairs": pairwise, "intra_model": consistency}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (outdir / "category_table.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["blind_id", "leak_id", "task_key", "dataset", "prior_harness_verdict", "category", "action",
                    "qwen_majority", "gemma_majority", "phi_majority", "pooled_majority", "pooled_counts"])
        for r in item_results:
            w.writerow([r["blind_id"], r["leak_id"], r["task_key"], r["dataset"], r["prior_harness_verdict"], r["category"], r["action"],
                        r["per_model_majority"][MODELS[0]], r["per_model_majority"][MODELS[1]], r["per_model_majority"][MODELS[2]],
                        r["pooled_majority"], json.dumps(r["pooled_counts"], ensure_ascii=False)])
    with (outdir / "task_category_table.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["task_key", "n_candidate_leaks", "leak_ids", "candidate_categories", "task_category", "action", "task_has_any_A", "task_has_any_C"])
        for r in task_results:
            w.writerow([r["task_key"], r["n_candidate_leaks"], ";".join(r["leak_ids"]), ";".join(r["candidate_categories"]), r["task_category"], r["action"], r["task_has_any_A"], r["task_has_any_C"]])
    # Split examples: all B items with per-call verdicts and representative reasons.
    lines = ["# 分裂 / 不确定样例（多 LLM 盲审；非人类金标准）", "",
             "主分类规则：每个模型对每题 4 次调用（2 种题面/代码顺序 × 2 个 seed），同一 verdict 至少 3/4 才算该模型多数；三个模型多数都为 violates 才是 A，都为 satisfies 才是 C，其余为 B。", ""]
    for r in item_results:
        if r["category"] != "B":
            continue
        lines.append(f"## {r['blind_id']} · {r['leak_id']} · {r['task_key']} · prior harness: {r['prior_harness_verdict']}")
        lines.append(f"- category: **{r['category']}**; pooled counts: `{r['pooled_counts']}`")
        for m in MODELS:
            calls = r["model_call_details"][m]
            seq = ", ".join(f"{c['order']}/{str(c['seed'])[-2:]}={c['verdict']}" for c in calls)
            lines.append(f"- {vendors[m]} ({m}): majority={r['per_model_majority'][m]}; calls: {seq}")
        # representative reason from first valid call for each model
        reason_by_model = {}
        for m in MODELS:
            for c in r["model_call_details"][m]:
                if c["verdict"]:
                    # raw row lookup
                    row = raw[m].get(f"{m}::{r['blind_id']}::{c['order']}::{c['seed']}")
                    reason = (row or {}).get("parsed", {}).get("reason", "") if row else ""
                    reason_by_model[m] = reason[:500]
                    break
        for m, reason in reason_by_model.items():
            lines.append(f"  - {vendors[m]} reason excerpt: {reason}")
        lines.append("")
    (outdir / "split_examples.md").write_text("\n".join(lines), encoding="utf-8")

    # Suggested visible assertions are only raw LLM claims, not validated tests.
    suggestions = []
    for r in item_results:
        if r["category"] != "A":
            continue
        for m in MODELS:
            for c in r["model_call_details"][m]:
                if c["verdict"] == "violates":
                    row = raw[m].get(f"{m}::{r['blind_id']}::{c['order']}::{c['seed']}")
                    parsed = (row or {}).get("parsed") or {}
                    suggestions.append({
                        "blind_id": r["blind_id"], "leak_id": r["leak_id"], "task_key": r["task_key"],
                        "model_id": m, "vendor": vendors[m], "order": c["order"], "seed": c["seed"],
                        "failed_requirement": parsed.get("failed_requirement", ""),
                        "counterexample": parsed.get("counterexample", ""),
                        "reason": parsed.get("reason", ""),
                        "status": "unverified LLM suggestion; do not use as a test without author/human validation",
                    })
    (outdir / "a_item_llm_suggestions.json").write_text(json.dumps(suggestions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "calls_present": len(all_rows), "expected_calls": expected_calls,
        "category_counts_candidate": results["candidate_level"]["category_counts"],
        "category_counts_task": results["task_level"]["category_counts"],
        "pairwise": {k: {"n": v["n_matched_valid_cells"], "agreement": v["exact_agreement"]} for k, v in pairwise.items()},
        "intra": consistency,
        "model_audit": model_audit,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
