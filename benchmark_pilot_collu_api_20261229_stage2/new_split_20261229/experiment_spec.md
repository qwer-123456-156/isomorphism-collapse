# 预注册规范 · 独立新分片复验（Collu-Bench shards 0–3，160 题）

**状态：** PREREGISTERED（本文件写入时，模型完整运行尚未开始；数据已按下面的固定规则构建并冻结）。  
**日期：** 2026-12-29  
**实验目录：** `benchmark_pilot_collu_api_20261229_stage2/new_split_20261229/`  
**性质：** 探索性小样本外部复验；不是 Collu-Bench 官方成绩，不是全量 13,233 行，不是生产/科研结论；未进核心/Atlas。

## 1. 目标

旧三轮共用的 75 题来自单分片 `train-00004-of-00005.parquet`，且已被多次使用。本实验从**未使用的 shard 0–3**中取新任务，排除旧 75 题，预注册与 API 轮相同的选择器能力门槛和主终点，检验：

1. 在独立选出的新题、且候选来源模型换成新分片自带的模型后，`deepseek-v4-pro` 是否仍通过 B1 ≥45% 且题级聚类 95% CI 下界 >33.3% 的能力门槛；
2. 若通过，I1（top-1 + visible 单元测试门）相对 B1 / B2 / B2-matched / 随机送审是否仍有同复核预算下的增益；若未通过，如实报告未通过/不稳定。

**与本轮之前的关键差异（必须保留）：** 新 shard 的错误候选来源是九个 DeepSeek-Coder / CodeLlama / StarCoder2 模型，不是旧 75 题的 GPT-4o-mini / Llama3-8B。因此本实验同时改变了“任务集”和“错误候选来源分布”；它是新的独立题 + 新来源复验，不能把结果解释为“仅换题”的纯复制，也不能和旧 75 题池在一起算分母。

## 2. 数据与选择规则（运行前已冻结）

- **来源：** Collu-Bench `lt-asset/collu-bench` revision `886c68053c5f4f63dfd41d9162b5b91e227e94c3`，BSD-3-Clause-Clear；只使用 `train-00000`–`train-00003-of-00005.parquet`（未使用 shard 4）。分片 SHA-256 见 `results/data_build_audit.json` 与 `preregistration_manifest.json`。  
- **排除：** 旧三轮使用的全部 75 个 `task_key`（来自 `benchmark_pilot_collu_api_20261229/data/collu_selected_tasks.json`）全部排除；新数据与旧 75 题交集为 0。  
- **任务池：** 4 个新 shard 中 HumanEval+MBPP 共 2,469 行、409 个唯一 task_key；其中非旧题且至少有两份不同来源模型输出的任务 288 个；通过“至少 2 个测试、有可组装的完整通过参考解、至少 2 个不同来源模型的错误候选”后，可选题为 194 个（HumanEval 89、MBPP 105）。  
- **抽样：** 对每个数据集独立用固定选择种子 `20261229` + `stable_int('stage2-select:'+dataset)` 洗牌，各取 **80 题**；共 **160 题 = 80 HumanEval + 80 MBPP**。选择只看数据规则，没有看任何选择模型的成绩。  
- **候选：** 每题保留 1 个完整通过参考解（canonical）和 2 个来自**不同来源模型**的错误候选。来源模型选择沿用旧规则：按每个模型分别取一个确定性的错误候选，模型顺序用 `20261229+stable_int('option-models:'+key)` 确定。候选来源模型为九个 DeepSeek-Coder / CodeLlama / StarCoder2 模型；同族两个模型也可能同时作为来源。  
- **错误候选通过 visible 的候选级比例：** 39/320（12.2%）；其余 281/320 被 visible 门挡住。这是数据属性，不是模型结果。  
- **切分：** `visible=floor(n/2)`，`hidden=其余`，test-setup 与旧轮相同；`visible` 分布见审计；160 题中 83 题只有 1 条 visible 断言。  
- **冻结数据文件：** `data/collu_newsplit_160.json`，SHA-256 `39758cdfe8d7624ff4d717d3a6e851feece751a25898f0ab61247e74b23adb4d`。  
- **构建/审计脚本与结果：** `build_new_split.py`、`collu_common.py`、`results/data_build_audit.json`（含每个候选题和所有来源模型信息）。  
- **标签质量边界：** “正确/错误”以 Collu-Bench 官方完整测试为准，**不是人工资格审计后的真值**。旧 75 题的门漏网预审已经发现若干题面/命名序列/顺序存在语义模糊；新 160 题也没有逐题人审。所有结论须保留这个限制。

## 3. 模型、提示与 API 参数

- **选择器：** 预注册主模型 `deepseek-v4-pro`（API 显示 DeepSeek-V4-Pro）；预登记对照 `deepseek-flash`（DeepSeek-V4.1-Flash）。运行前快照见 `api_model_snapshot_before_run.json`。  
- **API：** `https://api.deepseek.com/chat/completions`；使用本机 DSH `deepseek-account` 登录令牌（运行时不写入仓库/日志/结果）。外部复现可用 API key（`--auth-mode api-key` + `DEEPSEEK_API_KEY`）。  
- **参数（与 API 轮一致）：** `thinking={"type":"disabled"}`、`temperature=1.0`、`top_p=1.0`、`max_tokens=1`、`logprobs=true`、`top_logprobs=20`、非流式。T=1 来自 API 轮的运行前测量修订（T=0 的 `top_logprobs` 为 one-hot，不可计算选项概率）；本实验不再做温度搜索。  
- **提示：** `SYSTEM_PROMPT` / `build_prompt(task, order)` 完全复用冻结的 `benchmark_pilot_collu_20261229/run_collu_acceptance_pilot.py`，三选项、其中恰有一个正确、顺序按 seed 随机；不针对新分片调提示。  
- **概率与选择：** 从第一个输出位置的 `top_logprobs` 按 A/B/C 字母变体求和并归一化；B1 由字母概率 argmax 决定，不依赖随机生成的单个字母。  
- **seed：** 20261229 / 20261230 / 20261231；每题 3 次 → **480 task-runs/模型**。3 次是同一 160 题的重复，不是 480 道独立题；推断按 160 题聚类。  
- **费用上限：** 每个模型 ¥5.00 硬上限；估计远低于此；费用按官方价与逐响应 usage 计算，不含 DSH 交互会话、人工复核和运维。  

## 4. 主终点与判定（先写定）

**主模型：** `deepseek-v4-pro`；对照 `deepseek-flash` 独立评估，不能替代主模型。  
**主终点：** B1 top-1 准确率（480 task-runs 合并；按题聚类 bootstrap 95% CI，160 题有放回，10,000 次，seed 20261229）。  
**能力门槛：** B1 top-1 **≥45.0%** **且** 题级聚类 bootstrap 95% CI 下界 **>33.3%**（三选一随机线）。与 API 轮相同。  
- 主模型未过门槛：报告“新分片未复验通过/不稳定”，不宣称端到端有效；不改题、不改提示、不换随机种子重新解释。  
- 主模型过门槛：再报告 I1 相对 B1/B2/B2-matched/B6-random 的 coverage、precision、复核数、队列纯度、召回、真解误拒、净正确接受和成本；I1 无增益或代价过高也如实报告。  
- 新分片若不通过，或与旧 75 题方向/幅度不同，**不得隐藏或只报旧 75 题**；旧 75 题结果仍按原口径保留。  

## 5. 必须一起报的指标

1. **选择器单独指标：** B1 top-1 点估计、题级聚类 95% CI、三个 seed 的准确率、按数据集/按来源模型/按呈现位置的准确率；跨 seed top-1 选择变化；校准（mean confidence、Brier、ECE，均按 `p_top1` 对 `top1_correct`，10 桶）。  
2. **门自身：** 在全部 3×160 个候选上的 pass/fail × correct/wrong 混淆、灵敏度（正确候选通过率）、错误漏网率（错误候选通过 visible 的比例）、正确候选误杀数；按来源模型报告。  
3. **整链 I1：** 全尝试误接受、已接受条件误接受、负例内部误接受；真解误拒/漏检；覆盖率；复核队列量与比例；队列纯度；错误 top-1 捕获召回率；净正确接受数。  
4. **同预算对照：** B1、B2(.5)、B2-matched（与 I1 相同复核数）、B6 随机送审（同复核数）；另报告 B3/I2 近似 SC 但不把它当强 SC。  
5. **成本/性能：** API token/CNY、墙钟、门执行时间；**无真人复核**、无真人成本/工时。  
6. **失败/异常：** 缺失字母、返回模型不一致、重试、门超时/错误、未能通过评分的情况；不得静默填补。  

## 6. 探索性/事后分析（单独标记，不改主结论）

- 位置/来源/数据集分层、跨 seed 方差、校准曲线、按来源的强制二选一后验（不是真二选一实验）。  
- 与旧 75 题的点估计对比（只可并列，不合并分母）。  
- 审核语义模糊任务、visible 测试覆盖不足；如做可见测试增强（半合成/合成），另立预注册说明，不与本主实验混算。  
- 任何“加题/删题/换来源/换提示/换温度”的变体均不进入本轮主结果。

## 7. 诚实边界

- 新分片同时改变了错误候选来源模型；因此即使通过，也只说“在新的独立任务 + 新来源分布上复验通过”，不说“纯任务外部效度”或“全 Collu-Bench/生产有效”。  
- 仍是 3 选项任务；不涵盖开放生成、token 级幻觉定位、真实软件工程或真实用户。  
- 无真人复核；标签为官方完整测试，未全量人工核验；门只执行可见测试。  
- 未跑全量 13,233 行、其他模型厂商、带思考/工具、全量提示搜索；AlchemyBench 等未跑项保持 SPEC_ONLY。  
- 旧 TruthfulQA、本地 1.5B/7B 负结果、旧 API 轮的负/混合事实和分母不改；本实验不进入 core/Atlas。  

## 8. 运行状态

**PREREGISTERED（运行前）。** 数据 SHA-256 `39758cdfe8d7624ff4d717d3a6e851feece751a25898f0ab61247e74b23adb4d`。  
完整运行（两模型各 480 task-runs）尚未启动；启动前须在 GitHub 提交本规范、数据/manifest 与 runner 快照。
