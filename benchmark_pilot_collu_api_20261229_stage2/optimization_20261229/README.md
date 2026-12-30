# 优化包 · 2026-12-29

**目标：** 把阶段二的评测证据变成面试官/模型策略团队能快速理解的决策材料。**不新增模型调用、不改实验结果、不代填作者审计或冒充真人复核。**

## 先看哪个

1. **[ONE_PAGE_DECISION_MEMO.md](ONE_PAGE_DECISION_MEMO.md)** — 一页纸：问题、方法、四个关键数字、边界、建议下一步。
2. **[precision_review_budget_20261229.png](figures/precision_review_budget_20261229.png)** — 一张图：同复核预算的 precision、I1 的复核负担与误收、成本临界比值。
3. **[COST_DECISION_ANALYSIS.md](COST_DECISION_ANALYSIS.md)** — 成本/人工复核假设下的盈亏平衡分析；说明为什么“更准”不等于“生产划算”。
4. **[60S_PITCH_AND_PRACTICE.md](60S_PITCH_AND_PRACTICE.md)** — 20/60 秒参考口述，以及作者必须亲自完成的自查清单（留白）。
5. **[RESUME_BLURB_PROPOSALS.md](RESUME_BLURB_PROPOSALS.md)** — 简历/作品集措辞提案；只作备选，未写入现行简历。

## 核心公式（只做条件分析）

忽略自动接受的速度价值、把“全部人工”当作无漏检的理想对照：

```
I1 成本 = R·c_r + W·c_fa
全人工成本 = N·c_r
I1 更便宜 ⇔ c_fa / c_r < (N − R) / W
```

四个操作点的临界值：旧 75 Pro **11.3**、旧 75 Flash **44.0**、新分片 Pro **20.1**、新分片 Flash **107.2**。它们不是实际人审成本，不能推出节省金额或生产上线。

## 状态

| 项 | 状态 |
|---|---|
| 一页纸决策备忘 | DONE（基于既有冻结结果） |
| 同复核预算对比图 + 复核负担/误收 | DONE（由 `summary_metrics.json` 派生） |
| 成本/决策盈亏平衡分析 | DONE（假设性） |
| 60 秒参考口述 + 作者练习卡 | DONE（仅参考稿；作者口述仍未完成） |
| 作者审计表（19 L + 12 R） | **作者待填写** |
| 作者 5 问 + 阶段二追加 3 问口述 | **作者待口述（0/5 + 0/3）** |
| 小规模真人复核 | **未开始**，需要真实审核者与同意/计时；当前无真人数据 |
| 新实验（模型/基准/提示） | 暂缓：当前瓶颈是定位、人审和成本校准，不是更多点估计 |

## 复现

```powershell
# 需要工作区 .v3deps（matplotlib）
python make_decision_figure.py
```

输入：[cost_decision_table.json](cost_decision_table.json)；派生方法见 [COST_DECISION_ANALYSIS.md](COST_DECISION_ANALYSIS.md)。

## 不要做

- 不要把 I1 的 95%/99% precision 说成整体准确率、生产精度或人工验证精度。
- 不要把 95%/99% 说成独立确认或真实正确率；错误候选由最终同一套官方完整测试筛选（hidden 也参与构造），标签与候选构造不独立。
- 不要把新旧两轮数据合并分母、说成同难度复制。
- 不要用“误收代价/复核代价”的临界值编造实际节省金额或上线决策。
- 不要在未完成作者审计/口述前，对外写成“作者已掌握/已人审确认”。
- 不要继续堆新模型/新基准来掩盖定位问题；先完成一页纸、作者审计和真人小样本复核。
