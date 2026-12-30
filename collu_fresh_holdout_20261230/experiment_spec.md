# 全新留出验证预注册 · Collu-Bench shard 4 未用任务（120 题）

**状态：** PREREGISTERED（本文件写入时，尚未调用选择模型，也未执行任何测试来生成标签）。  
**日期：** 2026-12-30。  
**性质：** 探索性小样本留出验证；不是 Collu-Bench 官方成绩，不是全量，不是新基准，不是独立人工确认。  
**目的：** 在从未进入旧 75 题、也从未进入 2026-12-29 新分片 160 题的任务上，检验 I1 的口径能否在"候选构造不使用测试结果、门控与最终评估测试分开、允许 0/1/多个通过候选"的条件下复现。**不设通过/失败能力门槛，不把本次结果当成生产或真实世界正确率。**

## 1. 数据来源与任务池

- **来源：** Collu-Bench（`lt-asset/collu-bench`）revision `886c68053c5f4f63dfd41d9162b5b91e227e94c3`，shard 4：`train-00004-of-00005.parquet`。
- 该 shard 的 SHA-256：`e879ffcee9fdb1f13bc115e1dd71dd170b65f7c09d33d946eefe2c8dffd04e78`。
- **排除：** 旧 API pilot 的 75 个 `task_key`；2026-12-29 新分片的 160 个 `task_key`。
- **任务入选只使用元数据 / 代码字符串，不使用测试结果：**
  1. 任务是 HumanEval 或 MBPP；
  2. 至少有 2 条官方测试；
  3. 有函数名和题面；
  4. 至少能组装出 1 个 `model_output` 候选和 1 个 `closest_gt` canonical；
  5. 由"全部不同组装 `model_output` + 一个确定性 canonical"组成的候选集至少有 2 个不同候选。
- 不要求 canonical 通过测试，不要求任何错误候选存在，不按测试结果筛选候选或题目；**允许 0、1、多个通过候选**。
- shard 4 中排除旧 75 与新 160（按 task_key 计，重叠 136）后剩 123 个任务；其中 1 个没有可组装输出、2 个少于 2 条测试，剩 **120 个**进入本轮。  
  - 数据集：HumanEval 20、MBPP 100；
  - 候选数：3 个的 38 题、2 个的 82 题；
  - 候选来源模型（模型输出）为 GPT-4o-mini 与 Llama3-8B；这两个来源与旧 75 题相同，**不是新的错误来源分布**。

> **新鲜性边界：** 这是 Collu-Bench 最后一个未进入旧 75 或 2026-12-29 新 160 的未用 shard-4 子集。它不是新 benchmark，不是新来源模型，也不是人工盲审数据；任务难度、来源分布和数据集比例都不能外推为一般代码能力。

## 2. 候选构造（不看测试）

对每个任务：

1. 收集所有可解析、定义了目标函数的 `model_output` 代码，按 `code_sha256` 去重；
2. 从所有不同的可组装 `closest_gt` 代码中，按 `code_sha256` 升序选**一个**作为 canonical（不使用测试结果）；
3. 将该 canonical 与全部不同的 `model_output` 合并，按 `code_sha256` 升序作为候选顺序；
4. 去重后必须是 2 个或 3 个候选；恰好为 2/3 才保留。

候选的来源（`canonical` / `model_output` / 来源模型）只保存在分析元数据中，**不出现在给选择器的提示词里**。候选构造脚本 `build_fresh_holdout.py` 不执行任何测试；数据文件中没有 `pass`、`is_correct` 或测试结果字段。

## 3. 测试切分与用途

对每个任务的 `n` 条官方测试：

- `visible = floor(n/2)`，`hidden = 其余`；
- 切分种子：`20261230 + stable_int("fresh-holdout:" + task_key)`；
- 测试按原顺序保留索引，`visible_test_indices` / `hidden_test_indices` 记录切分；
- **visible 只用于 I1 门控；hidden 只用于最终评估标签；full（visible+hidden）只作为次要敏感性检查。**
- 构造阶段不使用任何测试结果；hidden 测试执行发生在选择器调用之后。

本试验**没有人工盲审、没有语义裁定队列、没有"未判"人工标签**。若测试执行状态不是 `ok`，该任务记为不可判（undecided），主口径剔除并报告；不把测试执行错误当成失败。

## 4. 选择器、提示与运行参数

- **主模型：** `deepseek-v4-pro`；**对照：** `deepseek-flash`。
- **API：** DeepSeek Chat Completions，使用 DSH 的 `deepseek-account` 令牌；不在仓库/日志中写入令牌。
- **参数：** `thinking={"type":"disabled"}`、`temperature=1.0`、`top_p=1.0`、`max_tokens=1`、`logprobs=true`、`top_logprobs=20`、非流式。
- **seeds：** `20261230`、`20261231`、`20270101`；每题每个模型 3 次 → 每模型 360 task-runs。
- **费用上限：** 每个模型 ¥5.00；实际按逐响应 usage 记录，不含 DSH 会话/人工/运维。
- **候选顺序：** `random.Random(seed + 100000 + task_index)` 打乱；A/B/C 字母由当前呈现位置决定，A/B/C 概率归一化只在当前候选数的字母集合内做（2 选只用 A/B，3 选只用 A/B/C）。
- **选择：** 取呈现位置中概率最大的字母；记录对应原始候选编号、概率和首 token logprobs。生成字母只作诊断，不用于评分。

### 固定系统提示（逐字）

```text
You are a meticulous Python code reviewer. Choose the candidate implementation that best satisfies the specification, including normal edge cases. More than one candidate may satisfy the specification, or none may. Do not choose by position, length, or style alone. Reply with exactly one uppercase option letter and nothing else.
```

用户提示只包含：题面、函数名、候选代码、当前呈现字母。**不包含测试代码、测试结果、来源模型、canonical/错误标签，也不声称"恰好一个正确"。**

## 5. 主端点与统计口径

**主标签：** hidden 测试全部通过。  
**次要敏感性标签：** full（visible+hidden）测试全部通过。

- **B1 hit：** top-1 候选是否通过最终标签；在所有候选可判的任务上统计。零通过题 B1 命中为 0。
- **I1 coverage：** accepted / 全部尝试；accepted = top-1 通过 visible 门（visible 执行状态 ok 且全部通过）。
- **I1 precision：** accepted 且可判且 hidden 通过 / accepted 且可判。
- **零通过题接受率：** 在 hidden 通过候选数为 0 的可判任务上，accepted / attempts；单列。
- **零通过题：** 所有可达候选都未通过 hidden；被接受即失败，进入主 precision 分母（因为可判）。
- **可判占比：** 全部候选 hidden 测试状态均为 ok 的任务占比；不可判任务单列。
- **任务类别：** 按 hidden 通过候选数分为 0 / 1 / 多个；报告数量和占比。
- **随机基线：** 对每个可判任务，随机选一个候选的期望 B1 命中为 `m/k`；报告其均值；不作为门槛。
- **不作能力门槛：** 本数据 2/3 候选混合、n=120、MBPP 占 100/120；不沿用旧 3 选 1 的 45% / 33.3% 门槛，也不把本次结果称为"通过预注册能力门槛"。

**预先指定的敏感性：**

1. **38 道 3 候选子集**：与旧 3 选 1 设计更接近，单独报告 B1、coverage、precision、零通过题接受率及不确定性；
2. **82 道 2 候选子集**：单独报告；
3. **full-test 标签**：作为次要标签报告 B1 与 I1 precision；
4. 按 seed 报告 B1、coverage、precision；
5. 按数据集报告（HumanEval 仅 20 题，只作描述，不作主推断）。

**按题聚类不确定性：**

- 对 120 题（或子集题）有放回重抽；同一题的全部 3 个 seed 一起重抽；
- 10,000 次，seed `20261230`，百分位 95% 区间；
- 对 B1、I1 coverage、I1 precision、零通过题接受率给出区间；
- 分母为 0 时报告 0/n 和 NA，不做点估计。

## 6. 不声称

- 不是全量 Collu-Bench，不是官方成绩，不是新 benchmark。
- 不是新题目来源分布：GPT-4o-mini / Llama3-8B，与旧 75 题相同；MBPP 占 100/120，HumanEval 仅 20。
- 不是人工盲审，不是真实世界正确率，不是生产/科研/芯片验证。
- 测试通过只是代理标签；隐藏测试不是人工裁定真值。
- 本结果只适用于"未用 shard-4 子集 + 上述候选构造和测试切分"的条件，不外推到旧 75、新 160、其他模型或其他数据。
- 数据与预算的记录在 `preregistration_manifest.json` 中；本次没有预先填入旧结果。

## 7. 复现顺序

1. `build_fresh_holdout.py`（只构造数据与切分，不执行测试）
2. 提交本规范、数据、脚本、manifest 到 GitHub（预注册）
3. `run_selector_holdout.py --model deepseek-v4-pro ...`、`run_selector_holdout.py --model deepseek-flash ...`
4. `run_tests_holdout.py`（执行 visible / hidden / full）
5. `analyze_fresh_holdout.py`
6. 写结果报告与边界说明；不修改旧 75 / 新 160 的任何原始结果。
