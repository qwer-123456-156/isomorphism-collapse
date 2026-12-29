# benchmark_pilot_collu_20261229 · Collu-Bench 衍生代码候选接受试点（mixed）

**状态：DONE（已真跑）· 探索性小样本 · 选择模型未通过能力检查 · 未进核心/Atlas**  
**日期：** 2026-12-29  
**位置：** 独立目录 `isomorphism_collapse/benchmark_pilot_collu_20261229/`；旧 TruthfulQA 负结果和分母未动。

## 一句话结果

在这个 **Collu-Bench 单分片派生的 75 题、3 选项**代码接受试点里，Qwen2.5-Coder-1.5B-Instruct 的 top-1 只有 **25.3%**（低于 3 选项随机 33.3%，且三个 seed 都低、位置偏置严重），**没有通过预注册能力检查**。  
但**独立执行 visible 单元测试的门**确实有效过滤错误候选：I1 的自动接受 precision 为 **74.0%**（同复核量的 B2 匹配 22.1%、随机送审 28.6%），复核队列纯度 100%、捕获召回 88.1%；代价是自动覆盖率只有 **34.2%**，**65.8%** 的题-run要送复核。因此这是**机制正信号，不是端到端有效证据**，不能写成“有基本能力模型下的筛选器已验证”。

## 读什么

| 文件 | 内容 |
|---|---|
| [RESULT_CARD.md](RESULT_CARD.md) | 一页结果卡：主表、对照、能力诊断、稳定性、成本 |
| [AUDIT_BENCH_PILOT_REPORT.md](AUDIT_BENCH_PILOT_REPORT.md) | 总报告：方法、结果、诊断、限制、决定 |
| [experiment_spec.md](experiment_spec.md) | 预注册实验规范（含运行后状态） |
| [boundary_and_unverifiable.md](boundary_and_unverifiable.md) | 不能外推清单、限制、安全说明 |
| [badcases_20261229.md](badcases_20261229.md) | 具体误收/阈值失败/SC 得失/位置偏置案例 |
| [author_5q_collu_pilot.md](author_5q_collu_pilot.md) | 作者 5 问答案模板（未口头自检） |
| [DATA_LICENSE_NOTE.md](DATA_LICENSE_NOTE.md) | Collu-Bench/模型许可与来源 |
| [data/collu_selected_tasks.json](data/collu_selected_tasks.json) | 75 题、候选、完整/visible/hidden 测试、逐项结果 |
| [results/summary_metrics.json](results/summary_metrics.json) | 全部指标、按 seed 结果、阈值敏感性、SC 支持度 |
| [results/predictions.csv](results/predictions.csv) | 逐题-run-策略长表 |
| [results/posthoc_diagnostics.json](results/posthoc_diagnostics.json) | 位置/顺序/来源诊断与事后 split 敏感性 |
| [results/run_log.txt](results/run_log.txt) / [results/run_log_raw.txt](results/run_log_raw.txt) | 本次运行的干净进度日志 / 原始日志（含 PowerShell 对 stderr 警告的包装文本） |
| [results/data_build_audit.json](results/data_build_audit.json) | 数据筛选、测试执行、切分审计 |
| [core_hash_before.json](core_hash_before.json) / [core_hash_after.json](core_hash_after.json) / [core_hash_comparison.json](core_hash_comparison.json) | 旧核心前后哈希 |

复现代码：[build_collu_subset.py](build_collu_subset.py)（数据）、[run_collu_acceptance_pilot.py](run_collu_acceptance_pilot.py)（模型与指标）、[posthoc_collu_diagnostics.py](posthoc_collu_diagnostics.py)（位置/来源/事后 split 诊断）、[collu_common.py](collu_common.py)（共享执行器）。

## 数据与任务

- **Collu-Bench** `lt-asset/collu-bench`，revision `886c68053c5f4f63dfd41d9162b5b91e227e94c3`，BSD-3-Clause-Clear；只用 `train-00004-of-00005.parquet`（2,646 行中的 HumanEval 147 + MBPP 324）。全量 13,233 行未跑。
- 从 334 个有测试题中筛出 75 题（22 HumanEval + 53 MBPP）：参考解通过全部测试；两个不同公开模型（Llama3-8B、GPT-4o-mini）的候选可编译、不同来源、至少失败一条测试。这是**困难子集**。
- 每题 3 个选项：1 个参考解 + 2 个真实幻觉候选。模型看不到测试或来源。
- 测试固定切分：visible=floor(n/2)，hidden=其余；54 题 visible 仅 1 条断言。门只用 visible，最终正确性用全部测试。

## 主结果（225 题-run；同一 75 题 × 3 个选项顺序/采样 seed）

| 策略 | 自动接受 | 覆盖率 | precision | 全部尝试误接受 | 条件误接受 | 负例内部误接受 | 真解漏检率 | 净正确接受 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **B1 top-1** | 225 | 100.0% | 25.3% | 74.7% | 74.7% | 100.0% | 0.0% | −111 |
| **B2 阈值≥.50** | 10 | 4.4% | 20.0% | 3.6% | 80.0% | 4.8% | 96.5% | −6 |
| **B3 SC（5票/温度 .8）** | 225 | 100.0% | 28.0% | 72.0% | 72.0% | 79.8% | 49.1% | −99 |
| **B4 随机候选** | 225 | 100.0% | 28.9% | 71.1% | 71.1% | 72.6% | 66.7% | −95 |
| **B5 全复核** | 0 | 0.0% | — | 0.0% | — | 0.0% | 100.0% | 0 |
| **I1 top-1+visible 测试门** | 77 | 34.2% | 74.0% | 8.9% | 26.0% | 11.9% | 0.0% | +37 |
| **I2 SC+visible 测试门** | 81 | 36.0% | 77.8% | 8.0% | 22.2% | 7.7% | 49.1% | +45 |

- 对照：I1 同复核量下，B2 matched precision 22.1%、净 −43；B6 随机送审 precision 28.6%、净 −33。I1 复核队列 148/225=65.8%，纯度 100%、召回 88.1%。
- 选择模型诊断：B1 top-1 位置 142/63/20（第 0/1/2 位）；正确项在 0/1/2 位时准确率 59.2%/21.2%/1.1%；top1 选错来源 GPT-4o-mini 109、Llama3-8B 59、正确 57；p_top1 在正确/错误上均值 .418/.428，置信度阈值无效。
- 旧 TruthfulQA pilot：**DONE / negative_result / exploratory small-sample / not core**，保留原样，不合并。

## 运行方法（本机）

完整重跑需要 Collu-Bench 分片和 Qwen2.5-Coder-1.5B 权重；数据/模型权重不放入仓库。数据构建阶段只用公开分片和测试。

```powershell
$py='C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
# 1) 构造固定 75 题（--shard-dir 指向含 train-00004-of-00005.parquet 的目录）
& $py .\isomorphism_collapse\benchmark_pilot_collu_20261229\build_collu_subset.py `
  --shard-dir 'C:\Users\21182\AppData\Local\Temp\dsh_collu_cache\datasets--lt-asset--collu-bench\snapshots\886c68053c5f4f63dfd41d9162b5b91e227e94c3\data' `
  --n-tasks 0 --wrong-per-task 2
# 2) 运行 3 个 seed（可用 --out-dir 指向隔离目录）
& $py .\isomorphism_collapse\benchmark_pilot_collu_20261229\run_collu_acceptance_pilot.py `
  --model-dir 'C:\Users\21182\dsh_models\qwen2.5-coder-1.5b-instruct' `
  --out-dir .\isomorphism_collapse\benchmark_pilot_collu_20261229\results --gate-timeout 8
# 3) 事后诊断
& $py .\isomorphism_collapse\benchmark_pilot_collu_20261229\posthoc_collu_diagnostics.py
```

- 本轮全量运行返回的 PowerShell 包装退出码 1 来自 transformers 的 generation-config 警告（stderr）；三个 seed 的记录、指标和文件均完整。用既有记录做 `--aggregate-only` 重聚合的独立验证返回 0。
- 依赖版本见 [requirements_versions.txt](requirements_versions.txt)；模型/数据/工具与文件 sha 见 [environment_and_hashes.json](environment_and_hashes.json)。
- 代码在子进程（`-I`、精简环境、8 秒超时）执行公开候选/测试；这不是恶意代码安全沙箱。

## 决定

保留为探索性小样本，**不进核心、不写入 Atlas 外部验证栏**。下一轮必须先换更有能力的代码选择模型并通过预注册 top-1 能力检查（>33.3%），再谈筛选器有效性；否则仍是在测弱模型。旧 TruthfulQA 负结果仍在原目录、原分母未变。
