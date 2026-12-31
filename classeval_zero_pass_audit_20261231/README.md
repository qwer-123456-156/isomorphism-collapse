# ClassEval 零通过任务作者侧事后审计

**状态：** `AUTHOR_SIDE_POST_HOC_AUDIT_COMPLETE`；离线、零 API、无独立人工评审。  
**对象：** ClassEval 新留出实验 87 题中的 **27 道 zero-pass 任务**、80 个候选。

## 结果摘要

- 重跑 160 个 public/private 测试组；与冻结标签 **0 不一致**，80/80 个候选 private 仍失败。
- 27/27 题中，Qwen4 Max 与 Kimi K3.1 Pro 共享至少一个隐藏测试失败。
- 作者侧分类：**27/27 存在题面/测试歧义**，其中 **11 题直接契约冲突**、**16 题是题面未规定的隐藏要求**。
- 76/80 个候选共享共同隐藏阻塞；23/27 题全部可用候选都共享。
- 1 个候选是明确的导入错误（`ClassEval_39` Gemma 的 `import deque`）；3 个 Gemma 候选的额外失败未逐条语义归因。
- 这些是**作者侧、事后、非独立**的判断，不是原 ClassEval 作者裁定，也不是真人盲审；主指标和冻结标签均未改。

完整范围、证据与不能声称的边界见 [审计报告](REPORT_20261231.md)。先读 [审计协议](PROTOCOL_20261231.md)。

## 文件

- [审计协议](PROTOCOL_20261231.md) · [审计报告](REPORT_20261231.md)
- [逐题审计](results/task_audit.csv) · [逐候选审计](results/candidate_audit.csv) · [汇总 JSON](results/audit_summary.json)
- [失败证据 JSONL](results/failure_evidence.jsonl) · [原始测试输出目录](raw/)
- [自动校验](results/audit_validation.json) · [审计 manifest](audit_manifest.json)

主实验及主结果仍以 [ClassEval 留出实验](../classeval_fresh_holdout_20261230/REPORT_20261231.md) 为准。本目录不修改它。
