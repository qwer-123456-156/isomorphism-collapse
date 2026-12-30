# Collu-Bench 门漏网盲审与多 LLM 敏感性分析（2026-12-30）

**状态：PREREGISTERED（完整模型调用前）。结果运行后写入本文件与 `REPORT.md`。**
**没有真实人类评审；本目录是 LLM 敏感性分析与未来外部人审协议（SPEC_ONLY），不是人类金标准、不是官方成绩、不改旧核心/旧结果。**

## 先看

- [experiment_spec.md](experiment_spec.md) — 预注册规范：19 条候选级漏网、17 任务去重、run 级/任务级分母、三模型盲审、A/B/C 规则、一致率/多数票、限制。
- [preregistration_manifest.json](preregistration_manifest.json) — 提示、盲审数据、分母、模型 manifest、runner/analyzer 的 SHA-256 与调用计划。
- [external_human_blind_review_SPEC_ONLY.md](external_human_blind_review_SPEC_ONLY.md) — 未来 2 位外部审核者协议（20–30 条、双盲独立、背景/同意/耗时）；**未执行**。
- [author_internal_audit_NON_EXTERNAL.md](author_internal_audit_NON_EXTERNAL.md) — 作者内部审计只用于 visible 测试/迭代，**非对外证据**；未填写，不进入本结果。

## 输入/评审模型

- 盲审数据：[blind_items.json](blind_items.json)（仅 `problem_statement` + `candidate_code` 两个内容块；不含 benchmark 名、题号、来源模型、seed、概率、测试或标签）。`blind_mapping.json` 仅用于分析，不进入提示。
- 三款本地开源权重、跨厂商模型：Qwen2.5-Coder-7B（Alibaba）、Gemma-2-2B-IT（Google）、Phi-3.5-mini-instruct（Microsoft）；不含 DeepSeek（selector 厂商）、OpenAI/Meta（错误候选来源厂商）。完整来源/哈希/许可见 [models_manifest.json](models_manifest.json)。
- 固定提示与 JSON schema：[prompts/prompt_template.json](prompts/prompt_template.json)；**实际调用前已冻结并提交**。
- 3 模型 × 19 题 × 2 种题面/代码顺序 × 2 个 seed = **228 calls**；原始输出留档于 `results/raw/<model_id>.jsonl`。
- 所有模型都是本地 CPU 推理；无外部检索；不是 OpenAI/Anthropic/Google 的托管前沿 API。

## 关键限制

- **无真实人类评审**；作者审计表未填；作者内部审计不是外部证据。
- 19 个候选级漏网含 17 个唯一任务；19 不等于 19 次 run。run 级/任务级分母见 [denominators.json](denominators.json) 与报告。
- 公开题面可能在预训练数据中，无法完全排除 benchmark 污染；暴露的词只在固定 instructions 中，不含 benchmark 名/题号/来源/seed/概率。
- LLM 结果只是这三款本地模型在本提示下的敏感性分析，不是人类金标准、不能外推到前沿模型、生产、全量 benchmark 或官方成绩。
- 旧核心/旧结果不改；`core_hash_before.json` 与运行后的 `core_hash_after.json` 对比证明。

## 运行后文件

见 `results/`、`REPORT.md`（运行后由分析脚本生成/填写）、`core_hash_after.json`。
