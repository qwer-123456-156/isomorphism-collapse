# 全新留出验证 · Collu-Bench shard 4 未用任务（120 题）

**状态：** DONE（预注册后运行；每模型 360 task-runs；测试执行 834/834 状态 ok；无人工盲审）。  
**日期：** 2026-12-30。  
**预注册 commit：** `bb3971cef3c339ccadd5dd8f23058bc6257ed085`。  
**性质：** 探索性小样本留出验证；不是新 benchmark、不是全量、不是官方成绩、不是真实世界正确率。

## 一句话

在**候选构造不看测试、允许 0/1/多个通过候选、visible 只做门控、hidden 只做最终评估**的 120 题上：

- I1 precision：V4-Pro **93.72%**（194/207），Flash **95.05%**（211/222）；
- I1 coverage：V4-Pro **57.50%**（207/360），Flash **61.67%**（222/360）；
- B1 hit：V4-Pro **56.11%**（202/360），Flash **60.28%**（217/360）；随机基线 46.39%；
- **36/120 题没有任何候选通过 hidden，全部是 MBPP**；这些零通过题上仍被接受 6/108 次（5.56%），均错误；
- 3 候选子集（38 题，37 MBPP）比 2 候选子集明显更难：B1 约 48–49%，precision 约 90%。

**这不能证明旧 95.01% / 99.07% 是真实正确率。** 这次出现了 36 道零通过题和 34 道多通过题；旧 160 题被固定构造成"一正确 + 两错误"。旧数字是构造条件下的自动接受 precision，不能外推。

## 设计

- 数据：Collu-Bench shard 4 中排除旧 75 题、旧新分片 160 题后剩下的未用任务；120 题 = 20 HumanEval + 100 MBPP。
- 候选：全部不同的 `model_output` + 一个确定性 `closest_gt` canonical；不按测试结果筛选；82 题为 2 候选，38 题为 3 候选。
- 测试：visible = floor(n/2)，hidden = 其余；visible 只给 I1 门，hidden 才是主标签；full 仅作敏感性。
- 选择器：`deepseek-v4-pro`、`deepseek-flash`；3 个新 seed；提示词允许"多个或没有候选满足"，不含测试和标签。
- 无人工盲审、无语义裁定；测试通过只是代理标签。
- 完整性校验：[results/validation_checks.json](results/validation_checks.json) 38/38 通过。

## 文件

- [实验规范](experiment_spec.md)
- [完整报告](REPORT.md)
- [预注册 manifest](preregistration_manifest.json)
- [数据](data/collu_fresh_holdout_120.json)
- [分析结果](results/summary_metrics.json)
- [逐题预测](results/predictions.csv)
- [测试标签](results/test_results.json)
- [选择器记录（V4-Pro）](results/deepseek-v4-pro/records_all.json)
- [选择器记录（Flash）](results/deepseek-flash/records_all.json)

**限制：** 不是新 benchmark，不是新候选来源（GPT-4o-mini / Llama3-8B 与旧 75 题相同），MBPP 占 100/120，HumanEval 仅 20 题；没有人工盲审；没有能力门槛；不写"哪个模型显著更强"。
