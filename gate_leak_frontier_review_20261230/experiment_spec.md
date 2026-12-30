# 强模型二轮复核预注册协议（PREREGISTERED）

**状态：PREREGISTERED，正式强模型调用前冻结。**  
**日期：** 2026-12-30。**目录：** `gate_leak_frontier_review_20261230/`（新独立目录）。  
**性质：** 对上一轮 19 个 gate-leak 候选的**强模型、双顺序、代理接口复核**。没有真实人类评审；不是人类金标准、不是官方 benchmark 成绩、不进入 core/Atlas，不修改上一轮结果。

## 1. 目的与范围

上一轮的三个本地小模型（Qwen2.5-Coder-7B / Gemma-2-2B-IT / Phi-3.5-mini-instruct）得到 candidate-level A=0、B=15、C=4，并显示明显的模型间/顺序/seed 不稳定。本轮问：

- 使用目前 DSH 中已接通的三款更强模型后，19 个候选能否得到具体、可复核的 `violates` 判断与反例？
- 同一模型在“题面在前/代码在前”两种顺序下是否一致？
- 三款强模型之间的判断是否比上一轮更一致？

本轮是**强模型复核**，不是给 benchmark 定真值；没有真实人类评审，也不声称任何 LLM 多数等于真值。上一轮结果和旧标签保持不变。

## 2. 评审模型、接口与重要盲法限制

| 模型 | 路由 | 接口 |
|---|---|---|
| Kimi K3.1 Pro | `moonshotai-cn/kimi-k3.1-pro` | DSH subagent，明确指定 provider/model |
| Qwen4 Max | `qwen-dashscope/qwen4-max` | DSH subagent，明确指定 provider/model |
| DeepSeek V4 Pro | `deepseek-account/deepseek-v4-pro` | DSH subagent，明确指定 provider/model |

**接口事实：** 每次评审由一个独立 DSH 子智能体完成，而不是裸 chat-completions API 请求。子智能体有自己的系统提示、工具和项目上下文。没有设置 `seed`、`temperature` 或 `reasoning_effort`；使用各路由的默认设置，无法在本协议中固定这些参数。子智能体的最终 JSON 回答由它以文件写入方式保存；本目录保留每次的回答文件，但不声称这些文件是原始 token 流。

**不能完全盲审的关键限制：**

- 输入任务文件本身只含固定 instructions、`problem_statement` 和 `candidate_code`，不把 benchmark 名、题号、来源模型、旧 seed、旧概率、旧标签或 `blind_id` 交给评审子智能体。
- 但本会话已用一条诊断性子代理调用确认：子智能体能看到系统上下文里的“本项目关键记忆”，其中含上一轮 Collu-Bench / gate-leak 盲审的存在、模型名称、总体分类与“无人类评审”等历史信息。即使没有 B01–B19 与具体阈值的映射，它仍知道这些候选是旧 gate-leak 样本。任务 instructions 要求它忽略记忆并仅按给定题面/代码判断，但这**不能被当成完全清除记忆影响**。
- 因此本协议应准确称为 **payload-blind / context-exposed agent-mediated review**：题面负载已去标识，但评审接口不是严格盲审；不能与上一轮 API-level 近似盲法直接一一比较。
- 子智能体可使用 read/write 工具读取任务并写回答；instructions 要求只使用指定任务文件与写入指定回答文件，不使用互联网/其他工具。工具可用性和系统上下文仍未被本轮代码强制隔离，属于限制。
- 公开题面可能在预训练数据中；模型可能认识 benchmark 任务。无法排除污染。
- DeepSeek V4 Pro 与旧 selector 的 DeepSeek 同厂商，可能带来同源偏差；Kimi、Qwen 不是旧错误候选来源（GPT-4o-mini / Llama3-8B）的厂商。

## 3. 样本、顺序与调用数

- 沿用上一轮 `gate_leak_blind_review_20261230/blind_items.json` 的全部 19 个 candidate-level gate leaks，并原样复制到本目录；它的 SHA-256 为 `edbfbbd20f2c5b4bee93cf1192496b8f9fce72526a87e9e6fc92c8dcf95d85cb`。盲审单元仍是候选代码；对应 17 个唯一任务。
- 固定 reviewer instructions 与上一轮大体同源，但新增“自包含评审、不得使用外围项目记忆/先前结论/其他文件”的说明；完整文字见 `prompt_template.json` 与 `jobs/R01.md`–`jobs/R38.md`。
- 每个候选有两种顺序：`spec_first`（题面块在前、候选代码块在后）与 `code_first`（候选代码块在前、题面块在后）。instructions 在两顺序中相同。
- 38 个 job = 19 候选 × 2 顺序；每个 job 分别交给 3 个模型，共 **114 个计划调用**。每个模型 × 候选只有 2 个 call（每顺序一次），**没有同顺序 seed 重复**。这是“两顺序一对”设计，不是上一轮 4-call 规则的复刻。
- Job token（`R01`–`R38`）由 `random.Random(20261231)` 生成；token→(blind_id, order) 映射在 `review_jobs.json` 中仅用于分析，不写入 job 文件。子智能体只看到 token 路径与两个内容块。
- 输出文件：`results/raw/<model_id>/<job_token>.json`。计划调用、模型、job、顺序映射见 `call_manifest.json`。

## 4. 子智能体任务格式

每次调用由父代理发送一个短 meta-prompt，要求子智能体：

1. 读取且只读取指定的 `jobs/Rxx.md` 任务文件（其中包含固定 instructions 和两个盲化内容块）；
2. 依据该文件判断，写一个 JSON 对象到指定的 `results/raw/<model_id>/<job_token>.json`；
3. 不使用互联网、shell 或其他无关文件；不在回答里输出额外解释；
4. 写完回答文件后只回复 `SAVED`。

子智能体可用的工具/系统提示由 DSH 提供，**不等同**于裸 API；本协议通过元提示约束其行为，但不拥有对模型内部上下文的强制隔离权。

## 5. 输出 schema 与严格有效回答

回答必须是一个 JSON object，恰有四个 string 字段：

`verdict ∈ {satisfies, violates, uncertain}`、`failed_requirement`、`counterexample`、`reason`。不得有额外字段。`violates` 时 `failed_requirement` 与 `counterexample` 都必须非空；`satisfies`/`uncertain` 时这两项必须为空字符串；`reason` 必须非空。这里“空/非空”按去掉首尾空白后是否为空判断，但字段本身仍必须是 string。文件必须可直接解析为 JSON，不剥离 markdown fence 或自由文本。

**有效 call：** 满足以上全部条件。任何缺失、不可解析、字段/类型错误、空 reason、条件字段不合规，均计为 **invalid**，保留原始文件，不静默修正。

**重试：** 114 个计划 call 每个只计划一次。仅当 DSH 子智能体**没有正常完成**（例如完成通知为错误/超时）或没有生成结果文件时，可为同 call 做最多一次原样重试，并标为 retry；不因 verdict、reason、JSON 格式或结果不合预期而重选，也不因写出的 JSON 无效而重试。

## 6. 主分类（强模型、跨顺序一致版）

**每个模型 × 候选：**

- 预期 2 个 call（`spec_first`、`code_first`）。
- 若两个 call 都 valid 且 verdict 相同，该模型的 item verdict = 该 verdict。
- 否则（不同、缺失、任一 invalid、或包含 uncertain 与另一 verdict 的组合），该模型的 item verdict = `split`。`uncertain` 只有在两个顺序都为 uncertain 时才作为该模型的 verdict，并在 A/B/C 中仍不是 satisfies/violates。

**候选级：**

- **A / 一致违规：** 三个模型的 item verdict 都为 `violates`；
- **C / 一致满足：** 三个模型的 item verdict 都为 `satisfies`；
- **B / 其余：** 包括 split、uncertain、有一个模型不确定/不一致的任何情况。

这就是**跨顺序一致版 A/B/C**。它比上一轮“4 calls 中 ≥3 多数”规则更严格（同一模型必须两顺序同判才进入 A 或 C），因此数值**不直接**与上一轮 A=0/B=15/C=4 比较；只能作为新一轮强模型结果的并列报告。

**任务级（17 任务）：** 单候选任务沿用候选分类；两个候选任务 `humaneval/154`（L08、L09）与 `mbpp/769`（L17、L18）按保守规则：全部候选 A 才 A，全部 C 才 C，否则 B。另报“任务含任意 A / 任意 C”作为补充，不替换主规则。

## 7. 次要分析（均不替换主分类）

- 每个模型/总体的 call-level verdict 计数与严格有效 call 数；
- 每个候选的 6-call pooled counts（最多 3 models × 2 orders = 6）；pooled strict majority：某个 verdict 超过 valid call 总数的一半则取该 verdict，否则 split；在 6 个 valid 时即 ≥4；
- 每模型的两顺序一致率（同模型同候选两 call verdict 相同／两边均 valid 的配对）；
- 三个模型对在同一 job/顺序上的 exact agreement（仅计两边均 valid）；
- 将本轮每个盲号的 verdict 与上一轮 candidate category/旧预审类别作**描述性** crosstab；不把任一方当真值，不计算“准确率”；
- 对 A 类中的模型反例只作报告供人工核查，不自动改 visible/hidden 测试；对 B/C 同样不作真值声明；
- 可计算每个候选的模型间/顺序间差异，用于关注清单。

所需额外规则：若本轮出现旧 `C` 候选的新 `violates`，报告为**强模型违规信号（仍需核查反例）**，不能声称已证明旧 hidden 测试公平或不公平。若三模型仍为 `satisfies`，报告为**强模型未检出违规**，不等于候选正确或 hidden 公平。

## 8. 处置语义（不执行旧测试改动）

- **A（强模型一致违规）→** 将模型的 failed_requirement/counterexample 交作者/独立人审核验；在验证之前不直接改旧 visible/hidden 测试。
- **B（分裂/不确定）→** 保留争议；交作者内部审计或未来外部人审；不当作一致违规。
- **C（强模型一致满足）→** 作为“没有在这两条顺序中由三模型一致指出违规”的记录；仍需检查题面/测试公平性，不当作候选正确的证据。
- 不改变旧核心、旧结果、旧标签与旧分母；不声称生产、全量或官方成绩。

## 9. 人类评审与数据政策

**没有真实人类评审。** 上一轮外部 2 人盲审仍为 `SPEC_ONLY` 未执行；作者内部审计表未填写、仍非对外证据。本轮仅使用三个 LLM 路由，其结果不是人类金标准。若未来做人类复核，另行协议、另行留档。

## 10. 运行管理与完整性

- 在正式调用前先生成并冻结本协议、`prompt_template.json`、`jobs/`、`review_jobs.json`、`call_manifest.json`、`models.json` 与 `core_hash_before.json`；预注册提交到 GitHub 后再开始正式调用。
- 在冻结前，使用与正式任务相同的 read/write 流程，在合成题 `add_two(a,b)`（错误实现 `return a - b`）上对三条路由各做了一次 smoke test；三个子智能体均写出 JSON 且判为 violates。Smoke 文件在 `C:\Users\21182\AppData\Local\Temp\gate_leak_frontier_smoke\`，**不属于正式结果**。该测试同时验证了三条路由都实际具备读取任务文件、写出 JSON 的能力。
- 每个 call 的输出文件只写一次；不覆盖已有结果。日志（启动批次、失败、retry、完成时间）另存，不用结果文件覆盖日志。
- 结束后比较 `core_hash_before.json` / `core_hash_after.json`（范围：`isomorphism_collapse/` 排除本目录与缓存），证明旧核心/旧结果未改；同时核对上一轮预注册/结果提交未改。
- 所有重要偏差和接口限制必须写入最终 `REPORT.md`；最终结果与报告在新目录内，不进入 core/Atlas。

## 11. 预期输出

`results/raw/<model_id>/R01.json`–`R38.json`（114 个回答，若全成功）、`results/review_analysis.json`、`results/category_table.csv`、`results/task_category_table.csv`、`results/pairwise_agreement.json`、`REPORT.md`、`README.md`、`core_hash_before.json`、`core_hash_after.json`。
