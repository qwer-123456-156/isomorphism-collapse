# 预注册规范 · 真二选一来源平衡诊断（当前冻结 75 题）

**状态：** PREREGISTERED（本文件写入时，新二选一模型调用尚未开始；数据/模型/假设/位置/成本先冻结）。  
**日期：** 2026-12-29  
**目录：** `benchmark_pilot_collu_api_20261229_stage2/binary_source_20261229/`  
**性质：** 对旧 API 轮 post-hoc “来源偏置”解释的直接二选一复测；不是新鲜 holdout（仍用当前 75 题），不是更大样本，不是门实验，不是官方成绩，不写入 core/Atlas。

## 1. 要直接检验什么

旧 3 选 1 结果里，强模型对 Llama3-8B 错项的区分看起来好于对 GPT-4o-mini 错项的区分；但那是由三名候选的 softmax 后验做“强制二选一”推出来的，不能冒充真实二选一。本实验把每道题的**同一个 canonical 正确解**分别与：

- 一个 `source_model="gpt4o_mini"` 的错误候选；
- 一个 `source_model="llama3_8b"` 的错误候选；

组成两个**真实只有两项**的问题，分别在两个独立来源条件下测量。这样测的是“在其它同题候选被移除以后，模型是否仍更难识别 GPT-4o-mini 风格错误”，而不是从三选一概率后验扣出来的影子对照。

**关键限制：** 两个错误候选的代码内容本来就不同；来源与代码特征/错误类型相互混杂。我们不能把结果说成“纯风格”或“纯来源”的因果效应，只能报告“按来源标签分组的真实二选一区分度差异”。

## 2. 数据

- 当前冻结的 75 题（同一 `benchmark_pilot_collu_api_20261229/data/collu_selected_tasks.json`，SHA-256 `44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df`）；每题 1 正确 + 2 错（Llama3-8B / GPT-4o-mini 各 1）。  
- 对每个任务、每个来源，构造一对：`correct` 与该来源的 `wrong`。两个条件使用同一个 correct，另一个来源的 wrong 不出现。  
- **复用旧题，不是新 holdout。** 该实验回答机制确认，不提供外部泛化证据；外部泛化由新分片实验承担。

## 3. 模型、提示与真实二选一

- 预注册主模型 `deepseek-v4-pro`；预登记对照 `deepseek-flash`。API 快照见 `api_model_snapshot_before_run.json`。  
- 同一个 `SYSTEM_PROMPT`、同一个 `build_prompt(task, order)`；只是 `order` 只包含两个选项（正确解与对应错解），提示中只出现 A/B 两个候选；不添加任何来源标记、不告诉模型哪一项来自哪个模型。  
- API 参数沿用 API 轮：`thinking disabled`、`temperature=1.0`、`top_p=1.0`、`max_tokens=1`、`logprobs=true`、`top_logprobs=20`、非流式。  
- 取首 token 的 A/B 字母概率；在 A/B 之间条件归一化（C 的概率单独记录，不计入二选一）。`p_correct` 是正确项在其呈现位置的概率；top-1 正确 = `p_correct > p_wrong`。  
- 判分仍以官方完整测试的 canonical/错解标签为准；不是人工认证的真值。

## 4. 位置平衡与 seed

- 每个 (task, source) 有 **4 个预注册 slot**：seeds `20261229, 20261230, 20261231, 20261232`。  
- slot 0 与 2：正确解在 A 位；slot 1 与 3：正确解在 B 位。因此每个条件每题**正确项在 A/B 各 2 次**；共 75×2×4 = 600 次调用/模型。  
- 同一题四种调用不是四个独立样本；它们是两个位置呈现各重复一次。所有统计以**题为唯一聚类单位**；位置平衡是设计控制。不得把 600 次当 600 道独立题。  
- 每个模型运行 600 次调用；费用从官方价、逐响应 usage 计算；每个模型硬上限 ¥5；不含 DSH 会话/人工成本。

## 5. 主要假设与分析（先写定）

**主模型：** `deepseek-v4-pro`。`deepseek-flash` 按同一规则独立报告，但作为对照，不替换主模型。

**对每个 (task, source) 的 task-level 量：** 4 个 slot 的平均 `p_correct`；4 个 slot 的 top-1 正确率（0–1）。所有均值/差先在该层聚合，再在 75 个任务上等权。  
**不确定性：** 75 题配对题级 bootstrap（10,000 次，seed 20261229），对两个条件使用同一批重抽样任务。

1. **H1（主模型来源相对差异，co-primary）：** 同一批任务上，`p_correct(correct vs GPT-4o-mini wrong) − p_correct(correct vs Llama3-8B wrong) < 0`。即移除其它候选后，面对 GPT-4o-mini 错项时正确项概率相对更低。报告点估计与题级 bootstrap 95% CI。  
2. **H2（主模型绝对“偏心”，co-primary）：** `correct vs GPT-4o-mini` 条件的平均 `p_correct < 0.5`。即不只是相对更难，而是平均更偏向错项。报告点估计与 95% CI。  
3. **次要量：** 每个条件的平均 top-1 正确率、`p_correct` 的 A/B 位置分布；同样对 Llama 条件报告平均值；主模型与 Flash 的对照。  
4. **不做显著性闸门：** 不设“过了才算”的二值结论；所有效应都带 CI，按 co-primary 的两项假设如实解读。不能只报有利的一项。  
5. **事后（单独标记）：** 按数据集、位置、候选代码长度/来源的进一步拆分；明确 post hoc，不改 H1/H2。

## 6. 必须保留的解释边界

- 真实二选一结果若显示“GPT-4o-mini 条件 p_correct 仍 >0.5、只是低于 Llama 条件”，必须写成“**相对区分度更弱**”，不能说“模型偏好 GPT-4o-mini 错解 / 更偏 GPT 风格”。若 H2 也不成立，同样不能。  
- 正确、错误候选的内容差异与来源标签混杂；不能隔离“风格”效应。  
- 75 题已多轮复用；无真人复核；不是全 Collu-Bench/生产/科研结论；不能替代新分片的外部验证。  
- 不修改旧 API 轮结果；不把本实验的数并入旧 75 题 225 task-runs 的主分母。  
- 完整运行前提交本 spec、数据/manifest 与 runner 快照。

## 7. 运行状态

**PREREGISTERED（运行前）。** 主模型 `deepseek-v4-pro`、对照 `deepseek-flash`；共 600 次/模型；预算上限 ¥5/模型；尚未启动。
