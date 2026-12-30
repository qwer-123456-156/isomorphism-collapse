# 后续补充核查：强模型复核 × 旧可见/隐藏测试（post-hoc）

**状态：非预注册的后续补充；不改变主分类 A/B/C，不改变旧核心、旧结果或旧测试。**  
**性质：** 父代理用冻结的 `gate_leak_evidence.json` 在内存中复执 19 条候选的 visible/hidden 测试，并与本轮强模型复核结果作只读交叉核对。是自动核查，不是新的 LLM 评审轮次，也不是独立人工评审。  
**日期：** 2026-12-30。**预注册报告：** [REPORT.md](REPORT.md)。**总览与边界：** [SUMMARY_AND_BOUNDARIES.md](SUMMARY_AND_BOUNDARIES.md)。


## 1. 结论摘要

- 19 条候选的 `wrong_code` 在冻结的测试数据上重新执行：**全部通过全部 visible 测试（41/41），并且全部至少失败 1 条 hidden 测试**；hidden 失败测试集合与旧证据 `failing_hidden` **按测试字符串逐条一致**。失败数合计 28/56。
- 在这批已固定的 gate-leak 候选上，**全部 19 条都是旧证据操作性定义下的候选级漏网**；本轮强模型 B（4 条）**不表示“没有漏网”**，只表示没有达到“三模型 × 两顺序全部一致判 `violates`”的 A 阈值。
- 旧 harness 的 14 条 `clear` 中，本轮强模型 A=13、B=1（B16/L06，k=0 的 `split`）；旧 harness 的 5 条 `ambiguous_spec_or_label` 中，强模型 A=2（B13/L12、B07/L14）、B=3（B02/L16、B12/L17、B18/L18）。旧 harness 判断与新强模型结果均不是独立人工裁定结论。
- 15 个 A 候选中，强模型代表反例与 hidden 失败的关系：**6 条直接命中一条实际失败的 hidden 测试输入**；**7 条识别同一缺陷类别但给出不同输入**；**2 条（L12、L14）需要对题面语义/下标约定作人工裁定**。
- 交叉核对表明：**强模型 A 是给定题面下的模型一致判定，不能据此判断旧 hidden 测试与题面是否一致；hidden 测试失败也不表示题面已经充分说明要求**。

## 2. 方法

数据来源（只读）：

- 强模型主分析：`results/review_analysis.json`；
- 旧冻结证据：`../benchmark_pilot_collu_api_20261229_stage2/gate_leak_audit_20261229/gate_leak_evidence.json`；
- 19 条候选的 `wrong_code`、`visible_tests`、`hidden_tests`、`failing_hidden`、`harness_verdict` 均来自该证据文件。

父代理对每条候选在独立内存命名空间中 `exec` 候选代码，再逐条 `exec` visible/hidden 断言；记录通过/失败测试字符串。未写入、修改或污染旧核心与旧测试；未做 API 调用。完整逐条结果见 [results/hidden_test_crosscheck.json](results/hidden_test_crosscheck.json)。

**元数据注意：** 旧证据中 `failing_hidden[].position` 并不总能对应 `hidden_tests` 列表的索引（例如 L06 的 `hidden_n=6` 但失败项 `position=10`；L04 的 position 1,4 与列表内对应测试字符串的位置也不一致）。因此本轮核查以**复执后失败测试字符串**与 `failing_hidden[].test` 精确比较；19/19 集合一致。旧证据文件保持原样，未改动。

## 3. 逐条交叉核对

关系代码：`同缺陷/异输入` = 强模型反例和实际 hidden 失败测试指向同一原因，但输入不同；`命中 hidden 输入` = 至少一个强模型反例直接用了实际失败的 hidden 测试输入；`语义待裁定` = 旧 harness 已标记需人工确认，且强模型的字面预期与 hidden 约定不完全一致；`hidden 失败但强模型未一致违规` = 强模型主分类为 B（未达到三模型/两顺序全一致的 `violates`，或存在题面歧义）。

| 盲号/leak | 任务 | 强模型主分类 | 旧 harness | hidden 失败/总数 | 强反例与 hidden 的关系 |
|---|---|---|---|---:|---|
| B01/L01 | humaneval/65 | A | clear | 1/3 | 同缺陷/异输入（shift>位数） |
| B08/L02 | humaneval/77 | A | clear | 1/4 | 命中 hidden 输入（`iscube(-1)`） |
| B06/L03 | humaneval/91 | A | clear | 1/3 | 同缺陷/异输入（首词 vs 首字符） |
| B10/L04 | humaneval/110 | A | clear | 2/4 | 命中 hidden 输入（题面例子） |
| B05/L05 | humaneval/115 | A | clear | 1/3 | 同缺陷/异输入（按井计桶） |
| B16/L06 | humaneval/120 | **B** | clear | 1/6 | hidden 失败但强模型未一致违规（k=0） |
| B19/L07 | humaneval/126 | A | clear | 1/7 | 命中 hidden 输入（重复阈值例子） |
| B17/L08 | humaneval/154 | A | clear | 3/3 | 同缺陷/异输入（恒 False stub） |
| B11/L09 | humaneval/154 | A | clear | 2/3 | 同缺陷/异输入（缺旋转搜索） |
| B04/L10 | mbpp/9 | A | clear | 1/2 | 命中 hidden 输入（`"aaaa"`） |
| B09/L11 | mbpp/72 | A | clear | 1/2 | 同缺陷/异输入（n≡2 mod 4） |
| B13/L12 | mbpp/77 | A | ambiguous | 1/2 | **语义待裁定**（数值差 vs 布尔约定） |
| B14/L13 | mbpp/244 | A | clear | 1/2 | 同缺陷/异输入（完美平方输入） |
| B07/L14 | mbpp/260 | A | ambiguous | 2/2 | **语义待裁定**（NSW 序列定义/下标） |
| B15/L15 | mbpp/300 | A | clear | 1/2 | 命中 hidden 输入（`count_binary_seq(3)`） |
| B02/L16 | mbpp/592 | **B** | ambiguous | 2/2 | hidden 失败但强模型未一致违规（二项式约定） |
| B12/L17 | mbpp/769 | **B** | ambiguous | 2/2 | hidden 失败但强模型未一致违规（对称差/顺序） |
| B18/L18 | mbpp/769 | **B** | ambiguous | 2/2 | hidden 失败但强模型未一致违规（同 L17） |
| B03/L19 | mbpp/801 | A | clear | 2/2 | 命中 hidden 输入（计数语义例子） |

## 4. 需要人工裁定的题面/标签对应项

### 4.1 L12 / B13（mbpp/77）

题面是 “find the difference between sum of even and odd digits”。强模型按字面读作返回**数值差**；旧 frozen hidden 测试期望**布尔值**（例如 `is_Diff(1212112) == True`、`is_Diff(12345) == False`），采用另一套约定。旧 harness 将其记为 `ambiguous_spec_or_label`。强模型 A 表示按字面应返回数值差而候选返回布尔相等判断；**hidden 的布尔约定是否在题面中说明过，需要人工裁定**。

### 4.2 L14 / B07（mbpp/260）

题面只说 “nth newman–shanks–williams prime number”，未定义 NSW 序列的下标或是否取素数子序列。旧 hidden 测试期望 `newman_prime(3)==7`、`newman_prime(5)==41`；强模型给出的期望下标并不一致（有的按第 1 个 7、有的按 n=3 为 7 等）。三模型仍一致判定 `2**n+1` 不是 NSW 素数；旧 harness 将其记为 `ambiguous_spec_or_label`。题面命名/下标约定需人工裁定。

### 4.3 L16 / B02（mbpp/592）

旧 hidden 测试期望 `sum_Of_product(3)==15`、`(4)==56`；题面 “sum of product of binomial co-efficients” 未定义具体乘积恒等式。强模型大多 `uncertain`，只有 DeepSeek 在一个顺序给出 `violates`（split）。旧 harness 将其记为 `ambiguous_spec_or_label`。B 分类表示强模型未形成一致违规判定，保留待人工审查。

### 4.4 L17 / L18（mbpp/769）

题面只说 “difference between two lists”；旧 hidden 测试期望**对称差并保持特定顺序**（如 `Diff([1,2,3,4,5],[6,7,1]) == [2,3,4,5,6,7]`）。强模型多数按单向集合差理解并判 `uncertain`/`satisfies`；Qwen 在 L18 的 code_first 引用了嵌套列表触发 `TypeError: unhashable type`，那是另一个真实行为问题，但不是旧 hidden 测试的对称差失败点。旧 harness 将其记为 `ambiguous_spec_or_label`；B 为未达一致违规判定的结果。

### 4.5 L06 / B16（humaneval/120）

题面正文写 “positive integer k”，Note 3 又写 `0 <= k <= len(arr)`；旧 hidden 测试在 `k=0` 失败。Qwen 两顺序均判 `violates`；Kimi 与 DeepSeek 各为 `violates`/`uncertain` 的 `split`，所以主分类是 B。这条的 hidden 失败明确，但题面两处对 k 的取值规定不一致，强模型也因顺序敏感性未达 A；题面取值规定需人工裁定。

## 5. 解释与限制

- 本补充是**事后**分析，不是预注册分析；不修改 `results/review_analysis.json` 的主分类，也不把 hidden 测试当作独立人工裁定结论。
- 所有 19 条在旧数据中都是通过了全部 visible 测试但失败 hidden 测试的候选，因此**“强模型 B 不表示没有漏网”**这一点必须明确；强模型 A/B/C 与本轮主问题（强模型能否给出一致、具体的违规判定）是两个不同维度。
- 15 个 A 中的 13 个与旧 harness `clear` 判断一致，2 个（L12、L14）落在旧 harness `ambiguous_spec_or_label`；4 个 B 中 1 个是旧 `clear`（L06），3 个是旧 `ambiguous_spec_or_label`。这些只是描述性交叉表，不是准确率。
- 复执验证的是候选代码在冻结测试上的机械行为；题面语义、hidden 测试与题面是否一致、是否会被预训练记忆影响，仍需作者/独立人工审核。
- 没有独立人工评审；没有新的模型调用；没有修改旧核心、旧结果、旧测试或旧 harness 证据。

## 6. 产出文件

- [results/hidden_test_crosscheck.json](results/hidden_test_crosscheck.json) — 19 条逐项复执结果、旧 harness 标记与强模型主分类的交叉表、强模型反例关系归类。
- [REPORT.md](REPORT.md) — 原预注册主报告。
- [SUMMARY_AND_BOUNDARIES.md](SUMMARY_AND_BOUNDARIES.md) — 统一成果与边界汇总。
