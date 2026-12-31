# -*- coding: utf-8 -*-
"""Author-side, evidence-linked task/candidate classification for zero-pass tasks.

All task-level labels are "spec_or_test_ambiguity": this audit can show that a
hidden test requires behavior not fixed by the frozen spec, or conflicts with
it, but cannot prove whether the original spec author or test author was at
fault. Additional candidate-specific failures are retained as evidence but are
not exhaustively semantically adjudicated here.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "results" / "failure_evidence.jsonl"
OUT_TASK = HERE / "results" / "task_audit.csv"
OUT_CAND = HERE / "results" / "candidate_audit.csv"
OUT_SUMMARY = HERE / "results" / "audit_summary.json"


ASSESSMENTS = {
    "ClassEval_0": {
        "subtype": "direct_spec_test_conflict",
        "finding": "filter 文档声明返回 bool，但隐藏 test_filter_7 对低权限/非白名单路径断言 None；白名单/JWT/权限规则本身未在冻结题面中定义。",
        "spec_evidence": "filter 的 :return 为 bool，True 表示允许、False 表示拒绝；仅给出 /login 允许示例，未定义 level、JWT 有效性或拒绝时返回 None。",
        "test_evidence": "test_filter_7: user level=1、path=/abc，assertIsNone(result)。",
        "official_behavior": "官方解在 path 不在 /api、/login 前缀且 level 不大于 2 时既不返回 True 也不显式返回 False，测试接受 None。",
        "confidence": "high",
    },
    "ClassEval_4": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试在课程分数中放入 None；题面没有定义 None 分数应忽略、报错还是按 0 处理。",
        "spec_evidence": "add_course_score 的 score 参数声明为 int；get_course_average 只说有分数时返回平均分，否则 None，未定义 None 分数。",
        "test_evidence": "test_get_course_average_2: Charlie 的 Physics 分数为 None，期望 Physics 平均分为 85。",
        "official_behavior": "官方解累加时跳过 None，但分母也不计该学生。",
        "confidence": "high",
    },
    "ClassEval_12": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试把牌面 B、C 作为输入，但题面牌堆/点数规则只定义了 A、数字 2–10、J、Q、K。",
        "spec_evidence": "create_deck 说明牌面为 A、2–10、J、Q、K；calculate_hand_value 只解释数字牌、J/Q/K、A 的点数。",
        "test_evidence": "test_calculate_hand_value_6: 手牌 ['JS','QS','BS','CS']，期望 20；B、C 不在牌面定义中。",
        "official_behavior": "官方解把不认识的牌面直接忽略，因此得到 20。",
        "confidence": "high",
    },
    "ClassEval_18": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试以整数 1234 调用 _convert_key 并要求原样返回；题面把 key 定义为 str。",
        "spec_evidence": "_convert_key 与 _to_camel_case 的参数均写为 :param key:str，例示 camel case 转换。",
        "test_evidence": "test_convert_key_6: _convert_key(1234) == 1234。",
        "official_behavior": "官方解仅对 str 转 camel case，非 str 原样返回。",
        "confidence": "high",
    },
    "ClassEval_23": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试要求 count_all(65) 返回 False；题面只规定超过 2^63-1 时返回 float('inf')，没有 n>63 返回 False。",
        "spec_evidence": "count_all 的 :return: 写为「超过 2^63-1 时返回 float('inf')」；示例 count_all(4)=15。",
        "test_evidence": "test_count_all_3: count_all(65) == False。",
        "official_behavior": "官方解对 n<0 或 n>63 返回 False，在 n=63 返回 inf。",
        "confidence": "high",
    },
    "ClassEval_36": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试在 addr 为空字符串时调用 clear_inbox 并要求不删除任何邮件；题面没有定义空地址的 no-op 行为。",
        "spec_evidence": "clear_inbox 只说删除最旧邮件直到可容纳给定 size；addr 仅在 __init__ 和 send_to 示例中出现，无空地址规则。",
        "test_evidence": "test_clear_inbox_2: receiver=EmailClient('',50)，clear_inbox(30) 后期望 inbox 保持 10/20/15。",
        "official_behavior": "官方解在 len(self.addr)==0 时立即 return，不清理。",
        "confidence": "high",
    },
    "ClassEval_38": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试要求 process_excel_data 追加一列大写值，并对越界 N 返回单独的 0；题面说要修改指定列为大写，返回类型写为 (int, str)。",
        "spec_evidence": "process_excel_data 描述为「Change the specified column ... to uppercase」，:return 为 (int, str)；未写追加新列。",
        "test_evidence": "test_process_excel_data_2..6 期望每行追加一列大写值，test_process_excel_data_6 期望越界 N 返回 0。",
        "official_behavior": "官方解追加一列大写值；N 越界时返回整数 0。",
        "confidence": "high",
    },
    "ClassEval_39": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试要求 transform 把负号改成 ~，并规定 '~(1+1)' → '0-(1+1)'；题面只给出 '2 + 3*4' → '2+3*4'，未定义这些记号。",
        "spec_evidence": "transform 只说明把中缀表达式转成适合后续转换的格式，唯一示例去掉空格；未定义 ~ 或负号规则。",
        "test_evidence": "test_transform_5 期望 '-2 + (-3) * 4' → '~2+(~3)*4'；test_transform_6 期望 '~(1 + 1)' → '0-(1+1)'。",
        "official_behavior": "官方解将前缀/括号后的一元负号替换为 ~，并把行首 '~(' 改写为 '0-('。",
        "confidence": "high",
    },
    "ClassEval_49": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试直接调用 jobMarketplace.matches_requirements，但该方法只出现在 get_job_applicants 的文字说明中，骨架没有定义其签名或契约。",
        "spec_evidence": "骨架公开的方法为 post_job、remove_job、submit_resume、withdraw_resume、search_jobs、get_job_applicants；get_job_applicants 文档提到调用 matches_requirements，但无该方法定义。",
        "test_evidence": "test_main 和 test_matches_requirements* 直接调用 JobMarketplace.matches_requirements(...)。",
        "official_behavior": "官方解额外定义了 @staticmethod matches_requirements(resume, requirements)。",
        "confidence": "high",
    },
    "ClassEval_56": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试把预测标签设为 2；题面按 true/false positives 说明二分类，只示例 0/1，没有定义多类或非二值标签。",
        "spec_evidence": "update/precision/recall/f1/accuracy 的示例都只使用 0 和 1；未规定标签 2 的处理。",
        "test_evidence": "test_accuracy_2: predicted=[1,1,2,0], true=[1,0,0,1]，期望 1/3。",
        "official_behavior": "官方解 update 只识别 1/0 与 1/0 的组合，标签 2 被忽略，总分母减少。",
        "confidence": "high",
    },
    "ClassEval_57": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试规定 mrr([]) 返回 (0.0,[0.0])；题面没有定义空输入。",
        "spec_evidence": "mrr 只描述 tuple/list 及非空示例；未规定空列表的返回。",
        "test_evidence": "test_mrr_7: res1,res2=mrr([]); res1==0.0 且 res2==[0.0]。",
        "official_behavior": "官方解在 len(data)==0 时返回 (0.0,[0.0])。",
        "confidence": "high",
    },
    "ClassEval_61": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试要求 set_volume 对有效值返回 None，并把不在 playlist 里的 current_song 当作仍可 play；题面分别说设置成功返回 True、play 返回当前歌曲或 False。",
        "spec_evidence": "set_volume: True if volume was set, False if invalid；play: 返回当前歌曲，或者没有当前歌曲时 False。",
        "test_evidence": "test_set_volume2/3 对 100/0 断言返回 None；test_play_4 把 current_song 设为不在 playlist 的 song3，仍断言 play()=='song1'。",
        "official_behavior": "官方解有效 set_volume 无返回值；play 在 playlist 非空且 current_song 为真时返回 playlist[0]。",
        "confidence": "high",
    },
    "ClassEval_62": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试的 stop_word_list 包含 'is'，却期望 'is' 保留在结果里；题面说删除所有停用词。",
        "spec_evidence": "remove_stop_words 描述为 Remove all the stop words from the list of strings。",
        "test_evidence": "test_remove_stop_words_5: stop list 含 This、is；期望 [['is','test'],...]，即 'is' 未删除。",
        "official_behavior": "官方解在迭代 string_split 时原地 list.remove，导致部分停用词被跳过，因此碰巧通过。",
        "confidence": "high",
    },
    "ClassEval_65": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试要求 1.23 输出 'ONE AND CENTS TWENTY THREE ONLY'；题面没有定义小数部分、cents 连接词或两位格式。",
        "spec_evidence": "format/format_string 只说明处理整数和小数部分、使用适当连接词/单位；示例只给整数 123456。",
        "test_evidence": "test_format_4/format_string_4: 1.23 / '1.23' → 'ONE AND CENTS TWENTY THREE ONLY'。",
        "official_behavior": "官方解用两位字符串转 trans_two，输出 'AND CENTS ... ONLY'。",
        "confidence": "high",
    },
    "ClassEval_66": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试要求非法实体 '&#X'、'&#c1d;...' 的 replace 返回空字符串；题面只定义正常数字实体替换，未定义非法输入的错误处理。",
        "spec_evidence": "replace 仅说把 numeric character references 替换为 Unicode 字符，未规定 malformed entity 处理或截断语义。",
        "test_evidence": "test_replace_10: replace('&#X') == ''；test_replace_11: replace('&#c1d;&#66;&#67;') == ''；test_replace_9 有效输入期望 'CCC'。",
        "official_behavior": "官方解遇到非法实体提前返回已累积结果；对这两个输入累积结果为空。",
        "confidence": "high",
    },
    "ClassEval_67": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试在空菜单上调用 add_dish({}) 并断言 True；空 dict 没有题面要求的 dish、count、price，题面还要求只添加 count 合法的菜。另有 checkout 后 selected_dishes 为空的断言，题面没有明确要求清空。",
        "spec_evidence": "add_dish: dish 是 {'dish','count','price'} 的 dict，检查 count 有效才加入并返回 True，否则 False；checkout 仅规定空 selected_dishes 返回 False，否则返回 total，未写清空行为。",
        "test_evidence": "test_add_dish_6: self.order.menu=[]; add_dish({}) 后 assertTrue；test_checkout_3/4 另断言 checkout 后 selected_dishes 为 []。",
        "official_behavior": "官方解在 menu 为空时直接 append 空 dict 并返回 True；checkout 计算后清空 selected_dishes。",
        "confidence": "high",
    },
    "ClassEval_74": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试要求 recv 对非 dict 或缺 addr 的输入返回 -1；题面说成功返回内容，否则返回 False。",
        "spec_evidence": "recv: info 为含 addr/content 的 dict，成功返回内容，否则返回 False；未定义 -1。",
        "test_evidence": "test_recv_3: recv([88]) 期望 -1；test_recv_5: recv({'content':'abc'}) 期望 -1。",
        "official_behavior": "官方解对 info 非 dict、缺 addr 或缺 content 返回 -1。",
        "confidence": "high",
    },
    "ClassEval_75": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试对同一 item 连续 add_item 两次，断言第二次覆盖而不是累加；题面没有定义重复 item 的语义。",
        "spec_evidence": "add_item 说 Add item information to items，示例只对 apple 调用一次；未规定同名 item 是覆盖、累加还是报错。",
        "test_evidence": "test_add_item_6: 两次 add_item('apple',1,5) 后期望 quantity=5。",
        "official_behavior": "官方解不区分新 item/已有 item，均直接覆盖为传入 price、quantity。",
        "confidence": "high",
    },
    "ClassEval_81": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试要求常量序列的 correlation 返回 None、常量/单元素序列的 z_score 返回 None；题面未定义零方差、空/单元素输入或 correlation_matrix 的输出形状。",
        "spec_evidence": "各方法只给正常样本示例，没有规定零方差/单元素处理，也没有规定 correlation_matrix 输入是观察×变量还是变量×观察。",
        "test_evidence": "test_correlation_4/5 期望 None；test_z_score_2/3 期望 None；test_correlation_matrix_2/4/5 期望 3×3 输出。",
        "official_behavior": "官方解对零分母、标准差 None/0 返回 None；correlation_matrix 按列构造 p×p 输出。",
        "confidence": "high",
    },
    "ClassEval_82": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试对同名 stock 调用 add_stock 两次，期望合并数量；题面只说明加入股票，未规定同名股票合并。",
        "spec_evidence": "add_stock 描述为 Add a stock；示例只有单个 AAPL；未定义同名已存在时行为。",
        "test_evidence": "test_add_stock_2: 两次添加 AAPL quantity=10 后期望 quantity=20；test_add_stock_4 同样。",
        "official_behavior": "官方解查到同名 stock 时累加 quantity。",
        "confidence": "high",
    },
    "ClassEval_85": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试在 current==target=25、mode='cool' 时断言 auto_check_conflict 返回 False；题面说无冲突返回 True，且 auto_set_mode 在相等时设 cool。",
        "spec_evidence": "auto_set_mode: current 低于 target 设 heat，否则设 cool；auto_check_conflict: 无冲突返回 True，有冲突自动调整并返回 False。",
        "test_evidence": "test_auto_check_conflict_5: Thermostat(25,25,'cool')，期望返回 False 且 mode 保持 cool。",
        "official_behavior": "官方解在 current 不大于 target 的 else 分支里若 mode 已是 cool 就调用 auto_set_mode（仍为 cool）并返回 False。",
        "confidence": "high",
    },
    "ClassEval_88": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试要求 tan(90) 返回 False，而题面把 tan 的返回类型写为 float；同时 test_tri 用精确相等比较近似 Taylor 级数结果。",
        "spec_evidence": "sin/cos/tan 返回 float，示例 cos(60)=0.5、tan(45)=1.0；未定义 tan(90) 或应返回 False。",
        "test_evidence": "test_tricalculator: assertEqual(tan(90), False)，并 assertEqual(cos(60), 0.5)。",
        "official_behavior": "官方解在 cos==0 时 tan 返回 False；cos/taylor 先 round 再返回。",
        "confidence": "high",
    },
    "ClassEval_89": {
        "subtype": "direct_spec_test_conflict",
        "finding": "隐藏测试调用 answer('pass') 并要求返回长度为 4 的牌列表；题面说 answer 返回 bool，没有 'pass' 特殊值。",
        "spec_evidence": "answer(expression) 的 :return: bool, True if expression evaluates to 24, False otherwise；没有 'pass' 的说明。",
        "test_evidence": "test_answer_1: cards=answer('pass'); self.assertEqual(len(cards),4)。",
        "official_behavior": "官方解在 expression=='pass' 时返回 get_my_cards() 的四个随机数。",
        "confidence": "high",
    },
    "ClassEval_90": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试要求非法 URL 'abcdefg' 的 scheme/host/path 返回 None，无 query 时 get_query_params 返回 None；题面只说成功时的返回值。",
        "spec_evidence": "每个 getter 只给正常 URL 示例；没有定义解析失败、无 query/no fragment 时的返回值。",
        "test_evidence": "test_get_host_6/test_get_path_6/test_get_scheme_6 对 'abcdefg' 断言 None；test_get_query_params_3 对无 query URL 断言 None。",
        "official_behavior": "官方解在缺少 '://'、'?' 等分隔符时返回 None。",
        "confidence": "high",
    },
    "ClassEval_92": {
        "subtype": "direct_spec_test_conflict",
        "finding": "题面说 search_user_by_username 返回 list of tuples，但隐藏测试期望单个 tuple（找到）或 None（未找到）。",
        "spec_evidence": "search_user_by_username 的 :return: list of tuples, the rows from users table；示例只检查 len(result)=1。",
        "test_evidence": "test_insert_user_1 等期望 user[0]=='user1'、user[1]=='pass1'；删除后 test_delete_user_by_username_1 期望 assertIsNone(user)。",
        "official_behavior": "官方解使用 cursor.fetchone()，返回单 tuple 或 None。",
        "confidence": "high",
    },
    "ClassEval_96": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试查询不在 weather_list 中的城市并要求返回 False；题面把 query 返回值写为 (temperature, weather) tuple，未定义城市不存在时的行为。",
        "spec_evidence": "query: :return: the temperature and weather of the city, tuple；示例只给存在的 New York，没有缺失城市规则。",
        "test_evidence": "test_query_2: WeatherSystem('Shanghai').query(weather_list 只含 New York/Beijing) == False。",
        "official_behavior": "官方解在 self.city 不在 weather_list 时返回 False。",
        "confidence": "high",
    },
    "ClassEval_97": {
        "subtype": "underspecified_hidden_requirement",
        "finding": "隐藏测试把含 ordinal 词的英文数字串判为有效；题面的 is_valid_input('thirty-two') 示例却写 False，且只给出 ordinal_words/ordinal_endings 字段，没有说明其合法性规则。",
        "spec_evidence": "__init__ 定义了 ordinal_words/ordinal_endings；is_valid_input 文档示例却写 is_valid_input('thirty-two')→False，未说明哪些连字符/序数形式有效。",
        "test_evidence": "test_is_valid_input3: is_valid_input('twenty-fifth thousand three hundred and forty-second') 期望 True。",
        "official_behavior": "官方解支持序数词和连字符归一化并返回 True。",
        "confidence": "medium",
    },
}

CONFLICT = {
    "ClassEval_0", "ClassEval_23", "ClassEval_38", "ClassEval_61", "ClassEval_62",
    "ClassEval_67", "ClassEval_74", "ClassEval_85", "ClassEval_88", "ClassEval_89",
    "ClassEval_92",
}


def method_keys(headers: list[str]) -> set[tuple[str, str]]:
    out = set()
    for h in headers:
        dotted = h.split("(", 1)[1].rsplit(")", 1)[0]
        parts = dotted.split(".")
        out.add((parts[-2], parts[-1]))
    return out


def main() -> None:
    rows = [json.loads(x) for x in EVIDENCE.read_text(encoding="utf-8").splitlines() if x.strip()]
    tasks = sorted({r["task_id"] for r in rows})
    if set(tasks) != set(ASSESSMENTS) or len(ASSESSMENTS) != 27:
        raise SystemExit("assessment map does not cover exactly the 27 zero-pass tasks")
    actual_conflicts = {tid for tid, x in ASSESSMENTS.items() if x["subtype"] == "direct_spec_test_conflict"}
    if actual_conflicts != CONFLICT:
        raise SystemExit("subtype map and CONFLICT set disagree")
    task_audit = []
    cand_audit = []
    for tid in tasks:
        rs = [r for r in rows if r["task_id"] == tid]
        strong = [r for r in rs if r["generator_model"] in ("qwen4-max", "kimi-k3.1-pro")]
        common = set.intersection(*(
            method_keys(r["sides"]["private"]["failure_headers"]) for r in strong
        ))
        if not common:
            raise SystemExit(f"no shared strong-model failure for {tid}")
        assessment = dict(ASSESSMENTS[tid])
        assessment["protocol_category"] = "spec_or_test_ambiguity"
        assessment["task_id"] = tid
        assessment["class_name"] = rs[0]["class_name"]
        assessment["n_candidates"] = len(rs)
        assessment["n_candidates_sharing_common_hidden_failure"] = sum(
            bool(method_keys(r["sides"]["private"]["failure_headers"]) & common) for r in rs
        )
        assessment["all_candidates_share_common_hidden_failure"] = (
            assessment["n_candidates_sharing_common_hidden_failure"] == len(rs)
        )
        assessment["common_private_failing_tests"] = " | ".join(f"{c}.{m}" for c, m in sorted(common))
        assessment["n_common_private_failing_tests"] = len(common)
        task_audit.append(assessment)
        for r in rs:
            headers = r["sides"]["private"]["failure_headers"]
            keys = method_keys(headers)
            shares = bool(keys & common)
            extra = sorted(keys - common)
            result_obj = r["sides"]["private"].get("result")
            import_failure = result_obj is None
            if import_failure:
                semantic = "candidate_defect"
                semantic_reason = "候选在导入/执行阶段失败，没有 unittest 结果标记；按冻结主评估口径为 fail。"
            elif shares:
                semantic = "spec_or_test_ambiguity"
                semantic_reason = "与共享阻塞相同的隐藏测试失败；额外失败未逐项做语义归因。"
            else:
                semantic = "inconclusive"
                semantic_reason = "未共享两强模型的共同隐藏失败；存在其他候选失败，本次未逐项完成语义归因。"
            cand_audit.append({
                "task_id": tid,
                "task_index": r["task_index"],
                "class_name": r["class_name"],
                "candidate_index": r["candidate_index"],
                "generator_model": r["generator_model"],
                "public_status": r["sides"]["public"]["status"],
                "private_status": r["sides"]["private"]["status"],
                "private_tests_run": result_obj.get("tests_run") if result_obj else None,
                "private_failed_test_count": len(headers),
                "shares_common_hidden_failure": shares,
                "n_additional_private_failures_not_adjudicated": len(extra),
                "candidate_semantic_class": semantic,
                "semantic_reason": semantic_reason,
                "all_private_failure_headers": " | ".join(headers),
                "raw_private_evidence": r["sides"]["private"]["raw_path"],
            })
    with OUT_TASK.open("w", newline="", encoding="utf-8") as f:
        fields = [
            "task_id", "class_name", "protocol_category", "subtype", "confidence",
            "finding", "spec_evidence", "test_evidence", "official_behavior",
            "n_candidates", "n_candidates_sharing_common_hidden_failure",
            "all_candidates_share_common_hidden_failure",
            "n_common_private_failing_tests", "common_private_failing_tests",
        ]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(task_audit)
    with OUT_CAND.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cand_audit[0].keys()))
        w.writeheader()
        w.writerows(cand_audit)
    summary = {
        "experiment": "classeval_zero_pass_audit_20261231",
        "status": "AUTHOR_SIDE_EVIDENCE_AUDIT_COMPLETE",
        "n_tasks": len(task_audit),
        "n_candidates": len(cand_audit),
        "task_protocol_category_counts": dict(Counter(t["protocol_category"] for t in task_audit)),
        "task_subtype_counts": dict(Counter(t["subtype"] for t in task_audit)),
        "candidate_semantic_class_counts": dict(Counter(c["candidate_semantic_class"] for c in cand_audit)),
        "n_tasks_all_candidates_share_common": sum(t["all_candidates_share_common_hidden_failure"] for t in task_audit),
        "n_tasks_only_strong_share_common": sum(
            not t["all_candidates_share_common_hidden_failure"] for t in task_audit
        ),
        "n_candidates_sharing_common": sum(c["shares_common_hidden_failure"] for c in cand_audit),
        "boundaries": [
            "Author-side and post hoc; not independent replication and not human review.",
            "Task-level semantic verdicts concern the shared hidden failure that blocks Qwen and Kimi; additional candidate failures are extracted but not individually adjudicated.",
            "Default broad category is spec_or_test_ambiguity; the audit does not prove whether spec or test was intended to be authoritative.",
            "No primary labels or frozen experiment files were modified; no API calls.",
        ],
    }
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
