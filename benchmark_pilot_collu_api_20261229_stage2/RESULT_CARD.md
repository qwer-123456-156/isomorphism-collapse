# RESULT_CARD · Collu-Bench 托管复测（P0 修订版）

**状态：** DONE（复测数据）；**后续验证：PENDING**；**未进核心/Atlas**。  
**日期：** 2026-12-29。**版本：** 对 `benchmark_pilot_collu_api_20261229/` 原结果卡的一页修订；原文件与结果冻结在 commit [`5f2cd28`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/5f2cd287cf3d0280b0d022b0b4b3a5c204cfe31a)。**预注册：** commit [`a9622e8`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/a9622e8d436a1aaf8bb5fd50e27b455f07c9aeb3)（14:23:23；首个完整运行请求 14:23:35）。

**定位：一个公开代理任务上的探索性正向 pilot。** 不是全量 Collu-Bench、不是官方成绩、不是真实验生产、不是科研/芯片落地；75 题已被前 1.5B/7B 轮与本轮重复使用，不是新鲜 holdout；**无真人复核**。

## 主结果：预注册能力门槛

同一 75 题 × 3 seed = 225 task-runs/模型；同一提示、同一选项顺序种子、同一 visible/hidden 切分和同一门。门槛：**B1 top-1 ≥45.0% 且按题聚类 bootstrap 95% CI 下界 >33.3%**（75 题、10,000 次、seed 20261229）。

| 选择器（版本口径） | B1 top-1 | 题级聚类 95% CI | 三个 seed | 能力门 |
|---|---:|---:|---:|---|
| `deepseek-v4-pro`（V4-Pro-0813，预注册主模型） | **50.2%**（113/225） | 40.0–60.4% | 50.7 / 49.3 / 50.7% | **通过** |
| `deepseek-flash`（V4.1-Flash-1214，对照） | **57.3%**（129/225） | 46.7–67.6% | 58.7 / 56.0 / 57.3% | **通过** |

**版本与差异：** 官方价格页把当前版本列为 V4-Pro-0813 与 V4.1-Flash-1214。Flash 点估计更高，但配对题级 B1 差 = **+7.1pp**（95% CI **−1.3 到 +16.0pp**），CI 跨 0；不能说 Flash 全面更强/更稳，也不事后改预注册主模型。**T=1 修订：** API 在 T=0 的 `top_logprobs` 退化为 one-hot（无法算 A/B/C 概率/B2/校准），故在完整运行前改为 T=1.0；数据、提示、种子、门、门槛、模型名单未变，详见 [API 预注册修订](../benchmark_pilot_collu_api_20261229/experiment_spec_amendment_01.md)。

## I1 与同复核预算基线

I1 = top-1 候选经 visible 单元测试，门失败才送审。precision/coverage 的分母分别是“已接受数”和“全部 225 条 task-runs”。

| 策略 | V4-Pro precision | V4-Pro coverage | V4-Pro 复核 | Flash precision | Flash coverage | Flash 复核 |
|---|---:|---:|---:|---:|---:|---:|
| **I1** | **91.1%**（CI 83.2–97.6） | 55.1%（124/225） | 44.9%（101/225） | **97.7%**（CI 92.5–100） | 58.7%（132/225） | 41.3%（93/225） |
| B2 matched（同复核量） | 50.8% | 55.1% | 101 | 71.2% | 58.7% | 93 |
| 随机送审 B6（同量） | 52.4% | 55.1% | 101 | 58.3% | 58.7% | 93 |
| B2(.5) 阈值 | 50.0% | 98.7% | 3 | 58.1% | 98.7% | 3 |
| I2（SC+门，仅为对照） | 94.3% | 54.7% | 102 | 96.3% | 60.0% | 90 |

- **门相对同预算对照的增益（题级聚类 bootstrap，post hoc 区间）：** I1 − B2-matched precision = **+40.3pp**（+27.6 到 +53.9）[Pro]、**+26.5pp**（+15.3 到 +39.1）[Flash]；I1 − 随机送审 = **+38.7pp**（+27.4 到 +50.7）[Pro]、**+39.4pp**（+28.2 到 +51.2）[Flash]。  
- I1 没有误拒任何 B1 原本正确的 top-1（0/113、0/129）；复核队列纯度 100%；抓住 B1 错误 top-1 的召回率 90.2%/96.9%。  
- I2 不一致优于 I1（Pro 净 +109 vs +102 但误拒 3/113；Flash +125 vs +126）；B2(.5) 接受 98.7%、precision 只有 50.0/58.1，阈值被高分饱和打穿。  

## 三个误接受口径 + 真解误拒/覆盖率/净正确接受

| 指标（I1） | V4-Pro | Flash |
|---|---:|---:|
| 已接受 / 其中正确 / 其中错误 | 124 / 113 / 11 | 132 / 129 / 3 |
| 全部尝试误接受 = wrong / 225 | **11/225 = 4.9%** | **3/225 = 1.33%** |
| 已接受条件误接受 = wrong / accepted | **11/124 = 8.9%** | **3/132 = 2.27%** |
| 负例内部误接受 = wrong / B1 本来错误的 top-1 | **11/112 = 9.8%** | **3/96 = 3.13%** |
| 真解漏检/误拒：原本正确的 B1 top-1 被送审 | **0/113** | **0/129** |
| 覆盖率 / 复核量 | 55.1% / 101（44.9%） | 58.7% / 93（41.3%） |
| 净正确接受 = accepted correct − accepted wrong | **+102** | **+126** |

**这是“接受后的精度”，不是靠几乎全拒刷出来的：** 自动接受量是 124/132 条（55.1%/58.7%），留下四成多送审；没有把大量正确 top-1 拒掉。置信度校准仍差（V4-Pro 平均置信 .869、实际 .502，ECE .375；Flash .919/.573，ECE .346），所以阈值不能代替门。

## 残差误收与其他边界

- **I1 仍错收：** Pro 11/225（跨 6 题）；Flash 3/225（全部是 `humaneval/91` 的三个 seed）。典型漏网：`humaneval/91 is_bored` 的 `startswith('I')` 错解（visible 三条都不含 Is/It 边界，hidden 的 `"Is the sky blue?"` 才抓到）；`mbpp/72 dif_Square` 只有 1 条 visible 断言，`n%2==0 or n>0` 对 5 过门、对 10 才失败。相反，`mbpp/77 is_Diff` 的错解 p≈1 仍被 visible 抓住。**残差主要来 visible 测试覆盖缺口，而非置信度低。**  
- **门信号不是独立样本复现：** 固定候选上的门统计（正确 75/75 过、错误 131/150 拒）对两个模型相同；独立门复验需要新任务/新候选。  
- **来源偏置：** top-1 所选错项中 GPT-4o-mini 仍多于 Llama3-8B（Pro 93 vs 19；Flash 69 vs 27）；用三选一概率推的强制二选一只是 post hoc，必须用真二选一做确认。  
- **无真人复核 / 无真实成本：** 没有真人队列、工时或纠正率；复核量是按模型输出模拟的。  
- **数据：** Collu-Bench 单分片 `train-00004` 的 75 题、3 选项；同一 75 题已在 1.5B、7B、API 轮中复用，不是新鲜 holdout。全量 13,233 行、其他分片、AlchemyBench、其他厂商、带思考/工具模式、全量提示搜索均 **SPEC_ONLY/未跑**。  
- **旧结果：** TruthfulQA 负结果、本地 1.5B/7B 负结果、旧结果 JSON/CSV/分母与旧核心哈希均不改；本轮未进核心/Atlas。  

## 复现入口

- 原始 API pilot（冻结）：[README](../benchmark_pilot_collu_api_20261229/README.md)、[RESULT_CARD](../benchmark_pilot_collu_api_20261229/RESULT_CARD.md)、[完整报告](../benchmark_pilot_collu_api_20261229/AUDIT_BENCH_PILOT_REPORT.md)、[author_5q](../benchmark_pilot_collu_api_20261229/author_5q_collu_api_pilot.md)。  
- 预注册与审计：[experiment_spec](../benchmark_pilot_collu_api_20261229/experiment_spec.md)、[amendment 01](../benchmark_pilot_collu_api_20261229/experiment_spec_amendment_01.md)、[validation_checks](../benchmark_pilot_collu_api_20261229/validation_checks.json)。  
- 运行：`benchmark_pilot_collu_api_20261229/run_collu_api_pilot.py`；诊断：`posthoc_collu_api_diagnostics.py`；API 花费合计 **¥0.6986**（V4-Pro ¥0.5617 + Flash ¥0.1369；全部高峰价、450 次调用；不含 DSH 会话/人审/运维）。  
- 下一阶段（新分片、门漏网审计、真二选一、人审协议）在 [README.md](README.md) 与 [summary_pilot.json](summary_pilot.json) 汇总；**作者必须口头复述下列模板并签字前不得当已掌握成果外发**：[author_5q_collu_api_pilot.md](author_5q_collu_api_pilot.md)、[oral_scripts_30s_120s.md](oral_scripts_30s_120s.md)。
