# 如何确认这些结果

**确认状态（2026-12-30）：** 项目委托方（用户）已在聊天中明确签字确认：35 题接受，`mbpp/743` 排除；总原则与逐项结果见 [CONFIRMATION_RECORD.md](CONFIRMATION_RECORD.md)。该确认者是项目委托方，不是 MBPP 原始出题作者，也不是独立第三方审稿人，因此这只是**签字确认**，不是人工盲审或确认性验证。  
下面第 1–2 节的自动检查与离线重算仍可用于审计；第 3 节记录已经完成的项目委托方语义确认。

这里区分三种“确认”，不要混在一起：

1. **数值/文件一致性检查**：可以自动验证，不需要相信叙述。运行本目录的 `verify_saved_claims.py`。  
2. **人工确认修复是否可接受**：需要项目委托方逐项判断。决定已记录在 [author_review_form.csv](author_review_form.csv)，并由 [CONFIRMATION_RECORD.md](CONFIRMATION_RECORD.md) 说明依据。  
3. **独立验证**：需要没有参与本轮工作的人或独立模型另做预注册复核；本项目尚未做到。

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

最终严格契约的离线重算见 [最终契约与严格标签报告](../collu_author_confirmed_20261230/REPORT_20261230.md)。

## 3. 已完成的项目委托方语义确认

项目委托方已经对下面这些语义选择作出决定，而不是依据我报的 98–100% 某个数字：

- 哪些题面歧义按哪一种解释固定；
- 哪些测试失败应视为测试 bug，而不是候选 bug；
- 是否接受接口、返回表示、负数边界、舍入/容差、零基索引等约定；
- 是否接受把 `mbpp/743` 排除，及未来怎样处理它的测试不一致。

总原则和逐项最终选择见 [CONFIRMATION_RECORD.md](CONFIRMATION_RECORD.md)，解释背景见 [SEMANTIC_DECISIONS.md](SEMANTIC_DECISIONS.md)。`author_review_form.csv` 包含 36 个零通过题：35 题 `accept`，`mbpp/743` 为 `exclude`；签字者为 `user (project owner) via chat`，日期 2026-12-30。  
`your_decision` 的可选语义仍为 `accept`、`revise` 或 `reject`；以后独立复核者应另建表单，不覆盖本次签字。

**本次确认只能称为“项目委托方签字确认”，不能称为独立人审、原始 MBPP 作者确认或确认性 benchmark。**

## 4. 仍未经独立确认的边界

- 没有外部人工盲审（本次签字是项目委托方确认）；
- 没有 Kimi/Qwen 云端或其他外部模型的独立复验；
- 契约修复试点的候选生成/选择都在 DeepSeek 内完成；
- 候选池接近天花板，不能用来证明选择器在困难候选上的能力；
- 原 fresh holdout 主结果仍是旧的 official 标签结果，没有被这些 follow-up 替换。
