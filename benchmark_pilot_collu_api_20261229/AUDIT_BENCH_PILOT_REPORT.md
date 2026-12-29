# AUDIT_BENCH_PILOT_REPORT · 托管 DeepSeek 强选择器复测（2026-12-29）

**总体状态：DONE（已真跑）；探索性小样本；预注册主终点为正，但仍为单分片、75 题、无真人复核，未写入核心/Atlas。**  
**一句话：** 用同一 75 题、同一提示、同一 visible/hidden 切分和同一测试门，把选择器换成托管 DeepSeek 模型后，预注册主模型 `deepseek-v4-pro` 的 B1 top-1 为 **50.2%**（题级聚类 95% CI 40.0–60.4%），对照 `deepseek-flash` 为 **57.3%**（46.7–67.6%），两者都通过“≥45% 且 CI 下界 >33.3%”的强能力门槛。I1 把自动接受的精确率提高到 **91.1% / 97.7%**，在同一复核预算下比 B2-matched 高 **40.3 / 26.5 个百分点**；代价是仍有 **44.9% / 41.3%** 的题-run 送审。前两轮“门有信号但选择器没能力”的瓶颈，这次被具体地移除了，但外部效度还没有建立。

**预注册：** 完整运行前已提交 [`a9622e8`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/a9622e8d436a1aaf8bb5fd50e27b455f07c9aeb3)（提交时间 2026-12-29 14:23:23 北京时间；本轮首个完整运行 API 请求 14:23:35）。唯一运行前修订是把温度从 0 改为 1.0，以取得非退化的首 token logprobs，详见 [experiment_spec_amendment_01.md](experiment_spec_amendment_01.md)。完整运行前只做过接口/概率形态冒烟，没有按题目表现调提示或门槛。

## 1. 本轮改了什么、没改什么

**没改：** 75 题数据、候选、visible/hidden 切分、选项顺序随机规则、3 个 seed（20261229/30/31）、`SYSTEM_PROMPT` 与 `build_prompt`、SC 规则、门、策略与指标定义。数据文件 SHA-256 仍是 `44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df`。

**改了：** 选择器改为托管 DeepSeek Chat Completions API；首 token 的 A/B/C 概率从 API 返回的 `top_logprobs` 取得，而不再是本地模型的整词表 logits。主模型预注册为 `deepseek-v4-pro`，`deepseek-flash` 是预登记对照。只调用 DeepSeek，没有调用或购买其他厂商模型。

**预注册能力门槛：** B1 top-1 点估计 ≥45.0% **且** 按题聚类 bootstrap 95% CI 下界 >33.3%（75 题有放回重采样，10,000 次，seed 20261229）。这比前两轮的“点估计 >33.3%”更严；它在本轮运行前写定。

## 2. 数据、模型与测量

- **数据：** Collu-Bench `lt-asset/collu-bench` 的 `train-00004-of-00005.parquet`，75 道困难子集（22 HumanEval + 53 MBPP），每题 1 参考解 + 2 个真实幻觉候选；数据文件逐字节复用前两轮。全量 13,233 行未跑，这不是官方成绩。  
- **模型：**  
  - 主模型：`deepseek-v4-pro`，API 显示名 DeepSeek-V4-Pro；官方价格页把当前版本列为 DeepSeek-V4-Pro-0813。  
  - 对照：`deepseek-flash`，API 显示名 DeepSeek-V4.1-Flash；官方价格页把当前版本列为 DeepSeek-V4.1-Flash-1214。  
  - 两者上下文/最大输出为 1,048,576 / 393,216 tokens（`GET /models` 返回）；模型权重不随本目录分发。  
- **API：** `https://api.deepseek.com/chat/completions`；本轮本机用 DSH `deepseek-account` 登录令牌与 `x-dsh-auth-token` 请求头，令牌只从本机凭证读取，**没有**写入仓库、日志或结果。  
- **参数：** `thinking={"type":"disabled"}`、`temperature=1.0`、`top_p=1.0`、`max_tokens=1`、`logprobs=true`、`top_logprobs=20`、非流式。温度修订原因见下。  
- **为什么改到 T=1：** 接口冒烟发现，`temperature=0` 时 `top_logprobs` 退化成“生成的那个字母为 0、其余全部 -9999”的一热分布，无法计算首字母概率、B2 阈值或校准；同一批 prompt 在 T=1 时返回非退化的有限 logprobs。这个比较发生在完整运行前，且没有比较正确答案来挑参数；详见修订文件。  
- **概率定义：** 从第一个输出位置的 `top_logprobs` 中，把去掉首尾空白后等于 A/B/C 的 token 变体按字母分组、概率相加，再在三者之间归一化。225/225 次调用中两模型都没有缺失 A/B/C 字母。虽然 T=1 时生成的单个字母不一定是 argmax（Pro 201/225、Flash 206/225 与 argmax 相同），选择一律用字母概率的 argmax；生成字母只用来审计。  
- **接口审计：** 每个模型 225 次调用，返回模型 id 全部与请求一致（Pro 225/225、Flash 225/225）；无重试；全部 `finish_reason="length"`（因 `max_tokens=1` 属预期）；每个模型 225 个唯一 response id。用户消息没有测试或隐藏标签。

## 3. 主终点：能力门槛通过

![图 1：能力门槛与同复核预算对照](figures/fig1_capability_and_gate.png)

| 选择器 | B1 top-1 | 题级聚类 95% CI | seed 20261229 / 30 / 31 | 门槛 |
|---|---:|---:|---:|---|
| `deepseek-v4-pro`（预注册主模型） | **50.2%**（113/225） | 40.0–60.4% | 50.7 / 49.3 / 50.7% | **通过** |
| `deepseek-flash`（预登记对照） | **57.3%**（129/225） | 46.7–67.6% | 58.7 / 56.0 / 57.3% | **通过** |

- 这是同一 75 题里第一次有选择器明确越过能力线。前两轮本地 1.5B/7B 的 B1 为 25.3%/28.0%，两轮都低于 33.3%，说明把前沿模型换进来之前，测试门受限于“选择器没有基本能力”。  
- **预注册主模型是 V4-Pro；事后不能因为对照更高就把 Flash 改称主模型。** 配对题级 bootstrap 的 Flash − V4-Pro B1 差为 **+7.1pp，95% CI −1.3 到 +16.0pp**，区间包含 0，因此“Flash 比 V4-Pro 强”目前只是点估计，不能当定论。  
- “Pro/Flash” 的名字不能当能力排序；官方模型版本显示 Flash 是更新的 V4.1-1214、Pro 是 V4-0813。本实验只能说明：在这个固定子集上，两者都算有能力；点估计 Flash 更高但不确定。  
- 3 个 seed 是同一 75 题的重复；聚类 bootstrap 以题为单位，不把 225 条当独立题。

## 4. 独立 visible 测试门的结果

策略定义完全沿用前两轮：B1 = top-1 直接接受；B2 = `p_top1<.5` 送审；B3 = 从同一首字母分布按 T=.8 抽 5 票的近似 SC；I1 = top-1 经 visible 测试门；I2 = SC 经 visible 测试门；B2 matched 和随机送审 B6 使用与 I1 相同的复核数。门只执行 visible 测试，不用隐藏测试或模型答案。

| 策略 | V4-Pro 精度 | V4-Pro 覆盖 | V4-Pro 复核数 | V4-Pro 净 | Flash 精度 | Flash 覆盖 | Flash 复核数 | Flash 净 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B1 | 50.2% | 100% | 0 | +1 | 57.3% | 100% | 0 | +33 |
| **I1** | **91.1%** | **55.1%** | **101** | **+102** | **97.7%** | **58.7%** | **93** | **+126** |
| I2 | 94.3% | 54.7% | 102 | +109 | 96.3% | 60.0% | 90 | +125 |
| B2 (.5) | 50.0% | 98.7% | 3 | 0 | 58.1% | 98.7% | 3 | +36 |
| B2 matched | 50.8% | 55.1% | 101 | +2 | 71.2% | 58.7% | 93 | +56 |
| 随机送审 B6 | 52.4% | 55.1% | 101 | +6 | 58.3% | 58.7% | 93 | +22 |

（“净”= 接受正确数 − 接受错误数；口径见 `compute_metrics`。）

**I1 的关键事实**

- Pro：接受 124/225（覆盖率 55.1%），其中 113 正确、11 错误，精度 91.1%；复核 101（44.9%）；全尝试错误接受 11/225=4.9%，条件错误接受 11/124=8.9%，负例内部错误接受 11/112=9.8%；B1 正确 top-1 被送审 0/113；队列纯度 100%；捕获 B1 错误 top-1 的召回率 101/112=90.2%；净 +102。  
- Flash：接受 132/225（58.7%），其中 129 正确、3 错误，精度 97.7%；复核 93（41.3%）；全尝试错误接受 3/225=1.33%，条件错误接受 3/132=2.27%，负例内部错误接受 3/96=3.13%；B1 正确 top-1 被送审 0/129；队列纯度 100%；捕获 B1 错误 top-1 的召回率 93/96=96.9%；净 +126。  
- **题级聚类 bootstrap（post hoc 区间，不改预注册门槛）**：I1 精度 95% CI 为 83.2–97.6%（Pro）、92.5–100%（Flash）；I1 覆盖率为 44.4–65.3%、48.4–68.9%；I1 复核比例为 34.7–55.6%、31.1–51.6%。  
- **同样本预算对照**：I1 − B2 matched 的精度差为 **+40.3pp**（95% CI +27.6 到 +53.9）[Pro]、**+26.5pp**（+15.3 到 +39.1）[Flash]；I1 − 随机送审为 **+38.7pp**（+27.4 到 +50.7）与 **+39.4pp**（+28.2 到 +51.2）。这些是真正确认“测试门比置信度阈值/随机送审更好”的对照，但仍是固定 75 题上的观察。  
- **B2 阈值几乎失效**：`.5` 阈值在两个模型都只送审 3/225，精度 50.0%/58.1%；把阈值提高到 .7 或 .9 也只到约 52.1%/50.4%（Pro）和 60.5%/63.5%（Flash）的精度，远低于 I1。强模型的 softmax 概率高度饱和，不能拿“自信”当作独立验证。  
- **I2 不是一致优于 I1**：Pro 的 I2（SC+门）净 +109，略高于 I1 的 +102；Flash I1 +126 略高于 I2 +125。SC 在两个模型都只修了 6/4 条，同时弄坏 3/3 条；I2 会漏掉 3 条原本正确的 B1 top-1。B3 近似 SC 的精度只有 51.6%/57.8%，与 B1 接近，不能替代执行门。  
- **残差**：I1 自动接受的错误不是平均分布的——Pro 的 11 条跨 6 个任务，Flash 的 3 条全部来自 `humaneval/91` 的三个 seed。这个任务、以及 `mbpp/72` 等，都是 visible 测试覆盖不足造成的漏网；不是置信度低导致。  
- 门本身对全部候选的统计在两个模型完全相同（同一批 225 个候选）：正确候选 75/75 过 visible，错误候选 131/150 被拒、19/150 漏过（12 个 GPT-4o-mini 错项、7 个 Llama3-8B 错项）。所以“门在两个模型上复现”应理解为**同一候选池的确定性门被两个不同选择器使用时都有效**，不是门的独立样本复现；I1 的操作点是新的。  
- 复核负担：I1 自动接受 55.1%/58.7%，仍有 44.9%/41.3% 要真人。没有真实人审、工时或费用数据，所以还不能说“省了多少成本”。

## 5. 诊断：置信度、来源与位置

![图 2：校准与候选来源](figures/fig2_calibration_and_sources.png)

**校准（p_top1 对 top1 是否正确）**

| 模型 | 平均置信 | 实际准确率 | Brier | ECE（10 桶） | 0.9–1.0 高分桶 |
|---|---:|---:|---:|---:|---|
| V4-Pro | .869 | .502 | .402 | .375 | n=123，准确率 50.4% |
| V4.1-Flash | .919 | .573 | .348 | .346 | n=167，准确率 63.5% |

这是典型的过度自信，且 Flash 更自信。这里 ECE 和 Brier 是 post hoc；置信度本身是“三个选项条件概率”的归一化结果。强模型的 raw probability 既不等于可靠性，阈值法也几乎退化为 B1。

**来源/风格**

- top-1 实际选择的来源：Pro 为正确 113、GPT-4o-mini 错项 93、Llama3-8B 错项 19；Flash 为正确 129、GPT-4o-mini 69、Llama 27。与本地 7B 的 129/33/63 相比，强模型选对的多了，但仍常被 GPT-4o-mini 风格的错解骗到。  
- 用现有三选一概率做的强制二选一 post-hoc 诊断：对 Llama3-8B 错项的按题平均胜率 Pro .787（CI .707–.858）、Flash .818（.733–.889）；对 GPT-4o-mini 错项 .533（.431–.636）、.627（.524–.724）。不是真二选一实验，不能替代对来源平衡二选一的正式验证。  
- 三条 visible 测试弱、只有一条断言的任务，是门漏网的高危区域；`humaneval/91` 的两模型系统性漏网、`mbpp/72` 的 Pro 三 seed 漏网都说明了这一点。  

**位置/顺序**

- 位置等权后的 B1：Pro .494、Flash .568，仍在门槛之上。  
- 正确项在位置 0/1/2 时：Pro .394/.485/.602；Flash .620/.470/.614。没有证据表明这次的正结果是一次幸运的位置不平衡；在 T=1 首 token 概率测量下，也不应把本地 7B 的强位置偏置直接照搬到 V4 模型。  
- 选项顺序仍按原规则独立打乱；不同 seed 的 top-1 选择变化任务数 Pro 19/75、Flash 18/75，说明顺序不是完全无关，但整体准确率按 seed 稳定在 Pro 49.3–50.7%、Flash 56.0–58.7%。

## 6. 具体案例

详见 [badcases_collu_api_20261229.md](badcases_collu_api_20261229.md)。核心两类：

1. **门没抓住 · `humaneval/91 is_bored`**：GPT-4o-mini 错解把“以单词 I 开头”写成 `sentence.startswith('I')`；三条 visible 都是返回 0 的简单例，hidden 的 `"Is the sky blue?" == 0` 才抓住它。V4-Pro 三个 seed 都选错且门通过（p=.989/.910/.652）；Flash 三个 seed 都选错且门通过（p=.998/.999/.904）。Flash 的 3 条 I1 误收全部集中在这个任务；V4-Pro 的 11 条误收中有 3 条是它。  
2. **门抓住了 · `mbpp/77 is_Diff`**：GPT-4o-mini 错解把“偶数和减奇数和”写成 `even_sum - odd_sum`；visible 的 `is_Diff(1212) == False` 直接失败。V4-Pro 三个 seed 都选了它，p=.9997/1.0/.9993，但全部送审；这是 p 接近 1 仍然靠执行测试抓到的案例。  
3. **visible 覆盖不足的第二个例子 · `mbpp/72 dif_Square`**：可见测试只有 `dif_Square(5)==True`，GPT-4o-mini 的 `n % 2 == 0 or n > 0` 对 5 返回 True、三 seed 都被 Pro 选中而门放过；hidden 的 `dif_Square(10)==False` 才失败。这个任务 Flash 三个 seed 都选对。

这些例子说明：**强模型把“选择器能力”补上后，剩余错误主要通过 visible 测试的覆盖缺口出现**；要继续提升端到端精确率，下一步该补的是测试/人审/独立证据，而不是再把选择器做大一点。

## 7. API 花费、性能与复现

| 项目 | V4-Pro | V4.1-Flash |
|---|---:|---:|
| 调用数 | 225 | 225 |
| 输入 tokens | 76,833 | 77,058 |
| 其中缓存命中 / 未命中 | 15,616 / 61,217 | 9,726 / 67,332 |
| 输出 tokens | 225 | 225 |
| API 墙钟合计（秒） | 247.22 | 94.46 |
| 门执行合计（秒） | 9.60 | 9.42 |
| API 估算费用（CNY） | **0.5617** | **0.1369** |
| 每 task-run 平均费用（CNY） | 0.00250 | 0.00061 |

- 两个模型都 225 次请求、全部在北京时间高峰价内；扣除缓存后费用合计 **¥0.6986**，远低于预注册的 ¥5 硬上限。费用来自每响应的 `usage` 与官方单价，而不是账户余额差分（同一 DeepSeek 账户也在支撑当前 DSH 会话；余额变化不能当作实验费用）。  
- 两模型单独跑完 3 个 seed 分别耗时约 257 秒和 104 秒（含本地门）；无重试、无评分异常、无 visible 门超时，门与构建时存储的 visible 标记 450/450 一致。  
- 数据与代码：`run_collu_api_pilot.py` 复用前两轮的 `build_prompt`、策略/指标函数；`posthoc_collu_api_diagnostics.py` 只读保存的 JSON/CSV；`make_figures_collu_api.py` 生成两张图。  
- 预注册规范与 manifest 见 [preregistration_manifest_before_full_run.json](preregistration_manifest_before_full_run.json)；文件 SHA-256 见 [environment_and_hashes.json](environment_and_hashes.json)。  
- 一致性审计：`validate_collu_api.py` 的 56 项检查全部通过（记录数、唯一 response id、返回模型、概率和、策略重算、成本逐条复算、预注册文件哈希、令牌泄漏扫描）；见 [validation_checks.json](validation_checks.json)。  
- 旧文件保护：上一轮本地清单的 439 个文件逐字节一致，7B 目录 34 个文件与 GitHub commit `7e2e55b` 一致，共 473 个旧本地文件未变；见 [old_core_integrity.json](old_core_integrity.json)。该文件也记录了本轮之前就存在的本地/GitHub 仓库覆盖差异（不是本轮造成的）。

## 8. 限制与不能声称的

- **样本与外部效度：** 75 题、单一 Collu-Bench 分片（2,646 行）的困难子集、3 选项；完整基准 13,233 行未跑。该 75 题已经被前两轮 + 本轮多次使用，不是新鲜 holdout；后续必须用新分片/新任务做独立确认。  
- **无真人复核：** 没有真实人审，没有工时/费用，也没有人审是否会接受这些候选的证据；“91–98% 精度”是相对冻结标签的自动精度，不是人工审核后的精度。  
- **门不是独立样本复现：** 门只执行 visible 测试，对固定 225 个候选的通过/拒绝是确定的；两个模型都有效不等于门在新样本上独立复现，也不等于对所有测试集都有同样灵敏度。  
- **没有新的二选一实验：** 来源偏好由三选一概率做后验推导，不能当真正 2 选项来源平衡证据。  
- **模型外部性：** 只测了同一家 API 的两个模型、同一提示、非思考模式、T=1；不能推出其他厂商、其他提示、带思考/工具、其他参数或模型版本的结果。V4-Pro 的定义是用预注册的主模型；名称不代表更强。  
- **门槛是本研究自行设定：** 45% + CI 下界 >33.3% 是 pre-registered 的 pilot 门槛，不是领域通用标准；n=75 的区间仍很宽。  
- **T=1 测量：** 是为了解决 API 在 T=0 返回一热 top_logprobs 的技术问题；它不同于本地整词表 logits，且 softmax 置信度不等于校准后的可靠性。  
- **成本与许可：** 费用只是 API 推理费；不包含 DSH 会话、代码运行/门、人审。DeepSeek API 模型权重未下载/分发；未做模型许可判断，数据许可见 [DATA_LICENSE_NOTE.md](DATA_LICENSE_NOTE.md)。  
- **状态：** 不是 Collu-Bench 官方结果；不是生产/芯片/材料/科研/教育/招聘/军事结论；未进核心/Atlas。旧 TruthfulQA、1.5B、7B 结果与分母不改。

## 9. 决策与下一步

本轮预注册判定为：主模型过强能力线，因此可以进入 I1 的门收益分析；I1 在同复核预算下显著优于 B2-matched / 随机送审，且没有误拒原本正确的 top-1。**但“门”仍需要外部验证，且仍有 41–45% 送审和 3–11 条残差误收。** 因此建议：

1. 先做**真人/作者审计**：19 个门漏网错误候选（尤其 `humaneval/91`、`mbpp/72`、`humaneval/77`、`humaneval/120` 等）和只有 1 条 visible 断言的任务；记录“错”是否真是规范违反、visible/hidden 的公平性、复核成本。  
2. 用**新分片/新题集**复做预注册能力门槛和 I1；不要只在当前 75 题继续加变体。  
3. 做**真二选一来源平衡实验**（正确 vs GPT-4o-mini 错、正确 vs Llama 错；位置平衡）验证来源偏置结论；最好补上多个来源的正确解，排除风格混淆。  
4. 在真实人工队列中测量**工时、接受率、复核后纠正率**；只有这些成本和外部复验都正向，才值得扩全量、多模型和产品化。  
5. 不建议现在投训练或产品化；R&D 的下一笔应是小额外部验证/人工审计，而不是更大基座训练。与前两轮相比，支持这一方向的新证据是：**强选择器确实存在，且门在这 75 题上把 precision 从约 50–57% 推到约 91–98%。**

## 10. 入口

- [RESULT_CARD.md](RESULT_CARD.md) — 一页结果卡  
- [badcases_collu_api_20261229.md](badcases_collu_api_20261229.md) — 具体错例与捕获例  
- [boundary_and_unverifiable.md](boundary_and_unverifiable.md) — 对外可不能声称什么  
- [author_5q_collu_api_pilot.md](author_5q_collu_api_pilot.md) — 作者 5 问（尚未口头自检）  
- [experiment_spec.md](experiment_spec.md) — 运行前预注册快照；[experiment_spec_amendment_01.md](experiment_spec_amendment_01.md) — 运行前温度修订  
- [data/collu_selected_tasks.json](data/collu_selected_tasks.json)  
- [results/deepseek-v4-pro/](results/deepseek-v4-pro/) · [results/deepseek-flash/](results/deepseek-flash/)  
- [results/api_cross_model_diagnostics.json](results/api_cross_model_diagnostics.json)  
- [figures/fig1_capability_and_gate.png](figures/fig1_capability_and_gate.png) · [figures/fig2_calibration_and_sources.png](figures/fig2_calibration_and_sources.png)
