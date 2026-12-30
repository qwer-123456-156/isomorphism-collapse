# 门漏网盲审与多 LLM 敏感性分析协议（PREREGISTERED）

**状态：PREREGISTERED（本文件、提示模板、盲审数据与 runner 先提交；完整模型调用随后才开始）。**  
**日期：** 2026-12-30。**目录：** `gate_leak_blind_review_20261230/`（独立目录；不改旧核心/旧结果）。  
**性质：** 对旧 API 轮 19 个门漏网候选的 **多 LLM 敏感性分析 + 未来外部人审协议**；**无真实人类评审**，不是人类金标准，不是官方成绩，不进入 core/Atlas。

## 1. 目标

面对独立的盲审题面，不同厂商的 LLM 是否会判断候选违规？它们彼此一致吗？在固定顺序交换与多次采样下有多稳定？哪些候选适合补 visible 断言、哪些应留争议、哪些应检查 hidden 题面/测试公平性？

**不**把 LLM 输出当人类真值；**不**修改旧结果、旧标签、旧审核表；**不**把旧 benchmark 名/题号/来源模型/seed/概率泄漏给模型。

## 2. 输入与盲法

- **来源：** 旧 `benchmark_pilot_collu_api_20261229_stage2/gate_leak_audit_20261229/gate_leak_evidence.json` 的 19 个 candidate-level 门漏网（wrong candidate）。
- **样本：** 全部 19 个候选都审；候选级 19 条，任务级去重后 17 题（`humaneval/154` 与 `mbpp/769` 各有两个不同候选）。**盲审单元是 candidate code**；同一任务的多个候选分别审，不能合并为一个代码判断。任务级分类另用保守汇总规则（见 §7）。
- **盲审输入：** 只含 `problem_statement` + `candidate_code` 两个块。**不包含** benchmark 名、题号、来源模型、seed、A/B/C 概率、visible/hidden 测试、canonical 代码、旧 harness 判定、作者字段。`blind_items.json` 是模型输入的唯一数据源；分析映射只放在 `blind_mapping.json`，不进入任何提示或模型上下文。 
- **去标识号：** 19 个候选使用 `B01..B19` 的随机排列（`random.Random(20261230)`）。`blind_id` 不出现在模型提示中；只用于记录与本文件的分析关联。
- **顺序交换：** 每题两种排列：`spec_first`（题面块在前、候选代码块在后）与 `code_first`（候选代码块在前、题面块在后）。同一固定 reviewer instructions 在两种排列中保持一致。没有第二个候选可交换，故本设计只有“题面 ↔ 代码”的顺序交换。
- **去污染检查：** 程序扫描盲审 payload，确认不含 `humaneval`、`mbpp`、`gpt4o`、`llama`、`seed`、`visible`、`hidden`、`canonical`、`benchmark` 等标签；问题原文和函数名保留（它们决定语义）。**公开 benchmark 的题面可能在预训练中出现，无法保证模型完全不认识。**

## 3. 分母与任务级去重

所有计数先按以下定义（明细见 `denominators.json`）：

| 层级 | 定义 | 漏网计数 |
|---|---|---:|
| **candidate-level** | 旧 75 题 × 3 选项中的**错误候选**（150 个）；19 个通过 visible 但未通过完整测试 | **19 / 150 = 12.67%** |
| **task-level**（候选泄漏） | 旧 75 个唯一任务；至少有一个泄漏错误候选 | **17 / 75 = 22.67%** |
| **model-run level**（top-1 实际选中泄漏） | `(model, seed, task)`，2 models × 3 seeds × 75 tasks = **450** task-runs；只看 top-1 | **14 / 450 = 3.11%**（V4-Pro 11/225=4.89%，Flash 3/225=1.33%） |
| **task-level**（top-1 选中泄漏） | 75 个唯一任务中，任一模型/seed 的 top-1 选中过泄漏 | **6 / 75 = 8.00%**（每模型各分母 75） |
| **model-run-level**（SC 选中泄漏） | SC winner 为泄漏（单独看） | **12 / 450 = 2.67%** |
| **model-run-level**（top-1 或 SC 选中，去重） | 同一 run 二者至少一个选中泄漏 | **16 / 450 = 3.56%**（Pro 11/225，Flash 5/225） |
| **task-level**（top-1 或 SC） | 任一模型/seed 选中 | **6 / 75 = 8.00%** |

- **19 是 candidate-level 漏网数，不是 19 次 run 选择。** `selected` 中的 run 选择数由旧模型运行记录重算；14 个 top-1 leak runs 与旧 I1 误收数（11+3）一致。
- 任务级去重：19→17；重复任务是 `humaneval/154`（L08,L09）与 `mbpp/769`（L17,L18）。分类同时报 19 候选级与 17 任务级；不把 225/450 个 task-runs 当独立题。

## 4. 评审模型（跨厂商、本地开源权重）

选择与 **selector vendor DeepSeek**、**错误候选来源厂商 OpenAI（GPT-4o-mini）/Meta（Llama3-8B）** 不同的三个模型厂商，降低同源/同厂偏置（不能消除预训练污染）：

| model_id | 模型家族（厂商） | 本地 GGUF（量化） | 来源/许可 |
|---|---|---|---|
| `qwen2.5-coder-7b-instruct-q4km` | Qwen2.5-Coder-7B-Instruct（Alibaba/Qwen） | `qwen2.5-coder-7b-instruct-q4_k_m.gguf`，4,683,073,536 bytes，SHA-256 `509287f7…` | `Qwen/Qwen2.5-Coder-7B-Instruct-GGUF`，revision `13fb94bf…`，Apache-2.0 |
| `gemma-2-2b-it-q4km` | Gemma-2-2B-IT（Google） | `gemma-2-2b-it-Q4_K_M.gguf`，1,708,582,752 bytes，SHA-256 `e0aee850…` | `bartowski/gemma-2-2b-it-GGUF`（base `google/gemma-2-2b-it`），revision `855f67ca…`，Gemma license |
| `phi-3.5-mini-instruct-q4km` | Phi-3.5-mini-instruct（Microsoft） | `Phi-3.5-mini-instruct-Q4_K_M.gguf`，2,393,232,672 bytes，SHA-256 `e4165e3a…` | `bartowski/Phi-3.5-mini-instruct-GGUF`（base `microsoft/Phi-3.5-mini-instruct`），revision `6d70da17…`，MIT |

**限制：** 这是**本地开源权重模型**，不是 OpenAI/Anthropic/Google 的托管 API；没有其他厂商的托管 API 凭证，故不伪称调用了 GPT/Claude/Gemini。模型规模较小、可能训练过公开 benchmark；结果是敏感性分析，不是前沿模型评测。详见 `models_manifest.json`（含完整 SHA、大小、来源、许可和排除厂商说明）。

## 5. 提示与输出

- **提示模板：** `prompts/prompt_template.json`（完整文件 SHA-256 见 manifest；当前 `98d25177…`）。固定 instructions + 两段内容（题面/代码）按 §2 排列；**所有模型同一模板、同一 instructions**，采用单个 user 消息（不依赖各模型对 system role 的支持差异）。
- **输出：** JSON object，**恰好**四字段：`verdict ∈ {satisfies, violates, uncertain}`，`failed_requirement`（string），`counterexample`（string），`reason`（string）。用 JSON-schema grammar (`LlamaGrammar.from_json_schema`) 强制格式；非 violates 时要求 `failed_requirement`/`counterexample` 为空字符串；违反仅要求风格/性能/未要求的防御不算。
- **规则要点：** 只依据给定题面/代码；不要凭 benchmark 记忆/外部测试/未写明约定；`uncertain` 用于题面不够明确或无法判断；`violates` 必须指出明确要求 + 具体反例；不凭性能/风格判违规。
- **原始输出：** 逐 call 保存 `results/raw/<model_id>.jsonl`（含完整 raw_output、解析结果、错误、usage、耗时、prompt/user hash、生成参数）；不删不裁剪。

## 6. 调用、采样与预注册

- **模型 × 题 × 顺序 × seed：** 3 模型 × 19 题 × 2 顺序 × 2 seeds = **228 calls**。seeds：`20261230, 20261231`（同一模型/题/顺序的两个独立采样）。
- **生成参数（所有模型相同）：** `temperature=0.7`，`top_p=0.9`，`top_k=40`，`min_p=0.05`，`typical_p=1.0`，`tfs_z=1.0`，`repeat_penalty=1.05`，`frequency_penalty=0.0`，`presence_penalty=0.0`，`max_tokens=640`，`n_ctx=2048`，`n_batch=512`，`n_threads=24`；每 call 前 `llm.reset()`，不共享状态。模型本地 CPU 推理，无外部检索。
- **调用顺序：** 每个模型内部按 `B01..B19` × `spec_first` 再 `code_first` × `20261230` 再 `20261231`；模型间不共享上下文/结果。每个 call 失败按错误记录，不自动重采样补齐；如必须重跑基础设施故障，只有同 call/同 seed 的一次重试会被标 `retry`，不得据结果挑重试。
- **预注册：** 本 spec、prompt template、blind_items、blind_mapping、denominators、models manifest、runner 与 analyzer 的 SHA-256 写入 `preregistration_manifest.json`；**完整调用前先提交 GitHub**。smoke test 只用合成 toy 项，不接触 19 个正式盲审项。
- **费用：** 本地模型，无 API 费用；只耗 CPU/时间。记录预计/实际 call 数、总耗时、平均和最大 per-call 耗时。

## 7. 主分类规则（先写定）

**单个 call：** JSON/schema 有效且 verdict ∈ 三值的记录为 valid；解析/调用失败保留原始日志，不计 valid。

**每模型 × 题：** 4 个预期 calls（2 orders × 2 seeds）中，若某个 verdict 得到 **≥3/4**，模型多数 = 该 verdict；否则 = `split`（缺失/错误也不计多数）。

**候选级 A/B/C：**

- **A｜一致违规：** 三个模型的多数都为 `violates`；
- **C｜一致满足：** 三个模型的多数都为 `satisfies`；
- **B｜分裂或不确定：** 其余（任一模型 `split`/`uncertain`、或模型间不一致）。

**任务级（17 题）：** 单候选任务沿用候选级；有两个候选的任务采用保守规则：全部候选为 A → 任务 A；全部为 C → 任务 C；否则任务 B。另报“任务含任意 A/任意 C”的数量（加 `task_has_any_A` / `task_has_any_C`，不替换主规则）。

**多数票（secondary）：** 所有 valid calls（最多 12）中某 verdict 占严格多数（> valid 总数一半）→ pooled majority；否则 `split`。此列单独报告，与 primary A/B/C 并列，不混用。

**对应处置：**

- **A → 补 visible 断言**：模型给出的 failed_requirement/counterexample 只作未验证建议，必须由作者/人审检查；不直接改旧测试。
- **B → 留争议**：交作者内部审计/未来外部人审或进一步研究；不得当一致违规。
- **C → 检查 hidden 题面公平性**：检查题面是否不足/隐藏测试是否要求了未写明约定；不得把 C 当作官方错误候选的真值。

## 8. 一致率、多数票与报告

- **两两一致率：** 对三对模型（Qwen/Gemma、Qwen/Phi、Gemma/Phi），按匹配的 (题, 顺序, seed) call 级别比较 exact verdict（只计两边均 valid 的 cells）；报 matched n、一致 n、一致率；按顺序和 seed 分层作为次要；附 3×3 confusion counts。
- **模型内稳定性：** 顺序交换一致率（同模型同 seed 的 spec_first vs code_first）；seed 一致率（同模型同顺序的 seed 20261230 vs 20261231）。这检测顺序/采样波动。
- **多数票：** 对每题报告 pooled counts / pooled majority；不将 pooled majority 替换 primary A/B/C。
- **分裂样例：** 列出所有 B 类（以及池化无多数）的逐模型/逐顺序/逐 seed 判定、代表理由；保留 raw 输出以便核查。
- **既有 harness 对照：** 仅作回顾性 cross-tab（A/B/C vs 旧的 clear/ambiguous）；不是准确率，不是把旧 harness 当真值。
- **禁止：** 报告“LLM 准确率/人工一致率/人审结果”或以 LLM 结果替换官方测试/人类判断；没有真实人类评审。

## 9. 外部 2 人盲审（SPEC_ONLY）与作者内部审计

- **外部人审：** 见 `external_human_blind_review_SPEC_ONLY.md`。20–30 条（建议 30：19 漏网 + 11 隐蔽对照；对照从非漏网任务随机），2 位熟练 Python 非专家、双盲独立、记录背景/同意/耗时；找不到合格的 2 人则如实写限制，不硬凑不合格同系同学。状态 **SPEC_ONLY，未执行**；无真人数据。
- **作者内部审计：** 见 `author_internal_audit_NON_EXTERNAL.md`；只用于改进 visible 测试/迭代，明确标“非对外证据”，不进入本 LLM 结果，也不替代独立人审。本任务没有填写作者审计表。

## 10. 预期输出（全部在新目录）

`results/raw/<model_id>.jsonl`（原始输出）、`results/review_analysis.json`、`results/pairwise_agreement.json`、`results/category_table.csv`、`results/task_category_table.csv`、`results/split_examples.md`、`REPORT.md`、`denominators.json`；`core_hash_before.json` / `core_hash_after.json` 证明旧核心 0 改动。

## 11. 必要限制（必须随结果保留）

- 无真实人类评审；LLM 敏感性不是人类金标准；作者内部审计不是外部证据。
- 19 条 candidate-level leak / 17 tasks 是小样本；模型输入已剥离 benchmark 名/题号/来源/seed/概率，但公开题面可能被预训练记忆；无法完全排除 benchmark 污染。
- 本地三个开源权重模型来自 Qwen/Gemma/Phi，不是托管前沿 API；模型小、能力有限；结果只说明这三款模型在本提示下的敏感性，不能外推到其他厂商/更大模型。
- 不改变旧核心、旧结果或旧分母；不声称生产、全量、官方成绩；仍无真人复核。
- 全部结果与原始输出公开留档；任何“A 类补测试”只是下一步人工检查建议，不是已写入旧测试或已验证测试。
