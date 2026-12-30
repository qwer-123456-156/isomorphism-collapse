# 候选呈现顺序循环平衡扩展

**状态：** COMPLETE（预注册 `3cc0c3d3`；每模型新增 474 次调用，全部成功）。  
**日期：** 2026-12-30。  
**目的：** 在原 fresh holdout 的 120 题上补齐候选顺序的循环移位，使每个候选在每个 presentation position 上等暴露，检验原结果和接口归一化覆盖提升是否依赖特定顺序。  
**范围：** 仅 DeepSeek `deepseek-v4-pro` / `deepseek-flash`；每模型 474 次额外调用；不改题目、候选、提示、测试或原始记录。  
**预算：** 每模型上限 ¥1.00。

详细设计见 [PROTOCOL_20261230.md](PROTOCOL_20261230.md)，结果见 [REPORT_20261230.md](REPORT_20261230.md)。

## 结果摘要

- 均匀暴露的候选顺序下，官方标签 B1/coverage/precision：V4-Pro **55.52% / 57.67% / 93.35%**，Flash **57.67% / 59.47% / 93.95%**；原始单顺序为 56.11% / 57.50% / 93.72% 和 60.28% / 61.67% / 95.05%。  
- 位置效应存在且方向相反：V4-Pro 偏向靠后位置，Flash 偏向靠前位置；top-1 并非顺序不变。
- 在接口归一化 L3 的 post hoc 标签下，平衡顺序 coverage 仍为 **84.05% / 85.97%**，precision 为 **94.29% / 95.40%**；覆盖提升不是原单顺序的偶然产物。  
- 额外成本 **¥0.4174695**，累计 **¥0.87453034**；未做人工盲审/外部模型。

## 文件

- [协议](PROTOCOL_20261230.md)
- [manifest](order_manifest.json)
- [完整报告](REPORT_20261230.md)
- [调用脚本](run_order_extension.py)
- [分析脚本](analyze_order_balance.py)
- [总体结果 JSON](results/order_balance_summary.json)
- [位置效应 CSV](results/order_position_effects.csv)
- [顺序稳定性 CSV](results/order_task_stability.csv)
