# 项目委托方确认后的严格契约与标签

**状态：** COMPLETE（事后应用项目委托方签字确认；非独立人工审核、非确认性验证）。  
**日期：** 2026-12-30。  
**范围：** fresh holdout 中 35 个已确认修复题；`mbpp/743` 按确认排除。  
**性质：** 严格回放冻结候选与选择记录，重新计算标签和指标；**本轮没有调用任何模型 API**。

## 结果摘要

- 35 题最终契约：13 个 `bool`、17 个 `int`、3 个数值非 bool、1 个“二元整数 tuple 或 None”、1 个 `"Even"/"Odd"` 字符串。  
- 旧 35 题 88 个候选：严格规则下 hidden 通过 **40/88**、visible 通过 **47/88**；与旧 L3 相比，18 个候选改变，14 个 hidden pass 丢失，18 个 visible pass 丢失。  
- 旧候选新增 3 个零通过题：**`mbpp/737`、`mbpp/787`、`mbpp/794`**。  
- 契约试点新生成的 32 题 90 个候选：strict 与 L3 标签**完全一致**，85 个 hidden 通过、86 个 visible 通过，仍无零通过题。  
- 35 题旧候选的严格平衡结果：V4-Pro B1/coverage/precision = **67.05% / 69.32% / 95.08%**；Flash = **70.08% / 73.48% / 93.81%**。  
- 候选池回归：新生成 90 个候选的平衡选择指标不变，V4-Pro **98.89%** B1、Flash **99.63%** B1，precision 均 100%。  
- 附带 119 题事后视图（743 排除；35 题 strict；其余 84 题沿用冻结 official 标签）：原始顺序 B1/coverage/precision 为 Pro **77.03% / 77.03% / 96.36%**、Flash **81.23% / 82.35% / 96.60%**；平衡顺序为 Pro **77.29% / 78.14% / 96.29%**、Flash **80.43% / 81.16% / 96.43%**。该视图是事后标签敏感性，不是新的确认性 benchmark。

## 最终规则的关键点

- 旧 L3 的 L2/L2b 类型转换不再是最终规则。严格适配器先检查原生返回类型，再仅为保留原断言做显示表示映射。  
- `bool` 任务先检查 `type(result) is bool`；`int` 任务拒绝 `bool` 和列表；数值任务拒绝 `bool`；`mbpp/160` 只接受二元整数 tuple 或 `None`；`mbpp/781` 只接受字符串并由测试要求 `"Even"` / `"Odd"`。  
- `mbpp/620` 不接受列表代替大小；`mbpp/781` 不接受 `bool` 或整数除数个数；`mbpp/737`、`mbpp/794` 不接受 regex match/list。  
- 仅有三个测试调整：`mbpp/137` 绝对容差 0.005、`mbpp/626` 删除未定义的负数 hidden 用例、`mbpp/742` 使用 `rel_tol=abs_tol=1e-12`。  
- `mbpp/743` 排除；没有伪造修复。  

## 文件

- [完整报告](REPORT_20261230.md)
- [最终严格契约](strict_contracts.json)
- [严格评测器](strict_eval.py)
- [旧候选题严格标签](results/old_candidate_labels.csv)
- [生成候选题严格标签](results/generated_candidate_labels.csv)
- [严格与 L3 选择指标](results/metrics_strict_vs_L3.csv)
- [旧候选标签变化](results/label_changes_old.csv)
- [指标汇总 JSON](results/metrics_strict_vs_L3.json)
- [一致性校验器](verify_strict_results.py)
- [严格产物 manifest（输入/分析/输出哈希）](strict_manifest.json)
- [项目委托方确认记录](../author_confirmation_20261230/CONFIRMATION_RECORD.md)

## 边界

这是**项目委托方（用户）签字确认**后的严格应用，不是 MBPP 原始出题作者确认，也不是独立人工盲审。严格标签是事后重算；旧候选是旧契约下生成的，退化主要反映契约变化；新候选池接近全对，不能证明选择器泛化。仍没有 Kimi/Qwen 云端或其他外部模型复验。
