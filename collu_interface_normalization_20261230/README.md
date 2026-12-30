# 测试接口/表示归一化敏感性（事后）

**状态：** POST_HOC_SENSITIVITY；不是新 benchmark、不是独立确认、不是人工审查。  
**日期：** 2026-12-30。  
**协议：** [POST_HOC_PROTOCOL](PROTOCOL_20261230.md)，结果前提交 `411d1b17`。  
**性质：** 只读原始 fresh holdout；不调用新模型、不重跑选择器，只修测试侧接口/表示并重算标签。

## 摘要

- 最保守的 API 修复（函数名、冗余长度参数）已把 36 个零通过题降到 **13**，coverage 从 **57.50/61.67%** 升到 **72.78/76.67%**，precision 为 **95.04/95.29%**（V4-Pro / Flash）。  
- 再做返回表示归一化，零通过题降到 **4**；加入两项有争议的语义表示后仍为 4；再做三处测试精度/边界修复后只剩 **`mbpp/743`**（测试本身不一致，未修）。  
- 宽修复（L3）下 coverage 为 **81.94/86.94%**，precision 为 **94.58/95.85%**；这些是原 top-1 选择在新标签下的重算，**不是**新的选择员实验。  
- 结果强烈提示：原低 coverage 和大量零通过题的主要来源之一是测试/题面接口，不是选择器本身；但修复规则是事后作者判断，不能取代原主结果或作为确认性证据。

## 文件

- [完整报告](REPORT_20261230.md)
- [协议](PROTOCOL_20261230.md)
- [逐题规则](repair_rules.json)
- [输入 manifest](repair_manifest.json)
- [分析脚本](run_repair_sensitivity.py)
- [逐题结果 CSV](results/repair_task_labels.csv)
- [逐候选结果 CSV](results/repair_candidate_labels.csv)
- [总体结果 JSON](results/repair_sensitivity_summary.json)

## 明确没做

- 没有新模型调用，没有 Kimi/Qwen 或任何外部模型复验。  
- 没有重跑选择器、没有新的 seed、没有顺序平衡实验。  
- 没有人工盲审或人工签字。  
- 没有修改原 fresh holdout 的数据、标签或结果；原始主结果不变。
