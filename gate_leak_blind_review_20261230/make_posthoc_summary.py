# -*- coding: utf-8 -*-
"""Post-hoc summaries of the blinded review; does not change preregistered primary categories.

Outputs results/posthoc_sensitivity.json:
- pooled majority-vote counts
- strict-output sensitivity (post hoc: require non-empty reason, and empty non-violation fields)
- per-model empty-reason counts and Qwen satisfy-without-reason pattern
- counts of model-majority patterns (2-of-3 violates, any violates)
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["qwen2.5-coder-7b-instruct-q4km", "gemma-2-2b-it-q4km", "phi-3.5-mini-instruct-q4km"]


def main():
    analysis = json.loads((HERE / "results/review_analysis.json").read_text(encoding="utf-8"))
    items = json.loads((HERE / "blind_items.json").read_text(encoding="utf-8"))["items"]
    raw = {}
    for m in MODELS:
        rows = [json.loads(l) for l in (HERE / "results/raw" / f"{m}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        raw[m] = {r["call_id"]: r for r in rows}

    pooled_counts = collections.Counter(r["pooled_majority"] for r in analysis["items"])
    majority_violates = [r for r in analysis["items"] if r["pooled_majority"] == "violates"]
    two_of_three_violates = []
    for r in analysis["items"]:
        vals = list(r["per_model_majority"].values())
        if vals.count("violates") >= 2 and "satisfies" not in vals:
            two_of_three_violates.append({"blind_id": r["blind_id"], "leak_id": r["leak_id"], "task_key": r["task_key"],
                                          "per_model_majority": r["per_model_majority"], "prior_harness": r["prior_harness_verdict"]})

    def valid_basic(r):
        if not r or r.get("error") or not r.get("parse_ok"):
            return False
        p = r.get("parsed") or {}
        return p.get("verdict") in ("satisfies", "violates", "uncertain")

    def valid_strict(r):
        p = (r or {}).get("parsed") or {}
        if not valid_basic(r):
            return False
        if not (p.get("reason") or "").strip():
            return False
        if p["verdict"] in ("satisfies", "uncertain"):
            if (p.get("failed_requirement") or "").strip() or (p.get("counterexample") or "").strip():
                return False
        else:
            if not (p.get("failed_requirement") or "").strip() or not (p.get("counterexample") or "").strip():
                return False
        return True

    empty_reason = {}
    for m in MODELS:
        rows = list(raw[m].values())
        valid = [r for r in rows if valid_basic(r)]
        empty_reason[m] = {
            "empty_reason_calls": sum(1 for r in valid if not (r["parsed"].get("reason") or "").strip()),
            "valid_calls": len(valid),
            "empty_reason_by_verdict": dict(collections.Counter(
                r["parsed"]["verdict"] for r in valid if not (r["parsed"].get("reason") or "").strip()
            )),
            "strict_valid_calls": sum(1 for r in rows if valid_strict(r)),
        }
    strict_cats = {}
    for it in items:
        bid = it["blind_id"]
        maj = []
        for m in MODELS:
            vals = []
            for order in ("spec_first", "code_first"):
                for seed in (20261230, 20261231):
                    row = raw[m].get(f"{m}::{bid}::{order}::{seed}")
                    if valid_strict(row):
                        vals.append(row["parsed"]["verdict"])
            c = collections.Counter(vals)
            maj.append(c.most_common(1)[0][0] if c and c.most_common(1)[0][1] >= 3 else "split")
        strict_cats[bid] = "A" if all(v == "violates" for v in maj) else ("C" if all(v == "satisfies" for v in maj) else "B")
    out = {
        "experiment": "gate_leak_blind_review_20261230",
        "label": "POST HOC ONLY; does not replace the preregistered primary A/B/C classification",
        "primary_counts_candidate": analysis["candidate_level"]["category_counts"],
        "primary_counts_task": analysis["task_level"]["category_counts"],
        "pooled_majority_counts": dict(pooled_counts),
        "pooled_majority_violates": [{"blind_id": r["blind_id"], "leak_id": r["leak_id"], "task_key": r["task_key"],
                                      "prior_harness": r["prior_harness_verdict"], "per_model_majority": r["per_model_majority"]} for r in majority_violates],
        "two_of_three_model_majorities_violates": two_of_three_violates,
        "empty_reason_audit": empty_reason,
        "strict_output_sensitivity": {
            "rule": "post hoc: require non-empty reason; non-violation requires empty failed_requirement and counterexample; violation requires both non-empty",
            "per_model_strict_valid_calls": {m: empty_reason[m]["strict_valid_calls"] for m in MODELS},
            "candidate_categories_if_strict": dict(collections.Counter(strict_cats.values())),
            "note": "Shown only to expose format sensitivity; NOT a replacement for the preregistered primary classification."
        }
    }
    (HERE / "results/posthoc_sensitivity.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
