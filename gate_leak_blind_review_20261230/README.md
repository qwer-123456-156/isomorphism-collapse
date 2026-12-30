# Collu-Bench 门漏网盲审与多 LLM 敏感性分析（2026-12-30）

**状态：DONE。** 完整结果见 [REPORT.md](REPORT.md)。  
**没有真实人类评审；本目录是 LLM 敏感性分析与未来外部人审协议（SPEC_ONLY），不是人类金标准、不是官方成绩、不进入 core/Atlas、不改旧核心/旧结果。**

## 结果速览

- **样本/调用：** 19 个 candidate-level 门漏网候选，去重后 17 个唯一任务；3 个本地开源权重、跨厂商模型 × 19 × 2 种题面/代码顺序 × 2 个 seed = **228 次调用**（228 有记录，227 valid）。
- **主分类（预注册）：**
  - candidate-level：**A=0，B=15，C=4**；
  - task-level（保守汇总）：**A=0，B=14，C=3**。
  - A 为空，未触发“补 visible 断言”；B 留争议；C 仅触发“检查 hidden 题面/测试公平性”，不等于 hidden 不公平。
- **C 候选（4 个）：** B01/L01（`humaneval/65`）、B06/L03（`humaneval/91`）、B14/L13（`mbpp/244`）、B18/L18（`mbpp/769`）；对应 3 个 C 任务。完整 C 表与解释在报告中。
- **一致性：** 两两模型 exact agreement 47.37%–54.67%；模型内顺序交换 52.63%–72.97%，换 seed 47.37%–81.08%。本地小模型之间及模型自身均不稳定，不能当人类真值。
- **次要 pooled majority（post hoc）：** satisfies 9、split 7、violates 3。pooled-violates 为 B04/L10（`mbpp/9`）、B07/L14（`mbpp/260`）、B17/L08（`humaneval/154`）；只是后续审核线索，不是主分类 A。
- **格式限制：** Qwen 41 个 satisfies 的 `reason` 为空；Gemma 8 个 satisfies 的 `reason` 为空、4 个非 violation 带非空字段；Phi 有 1 个解析失败（B08，`code_first`/seed 20261230）。按预注册不重采样。事后 strict-output 过滤下 19 项全 B，仅作格式敏感性，不替代主分类。
- **人审状态：** 外部 2 人盲审协议是 **SPEC_ONLY，未联系人员、未收集真人数据**；作者内部审计未执行、表仍为空且是非对外证据。**当前没有真实人类评审。**

## 先看

- [REPORT.md](REPORT.md) — 结果报告：分母、主分类、C 清单、一致率/稳定性、格式审计、限制与文件索引。
- [experiment_spec.md](experiment_spec.md) — 预注册规范与规则。
- [preregistration_manifest.json](preregistration_manifest.json) — 预注册文件/提示/盲审数据/模型/runner/analyzer SHA-256 与 228 次调用计划；预注册提交为 `f27f90d46d1fef6b0018a3382bfcca0ba8be0e72`。
- [blind_items.json](blind_items.json) / [blind_mapping.json](blind_mapping.json) — 前者是模型唯一数据源（仅题面+候选代码），后者只用于分析，不进入提示。
- [denominators.json](denominators.json) — candidate / task / model-run 三层分母与去重。
- [models_manifest.json](models_manifest.json) — Qwen2.5-Coder-7B（Alibaba）、Gemma-2-2B-IT（Google）、Phi-3.5-mini-instruct（Microsoft）的本地权重 SHA、来源与许可；不含 DeepSeek/OpenAI/Meta。均为本地 CPU 推理，不是托管前沿 API。
- [external_human_blind_review_SPEC_ONLY.md](external_human_blind_review_SPEC_ONLY.md) — 未来 2 位外部审核者协议（20–30 条、双盲独立、背景/同意/耗时）；**未执行**。
- [author_internal_audit_NON_EXTERNAL.md](author_internal_audit_NON_EXTERNAL.md) — 作者内部审计只用于 visible 测试/迭代，**非对外证据**；未填写，不进入本结果。

## 结果、原始输出与完整性

- 原始输出：`results/raw/<model_id>.jsonl`（完整 raw output、parse 结果、错误、usage、耗时与参数）。
- 汇总：[results/review_analysis.json](results/review_analysis.json) · [results/pairwise_agreement.json](results/pairwise_agreement.json) · [results/category_table.csv](results/category_table.csv) · [results/task_category_table.csv](results/task_category_table.csv) · [results/split_examples.md](results/split_examples.md) · [results/posthoc_sensitivity.json](results/posthoc_sensitivity.json)
- 完整性：[core_hash_before.json](core_hash_before.json) · [core_hash_after.json](core_hash_after.json)。同一范围（`isomorphism_collapse/` 排除本目录与缓存）前后均 **655 文件**，文件树哈希均为 `c1e87d8538240fdc83ac857e2bfea2e40c26238ba101f9e57b866a4fa8ea777d`，新增/删除/修改均为 0。

## 关键限制

- **无真实人类评审**；外部人审未执行；作者内部审计表未填、不是外部证据。
- 19 个候选级漏网对应 17 个唯一任务；19 不是 19 次 run。run 级与任务级分母见报告与 `denominators.json`。
- 盲审输入已剥离 benchmark 名、题号、来源模型、seed、概率、测试与标签，但公开题面/函数名可能出现在预训练中，无法排除污染。
- 结果仅说明这三款本地小模型在本固定提示、本小样本上的敏感性；不是准确率、不是人工验证、不是生产/全量/官方成绩，不能外推到前沿模型或其他提示。
