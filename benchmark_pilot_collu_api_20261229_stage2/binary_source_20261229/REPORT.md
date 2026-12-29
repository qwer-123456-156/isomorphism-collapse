# 真二选一来源平衡诊断报告（冻结 75 题）

**状态：** DONE（两模型各 600 次调用；对冻结 75 题的真实二选一机制诊断）。**日期：** 2026-12-29。**未进核心；公共 Atlas 仅有独立实验入口。**
**预注册：** commit `91f0cd32667061fbad3748070e967b4d50707589`，在完整运行前提交。数据仍为当前冻结的 75 题（SHA-256 `44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df`），**不是新鲜 holdout**。

## 1. 设计

每题取同一个 canonical 正确解，分别与一个 GPT-4o-mini 错解、一个 Llama3-8B 错解组成**真实只有 A/B 两个选项**的题。四 seeds（20261229–32）中正确解在位置 A 两次、位置 B 两次（每 task×source 精确位置平衡）；两模型各 75 × 2 × 4 = **600 次调用**。T=1.0、thinking disabled、top_logprobs=20、max_tokens=1；首 token 的 A/B 概率在 A/B 间条件归一化，C 单独记录但不进入二选一。**本实验不运行门、不做 self-consistency、不重跑选择器**。主模型 V4-Pro，Flash 为预登记对照。

## 2. 主假设（co-primary，主模型）

以 75 题为唯一聚类单位：每题对某来源的 4 个 slot 先平均，再在 75 题上等权。题级配对 bootstrap（10,000 次，seed 20261229）。

| 假设 | 点估计 | 95% CI | 结论 |
|---|---:|---:|---|
| H1：mean p_correct(GPT-4o-mini 条件) − mean p_correct(Llama 条件) < 0 | **−0.2721** | **[−0.3352, −0.2082]** | **成立**（相对更难） |
| H2：mean p_correct(GPT-4o-mini 条件) < 0.5 | **0.4829** | [0.4122, 0.5534] | **不成立**（CI 跨 0.5） |

**解释：** V4-Pro 对 GPT-4o-mini 错项条件的区分度显著低于 Llama 条件；但不能说它“偏向 GPT-4o-mini 错解”或“更喜欢 GPT 风格”——绝对均值点估计略低于 0.5，但区间跨过 0.5，H2 未获支持。两种错解的代码内容、错误类型与来源标签混杂，因此只能谈“按来源标签分组的真实二选一区分度差异”，不能作纯风格/纯来源因果归因。

## 3. 各条件均值和 top-1 正确率

| 模型 | 条件 | mean p_correct（95% CI） | top-1 正确率（95% CI） | 位置均衡 top-1 |
|---|---|---:|---:|---:|
| V4-Pro | GPT-4o-mini 错项 | 0.4829（0.4122–0.5534） | 46.67%（38.33–55.00） | 46.67% |
| V4-Pro | Llama3-8B 错项 | 0.7550（0.6914–0.8163） | 76.00%（68.67–82.67） | 76.00% |
| Flash | GPT-4o-mini 错项 | 0.6191（0.5310–0.7055） | 62.00%（52.67–71.33） | 62.00% |
| Flash | Llama3-8B 错项 | 0.8538（0.7855–0.9131） | 87.00%（80.00–93.00） | 87.00% |

Flash 的 H1 差 **−0.2347**（CI −0.3235 到 −0.1455），方向与主模型一致；Flash 的 GPT 条件均值 0.6191（CI 0.531–0.7055）**高于** 0.5，H2 同样不成立。位置均衡 top-1 与总体相同（每 task×source 正好 A/B 各两次，且无缺失）；更细的 A/B 条件表见 `results/binary_analysis.json`。

**对照模型差（post hoc）：** Flash − Pro 的 mean p_correct：GPT 条件 +0.1362（CI +0.0702 到 +0.2031）；Llama 条件 +0.0988（CI +0.0567 到 +0.1422）。与旧 3 选 1 轮一致，Flash 在本诊断的四个条件上都更高，但这是对同一 75 题的事后对照，不能替换主模型或当成新 holdout 的泛化证据。

### 3.1 强位置效应（post hoc；不能忽略）

每个 task×source 的四个 slot 中，正确解在 A、B 各出现两次，所以总体均值是位置平衡的。但按位置拆开后差异很大：

| 模型 | 条件 | A 位 mean p_correct / top-1 | B 位 mean p_correct / top-1 |
|---|---|---:|---:|
| V4-Pro | GPT-4o-mini 错项 | 0.2976 / 26.00% | 0.6682 / 67.33% |
| V4-Pro | Llama3-8B 错项 | 0.6035 / 58.67% | 0.9064 / 93.33% |
| Flash | GPT-4o-mini 错项 | 0.7077 / 72.00% | 0.5305 / 52.00% |
| Flash | Llama3-8B 错项 | 0.8895 / 91.33% | 0.8180 / 82.67% |

- Pro 与 Flash 的位置方向不同；Pro 表现出“正确解在 B 位时更容易选对”，Flash 在 GPT 条件上则相反。逐 seed 数字因此随位置交替（每 seed 只有一个位置），不能按 seed 解读 H1/H2 稳定性。
- **在两个位置内，GPT 条件的 p_correct 都低于 Llama 条件**（Pro A：0.2976 vs 0.6035，B：0.6682 vs 0.9064；Flash A：0.7077 vs 0.8895，B：0.5305 vs 0.8180）。所以 H1 的方向不是由 A/B 位置不平衡造出来的；位置平衡设计是必要的控制。更细的逐 seed 表见 [cost_and_stability.md](../cost_and_stability.md)。

## 4. 数据质量与运行审计

| 项目 | V4-Pro | Flash |
|---|---:|---:|
| 调用数 | 600 | 600 |
| API 返回模型全部符合 | 600/600 | 600/600 |
| finish_reason=length | 600 | 600 |
| 最大尝试次数 | 1 | 1 |
| 缺 A 或 B 的记录 | 0 | 0 |
| 缺 C 的记录 | 132（C 非选项，不计入二选一） | 0 |
| 平局（p_correct = p_wrong） | 0 | 0 |
| 生成字母计数 | A 202 / B 398 | A 344 / B 256 |
| 输入 tokens | 170,292 | 170,892 |
| API 用时（秒） | 586.64 | 274.19 |
| 费用（CNY） | **0.7726488** | **0.27211968** |

- **需要保留的异常：** Pro 有 132/600 次 top-20 对数概率中缺少 `C`；但 A、B 两项在全部 600 次均存在，A/B 条件归一化只使用 A/B。`p_correct` 最小值 7.84e-06、最大值 0.99999912，没有 0/1 饱和。该异常不改变主指标。
- 成本为官方价按逐响应 usage 计算，全部为高峰价、无重试；不含 DSH 会话/人审/运维。两模型合计 **¥1.04476848**。
- 分析脚本断言了 600 条唯一 (task, condition, seed)、每单元 4 条、A/B 各两条，并重算了题级均值；记录与汇总在 `results/binary_analysis.json`、两模型 `records_all.json` / `summary.json`。分析脚本 [analyze_binary_source.py](analyze_binary_source.py) 可直接重跑。

## 5. 边界

- **不是新 holdout：** 仍用已经多轮复用的 75 题；只回答“把这题改成真实二选一后，来源分组差异是否仍在”，不提供外部泛化证据。新分片实验（[new_split_20261229/REPORT.md](../new_split_20261229/REPORT.md)）承担新鲜外部复验，但它是另一批题且候选来源也换了。
- 本实验不含门、不含 SC、无真人复核；标签是官方完整测试而非人工认证。
- 不能把本结果写进旧 API 轮 225 task-runs 的主分母，也不能把 600 次调用当 600 道独立题。
- 正确/错误代码内容与来源混杂；“来源偏置”的机制解释仍不能被隔离。
- 旧 API 轮、新分片轮、TruthfulQA、1.5B/7B 本地负结果与旧核心哈希均未修改。

## 6. 复现

```powershell
python run_binary_source_pilot.py --model deepseek-v4-pro --out-dir results/deepseek-v4-pro --resume
python run_binary_source_pilot.py --model deepseek-flash --out-dir results/deepseek-flash --resume
python analyze_binary_source.py
```

运行前预注册、数据 hash、runner 与 API 快照已提交（commit `91f0cd32`）。
