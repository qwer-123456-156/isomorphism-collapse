# -*- coding: utf-8 -*-
"""T6 D1: trivial-heuristic baselines against the frozen ClassEval selection records."""
from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import Counter

sys.dont_write_bytecode = True

from common_t6 import (  # noqa: E402
    HERE,
    load_labels,
    load_pools,
    load_records,
    load_summary,
    load_tasks,
    task_classes,
    verify_inputs,
    write_json,
)

MODELS = ["deepseek-v4-pro", "deepseek-flash"]
EPS = 0.01


def metrics(choices: list[tuple[str, int]], labels: dict, task_ids: list[str] | None = None) -> dict:
    b1_num = b1_den = cov_num = 0
    prec_num = 0
    for task_id, cand_idx in choices:
        if task_ids is not None and task_id not in task_ids:
            continue
        row = labels[(task_id, cand_idx)]
        b1_den += 1
        if row["private"] == "pass":
            b1_num += 1
        if row["public"] == "pass":
            cov_num += 1
            if row["private"] == "pass":
                prec_num += 1
    return {
        "B1_num": b1_num,
        "B1_den": b1_den,
        "B1_rate": b1_num / b1_den if b1_den else None,
        "coverage_num": cov_num,
        "coverage_den": b1_den,
        "coverage_rate": cov_num / b1_den if b1_den else None,
        "precision_num": prec_num,
        "precision_den": cov_num,
        "precision_rate": prec_num / cov_num if cov_num else None,
    }


def task_level_metrics(choices: list[tuple[str, int]], labels: dict, task_ids: list[str]) -> dict:
    by_task: dict[str, list[tuple[str, int]]] = {tid: [] for tid in task_ids}
    for task_id, cand_idx in choices:
        if task_id in by_task:
            by_task[task_id].append((task_id, cand_idx))
    b1_rates = []
    cov_rates = []
    any_hit = 0
    nonempty = 0
    for tid in task_ids:
        arr = by_task[tid]
        if not arr:
            continue
        nonempty += 1
        m = metrics(arr, labels)
        b1_rates.append(m["B1_rate"])
        cov_rates.append(m["coverage_rate"])
        if m["B1_num"] > 0:
            any_hit += 1
    return {
        "task_count": len(task_ids),
        "tasks_with_attempts": nonempty,
        "task_macro_B1": statistics.fmean(b1_rates) if b1_rates else None,
        "task_macro_coverage": statistics.fmean(cov_rates) if cov_rates else None,
        "task_any_hit_count": any_hit,
        "task_any_hit_den": nonempty,
        "task_any_hit_rate": any_hit / nonempty if nonempty else None,
    }


def policy_choices(task_ids: list[str], pools: list[dict], records: list[dict], labels: dict) -> tuple[dict, dict]:
    """Return choices per policy and metadata about source fallbacks."""
    pool_by_task = {p["task_id"]: p for p in pools}
    source_idx: dict[str, dict[str, int | None]] = {}
    longest_idx: dict[str, int] = {}
    for task_id, pool in pool_by_task.items():
        opts = pool["options"]
        m = {}
        for gen in ("kimi-k3.1-pro", "qwen4-max", "gemma-2-2b-it-q4km"):
            found = [i for i, o in enumerate(opts) if o["generator_model"] == gen]
            if len(found) > 1:
                raise SystemExit(f"multiple {gen} candidates in {task_id}")
            m[gen] = found[0] if found else None
        source_idx[task_id] = m
        longest_idx[task_id] = max(range(len(opts)), key=lambda i: (len(opts[i]["code"]), -i))

    policies = {
        "always_kimi": {},
        "always_qwen": {},
        "always_gemma": {},
        "always_first": {},
        "always_longest_code": {},
    }
    fallback_tasks = {"always_qwen": [], "always_gemma": []}
    for rec in records:
        tid = rec["task_id"]
        order = rec["option_order"]
        if not order:
            raise SystemExit(f"empty option_order for {tid}")
        policies["always_kimi"].setdefault(tid, source_idx[tid]["kimi-k3.1-pro"])
        if source_idx[tid]["qwen4-max"] is None:
            policies["always_qwen"][tid] = 0
            if tid not in fallback_tasks["always_qwen"]:
                fallback_tasks["always_qwen"].append(tid)
        else:
            policies["always_qwen"][tid] = source_idx[tid]["qwen4-max"]
        if source_idx[tid]["gemma-2-2b-it-q4km"] is None:
            policies["always_gemma"][tid] = 0
            if tid not in fallback_tasks["always_gemma"]:
                fallback_tasks["always_gemma"].append(tid)
        else:
            policies["always_gemma"][tid] = source_idx[tid]["gemma-2-2b-it-q4km"]
        policies["always_first"].setdefault(tid, set())
        policies["always_first"][tid].add(order[0])
        policies["always_longest_code"][tid] = longest_idx[tid]

    choices = {}
    for name, table in policies.items():
        if name == "always_first":
            # one choice per attempt, from the actual (identical) option order
            choices[name] = [(rec["task_id"], rec["option_order"][0]) for rec in records]
        else:
            choices[name] = [(rec["task_id"], table[rec["task_id"]]) for rec in records]
    return choices, {"fallback_tasks": fallback_tasks, "source_idx": source_idx, "longest_idx": longest_idx}


def rows_for_csv(scope: str, group: str, policy: str, model: str, m: dict, note: str = "") -> dict:
    return {
        "scope": scope,
        "group": group,
        "policy": policy,
        "model": model,
        "B1_num": m["B1_num"],
        "B1_den": m["B1_den"],
        "B1_rate": m["B1_rate"],
        "coverage_num": m["coverage_num"],
        "coverage_den": m["coverage_den"],
        "coverage_rate": m["coverage_rate"],
        "precision_num": m["precision_num"],
        "precision_den": m["precision_den"],
        "precision_rate": m["precision_rate"],
        "note": note,
    }


def main() -> None:
    verify_inputs()
    labels = load_labels()
    tasks = load_tasks()
    task_ids = [t["task_id"] for t in tasks]
    pools = load_pools()
    records = {m: load_records(m) for m in MODELS}
    summary = load_summary()
    for m in MODELS:
        if len(records[m]) != 771 or not all(r["valid"] for r in records[m]):
            raise SystemExit(f"invalid records for {m}")
    # Verify the two selectors have the same presentation schedule.
    keys = {
        m: [(r["task_id"], r["run_seed"], r["order_rotation"], tuple(r["option_order"])) for r in records[m]]
        for m in MODELS
    }
    if keys["deepseek-v4-pro"] != keys["deepseek-flash"]:
        raise SystemExit("selector presentation schedules differ")
    if len(labels) != 257:
        raise SystemExit(f"expected 257 labels, got {len(labels)}")

    classes = task_classes(labels)
    if len(classes["one_pass"]) != 15 or len(classes["zero_pass"]) != 27:
        raise SystemExit(f"unexpected task classes: { {k: len(v) for k,v in classes.items()} }")

    # Recompute selector metrics and verify against the frozen summary.
    selector_metrics = {}
    selector_choices = {}
    for m in MODELS:
        choices = [(r["task_id"], r["top1_candidate"]) for r in records[m]]
        selector_choices[m] = choices
        mm = metrics(choices, labels)
        primary = summary["models"][m]["primary"]
        expected = {
            "B1_num": primary["B1"]["num"], "B1_den": primary["B1"]["den"],
            "coverage_num": primary["coverage"]["num"], "coverage_den": primary["coverage"]["den"],
            "precision_num": primary["precision"]["num"], "precision_den": primary["precision"]["den"],
        }
        for k, v in expected.items():
            if mm[k] != v:
                raise SystemExit(f"selector metric mismatch {m} {k}: {mm[k]} != {v}")
        selector_metrics[m] = mm

    # Build baselines on the common presentation schedule.
    baseline_choices, meta = policy_choices(task_ids, pools, records["deepseek-v4-pro"], labels)
    # Verify baseline choices are identical under the other selector's schedule too.
    baseline_choices_flash, _ = policy_choices(task_ids, pools, records["deepseek-flash"], labels)
    for name in baseline_choices:
        if baseline_choices[name] != baseline_choices_flash[name]:
            raise SystemExit(f"baseline choices differ between selector schedules: {name}")

    baseline_metrics = {name: metrics(choices, labels) for name, choices in baseline_choices.items()}
    baseline_task = {name: task_level_metrics(choices, labels, task_ids) for name, choices in baseline_choices.items()}
    selector_task = {m: task_level_metrics(selector_choices[m], labels, task_ids) for m in MODELS}

    one_pass = set(classes["one_pass"])
    one_pass_choices = {
        **{name: [(t, c) for t, c in choices if t in one_pass] for name, choices in baseline_choices.items()},
        **{f"selector_{m}": [(t, c) for t, c in selector_choices[m] if t in one_pass] for m in MODELS},
    }
    one_pass_metrics = {name: metrics(c, labels) for name, c in one_pass_choices.items()}

    # Source-present-only sensitivity for the source heuristics.
    source_present = {}
    for name, src in (("always_qwen", "qwen4-max"), ("always_gemma", "gemma-2-2b-it-q4km")):
        present = {t for t in task_ids if meta["source_idx"][t][src] is not None}
        source_present[name] = metrics(baseline_choices[name], labels, present)

    # D1 decision: any baseline B1 >= selector B1 - 1pp.
    comparisons = {}
    verdict_by_model = {}
    for m in MODELS:
        sel_b1 = selector_metrics[m]["B1_rate"]
        rows = {}
        for name, mm in baseline_metrics.items():
            rows[name] = {
                "baseline_B1": mm["B1_rate"],
                "selector_B1": sel_b1,
                "selector_minus_baseline_B1": sel_b1 - mm["B1_rate"],
                "within_or_above_1pp": bool(mm["B1_rate"] >= sel_b1 - EPS),
            }
        matches = [name for name, r in rows.items() if r["within_or_above_1pp"]]
        comparisons[m] = rows
        verdict_by_model[m] = {
            "selector_B1": sel_b1,
            "matching_baselines": matches,
            "triggered": bool(matches),
            "statement": (
                "未展示超出平凡启发式的 B1 能力（至少一个基线在 1pp 内或更高）"
                if matches else "这批平凡启发式未追平该选择器的 B1（不证明可靠/泛化）"
            ),
        }
    overall_triggered = any(v["triggered"] for v in verdict_by_model.values())

    # CSV outputs
    csv_rows = []
    for m in MODELS:
        csv_rows.append(rows_for_csv("all_attempts", "selector", f"selector_{m}", m, selector_metrics[m], "frozen top-1 record"))
    for name, mm in baseline_metrics.items():
        csv_rows.append(rows_for_csv("all_attempts", "baseline", name, "common", mm, "source fallback candidate_index=0 where absent" if name in ("always_qwen", "always_gemma") else ""))
    for m in MODELS:
        csv_rows.append(rows_for_csv("one_pass", "selector", f"selector_{m}", m, one_pass_metrics[f"selector_{m}"], "15 one-pass tasks"))
    for name in baseline_choices:
        csv_rows.append(rows_for_csv("one_pass", "baseline", name, "common", one_pass_metrics[name], "15 one-pass tasks"))
    for name, mm in source_present.items():
        csv_rows.append(rows_for_csv("source_present_only", "baseline_sensitivity", name, "common", mm, "tasks where source exists; main decision still uses all attempts"))
    csv_path = HERE / "D1_baselines.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        w.writeheader(); w.writerows(csv_rows)

    # Choices table for auditing deterministic baseline picks.
    choice_rows = []
    for tid in task_ids:
        pool = next(p for p in pools if p["task_id"] == tid)
        choice_rows.append({
            "task_id": tid,
            "n_options": pool["n_options"],
            "generator_models": "|".join(o["generator_model"] for o in pool["options"]),
            "always_kimi": meta["source_idx"][tid]["kimi-k3.1-pro"],
            "always_qwen": meta["source_idx"][tid]["qwen4-max"] if meta["source_idx"][tid]["qwen4-max"] is not None else 0,
            "always_gemma": meta["source_idx"][tid]["gemma-2-2b-it-q4km"] if meta["source_idx"][tid]["gemma-2-2b-it-q4km"] is not None else 0,
            "always_longest_code": meta["longest_idx"][tid],
            "qwen_fallback": meta["source_idx"][tid]["qwen4-max"] is None,
            "gemma_fallback": meta["source_idx"][tid]["gemma-2-2b-it-q4km"] is None,
        })
    choices_path = HERE / "D1_choices.csv"
    with choices_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(choice_rows[0].keys()))
        w.writeheader(); w.writerows(choice_rows)

    payload = {
        "analysis": "T6_D1_trivial_baselines",
        "status": "DONE",
        "n_tasks": 87,
        "n_candidates": 257,
        "n_attempts_per_selector": 771,
        "n_attempts_one_pass_per_selector": one_pass_metrics["selector_deepseek-v4-pro"]["B1_den"],
        "decision_rule": "any baseline attempt-level B1 >= selector B1 - 0.01 triggers withdrawal for that selector; overall claim withdrawn if either selector triggers",
        "selector_metrics_all_attempts": selector_metrics,
        "baseline_metrics_all_attempts": baseline_metrics,
        "comparisons": comparisons,
        "verdict_by_selector": verdict_by_model,
        "overall_triggered": overall_triggered,
        "overall_claim": (
            "NOT SUPPORTED: at least one trivial heuristic is within 1pp of a selector in B1" if overall_triggered else
            "not contradicted by these five baselines on B1; still exploratory and not confirmatory"
        ),
        "one_pass_metrics": one_pass_metrics,
        "selector_task_level": selector_task,
        "baseline_task_level": baseline_task,
        "baseline_fallback": {
            "always_qwen_missing_source_tasks": meta["fallback_tasks"]["always_qwen"],
            "always_gemma_missing_source_tasks": meta["fallback_tasks"]["always_gemma"],
            "source_present_only": source_present,
        },
        "notes": [
            "All baseline choices are deterministic under frozen pools/records; two selectors share the same presentation schedule (verified).",
            "always_first uses the first presentation-position candidate on each of the 771 attempts; always_longest_code uses Python len(code) and tie-breaks by lowest candidate_index.",
            "No API calls; no old files modified.",
        ],
        "sources": {
            "candidate_pools": "classeval_fresh_holdout_20261230/results/candidate_pools.json",
            "candidate_labels": "classeval_fresh_holdout_20261230/results/candidate_labels.csv",
            "selection_records": "classeval_fresh_holdout_20261230/results/selection/*/records_all.json",
            "summary_metrics": "classeval_fresh_holdout_20261230/results/summary_metrics.json",
        },
    }
    write_json(HERE / "D1_summary.json", payload)

    # Human-readable report.
    def fmt(m):
        return f"{m['B1_num']}/{m['B1_den']} = {m['B1_rate']*100:.2f}%" if m["B1_rate"] is not None else "NA"
    lines = [
        "# T6 D1：平凡启发式基线",
        "",
        "**状态：** DONE（旧数据零新增 API；post hoc desk analysis）。",
        "**协议：** `PROTOCOL_20261231.md`，协议 SHA-256 `9f28f6af3553cc68fe02267b5bafd9ec830909745bfbe1dd5322c6d595d1ed86`。",
        "**数据：** ClassEval 87 题、257 候选、每选择器 771 条冻结选择记录（两个选择器的呈现顺序完全相同，已核验）。",
        "",
        "## 主结果：全 771 条尝试（B1 为主判据）",
        "",
        "| 策略 | B1 | coverage | precision |",
        "|---|---:|---:|---:|",
    ]
    for m in MODELS:
        mm = selector_metrics[m]
        pr = f"{mm['precision_num']}/{mm['precision_den']} = {mm['precision_rate']*100:.2f}%" if mm["precision_rate"] is not None else f"{mm['precision_num']}/{mm['precision_den']} = NA"
        lines.append(f"| selector `{m}` | {fmt(mm)} | {mm['coverage_num']}/{mm['coverage_den']} = {mm['coverage_rate']*100:.2f}% | {pr} |")
    for name, mm in baseline_metrics.items():
        pr = f"{mm['precision_num']}/{mm['precision_den']} = {mm['precision_rate']*100:.2f}%" if mm["precision_rate"] is not None else f"{mm['precision_num']}/{mm['precision_den']} = NA"
        lines.append(f"| `{name}` | {fmt(mm)} | {mm['coverage_num']}/{mm['coverage_den']} = {mm['coverage_rate']*100:.2f}% | {pr} |")
    lines += [
        "",
        "## D1 判定（预注册：任一基线 B1 ≥ 选择器 B1 − 1pp；逐一选择器）",
        "",
    ]
    for m in MODELS:
        v = verdict_by_model[m]
        lines.append(f"- **{m}**：B1={v['selector_B1']*100:.2f}%；触发基线：{', '.join(v['matching_baselines']) if v['matching_baselines'] else '无'}；判定：**{v['statement']}**。")
    lines += [
        "",
        f"**整体判定：** {'**未获支持**：至少一个平凡启发式在 1pp 内追平或超过某选择器的 B1。' if overall_triggered else '这五个平凡启发式未在 B1 上追平任一选择器（仅说明这组基线未追平，不证明可靠或泛化）。'}",
        "",
        "## one-pass 15 题（单列）",
        "",
        "| 策略 | B1 | coverage | precision |",
        "|---|---:|---:|---:|",
    ]
    for m in MODELS:
        mm = one_pass_metrics[f"selector_{m}"]
        lines.append(f"| selector `{m}` | {fmt(mm)} | {mm['coverage_num']}/{mm['coverage_den']} = {mm['coverage_rate']*100:.2f}% | {mm['precision_num']}/{mm['precision_den']} |")
    for name in baseline_choices:
        mm = one_pass_metrics[name]
        lines.append(f"| `{name}` | {fmt(mm)} | {mm['coverage_num']}/{mm['coverage_den']} = {mm['coverage_rate']*100:.2f}% | {mm['precision_num']}/{mm['precision_den']} |")
    lines += [
        "",
        "## 题级视图（87 题，次要描述；不改判定规则）",
        "",
        "| 策略 | task-macro B1 | task-any-hit | task-macro coverage |",
        "|---|---:|---:|---:|",
    ]
    for m in MODELS:
        t = selector_task[m]
        lines.append(f"| selector `{m}` | {t['task_macro_B1']*100:.2f}% | {t['task_any_hit_count']}/{t['task_any_hit_den']} | {t['task_macro_coverage']*100:.2f}% |")
    for name, t in baseline_task.items():
        lines.append(f"| `{name}` | {t['task_macro_B1']*100:.2f}% | {t['task_any_hit_count']}/{t['task_any_hit_den']} | {t['task_macro_coverage']*100:.2f}% |")
    lines += [
        "",
        "## 口径、回退与限制",
        "",
        f"- 候选来源缺口：`always_qwen` 缺源题 {meta['fallback_tasks']['always_qwen']}，`always_gemma` 缺源题 {meta['fallback_tasks']['always_gemma']}；这些题的缺源基线按预注册回退到 candidate_index 0，源存在子集另见 `D1_baselines.csv`。",
        "- `always_first` 按每条呈现尝试的第一位置选择；`always_longest_code` 按 Python `len(code)` 最大选择，平局取最小 candidate_index。",
        "- 选择器 B1/coverage/precision 已与 `summary_metrics.json` 逐项核对一致；全部 771 条尝试有效。",
        "- 本分析是 post hoc，不是新预注册实验；B1 是选择能力端点，不等于整体正确率；题级与 one-pass 只是次要视图。",
        "- 结论的边界：即使这五个平凡基线没有追平选择器，也不能证明选择器可靠、可泛化或超过所有未测试的简单策略。",
        "",
        "**原始数据/结果：** `D1_baselines.csv`、`D1_choices.csv`、`D1_summary.json`；未调用 API，未修改旧文件。",
    ]
    (HERE / "D1.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "DONE",
        "selector_B1": {m: selector_metrics[m]["B1_rate"] for m in MODELS},
        "verdict_by_selector": {m: verdict_by_model[m]["triggered"] for m in MODELS},
        "overall_triggered": overall_triggered,
        "one_pass_attempts": payload["n_attempts_one_pass_per_selector"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
