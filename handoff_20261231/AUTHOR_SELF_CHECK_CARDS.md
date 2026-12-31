# 作者自检卡（作者待口述）

**状态：** **全部 `[作者待口述]`；没有填写，没有录音，没有通过。**  
**使用规则：** 每题必须由作者本人用大白话解释；AI 可以留下材料线索，但不能代答，也不能把本文件当成作者已掌握。答不上来的题记为 `[作者学习项]`。作者口述/书面复述通过后，才可对外称“已掌握”。  
**数字说明：** 本卡只使用仓库中可追溯的真实数字；没有来源的教学假设数字不得写成实测。

## 1. 三口径手算：全尝试 / 已接受条件 / 负例内部

**题目：** 用旧 API 75 题 pilot 的 V4-Pro 数字，说明三个误收率分别是什么分母、为什么不能混用：11/225、11/124、11/112；再用 Flash 的 3/225、3/132、3/96 复述一遍。

**作者回答：**

```text
[作者待口述]
```

**必须能说清：** 全尝试分母包含所有尝试；已接受条件分母只含被接受的尝试；负例内部只含原本 top-1 错误的尝试。不要把它们说成同一个“错误率”。参考材料：`benchmark_pilot_collu_api_20261229/RESULT_CARD.md`、`author_5q_collu_api_pilot.md`。

## 2. 为什么 B2 置信度阈值失效，ECE/Brier 说明了什么？

**题目：** 解释 B2（`p_top1 ≥ 0.50`）为什么在旧 API 75 题上几乎不设防；旧 API pilot 中 V4-Pro/Flash 的平均置信、实际正确率、Brier、ECE 是多少，为什么“高置信”不能替代独立测试/验证？

**作者回答：**

```text
[作者待口述]
```

**材料线索（不是答案）：** `benchmark_pilot_collu_api_20261229/RESULT_CARD.md` 的校准段；1.5B/7B pilot 中 B2 在两个方向上失效的记录。必须说清“没有校准的置信分数不能当概率真值”，以及 ECE 低/高分别意味着什么。

## 3. Collu-Bench：93–98% 条件 precision 与 coverage、36 个零通过题

**题目：** 为什么不能说“系统读到 93–98% 的正确率”？请分别说出 fresh 120 的 precision/coverage、36/120 零通过题的分布（全部 MBPP 吗？）以及它为什么不能与旧 160 题构造池的 95.01%/99.07% 直接比较。

**作者回答：**

```text
[作者待口述]
```

**材料线索：** 93.72%/95.05% 是 fresh 120 的条件 precision；旧 160 题构造池的 95.01%/99.07% 是不同任务池/构造条件；coverage 为 57.50%/61.67%；零通过题 36/120 全为 MBPP。参考 `collu_fresh_holdout_20261230/REPORT.md`。

## 4. ClassEval：77% 条件 precision、27/87 零通过、27/133

**题目：** 用分母说清 ClassEval 的 77.68%/77.12% 是什么；27/87 零通过题与 zero-pass acceptance 37.92%/42.50% 的关系是什么；27/133 个 public 通过候选 private 失败意味着什么、不意味着什么？

**作者回答：**

```text
[作者待口述]
```

**材料线索：** `classeval_fresh_holdout_20261230/REPORT_20261231.md`。必须说清 precision 的条件分母、zero-pass acceptance 的分母是 240 次对应题尝试，不是全部 771 次，也不是“模型生成正确率”。

## 5. gate-leak 为什么不是严格盲审？A=15/B=4/C=0 的最小结论是什么？

**题目：** 解释 payload-blind / context-exposed agent-mediated review 的含义；114/114 有效、A=15/B=4/C=0 能支持什么、不能支持什么；为什么本地小模型轮的 A=0/B=15/C=4 不能当作“人工确认”。

**作者回答：**

```text
[作者待口述]
```

**材料线索：** `gate_leak_frontier_review_20261230/SUMMARY_AND_BOUNDARIES.md`、`EXTERNAL_AUDIT_BRIEF.md`。必须提到：没有独立人审；模型默认参数/上下文未严格隔离；样本是旧已知漏网，不是随机抽样；模型一致分类 A/B/C 不是 ground truth。

## 6. T=1 修订为什么不算挑参数？

**题目：** 请分开说明两处不同修订：旧 API pilot 的 temperature=0 → 1.0（logprobs 退化）；ClassEval Kimi 的 0.8 → 1.0（provider 限制）。为什么这些修订不是“看到结果后挑参数”？它们的边界在哪里？

**作者回答：**

```text
[作者待口述]
```

**材料线索：** `benchmark_pilot_collu_api_20261229/experiment_spec_amendment_01.md`、`classeval_fresh_holdout_20261230/amendments/AMENDMENT_01_KIMI_TEMPERATURE.md`。必须说清“发生在什么时点、改了哪一个参数、改了什么/没改什么、为什么不能外推到所有参数都合理”。

## 7. 代码与 AI 协作：你自己负责什么、能改哪一处？

**题目：** 哪些代码/分析/报告草稿是 AI 辅助完成的，哪些结论/签核/对外责任必须由你承担？如果发现错误，你能指出并修改哪一处，不能改哪一处？为什么“AI 写了十份文档”不等于“作者已经掌握/验证”？

**作者回答：**

```text
[作者待口述]
```

**材料线索：** 本交接、旧 `author_5q_*` 文件、`author_confirmation_20261230/README.md`。必须明确区分：AI 辅助起草/计算、作者最终判断与对外责任、独立评审者责任；不能把责任签字等同于完成自检。

## 8. 项目委托方签核与 61/61、43/43 检查到底证明了什么？

**题目：** 35 题 accept、`mbpp/743` exclude 是谁签的？为什么不是独立人审？`verify_saved_claims.py` 的 61/61、`verify_strict_results.py` 的 43/43 分别证明什么、不证明什么？

**作者回答：**

```text
[作者待口述]
```

**材料线索：** `author_confirmation_20261230/CONFIRMATION_RECORD.md`、`collu_author_confirmed_20261230/REPORT_20261230.md`。必须说清“数值/产物一致性检查”与“语义修复正确、独立复核”是两个层次。

## 9. ClassEval zero-pass 作者侧审计：27 题、80 候选、160 组

**题目：** 解释 27/80、160 组复执、0 标签不一致、11 direct conflict + 16 underspecified、76/80 共享共同阻塞分别说明什么；为什么这份审计不是独立人审，也不能把 27 题的结论外推到全部 87 题或原始 ClassEval 作者意图？

**作者回答：**

```text
[作者待口述]
```

**材料线索：** `classeval_zero_pass_audit_20261231/REPORT_20261231.md`、`results/task_audit.csv`、`results/audit_validation.json`。必须保留 3 个 Gemma 候选 inconclusive、1 个导入错误、以及只围绕共同 hidden 阻塞而非穷尽全部失败断言等未裁定范围。

## 10. 交接边界与下一步：什么能说、什么不能说、团队要补什么？

**题目：** 用你自己的话给出一条对外一句话总结，并列出当前最缺的 3 项团队资源；为什么不再在旧 75/120/87 池加变体？什么是“项目方签核/LLM 复核/一致性检查”，它们与独立人工复核、外部复现的区别是什么？

**作者回答：**

```text
[作者待口述]
```

**材料线索：** [ONE_PAGE_HANDOFF_SUMMARY.md](../ONE_PAGE_HANDOFF_SUMMARY.md)、[UNFINISHED_AND_TEAM_RESOURCE_NEEDED.md](../UNFINISHED_AND_TEAM_RESOURCE_NEEDED.md)。必须保留：无独立人工盲审、无外部复现、无时间隔离数据、无真实 LLM 长链、无生产/科研/芯片结论。

---

**再次提醒：** 本文件是待作者练习的卡片，不是已通过的自检记录。作者完成口述/书面复述前，对外只能写“作者自检未完成”。
