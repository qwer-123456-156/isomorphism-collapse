# benchmark_pilot_collu_api_20261229 · 托管 DeepSeek 强选择器复测（预注册主终点为正，仍有边界）

**状态：DONE · 探索性小样本 · 预注册主终点通过 · 未进核心/Atlas**  
**日期：** 2026-12-29  
**性质：** 对前两轮本地选择器试点的独立 API 复测；数据/切分/提示/门/指标完全相同，只把选择器换成托管 DeepSeek 模型。不是 Collu-Bench 官方成绩，不是生产/芯片/材料/科研结论。

## 一句话结果

同一 75 题、同一 3 个 seed 上：

- **预注册主模型 `deepseek-v4-pro` 过强能力门槛**：B1 top-1 **50.2%（113/225）**，题级聚类 95% CI 40.0–60.4%；三个 seed 50.7/49.3/50.7%。
- 预登记对照 `deepseek-flash`（DeepSeek-V4.1-Flash）也通过：B1 **57.3%（129/225）**，CI 46.7–67.6%。其点估计更高，但配对题级 B1 差 +7.1pp，CI −1.3 到 +16.0pp，不能声称确定更强。**预注册主模型仍是 V4-Pro，不事后替换。**
- **I1（top-1 + visible 门）**：precision **91.1% / 97.7%**，coverage **55.1% / 58.7%**，复核 **101 / 93 条（44.9% / 41.3%）**，净正确接受 **+102 / +126**。同复核预算的 B2 matched precision 只有 **50.8% / 71.2%**；随机送审 52.4% / 58.3%。  
- B2(.5) 阈值在两者都只送审 3/225（强模型置信度饱和，precision 50.0%/58.1%）；I2 不是一致优于 I1。  
- 残差误收：I1 仍自动接受 11 条（Pro）/3 条（Flash）错误 top-1；Flash 的 3 条全部是同一个 `humaneval/91`。**剩余瓶颈是 visible 测试覆盖/人审，而不是选择器完全没有能力。**
- 实际 API 费用：**¥0.6986**（V4-Pro ¥0.5617 + Flash ¥0.1369；450 次调用，全高峰价，无重试，预算上限 ¥5）。  
- 仍不进 core/Atlas：单一分片 75 题、该题集已多轮使用、无真人复核、未做外部独立复现；下一轮应做新分片/人审，而不是训练/产品化。

**预注册：** 完整运行前提交 [`a9622e8`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/a9622e8d436a1aaf8bb5fd50e27b455f07c9aeb3)（2026-12-29 14:23:23 北京时间；首个完整运行 API 请求 14:23:35）。唯一运行前修订为温度 0→1（API 在 T=0 返回 one-hot top_logprobs），见 [experiment_spec_amendment_01.md](experiment_spec_amendment_01.md)。`experiment_spec.md` 是运行前快照，文件内的 `PREREGISTERED` 状态是故意的。

## 文件入口

| 文件 | 内容 |
|---|---|
| [RESULT_CARD.md](RESULT_CARD.md) | 一页结果卡 |
| [AUDIT_BENCH_PILOT_REPORT.md](AUDIT_BENCH_PILOT_REPORT.md) | 完整报告、协议、结果、诊断、成本、限制 |
| [boundary_and_unverifiable.md](boundary_and_unverifiable.md) | 边界、不能声称什么 |
| [author_5q_collu_api_pilot.md](author_5q_collu_api_pilot.md) | 作者 5 问（尚未口头自检） |
| [badcases_collu_api_20261229.md](badcases_collu_api_20261229.md) | 具体门漏网/门捕获案例 |
| [experiment_spec.md](experiment_spec.md) | 运行前预注册规范 |
| [experiment_spec_amendment_01.md](experiment_spec_amendment_01.md) | 运行前温度修订 |
| [preregistration_manifest_before_full_run.json](preregistration_manifest_before_full_run.json) | 运行前文件哈希与时间戳 |
| [figures/fig1_capability_and_gate.png](figures/fig1_capability_and_gate.png) | 能力门槛 + I1 同预算对照 |
| [figures/fig2_calibration_and_sources.png](figures/fig2_calibration_and_sources.png) | 校准 + top-1 来源 |
| [data/collu_selected_tasks.json](data/collu_selected_tasks.json) | 与前两轮逐字节相同的 75 题（SHA `44a56365…`） |
| [results/deepseek-v4-pro/](results/deepseek-v4-pro/) | V4-Pro 逐 seed 记录、指标、审计与成本 |
| [results/deepseek-flash/](results/deepseek-flash/) | Flash 逐 seed 记录、指标、审计与成本 |
| [results/api_cross_model_diagnostics.json](results/api_cross_model_diagnostics.json) | 两模型诊断、题级 policy bootstrap、配对模型比较 |
| [results/api_cost_summary.json](results/api_cost_summary.json) | 两模型 token、费用与耗时汇总 |
| [DATA_LICENSE_NOTE.md](DATA_LICENSE_NOTE.md) | 数据/API 模型使用说明 |
| [requirements_versions.txt](requirements_versions.txt) | 运行环境版本记录 |
| [environment_and_hashes.json](environment_and_hashes.json) | 环境、来源与全部文件 SHA-256 |
| [old_core_integrity.json](old_core_integrity.json) | 旧文件完整性核对（上一轮本地 439 文件清单 + 7B 目录 34 文件相对 GitHub commit） |
| [validation_checks.json](validation_checks.json) | 记录数、概率、模型一致性和成本复算检查 |

## 结果字段口径

- **B1**：模型首字母概率（A/B/C 归一化）的 argmax。API 在 T=1 下使用 `top_logprobs` 取概率；生成出的单个字母只用做审计，不是选择器。
- **I1**：B1 top-1 候选经 visible 单元测试；门失败才送审。**I2**：近似 SC（从同一字母分布抽 5 票，T=.8）候选经同一门。
- **B2 matched** 与 **随机送审 B6** 使用与 I1 相同的复核数；**净正确接受** = 接受正确数 − 接受错误数。
- **能力门槛**：B1 ≥45% 且按题聚类 bootstrap 95% CI 下界 >33.3%（75 题、10,000 次、seed 20261229）。这是自定 pilot 门槛，不是通用标准。
- **225 task-runs = 75 题 × 3 seed**，不是 225 道独立题。主报告中的区间/CI 都按题聚类；校准、来源、位置和配对比较是 post hoc。

## 环境与运行

- 工作目录：`isomorphism_collapse/benchmark_pilot_collu_api_20261229/`；数据文件 SHA-256 与前两轮相同，运行前 runner 校验该 SHA。
- 接口：`https://api.deepseek.com/chat/completions`；`thinking=disabled`、`temperature=1.0`、`top_p=1.0`、`max_tokens=1`、`logprobs=true`、`top_logprobs=20`。
- 本机鉴权：DSH `deepseek-account` 登录令牌（`x-dsh-auth-token`），只从本机凭证读取；**不在仓库中保存任何 token**。外部复现时也可用标准 API key：设置 `DEEPSEEK_API_KEY`，并传 `--auth-mode api-key`。  
- 本轮实际模型：`deepseek-v4-pro`（API 显示 DeepSeek-V4-Pro）与 `deepseek-flash`（DeepSeek-V4.1-Flash）；未调用其他厂商，不下载模型权重。  
- `run_collu_api_pilot.py` 复用前两轮的 `build_prompt` / 策略 / 指标函数及本地 `collu_common.py`；不需要加载本地模型权重（只导入冻结模块）。  
- 复跑示例（已有结果时加 `--resume`；不要覆盖旧目录）：

```powershell
$py = "C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py run_collu_api_pilot.py --model deepseek-v4-pro --out-dir results/deepseek-v4-pro --resume
& $py run_collu_api_pilot.py --model deepseek-flash  --out-dir results/deepseek-flash  --resume
& $py posthoc_collu_api_diagnostics.py
& $py make_figures_collu_api.py
```

- 费用上限：runner 内置每个模型 `--budget-cny 5`，按官方单价逐响应 `usage` 估算；本轮实际合计 ¥0.6986。费用不包含当前 DSH 会话、门计算和真人复核。

## 原始数据与旧结果

- 数据来自 `lt-asset/collu-bench`（Hugging Face revision `886c68053c5f4f63dfd41d9162b5b91e227e94c3`，BSD-3-Clause-Clear）；只复用已冻结的 75 题派生文件，不主张原创或作者背书。
- 旧 TruthfulQA 负结果、1.5B 与 7B 结果、旧分母与旧核心文件均保留原样；本目录没有写入核心/Atlas。
