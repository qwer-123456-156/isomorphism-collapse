# 门漏网审计报告（harness 证据预审 + 作者空白工作簿）

**状态：** harness 证据预审 DONE；**作者单人审计 = 作者待填写/待口述（未完成）**；**不是真人复核**。**日期：** 2026-12-29。

## 1. 范围与口径

对旧冻结 75 题 API pilot（两模型 × 225 task-runs）中所有**官方完整测试判错、但 visible 门通过**的 top-1 候选做清单与证据审计。审计对象是**候选级漏网**：同一 wrong candidate 可被 Pro/Flash、多个 seed 选中，因此候选数 != 题数。

- 19 个候选级泄漏，覆盖 17 个唯一任务；来自 GPT-4o-mini 12、Llama3-8B 7；HumanEval 9、MBPP 10。
- 其中 10 个候选所在题的 visible 测试只有 1 条断言。
- 6 个候选曾被任一模型的 top-1 **或** SC 选中（active），6 个全为普通规范下明确违背题面；另 13 个为 latent。
- 旧 API 轮 I1 残差误收（Pro 11/225、Flash 3/225）就是 top-1 恰好选中这些泄漏候选的情形，**残差主要来自 visible 覆盖缺口，不是校准/置信度**。

## 2. harness 预审分类（不是作者或真人裁定）

| harness 预审标签 | 候选数 | 含义 |
|---|---:|---|
| `clear_under_ordinary_spec_reading` | 13 | 错解与题面/既有测试的通常明确要求冲突 |
| `clear_under_standard_positive_rotation_reading` | 1 | 仅在“positive rotation”标准理解下判定为明确漏网（`mbpp/9`） |
| `ambiguous_spec_or_label` | 5 | 题面不足以决定隐藏约定，需作者/人工裁定 |

- 14 个 clear（13 + 1）中有 6 个 active；5 个 ambiguous 全是 latent。**5 个 ambiguous：** `mbpp/77|1`、`mbpp/260|2`、`mbpp/592|2`、`mbpp/769|1`、`mbpp/769|2`（“task|wrong_option_index”）。
- **active 6 个（均 clear）：** L01 `humaneval/65`、L02 `humaneval/77`、L03 `humaneval/91`、L06 `humaneval/120`、L11 `mbpp/72`、L19 `mbpp/801`。
- **修复示例：** 旧 API 结果卡曾用 `mbpp/77 is_Diff` GPT-4o-mini 错解 p≈1 当“清晰漏网”的例子；新审计发现该题“even/odd digits”可指数值奇偶或位置奇偶，canonical 约定为 `n%11==0`，属于 ambiguous。**不要再把它当无歧义示例**；建议改用 `humaneval/91 is_bored`（`startswith('I')` 被 visible 的 `Is/It` 边界反例抓住）或 `mbpp/72 dif_Square`（visible 仅 1 条断言，n=10 才抓住）。

类别计数（候选级）：boundary_rule_missing 1、negative_input_missing 1、word_boundary_missing 1、count_vs_existence 1、per_row_vs_total_aggregation 1、zero_k_slice_edge 1、duplicate_threshold_semantics 1、stub_always_false 1、missing_rotation_search 1、period_rotation_definition 1、math_property_error 1、ambiguous_even_odd_digit_interpretation 1、strict_next_greater_edge 1、underspecified_named_sequence 1、combinatorial_formula_error 1、underspecified_binomial_identity 1、ambiguous_list_difference_and_order 2、boolean_vs_count_return 1。详见 `badcase_taxonomy.json`、`gate_leak_summary.csv`、`gate_leak_evidence.json`（完整代码、visible/hidden 失败测试、选择计数）。

## 3. 作者单人审计（待填写）

- `author_audit_dossier.md`：半盲证据包（L01–L19 + 抽样的 R01–R12；不显示 harness 判定/模型身份）。
- `author_audit_form.csv`：19 个 L 条目 + 12 个 R 条目，**作者判断、置信、计时、理由全部留空**。
- `author_audit_instructions.md`：填写顺序与口径。
- `author_audit_key.json`、`badcase_taxonomy.json`：**作者判完再看**。
- `review_queue_sample.json`：R01–R06 为 Pro、R07–R12 为 Flash；每模型 3 HumanEval + 3 MBPP，供复核队列抽样的盲审小样。

**当前状态：0/19 个 L 条目、0/12 个 R 条目由作者填写。** 不得在最终交付中写成“人审完成/作者确认”；未完成前一律标 `[作者待填写]`。作者须先独立判断，再看 key/预审；没有实际计时就留空，不填估计值冒充实测。该工作簿是作者单人自查，不是外部真人队列，也不能替代 `human_review_pilot_spec.md`。

## 4. 复现

```powershell
python build_gate_leak_audit.py
```

生成以上全部文件；`gate_leak_evidence.json` 的选择计数取自旧 API 保存记录，不调用模型。若重新生成，作者已填写的表会被覆盖，作者填写后请先备份。
