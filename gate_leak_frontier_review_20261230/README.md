# 强模型二轮复核（2026-12-30）

**状态：DONE（预注册分析已完成；没有独立人工评审）。**  
**没有独立人工评审；本目录是强模型敏感性/复核分析，不构成经独立人工确认的外部基准，不是官方 benchmark 成绩，不进入 core/Atlas，不改上一轮结果。**  
**完整报告：[REPORT.md](REPORT.md)。汇总与边界：[SUMMARY_AND_BOUNDARIES.md](SUMMARY_AND_BOUNDARIES.md)。外部审计简报：[EXTERNAL_AUDIT_BRIEF.md](EXTERNAL_AUDIT_BRIEF.md)。**

## 结果速览

- 计划并完成 **114/114** 个调用（3 模型 × 19 候选 × 2 顺序），全部结果文件合法；0 missing、0 invalid、0 retry。
- 调用级 verdict：Kimi K3.1 Pro 31 violates / 7 uncertain；Qwen4 Max 33 / 1 satisfies / 4 uncertain；DeepSeek V4 Pro 32 / 4 satisfies / 2 uncertain。
- **候选级主分类（跨顺序一致版）：A=15、B=4、C=0**（n=19）。
- **任务级保守汇总：A=14、B=3、C=0**（n=17 唯一任务）。
- 模型内两顺序一致率：Kimi 18/19=94.74%；Qwen 17/19=89.47%；DeepSeek 17/19=89.47%。
- 上一轮 4 个 C 候选中，B01/L01、B06/L03、B14/L13 本轮为 A，B18/L18 仍为 B。这是强模型复核信号，不是独立人工确认的结论。
- 15 个 A 候选的代表性反例经父代理本地只读执行抽检，15/15 均复现（`results/counterexample_spotcheck.json`，非预注册补充）；未修改旧测试。
- **后续非预注册核查**：19 条候选复执冻结 visible/hidden 测试，全部通过 visible（41/41）、全部至少失败 1 条 hidden（失败 28/56）。4 个 B 在旧 hidden 测试下仍是漏网，只是未达“三模型 × 两顺序一致违规”的 A 阈值；详见 [AUDIT_CROSSCHECK.md](AUDIT_CROSSCHECK.md)。

## 这轮是什么

上一轮用三个本地小模型审了 19 个 gate-leak 候选。本轮用三条已接通的更强 DSH 模型路由，对同一批 19 个候选题面/候选代码做双顺序复核：

- Kimi K3.1 Pro：`moonshotai-cn/kimi-k3.1-pro`
- Qwen4 Max：`qwen-dashscope/qwen4-max`
- DeepSeek V4 Pro：`deepseek-account/deepseek-v4-pro`

共 **3 × 19 × 2 顺序 = 114 个计划评审**。**没有同顺序 seed 重复**；这是一轮新的“两顺序一对”复核，不是上一轮 4-call 规则的复刻。

## 重要限制

**接口不是裸 API，不是严格盲审。** 每次评审由 DSH 子智能体经 read/write 文件完成任务。已用一条诊断子代理确认：子智能体系统上下文里有“本项目关键记忆”，能看到上一轮 Collu-Bench/gate-leak 盲审的存在、模型与汇总结果。任务 instructions 明确要求忽略记忆与先前结论，但这无法保证完全清除；因此本轮应称为 **payload-blind / context-exposed agent-mediated review**，不能与上一轮 API-level 盲审做一一对应。

此外：

- 任务文件只含 instructions + 题面 + 候选代码，不含 benchmark 名、题号、来源模型、旧 seed/概率/标签或 `blind_id`；但公开题面可能被预训练认识。
- 子智能体是 agent，不是固定 `temperature/seed` 的裸 API 调用；没有设置 seed、temperature 或 reasoning_effort，使用各路由默认。
- DeepSeek V4 Pro 与旧 selector 同厂商；Kimi/Qwen 不是旧错误候选来源厂商。
- 没有独立人工评审；外部两人评审协议仍是 SPEC_ONLY，作者内部审计表仍为空，均不进入本轮。

## 先看

- [EXTERNAL_AUDIT_BRIEF.md](EXTERNAL_AUDIT_BRIEF.md) — 可直接转交外部/移动端审计的简明材料。
- [SUMMARY_AND_BOUNDARIES.md](SUMMARY_AND_BOUNDARIES.md) — 统一成果、边界、不能支持的结论与待补工作。
- [REPORT.md](REPORT.md) — 最终报告：结果、反例摘要、旧结果描述性比较、运行偏差与限制。
- [AUDIT_CROSSCHECK.md](AUDIT_CROSSCHECK.md) — 后续补充核查：强模型反例与冻结 visible/hidden 测试的交叉核对。
- [experiment_spec.md](experiment_spec.md) — 完整预注册：调查问题、模型、两次序设计、严格有效 JSON 规则、A/B/C、任务级规则、处置、接口限制。
- [prompt_template.json](prompt_template.json) — 固定 reviewer instructions 与输出 schema。
- [jobs/](jobs/) — 38 个任务文件（19 候选 × 2 顺序）；每个仅含 instructions + 题面/代码。
- [review_jobs.json](review_jobs.json) — job token→(blind_id, order) 分析映射，不进入任务文件。
- [call_manifest.json](call_manifest.json) — 114 个计划 call 与输出路径。
- [models.json](models.json) — 三个模型与其 DSH provider/model 路由。
- [parent_meta_prompt.txt](parent_meta_prompt.txt) — 父代理给子智能体的固定元提示。
- [preregistration_manifest.json](preregistration_manifest.json) — 冻结文件 SHA-256。
- [core_hash_before.json](core_hash_before.json) / [core_hash_after.json](core_hash_after.json) — 旧核心哈希快照（范围不含本目录与缓存；两者 687 文件 tree hash 相同）。
- [run_log.json](run_log.json) — 运行窗口、逐模型文件计数、0 retry 与操作偏差记录。

## 输出文件

- 原始回答（由子智能体写出的 JSON）：`results/raw/<model_id>/<job_token>.json`，共 114 个。
- 分析：`results/review_analysis.json`、`results/category_table.csv`、`results/task_category_table.csv`、`results/pairwise_agreement.json`、`results/a_item_counterexamples.json`。
- 非预注册补充：`results/counterexample_spotcheck.json`（15 个 A 候选代表反例的只读本地复现）。
- 后续跨核对：`results/hidden_test_crosscheck.json`（19 条候选的 visible/hidden 复执与强模型结果对照）。
- 汇总文档：[SUMMARY_AND_BOUNDARIES.md](SUMMARY_AND_BOUNDARIES.md)。
- 结果清单：`results/results_manifest.json`。
- 运行日志：`run_log.json`。

## 结果解释边界

- 主分类是**跨顺序一致版**：同一模型对同一候选的两个顺序都 valid 且同判，才算该模型 item verdict；三个模型均为 violates 才是 A，均为 satisfies 才是 C，其余 B。比上一轮的 ≥3/4 规则更严，数值不直接可比。
- A 是强模型一致判定的违规结果，尚待独立人工核查；B 是未达一致违规判定或结果不稳定；C 是强模型未检出违规，不等同于候选正确，也不等同于题面与 hidden 测试一致。不自动改旧测试。
- 没有独立人工评审，也没有 benchmark 准确率；LLM 多数票不作为人工确认结论。
