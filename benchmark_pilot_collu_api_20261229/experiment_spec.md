# 预注册规范 · Collu-Bench 衍生试点：托管强模型选择器（DeepSeek API）

**状态：** PREREGISTERED（完整实验尚未开始；技术冒烟后的唯一修订见 `experiment_spec_amendment_01.md`：温度由 0 改为 1.0 以取得非退化的首 token logprobs）。  
**日期：** 2026-12-29  
**性质：** 同一 75 题上的探索性小样本；不是 Collu-Bench 官方成绩，不是生产/芯片/材料/科研结论；不写入核心/Atlas。

## 1. 问题

前两轮（Qwen2.5-Coder-1.5B-Instruct、Qwen2.5-Coder-7B-Instruct GGUF Q4_K_M）在同一 75 题上的 B1 top-1 分别为 25.3%、28.0%，均未通过旧能力线。本轮问两个问题：

1. 一个更强的托管模型，在同一冻结任务、同一提示和同一测试切分上，能否通过明确高于随机的**强选择器能力门槛**？
2. 若能通过，独立 visible 测试门 I1 相对 B1/B2/B3 和同复核预算控制（B2 matched、随机送审）是否仍有增益；若不能，就把结果如实记录为强模型也未过能力门槛。

## 2. 冻结数据与切分

- 数据：Collu-Bench `lt-asset/collu-bench` 的 75 题困难子集（22 HumanEval + 53 MBPP），每题 1 个参考解 + 2 个真实幻觉候选（Llama3-8B / GPT-4o-mini）。  
- 数据文件：`data/collu_selected_tasks.json`，SHA-256 `44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df`。与前两轮逐字节相同。  
- visible 测试 = floor(n/2)，hidden = 其余；模型始终看不到测试。  
- 3 个 seed：20261229 / 20261230 / 20261231；题目顺序、候选呈现顺序、SC 抽样编号、随机候选编号均复用前两轮的确定性规则，不重新抽。  
- 75 题 × 3 seed = 225 task-runs。3 次是同一 75 题重复，不能把 225 当独立 225 题；推断以题为单位聚类。

## 3. 模型与接口

**主模型：** `deepseek-v4-pro`（DeepSeek-V4-Pro，账户 API 目录显示名；API id `deepseek-v4-pro`）。  
**预登记对照：** `deepseek-flash`（DeepSeek-V4.1-Flash，API id `deepseek-flash`）。两个模型分别独立评估；主结论以 `deepseek-v4-pro` 为准，flash 不替代主模型结论。

- 接口：`https://api.deepseek.com/chat/completions`（OpenAI 格式）。  
- 鉴权：本轮本机使用 DSH `deepseek-account` 登录令牌，通过 `x-dsh-auth-token` 请求头发送；脚本从本机凭证文件读取，不把令牌写入仓库、结果或日志。也支持用 `DEEPSEEK_API_KEY` 作为 `Authorization: Bearer` 的复现方式；两种鉴权不应改变模型输出口径。  
- 模型参数：`thinking={"type":"disabled"}`，`temperature=1.0`，`top_p=1.0`，`max_tokens=1`，`logprobs=true`，`top_logprobs=20`，`stream=false`。温度修订的原因与时间见 `experiment_spec_amendment_01.md`。  
- 提示词：直接复用冻结的 `benchmark_pilot_collu_20261229/run_collu_acceptance_pilot.py` 中的 `SYSTEM_PROMPT` 与 `build_prompt(task, order)`，两条消息（system + user）按原顺序发给 Chat Completions；不添加针对 DeepSeek 的通用提示，也不做任何提示词搜索。  
- 计分：使用返回的第一个输出位置的 token logprobs。将 `top_logprobs` 中所有解码 token 去除首尾空白后恰好为 `A`/`B`/`C` 的条目按字母分组（同字母的多种 token 形式概率相加），再对 A/B/C 三组的概率归一化。缺失字母按 0 计，并在记录中保留 `missing_letters`；若三组全缺失则记录为评分失败并中止运行，不做静默填补。  
- 记录每次响应的 `id`、返回的 `model`、`system_fingerprint`、`finish_reason`、`usage`、时间戳、重试次数、实际请求参数和 A/B/C 概率。若返回的 `model` 与请求 id 不一致，记录异常。  
- 成本：按官方公开单价（2026-12-29 查询）从每次 `usage` 计算：  
  - `deepseek-flash`：输入缓存命中 空闲 0.02 / 高峰 0.04 元每百万 tokens；缓存未命中 空闲 1 / 高峰 2；输出 空闲 4 / 高峰 8。  
  - `deepseek-v4-pro`：缓存命中 空闲 0.15 / 高峰 0.30；缓存未命中 空闲 4.5 / 高峰 9.0；输出 空闲 13.5 / 高峰 27.0。  
  - 高峰：北京时间周一至周五 9:00–12:00、14:00–18:00；其余为空闲（周末/法定节假日按官方规则）。  
  - 实验 API 费用硬上限：**¥5.00**；估算达到上限即停止后续请求并保留已运行记录。

## 4. 策略与指标（完全复用前两轮定义）

复用 `benchmark_pilot_collu_20261229/run_collu_acceptance_pilot.py` 中的策略和指标函数：

- B1：top-1 候选直接接受。  
- B2：`p_top1 < 0.50` 送审，其余接受。  
- B3：从同一首字母分布按 `SC_TEMPERATURE=0.8` 抽取 K=5 票，并列时按 `p_by_candidate` 破平；这是“近似 SC”，不是多次真实生成。  
- B4：均匀随机候选。  
- B5：全部人工复核（上界）。  
- B6：与 I1 同复核数量的随机送审（同预算对照）。  
- I1：top-1 候选经 visible 测试门；门失败才送审。  
- I2：SC 候选经 visible 测试门；门失败才送审。  
- B2 matched：按 `p_top1` 最低者送出与 I1 相同数量的复核。  
- 指标：coverage、precision、三类 false-accept 分母、top-1-correct 被送审比例、净正确接受、复核负担/队列纯度/召回等，均用前两轮的 `compute_metrics`。门仍只执行 visible 单元测试，不用 hidden 测试或模型答案。

## 5. 能力门槛（先于任何完整运行写定）

**主分析：** 对每个模型，把 225 条 task-run 合并计算 B1 top-1 准确率（等于 3 个 seed 的平均）。  
**强选择器能力门槛：** 点估计 **B1 top-1 ≥ 45.0%** **且** 按题聚类 bootstrap 95% 置信区间下界 **> 33.3%**（三选一随机线）。  
- 聚类 bootstrap：以题为单位、有放回抽 75 题，每次把抽中题的 3 条 run 全部纳入；10,000 次重采样；百分位区间；固定随机种子 20261229。  
- **先看主模型 `deepseek-v4-pro` 是否过门槛。** 若未过：结论是“V4-Pro 仍未过本轮的强选择器能力门槛”，报告 B1 与诊断，不拿 I1 的 precision 宣称端到端有效。  
- 若主模型过门槛，再比较 I1 与 B1/B2/B3/B2 matched/B6 的 coverage、precision、复核量、队列纯度、召回、真解漏检、净正确接受和成本；即使过门槛，I1 无增益或复核过多也如实报告。  
- 对照模型 `deepseek-flash` 独立按同一门槛评估，不能替换主模型。  
- 不为通过门槛而改提示、模型参数、判断题、增加 seed 或删结果；所有未预注册分析明确标为 post hoc。

## 6. 次要/事后分析（不改主结论）

预定的次要分析：校准（mean confidence、Brier、ECE，用真实 `p_top1` 对 `top1_correct`）、位置偏置（正确项在 0/1/2 位时的条件准确率与位置等权准确率）、来源分布（top-1 选了哪个来源）、门对全部 225 个候选的通过/失败与来源、超时/失败次数、每次 API 与门的耗时/token/费用、A/B/C 缺失情况。  
可做但明确记为 post hoc：同题 3 个 seed 的 top-1 变化、真实二选一来源对照的后续计划。所有旧 1.5B/7B/TruthfulQA 结果和分母都不改。

## 7. 判定与停止

- 若 V4-Pro 未达 ≥45% 且 CI 下界 >33.3%：停止在本轮继续加模型/prompt；报告“强模型也未过能力门槛”，不追加资源。  
- 若 V4-Pro 过门槛：继续分析 I1；只有 I1 在同复核预算下相对 B2/随机送审有明确增益，才谈端到端有用。  
- API 费用达到 ¥5.00 硬上限即停止；不调用其他厂商模型；不修改旧结果。  
- 本轮的 API 预算来自现有 DeepSeek 平台账户余额（截至运行前约 ¥59）；当前 DSH 会话与实验共享该账户，余额变化不等于实验成本，实验成本以每次 usage 计算。
