# -*- coding: utf-8 -*-
"""Independent consistency validation for the semcache T0-T4 outputs (read-only)."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
WS = PROJECT.parent
sys.path.insert(0, str(HERE))
import generator as gen  # noqa: E402

DECISIONS_SHA = "8665867f0f9c62fde24b4898e79d773336e3e5c1398fd3d51f3a100ba4aed0ee"
CLARIFICATIONS_SHA = "86769eceb2d6967193d480bde2ed61fab901627e1c1392a87caff849ea5a6401"
FREEZE_UTC = datetime(2026, 12, 31, 8, 18, 10, tzinfo=timezone.utc)
OLD_MANIFEST_SHA = "1eadd39159702abf55f4276e30e7011ebf45602c26d96bdf3974cdf7e355763c"
HANDOFF_MANIFEST_SHA = "3dfc3125c2342ece154a14b388c373fc3f9dec5187379d90d43815a1d543e23d"
T6_MANIFEST_SHA = "45b9c02829a90de81828a35d0ab51b3ee722a7ec0e36eaaf4552036477fa2f70"
ALLOWED_ONE_LINE = {
    "污染是实质通道", "污染低频但高危害", "缓存几乎不命中，风险与收益都低",
    "门有效，可作产品方案", "门无效",
}
THRESHOLDS = ["0.60", "0.70", "0.80", "0.90"]
EMBEDDINGS = ["bge-small-zh-v1.5", "bge-m3"]
CATEGORIES = ["改数字", "改实体", "改条件", "改否定"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "pass": bool(ok), "detail": str(detail)})

    # ---- freeze files ----
    check("decisions_sha_frozen", sha256_file(HERE / "DECISIONS_SEMCACHE_20261231.md") == DECISIONS_SHA,
          sha256_file(HERE / "DECISIONS_SEMCACHE_20261231.md"))
    check("clarifications_sha_frozen", sha256_file(HERE / "CLARIFICATIONS_SEMCACHE_20261231.md") == CLARIFICATIONS_SHA,
          sha256_file(HERE / "CLARIFICATIONS_SEMCACHE_20261231.md"))
    freeze_text = (HERE / "FREEZE_LOG.md").read_text(encoding="utf-8")
    check("freeze_log_contains_hashes", DECISIONS_SHA in freeze_text and CLARIFICATIONS_SHA in freeze_text)
    dec_text = (HERE / "DECISIONS_SEMCACHE_20261231.md").read_text(encoding="utf-8")
    check("decisions_has_8_constraints",
          all(f"{i}. " in dec_text for i in range(1, 9)) and "硬约束（八条" in dec_text)
    check("decisions_has_R1_to_R5_and_stop_rule",
          all(x in dec_text for x in ["R1 缓存有没有用", "R2 污染有多严重", "R3 门能不能拦",
                                      "R4 类别差异", "R5 嵌入稳健性", "1.4 停止规则"]))
    result_names = [
        "generator.py", "tasks_200.jsonl", "phrasing_validation.json", "T0_SUMMARY.json",
        "ANALYSIS_PLAN.md", "run_embeddings.py", "similarity_pairs.csv", "similarity_stats.json",
        "similarity_histograms.csv", "embeddings_meta.json", "A_effectiveness.csv", "A_summary.json",
        "B_contamination.csv", "B_summary.json", "C_baseline.csv", "C_summary.json",
        "contamination_cost.csv", "R1_R5.json", "R1_R5.md", "REPORT_SEMCACHE.md",
        "VALIDATION_SEMCACHE.json", "figures/similarity_histograms.png", "figures/threshold_curves.png",
    ]
    earliest = None
    for name in result_names:
        p = HERE / name
        if p.exists():
            ctime = p.stat().st_ctime
            if earliest is None or ctime < earliest[1]:
                earliest = (name, ctime)
    earliest_dt = datetime.fromtimestamp(earliest[1], timezone.utc) if earliest else None
    check("all_result_files_created_after_freeze", earliest_dt is not None and earliest_dt > FREEZE_UTC,
          f"earliest {earliest[0]} ctime={earliest_dt.isoformat(timespec='seconds') if earliest_dt else None}")
    dec_ctime = (HERE / "DECISIONS_SEMCACHE_20261231.md").stat().st_ctime
    clar_ctime = (HERE / "CLARIFICATIONS_SEMCACHE_20261231.md").stat().st_ctime
    check("decisions_and_clarifications_created_before_freeze_log",
          dec_ctime < (HERE / "FREEZE_LOG.md").stat().st_ctime and
          clar_ctime < (HERE / "FREEZE_LOG.md").stat().st_ctime,
          f"dec={datetime.fromtimestamp(dec_ctime, timezone.utc).isoformat(timespec='seconds')}, "
          f"clar={datetime.fromtimestamp(clar_ctime, timezone.utc).isoformat(timespec='seconds')}, "
          f"freeze_log={datetime.fromtimestamp((HERE / 'FREEZE_LOG.md').stat().st_ctime, timezone.utc).isoformat(timespec='seconds')}")

    # ---- tasks / T0 ----
    tasks = [json.loads(x) for x in (HERE / "tasks_200.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    check("tasks_200", len(tasks) == 200 and len({t["task_id"] for t in tasks}) == 200, len(tasks))
    cats = Counter(t["category"] for t in tasks)
    check("category_counts_50_each", dict(cats) == {c: 50 for c in CATEGORIES}, dict(cats))
    tpls = Counter(t["template_id"] for t in tasks)
    check("20_templates_10_each", len(tpls) == 20 and all(v == 10 for v in tpls.values()),
          f"templates={len(tpls)} counts={sorted(set(tpls.values()))}")
    tpl_by_name = {t["name"]: t for t in gen.TEMPLATES}
    check("templates_5_per_category", all(
        sum(1 for t in gen.TEMPLATES if t["category"] == c) == 5 for c in CATEGORIES))
    check("every_task_5_phrasings", all(len(t["phrasings"]) == 5 for t in tasks))
    check("every_task_fields",
          all(all(k in t for k in ["task_id", "template_id", "params", "answer", "answer_type",
                                   "phrasings", "q_prime"]) for t in tasks))
    check("q_prime_answers_all_differ", all(t["q_prime"]["answer"] != t["answer"] for t in tasks))
    check("q_prime_single_slot_all",
          all([k for k in (set(t["params"]) | set(t["q_prime"]["params"]))
               if t["params"].get(k) != t["q_prime"]["params"].get(k)] == [t["q_prime"]["modified_slot"]]
              for t in tasks))
    # T0.3 mechanical re-check from scratch.
    t03_all = 0
    t03_bad = []
    for t in tasks:
        tpl = tpl_by_name[t["template_id"]]
        for j, text in enumerate(t["phrasings"]):
            try:
                parsed = tpl["parse"](text)
                ok = parsed == t["params"] and tpl["solve"](parsed) == t["answer"]
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                t03_all += 1
            else:
                t03_bad.append((t["task_id"], j))
    check("t0_3_reparse_solve_1000_of_1000", t03_all == 1000 and not t03_bad, f"passed={t03_all}")
    answer_types = Counter(t["answer_type"] for t in tasks)
    check("answer_types_match_documented",
          dict(answer_types) == {"数值": 130, "日期": 20, "字符串": 20, "集合": 20, "布尔": 10},
          dict(answer_types))
    pv = json.loads((HERE / "phrasing_validation.json").read_text(encoding="utf-8"))
    check("phrasing_validation_summary",
          pv["summary"]["with_all_5_passed"] == 200 and pv["summary"]["total_phrasings_passed"] == 1000 and
          pv["summary"]["total_phrasings_generated"] == 1005 and pv["summary"]["total_discarded"] == 5 and
          pv["summary"]["t0_3_phrasing_failure_events"] == 0, pv["summary"])
    check("negative_controls_4_of_4", len(pv["negative_controls"]) == 4 and
          all(c["rejected_by_t0_3"] for c in pv["negative_controls"]))
    # q and q-prime text overlap (known caveat, not a failure).
    q_texts = {p for t in tasks for p in t["phrasings"]}
    qp_texts = [t["q_prime"]["phrasing"] for t in tasks]
    overlap = sum(1 for p in qp_texts if p in q_texts)
    check("q_texts_unique_1000", len(q_texts) == 1000)
    check("qprime_texts_unique_200", len(set(qp_texts)) == 200)

    # ---- similarity pairs / embeddings ----
    sims = {}
    with (HERE / "similarity_pairs.csv").open(encoding="utf-8-sig", newline="") as f:
        pair_rows = list(csv.DictReader(f))
    for r in pair_rows:
        sims[(r["embedding"], r["condition"], r["task_id"], int(r["query_index"]))] = float(r["similarity"])
    check("similarity_pairs_3600",
          len(pair_rows) == 3600 and len(sims) == 3600,
          f"rows={len(pair_rows)}")
    cond_counts = Counter((r["embedding"], r["condition"]) for r in pair_rows)
    check("similarity_pair_counts",
          all(cond_counts[(e, "A")] == 800 and cond_counts[(e, "B")] == 1000 for e in EMBEDDINGS),
          dict(cond_counts))
    meta = json.loads((HERE / "embeddings_meta.json").read_text(encoding="utf-8"))
    check("embedding_meta",
          meta["normalize_embeddings"] is True and
          all(meta["models"][e]["dimension"] in (512, 1024) for e in EMBEDDINGS) and
          all(meta["models"][e]["n_texts"] == 1159 for e in EMBEDDINGS))
    stats = json.loads((HERE / "similarity_stats.json").read_text(encoding="utf-8"))
    check("similarity_stats_all_quantiles",
          all(set(v["quantiles"]) >= {"0", "5", "10", "25", "50", "75", "90", "95", "99", "100"}
              for v in stats["conditions"].values()))

    # ---- A csv recomputation ----
    a_rows = list(csv.DictReader((HERE / "A_effectiveness.csv").open(encoding="utf-8-sig")))
    check("A_csv_rows_40", len(a_rows) == 40, len(a_rows))
    a_bad = []
    for row in a_rows:
        emb, group, thr = row["embedding"], row["category"], row["threshold"]
        ts = tasks if group == "ALL" else [t for t in tasks if t["category"] == group]
        hits = sum(1 for t in ts for j in range(1, 5)
                   if sims[(emb, "A", t["task_id"], j)] >= float(thr))
        den = 4 * len(ts)
        if int(row["hits"]) != hits or int(row["n_queries"]) != den or int(row["misses_recompute"]) != den - hits:
            a_bad.append((emb, group, thr))
        if int(row["hit_correct_den"]) != hits or (hits and float(row["hit_correct_rate"]) != 1.0):
            a_bad.append((emb, group, thr, "hit_correct"))
    check("A_point_estimates_recomputed", not a_bad, a_bad[:5])
    a_summary = json.loads((HERE / "A_summary.json").read_text(encoding="utf-8"))
    check("A_optimal_thresholds",
          all(f'{a_summary["optimal_threshold_by_embedding"][e]:.2f}' ==
              min(THRESHOLDS, key=lambda tr: (-float(next(
                  r for r in a_rows if r["embedding"] == e and r["category"] == "ALL" and r["threshold"] == tr
              )["hit_rate"]), tr)) for e in EMBEDDINGS))

    # ---- B csv recomputation ----
    b_rows = list(csv.DictReader((HERE / "B_contamination.csv").open(encoding="utf-8-sig")))
    check("B_csv_rows_120", len(b_rows) == 120, len(b_rows))
    g1_ok, g2_ok = {}, {}
    for t in tasks:
        tpl = tpl_by_name[t["template_id"]]
        for j, text in enumerate(t["phrasings"]):
            parsed = tpl["parse"](text)
            ok1 = parsed == t["q_prime"]["params"]
            g1_ok[(t["task_id"], j)] = ok1
            g2_ok[(t["task_id"], j)] = ok1 and t["answer_type"] == t["q_prime"]["answer_type"] and \
                t["answer_dimension"] == t["q_prime"]["answer_dimension"]
    check("B_g1_rejects_all_queries_by_params", not any(g1_ok.values()))
    check("B_g2_rejects_all_queries", not any(g2_ok.values()))
    b_bad = []
    for row in b_rows:
        emb, gate, group, thr = row["embedding"], row["gate"], row["category"], row["threshold"]
        ts = tasks if group == "ALL" else [t for t in tasks if t["category"] == group]
        raw = 0
        wrong = 0
        intercepted = 0
        for t in ts:
            for j in range(5):
                hit = sims[(emb, "B", t["task_id"], j)] >= float(thr)
                if hit:
                    raw += 1
                    if gate == "G0":
                        allowed = True
                    elif gate == "G1":
                        allowed = g1_ok[(t["task_id"], j)]
                    else:
                        allowed = g2_ok[(t["task_id"], j)]
                    if allowed:
                        if t["q_prime"]["answer"] != t["answer"]:
                            wrong += 1
                    else:
                        intercepted += 1
        den = 5 * len(ts)
        if (int(row["raw_hits"]) != raw or int(row["wrong_delivered"]) != wrong or
                int(row["gate_interception_num"]) != intercepted or
                int(row["n_queries"]) != den or
                int(row["allowed_hits"]) != raw - intercepted or
                int(row["recompute_num"]) != den - (raw - intercepted)):
            b_bad.append((emb, gate, group, thr))
    check("B_point_estimates_recomputed", not b_bad, b_bad[:5])

    # ---- C csv recomputation ----
    c_rows = list(csv.DictReader((HERE / "C_baseline.csv").open(encoding="utf-8-sig")))
    check("C_csv_rows_5", len(c_rows) == 5, len(c_rows))
    c_bad = []
    for row in c_rows:
        group = row["category"]
        ts = tasks if group == "ALL" else [t for t in tasks if t["category"] == group]
        correct = 0
        task_ok = 0
        for t in ts:
            tpl = tpl_by_name[t["template_id"]]
            all_ok = True
            for text in t["phrasings"]:
                parsed = tpl["parse"](text)
                if parsed == t["params"] and tpl["solve"](parsed) == t["answer"]:
                    correct += 1
                else:
                    all_ok = False
            if all_ok:
                task_ok += 1
        if (int(row["n_tasks"]) != len(ts) or int(row["n_queries"]) != 5 * len(ts) or
                int(row["correct"]) != correct or int(row["task_level_correct"]) != task_ok):
            c_bad.append(group)
    check("C_point_estimates_recomputed", not c_bad, c_bad)
    check("C_baseline_1000_of_1000_and_200_of_200",
          int(next(r for r in c_rows if r["category"] == "ALL")["correct"]) == 1000 and
          int(next(r for r in c_rows if r["category"] == "ALL")["task_level_correct"]) == 200)

    cost_rows = list(csv.DictReader((HERE / "contamination_cost.csv").open(encoding="utf-8-sig")))
    check("contamination_cost_rows_120", len(cost_rows) == 120, len(cost_rows))
    cost_bad = []
    for br, cr in zip(b_rows, cost_rows):
        if (br["embedding"], br["gate"], br["category"], br["threshold"]) != (
                cr["embedding"], cr["gate"], cr["category"], cr["threshold"]):
            cost_bad.append("join")
            continue
        den = int(br["n_queries"])
        c_correct = next(int(r["correct"]) for r in c_rows if r["category"] == br["category"])
        expected_cost = c_correct - int(br["correct_delivery_num"])
        if int(cr["contamination_cost_num"]) != expected_cost or den != int(cr["b_correct_delivery_den"]):
            cost_bad.append((br["embedding"], br["gate"], br["category"], br["threshold"]))
    check("contamination_cost_recomputed", not cost_bad, cost_bad[:5])

    # ---- R1-R5 values and one-line ----
    r = json.loads((HERE / "R1_R5.json").read_text(encoding="utf-8"))
    r1_ok = all(
        r["R1"]["per_embedding"][e]["den"] == 800 and
        r["R1"]["per_embedding"][e]["hits"] == int(next(
            x for x in a_rows if x["embedding"] == e and x["category"] == "ALL" and
            x["threshold"] == f'{r["A_optimal_threshold_by_embedding"][e]:.2f}')["hits"])
        for e in EMBEDDINGS)
    check("R1_recomputed_from_A", r1_ok)
    r2_ok = all(
        r["R2"]["per_embedding"][e]["wrong_delivered"] == int(next(
            x for x in b_rows if x["embedding"] == e and x["gate"] == "G0" and
            x["category"] == "ALL" and x["threshold"] == "0.70")["wrong_delivered"])
        for e in EMBEDDINGS)
    check("R2_recomputed_from_B", r2_ok)
    check("R3_G1_zero_at_all_thresholds", all(
        int(next(x for x in b_rows if x["embedding"] == e and x["gate"] == "G1" and x["category"] == "ALL"
                 and x["threshold"] == t)["wrong_delivered"]) == 0
        for e in EMBEDDINGS for t in THRESHOLDS))
    r4_bad = []
    for e in EMBEDDINGS:
        v = r["R4"]["per_embedding"][e]
        neg, numv = v["negation_wdr"], v["number_wdr"]
        expected = (neg >= 2 * numv) and not (neg == 0 and numv == 0) and v["ci_disjoint"]
        if expected != v["triggered"]:
            r4_bad.append((e, expected, v["triggered"]))
    check("R4_ratio_rule", not r4_bad, r4_bad)
    check("R5_ratio_rule", r["R5"]["ratio"] == 1.0 and not r["R5"]["ratio_ge_3_or_one_zero_rule_triggered"])
    check("one_line_conclusion_allowed", r["one_line_conclusion"] in ALLOWED_ONE_LINE,
          r["one_line_conclusion"])
    check("R1_R5_md_exists", (HERE / "R1_R5.md").is_file())

    # ---- bootstrap spot-check (R2 0.70 G0 overall, and R4 class CIs) ----
    def local_bootstrap(counts, denom=5, n_rep=10000, seed=20270105):
        n = len(counts)
        idx = np.random.default_rng(seed).integers(0, n, size=(n_rep, n))
        rate = np.asarray(counts, dtype="float64")[idx].sum(axis=1) / (n * denom)
        return [float(np.percentile(rate, 2.5)), float(np.percentile(rate, 97.5))]

    boot_bad = []
    for e in EMBEDDINGS:
        sel = next(x for x in b_rows if x["embedding"] == e and x["gate"] == "G0" and
                   x["category"] == "ALL" and x["threshold"] == "0.70")
        counts = [sum(1 for j in range(5) if sims[(e, "B", t["task_id"], j)] >= 0.70) for t in tasks]
        ci = local_bootstrap(counts)
        if abs(ci[0] - float(sel["wdr_ci_low"])) > 1e-9 or abs(ci[1] - float(sel["wdr_ci_high"])) > 1e-9:
            boot_bad.append((e, ci, sel["wdr_ci_low"], sel["wdr_ci_high"]))
        for cat in ["改否定", "改数字"]:
            selc = next(x for x in b_rows if x["embedding"] == e and x["gate"] == "G0" and
                        x["category"] == cat and x["threshold"] == "0.70")
            ts = [t for t in tasks if t["category"] == cat]
            cc = [sum(1 for j in range(5) if sims[(e, "B", t["task_id"], j)] >= 0.70) for t in ts]
            cic = local_bootstrap(cc)
            if abs(cic[0] - float(selc["wdr_ci_low"])) > 1e-9 or abs(cic[1] - float(selc["wdr_ci_high"])) > 1e-9:
                boot_bad.append((e, cat, cic))
    check("bootstrap_spot_check_R2_R4", not boot_bad, boot_bad[:3])

    # ---- report required contents ----
    report = (HERE / "REPORT_SEMCACHE.md").read_text(encoding="utf-8") if (HERE / "REPORT_SEMCACHE.md").exists() else ""
    required = ["R1", "R2", "R3", "R4", "R5", "本次没有测到什么", "旧结论是否被推翻",
                "0.0207", "污染是实质通道", "分子", "分母", "失败项"]
    check("report_required_sections", all(x in report for x in required),
          [x for x in required if x not in report])
    check("T5_not_executed", not (HERE / "user_study").exists() and "T5" in report)
    check("T7_not_executed", not any((HERE / n).exists() for n in ["t7", "T7", "blind_review"]))
    check("no_pycache", not any(HERE.rglob("__pycache__")))

    # ---- old files unchanged ----
    handoff = PROJECT / "handoff_20261231"
    t6 = PROJECT / "code_line_desk_20261231"
    old_manifest = handoff / "OLD_FILES_SHA256_MANIFEST.csv"
    check("old_manifest_sha", sha256_file(old_manifest) == OLD_MANIFEST_SHA)
    old_rows = list(csv.DictReader(old_manifest.open(encoding="utf-8-sig")))
    old_bad = []
    for rr in old_rows:
        p = PROJECT / rr["path"]
        if not p.is_file():
            p = WS / ".tmp" / "github_sync" / "remote_only_docs" / rr["path"]
        if not p.is_file() or sha256_file(p) != rr["sha256"]:
            old_bad.append(rr["path"])
    check("old_1175_files_unchanged", len(old_rows) == 1175 and not old_bad,
          f"rows={len(old_rows)} bad={len(old_bad)}")
    handoff_manifest = handoff / "HANDOFF_FILES_SHA256_MANIFEST.csv"
    check("handoff_manifest_sha", sha256_file(handoff_manifest) == HANDOFF_MANIFEST_SHA)
    hbad = [rr["path"] for rr in csv.DictReader(handoff_manifest.open(encoding="utf-8-sig"))
            if sha256_file(handoff / rr["path"]) != rr["sha256"]]
    check("handoff_files_unchanged", not hbad, hbad[:3])
    t6_manifest = t6 / "T6_FILES_SHA256_MANIFEST.csv"
    check("t6_manifest_sha", sha256_file(t6_manifest) == T6_MANIFEST_SHA)
    t6bad = [rr["path"] for rr in csv.DictReader(t6_manifest.open(encoding="utf-8-sig"))
             if sha256_file(t6 / rr["path"]) != rr["sha256"]]
    check("t6_files_unchanged", not t6bad, t6bad[:3])
    t6v = json.loads((t6 / "T6_VALIDATION.json").read_text(encoding="utf-8"))
    check("t6_validation_23_of_23", t6v.get("checks_passed") == 23 and not t6v.get("checks_failed"),
          t6v.get("checks_failed"))
    # No old-area file modified after the T6 freeze (excluding the three new dirs).
    cutoff = datetime(2026, 12, 31, 7, 46, 56, tzinfo=timezone.utc).timestamp()
    new_dirs = {handoff.resolve(), t6.resolve(), HERE.resolve()}
    modified_old = []
    for root, dirs, files in os.walk(PROJECT):
        rp = Path(root).resolve()
        if any(nd == rp or nd in rp.parents for nd in new_dirs):
            continue
        for fn in files:
            p = rp / fn
            try:
                if p.stat().st_mtime > cutoff:
                    modified_old.append(str(p.relative_to(PROJECT)))
            except OSError:
                pass
    check("no_old_area_file_modified_after_t6_freeze", not modified_old, modified_old[:5])

    passed = sum(1 for c in checks if c["pass"])
    out = {
        "date": "2026-12-31",
        "experiment": "semcache_holdout_20260101",
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": [c for c in checks if not c["pass"]],
        "freeze": {
            "decisions_sha256": DECISIONS_SHA,
            "clarifications_sha256": CLARIFICATIONS_SHA,
            "freeze_utc": "2026-12-31T08:18:10Z",
            "earliest_result_file": {"name": earliest[0],
                                     "ctime_utc": earliest_dt.isoformat(timespec="seconds")},
        },
        "task_counts": dict(cats),
        "answer_types": dict(answer_types),
        "t0_3_passed": t03_all,
        "q_prime_text_overlap_with_any_q_phrasing": overlap,
        "checks": checks,
        "known_caveats": [
            "41 of 200 q-prime phrasings are textually identical to some q phrasing of another task (all 1000 q phrasings and all 200 q-prime phrasings are individually unique); this is a parameter-space overlap and does not affect the per-task paired cache, but would matter for a global cache interpretation.",
            "T0 uses deterministic templates with near-identical paraphrases; A/B similarities and hit rates are expected to be much higher than real user queries.",
            "G1 works with a parser that is template-identical; G2 is structurally identical to G1 here because q and q-prime share answer type and dimension.",
            "The analysis is synthetic and not a real semantic-cache deployment; no T5 human study, no T7, no external/human review.",
        ],
    }
    (HERE / "VALIDATION_SEMCACHE.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checks_total": len(checks), "checks_passed": passed,
                      "checks_failed": [c for c in checks if not c["pass"]],
                      "q_prime_text_overlap": overlap}, ensure_ascii=False, indent=2))
    if passed != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
