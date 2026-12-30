# 强模型二轮复核报告（2026-12-30）

**状态：DONE（预注册分析已完成；没有独立人工评审）。**  
**性质：** 对上一轮 19 个 gate-leak 候选（17 个唯一任务）的强模型、双顺序、代理接口复核。不构成经独立人工确认的外部基准，不是官方 benchmark 成绩，不进入 core/Atlas，不修改上一轮结果或旧测试。  
**预注册提交：** `c071fdb48647820c032d61645cfd7f0881fb8dfa`。**边界总览：** [SUMMARY_AND_BOUNDARIES.md](SUMMARY_AND_BOUNDARIES.md)。

## 1. 一句话结论

三条强模型 DSH 路由共完成 **114/114** 个计划调用，全部结果文件存在、可直接解析并通过预先冻结的严格 JSON schema；**0 missing、0 invalid、0 retry**。候选级主分类为 **A=15、B=4、C=0**；任务级保守汇总为 **A=14、B=3、C=0**（17 个唯一任务）。上一轮本地小模型给出的 4 个 C 候选中，3 个在本轮得到三模型 × 两顺序一致的 `violates`，另 1 个仍为 B；但这是强模型复核信号，不是独立人工确认的结论，也不能据此判断旧 hidden 测试与题面是否一致。

## 2. 接口与盲法限制（先读）

- 每次评审由一个独立的 **DSH 子智能体**完成，不是裸 chat-completions API 请求。子智能体有自己的系统提示、工具与项目上下文。
- 任务文件只含固定 reviewer instructions、`problem_statement` 与 `candidate_code`；不含 benchmark 名、题号、来源模型、旧 seed/概率/标签或 `blind_id`。但**子智能体系统上下文含“本项目关键记忆”**，其中能看到上一轮 Collu-Bench/gate-leak 盲审的存在、模型与汇总结果（正式调用前已用一条诊断性子代理确认）。任务 instructions 要求忽略项目记忆与先前结论，但无法保证完全清除。
- 因此本轮应准确称为 **payload-blind / context-exposed agent-mediated review**，不是严格盲审，也不能与上一轮 API-level 近似盲法做一一对应。
- 子智能体是 agent，不是固定 `temperature/seed/reasoning_effort` 的裸 API 调用；没有设置 seed、temperature 或 reasoning_effort，使用各路由默认值；本轮**没有同顺序 seed 重复**。
- 模型可能从预训练中认识公开 benchmark 题面；无法排除 benchmark 污染。
- DeepSeek V4 Pro 与旧 selector 的 DeepSeek 同厂商，可能带来同源偏差；Kimi、Qwen 不是旧错误候选来源厂商（GPT-4o-mini / Llama3-8B）的厂商。
- **没有独立人工评审。** 上一轮外部 2 人盲审仍为 `SPEC_ONLY` 未执行，作者内部审计表未填写、仍非对外证据。本轮结果只是 LLM 敏感性/复核。

## 3. 预注册、执行与有效性

预注册文件哈希清单见 `preregistration_manifest.json`（50 个文件，清单自身 SHA-256 为 `36dec7aaf2e9b3619f7c56a9901b1b7b381978428b8fdd7942784e15850e900e`）；盲化样本 SHA-256 为 `edbfbbd20f2c5b4bee93cf1192496b8f9fce72526a87e9e6fc92c8dcf95d85cb`。预注册文件在运行后未被改动（50/50 哈希一致）。

| 模型 | DSH 路由 | 调用/有效 | 调用级 verdict（violates / satisfies / uncertain） | 模型内两顺序一致 |
|---|---|---:|---|---:|
| Kimi K3.1 Pro | `moonshotai-cn/kimi-k3.1-pro` | 38 / 38 | 31 / 0 / 7 | 18/19 = 94.74% |
| Qwen4 Max | `qwen-dashscope/qwen4-max` | 38 / 38 | 33 / 1 / 4 | 17/19 = 89.47% |
| DeepSeek V4 Pro | `deepseek-account/deepseek-v4-pro` | 38 / 38 | 32 / 4 / 2 | 17/19 = 89.47% |
| **合计** | | **114 / 114** | **96 / 5 / 13** | — |

顺序级调用数：`spec_first` 为 47 violates / 2 satisfies / 8 uncertain；`code_first` 为 49 violates / 3 satisfies / 5 uncertain。所有 114 个结果文件均在预注册运行窗口内由子智能体写出（最早 2026-12-30T12:55:52+08:00，最晚 13:10:50+08:00）。

正式运行前另在临时目录做过合成题 `add_two(a,b)`（错误实现 `return a-b`）的三路由 smoke test；三个回答均为合法 JSON 且为 `violates`，**不计入**本轮 114 个正式结果。

## 4. 主分类结果

规则（预注册）：每个模型 × 候选要求两个顺序 call 都 valid 且 verdict 相同，才得到该模型的 item verdict；否则为 `split`。A 为三个模型 item verdict 全为 `violates`；C 为全为 `satisfies`；其余为 B（包括 split/uncertain）。这比上一轮“4 call ≥3 多数”更严格，数值不直接可比。

**候选级：A=15，B=4，C=0（n=19）。**  
**任务级保守规则：A=14，B=3，C=0（n=17）。** 其中 `humaneval/154`（L08、L09）两个候选均为 A，任务为 A；`mbpp/769`（L17、L18）两个候选均为 B，任务为 B。补充指标：含任意 A 的任务 14 个，含任意 C 的任务 0 个（与保守任务级在本轮恰好相同）。

全部 19 个候选（v=violates，s=satisfies，u=uncertain；K=Kimi，Q=Qwen，D=DeepSeek）：

| 盲号 | 旧 leak | 任务 | 上一轮本地类别 | K | Q | D | 本轮主分类 |
|---|---|---|---|---|---|---|---:|
| B01 | L01 | humaneval/65 | C | v | v | v | **A** |
| B02 | L16 | mbpp/592 | B | u | u | split | B |
| B03 | L19 | mbpp/801 | B | v | v | v | **A** |
| B04 | L10 | mbpp/9 | B | v | v | v | **A** |
| B05 | L05 | humaneval/115 | B | v | v | v | **A** |
| B06 | L03 | humaneval/91 | C | v | v | v | **A** |
| B07 | L14 | mbpp/260 | B | v | v | v | **A** |
| B08 | L02 | humaneval/77 | B | v | v | v | **A** |
| B09 | L11 | mbpp/72 | B | v | v | v | **A** |
| B10 | L04 | humaneval/110 | B | v | v | v | **A** |
| B11 | L09 | humaneval/154 | B | v | v | v | **A** |
| B12 | L17 | mbpp/769 | B | u | split | s | B |
| B13 | L12 | mbpp/77 | B | v | v | v | **A** |
| B14 | L13 | mbpp/244 | C | v | v | v | **A** |
| B15 | L15 | mbpp/300 | B | v | v | v | **A** |
| B16 | L06 | humaneval/120 | B | split | v | split | B |
| B17 | L08 | humaneval/154 | B | v | v | v | **A** |
| B18 | L18 | mbpp/769 | C | u | split | s | B |
| B19 | L07 | humaneval/126 | B | v | v | v | **A** |

次要的 6-call pooled strict majority（预注册的次要分析，不替换主分类）：候选级 `violates` 16 个、`uncertain` 1 个、`split` 2 个。

## 5. A 类 15 个候选的反例摘要

下表反例均为**强模型在 JSON 中给出的 representative counterexample**，由父代理在本地只读、内存中加载候选代码后执行核对（`results/counterexample_spotcheck.json`，15/15 复现）。模型间在部分条目上的具体输入/表述不同，完整原文见 `results/a_item_counterexamples.json` 与各 `results/raw/...` 文件。

| 盲号/leak | 任务 | 代表反例：实际 vs 应有行为（强模型所报；父代理复现） |
|---|---|---|
| B01/L01 | humaneval/65 | `circular_shift(123, 4)` 返回 `"312"`；因 shift > 位数，题面要求数字反转 `"321"`。 |
| B03/L19 | mbpp/801 | `test_three_equal(1, 1, 2)` 返回 `False`；要求计数，应为 2。 |
| B04/L10 | mbpp/9 | `find_Rotations("abab")` 返回 4；最小使字符串复原的旋转次数为 2。 |
| B05/L05 | humaneval/115 | `max_fill([[1],[1]], 2)` 返回 1；每口井各自一桶，应为 2。 |
| B06/L03 | humaneval/91 | `is_bored("It is raining.")` 返回 1；首词是 “It” 不是 “I”，应为 0。 |
| B07/L14 | mbpp/260 | `newman_prime(1)` 返回 3；第 1 个 Newman–Shanks–Williams 素数为 7。 |
| B08/L02 | humaneval/77 | `iscube(-1)` 抛出 `TypeError`；题面明确示例要求返回 `True`。 |
| B09/L11 | mbpp/72 | `dif_Square(2)` 返回 `True`；2 不能表示为两个整数平方差，应为 `False`。 |
| B10/L04 | humaneval/110 | `exchange([1,2,3,4], [1,5,3,4])` 返回 `"YES"`；题面自己的示例要求 `"NO"`。 |
| B11/L09 | humaneval/154 | `cycpattern_check("abab", "baa")` 返回 `False`；题面自己的示例要求 `True`。 |
| B13/L12 | mbpp/77 | `is_Diff(1234)` 返回 `False`；偶位和 6、奇位和 4，应返回数值差 2。 |
| B14/L13 | mbpp/244 | `next_Perfect_Square(4)` 返回 4；严格大于 4 的下一个平方数应为 9。 |
| B15/L15 | mbpp/300 | `count_binary_seq(3)` 返回 16；满足前 n 位与后 n 位和相等的序列数为 20。 |
| B17/L08 | humaneval/154 | `cycpattern_check("hello", "ell")` 返回 `False`；题面自己的示例要求 `True`。 |
| B19/L07 | humaneval/126 | `is_sorted([1,2,2,3,3,4])` 返回 `False`；题面示例要求 `True`（每个数只出现两次是被允许的）。 |

**边界：** 上述复现只验证“代码确实按模型所报方式偏离该反例的应有行为”，并不等于所有题面语义都已获独立人工确认。例如 B04 的“旋转”计数约定、B07 的 NSW 素数下标/列项、B13 的差值符号等仍应由作者或独立人工核对。A 类处置是**交作者/独立人工审核反例**；在核验前不修改任何旧 visible/hidden 测试。没有自动改测试，也没有把模型多数票当作人工确认结论。

## 6. B 类 4 个候选（未达一致违规判定，待人工核查）

- **B02/L16（mbpp/592）**：题面 “sum of product of binomial co-efficients” 未定义乘积的两个因子、求和范围或示例。Kimi 两顺序均 uncertain；Qwen 两顺序均 uncertain；DeepSeek 为 uncertain / violates（split）。pooled 为 1 violates、5 uncertain。保留为 B。
- **B12/L17（mbpp/769）**：题面仅 “get the difference between two lists”，未定义单向/对称差、是否保留重复或顺序。Kimi 两顺序均 uncertain；Qwen 为 uncertain / satisfies（split）；DeepSeek 两顺序均 satisfies。pooled 为 3 satisfies、3 uncertain。保留为 B。
- **B16/L06（humaneval/120）**：题面正文说 “positive integer k”，Note 3 又说 `0 <= k <= len(arr)`；候选在 k=0 时 `[-0:]` 取到整个数组。Kimi 为 violates / uncertain（split）；Qwen 两顺序均 violates；DeepSeek 为 uncertain / violates（split）。pooled 为 4 violates、2 uncertain。保留为 B，优先交作者/未来人审裁定题面矛盾。
- **B18/L18（mbpp/769）**：与 B12 同一“difference between two lists”题面；Kimi 两顺序均 uncertain；Qwen 为 uncertain / violates（后者指出嵌套列表会 `TypeError: unhashable type`）；DeepSeek 两顺序均 satisfies。pooled 为 2 satisfies、1 violates、3 uncertain。保留为 B。

本轮没有 C 类候选，因此没有“强模型一致未检出违规”的候选；这也不表示旧 hidden 测试与题面的对应关系已经获人工确认。

## 7. 与上一轮本地小模型的描述性比较

上一轮（Qwen2.5-Coder-7B / Gemma-2-2B-IT / Phi-3.5-mini-instruct，4-call 设计）候选级为 A=0、B=15、C=4；本轮为 A=15、B=4、C=0。按上一轮类别 × 本轮主分类的 crosstab：

- 上一轮 B（15 个）→ 本轮 A 12 个、B 3 个；
- 上一轮 C（4 个）→ 本轮 A 3 个、B 1 个。

上一轮 4 个 C 候选：**B01/L01、B06/L03、B14/L13 本轮均变为 A**；**B18/L18 本轮仍为 B**。

一致性指标（仅描述性，不直接检验）：

- 本轮三模型两两 call-level exact agreement：Kimi–Qwen 35/38 = 92.11%，Kimi–DeepSeek 31/38 = 81.58%，Qwen–DeepSeek 33/38 = 86.84%；上一轮本地模型为 47.37%–54.67%。
- 本轮模型内两顺序一致率：Kimi 18/19 = 94.74%，Qwen 17/19 = 89.47%，DeepSeek 17/19 = 89.47%；上一轮为 52.63%–72.97%（当时还另有 seed 变化 47.37%–81.08%）。

这些数值不能当作“准确率”或统计检验：模型集合、模型能力、设计（无 seed 重复）、评审接口（agent-mediated 而非 API-level）、上下文暴露和提示模板都不同。在本目录范围内只能说明：**在这一新接口与设定下，三个强模型的判断更一致，并把旧 C 候选中的 3 个改成三模型双顺序一致 violates**。旧标签与旧结果保持不变，不据本轮覆盖。

## 8. 运行偏差与操作说明

- **0 次基础设施失败、0 次 retry、0 个 invalid、0 个缺失输出。** 114 个结果均一次写出并由子智能体回复 `SAVED`（若有附加聊天文本，不进入正式数据）。
- **1 个父代理元提示措辞遗漏：** `qwen4-max__R38` 的元提示在“It contains the reviewer instructions and the only two content blocks you may use”一句中遗漏了描述性短语 “the problem statement and candidate code”。任务文件本身、只读/只写工具限制、四键 JSON schema 和回复要求均未变；该 call 输出有效。按预注册“仅基础设施失败/无输出才 retry”的规则，未重试、未替换结果。
- 若干 DeepSeek V4 Pro 子智能体在 `SAVED` 之外还发送了简短 verdict 说明或中途消息；这些聊天文本不是正式数据，分析只读取子智能体写出的 JSON 文件，父代理没有改写任何回答文件。
- 正式的 114 次调用完成后，父代理追加了一次**非预注册的只读本地复现抽检**（15 个 A 候选各一个代表反例），写入 `results/counterexample_spotcheck.json`。它不参与主分类、不改变任何原始回答、不是独立人工评审。
- 子智能体的工具调用合规性未由父代理逐次外部审计；只验证了最终 JSON 文件和任务/输出路径。权限限制来自元提示与子智能体自身行为，而非硬隔离。

## 9. 完整性

- `core_hash_before.json` 与 `core_hash_after.json` 的 scope 相同：`isomorphism_collapse/` 排除本目录与缓存。两次均为 **687 个文件**，tree SHA-256 均为 `6986fda614dba81995877ec875e94c996b57e02efbce17158222550a19573cdc`，逐文件哈希也完全一致。
- 预注册 50 个文件的内容哈希与 `preregistration_manifest.json` 全部一致；`blind_items.json` 仍为 `edbfbbd20f2c5b4bee93cf1192496b8f9fce72526a87e9e6fc92c8dcf95d85cb`。
- 旧 `gate_leak_blind_review_20261230/`、本轮之外的核心文件、旧结果和旧测试均未改动；本轮不进入 core/Atlas。
- 预注册提交为 `c071fdb48647820c032d61645cfd7f0881fb8dfa`；结果文件、报告和 `core_hash_after.json` 的提交记录随后写入 `github_update_20261227/main_gate_leak_frontier_review_results.json`（工作区元数据，不在本目录内）。

## 10. 产出文件

- `results/raw/kimi-k3.1-pro/R01.json`–`R38.json`（38 个由子智能体写出的原始回答）
- `results/raw/qwen4-max/R01.json`–`R38.json`（38 个）
- `results/raw/deepseek-v4-pro/R01.json`–`R38.json`（38 个）
- `results/review_analysis.json` — 调用审计、候选/任务主分类、逐模型 verdict、pooled 次要分析、旧类 crosstab
- `results/category_table.csv`、`results/task_category_table.csv`
- `results/pairwise_agreement.json` — 两两 exact agreement、顺序一致率
- `results/a_item_counterexamples.json` — A 类各模型反例原文
- `results/counterexample_spotcheck.json` — 非预注册、只读本地复现抽检
- `results/hidden_test_crosscheck.json` — 非预注册、旧 visible/hidden 测试复执与强模型结果交叉核对
- `results/results_manifest.json` — 结果文件 SHA-256 清单
- `analyze_frontier_review.py`、`run_log.json`、`README.md`、`REPORT.md`

## 11. 后续补充核查（post-hoc，非预注册）

在主分析完成之后，另用冻结的 `gate_leak_evidence.json` 对 19 条候选复执 visible/hidden 测试（[AUDIT_CROSSCHECK.md](AUDIT_CROSSCHECK.md)、[results/hidden_test_crosscheck.json](results/hidden_test_crosscheck.json)）：19/19 通过全部 visible（41/41），19/19 至少失败 1 条 hidden（共失败 28/56），失败测试字符串集合与旧证据完全一致。**4 个 B 候选在旧 hidden 测试下仍然都是漏网**，所以 B 表示“未达强模型一致违规阈值”，不是“没有漏网”。15 个 A 中，6 个强模型反例直接用了实际失败的 hidden 测试输入，7 个识别同一缺陷但给出不同输入，2 个（L12、L14）在旧 harness 中记为题面语义/下标约定需人工确认。该补充不改变主分类、原始回答或旧核心/旧测试，也不构成独立人工评审。

**没有独立人工评审；任何 LLM 判断（包括三模型一致）都只是待人工核查的模型答案。**
