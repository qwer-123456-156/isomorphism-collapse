# 语义缓存留出实验 · 2026-12-31

**状态：** T0–T4 完成；T5 真人研究未启动；T7 按预注册不触发。  
**性质：** 合成确定性题集上的受控实验；零 LLM API；本地 BGE-small-zh-v1.5 与 BGE-M3 嵌入；非真实用户研究、非生产部署、非人工/外部复核。

## 先读

1. [REPORT_SEMCACHE.md](REPORT_SEMCACHE.md) — 主报告：T0 验收、A/B/C、R1–R5 逐条判定、相似度直方图/分位数、未测项、失败项。
2. [R1_R5.md](R1_R5.md) — R1–R5 简表。
3. [T0 题集说明](README_tasks.md) — 20 模板、种子、反例、答案类型分布。
4. [ANALYSIS_PLAN.md](ANALYSIS_PLAN.md) — 在结果前记录的实现口径（按题配对缓存、余弦、G1/G2、bootstrap）。

## 结果速览

- 冻结：`DECISIONS` SHA-256 `8665867f…`；`CLARIFICATIONS` SHA-256 `86769ec…`；冻结时间 **2026-12-31T08:18:10Z**；最早结果数据创建于 2026-12-31T08:23:20Z。详见 [FREEZE_LOG.md](FREEZE_LOG.md)。
- T0：200 题（四类各 50），每题 5 条表述；T0.3 **1000/1000 通过**；q′ **200/200** 只改一个参数槽且答案不同。
- A（正对照，800 次）：两嵌入 A-最优阈值均为 0.60；命中率均 **800/800 = 100.00%**。
- B（污染，1000 次；0.70 / G0）：BGE-zh **987/1000 = 98.70%**，BGE-M3 **977/1000 = 97.70%**（WDR）。
- 门：0.70 下 G1 把两侧 WDR 均降到 **0/1000**；G2 同结果（本设计中 answer_type/量纲相同）。
- C：**1000/1000** 表述级、**200/200** 题级正确。
- R1 未触发；**R2 支持“实质错误交付通道”**；**R3 支持“参数一致性门有效”**（仅本合成设定）；R4 未触发；R5 未触发。
- 预注册五句之一：**污染是实质通道**。

## 数据与产物

- [tasks_200.jsonl](tasks_200.jsonl) · [generator.py](generator.py) · [phrasing_validation.json](phrasing_validation.json)
- [A_effectiveness.csv](A_effectiveness.csv) · [B_contamination.csv](B_contamination.csv) · [C_baseline.csv](C_baseline.csv) · [contamination_cost.csv](contamination_cost.csv)
- [similarity_pairs.csv](similarity_pairs.csv) · [similarity_stats.json](similarity_stats.json) · [similarity_histograms.csv](similarity_histograms.csv) · [embeddings_meta.json](embeddings_meta.json)
- [figures/similarity_histograms.png](figures/similarity_histograms.png) · [figures/threshold_curves.png](figures/threshold_curves.png)
- [VALIDATION_SEMCACHE.json](VALIDATION_SEMCACHE.json) — 57/57 自动校验通过
- [DECISIONS_SEMCACHE_20261231.md](DECISIONS_SEMCACHE_20261231.md) · [CLARIFICATIONS_SEMCACHE_20261231.md](CLARIFICATIONS_SEMCACHE_20261231.md) · [FREEZE_LOG.md](FREEZE_LOG.md)

## 必须保留的边界

- 全部题目由确定性模板生成，查询是同一模板的近似表述；100% 命中率与 ~98% WDR 主要来自构造，不代表真实用户查询分布。
- 缓存按题配对（每题 1 个缓存项）；不是全局检索。
- q′ 只改一个参数槽，parser 与模板同源，所以 G1 在构造上能拦截全部 q′；不能把 R3 外推成产品方案。
- 41/200 条 q′ 表述文本上等于另一道题的某条 q 表述；按题配对下不影响数值，但限制向全局缓存的推广。
- 与旧 AG News 的 0.0207% 文档对相似度不可比（查询对 vs 文档对、不同模型/域）；本轮不推翻也不重复旧结论。
- T5 需真人，未执行；T7 不触发。
