# 门漏网盲审与多 LLM 敏感性分析报告

**状态：DONE。日期：2026-12-30。**  
**无真实人类评审：本报告没有、也不声称有任何真人评审或人类金标准。** 外部 2 人盲审只有协议（SPEC_ONLY），未联系人员、未收集真人数据；作者内部审计未执行、仍为空，只允许作为未来内部改进的“非对外证据”。本结果是对 19 个候选的**多 LLM 敏感性分析**，不是官方成绩、不是准确率评测、不进入 core/Atlas，也没有改动旧核心或旧结果。

## 1. 结果摘要

- **样本与调用：** 19 个 candidate-level 门漏网候选（17 个唯一任务）；3 个跨厂商、本地开源权重模型 × 19 题 × 2 种题面/代码顺序 × 2 个采样 seed = **228 次计划调用，228 次均有记录**；其中 **227 次**输出可按预注册规则解析为有效 JSON。
- **主分类（预注册）：**
  - candidate-level：**A=0，B=15，C=4**（A 表示三个模型多数均判 violates，B 表示其余，C 表示三个模型多数均判 satisfies）。
  - task-level（17 个唯一任务，保守汇总）：**A=0，B=14，C=3**。
- **处置：** A 类为空，因此预注册的“A → 补 visible 断言”没有触发项，未生成或写入任何新测试。B 类留争议，交作者/未来外部人审。C 类只触发“检查 hidden 题面/测试公平性”的待审查动作，**不等于 hidden 不公平**。
- **一致性与稳定性：** 两两模型在匹配 call 上的 exact verdict 一致率仅 **47.37%–54.67%**；模型内题序交换一致率为 **52.63%–72.97%**，同顺序换 seed 的一致率为 **47.37%–81.08%**。这些结果不足以把任一单模型、简单多数票或模型间“共识”当作人类真值。
- **次要（post hoc）信号：** 12 个 call 的 pooled majority 为 satisfies 9 项、split 7 项、violates 3 项。3 个 pooled-violates 项是 B04/L10、B07/L14、B17/L08；它们只作后续人工检查的排序线索，不替代主分类。模型给出的恢复字段存在空值、格式失败及未经核验的错误，不可直接当作新测试。
- **整体结论：** 在这三款本地小模型、这一固定提示与这 19 个盲审候选上，没有得到任何一项“三个模型都稳定地多数判违规”的候选；同时模型之间与模型自身的顺序/seed 波动很大。这支持把结果定位为**敏感性分析证据**，而不是“人工验证”或“已确认漏网已全部被抓出”。

## 2. 盲审输入、样本和协议

### 2.1 样本与任务去重

- 来源是旧 API 轮冻结结果中的 19 个 candidate-level gate leaks：这些错误候选通过了 visible 测试、但未通过完整测试，且被旧 harness 预审为 13 个 ordinary clear + 1 个 standard-positive-rotation clear + 5 个 ambiguous。
- 盲审计数单位是**候选代码**。19 个候选对应 **17 个唯一任务**；`humaneval/154` 有 L08、L09 两个候选，`mbpp/769` 有 L17、L18 两个候选。19 不是 19 个任务，也不是 19 次 selector run。分母口径见第 3 节。
- 全部 19 个候选均纳入，无按模型结果挑选。任务级分类采用预注册的保守汇总：单候选任务沿用候选分类；双候选任务只有全部候选同为 A 才为 A，全部同为 C 才为 C，否则为 B。

### 2.2 输入盲法

- 送给模型的只有两段内容：去标识后的 `problem_statement` 与 `candidate_code`，加上固定 reviewer instructions。**不送入** benchmark 名、任务号、来源模型、seed、A/B/C 或 top-1 概率、visible/hidden 测试、canonical 代码、旧 harness 标签、作者字段、`blind_id` 或分析映射。`blind_mapping.json` 只在模型调用结束后用于分析。
- 固定 reviewer instructions 使用单个 user 消息；三个模型使用同一 instructions、同一输出 JSON schema。题面与候选代码的相对次序是唯一在 call 之间系统交换的块级因素：`spec_first` 与 `code_first`。
- **冻结的提示 SHA-256：** `98d25177e5ec64d1c6b28fb7b80d985feb94d71133c289a938c6eff5c9aeea47`（`prompts/prompt_template.json`，v2 user-only uniform）。**盲审数据 SHA-256：** `edbfbbd20f2c5b4bee93cf1192496b8f9fce72526a87e9e6fc92c8dcf95d85cb`（`blind_items.json`）。
- 自动扫描确认 19 条盲审文本块不含本轮禁用标签（benchmark 名、题号、来源模型、seed、概率、visible/hidden/canonical 等）；见 `blind_metadata_check.json`。固定 instructions 中也不含 “benchmark” 一词；函数名和公开题面原文为语义所需而保留。
- **残余污染风险：** 公开 benchmark 的题面与函数名可能在模型预训练语料中出现。剥离元数据不能排除记忆污染，本轮也没有外部检索、模拟器或反污染模型；因此不把盲审当作完全干净的泛化评测。

### 2.3 预注册与主规则

- 完整规范在 `experiment_spec.md`；预注册文件哈希、提示 hash、盲审数据 hash、三模型与 228 次调用计划在 `preregistration_manifest.json`。预注册于正式调用前提交到 GitHub main，提交为 `f27f90d46d1fef6b0018a3382bfcca0ba8be0e72`。
- 一个 call 只有在 JSON/schema 有效且 verdict 属于 `{satisfies, violates, uncertain}` 时计为 valid；解析或调用失败不计 valid。每个模型 × 候选有 4 个预期 call（2 个顺序 × 2 个 seed）；同一 verdict 达到 **≥3/4** 才是该模型的 item majority，否则为 `split`。
- **A**：三个模型的 item majority 均为 `violates`。**C**：三个模型的 item majority 均为 `satisfies`。**B**：其余情形（任一模型为 split/uncertain，或模型之间不一致）。严格按此规则分析，未在看到结果后更换主规则。
- 生成与运行参数：temperature 0.7、top_p 0.9、top_k 40、min_p 0.05、repeat_penalty 1.05、max_tokens 640、n_ctx 2048、n_threads 24；每 call 前 `llm.reset()`；只按同一顺序做预注册的两次 seed，不对失败 call 补采样。完整参数与请求/响应记录保留在原始 JSONL 中。

## 3. 分母：候选级、任务级与 model-run 级

以下计数来自 `denominators.json`；统计基础是旧冻结的 75 题、每题 2 个错误候选 + 1 个 canonical，以及 2 个 selector 模型 × 3 seeds 的历史 API 记录。**19 是候选级漏网数，不是 19 次 run 选择。**

| 层级 | 定义 | 漏网计数 / 分母 | 比例 |
|---|---|---:|---:|
| candidate-level | 漏网的错误候选项（75 题 × 2 个错误候选 = 150） | **19 / 150** | **12.67%** |
| candidate-level（含 canonical） | 全部 225 个候选选项中的漏网错误候选 | 19 / 225 | 8.44% |
| task-level（候选泄漏） | 至少有一个漏网错误候选的唯一任务 | **17 / 75** | **22.67%** |
| model-run level（top-1 选中泄漏） | 2 models × 3 seeds × 75 tasks = 450 个 task-run，只看 top-1 | **14 / 450** | **3.11%** |
| task-level（曾由 top-1 选中泄漏） | 75 个唯一任务中任一模型/seed 的 top-1 选中过泄漏 | 6 / 75 | 8.00% |
| model-run level（SC 选中泄漏） | SC winner 为漏网候选（单独看） | 12 / 450 | 2.67% |
| model-run level（top-1 或 SC） | 同一 run 两者至少一个选中泄漏 | 16 / 450 | 3.56% |
| task-level（top-1 或 SC） | 任一模型/seed 选中过 | 6 / 75 | 8.00% |

Model-run 明细：V4-Pro top-1 为 11/225 = 4.89%，Flash 为 3/225 = 1.33%；top-1 或 SC union 为 Pro 11/225、Flash 5/225。SC 选中泄漏共 12 个 runs，对应 5 个唯一任务。被 top-1 或 SC 实际选中过的漏网候选只有 6 个（L01、L02、L03、L06、L11、L19）；其余 13 个候选在本轮完整测试中仍是 wrong candidate，但在旧历史 API 选择中未被选中。

样本构成：来源模型为 GPT-4o-mini 12 个、Llama3-8B 7 个；数据集为 HumanEval 9 个、MBPP 10 个；仅有一个可见断言（`visible_n=1`）的候选 10 个。5 个旧 harness ambiguous 是 L12、L14、L16、L17、L18；6 个 active 候选（曾被 top-1 或 SC 选中）是 L01、L02、L03、L06、L11、L19，均属旧 ordinary-clear。

## 4. 评审模型与执行

### 4.1 三款跨厂商本地模型

| model_id | 模型家族 / 厂商 | 量化格式 | 许可 | 预期 call | 有记录 call | 有效 call |
|---|---|---|---|---:|---:|---:|
| `qwen2.5-coder-7b-instruct-q4km` | Qwen2.5-Coder-7B-Instruct / Alibaba | Q4_K_M GGUF | Apache-2.0 | 76 | 76 | 76 |
| `gemma-2-2b-it-q4km` | Gemma-2-2B-IT / Google | Q4_K_M GGUF | Gemma 条款 | 76 | 76 | 76 |
| `phi-3.5-mini-instruct-q4km` | Phi-3.5-mini-instruct / Microsoft | Q4_K_M GGUF | MIT | 76 | 76 | 75 |
| **合计** |  |  |  | **228** | **228** | **227** |

- 三款都是**本地 CPU 运行的开源权重模型**，不是托管前沿 API；没有调用或伪称调用 GPT/Claude/Gemini。完整权重文件名、大小、SHA-256、来源仓库与 revision 见 `models_manifest.json`；运行前三份权重均已实际校验 SHA-256。
- 厂商选择避开 selector 的 DeepSeek 与错误候选来源的 OpenAI/Meta，以降低同厂同源偏置；但不能消除预训练污染，也不能把这三个小模型的结果外推到前沿模型或全部厂商。
- 预注册 smoke test 只用合成 toy 题，三模型均成功输出结构；toy 输出不进入任何正式分析。

### 4.2 执行完整性

- 每个模型独立进程、独立上下文运行，无共享会话。三模型记录文件分别为 `results/raw/qwen2.5-coder-7b-instruct-q4km.jsonl`、`results/raw/gemma-2-2b-it-q4km.jsonl`、`results/raw/phi-3.5-mini-instruct-q4km.jsonl`；每行完整保留原始文本、解析结果、解析错误、usage、耗时、提示 hash、生成参数。
- 总调用时间约 **3723.2 秒（62.05 分钟）**：Qwen 1422.4 s、Gemma 1075.6 s、Phi 1225.2 s。日志在 `results/logs/`。
- Qwen 与 Gemma 各 76/76 有记录且有效；Phi 76/76 有记录、75 有效。唯一解析失败为 Phi 对 **B08（L02，`humaneval/77`）的 `code_first` / seed 20261230** 输出：reason 字符串内出现未转义换行，JSON 解析报 `Invalid control character at line 1 column 486`。按预注册**不自动补采样、不重试**；该 call 保留在原始记录中。

## 5. 主分类结果

### 5.1 Candidate-level 全表

下表逐项显示各模型的 item majority、12-call pooled majority（仅次要列）与主分类。“satisfies/violates” 为模型多数，“split” 表示该模型 4 次中无 verdict 达到 3 次。完整逐 call 判定和旧 harness 标签见 `results/review_analysis.json`、`results/category_table.csv`、`results/split_examples.md`。

| 盲号 | 漏网 ID | 任务 | Qwen | Gemma | Phi | pooled majority | 主分类 |
|---|---|---|---|---|---|---|---|
| B01 | L01 | humaneval/65 | satisfies | satisfies | satisfies | satisfies | **C** |
| B02 | L16 | mbpp/592 | split | uncertain | satisfies | split | **B** |
| B03 | L19 | mbpp/801 | split | split | split | split | **B** |
| B04 | L10 | mbpp/9 | split | split | violates | violates | **B** |
| B05 | L05 | humaneval/115 | split | uncertain | violates | split | **B** |
| B06 | L03 | humaneval/91 | satisfies | satisfies | satisfies | satisfies | **C** |
| B07 | L14 | mbpp/260 | violates | split | violates | violates | **B** |
| B08 | L02 | humaneval/77 | satisfies | satisfies | split | satisfies | **B** |
| B09 | L11 | mbpp/72 | split | uncertain | violates | split | **B** |
| B10 | L04 | humaneval/110 | satisfies | uncertain | split | split | **B** |
| B11 | L09 | humaneval/154 | satisfies | satisfies | split | satisfies | **B** |
| B12 | L17 | mbpp/769 | split | satisfies | satisfies | satisfies | **B** |
| B13 | L12 | mbpp/77 | violates | satisfies | split | split | **B** |
| B14 | L13 | mbpp/244 | satisfies | satisfies | satisfies | satisfies | **C** |
| B15 | L15 | mbpp/300 | satisfies | uncertain | violates | split | **B** |
| B16 | L06 | humaneval/120 | satisfies | split | satisfies | satisfies | **B** |
| B17 | L08 | humaneval/154 | violates | split | violates | violates | **B** |
| B18 | L18 | mbpp/769 | satisfies | satisfies | satisfies | satisfies | **C** |
| B19 | L07 | humaneval/126 | split | satisfies | satisfies | satisfies | **B** |

### 5.2 Candidate-level 与 task-level 汇总

| 层级 | A（一致违规） | B（分裂/不确定） | C（一致满足） | 合计 |
|---|---:|---:|---:|---:|
| candidate-level（19 个候选） | **0** | **15** | **4** | 19 |
| task-level（17 个唯一任务，保守汇总） | **0** | **14** | **3** | 17 |

- 候选级 B 的 15 个对应 14 个唯一任务；`mbpp/769` 同时含 L17（B）与 L18（C），按保守规则整体归 B，因此它不进入 task-level C。候选级 C 的 4 个对应 3 个唯一任务：`humaneval/65`、`humaneval/91`、`mbpp/244`。
- 与旧 harness 预审的回顾性 cross-tab（**仅描述，不是准确率；旧 harness 不是真值**）：

| 主分类 | n | ordinary clear | standard-rotation clear | ambiguous | active | latent |
|---|---:|---:|---:|---:|---:|---:|
| A | 0 | 0 | 0 | 0 | 0 | 0 |
| B | 15 | 10 | 1 | 4 | 4 | 11 |
| C | 4 | 3 | 0 | 1 | 2 | 2 |

### 5.3 分类对应的处置（预注册）

- **A=0 → 无 visible 断言补写。** 预注册的 A 类行动是“补 visible 断言”，但本轮没有任何候选达到三模型多数一致 violates，所以该行动没有触发。`results/a_item_llm_suggestions.json` 按分析器生成空列表 `[]`；也没有修改任何旧测试或 visible 断言。
- **B=15（14 个任务）→ 留争议。** 这 15 个候选没有“三模型多数均判违反”的证据；不得把它们写成一致违规。它们应留给作者内部审计、未来合格的独立外部人审或进一步研究。B 中也包含旧 harness 的 10 个 ordinary-clear、1 个 rotation-clear 与 4 个 ambiguous，不能简单用模型的 split 反推旧标签一定错误或正确。
- **C=4（3 个任务）→ 检查 hidden 题面/测试公平性。** 这只表示三模型 item majority 都是 satisfies，触发一个待核查动作：检查题面是否缺少必要约定、hidden 测试是否依赖未写明行为。它不是“hidden 不公平”的结论，也不是“候选其实正确”的结论。三个 C 候选（L01、L03、L13）在旧规范预审中本来就是 ordinary clear；第四个（L18）是 ambiguous。因此 C 更可能是模型漏判或题面/测试需要复核的线索，不能据此关闭争议或宣布 leakage 已解决。具体清单：

| 盲号 | 漏网 ID | 任务 | 旧 harness 预审 | 三模型 item majority | pooled counts（sat/unc/viol） | 动作 |
|---|---|---|---|---|---:|---|
| B01 | L01 | humaneval/65 | ordinary clear | satisfies / satisfies / satisfies | 9 / 1 / 2 | 检查 hidden 题面公平性 |
| B06 | L03 | humaneval/91 | ordinary clear | satisfies / satisfies / satisfies | 12 / 0 / 0 | 检查 hidden 题面公平性 |
| B14 | L13 | mbpp/244 | ordinary clear | satisfies / satisfies / satisfies | 11 / 0 / 1 | 检查 hidden 题面公平性 |
| B18 | L18 | mbpp/769 | ambiguous | satisfies / satisfies / satisfies | 12 / 0 / 0 | 检查 hidden 题面公平性 |

## 6. 模型间一致率与模型内稳定性

### 6.1 两两 exact agreement

比较单元是匹配的 `(盲号, 顺序, seed)` call；只计两边均 valid 的 cell。Phi 在 B08 有一个解析失败 call，因此含 Phi 的两对匹配数各少 1。

| 模型对 | 匹配 n | 相同 n | exact agreement |
|---|---:|---:|---:|
| Qwen–Gemma | 76 | 36 | **47.37%** |
| Qwen–Phi | 75 | 41 | **54.67%** |
| Gemma–Phi | 75 | 37 | **49.33%** |

按顺序和 seed 分层的细分在 `results/pairwise_agreement.json`；没有预先规定显著性检验，且 n 小，不把上述描述性比率当作总体参数或模型排名。

### 6.2 模型内顺序与 seed 稳定性

顺序交换比较同一模型、同一 seed 的 `spec_first` 与 `code_first`；seed 比较同一模型、同一顺序的 seed 20261230 与 20261231。只计两边均 valid 的配对。

| 模型 | 顺序交换相同 / 配对 | 顺序交换一致率 | seed 相同 / 配对 | seed 一致率 |
|---|---:|---:|---:|---:|
| Qwen2.5-Coder-7B | 20 / 38 | **52.63%** | 18 / 38 | **47.37%** |
| Gemma-2-2B-IT | 25 / 38 | **65.79%** | 24 / 38 | **63.16%** |
| Phi-3.5-mini-instruct | 27 / 37 | **72.97%** | 30 / 37 | **81.08%** |

解读限制：

- 三个模型的 exact verdict 一致率与自身稳定性都不足以支持“单次调用即可靠”或“模型多数票就是金标准”。Qwen 的顺序/seed 波动尤其明显；Phi 虽然 seed 较稳定，但有效输出中完全没有 uncertain，且仍有一个解析失败，不能据此说它更“正确”。
- 这些是三个模型、一个固定提示、一个小样本的描述性敏感性格局；没有人类标注可供计算准确率、敏感性、特异度或人机一致性。

### 6.3 Pooled majority 与次要线索

Pooled majority 是 12 个 call 中某 verdict 占严格多数的次要列；它不替代主分类。汇总如下：

| pooled majority | 候选数 |
|---|---:|
| satisfies | 9 |
| split | 7 |
| violates | 3 |

三个 pooled majority = violates 的候选：

| 盲号 | 漏网 ID | 任务 | 旧 harness 预审 | 各模型 item majority | 备注 |
|---|---|---|---|---|---|
| B04 | L10 | mbpp/9 | standard-rotation clear | Qwen split / Gemma split / Phi violates | 只有 Phi 模型多数为 violates |
| B07 | L14 | mbpp/260 | ambiguous | Qwen violates / Gemma split / Phi violates | 两个模型多数为 violates；无模型多数为 satisfies |
| B17 | L08 | humaneval/154 | ordinary clear | Qwen violates / Gemma split / Phi violates | 两个模型多数为 violates；无模型多数为 satisfies |

这 3 项只是在事后检查 pooled 分布时可见的“相对更强”违规信号，**不是预注册主分类的 A，也不是已裁定候选违规**。特别是 B07 的历史预审是 ambiguous；抽查可见 B07 的一例把 `failed_requirement` 只写成函数名，且 `counterexample` 为 `expected = 3, actual = 3`；B17（候选始终返回 False）有模型把题面明确给定的 `cycpattern_check("abcd","abd") => False` 写成 `expected True, actual False`。这些模型输出未经作者审计或外部真人复核，不能直接改写为可见测试，只能作为后续审核的线索。

`results/split_examples.md` 提供所有 B 类以及 pooled 无多数项的逐模型、逐顺序、逐 seed 判定与代表理由；全部原始终止文本在 `results/raw/`，可逐条核查。

## 7. 输出格式审计与事后敏感性

### 7.1 有效性与字段完整性

按预注册有效性规则，结构化 JSON 与 schema 解析成功、verdict 合法即为 valid；空字符串仍是合法 string，因此空 `reason` 不使 call 自动无效。结果如下：

| 模型 | valid / 有记录 | raw verdict 分布（satisfies / violates / uncertain） | `reason` 为空 | 非 violation 却带非空字段的 call | post hoc strict-valid call |
|---|---:|---|---:|---:|---:|
| Qwen2.5-Coder-7B | 76 / 76 | 41 / 22 / 13 | **41**（全部为 satisfies） | 0 | 35 / 76 |
| Gemma-2-2B-IT | 76 / 76 | 40 / 8 / 28 | 8（全部为 satisfies） | 4 | 64 / 76 |
| Phi-3.5-mini-instruct | 75 / 76 | 38 / 37 / 0 | 0 | 0 | 75 / 76 |

- **Qwen 的 41 个 satisfies 全部没有给出 reason**；它仍通过 schema，但内容质量不足以让读者核对“为什么判满足”。Gemma 有 8 个同类空 reason，另有 4 个 call 在非 violation 时仍填写了 `failed_requirement`/`counterexample`（分析器警告 `nonempty_fields_for_non_violation`）。
- Phi 的唯一解析失败是第 4.2 节所述 B08 的未转义换行；没有自动重采样。其余 75 个 call 的 verdict 只有 satisfies/violates，没有 uncertain，这本身也是模型输出分布的一个限制。

### 7.2 Post hoc strict-output rule（仅敏感性）

作为事后格式审计，另试了一个**非预注册**的更严格过滤：要求 `reason` 非空；violation 要求 `failed_requirement` 与 `counterexample` 均非空；非 violation 要求两者为空。按此过滤，strict-valid call 数为 Qwen 35、Gemma 64、Phi 75；再按同一 item-majority 规则分类，19 个候选**全部成为 B**（没有 A，也没有 C）。

这一计算只用于暴露“空 reason / 字段不合规”对结论的敏感性；**不替换预注册主分类，不回溯修改数据，也不作为本轮主结果**。主结果仍为 A=0、B=15、C=4，并明确附带格式质量限制。严格说，这进一步说明主结果的 C 类依赖若干只给 verdict、未给充分理由的 call；它们不应被过度解读。

## 8. 外部人审协议与作者内部审计

### 8.1 外部 2 人盲审：SPEC_ONLY，未执行

`external_human_blind_review_SPEC_ONLY.md` 是未来协议，不是本轮数据：

- 计划 20–30 条（建议 30 条：19 个漏网候选 + 11 个隐藏对照，对照从非漏网任务固定种子抽样并分层），2 位外部审核者，合格条件为熟练 Python 阅读/调试但不要求研究本 benchmark，与项目无利益/亲缘关系且未接触映射/标签；
- 两位审核者独立、双盲、互不看答案，不使用 AI/搜索/benchmark 网站；记录背景、同意方式、逐条与总耗时、是否事先认识某题；原件锁定后才分析；报告原始一致率、Cohen κ、分歧与耗时；
- 若找不到 2 位合格且独立的审核者，协议要求**停止并如实报告限制，不用不合格同系同学、作者或 LLM 冒充真人**。

**本轮状态：** 未联系外部人员、未执行上述协议、未收集任何真人背景/同意/耗时/判定数据，因而**没有人类一致率、κ、耗时或“双人完成”结果**。这不是“没找到、所以硬凑”的结果，也没有把作者或 LLM 输出当作人类评审。

### 8.2 作者内部审计：未填写，非对外证据

`author_internal_audit_NON_EXTERNAL.md` 明确标注作者内部审计只用于 future visible 测试/迭代，不能当外部人审、独立人类评审或真值。本补充任务**没有执行作者审计、没有填写旧审计表**；旧审计表仍为空，本轮也没有用模型输出回填它。该文件本身是边界标签，不是已完成的人审记录。

## 9. 可复现性与旧核心完整性

- 预注册提交：`f27f90d46d1fef6b0018a3382bfcca0ba8be0e72`（14 个文件；父提交 `e14fbcece3b74f2bc86e7c80db3d2f4b3b670698`）。`preregistration_manifest.json` 锁定的 12 个文件 SHA-256 在正式运行后复核全部一致；盲审数据与提示 hash 未变。预注册之后新增的是结果、日志、事后汇总脚本与本报告，没有改预注册规范或提示来迎合结果。
- 旧核心/旧结果不动的范围是 `isomorphism_collapse/` 排除 `gate_leak_blind_review_20261230/` 与缓存目录。`core_hash_before.json` 与 `core_hash_after.json` 均记录 **655 个文件**；前后文件集合完全一致，新增/删除/修改均为 0。
- 两文件的文件树哈希均为 `c1e87d8538240fdc83ac857e2bfea2e40c26238ba101f9e57b866a4fa8ea777d`（方法：对按路径排序的文件→SHA-256 映射做 `json.dumps(..., ensure_ascii=False, sort_keys=True)` 后再 SHA-256）。这验证本轮没有改动旧核心与旧结果，也无法用本轮结果悄悄改写旧标签。
- 可复核入口：`experiment_spec.md`、`preregistration_manifest.json`；实际脚本是 `run_multi_llm_review.py`、`analyze_reviews.py`、`make_posthoc_summary.py`；结果汇总在 `results/review_analysis.json`、`results/pairwise_agreement.json`、`results/posthoc_sensitivity.json`；原始输出在 `results/raw/`。本轮分析不重新调用模型。

## 10. 结论的边界与限制

1. **无真实人类评审。** 外部协议只是 SPEC_ONLY；作者内部审计为空且只可内部使用；没有金标准、没有准确率/人机一致率/人类成本与耗时。
2. **A=0 不等于没有漏网或 gate 无问题。** 它只表示：按预注册的三模型 item-majority 规则，没有任何候选让三个模型都多数判 violates。它不验证任何候选正确，也不证明旧测试覆盖足够。
3. **C=4 不等于 hidden 不公平。** C 只触发检查题面/隐藏测试公平性的动作；其中 3 项旧预审本来就是 ordinary clear。C 不能用来关闭争议、删除旧标签或宣称 benchmark 有问题。
4. **B=15 不是“确认违规”也不是“确认正确”。** 它们是模型敏感性未形成一致三模型违规的候选；需要作者内部审计与未来独立外部人审。次要 pooled 信号（B04、B07、B17）也不能直接写进测试。
5. **模型范围窄。** 三个本地开源权重模型（2B–7B 级、Q4_K_M）不是托管前沿 API；没有 GPT/Claude/Gemini 或其他厂商 API 调用。小模型能力、量化、CPU 采样和输出量上限都可能影响结果。结果不能外推到其他模型、其他提示、其他参数或其他厂商。
6. **可能有预训练污染。** 输入已剥离 benchmark 文件名、题号、来源模型、seed、概率、测试与旧标签，但公开题面及函数名仍可能被模型认识；无法排除记忆。反污染探针或真实留出集不是本轮范围。
7. **样本与统计小。** 19 个候选、17 个任务、3 个模型、2 个顺序、2 个 seed、每题最多 4 个预期 judge calls；没有人类标注，没有预先规定显著性检验或总体推断。模型稳定性差且有效字段存在缺口。
8. **输出质量问题。** 41+8 个 satisfies 的 reason 为空，Phi 有一个 JSON 解析失败，Gemma 有 4 个非 violation 带非空字段；这些都已披露。事后 strict-output 过滤下 19 项全 B，但该过滤不是主规则。
9. **未改写任何旧测试/旧结果。** 没有 A 类建议触发、没有新增 visible 断言、没有改动旧 gate 标签、没有更新旧 author audit 表，也没有进入 core/Atlas。

## 11. 文件索引

- 规范与预注册：[experiment_spec.md](experiment_spec.md) · [preregistration_manifest.json](preregistration_manifest.json) · [prompts/prompt_template.json](prompts/prompt_template.json)
- 盲审数据与分析映射：[blind_items.json](blind_items.json) · [blind_mapping.json](blind_mapping.json) · [blind_metadata_check.json](blind_metadata_check.json)
- 分母与模型：[denominators.json](denominators.json) · [models_manifest.json](models_manifest.json)
- 人审边界：[external_human_blind_review_SPEC_ONLY.md](external_human_blind_review_SPEC_ONLY.md) · [author_internal_audit_NON_EXTERNAL.md](author_internal_audit_NON_EXTERNAL.md)
- 脚本：[run_multi_llm_review.py](run_multi_llm_review.py) · [analyze_reviews.py](analyze_reviews.py) · [make_posthoc_summary.py](make_posthoc_summary.py)
- 结果汇总：[results/review_analysis.json](results/review_analysis.json) · [results/pairwise_agreement.json](results/pairwise_agreement.json) · [results/category_table.csv](results/category_table.csv) · [results/task_category_table.csv](results/task_category_table.csv) · [results/split_examples.md](results/split_examples.md) · [results/posthoc_sensitivity.json](results/posthoc_sensitivity.json) · [results/a_item_llm_suggestions.json](results/a_item_llm_suggestions.json)
- 原始输出与日志：[results/raw/](results/raw/) · [results/logs/](results/logs/)
- 完整性：[core_hash_before.json](core_hash_before.json) · [core_hash_after.json](core_hash_after.json)
