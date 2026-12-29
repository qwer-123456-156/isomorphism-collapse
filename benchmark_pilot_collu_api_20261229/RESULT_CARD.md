# Collu-Bench 衍生试点 · 托管 DeepSeek 强选择器结果卡

**状态：** DONE · 探索性小样本 · **预注册主终点为正（conditional）**：两个模型都通过本轮能力门槛，I1 在同一复核预算下明显优于阈值/随机对照；但仍是单分片 75 题、无真人复核、未进核心/Atlas。  
**日期：** 2026-12-29  
**预注册：** 完整运行前已提交 [`a9622e8`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/a9622e8d436a1aaf8bb5fd50e27b455f07c9aeb3)（2026-12-29 14:23:23 北京时间；首个完整运行 API 请求 14:23:35）。唯一运行前修订：温度 0 → 1.0，见 [experiment_spec_amendment_01.md](experiment_spec_amendment_01.md)。

## 一句话

**选择器终于过了能力线**：之前本地 1.5B/7B 的选择器不行，所以门再准也无法端到端；换成托管 DeepSeek V4-Pro 与 V4.1-Flash 后，B1 top-1 分别为 **50.2%** 和 **57.3%**（门槛 45% 且聚类 CI 下界 >33.3%），都通过。I1 把自动接受精确率提高到 **91.1% / 97.7%**，代价是仍有 **44.9% / 41.3%** 的任务进入复核。**这不是“问题解决了”的终点，而是把瓶颈从“选择器能力”移到了“外部效度、测试覆盖和真人复核成本”。**

![Capability and gate](figures/fig1_capability_and_gate.png)

## 1. 预注册能力门槛

同一 75 题、同一 3 个 seed、同一提示与 visible/hidden 切分；225 task-runs/模型。门槛：**B1 top-1 ≥ 45.0% 且按题聚类 bootstrap 95% CI 下界 > 33.3%**（75 题重采样，10,000 次，seed 20261229）。

| 选择器 | B1 top-1 | 题级聚类 95% CI | 三个 seed | 门槛 |
|---|---:|---:|---:|---|
| `deepseek-v4-pro`（预注册主模型；V4-Pro-0813） | **50.2%**（113/225） | 40.0–60.4% | 50.7 / 49.3 / 50.7% | **过** |
| `deepseek-flash`（预登记对照；V4.1-Flash-1214） | **57.3%**（129/225） | 46.7–67.6% | 58.7 / 56.0 / 57.3% | **过** |

- 本地 1.5B 与 7B 的 B1 分别是 25.3% 和 28.0%，都没过能力线；**这次证明“瓶颈在选择器能力”这一诊断是对的**，而不是该任务无解。  
- 预注册主模型是 V4-Pro；结果上 Flash 点估计更高，但**配对题级 bootstrap 的 B1 差 = +7.1pp，95% CI −1.3 到 +16.0pp，不能据此声称 Flash 更强**。也不在事后切换主模型。  
- 两个模型的 API 返回 id 全匹配、无重试、无缺失字母，每个模型 225 次调用、225 个唯一 response id。

## 2. 独立 visible 测试门（I1）的结果

所有策略的定义与前两轮一致；I1 = top-1 候选通过 visible 测试才自动接受，否则送审。precision/coverage 的分母分别是已接受数和全部 225 task-runs。

| 策略 | V4-Pro 精度 | V4-Pro 覆盖 | V4-Pro 复核 | V4-Pro 净 | V4.1-Flash 精度 | V4.1-Flash 覆盖 | V4.1-Flash 复核 | V4.1-Flash 净 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B1（直接接受 top-1） | 50.2% | 100% | 0 | +1 | 57.3% | 100% | 0 | +33 |
| **I1（top-1 + visible 门）** | **91.1%** | **55.1%** | **101** | **+102** | **97.7%** | **58.7%** | **93** | **+126** |
| I2（SC + visible 门） | 94.3% | 54.7% | 102 | +109 | 96.3% | 60.0% | 90 | +125 |
| B2（p<.5 送审） | 50.0% | 98.7% | 3 | 0 | 58.1% | 98.7% | 3 | +36 |
| B2 matched（同 I1 复核量） | 50.8% | 55.1% | 101 | +2 | 71.2% | 58.7% | 93 | +56 |
| 随机送审 B6（同量） | 52.4% | 55.1% | 101 | +6 | 58.3% | 58.7% | 93 | +22 |

- **同复核预算对照**：I1 − B2 matched 的 precision 差为 **+40.3pp**（95% CI +27.6 到 +53.9）[V4-Pro] 和 **+26.5pp**（+15.3 到 +39.1）[Flash]；I1 − 随机送审为 +38.7pp / +39.4pp。  
- **质量**：I1 零误拒 B1 原本正确的 top-1（0/113、0/129）；复核队列纯度 100%；抓住 B1 错误 top-1 的召回率为 **90.2% / 96.9%**。  
- **成本**：I1 仍有 **101/225（44.9%）与 93/225（41.3%）** 要复核；自动覆盖只有 55.1% / 58.7%。  
- **I2 不统一优于 I1**：V4-Pro 的 I2 净 +109 高于 I1 +102，但代价是拒绝 3/113 个原本正确的 top-1；Flash 的 I1 净 +126 略高于 I2 +125。SC 只修了 6/4 条、同时弄坏 3/3 条。  
- **阈值基线失效**：B2(.5) 接受 222/225（98.7%），精度只有 50.0% / 58.1%；置信度几乎饱和，B2 matched 也远低于 I1；强模型不是靠“自信”来筛选。  
- **残差误收**：I1 仍自动接受 wrong 11/225（Pro，跨 6 个任务）和 3/225（Flash，全部是同一个 `humaneval/91`）。这些是 visible 测试覆盖缺口，不是选择器位置偏置。

## 3. 诊断：强模型仍过度自信、仍有来源偏置

![Calibration and sources](figures/fig2_calibration_and_sources.png)

- **校准**：V4-Pro 平均置信 .869、实际 top-1 准确率 .502，Brier .402、ECE .375；V4.1-Flash 为 .919 / .573，Brier .348、ECE .346。0.9–1.0 高置信桶：Pro 123 条、准确率 50.4%；Flash 167 条、63.5%。  
- **来源**：V4-Pro 的 top-1 选了 93 次 GPT-4o-mini 错项、19 次 Llama3-8B 错项、113 次正确；Flash 是 69 / 27 / 129。两者仍更容易被 GPT-4o-mini 风格的错误候选吸引。  
- **强制二选一（用现有三选一概率做的 post-hoc 诊断，非真二选一实验）**：对 Llama3-8B 错项的按题胜率 .787（CI .707–.858）[Pro] / .818（.733–.889）[Flash]；对 GPT-4o-mini 错项 .533（.431–.636）/ .627（.524–.724）。前者仍高于后者。  
- **位置**：位置等权后的 B1 准确率 .494 / .568；Pro 在正确项位于 0/1/2 时分别 .394/.485/.602，Flash .620/.470/.614。没有迹象表明正结果来自这一次抽取的金标位置不平衡。  
- **具体 case**：[badcases_collu_api_20261229.md](badcases_collu_api_20261229.md)。典型漏网是 `humaneval/91`：错解用 `startswith('I')`，三条 visible 都是简单 0 例，hidden 的 `"Is the sky blue?"` 才抓到；两个模型都反复高置信地选它。典型门捕获是 `mbpp/77`：p_top1=1.0 的错误 top-1 被 visible 的 `is_Diff(1212)==False` 直接拒掉。

## 4. 成本、边界与下一步

- 实际 API 成本：V4-Pro **¥0.5617**；V4.1-Flash **¥0.1369**；合计 **¥0.6986**（全部高峰价，450 次调用，无重试，计算自每响应 usage；预算上限 ¥5，未触及）。门执行、人工复核和当前 DSH 会话开销不在这个数里。  
- 数据仍是同一个 Collu-Bench 单分片 75 题困难子集；三 seed 是同一 75 题重复，不能当 225 个独立题；本轮仍是无真人复核、无外部实验室复现。  
- 该 75 题已经被 1.5B、7B、V4-Pro、Flash 四轮使用，**不再是相对多轮研究的新鲜 holdout**；这些结果属于“探索性机制验证”，不是最终 Confirmatory。  
- **不进核心/Atlas。** 下一步才有理由进入一个小额外部验证阶段：(1) 人工审计 19 个门漏网错候选和 54 个只有 1 条 visible 断言的任务；(2) 新分片/真实二选一来源平衡对照；(3) 独立实验室/真实用户复核，测工时和错误代价。训练、产品化仍不投。  
- 复核数、precision、CI 与流程仍以 `results/<model>/summary_metrics.json` 为准；本卡中的 I2/I1 差和所有校准/来源分析是 post hoc，不替代主终点。

## 入口

- [AUDIT_BENCH_PILOT_REPORT.md](AUDIT_BENCH_PILOT_REPORT.md) — 完整协议、结果、诊断、成本、局限
- [experiment_spec.md](experiment_spec.md) — 运行前预注册快照（文件内状态停留在 PREREGISTERED，是故意的）
- [experiment_spec_amendment_01.md](experiment_spec_amendment_01.md) — 运行前温度修订
- [preregistration_manifest_before_full_run.json](preregistration_manifest_before_full_run.json)
- [results/deepseek-v4-pro/](results/deepseek-v4-pro/) 与 [results/deepseek-flash/](results/deepseek-flash/)
- [results/api_cross_model_diagnostics.json](results/api_cross_model_diagnostics.json) — 含题级 bootstrap 区间与配对比较
- [boundary_and_unverifiable.md](boundary_and_unverifiable.md) — 不能声称什么
- [badcases_collu_api_20261229.md](badcases_collu_api_20261229.md) — 门漏网与门捕获案例
- [author_5q_collu_api_pilot.md](author_5q_collu_api_pilot.md) — 作者 5 问（尚未口头自检）
