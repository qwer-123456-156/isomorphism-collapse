# 如何确认这些结果

这里区分三种“确认”，不要混在一起：

1. **数值/文件一致性检查**：可以自动验证，不需要相信叙述。运行本目录的 `verify_saved_claims.py`。  
2. **人工确认修复是否可接受**：需要你逐项判断。先读 [SEMANTIC_DECISIONS.md](SEMANTIC_DECISIONS.md)，再在 [author_review_form.csv](author_review_form.csv) 的 `your_decision` / `your_notes` 列填写。  
3. **独立验证**：需要没有参与本轮工作的人或独立模型另做预注册复核；我无法代替，之前也没有做到。

## 1. 最短的技术确认（无需 API，约几秒）

在本工作区运行：

```powershell
$py = 'C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py 'C:\Users\21182\Documents\deepseek-harness\default-workspace\isomorphism_collapse\author_confirmation_20261230\verify_saved_claims.py'
```

它会检查：

- 原 fresh holdout 的数据、测试、记录哈希和关键计数；
- 接口归一化、顺序平衡、契约修复试点的关键数字；
- 预注册协议/规则文件的哈希；
- 文件之间的计数一致性。

全部 PASS 只证明“保存的产物和我报告的数字一致”，**不证明语义修复正确**，也不替代人审。

## 2. 重算，而不是只读摘要（可选）

下面脚本都不调用 API，只从保存的原始记录和本地测试标签重算：

```powershell
$py = 'C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py 'C:\Users\21182\Documents\deepseek-harness\default-workspace\isomorphism_collapse\collu_fresh_holdout_20261230\audit_fresh_holdout.py'
& $py 'C:\Users\21182\Documents\deepseek-harness\default-workspace\isomorphism_collapse\collu_interface_normalization_20261230\run_repair_sensitivity.py'
& $py 'C:\Users\21182\Documents\deepseek-harness\default-workspace\isomorphism_collapse\collu_order_balanced_20261230\analyze_order_balance.py'
& $py 'C:\Users\21182\Documents\deepseek-harness\default-workspace\isomorphism_collapse\collu_contract_pilot_20261230\analyze_contract_pilot.py'
```

这些会覆盖对应分析输出文件，但输入和原始数据不变；`run_repair_sensitivity.py` 约需 1–2 分钟，其余更快。  
**不要为了确认数字重跑生成/选择 API 调用**：那会重复花费，且不必要；所有原始记录已留存。

## 3. 你必须自己做的内容判断

真正需要作者判断的是下面这些语义选择，而不是我报的 98–100% 某个数字：

- 哪些题面歧义按哪一种解释固定；
- 哪些测试失败应视为测试 bug，而不是候选 bug；
- 是否接受接口、返回表示、负数边界、舍入/容差、零基索引等约定；
- 是否接受把 `mbpp/743` 排除，及未来怎样处理它的测试不一致。

重点看 [SEMANTIC_DECISIONS.md](SEMANTIC_DECISIONS.md) 的 **需要你明确决定** 项；其余机械修复可以在 [author_review_form.csv](author_review_form.csv) 逐行确认。  
`author_review_form.csv` 包含 36 个零通过题；`your_decision` 可填 `accept`、`revise` 或 `reject`。其中 `mbpp/743` 默认建议是 `exclude`，也请明确确认。

回传方式：

- 最省事：逐项在 CSV 填完后告诉我文件已更新；或
- 直接给我一句确认/修改清单，例如：“35 题修复全部接受；743 排除；137 不要按 2 位小数，改为不检查舍入；……”。

**在收到你的明确决定之前，不应把这些修复称为“已由作者确认”，更不能称为独立人审或确认性 benchmark。**

## 4. 目前哪些事仍然没有确认

- 没有外部人工盲审；
- 没有 Kimi/Qwen 云端或其他外部模型的独立复验；
- 契约修复试点的候选生成/选择都在 DeepSeek 内完成；
- 候选池接近天花板，不能用来证明选择器在困难候选上的能力；
- 原 fresh holdout 主结果仍是旧的 official 标签结果，没有被这些 follow-up 替换。
