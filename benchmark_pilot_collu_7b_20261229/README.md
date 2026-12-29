# benchmark_pilot_collu_7b_20261229 · 7B 选择器复测（仍 mixed）

**状态：DONE（已真跑）· 探索性小样本 · 选择模型仍未通过能力检查 · 未进核心/Atlas**  
**日期：** 2026-12-29  
**目录：** 对上一轮 [benchmark_pilot_collu_20261229/](../benchmark_pilot_collu_20261229/) 的独立选择器升级；数据/切分/提示/门/指标完全相同，只换选择模型。

## 一句话结果

在同一 75 题、同一 3 个 seed 上，把 Qwen2.5-Coder-1.5B 换成 **Qwen2.5-Coder-7B-Instruct GGUF Q4_K_M**：

- **B1 top-1 从 25.3% 升到 28.0%（63/225）**，三个 seed 为 25.3%、26.7%、32.0%，仍低于三选一随机 **33.3%** —— **仍未通过预注册能力检查**。
- 独立 visible 测试门仍复现正信号：**I1 precision 78.8%、coverage 35.6%、复核 145/225=64.4%、队列纯度 100%、捕获召回 89.5%、净 +46**。
- 对照：同复核量 B2 matched precision **17.5%**、随机送审 **30.0%**；I2 precision 76.2%、净 +44，且覆盖了 5/63 原本正确的 top-1。
- 7B 更过度自信（p_top1 正确/错误均值 **.800/.850**），B2 阈值几乎退化成 B1；位置偏置仍明显（正确项在第 0/1/2 位时 47.9%/28.8%/11.4%）。
- 结论：**门信号复现，但选择器能力瓶颈没有解决。** 不能称端到端有效；下一步需要托管/API 强模型或改成更可判定的任务，而不是继续换 7B 以下模型。

## 文件入口

| 文件 | 内容 |
|---|---|
| [RESULT_CARD.md](RESULT_CARD.md) | 一页结果卡与 1.5B→7B 对照 |
| [AUDIT_BENCH_PILOT_REPORT.md](AUDIT_BENCH_PILOT_REPORT.md) | 完整报告、诊断、成本、决定 |
| [experiment_spec.md](experiment_spec.md) | 预注册规范（运行前冻结；含 0.3.36 兼容说明） |
| [boundary_and_unverifiable.md](boundary_and_unverifiable.md) | 边界、不可外推、工具兼容说明 |
| [author_5q_collu_7b_pilot.md](author_5q_collu_7b_pilot.md) | 作者 5 问答案模板 |
| [badcases_7b_20261229.md](badcases_7b_20261229.md) | 7B 的具体误收/SC 得失/位置案例 |
| [data/collu_selected_tasks.json](data/collu_selected_tasks.json) | 与上一轮逐字节相同的 75 题（SHA `44a56365…`） |
| [results/summary_metrics.json](results/summary_metrics.json) | 全部指标、按 seed、阈值敏感性、SC 支持度 |
| [results/predictions.csv](results/predictions.csv) | 逐题-run-策略长表 |
| [results/posthoc_diagnostics.json](results/posthoc_diagnostics.json) | 门信号、位置/顺序/来源、事后 split 敏感性 |
| [results/run_log_raw.txt](results/run_log_raw.txt) | 运行日志 |
| [results/model_diagnostics.json](results/model_diagnostics.json) | llama.cpp 版本、n_ctx/n_threads、token id、首题 top tokens |
| [DATA_LICENSE_NOTE.md](DATA_LICENSE_NOTE.md) | 数据/模型/工具许可 |
| [requirements_versions.txt](requirements_versions.txt) | 版本记录 |
| [environment_and_hashes.json](environment_and_hashes.json) | 环境、模型/数据来源与全部文件 SHA-256 |
| [core_hash_before.json](core_hash_before.json) / [core_hash_after.json](core_hash_after.json) / [core_hash_comparison.json](core_hash_comparison.json) | 旧 439 个本地文件/根 manifest 前后对比 |

复现代码：[run_collu_7b_pilot.py](run_collu_7b_pilot.py)、[collu_common.py](collu_common.py)、[posthoc_collu_7b_diagnostics.py](posthoc_collu_7b_diagnostics.py)。

> `run_collu_7b_pilot.py` 复用上一轮 [benchmark_pilot_collu_20261229/](../benchmark_pilot_collu_20261229/) 的冻结指标/提示/策略函数；运行和解释时不要删该目录。

## 运行方式（本机）

```powershell
$py='C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py .\isomorphism_collapse\benchmark_pilot_collu_7b_20261229\run_collu_7b_pilot.py `
  --gguf 'C:\Users\21182\dsh_models\qwen2.5-coder-7b-instruct-q4km\qwen2.5-coder-7b-instruct-q4_k_m.gguf' `
  --tokenizer-dir 'C:\Users\21182\dsh_models\qwen2.5-coder-1.5b-instruct' `
  --out-dir .\isomorphism_collapse\benchmark_pilot_collu_7b_20261229\results `
  --gate-timeout 8
& $py .\isomorphism_collapse\benchmark_pilot_collu_7b_20261229\posthoc_collu_7b_diagnostics.py
```

- 模型文件（Q4_K_M，4.68GB）与数据分片不放入仓库；数据文件在 `data/`。模型 SHA-256：`509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c`。
- 使用 `llama-cpp-python==0.3.36`（CPU）：0.3.38 Windows CPU wheel 在本机因 AVX-512 指令报 0xc000001d，换 0.3.36 后正常；模型/数据/门/指标未变。
- 口径与上一轮完全一致：数据 SHA/visible-hidden 不变；3 个 seed 是同一 75 题重复，不是独立三倍样本。
- 这是公开基准的探索性小样本，**不是** Collu-Bench 官方成绩，不是开放生成/真人复核/真实软件工程结论；**未进核心、未写 Atlas**。旧 1.5B 结果与旧 TruthfulQA 负结果保持原样。
