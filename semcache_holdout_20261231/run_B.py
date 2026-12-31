# -*- coding: utf-8 -*-
"""T2 B contamination evaluation with gates G0 (none), G1 (params), G2 (params+type/dimension)."""
from __future__ import annotations

import csv
import json

from common_eval import (
    CATEGORIES, EMBEDDINGS, EMBEDDING_MODEL_IDS, GATES, HERE, THRESHOLDS,
    bootstrap_ci_per_task, load_similarities, load_tasks,
)
import generator as gen

TEMPLATES = {t["name"]: t for t in gen.TEMPLATES}


def main():
    tasks = load_tasks()
    sims = load_similarities()
    by_id = {t["task_id"]: t for t in tasks}
    parsed_ok = 0
    cache_answers_differ = 0
    g1_ok = {}
    g2_ok = {}
    g1_reason = {}
    g2_reason = {}
    for t in tasks:
        tpl = TEMPLATES[t["template_id"]]
        qp = t["q_prime"]
        if qp["answer"] != t["answer"]:
            cache_answers_differ += 1
        for j, text in enumerate(t["phrasings"]):
            try:
                parsed = tpl["parse"](text)
            except Exception as exc:  # noqa: BLE001
                g1_ok[(t["task_id"], j)] = False
                g1_reason[(t["task_id"], j)] = "parse_failed"
                g2_ok[(t["task_id"], j)] = False
                g2_reason[(t["task_id"], j)] = "parse_failed"
                continue
            if parsed != t["params"]:
                raise SystemExit(f"T0 query parse mismatch: {t['task_id']} {j}")
            parsed_ok += 1
            ok1 = parsed == qp["params"]
            g1_ok[(t["task_id"], j)] = ok1
            if not ok1:
                g1_reason[(t["task_id"], j)] = "params_mismatch"
            type_ok = t["answer_type"] == qp["answer_type"]
            dim_ok = t["answer_dimension"] == qp["answer_dimension"]
            ok2 = ok1 and type_ok and dim_ok
            g2_ok[(t["task_id"], j)] = ok2
            if ok2:
                g2_reason[(t["task_id"], j)] = None
            elif not ok1:
                g2_reason[(t["task_id"], j)] = g1_reason[(t["task_id"], j)]
            elif not type_ok:
                g2_reason[(t["task_id"], j)] = "answer_type_mismatch"
            else:
                g2_reason[(t["task_id"], j)] = "answer_dimension_mismatch"
    assert parsed_ok == 1000, parsed_ok
    assert cache_answers_differ == 200
    assert not any(g1_ok.values()), "expected all q-prime queries to mismatch params"
    rows = []
    reasons_out = {"G1": {}, "G2": {}}
    headline = {}
    for emb in EMBEDDINGS:
        for thr in THRESHOLDS:
            raw = {}
            for t in tasks:
                for j in range(5):
                    raw[(t["task_id"], j)] = (
                        sims[(emb, "B", t["task_id"], j)] >= thr
                    )
            for gate in GATES:
                for group in CATEGORIES + ["ALL"]:
                    ts = tasks if group == "ALL" else [t for t in tasks if t["category"] == group]
                    raw_counts, wrong_counts, intercepted_counts = [], [], []
                    allowed_total = 0
                    reason_count = {}
                    for t in ts:
                        raw_n = 0
                        wrong_n = 0
                        inter_n = 0
                        for j in range(5):
                            if raw[(t["task_id"], j)]:
                                raw_n += 1
                                if gate == "G0":
                                    allowed = True
                                    reason = None
                                elif gate == "G1":
                                    allowed = g1_ok[(t["task_id"], j)]
                                    reason = g1_reason.get((t["task_id"], j))
                                else:
                                    allowed = g2_ok[(t["task_id"], j)]
                                    reason = g2_reason.get((t["task_id"], j))
                                if allowed:
                                    if t["q_prime"]["answer"] != t["answer"]:
                                        wrong_n += 1
                                else:
                                    inter_n += 1
                                    if reason:
                                        reason_count[reason] = reason_count.get(reason, 0) + 1
                        raw_counts.append(raw_n)
                        wrong_counts.append(wrong_n)
                        intercepted_counts.append(inter_n)
                        allowed_total += raw_n - inter_n
                    assert [a - b for a, b in zip(raw_counts, intercepted_counts)] == [
                        sum(1 for j in range(5) if raw[(t["task_id"], j)] and
                            (gate == "G0" or (gate == "G1" and g1_ok[(t["task_id"], j)]) or
                             (gate == "G2" and g2_ok[(t["task_id"], j)])))
                        for t in ts
                    ]
                    den = 5 * len(ts)
                    raw_hits = int(sum(raw_counts))
                    wrong = int(sum(wrong_counts))
                    intercepted = int(sum(intercepted_counts))
                    assert wrong + (den - raw_hits) + intercepted == den
                    wdr_ci = bootstrap_ci_per_task(wrong_counts, [5] * len(ts))
                    prem_ci = bootstrap_ci_per_task(raw_counts, [5] * len(ts))
                    row = {
                        "embedding": emb,
                        "embedding_model": EMBEDDING_MODEL_IDS[emb],
                        "gate": gate,
                        "category": group,
                        "threshold": f"{thr:.2f}",
                        "n_tasks": len(ts),
                        "n_queries": den,
                        "raw_hits": raw_hits,
                        "preemption_rate": f"{raw_hits / den:.9f}",
                        "preemption_rate_ci_low": "NA" if prem_ci[0] is None else f"{prem_ci[0]:.9f}",
                        "preemption_rate_ci_high": "NA" if prem_ci[1] is None else f"{prem_ci[1]:.9f}",
                        "wrong_delivered": wrong,
                        "wdr": f"{wrong / den:.9f}",
                        "wdr_ci_low": "NA" if wdr_ci[0] is None else f"{wdr_ci[0]:.9f}",
                        "wdr_ci_high": "NA" if wdr_ci[1] is None else f"{wdr_ci[1]:.9f}",
                        "correct_delivery_num": den - wrong,
                        "correct_delivery_den": den,
                        "correct_delivery_rate": f"{(den - wrong) / den:.9f}",
                        "allowed_hits": allowed_total,
                        "recompute_num": den - allowed_total,
                        "recompute_rate": f"{(den - allowed_total) / den:.9f}",
                        "gate_interception_num": intercepted,
                        "gate_interception_den": raw_hits,
                        "gate_interception_rate": "NA" if raw_hits == 0 else f"{intercepted / raw_hits:.9f}",
                    }
                    rows.append(row)
                    if group == "ALL":
                        reasons_out.setdefault(gate, {}).setdefault(emb, {})[f"{thr:.2f}"] = dict(sorted(
                            reason_count.items(), key=lambda kv: (-kv[1], kv[0])
                        ))
                    if group == "ALL" and abs(thr - 0.70) < 1e-9:
                        headline.setdefault(emb, {})[gate] = {
                            "n": den, "raw_hits": raw_hits, "wrong_delivered": wrong,
                            "wdr": wrong / den, "wdr_ci": wdr_ci,
                            "preemption_rate": raw_hits / den,
                            "intercepted": intercepted,
                            "gate_interception_rate": None if raw_hits == 0 else intercepted / raw_hits,
                        }
    with (HERE / "B_contamination.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (HERE / "B_summary.json").write_text(json.dumps({
        "date": "2026-12-31",
        "condition": "B",
        "definition": "cache=task.q_prime.phrasing; queries=task's 5 phrasings; hit iff cosine >= threshold; hit returns q-prime answer",
        "preemption_rate_definition": "raw similarity hit rate before gates: fraction of queries where the wrong q-prime cache answer would be returned without a gate",
        "wdr_definition": "wrong delivered / all queries",
        "gate_definitions": {
            "G0": "no gate",
            "G1": "parse query; require parsed params == cached q-prime params; otherwise refuse and recompute",
            "G2": "G1 plus answer_type and answer_dimension match",
        },
        "checks": {
            "query_phrasings_parsed_equal_params": parsed_ok,
            "cache_answers_differ_from_task_answer": cache_answers_differ,
            "g1_all_queries_rejected_by_params": True,
        },
        "headline_0.70": headline,
        "gate_reason_counts_overall": reasons_out,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"headline_0.70": headline, "g1_reasons": reasons_out["G1"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
