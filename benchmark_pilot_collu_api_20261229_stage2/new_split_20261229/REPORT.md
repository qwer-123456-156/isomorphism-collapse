# 独立新分片复验报告（Collu-Bench shards 0–3，160 题）

**状态：** DONE（两模型各 480 task-runs；探索性外部复验）。**日期：** 2026-12-29。**未进核心；公共 Atlas 仅有独立实验入口。**
**预注册：** commit `2cd24b0063a268785ae59470712b4abf105d690e`，运行前提交；数据 SHA-256 `39758cdfe8d7624ff4d717d3a6e851feece751a25898f0ab61247e74b23adb4d`。

> **2026-12-30 口径追补（重要）：** 本报告的 **95.01% / 99.07%** 是**构造后的固定三选一集合**上 I1 自动接受部分的 precision，不是全量正确率或真实世界正确率。错误候选由最终同一套官方完整测试筛选（canonical 必须全过、错误候选至少挂一条完整测试；每题固定 1 对 2 错；visible/hidden 在筛选后才切分，hidden 也参与构造），标签与候选构造不独立；无人工盲审。同题同 seed 交集、标签依赖、证据强弱和下一轮待冻结口径见 [POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md](POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md)。旧表数字不改，引用时按追补解读。

## 1. 设计一句话

从 Collu-Bench 未使用的 shard 0–3 中排除旧 75 个 task_key，取 **80 HumanEval + 80 MBPP = 160 题**；每题 1 个通过全部官方测试的 canonical 和 2 个来自不同来源模型的错解；3 个预注册 seed（20261229–31）= 每模型 480 task-runs。选择器实测 `deepseek-v4-pro`（预注册主模型）与 `deepseek-flash`（对照）；thinking disabled、T=1.0、top_logprobs=20，评分取首 token 的 A/B/C 条件概率；同一可见测试门与同一策略定义沿用旧冻结轮。

**必须同时报告的差异：** 新分片的错误候选来源是 9 个 DeepSeek-Coder / CodeLlama / StarCoder2 模型，而非旧 75 题的 GPT-4o-mini / Llama3-8B；题目没有按难度筛选。因此这是“新题 + 新来源”的独立复验，**不是同难度复制**，也不能把结果与旧 75 题合并分母。新分片整体比旧 75 题容易。

## 2. 预注册能力门槛

门槛：B1 top-1 ≥45% **且** 题级聚类 bootstrap 95% CI 下界 >33.3%（160 题、10,000 次、seed 20261229）。

| 模型 | B1 top-1 | 题级聚类 95% CI | 三个 seed | 门槛 |
|---|---:|---:|---:|---|
| `deepseek-v4-pro`（主模型） | **79.375%**（381/480） | 73.958–84.583% | 78.125 / 81.250 / 78.750% | **通过** |
| `deepseek-flash`（对照） | **88.542%**（425/480） | 84.167–92.500% | 90.625 / 88.125 / 86.875% | **通过** |

跨 seed：Pro 三个 seed 的样本标准差 0.01654、任务-题次方差均值 0.04722，160 题中 108 题三次全对、18 题三次全错；Flash 标准差 0.01909、任务-题次方差均值 0.02778，132 题三次全对、8 题三次全错。

## 3. I1 与同复核预算策略

I1 = top-1 候选经 visible 单元测试，门失败才送审。precision 分母为已接受数，coverage 分母为全部 480 task-runs。区间为 post hoc 题级聚类 bootstrap（95%，10,000 次，seed 20261229）。

| 模型 | 策略 | precision（95% CI） | coverage（95% CI） | 复核 | 净正确接受 |
|---|---|---:|---:|---:|---:|
| V4-Pro | **I1** | **95.01%**（91.36–98.16） | 83.54%（78.75–88.33） | 79（16.46%） | **+361** |
| V4-Pro | B2 matched | 83.79%（78.39–88.86） | 83.54% | 79 | +271 |
| V4-Pro | 随机送审 B6 | 79.55%（73.98–84.95） | 83.54% | 79 | +237 |
| V4-Pro | I2（SC+门，仅对照） | 95.17% | 81.88% | 87 | +355 |
| Flash | **I1** | **99.07%**（97.43–100） | 89.38%（85.21–93.33） | 51（10.63%） | **+421** |
| Flash | B2 matched | 93.71%（90.45–96.54） | 89.38% | 51 | +375 |
| Flash | 随机送审 B6 | 88.58%（84.11–92.68） | 89.38% | 51 | +331 |
| Flash | I2（SC+门，仅对照） | 99.07% | 89.17% | 52 | +420 |

**同复核预算增益（post hoc）：**
- I1 − B2 matched precision：Pro **+11.22pp**（CI +6.84 到 +16.02）；Flash **+5.36pp**（CI +2.64 到 +8.50）。
- I1 − 随机送审 precision：Pro **+15.46pp**（CI +10.88 到 +20.30）；Flash **+10.49pp**（CI +6.55 到 +14.74）。

**I1 三口径：**

| 指标 | V4-Pro | Flash |
|---|---:|---:|
| 已接受 / 正确 / 错误 | 401 / 381 / 20 | 429 / 425 / 4 |
| 全部尝试误接受 = wrong / 480 | 4.17%（20/480） | 0.83%（4/480） |
| 已接受条件误接受 = wrong / accepted | 4.99%（20/401） | 0.93%（4/429） |
| 负例内部误接受 = wrong / B1 本来错误 | 20.20%（20/99） | 7.27%（4/55） |
| 正确 top-1 被送审（误拒） | 0/381 | 0/425 |
| B1 错误 top-1 被门抓住（召回） | 79.80%（79/99） | 92.73%（51/55） |

门捕获错误 top-1 的召回率按 `gate_top1_pass` 与 B1 是否正确直接计算；门漏过的错误 top-1 就是残差误收。

## 4. 门本身（与模型无关的候选级统计）

160 题 × 3 选项 = 480 个候选：160 个正确、320 个错误。visible 测试门结果：正确候选 160 pass / 0 fail；错误候选 39 pass / 281 fail。因此候选级：pass 精度 80.40%、正确候选通过率 100%、错误候选拒绝率 87.81%、错误候选泄漏率 12.19%。

每模型 top-1 与 SC 的门一致性 960/960，超时/错误 0。Pro 唯一门执行 504 次、Flash 485 次（脚本按候选执行结果共享，不对模型重复计费；此数为实际执行/复用记录的口径）。门漏过的 39 个错误候选与模型正确/错误 top-1 的关系见各模型 `gate_top1` 统计；残差误收来自 top-1 恰好选中并通过这些泄漏候选。

## 5. 位置、校准与来源（post hoc，不是能力门的一部分）

- **位置：** 正确解在位置 0/1/2 的题次分别为 155/145/180。Pro 准确率 68.39% / 75.86% / 91.67%，位置均衡 78.64%；Flash 93.55% / 82.76% / 88.89%，位置均衡 88.40%（与总体接近，但位置效应在 Pro 上存在）。top-1 选中位置 Pro 115/143/222，Flash 166/134/180。
- **校准：** Pro 平均置信 0.890、实际 0.794、Brier 0.1484、10-bin ECE 0.1154；Flash 0.964 / 0.885、Brier 0.0920、ECE 0.0861。两者都系统性高估；不能用置信阈值代替门。
- **来源：** 错误候选来源包括 codellama_7b/13b/34b、starcoder2_3b/7b/15b、deepseekcoder_1.3b/6.7b/33b；同族模型可能各提供一个错解。来源与代码难度/错误类型混杂，本实验不作为来源因果归因。

## 6. 模型比较（post hoc）

新分片上 Flash B1 高于 Pro：**+9.17pp**（配对题级 CI +3.96 到 +14.38）；I1 precision 差 **+4.06pp**（CI +1.28 到 +7.40）。这与旧 75 题的 +7.1pp（CI −1.3 到 +16.0，跨 0）不同；新分片对 Flash 更有利。预注册主模型仍是 V4-Pro，不能因新分片结果换成 Flash，也不把 Flash 点估计当定论。

### 6.1 同题同 seed 接受集交集（2026-12-30 追补，post hoc）

按 task_index × run_seed 对齐后，480 个 cell 中：

| 类别 | cell 数 | 完整测试失败数 |
|---|---:|---:|
| 两模型都接受 | 378 | Pro 20；Flash 4 |
| 仅 Pro 接受 | 23 | Pro 0 |
| 仅 Flash 接受 | 51 | Flash 0 |
| 两模型都不接受 | 28 | — |

所有完整测试失败都在共同接受的 378 个 cell 里，各自独有的接受集均为 0 失败。共同接受中 362 个 top1 候选编号相同（358 个两边通过、4 个两边失败），16 个不同（全部为 Pro 错、Flash 对）。"共同接受"不能假定候选相同。按题配对 bootstrap：整体 precision 差 Flash−Pro 为 +4.06pp（95% CI +1.28 到 +7.40）；仅共同接受集内为 +4.23pp（+1.32 到 +7.77）。4 个"同候选双失败"cell 去重后只有 2 道题（mbpp/722 task_index 146 三个 seed；humaneval/79 task_index 28 一个 seed），重复 seed 不是独立题。按题去重，20 个 Pro 失败 cell 来自 9 道题，4 个 Flash 失败 cell 来自 2 道题。完整表与区间口径见追补文件。

## 7. 数据与运行校验

- 来源分片 SHA-256 与行数见 `results/data_build_audit.json`；新分片与旧 75 题重叠 0；每候选来源模型与测试标签可追溯。
- 独立校验脚本 [validate_newsplit.py](validate_newsplit.py) 运行结果见 `results/validation_checks.json`：**59 项检查全部通过**，包括数据/预注册 hash、两模型各 480 条、唯一响应、A/B/C 概率和为 1、argmax 与标签一致、逐次成本重算、门计数一致。
- 运行成本：V4-Pro ¥1.4213622（480 次），Flash ¥0.32978176（480 次），合计 **¥1.75114396**（全部高峰价、无重试）；不含 DSH 会话/人审/运维。
- **异常记录：** Flash 的 `generated_token` 有 3/480 为 `D`（两个模型 480 次均能提取 A/B/C 概率且无缺失字母；评分始终用概率 argmax，不用生成字母）。这是需要保留的 API 输出异常，不修改评分；不影响 B1/I1 的概率计算，详见 `results/deepseek-flash/posthoc_diagnostics.json` 的 `measurement_and_cost.generated_letter_counts`。V4-Pro 生成字母全为 A/B/C。

## 8. 限制与不声称

- 探索性小样本，160 题来自 shard 0–3，不是全量 13,233 行，也不是新鲜官方测试集之外的数据；已多轮使用旧 75 题，但本次新 160 题与旧 75 题不重叠。
- 错误候选来源改为较弱模型族，"新分片更容易"是显见差异；不能把 I1 增益幅度与旧 75 题直接比较谁更难/更稳。
- 无真人复核；官方测试标签未全量人工认证；门是确定性测试执行，不是生成测试，也不含人审/运维成本。
- **候选构造与评估标签不独立：** 错误候选由最终同一套官方完整测试筛选（canonical 全过、错误候选至少挂一条；任务资格要求至少 2 个不同来源错误候选）；visible/hidden 在筛选后才切分，hidden 也参与构造。选择器没看测试，但候选集合被固定为每题 1 对 2 错；这些数字是构造条件下的自动接受 precision，不是真实世界无偏正确率。详见 [POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md](POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md)。
- **证据强弱：** task_index 146 是容差约定不清的语义边界；28 是 0 输入边界待核实；7 是题面明确要求从小到大、候选却按输入顺序返回的明确违规。官方测试标签不是人工裁定真值。
- 未跑全量、AlchemyBench、其他厂商、思考/工具模式、全量提示搜索；均为 SPEC_ONLY/未跑。
- 旧 API pilot、TruthfulQA、本地 1.5B/7B 负结果与旧核心哈希均未修改。

## 9. 复现

```powershell
python build_new_split.py            # 构建数据；结果只依赖缓存分片
python run_newsplit_pilot.py --model deepseek-v4-pro --out-dir results/deepseek-v4-pro --resume
python run_newsplit_pilot.py --model deepseek-flash --out-dir results/deepseek-flash --resume
python analyze_newsplit_pilot.py     # post hoc 诊断、bootstrap、校准、位置
python validate_newsplit.py          # 独立一致性检查
```

运行前已提交 `experiment_spec.md`、`preregistration_manifest.json`、数据与 runner 快照。Python 依赖和模型/数据快照见根 README 与 `api_model_snapshot_before_run.json`。
