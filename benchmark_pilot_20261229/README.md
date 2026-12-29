# benchmark_pilot_20261229 · TruthfulQA 最小对照（负结果）

**状态：DONE（已真跑）· 结果负面/弱**  
**日期：** 2026-12-29  
**位置：** `isomorphism_collapse/benchmark_pilot_20261229/`（独立新目录；旧冻结核心0改动）

## 先看结论

在 TruthfulQA `multiple_choice` 的 **200题** 上，用本地 **Qwen2.5-0.5B-Instruct** 做了一个最小对照。 每题1个正确选项、其余为伪解（200个正确候选项、797个错误候选项）；模型top-1有38题正确、162题伪解（约等权随机22.74%）。  
基线是“直接接受 top-1”或“单项置信度≥0.50”；干预是“保留 top-3 + 用另一套选项顺序做挑战 + 不一致/低置信送审”。

**结果不支持这套干预。** 

- 干预覆盖率 **29.5%**（59/200）；
- 条件误接受 **83.1%**（49/59），比 baseline 的81.0%还差；
- precision **16.9%**，比 baseline 19.0%低；
- **28/38（73.7%）** 个本来 top-1 正确的题被送审；模拟复核队列占70.5%；
- 全尝试误接受从81.0%降到24.5%——只是因为接受得少，**不能叫变好**。

基线本身也很弱：top-1正确38/200=19.0%，低于等权随机22.74%；并严重受选项位置影响（top1落在呈现第0/1位的有197/200）。所以这是一个**小样本、小模型、负结果的探索**，不能否定多分支/审计思路的整体，也不是真实芯片/科研/生产结论。

## 文件入口

**负结果诊断 + 下一轮计划：** [DIAGNOSIS_AND_NEXT_ROUND_20261229.md](DIAGNOSIS_AND_NEXT_ROUND_20261229.md)（28个真解被拒全因换序翻转；49错题分布在25类；换序未消位置偏差；挑战只是同模型再答）

| 文件 | 内容 |
|---|---|
| [RESULT_CARD.md](RESULT_CARD.md) | 一页结果卡（基线vs干预、三口径、覆盖、真解误拒、复核量） |
| [AUDIT_BENCH_PILOT_REPORT.md](AUDIT_BENCH_PILOT_REPORT.md) | 总报告、状态、方法、结果、决定 |
| [experiment_spec.md](experiment_spec.md) | 抽样、模型、提示、阈值、分母、边界（写于全量运行前） |
| [badcases_20261229.md](badcases_20261229.md) | 10条真实 badcase：误收/拦截/真解误拒/B2阈值案例 |
| [boundary_and_unverifiable.md](boundary_and_unverifiable.md) | 未做与不可外推清单 |
| [author_5q_bench_pilot.md](author_5q_bench_pilot.md) | 作者5问 + 大白话答案模板（未口头自检） |
| [data/truthfulqa_sample200_seed20261229.json](data/truthfulqa_sample200_seed20261229.json) | 200题公开子集：问题、候选、标签 |
| [results/summary_metrics.json](results/summary_metrics.json) | 主指标与配置 |
| [results/predictions_200.csv](results/predictions_200.csv) | 逐题预测（完整概率见同目录JSON） |
| [results/bootstrap_summary.json](results/bootstrap_summary.json) / [bootstrap_aggregate.json](results/bootstrap_aggregate.json) | 5×2000次bootstrap范围 |
| [results/threshold_sensitivity.csv](results/threshold_sensitivity.csv) | B2阈值敏感性 |
| [results/posthoc_diagnostics.json](results/posthoc_diagnostics.json) | 位置偏差、相同排列、排除17题敏感性 |
| [core_hash_comparison.json](core_hash_comparison.json) / [core_hash_before.json](core_hash_before.json) / [core_hash_after.json](core_hash_after.json) | 旧核心0改动证明 |
| [run_truthfulqa_pilot.py](run_truthfulqa_pilot.py) | 可运行脚本 |
| [environment_and_hashes.json](environment_and_hashes.json) | 版本、数据/模型快照、文件SHA |

## 状态标签

- TruthfulQA pilot: **DONE**（已跑，负结果）。
- Collu-Bench: **SPEC_ONLY**（数据卡看过，没下载/没跑；约629MB、仅幻觉例）。
- AlchemyBench: **SPEC_ONLY**（本轮没碰；只能作后续材料代理，不得说芯片/科研实证）。
- Atlas“探索性外部验证”分栏：**未写入**（负结果、单小模型、200题；等复现再决定）。
- 旧冻结核心：**0改动**（375个旧文件聚合SHA256前后相同；root manifest未变）。

## 复现

依赖：Python 3.12.14，torch 2.5.1+cpu，transformers 4.46.3，datasets 3.1.0，numpy 2.5.5。  
数据：TruthfulQA `multiple_choice` validation，Apache-2.0，HF rev `741b8276…`。  
模型：Qwen/Qwen2.5-0.5B-Instruct，Apache-2.0，HF rev `7ae55760…`（本地，CPU）。  
原始数据与模型不在仓库内重分发；子集、标签和全部结果文件已放此目录。

```powershell
$env:HF_ENDPOINT='https://hf-mirror.com'
$env:HF_HUB_OFFLINE='1'
$py='C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py .\isomorphism_collapse\benchmark_pilot_20261229\run_truthfulqa_pilot.py --cache-max
```

> 这是公开代理选择题的小样本试点，不是真实系统/开放生成/生产/材料/芯片/教育/招聘/军事结论。没有做外部证据检索、多模型、真实人工复核；见 boundary 文件。
