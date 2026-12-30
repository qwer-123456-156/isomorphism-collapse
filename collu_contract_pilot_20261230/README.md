# 契约修复开发试点

**状态：** COMPLETE（开发性试点；非确认性）。  
**日期：** 2026-12-30。  
**范围：** 35 个可修复零通过题；仅 DeepSeek V4-Pro/Flash；不调用外部模型。  
**性质：** 开发性、非确认性；不是人工审核，不是新 benchmark。

## 结果摘要

- 生成 140/140 个有效样本；测试无关候选池覆盖 32 题（3 题因去重后不足 2 个不同实现被剔除），池大小 2/3，共 90 个候选。  
- L3 修复标签下，90 个候选 85 个 hidden 通过；32 题无零通过题。  
- 候选位置等暴露的平衡选择：V4-Pro B1/coverage/precision = **98.89% / 98.89% / 100%**，Flash = **99.63% / 99.63% / 100%**；但 22/32 题的 3 个候选全对，选择区分度有限。  
- 顺序/位置效应仍明显；top-1 全顺序一致率仅 30.21% / 33.33%。  
- 生成成本 ¥0.1338523；选择成本 ¥0.47515842；合计 **¥0.60901072**。  
- 无人工审核、无外部模型；契约与测试是事后作者侧产物，不能当确认性结论。

## 文件

- [协议](PROTOCOL_20261230.md)
- [显式契约](contract_specs.json)
- [完整报告](REPORT_20261230.md)
- [候选池](results/candidate_pools.json)
- [生成质量 CSV](results/generation_quality.csv)
- [逐题结果 CSV](results/pilot_task_metrics.csv)
- [位置效应 CSV](results/pilot_position_effects.csv)
- [选择记录](results/selection)
- [分析汇总](results/pilot_summary.json)
