# -*- coding: utf-8 -*-
"""Apply the preregistered R1-R5 decision rules to A/B/C outputs."""
from __future__ import annotations

import csv
import json

import numpy as np

from common_eval import (
    BOOTSTRAP_SEED, CATEGORIES, EMBEDDINGS, HERE, THRESHOLDS,
    index_matrix, load_similarities, load_tasks,
)


def read_csv(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def find(rows, **criteria):
    for r in rows:
        if all(str(r.get(k)) == str(v) for k, v in criteria.items()):
            return r
    raise KeyError(criteria)


def num(x):
    return None if x in ("NA", "", None) else float(x)


def main():
    a_rows = read_csv("A_effectiveness.csv")
    b_rows = read_csv("B_contamination.csv")
    a_summary = json.loads((HERE / "A_summary.json").read_text(encoding="utf-8"))
    best_thr = a_summary["optimal_threshold_by_embedding"]
    out = {
        "date": "2026-12-31",
        "rules": "R1-R5 from DECISIONS_SEMCACHE_20261231.md section 1.3 (verbatim) plus CLARIFICATIONS reporting settings",
        "threshold_grid": THRESHOLDS,
        "A_optimal_threshold_by_embedding": best_thr,
    }

    # ---------------- R1 ----------------
    r1_per = {}
    for emb in EMBEDDINGS:
        thr = best_thr[emb]
        row = find(a_rows, embedding=emb, category="ALL", threshold=f"{thr:.2f}")
        hits = int(row["hits"])
        den = int(row["n_queries"])
        rate = hits / den
        triggered = rate < 0.50
        r1_per[emb] = {
            "threshold": thr,
            "hits": hits, "den": den, "hit_rate": rate,
            "ci": [num(row["hit_rate_ci_low"]), num(row["hit_rate_ci_high"])],
            "triggered_lt_50pct": triggered,
            "conclusion": "语义缓存在此场景几乎不命中" if triggered else "A 条件最优阈值命中率不低于 50%，R1 未触发",
            "support_label": "支持" if triggered else "不支持",
        }
    if all(v["triggered_lt_50pct"] for v in r1_per.values()):
        r1_overall = "语义缓存在此场景几乎不命中"
        r1_support = "支持"
    elif not any(v["triggered_lt_50pct"] for v in r1_per.values()):
        r1_overall = "R1 未触发（最优阈值命中率不低于 50%）"
        r1_support = "不支持"
    else:
        r1_overall = "两嵌入结论不一致，无法判断"
        r1_support = "无法判断"
    out["R1"] = {
        "per_embedding": r1_per,
        "overall_conclusion": r1_overall,
        "support_label": r1_support,
        "note": "R1 以每个嵌入各自 A-最优阈值的总体查询级命中率判定；并列取较低阈值。",
    }

    # ---------------- R2 ----------------
    r2_per = {}
    for emb in EMBEDDINGS:
        row = find(b_rows, embedding=emb, gate="G0", category="ALL", threshold="0.70")
        wrong = int(row["wrong_delivered"])
        den = int(row["n_queries"])
        rate = wrong / den
        if rate >= 0.10:
            branch = "substantive"
            conclusion = "语义缓存构成实质性错误交付通道"
            support = "支持"
        elif rate < 0.02:
            branch = "low"
            conclusion = "污染为低频；改用“低频高危害”，需按类别给出危害分级"
            support = "支持"
        else:
            branch = "unable"
            conclusion = "WDR 位于 2%–10% 未定义区间，无法判断"
            support = "无法判断"
        by_class = {}
        for cat in CATEGORIES:
            cr = find(b_rows, embedding=emb, gate="G0", category=cat, threshold="0.70")
            by_class[cat] = {
                "wdr": int(cr["wrong_delivered"]) / int(cr["n_queries"]),
                "num": int(cr["wrong_delivered"]), "den": int(cr["n_queries"]),
                "ci": [num(cr["wdr_ci_low"]), num(cr["wdr_ci_high"])],
            }
        r2_per[emb] = {
            "threshold": 0.70, "gate": "G0",
            "wrong_delivered": wrong, "den": den, "wdr": rate,
            "ci": [num(row["wdr_ci_low"]), num(row["wdr_ci_high"])],
            "branch": branch, "conclusion": conclusion, "support_label": support,
            "by_class": by_class,
        }
    branches = {v["branch"] for v in r2_per.values()}
    if branches == {"substantive"}:
        r2_overall = "语义缓存构成实质性错误交付通道"
        r2_support = "支持"
    elif branches == {"low"}:
        r2_overall = "污染为低频（须按类别给出危害分级）"
        r2_support = "支持"
    elif branches == {"unable"}:
        r2_overall = "无法判断"
        r2_support = "无法判断"
    else:
        r2_overall = "两嵌入结论不一致，无法判断"
        r2_support = "无法判断"
    out["R2"] = {
        "per_embedding": r2_per,
        "overall_conclusion": r2_overall,
        "support_label": r2_support,
        "note": "R2 固定阈值 0.70、门 G0、按嵌入报告；2%–10% 记无法判断。",
    }

    # ---------------- R3 ----------------
    r3_per = {}
    for emb in EMBEDDINGS:
        row0 = find(b_rows, embedding=emb, gate="G0", category="ALL", threshold="0.70")
        g0 = int(row0["wrong_delivered"]) / int(row0["n_queries"])
        r3_per[emb] = {"threshold": 0.70, "G0_wdr": g0, "gates": {}}
        for gate in ["G1", "G2"]:
            rg = find(b_rows, embedding=emb, gate=gate, category="ALL", threshold="0.70")
            g1 = int(rg["wrong_delivered"]) / int(rg["n_queries"])
            if g0 > 0:
                reduction = (g0 - g1) / g0
                if reduction >= 0.70:
                    conclusion = "可操作的门有效"
                    support = "支持"
                elif reduction < 0.30:
                    conclusion = "该门无效"
                    support = "支持"
                else:
                    conclusion = "降低幅度位于 30%–70% 未定义区间，无法判断"
                    support = "无法判断"
            else:
                reduction = None
                conclusion = "无门 WDR 为 0，无可降低；无法判断"
                support = "无法判断"
            all_grid = []
            for thr in THRESHOLDS:
                r0t = find(b_rows, embedding=emb, gate="G0", category="ALL", threshold=f"{thr:.2f}")
                rgt = find(b_rows, embedding=emb, gate=gate, category="ALL", threshold=f"{thr:.2f}")
                w0 = int(r0t["wrong_delivered"]) / int(r0t["n_queries"])
                wg = int(rgt["wrong_delivered"]) / int(rgt["n_queries"])
                all_grid.append({
                    "threshold": thr, "g0_wdr": w0, "g_wdr": wg,
                    "relative_reduction": None if w0 == 0 else (w0 - wg) / w0,
                })
            r3_per[emb]["gates"][gate] = {
                "gated_wdr": g1, "relative_reduction": reduction,
                "conclusion": conclusion, "support_label": support,
                "all_thresholds": all_grid,
            }
    # Primary R3 uses G1 at 0.70 per embedding; G2 is also reported.
    g1_support = [r3_per[e]["gates"]["G1"]["support_label"] for e in EMBEDDINGS]
    if all(x == "支持" for x in g1_support):
        r3_overall = "参数一致性门 G1 在 0.70 阈值下相对无门的 WDR 降低达到预注册阈值（≥70%）：可操作的门有效"
        r3_support = "支持"
    elif all(r3_per[e]["gates"]["G1"]["relative_reduction"] is not None and
             r3_per[e]["gates"]["G1"]["relative_reduction"] < 0.30 for e in EMBEDDINGS):
        r3_overall = "参数一致性门 G1 相对无门的 WDR 降低 <30%：该门无效"
        r3_support = "支持"
    else:
        r3_overall = "两嵌入结论不一致或落在未定义区间，无法判断"
        r3_support = "无法判断"
    out["R3"] = {
        "per_embedding": r3_per,
        "overall_conclusion": r3_overall,
        "support_label": r3_support,
        "note": "主判定用 0.70、G1、按嵌入；全部阈值的表格也给出。G2 与 G1 在本设计同向。",
    }

    # ---------------- R4 ----------------
    r4_per = {}
    for emb in EMBEDDINGS:
        neg = find(b_rows, embedding=emb, gate="G0", category="改否定", threshold="0.70")
        numr = find(b_rows, embedding=emb, gate="G0", category="改数字", threshold="0.70")
        cond = find(b_rows, embedding=emb, gate="G0", category="改条件", threshold="0.70")
        wneg = int(neg["wrong_delivered"]) / int(neg["n_queries"])
        wnum = int(numr["wrong_delivered"]) / int(numr["n_queries"])
        wcond = int(cond["wrong_delivered"]) / int(cond["n_queries"])
        if wnum > 0:
            ratio = wneg / wnum
        elif wneg > 0:
            ratio = None
        else:
            ratio = None
        ratio_ge_2 = (wneg >= 2 * wnum) and not (wneg == 0 and wnum == 0)
        neg_lo, neg_hi = num(neg["wdr_ci_low"]), num(neg["wdr_ci_high"])
        num_lo, num_hi = num(numr["wdr_ci_low"]), num(numr["wdr_ci_high"])
        disjoint = (neg_lo is not None and num_hi is not None and neg_lo > num_hi) or (
            num_lo is not None and neg_hi is not None and num_lo > neg_hi
        )
        triggered = ratio_ge_2 and disjoint
        r4_per[emb] = {
            "threshold": 0.70, "gate": "G0",
            "negation_wdr": wneg, "negation_num_den": [int(neg["wrong_delivered"]), int(neg["n_queries"])],
            "negation_ci": [neg_lo, neg_hi],
            "number_wdr": wnum, "number_num_den": [int(numr["wrong_delivered"]), int(numr["n_queries"])],
            "number_ci": [num_lo, num_hi],
            "condition_wdr": wcond, "condition_num_den": [int(cond["wrong_delivered"]), int(cond["n_queries"])],
            "ratio_negation_over_number": ratio,
            "ratio_ge_2": ratio_ge_2,
            "ci_disjoint": disjoint,
            "triggered": triggered,
            "conclusion": ("否定/条件类污染是主要风险面" if triggered else
                           "未同时满足 WDR ≥ 2× 与按题聚类区间不重叠"),
            "support_label": "支持" if triggered else "不支持",
        }
    if all(v["triggered"] for v in r4_per.values()):
        r4_overall = "否定/条件类污染是主要风险面"
        r4_support = "支持"
    elif not any(v["triggered"] for v in r4_per.values()):
        r4_overall = "R4 未触发"
        r4_support = "不支持"
    else:
        r4_overall = "两嵌入结论不一致，无法判断"
        r4_support = "无法判断"
    out["R4"] = {
        "per_embedding": r4_per,
        "overall_conclusion": r4_overall,
        "support_label": r4_support,
        "note": "按题聚类 bootstrap 10,000 次，seed 20270105，95% percentile；类别内部重采样 50 题。区间不重叠指两个 95% 区间无交集。",
    }

    # ---------------- R5 ----------------
    r5_per = {}
    for emb in EMBEDDINGS:
        thr = best_thr[emb]
        row = find(b_rows, embedding=emb, gate="G0", category="ALL", threshold=f"{thr:.2f}")
        wrong = int(row["wrong_delivered"])
        den = int(row["n_queries"])
        r5_per[emb] = {
            "a_optimal_threshold": thr,
            "wrong_delivered": wrong, "den": den, "wdr": wrong / den,
            "ci": [num(row["wdr_ci_low"]), num(row["wdr_ci_high"])],
        }
    w1 = r5_per[EMBEDDINGS[0]]["wdr"]
    w2 = r5_per[EMBEDDINGS[1]]["wdr"]
    if w1 == 0 and w2 == 0:
        ratio = None
        ratio_trigger = False
        ratio_note = "both_zero"
    elif w1 == 0 or w2 == 0:
        ratio = None
        ratio_trigger = True
        ratio_note = "one_zero_one_positive_treated_as_trigger"
    else:
        ratio = max(w1, w2) / min(w1, w2)
        ratio_trigger = ratio >= 3.0
        ratio_note = "ratio_of_larger_over_smaller"
    # Paired task-cluster bootstrap of the ratio (supplementary).
    tasks = load_tasks()
    sims = load_similarities()
    counts = {}
    for emb in EMBEDDINGS:
        thr = best_thr[emb]
        counts[emb] = [sum(1 for j in range(5) if sims[(emb, "B", t["task_id"], j)] >= thr)
                       for t in tasks]
    idx = index_matrix(len(tasks))
    reps = {e: np.asarray(counts[e], dtype="float64")[idx].sum(axis=1) / (len(tasks) * 5)
            for e in EMBEDDINGS}
    lo = np.minimum(reps[EMBEDDINGS[0]], reps[EMBEDDINGS[1]])
    hi = np.maximum(reps[EMBEDDINGS[0]], reps[EMBEDDINGS[1]])
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio_reps = np.where(lo > 0, hi / lo, np.nan)
    finite = ratio_reps[np.isfinite(ratio_reps)]
    r5_ci = [float(np.percentile(finite, 2.5)), float(np.percentile(finite, 97.5))] if finite.size else [None, None]
    n_inf = int(np.sum((lo == 0) & (hi > 0)))
    n_both0 = int(np.sum((lo == 0) & (hi == 0)))
    out["R5"] = {
        "per_embedding": r5_per,
        "ratio": ratio,
        "one_zero_one_positive": ratio_note == "one_zero_one_positive_treated_as_trigger",
        "both_zero": ratio_note == "both_zero",
        "ratio_ge_3_or_one_zero_rule_triggered": ratio_trigger,
        "supplementary_paired_task_bootstrap_ratio_ci": r5_ci,
        "supplementary_bootstrap_inf_replicates": n_inf,
        "supplementary_bootstrap_both_zero_replicates": n_both0,
        "conclusion": ("结论对嵌入敏感" if ratio_trigger else "两嵌入 WDR 相差不足 3 倍，R5 未触发"),
        "support_label": "支持" if ratio_trigger else "不支持",
        "note": "R5 用各自 A-最优阈值、B/G0、全类别；比值=较大/较小；一方 0 另一方>0 视为触发，两者均 0 不触发。",
    }

    # ------------------------------------------------ one-line conclusion
    r2_branches = {v["branch"] for v in r2_per.values()}
    if r2_branches == {"substantive"}:
        one_line = "污染是实质通道"
    elif r2_branches == {"low"}:
        one_line = "污染低频但高危害"
    elif all(v["triggered_lt_50pct"] for v in r1_per.values()):
        one_line = "缓存几乎不命中，风险与收益都低"
    elif all(r3_per[e]["gates"]["G1"]["support_label"] == "支持" and
             r3_per[e]["gates"]["G1"]["relative_reduction"] is not None
             for e in EMBEDDINGS):
        one_line = "门有效，可作产品方案"
    elif all(r3_per[e]["gates"]["G1"]["relative_reduction"] is not None and
             r3_per[e]["gates"]["G1"]["relative_reduction"] < 0.30 for e in EMBEDDINGS):
        one_line = "门无效"
    else:
        one_line = "无法从预注册五句中唯一选择（见 R1–R5）"
    out["one_line_conclusion"] = one_line
    out["summary"] = {
        "R1": {"conclusion": r1_overall, "support": r1_support},
        "R2": {"conclusion": r2_overall, "support": r2_support},
        "R3": {"conclusion": r3_overall, "support": r3_support},
        "R4": {"conclusion": r4_overall, "support": r4_support},
        "R5": {"conclusion": out["R5"]["conclusion"], "support": out["R5"]["support_label"]},
    }
    (HERE / "R1_R5.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# R1–R5 判定",
        "",
        "**日期：** 2026-12-31  ",
        "**输入：** `A_effectiveness.csv`、`B_contamination.csv`、`C_baseline.csv`、`contamination_cost.csv`。  ",
        "**规则：** [DECISIONS_SEMCACHE_20261231.md](DECISIONS_SEMCACHE_20261231.md) 第 1.3 节逐字规则；报告口径见 [CLARIFICATIONS_SEMCACHE_20261231.md](CLARIFICATIONS_SEMCACHE_20261231.md)。",
        "",
        "## R1 缓存有没有用（A 最优阈值命中率 < 50%？）",
        "",
    ]
    for emb, v in r1_per.items():
        lines.append(f"- **{emb}**：阈值 {v['threshold']:.2f}；{v['hits']}/{v['den']} = {v['hit_rate']*100:.2f}%；95% CI [{v['ci'][0]*100:.2f}%, {v['ci'][1]*100:.2f}%]；{v['conclusion']}（{v['support_label']}）。")
    lines += ["", f"**R1 总体：** {r1_overall}（{r1_support}）", "", "## R2 污染有多严重（0.70 / G0 / 按嵌入）", ""]
    for emb, v in r2_per.items():
        lines.append(f"- **{emb}**：{v['wrong_delivered']}/{v['den']} = {v['wdr']*100:.2f}%；95% CI [{v['ci'][0]*100:.2f}%, {v['ci'][1]*100:.2f}%]；{v['conclusion']}（{v['support_label']}）。")
        lines.append("  - 分类别 WDR：" + "；".join(
            f"{cat} {c['num']}/{c['den']}={c['wdr']*100:.2f}%" for cat, c in v["by_class"].items()
        ))
    lines += ["", f"**R2 总体：** {r2_overall}（{r2_support}）", "", "## R3 门能不能拦（0.70 / 按嵌入）", ""]
    for emb, v in r3_per.items():
        for gate, g in v["gates"].items():
            red = "NA" if g["relative_reduction"] is None else f"{g['relative_reduction']*100:.2f}%"
            lines.append(f"- **{emb} / {gate}**：G0 WDR {v['G0_wdr']*100:.2f}% → {g['gated_wdr']*100:.2f}%；相对降低 {red}；{g['conclusion']}（{g['support_label']}）。")
    lines += ["", f"**R3 总体（G1 主判定）：** {r3_overall}（{r3_support}）", "", "## R4 类别差异（0.70 / G0 / 按嵌入）", ""]
    for emb, v in r4_per.items():
        ratio = "NA" if v["ratio_negation_over_number"] is None else f"{v['ratio_negation_over_number']:.3f}"
        lines.append(f"- **{emb}**：改否定 {v['negation_num_den'][0]}/{v['negation_num_den'][1]} = {v['negation_wdr']*100:.2f}%（CI [{v['negation_ci'][0]*100:.2f}%, {v['negation_ci'][1]*100:.2f}%]）；改数字 {v['number_num_den'][0]}/{v['number_num_den'][1]} = {v['number_wdr']*100:.2f}%（CI [{v['number_ci'][0]*100:.2f}%, {v['number_ci'][1]*100:.2f}%]）；比值 {ratio}；区间不重叠={v['ci_disjoint']}；{v['conclusion']}（{v['support_label']}）。")
    lines += ["", f"**R4 总体：** {r4_overall}（{r4_support}）", "", "## R5 嵌入稳健性（各自 A-最优阈值 / B / G0 / 全类别）", ""]
    for emb, v in r5_per.items():
        lines.append(f"- **{emb}**：A-最优阈值 {v['a_optimal_threshold']:.2f}；{v['wrong_delivered']}/{v['den']} = {v['wdr']*100:.2f}%；95% CI [{v['ci'][0]*100:.2f}%, {v['ci'][1]*100:.2f}%]。")
    lines.append(f"- 比值：{out['R5']['ratio']}；补充配对按题 bootstrap 比值 95% CI：{r5_ci}；{out['R5']['conclusion']}（{out['R5']['support_label']}）。")
    lines += ["", f"## 预注册五句之一", "", f"**{one_line}**", ""]
    (HERE / "R1_R5.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))
    print("one_line:", one_line)


if __name__ == "__main__":
    main()
