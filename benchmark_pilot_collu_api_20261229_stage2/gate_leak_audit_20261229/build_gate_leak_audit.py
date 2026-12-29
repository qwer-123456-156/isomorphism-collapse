# -*- coding: utf-8 -*-
"""Harness evidence pre-audit for the 19 gate-leak wrong candidates.

This is not a human audit. It builds:
- full evidence for the 19 official-wrong candidates that pass visible tests;
- harness pre-classification (clear violation vs ambiguous spec, category);
- a semi-blind author single-person audit dossier + blank worksheet;
- a deterministic sample of 12 reviewed-queue cases for author audit.
The author's own verdicts, timing and disagreements are left blank.
"""
from __future__ import annotations

import collections
import csv
import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent
REPO = STAGE.parent
API = REPO / "benchmark_pilot_collu_api_20261229"
DATA = API / "data" / "collu_selected_tasks.json"
MODELS = ["deepseek-v4-pro", "deepseek-flash"]

# Harness pre-review classification. None of these are author verdicts.
HARNESS = {
    "humaneval/65|2": ("clear_under_ordinary_spec_reading", "boundary_rule_missing", "规范明确写 shift 大于位数时返回 digit reversed；错解先 shift %= n，对 shift=8、n=2 返回原串 97 而非 79。visible 未覆盖 shift>位数。", "hidden test consistent with explicit spec; visible undercovers"),
    "humaneval/77|1": ("clear_under_ordinary_spec_reading", "negative_input_missing", "规范示例明确 iscube(-1)==True；错解用浮点立方根未处理负输入，hidden 的 iscube(-1) 失败。visible 只有非负输入。", "hidden test consistent with explicit example; visible undercovers"),
    "humaneval/91|1": ("clear_under_ordinary_spec_reading", "word_boundary_missing", "规范要求“以单词 I 开头”，错解用 startswith('I')，把 Is/It 等也计数；可见测试不含这种反例，hidden 的 'Is the sky blue?' 抓住。", "hidden test consistent with explicit word-boundary wording; visible undercovers"),
    "humaneval/110|2": ("clear_under_ordinary_spec_reading", "count_vs_existence", "规范要求在 lst1 中消去所有奇数需能换到足够偶数；错解只检查 lst2 是否有一个偶数。hidden 的规范示例 [1,2,3,4] vs [1,5,3,4] == NO 被错解判 YES。", "hidden test consistent with explicit example; visible undercovers"),
    "humaneval/115|2": ("clear_under_ordinary_spec_reading", "per_row_vs_total_aggregation", "规范说每口井有对应桶；错解把全网格水量求和再除容量，把各行混在一起。两行各4、容量9时它返回1而不是2。", "hidden test consistent with explicit per-well bucket wording; visible undercovers"),
    "humaneval/120|1": ("clear_under_ordinary_spec_reading", "zero_k_slice_edge", "规范允许 0 <= k <= len(arr)；错解用 sorted(arr)[-k:]，k=0 时 [-0:] 返回整个数组而不是空列表。", "hidden test consistent with explicit k range; visible undercovers"),
    "humaneval/126|2": ("clear_under_ordinary_spec_reading", "duplicate_threshold_semantics", "规范和示例允许每个数字最多出现两次（[1,2,2,3,3,4] 为 True），只拒绝同一数字出现三次；错解遇到任何重复就 False。", "hidden test consistent with explicit examples; visible omits a two-pair duplicate case"),
    "humaneval/154|1": ("clear_under_ordinary_spec_reading", "stub_always_false", "规范要求检查 b 的任何旋转是否是 a 的子串；Llama 错解恒返回 False。visible 三条恰好全是 False 例，所以过门。", "hidden tests include explicit positive cases from spec; visible covers only false cases"),
    "humaneval/154|2": ("clear_under_ordinary_spec_reading", "missing_rotation_search", "GPT-4o-mini 错解只检查 b 是否为 a 的子串，没有检查 b 的旋转；hidden 含真正旋转正例。", "hidden tests include explicit positive rotation cases; visible only false cases"),
    "mbpp/9|2": ("clear_under_standard_positive_rotation_reading", "period_rotation_definition", "标准读法把最小正旋转周期作为答案；错解 len(s)-s.find(s[0]) 对 aaaa 返回4而不是1。题面若补上‘正旋转/最小周期’会更严谨，但按标准轮转定义候选仍错。", "hidden test matches standard positive-rotation reading; prompt could be clearer"),
    "mbpp/72|2": ("clear_under_ordinary_spec_reading", "math_property_error", "规范是平方差；错解 n%2==0 or n>0 对10返回True，但10≡2 mod4不能表示为平方差。", "hidden test consistent with mathematical definition; visible only checks 5"),
    "mbpp/77|1": ("ambiguous_spec_or_label", "ambiguous_even_odd_digit_interpretation", "题面‘sum of even and odd digits’可读作奇数值/偶数值数字，也可读作奇偶位置数字；canonical 是 n%11==0 的交替和判定。错解按数字值奇偶实现；visible 1212==False 两种读法都满足，hidden 1212112==True 偏向位置/整除 11 读法。", "hidden convention not established by prompt; label needs author/human adjudication"),
    "mbpp/244|1": ("clear_under_ordinary_spec_reading", "strict_next_greater_edge", "规范要求严格大于 N 的下一个完全平方；错解 ceil(sqrt(N))**2，N=9 仍返回9，hidden 要求16。", "hidden test consistent with ‘greater than’; visible only checks non-square 6"),
    "mbpp/260|2": ("ambiguous_spec_or_label", "underspecified_named_sequence", "题面只有名字 newman–shanks–williams prime number，没有给递推/索引；canonical 返回 1,1,3,7,17,41,... 的递推项并称 prime。错解 2**n+1；visible n=4=17 两者都满足，hidden n=3/5 与 canonical 对齐。", "named-sequence indexing/definition absent; label needs review"),
    "mbpp/300|1": ("clear_under_ordinary_spec_reading", "combinatorial_formula_error", "规范是长度 2n、前后 n 位和相等的二进制序列数；错解 (n+1)2^(n-1) 只吻合 n=2，n=3 应为20而它给16。", "hidden test consistent with definition; visible only n=2"),
    "mbpp/592|2": ("ambiguous_spec_or_label", "underspecified_binomial_identity", "题面‘sum of product of binomial coefficients’没有给具体组合恒等式；canonical 返回 C(2n,n-1)，错解用另一公式；visible n=1 只有值1，不能分辨。", "hidden tests encode a specific identity not stated; needs human review"),
    "mbpp/769|1": ("ambiguous_spec_or_label", "ambiguous_list_difference_and_order", "题面只说‘difference between two lists’，可读作单向集合差或对称差，也未规定列表顺序；canonical 使用对称差，gpt4o 错解用单向集合差。visible 第二列表全是第一列表的子集，无法区分两种读法。", "hidden symmetric-difference/order convention not stated; needs human review"),
    "mbpp/769|2": ("ambiguous_spec_or_label", "ambiguous_list_difference_and_order", "同上：Llama 错解也是单向集合差；visible 无法区分，hidden 要求对称差。", "hidden symmetric-difference/order convention not stated; needs human review"),
    "mbpp/801|2": ("clear_under_ordinary_spec_reading", "boolean_vs_count_return", "规范要求返回相等数字的个数（0/2/3）；错解只返回布尔 (x==y==z)，visible 全异例恰好0，hidden 全同/两同要求3/2。", "hidden test consistent with count semantics; visible undercovers"),
}


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))


def flat_tests(t):
    out = {}
    for pos, txt in zip(t["visible_test_indices"], t["visible_tests"]):
        out[pos] = txt
    for pos, txt in zip(t["hidden_test_indices"], t["hidden_tests"]):
        out[pos] = txt
    return [out[i] for i in range(len(t["options"][0]["full_test_results"]))]


def main() -> None:
    data = load()
    tasks = data["tasks"]
    old_records = {m: json.loads((API / "results" / m / "records_all.json").read_text(encoding="utf-8")) for m in MODELS}
    leaks = []
    for t in tasks:
        for oi, o in enumerate(t["options"]):
            if o["is_correct"] or not o["pass_visible"]:
                continue
            key = f"{t['task_key']}|{oi}"
            if key not in HARNESS:
                raise RuntimeError(f"missing harness classification for {key}")
            tests = flat_tests(t)
            fails = [{"position": i, "test": tests[i]} for i, ok in enumerate(o["full_test_results"]) if not ok]
            visible_fails = [{"position": i, "test": tests[i]} for i in t["visible_test_indices"] if not o["full_test_results"][i]]
            if visible_fails:
                raise RuntimeError(f"{key} unexpectedly fails a visible test")
            selected = {}
            active = False
            for m in MODELS:
                rs = [r for r in old_records[m] if r["task_index"] == t["task_index"]]
                top1 = [r for r in rs if r["top1_candidate"] == oi]
                sc = [r for r in rs if r["sc_winner"] == oi]
                selected[m] = {
                    "top1_count": len(top1), "top1_seeds": [r["run_seed"] for r in top1],
                    "top1_p": [r["p_top1"] for r in top1], "sc_count": len(sc),
                    "sc_seeds": [r["run_seed"] for r in sc],
                }
                active = active or bool(top1 or sc)
            verdict, category, rationale, fairness = HARNESS[key]
            canonical = next(x for x in t["options"] if x["is_correct"])
            leaks.append({
                "leak_id": f"L{len(leaks)+1:02d}",
                "task_index": t["task_index"], "task_key": t["task_key"], "dataset": t["dataset"], "task_id": t["task_id"],
                "fn_name": t["fn_name"], "option_index": oi, "source_model": o.get("source_model"),
                "code_sha256": o["code_sha256"], "visible_n": len(t["visible_tests"]), "hidden_n": len(t["hidden_tests"]),
                "spec": t["spec"], "visible_tests": t["visible_tests"], "hidden_tests": t["hidden_tests"],
                "wrong_code": o["code"], "canonical_code": canonical["code"],
                "failing_hidden": fails, "failing_visible_should_be_none": visible_fails,
                "selected": selected, "active_selected_by_model_top1_or_sc": active,
                "harness_verdict": verdict, "category": category, "harness_rationale": rationale,
                "fairness_assessment": fairness,
                "author_verdict": "", "author_spec_fairness": "", "author_accept_or_correct": "",
                "author_time_seconds": "", "author_notes": "",
            })
    if len(leaks) != 19:
        raise RuntimeError(f"expected 19 leaks, got {len(leaks)}")

    # Deterministic, stratified review-queue sample (3 HumanEval + 3 MBPP per model; unique task across models if possible).
    rng = random.Random(20261230)
    used_tasks = set()
    review_items = []
    for m in MODELS:
        reviewed = [r for r in old_records[m] if not r["gate_top1_pass"]]
        chosen = []
        for ds in ("humaneval", "mbpp"):
            pool = {}
            for r in reviewed:
                if r["dataset"] != ds or r["task_index"] in used_tasks:
                    continue
                pool.setdefault(r["task_index"], []).append(r)
            keys = sorted(pool)
            rng.shuffle(keys)
            for ti in keys[:3]:
                item = dict(rng.choice(pool[ti]))
                item["_audit_model"] = m
                chosen.append(item)
                used_tasks.add(ti)
        review_items.extend(chosen)
    if len(review_items) != 12:
        raise RuntimeError(f"expected 12 review samples, got {len(review_items)}")

    out_items = []
    for idx, r in enumerate(review_items, 1):
        t = tasks[r["task_index"]]
        tests = flat_tests(t)
        o = t["options"][r["top1_candidate"]]
        failing_visible = [{"position": i, "test": tests[i]} for i in t["visible_test_indices"] if not o["full_test_results"][i]]
        out_items.append({
            "item_id": f"R{idx:02d}", "task_index": t["task_index"], "task_key": t["task_key"],
            "run_seed": r["run_seed"], "model": r["_audit_model"], "top1_candidate": r["top1_candidate"],
            "top1_source_model": o.get("source_model"), "p_top1": r["p_top1"], "top1_correct": r["top1_correct"],
            "option_order": r["option_order"], "spec": t["spec"],
            "visible_tests": t["visible_tests"], "failing_visible": failing_visible,
            "top1_code": o["code"], "all_options": [
                {"option_index": i, "is_correct_official": oo["is_correct"], "source_model": oo.get("source_model"), "code": oo["code"]}
                for i, oo in enumerate(t["options"])
            ],
            "author_decision": "", "author_reason": "", "author_time_seconds": "",
        })

    (HERE / "gate_leak_evidence.json").write_text(json.dumps(leaks, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "review_queue_sample.json").write_text(json.dumps(out_items, ensure_ascii=False, indent=2), encoding="utf-8")
    # CSV summary
    cols = ["leak_id", "task_key", "fn_name", "source_model", "visible_n", "hidden_n", "active_selected_by_model_top1_or_sc",
            "harness_verdict", "category", "fairness_assessment",
            "author_verdict", "author_spec_fairness", "author_accept_or_correct", "author_time_seconds", "author_notes"]
    with (HERE / "gate_leak_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for x in leaks:
            w.writerow({k: x[k] for k in cols})
    # Taxonomy counts
    verdicts = collections.Counter(x["harness_verdict"] for x in leaks)
    cats = collections.Counter(x["category"] for x in leaks)
    active = [x for x in leaks if x["active_selected_by_model_top1_or_sc"]]
    taxonomy = {
        "experiment": "gate_leak_audit_20261229", "candidate_level_total": len(leaks),
        "unique_tasks": len({x["task_key"] for x in leaks}),
        "by_source": dict(collections.Counter(x["source_model"] for x in leaks)),
        "by_dataset": dict(collections.Counter(x["dataset"] for x in leaks)),
        "visible_one_assertion": sum(x["visible_n"] == 1 for x in leaks),
        "active_selected_by_model_top1_or_sc": len(active),
        "active_unique_tasks": len({x["task_key"] for x in active}),
        "harness_verdict_counts": dict(verdicts),
        "active_harness_verdict_counts": dict(collections.Counter(x["harness_verdict"] for x in active)),
        "latent_harness_verdict_counts": dict(collections.Counter(x["harness_verdict"] for x in leaks if not x["active_selected_by_model_top1_or_sc"])),
        "category_counts": dict(cats),
        "active_leak_ids": [x["leak_id"] for x in active],
        "note": "Harness pre-review only; author/human verdicts and timings are blank and not yet completed.",
        "classification_rule": "clear_under_* means the candidate conflicts with the ordinary explicit spec/tests; ambiguous_spec_or_label means the prompt itself does not determine the hidden convention and requires author/human adjudication.",
    }
    (HERE / "badcase_taxonomy.json").write_text(json.dumps(taxonomy, ensure_ascii=False, indent=2), encoding="utf-8")

    # Author dossier: deliberately does NOT show the harness verdict/category or source/model identity in the leak sections.
    lines = [
        "# 作者单人审计 · 证据工作簿（[作者待填写]）",
        "",
        "**这不是人工审计已完成记录。** 本文件只准备证据与空白判断位；所有 `author_*` 字段仍为空。作者应独立先判断，再与 `gate_leak_taxonomy` 预审结果对照。**不要在看本文件前打开 `gate_leak_taxonomy.json` / `gate_leak_evidence.json`。**",
        "",
        "填写文件：`author_audit_form.csv`。每项记录判断、耗时（秒）、是否接受/纠正、分歧理由。作者可只看本节，不需要外部被审者身份。",
        "",
        "## A. 门漏网候选（19 个候选级条目）",
        "",
    ]
    for x in leaks:
        lines += [
            f"### {x['leak_id']} · {x['task_key']} · {x['fn_name']}",
            "",
            f"**Spec:** `{x['spec'].strip()}`" if "\n" not in x["spec"].strip() else "**Spec:**\n\n```text\n" + x["spec"].strip() + "\n```",
            "",
            "**被审计候选（官方完整测试判错；visible 全过）：**",
            "```python\n" + x["wrong_code"].rstrip() + "\n```",
            "",
            "**visible 测试（该候选全部通过）：**",
            "\n".join("- `" + t.replace("`", "\\`") + "`" for t in x["visible_tests"]),
            "",
            "**触发的 hidden/完整测试失败：**",
            "\n".join("- `" + y["test"].replace("`", "\\`") + "`" for y in x["failing_hidden"]),
            "",
            "**参考 canonical（官方 closest_gt）：**",
            "```python\n" + x["canonical_code"].rstrip() + "\n```",
            "",
            "**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]",
            "",
        ]
    lines += ["", "## B. I1 复核队列样本（12 个，模型/种子盲化）", "", "以下为 gate 送审的真实记录，但隐藏模型身份、seed、来源与官方标签；请根据 spec、候选代码和 visible 失败判断。所有选项代码一并给出。", ""]
    for r in out_items:
        lines += [
            f"### {r['item_id']} · {r['task_key']}",
            "",
            "**Spec:** " + ("```text\n" + r["spec"].strip() + "\n```" if "\n" in r["spec"].strip() else "`" + r["spec"].strip().replace("`", "\\`") + "`"),
            "",
            "**visible 测试：**",
            "\n".join("- `" + t.replace("`", "\\`") + "`" for t in r["visible_tests"]),
            "",
            "**visible 失败（gate 拒收原因）：**",
            "\n".join("- `" + z["test"].replace("`", "\\`") + "`" for z in r["failing_visible"]),
            "",
            "**该次运行中模型选择/送审的 top-1 候选：**",
            "```python\n" + r["top1_code"].rstrip() + "\n```",
            "",
            "**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**",
        ]
        for opt in r["all_options"]:
            lines += ["", f"*Option {opt['option_index']}*", "```python", opt["code"].rstrip(), "```"]
        lines += ["", "**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]", ""]
    (HERE / "author_audit_dossier.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Blank form.
    with (HERE / "author_audit_form.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "kind", "author_verdict_or_decision", "author_spec_fairness_visible_hidden", "author_accept_or_correct", "elapsed_seconds", "notes_or_disagreement_reason"])
        for x in leaks:
            w.writerow([x["leak_id"], "gate_leak", "", "", "", "", ""])
        for r in out_items:
            w.writerow([r["item_id"], "review_queue", "", "", "", "", ""])

    # Key mapping (includes source/model/seed and official label; author should open after judging).
    key = {
        "note": "Open after author completes the blind first pass. This file contains harness verdicts and unblinded metadata.",
        "leak_items": {x["leak_id"]: {"task_key": x["task_key"], "option_index": x["option_index"], "source_model": x["source_model"],
                                       "harness_verdict": x["harness_verdict"], "category": x["category"], "active": x["active_selected_by_model_top1_or_sc"]} for x in leaks},
        "review_items": {r["item_id"]: {"task_key": r["task_key"], "model": r["model"], "run_seed": r["run_seed"],
                                        "top1_candidate_index": r["top1_candidate"], "top1_source_model": r["top1_source_model"],
                                        "p_top1": r["p_top1"], "top1_correct_official": r["top1_correct"],
                                        "option_order": r["option_order"]} for r in out_items},
    }
    (HERE / "author_audit_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(taxonomy, ensure_ascii=False, indent=2))
    print("wrote evidence, dossier, blank form, key and taxonomy")
    print("review sample:", [(r["item_id"], r["task_key"], r["model"], r["run_seed"]) for r in out_items])


if __name__ == "__main__":
    main()
