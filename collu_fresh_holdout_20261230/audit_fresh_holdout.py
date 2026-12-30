# -*- coding: utf-8 -*-
"""Post hoc audit for the fresh shard-4 holdout.

This script does not change any preregistered endpoint, label, or frozen file.
It reads the frozen data, selector records, test labels, and first-failure
diagnostics, then writes:

  results/zero_pass_audit.csv
  results/zero_pass_audit_summary.json

The 36 zero-pass primary attributions are based on static specification/code/test
review plus the recorded first failing exception. They are not human blind
review and not a semantic ground-truth adjudication.
"""
from __future__ import annotations

import collections
import csv
import hashlib
import json
import statistics
from pathlib import Path


BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "collu_fresh_holdout_120.json"
RESULTS = BASE / "results"
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
PRIMARY_LABELS = [
    "题面/测试有毛病",
    "hidden测试过严",
    "候选生成全错",
    "模型选择器全错",
]
PREREG_COMMIT = "bb3971cef3c339ccadd5dd8f23058bc6257ed085"
PREREG_COMMIT_TIME_UTC = "2026-12-30T11:06:41Z"
MANIFEST_CREATED_AT_BEIJING = "2026-12-30T19:06:12+08:00"


# Per-task primary attribution. "primary" uses the four requested categories.
# "subtype" records the first blocking mechanism, not every secondary defect.
CLASSIFICATION = {
    # ---- signature / calling convention (16) ----
    "mbpp/57": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 find_Max_Num(arr, n)，题面和全部候选只定义 1 个参数；首个异常为 TypeError: takes 1 positional argument but 2 were given。",
    },
    "mbpp/70": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 get_equal(tuples, n)，候选只接受 1 个参数，题面未给 n；异常为 TypeError。测试另要求字符串 'All tuples ...'，题面未定义返回格式。",
    },
    "mbpp/119": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 search(arr, n)，候选只接受 arr；题面未给 n；首个异常为 TypeError。",
    },
    "mbpp/125": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 find_length(string, n)，候选只接受 string；题面未给 n；首个异常为 TypeError。",
    },
    "mbpp/245": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 max_sum(arr, n)，候选只接受 arr；题面未给 n；首个异常为 TypeError。",
    },
    "mbpp/468": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 max_product(arr, n)，候选只接受 arr；题面未给 n；首个异常为 TypeError。",
    },
    "mbpp/471": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 find_remainder(arr, x, n) 共 3 个参数，候选只接受 2 个；题面未定义额外参数；首个异常为 TypeError。",
    },
    "mbpp/576": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 is_Sub_Array(A, B, n, m) 共 4 个参数，候选只接受 2 个；题面未给 n、m；首个异常为 TypeError。",
    },
    "mbpp/597": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 find_kth(arr1, arr2, n, m, k) 共 5 个参数，候选只接受 3 个；题面未给 n、m；首个异常为 TypeError。",
    },
    "mbpp/620": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 largest_subset(arr, n)，候选只接受 arr；题面未给 n；首个异常为 TypeError。",
    },
    "mbpp/721": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 maxAverageOfPath(matrix, n)，候选只接受 matrix；题面未给 n；首个异常为 TypeError。",
    },
    "mbpp/734": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 sum_Of_Subarray_Prod(arr, n)，候选只接受 arr；题面未给 n；首个异常为 TypeError。",
    },
    "mbpp/743": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 rotate_right(arr, n, k) 共 3 个参数，候选只接受 2 个；题面未给长度参数；首个异常为 TypeError。",
    },
    "mbpp/751": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 check_min_heap(arr, 0) 共 2 个参数，候选只接受 arr；题面未给第二个下标参数；首个异常为 TypeError。",
    },
    "mbpp/760": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 unique_Element(arr, n)，候选只接受 arr；题面未给 n；首个异常为 TypeError。测试还要求 'YES'/'NO'，题面未定义返回格式。",
    },
    "mbpp/793": {
        "primary": "题面/测试有毛病",
        "subtype": "参数签名/调用约定",
        "evidence": "测试调用 last(arr, x, n) 共 3 个参数，候选只接受 2 个；题面未给数组长度；首个异常为 TypeError。",
    },
    # ---- function name / interface name (9) ----
    "mbpp/160": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "题面函数名 find_solution，测试调用 solution(...)；候选都定义 find_solution，首个异常为 NameError。测试还期望特定 tuple/字符串格式，题面未定义。",
        "secondary": "canonical 返回 (x, y)，llama3_8b 返回带格式的 tuple；测试期望 ('x = ', x, ', y = ', y) 或 'No solution'，返回格式也未约定。",
    },
    "mbpp/167": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "候选函数名 next_power_of_2，测试调用 next_Power_Of_2；首个异常为 NameError。",
    },
    "mbpp/633": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "题面说两两 XOR，函数名为 pair_xor_Sum；测试调用 pair_OR_Sum，首个异常为 NameError。测试期望值 47/12/4 实际都是两两 XOR 和，与题面一致；错的是函数名，不是 OR/XOR 语义。",
        "secondary": "补上函数名别名后，canonical 的全部两两 XOR 可通过测试；llama3_8b 只累加相邻 XOR，仍会失败。",
    },
    "mbpp/763": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "候选函数名 find_min_diff，测试调用 find_Min_Diff；两者都接受 (arr, n)，参数个数一致。首个异常为 NameError，问题在函数名大小写。",
    },
    "mbpp/777": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "候选函数名 find_sum，测试调用 find_Sum 并多传长度参数；首个异常为 NameError；改名后仍有参数个数问题。",
    },
    "mbpp/781": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "候选函数名 count_divisors，测试调用 count_Divisors；首个异常为 NameError。测试另要求 'Even'/'Odd'，而候选返回 bool，题面未定义格式。",
        "secondary": "名称和返回格式双重不符：候选定义 count_divisors 并返回 bool，测试要求 count_Divisors 且返回字符串。",
    },
    "mbpp/782": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "候选函数名 odd_length_sum，测试调用 Odd_Length_Sum；首个异常为 NameError。",
    },
    "mbpp/803": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "候选函数名 is_perfect_square，测试调用 is_Perfect_Square；首个异常为 NameError。",
    },
    "mbpp/804": {
        "primary": "题面/测试有毛病",
        "subtype": "函数名/接口名称",
        "evidence": "候选函数名 is_product_even，测试调用 is_Product_Even 并多传长度参数；首个异常为 NameError；改名后仍有参数个数问题。",
    },
    # ---- return format not specified (8) ----
    "mbpp/16": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求 'Found a match!' / 'Not matched!' 字符串；题面只描述 lowercase+underscore 序列，未定义返回类型。canonical 返回 bool，gpt4o_mini 返回 list。",
        "secondary": "llama3_8b 返回字符串且通过 visible，但 regex r'\\w+_\\w+' 接受大写，hidden 的 \"aab_Abbbc\"/\"Aaab_abbbc\" 失败；修返回格式还不够，regex 也要修。",
    },
    "mbpp/285": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求 'Found a match!' / 'Not matched!' 字符串；题面未定义返回格式；候选返回 bool 或 list。",
        "secondary": "测试输入 \"abbbba\" 在子串匹配语义下可用 \"abbb\"（3 个 b）解释；若按整串匹配则超出题面的 2–3 个 b，题面未说明匹配范围。gpt4o_mini 用整串锚定、llama3_8b 返回 list、canonical 返回 bool。",
    },
    "mbpp/454": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求 'Found a match!' / 'Not matched!' 字符串；候选返回 bool 或 list；题面只说 matches a word containing 'z'，未约定返回类型。",
        "secondary": "canonical 返回 bool，两个模型返回 list；均未按测试返回字符串。",
    },
    "mbpp/643": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求 'Found a match!' / 'Not matched!' 字符串；题面未定义返回格式；候选返回 bool 或 list。",
        "secondary": "canonical 返回 bool，两个模型返回 list；均未按测试返回字符串。",
    },
    "mbpp/737": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求 'Valid' / 'Invalid'；题面只问是否以元音开头，候选返回 re.Match 或 None。",
        "secondary": "canonical/llama3_8b 返回 re.Match/None，不是字符串；题面未约定。",
    },
    "mbpp/757": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求字符串 '2' / '1'；题面要求 count，候选按自然语义返回整数计数；题面未定义返回类型。",
    },
    "mbpp/787": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求 'Found a match!' / 'Not matched!'；题面未定义返回格式；候选返回 bool 或 list。",
    },
    "mbpp/794": {
        "primary": "题面/测试有毛病",
        "subtype": "返回格式未定义",
        "evidence": "测试要求 'Found a match!' / 'Not matched!'；题面未定义返回格式；候选返回 list 或 re.Match。",
    },
    # ---- over-strict hidden tests / undefined edge (3) ----
    "mbpp/137": {
        "primary": "hidden测试过严",
        "subtype": "精度/舍入规则未定义",
        "evidence": "题面只说 zeroes 的 ratio，未定义舍入；hidden 对 2/13 精确断言 0.15（真实 0.153846...）。gpt4o_mini 返回 2/13 仍失败；visible 无零时可通过，不能约束非零比例。",
        "secondary": "llama3_8b 返回数组均值（逻辑错误）；canonical 用 zeros/nonzeros，定义也不自然；但自然定义的 gpt4o_mini 同样被精确 0.15 拒绝。",
    },
    "mbpp/626": {
        "primary": "hidden测试过严",
        "subtype": "未定义负数边界",
        "evidence": "hidden 断言 triangle_area(-1) == -1；题面没有定义负数输入或这个返回值。canonical 对负数返回 None，gpt4o_mini 返回 0.5，llama3_8b 缺 math import。visible 的 triangle_area(0) 无法约束负数边界。",
        "secondary": "canonical 在 r>=0 时返回 r²，gpt4o_mini 用 r²/2（hidden 期望 2²=4，它给 2），llama3_8b 缺 import math；候选实现质量也有问题。",
    },
    "mbpp/742": {
        "primary": "hidden测试过严",
        "subtype": "精确浮点比较（同时影响 visible）",
        "evidence": "测试用精确浮点相等；canonical 用 √3·s²，数学上与期望公式一致，但 10/3/20 三个值均差 1 ULP（如 173.2050807568877 vs 173.20508075688772），visible 已失败。",
        "secondary": "gpt4o_mini 用 √2·s²，llama3_8b 用 √3·s²/12，本身公式错误；但 canonical 证明精确相等也可拒绝正确公式。",
    },
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def success(split_result: dict) -> bool:
    return split_result["status"] == "ok" and all(split_result["results"])


def first_failure(diag_candidate: dict, split: str) -> str:
    failure = diag_candidate.get(f"{split}_first_failure")
    if not failure:
        return ""
    typ = failure.get("type") or ""
    message = failure.get("message") or ""
    return f"{typ}: {message}".strip()


def frac(num: int, den: int):
    return {"num": num, "den": den, "value": (num / den) if den else None}


def pct(num: int, den: int):
    return None if den == 0 else round(100.0 * num / den, 2)


def task_label(tests: dict, task: dict, candidate_index: int, split: str) -> bool:
    return success(tests[f"{task['task_index']}:{candidate_index}"][split])


def main():
    data = load_json(DATA)
    tests = load_json(RESULTS / "test_results.json")["results"]
    diag = load_json(RESULTS / "zero_pass_exception_diagnostics.json")["tasks"]
    summary_metrics = load_json(RESULTS / "summary_metrics.json")
    manifest = load_json(BASE / "preregistration_manifest.json")
    tasks = data["tasks"]
    tasks_by_key = {t["task_key"]: t for t in tasks}
    tasks_by_index = {t["task_index"]: t for t in tasks}

    with (RESULTS / "predictions.csv").open(encoding="utf-8-sig", newline="") as f:
        predictions = list(csv.DictReader(f))
    records = {
        model: load_json(RESULTS / model / "records_all.json")
        for model in MODELS
    }

    def hidden_pass(task: dict, candidate_index: int) -> bool:
        return task_label(tests, task, candidate_index, "hidden")

    def visible_pass(task: dict, candidate_index: int) -> bool:
        return task_label(tests, task, candidate_index, "visible")

    task_hidden_pass_count = {
        t["task_key"]: sum(hidden_pass(t, o["candidate_index"]) for o in t["options"])
        for t in tasks
    }
    zero_tasks = [t for t in tasks if task_hidden_pass_count[t["task_key"]] == 0]
    zero_keys = {t["task_key"] for t in zero_tasks}
    assert len(zero_tasks) == 36
    assert set(CLASSIFICATION) == zero_keys, (
        sorted(set(CLASSIFICATION) - zero_keys),
        sorted(zero_keys - set(CLASSIFICATION)),
    )

    # Candidate-level visible x hidden gate matrix over all 278 candidates.
    matrix = collections.Counter()
    visible_pass_but_hidden_fail_on_zero = 0
    for t in tasks:
        for o in t["options"]:
            v = visible_pass(t, o["candidate_index"])
            h = hidden_pass(t, o["candidate_index"])
            matrix[(v, h)] += 1
            if t["task_key"] in zero_keys and v and not h:
                visible_pass_but_hidden_fail_on_zero += 1
    assert sum(matrix.values()) == 278

    # Per-model attempt-level counts.
    model_audit = {}
    for model in MODELS:
        rows = [r for r in predictions if r["model"] == model]
        assert len(rows) == 360
        accepted = [r for r in rows if r["accepted"] == "True"]
        accepted_correct = [r for r in accepted if r["top1_hidden_pass"] == "True"]
        accepted_wrong = [r for r in accepted if r["top1_hidden_pass"] == "False"]
        reviewed = [r for r in rows if r["accepted"] == "False"]
        false_rejects = [
            r for r in reviewed if r["top1_hidden_pass"] == "True"
        ]
        zero_rows = [r for r in rows if r["task_key"] in zero_keys]
        nonzero_rows = [r for r in rows if r["task_key"] not in zero_keys]
        zero_accepted = [r for r in zero_rows if r["accepted"] == "True"]
        zero_accepted_wrong = [
            r for r in zero_rows
            if r["accepted"] == "True" and r["top1_hidden_pass"] == "False"
        ]
        zero_reviewed = [r for r in zero_rows if r["accepted"] == "False"]

        by_task = collections.defaultdict(list)
        for r in rows:
            by_task[r["task_key"]].append(r)
        ever_correct = 0
        all_three_correct = 0
        for task_rows in by_task.values():
            vals = [
                r["accepted"] == "True" and r["top1_hidden_pass"] == "True"
                for r in task_rows
            ]
            ever_correct += int(any(vals))
            all_three_correct += int(len(vals) == 3 and all(vals))

        zero_by_task = collections.Counter(r["task_key"] for r in zero_accepted_wrong)
        assert len(zero_rows) == 108
        model_audit[model] = {
            "n_attempts": len(rows),
            "accepted": frac(len(accepted), len(rows)),
            "accepted_correct": frac(len(accepted_correct), len(rows)),
            "accepted_wrong": frac(len(accepted_wrong), len(rows)),
            "reviewed_not_auto_accepted": frac(len(reviewed), len(rows)),
            "top1_hidden_pass": frac(
                sum(r["top1_hidden_pass"] == "True" for r in rows), len(rows)
            ),
            "b1_hit": frac(
                sum(r["top1_hidden_pass"] == "True" for r in rows), len(rows)
            ),
            "precision": frac(len(accepted_correct), len(accepted)),
            "coverage_accepted_over_all_attempts": frac(len(accepted), len(rows)),
            "accepted_correct_over_all_attempts": frac(
                len(accepted_correct), len(rows)
            ),
            "accepted_correct_over_120_tasks_ever": frac(ever_correct, 120),
            "accepted_correct_over_120_tasks_all_3_seeds": frac(all_three_correct, 120),
            "zero_pass": {
                "attempts": len(zero_rows),
                "accepted": frac(len(zero_accepted), len(zero_rows)),
                "accepted_correct": frac(0, len(zero_rows)),
                "accepted_wrong": frac(len(zero_accepted_wrong), len(zero_rows)),
                "reviewed": frac(len(zero_reviewed), len(zero_rows)),
                "accepted_wrong_by_task": dict(sorted(zero_by_task.items())),
            },
            "excluding_zero_pass": {
                "attempts": len(nonzero_rows),
                "accepted": frac(
                    sum(r["accepted"] == "True" for r in nonzero_rows),
                    len(nonzero_rows),
                ),
                "accepted_correct": frac(
                    sum(
                        r["accepted"] == "True" and r["top1_hidden_pass"] == "True"
                        for r in nonzero_rows
                    ),
                    len(nonzero_rows),
                ),
            },
            "review_queue": {
                "attempts": len(reviewed),
                "unique_tasks": len({r["task_key"] for r in reviewed}),
            },
            "rollback_exposure": {
                "wrong_accepted_attempts": len(accepted_wrong),
                "unique_tasks": len({r["task_key"] for r in accepted_wrong}),
                "tasks": sorted({r["task_key"] for r in accepted_wrong}),
            },
            "true_solution_false_rejects_top1": {
                "attempts": len(false_rejects),
                "unique_tasks": len({r["task_key"] for r in false_rejects}),
                "tasks": sorted({r["task_key"] for r in false_rejects}),
            },
        }

    # Zero-pass per-task CSV.
    fieldnames = [
        "task_key",
        "task_index",
        "fn_name",
        "dataset",
        "n_options",
        "tests_total",
        "visible_tests",
        "hidden_tests",
        "hidden_pass_candidates",
        "visible_pass_hidden_fail_candidates",
        "canonical_visible_pass",
        "canonical_hidden_pass",
        "canonical_visible_first_failure",
        "canonical_hidden_first_failure",
        "model_output_hidden_pass_count",
        "primary_category",
        "mechanism_subtype",
        "evidence",
        "secondary_candidate_issue",
        "pro_zero_pass_auto_accept",
        "flash_zero_pass_auto_accept",
    ]
    zero_rows_out = []
    pro_zero_accept = collections.Counter()
    flash_zero_accept = collections.Counter()
    for r in predictions:
        if r["task_key"] in zero_keys and r["accepted"] == "True":
            target = pro_zero_accept if r["model"] == "deepseek-v4-pro" else flash_zero_accept
            target[r["task_key"]] += 1

    for t in zero_tasks:
        key = t["task_key"]
        info = CLASSIFICATION[key]
        canon = next(o for o in t["options"] if o["source"] == "canonical")
        diag_cands = diag[key]["candidates"]
        diag_canon = next(
            c for c in diag_cands if c["candidate_index"] == canon["candidate_index"]
        )
        model_output_hidden = sum(
            hidden_pass(t, o["candidate_index"])
            for o in t["options"]
            if o["source"] != "canonical"
        )
        visible_but_hidden_fail = sum(
            visible_pass(t, o["candidate_index"])
            and not hidden_pass(t, o["candidate_index"])
            for o in t["options"]
        )
        zero_rows_out.append(
            {
                "task_key": key,
                "task_index": t["task_index"],
                "fn_name": t["fn_name"],
                "dataset": t["dataset"],
                "n_options": len(t["options"]),
                "tests_total": len(t["visible_tests"]) + len(t["hidden_tests"]),
                "visible_tests": len(t["visible_tests"]),
                "hidden_tests": len(t["hidden_tests"]),
                "hidden_pass_candidates": task_hidden_pass_count[key],
                "visible_pass_hidden_fail_candidates": visible_but_hidden_fail,
                "canonical_visible_pass": visible_pass(t, canon["candidate_index"]),
                "canonical_hidden_pass": hidden_pass(t, canon["candidate_index"]),
                "canonical_visible_first_failure": first_failure(diag_canon, "visible"),
                "canonical_hidden_first_failure": first_failure(diag_canon, "hidden"),
                "model_output_hidden_pass_count": model_output_hidden,
                "primary_category": info["primary"],
                "mechanism_subtype": info["subtype"],
                "evidence": info["evidence"],
                "secondary_candidate_issue": info.get("secondary", ""),
                "pro_zero_pass_auto_accept": pro_zero_accept.get(key, 0),
                "flash_zero_pass_auto_accept": flash_zero_accept.get(key, 0),
            }
        )

    csv_path = RESULTS / "zero_pass_audit.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(zero_rows_out)

    primary_counts = collections.Counter(
        info["primary"] for info in CLASSIFICATION.values()
    )
    subtype_counts = collections.Counter(
        info["subtype"] for info in CLASSIFICATION.values()
    )
    by_primary = {
        label: [
            t["task_key"] for t in zero_tasks
            if CLASSIFICATION[t["task_key"]]["primary"] == label
        ]
        for label in PRIMARY_LABELS
    }

    # Multi-pass (hidden pass count >= 2) audit.
    multi_tasks = [
        t for t in tasks if task_hidden_pass_count[t["task_key"]] >= 2
    ]
    multi_keys = {t["task_key"] for t in multi_tasks}
    assert len(multi_tasks) == 34
    correct_candidates = []
    wrong_candidates = []
    for t in multi_tasks:
        for o in t["options"]:
            item = {
                "task_key": t["task_key"],
                "candidate_index": o["candidate_index"],
                "source": o["source"],
                "source_model": o.get("source_model"),
                "visible_pass": visible_pass(t, o["candidate_index"]),
                "hidden_pass": hidden_pass(t, o["candidate_index"]),
                "n_options": len(t["options"]),
                "hidden_pass_count": task_hidden_pass_count[t["task_key"]],
            }
            (correct_candidates if item["hidden_pass"] else wrong_candidates).append(item)
    correct_false_rejected = [c for c in correct_candidates if not c["visible_pass"]]
    correct_visible = [c for c in correct_candidates if c["visible_pass"]]
    wrong_visible = [c for c in wrong_candidates if c["visible_pass"]]
    task_gate = {}
    for t in multi_tasks:
        labs = [
            (visible_pass(t, o["candidate_index"]), hidden_pass(t, o["candidate_index"]))
            for o in t["options"]
        ]
        corr = [v for v, h in labs if h]
        task_gate[t["task_key"]] = {
            "correct_n": len(corr),
            "correct_visible_n": sum(corr),
            "any_correct_visible": any(corr),
            "all_correct_visible": all(corr),
            "any_correct_rejected": any(not v for v in corr),
            "all_correct_rejected": all(not v for v in corr),
        }
    multi_positive = {
        "any_correct_visible": sum(v["any_correct_visible"] for v in task_gate.values()),
        "all_correct_visible": sum(v["all_correct_visible"] for v in task_gate.values()),
        "any_correct_rejected": sum(v["any_correct_rejected"] for v in task_gate.values()),
        "all_correct_rejected": sum(v["all_correct_rejected"] for v in task_gate.values()),
    }
    multi_top1 = {}
    multi_top1_details = {}
    for model in MODELS:
        rows = [
            r for r in predictions
            if r["model"] == model and r["task_key"] in multi_keys
        ]
        assert len(rows) == 102
        cells = collections.Counter()
        for r in rows:
            cells[(r["accepted"] == "True", r["top1_hidden_pass"] == "True")] += 1
        false_rejects = [r for r in rows if r["accepted"] == "False" and r["top1_hidden_pass"] == "True"]
        multi_top1[model] = {
            "n_attempts": len(rows),
            "visible_hidden_cells": {
                f"visible_{str(v).lower()}_hidden_{str(h).lower()}": n
                for (v, h), n in sorted(cells.items())
            },
            "accepted_correct": frac(cells[(True, True)], len(rows)),
            "accepted_wrong": frac(cells[(True, False)], len(rows)),
            "true_solution_false_reject_not_accepted": frac(
                cells[(False, True)], len(rows)
            ),
            "reviewed_wrong": frac(cells[(False, False)], len(rows)),
            "false_reject_by_task": dict(
                sorted(collections.Counter(r["task_key"] for r in false_rejects).items())
            ),
        }
        details = []
        for r in false_rejects:
            t = tasks_by_key[r["task_key"]]
            o = t["options"][int(r["top1_candidate"])]
            details.append(
                {
                    "task_key": r["task_key"],
                    "seed": int(r["run_seed"]),
                    "candidate_index": int(r["top1_candidate"]),
                    "source": o["source"],
                    "source_model": o.get("source_model"),
                }
            )
        multi_top1_details[model] = details

    # Per-task multi-pass gate table.
    multi_fieldnames = [
        "task_key",
        "task_index",
        "dataset",
        "n_options",
        "hidden_pass_candidates",
        "hidden_fail_candidates",
        "correct_visible_pass",
        "correct_visible_fail",
        "wrong_visible_pass",
        "any_correct_visible",
        "all_correct_visible",
        "any_correct_rejected",
        "all_correct_rejected",
        "pro_accepted_correct",
        "pro_accepted_wrong",
        "pro_false_reject",
        "pro_review_wrong",
        "flash_accepted_correct",
        "flash_accepted_wrong",
        "flash_false_reject",
        "flash_review_wrong",
    ]
    multi_rows_out = []
    for t in multi_tasks:
        key = t["task_key"]
        labs = [
            (visible_pass(t, o["candidate_index"]), hidden_pass(t, o["candidate_index"]))
            for o in t["options"]
        ]
        correct_labs = [v for v, h in labs if h]
        wrong_labs = [v for v, h in labs if not h]
        row = {
            "task_key": key,
            "task_index": t["task_index"],
            "dataset": t["dataset"],
            "n_options": len(t["options"]),
            "hidden_pass_candidates": sum(h for v, h in labs),
            "hidden_fail_candidates": sum(not h for v, h in labs),
            "correct_visible_pass": sum(correct_labs),
            "correct_visible_fail": sum(not v for v in correct_labs),
            "wrong_visible_pass": sum(wrong_labs),
            "any_correct_visible": any(correct_labs),
            "all_correct_visible": all(correct_labs),
            "any_correct_rejected": any(not v for v in correct_labs),
            "all_correct_rejected": all(not v for v in correct_labs),
        }
        for prefix, model in [("pro", "deepseek-v4-pro"), ("flash", "deepseek-flash")]:
            rows = [
                r for r in predictions
                if r["model"] == model and r["task_key"] == key
            ]
            cells = collections.Counter(
                (r["accepted"] == "True", r["top1_hidden_pass"] == "True")
                for r in rows
            )
            row[f"{prefix}_accepted_correct"] = cells[(True, True)]
            row[f"{prefix}_accepted_wrong"] = cells[(True, False)]
            row[f"{prefix}_false_reject"] = cells[(False, True)]
            row[f"{prefix}_review_wrong"] = cells[(False, False)]
        multi_rows_out.append(row)
    multi_csv_path = RESULTS / "multi_pass_gate_audit.csv"
    with multi_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=multi_fieldnames)
        writer.writeheader()
        writer.writerows(multi_rows_out)

    # Human/cost exposure.
    run_meta_costs = {}
    for model in MODELS:
        metas = sorted((RESULTS / model).glob("run_meta_*.json"))
        run_meta_costs[model] = sum(
            float(load_json(p).get("total_cost_cny", 0.0)) for p in metas
        )
    test_info = load_json(RESULTS / "test_results.json")

    # Dataset attribution.
    dataset_audit = {}
    for ds in ["humaneval", "mbpp"]:
        ds_tasks = [t for t in tasks if t["dataset"] == ds]
        tests_per_task = [
            len(t["visible_tests"]) + len(t["hidden_tests"]) for t in ds_tasks
        ]
        spec_chars = [len(t["spec"]) for t in ds_tasks]
        classes = collections.Counter(
            task_hidden_pass_count[t["task_key"]] for t in ds_tasks
        )
        groups = {}
        for group, pred in [
            ("all_candidates", lambda o: True),
            ("canonical", lambda o: o["source"] == "canonical"),
            ("model_outputs", lambda o: o["source"] != "canonical"),
        ]:
            opts = [
                (t, o) for t in ds_tasks for o in t["options"] if pred(o)
            ]
            groups[group] = {
                "candidates": len(opts),
                "visible_pass": sum(
                    visible_pass(t, o["candidate_index"]) for t, o in opts
                ),
                "hidden_pass": sum(
                    hidden_pass(t, o["candidate_index"]) for t, o in opts
                ),
                "full_pass": sum(
                    success(tests[f"{t['task_index']}:{o['candidate_index']}"]["full"])
                    for t, o in opts
                ),
            }
        source_counts = collections.Counter(
            "canonical" if o["source"] == "canonical" else o.get("source_model")
            for t in ds_tasks for o in t["options"]
        )
        source_hidden = {}
        for source in ["gpt4o_mini", "llama3_8b"]:
            opts = [
                (t, o) for t in ds_tasks for o in t["options"]
                if o.get("source_model") == source
            ]
            source_hidden[source] = {
                "n": len(opts),
                "hidden_pass": sum(
                    hidden_pass(t, o["candidate_index"]) for t, o in opts
                ),
                "visible_pass": sum(
                    visible_pass(t, o["candidate_index"]) for t, o in opts
                ),
            }
        dataset_audit[ds] = {
            "n_tasks": len(ds_tasks),
            "n_options_total": sum(len(t["options"]) for t in ds_tasks),
            "candidate_count_distribution": dict(
                sorted(collections.Counter(len(t["options"]) for t in ds_tasks).items())
            ),
            "tests_per_task": {
                "mean": statistics.mean(tests_per_task),
                "median": statistics.median(tests_per_task),
                "distribution": dict(sorted(collections.Counter(tests_per_task).items())),
            },
            "spec_chars": {
                "mean": statistics.mean(spec_chars),
                "median": statistics.median(spec_chars),
            },
            "hidden_task_classes": dict(sorted(classes.items())),
            "canonical_full_pass": groups["canonical"]["full_pass"],
            "candidates": groups,
            "source_counts": dict(source_counts),
            "source_model_pass": source_hidden,
            "zero_pass_tasks": sum(
                task_hidden_pass_count[t["task_key"]] == 0 for t in ds_tasks
            ),
        }
        for model in MODELS:
            bm = summary_metrics["by_model"][model]["primary_hidden"]["by_dataset"][ds]
            dataset_audit[ds].setdefault("models", {})[model] = {
                "n_attempts": bm["n_attempts"],
                "b1_hit": bm["b1_hit"],
                "coverage": bm["i1_coverage"],
                "precision": bm["i1_precision"],
            }

    # Unused / freshness checks.
    old_filename = (
        BASE.parent
        / "benchmark_pilot_collu_api_20261229"
        / "data"
        / "collu_selected_tasks.json"
    )
    new_filename = (
        BASE.parent
        / "benchmark_pilot_collu_api_20261229_stage2"
        / "new_split_20261229"
        / "data"
        / "collu_newsplit_160.json"
    )
    overlap = None
    if old_filename.exists() and new_filename.exists():
        old_keys = {t["task_key"] for t in load_json(old_filename)["tasks"]}
        new_keys = {t["task_key"] for t in load_json(new_filename)["tasks"]}
        overlap = {
            "old_75_overlap": len(set(tasks_by_key) & old_keys),
            "new_160_overlap": len(set(tasks_by_key) & new_keys),
            "old_75_n": len(old_keys),
            "new_160_n": len(new_keys),
        }
    data_hash = sha256(DATA)
    build_audit = load_json(RESULTS / "data_build_audit.json")
    integrity = {
        "data_sha256_computed": data_hash,
        "data_sha256_manifest": manifest["data_sha256"],
        "data_sha256_matches_manifest": data_hash == manifest["data_sha256"],
        "shard_sha256": build_audit["shard_sha256"],
        "shard_file": build_audit["shard_file"],
        "shard_unique_tasks": build_audit["unique_tasks"],
        "old_excluded": build_audit["old_excluded"],
        "new_excluded": build_audit["new_excluded"],
        "after_old_new_exclusion": build_audit["after_old_new_exclusion"],
        "exclusion_reasons_after_old_new": build_audit[
            "exclusion_reasons_after_old_new"
        ],
        "selected_tasks": build_audit["selected_tasks"],
        "tests_executed_during_build": build_audit["tests_executed"],
        "pass_labels_stored_during_build": build_audit["pass_labels_stored"],
        "fresh_overlap": overlap,
        "prereg_commit": PREREG_COMMIT,
        "prereg_commit_time_utc": PREREG_COMMIT_TIME_UTC,
        "manifest_created_at_beijing": MANIFEST_CREATED_AT_BEIJING,
    }

    versions = {}
    for model in MODELS:
        recs = records[model]
        versions[model] = {
            "model_requested": "deepseek-v4-pro" if model == "deepseek-v4-pro" else "deepseek-flash",
            "model_returned": dict(
                collections.Counter(r["api_call"].get("model_returned") for r in recs)
            ),
            "system_fingerprint": dict(
                collections.Counter(
                    r["api_call"].get("system_fingerprint") for r in recs
                )
            ),
            "first_api_started_at": min(
                r["api_call"]["started_at"] for r in recs
            ),
            "last_api_started_at": max(
                r["api_call"]["started_at"] for r in recs
            ),
        }
    integrity["model_versions"] = versions

    # Seed and order diagnostics.
    order_audit = {}
    pro_records = records["deepseek-v4-pro"]
    unique_presentations = {}
    for r in records["deepseek-v4-pro"]:
        unique_presentations.setdefault((r["run_seed"], r["task_index"]), r)
    slot_position_counts = collections.Counter()
    hidden_position_counts = collections.Counter()
    for r in unique_presentations.values():
        n = r["n_options"]
        t = tasks_by_index[r["task_index"]]
        for pos, ci in enumerate(r["option_order"]):
            slot_position_counts[(n, pos)] += 1
            if hidden_pass(t, ci):
                hidden_position_counts[(n, pos)] += 1
    for model in MODELS:
        recs = records[model]
        top1_pos = collections.Counter(
            (r["n_options"], r["top1_presentation_position"]) for r in recs
        )
        b1_pos = collections.Counter()
        for r in recs:
            t = tasks_by_index[r["task_index"]]
            key = (r["n_options"], r["top1_presentation_position"])
            b1_pos[key] += int(hidden_pass(t, r["top1_candidate"]))
        order_audit[model] = {
            "top1_presentation_position_counts": {
                f"n={n},pos={pos}": count
                for (n, pos), count in sorted(top1_pos.items())
            },
            "b1_by_top1_position": {
                f"n={n},pos={pos}": {
                    "num": b1_pos[(n, pos)],
                    "den": count,
                    "value": (b1_pos[(n, pos)] / count) if count else None,
                }
                for (n, pos), count in sorted(top1_pos.items())
            },
        }
    order_audit["candidate_slot_positions_all"] = {
        f"n={n},pos={pos}": count
        for (n, pos), count in sorted(slot_position_counts.items())
    }
    order_audit["hidden_pass_candidate_slot_positions"] = {
        f"n={n},pos={pos}": count
        for (n, pos), count in sorted(hidden_position_counts.items())
    }
    order_audit["balanced"] = False
    order_audit["note"] = (
        "Candidate order is randomized per (seed, task_index), not balanced by design. "
        "Top-1 and hidden-passing positions are imbalanced; task order is fixed "
        "(HumanEval first, then MBPP), and V4-Pro ran before Flash."
    )

    cost_and_human = {
        "api_selection_cost_cny": {
            "deepseek-v4-pro": round(run_meta_costs["deepseek-v4-pro"], 10),
            "deepseek-flash": round(run_meta_costs["deepseek-flash"], 10),
            "total": round(sum(run_meta_costs.values()), 10),
        },
        "price_note": "按 2026-12-29 官方价格表与逐响应 usage；不含 DSH 会话、人工和运维。",
        "test_execution": {
            "work_items": test_info["n_work_items"],
            "all_status_ok": test_info["all_status_ok"],
            "seconds": test_info["seconds"],
        },
        "human_review": {
            "performed": False,
            "measured_cost": None,
            "review_queue_attempts": {
                model: model_audit[model]["review_queue"]["attempts"]
                for model in MODELS
            },
            "review_queue_unique_tasks": {
                model: model_audit[model]["review_queue"]["unique_tasks"]
                for model in MODELS
            },
            "zero_pass_review_attempts": {
                model: model_audit[model]["zero_pass"]["reviewed"]["num"]
                for model in MODELS
            },
            "zero_pass_review_unique_tasks": {
                model: len({
                    r["task_key"] for r in predictions
                    if r["model"] == model
                    and r["task_key"] in zero_keys
                    and r["accepted"] == "False"
                })
                for model in MODELS
            },
        },
        "rollback_exposure": {
            model: model_audit[model]["rollback_exposure"] for model in MODELS
        },
        "regeneration": {
            "performed": False,
            "measured_cost": None,
            "zero_pass_tasks": 36,
            "why_regeneration_alone_is_insufficient": (
                "33/36 zero-pass tasks are first blocked by test/spec calling-convention "
                "or return-format defects; 3/36 by over-strict hidden tests/undefined edges. "
                "No hidden-passing candidate exists under the frozen tests, so regenerating "
                "candidates without repairing tests/specs cannot fix the primary blocker."
            ),
        },
        "cost_formula": (
            "API_selection_cost + c_human_review * review_items + "
            "c_rollback * wrong_auto_accepts + c_regeneration * regenerated_items "
            "+ c_task_repair * repaired_tasks; c_* are unmeasured."
        ),
    }

    summary = {
        "audit": "post hoc static spec/code/test review plus first-failure diagnostics; no human blind review",
        "date": "2026-12-30",
        "source": {
            "data": "data/collu_fresh_holdout_120.json",
            "test_labels": "results/test_results.json",
            "diagnostics": "results/zero_pass_exception_diagnostics.json",
            "zero_pass_case_packet": "results/zero_pass_cases.md",
        },
        "zero_pass": {
            "n_tasks": len(zero_tasks),
            "all_mbpp": all(t["dataset"] == "mbpp" for t in zero_tasks),
            "primary_counts": {
                label: primary_counts.get(label, 0) for label in PRIMARY_LABELS
            },
            "primary_task_keys": by_primary,
            "subtype_counts": dict(subtype_counts),
            "n_options_distribution": dict(
                sorted(collections.Counter(len(t["options"]) for t in zero_tasks).items())
            ),
            "tests_total_distribution": dict(
                sorted(
                    collections.Counter(
                        len(t["visible_tests"]) + len(t["hidden_tests"])
                        for t in zero_tasks
                    ).items()
                )
            ),
            "canonical": {
                "visible_pass_tasks": sum(
                    visible_pass(t, next(o for o in t["options"] if o["source"] == "canonical")["candidate_index"])
                    for t in zero_tasks
                ),
                "hidden_pass_tasks": 0,
                "visible_fail_tasks": sum(
                    not visible_pass(t, next(o for o in t["options"] if o["source"] == "canonical")["candidate_index"])
                    for t in zero_tasks
                ),
                "visible_pass_keys": [
                    t["task_key"] for t in zero_tasks
                    if visible_pass(t, next(o for o in t["options"] if o["source"] == "canonical")["candidate_index"])
                ],
            },
            "visible_pass_but_hidden_fail_candidates": visible_pass_but_hidden_fail_on_zero,
            "auto_accept_wrong": {
                model: model_audit[model]["zero_pass"]["accepted_wrong"]
                for model in MODELS
            },
            "auto_accept_wrong_by_task": {
                "deepseek-v4-pro": model_audit["deepseek-v4-pro"]["zero_pass"]["accepted_wrong_by_task"],
                "deepseek-flash": model_audit["deepseek-flash"]["zero_pass"]["accepted_wrong_by_task"],
            },
        },
        "candidate_gate_matrix_278": {
            "visible_pass_hidden_pass": matrix[(True, True)],
            "visible_pass_hidden_fail": matrix[(True, False)],
            "visible_fail_hidden_pass": matrix[(False, True)],
            "visible_fail_hidden_fail": matrix[(False, False)],
        },
        "coverage_denominator": {
            "primary_definition": "preregistered I1 coverage = accepted / all 360 attempts; accepted means top-1 passes visible, regardless of hidden outcome. Zero-pass tasks remain in the denominator.",
            "models": model_audit,
        },
        "multi_pass": {
            "n_tasks": len(multi_tasks),
            "per_task_csv": "results/multi_pass_gate_audit.csv",
            "task_keys": [t["task_key"] for t in multi_tasks],
            "correct_candidates_hidden_pass": len(correct_candidates),
            "correct_candidates_visible_pass": len(correct_visible),
            "correct_candidates_visible_fail": len(correct_false_rejected),
            "candidate_false_reject_details": correct_false_rejected,
            "wrong_candidates": len(wrong_candidates),
            "wrong_candidates_visible_pass": len(wrong_visible),
            "task_level": multi_positive,
            "task_detail": task_gate,
            "top1_attempt_level": multi_top1,
            "top1_false_reject_details": multi_top1_details,
            "label_level_false_reject_semantic_review": {
                "note": (
                    "Counts above define 'true' strictly as passing frozen hidden tests. "
                    "Those labels are proxy labels, not semantic ground truth. Code review of the "
                    "visible-fail/hidden-pass candidates shows that the gate is not uniformly "
                    "rejecting objectively correct implementations."
                ),
                "multi_pass_cases": [
                    {
                        "task_key": "mbpp/301",
                        "candidate_index": 1,
                        "source": "model_output",
                        "source_model": "llama3_8b",
                        "visible_failure": "ValueError: max() iterable argument is empty",
                        "semantic_assessment": (
                            "The visible test contains a nested empty dict; the candidate crashes "
                            "on it. Hidden tests contain no empty dict, so the candidate is a "
                            "hidden-label pass but not a correct implementation on the visible "
                            "input. Gate rejection is defensible."
                        ),
                    },
                    {
                        "task_key": "mbpp/602",
                        "candidate_index": 0,
                        "source": "canonical",
                        "source_model": None,
                        "visible_failure": "AssertionError: None != 'None'",
                        "semantic_assessment": (
                            "The visible no-repeat test expects the string \"None\"; the candidate "
                            "returns None. The specification does not define this return convention. "
                            "This is a test/spec return-convention issue, not a clear algorithm "
                            "failure."
                        ),
                    },
                ],
                "related_single_pass_case": {
                    "task_key": "mbpp/612",
                    "candidate_index": 1,
                    "source": "canonical",
                    "source_model": None,
                    "visible_failure": "AssertionError on the 3-column visible input",
                    "semantic_assessment": (
                        "The visible list has 3 columns; both hidden lists have 2 columns. The "
                        "candidate returns the first and last rows, which coincides with the "
                        "expected transpose only for 2 columns. Hidden-label pass is a hidden-test "
                        "coverage gap; the candidate is not generally correct and the visible "
                        "rejection is defensible."
                    ),
                },
            },
        },
        "dataset_attribution": dataset_audit,
        "integrity": integrity,
        "seed_and_order": order_audit,
        "cost_and_human_review": cost_and_human,
        "limitations": [
            "Post hoc AI-assisted static review of code/tests plus exception diagnostics; not human blind review, not semantic ground truth.",
            "Candidate-generation-all-wrong = 0 is a task-level primary attribution, not a claim that every candidate is logically correct; secondary candidate bugs are listed where observed.",
            "Visible/hidden labels are frozen official tests; no tests or labels were repaired for this audit.",
            "Order is randomized, not explicitly balanced; task order is fixed (HumanEval then MBPP) and V4-Pro ran before Flash.",
            "Only two DeepSeek API aliases and two candidate source models; no external-model replication in this fresh holdout.",
            "120 tasks are a leftover shard-4 subset, not a random or full Collu-Bench sample; HumanEval 20 vs MBPP 100.",
            "Model API aliases and system fingerprints were constant, but no dated immutable pre-run model snapshot is available.",
            "Old 75/new 160 numbers are not directly comparable; this is not a full Collu-Bench or official score.",
        ],
    }

    summary_path = RESULTS / "zero_pass_audit_summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("wrote", csv_path)
    print("wrote", multi_csv_path)
    print("wrote", summary_path)
    print("zero-pass primary counts:", dict(primary_counts))
    print("zero-pass subtype counts:", dict(subtype_counts))
    print("candidate gate matrix:", dict(matrix))
    print("zero-pass auto-accepts:", {
        m: model_audit[m]["zero_pass"]["accepted_wrong"]["num"] for m in MODELS
    })
    print("multi-pass tasks:", len(multi_tasks))
    print("multi-pass correct candidate false rejects:", correct_false_rejected)
    print("multi-pass task gate:", multi_positive)
    print("multi-pass top1:", multi_top1)


if __name__ == "__main__":
    main()
