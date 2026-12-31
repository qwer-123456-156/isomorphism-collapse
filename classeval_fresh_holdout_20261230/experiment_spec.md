# ClassEval 新留出实验预注册

**状态：** `PREREGISTERED_BEFORE_ANY_GENERATION_OR_SELECTION_CALL`  
**日期：** 2026-12-30。  
**性质：** 探索性、小样本、方法演示；不是新 benchmark、不是 ClassEval 官方成绩、不是确认性验证、不是独立人工审核。  
**本轮：** 未调用任何生成/选择 API；冻结后按阶段运行。  
**设计依据：** [设计草案](../new_holdout_design_20261230/PROTOCOL_DRAFT_20261230.md)。本文件把草案落到实际数据源、模型、预算和脚本；实际值与草案不同之处在 §2、§4、§7 明确列出。

## 0. 本轮要回答什么

在一个从未在本项目使用过的类级代码任务集上，测量：

- 选择器 top-1 是否选中任意最终通过候选（B1 hit）；
- public 门接受后的 coverage 与 precision；
- 零通过候选任务上的错误接受；
- 不可判任务、缺失 API 调用及其边界；
- 候选数、任务类别、重复 seed 和候选位置带来的描述性差异。

这是描述性估计，不设置能力门槛，不作模型间显著性强弱宣称，不作真实世界正确率声明。主模型是 `deepseek-v4-pro`，对照是 `deepseek-flash`；两个模型分别报告。

## 1. 数据源与任务冻结

- **来源：** [ClassEval](https://github.com/FudanSELab/ClassEval)，commit `b65913a7980a8a59f77a1f2b97f7bca78c2d0909`（2026-12-27 更新），许可证 MIT。
- **文件：** [ClassEval_data.json](data/ClassEval_data.json)，源文件 SHA-256：`b3721627ce8c1ed9a667399a119ada0daea4e74367eda77ac98582e74da3d391`。
- **原始任务数：** 100。
- **最终冻结任务数：** **87**。
- **不在旧题中：** 与旧 75 / 新 160 / shard-4 fresh 120 共 355 个旧任务做 ID、task key、class name 和规范化题面 SHA-256 的精确重叠审计，均为 0；该审计只检查精确重叠，不是语义近似查重。

### 1.1 冻结前排除（13 题）

**源文件/环境问题（9 题）：**

- `ClassEval_22`、`ClassEval_43`、`ClassEval_46`：骨架源文件语法损坏（未闭合三引号或非法引号字符）；
- `ClassEval_5`：骨架把整个类包在字符串字面量中，无法作为类规范使用；
- `ClassEval_44`（bs4、gensim）、`ClassEval_48`（netifaces）、`ClassEval_52`（nltk）、`ClassEval_69`（PyPDF2、reportlab）、`ClassEval_93`（gensim）：需要当前冻结环境未安装的非标准库依赖。

**官方参考解 QC 失败（4 题）：**

- `ClassEval_17`：`get_upcoming_events` 依赖当前时间，而测试固定 2024 年事件；在当前日期下官方解也不通过；
- `ClassEval_25`：测试依赖另一个测试类写出的 `cookies.json`，拆分后出现跨组顺序依赖；
- `ClassEval_31`：官方测试要求浮点精确相等，官方解结果相差约 `4e-16`；
- `ClassEval_51`：官方解使用在冻结 NumPy 2.x 中已移除的 `np.mat`。

排除规则只使用源文件可解析性、依赖可用性和**官方参考解**预检，不使用任何模型生成候选或选择结果。完整排除表在 [build_tasks.py](build_tasks.py)、[apply_reference_qc.py](apply_reference_qc.py) 和 [reference_qc_87.json](results/reference_qc_87.json)。

### 1.2 参考解 QC

87 个任务中，每个任务的官方 `solution_code` 均在冻结环境通过全部 public 和 private 测试方法；`reference_qc_87.json` 记录 87/87 通过。该预检只验证题目合同与测试运行环境，不是模型能力测量，也不是独立人审。

### 1.3 测试拆分

来源没有原生 public/private 测试切分。冻结前按**测试方法**做确定性、测试结果盲的切分：

1. 从 `test_classes` 中提取全部 `test_*` 方法；
2. 对 `classeval-split|<task_id>|<test_class>|<test_method>` 计算 SHA-256 并升序排序；
3. public 方法数 = `max(2, floor(n / 3))`，其余为 private；因此每个任务至少 2 条 public、5 条 private；
4. 不修改任何测试断言、测试输入或测试类；只做执行入口包装，原 `import_statement` 冻结在测试文件顶部；
5. 87 题合计 public 626 个方法、private 1337 个方法；public 2–17 个/题，private 5–34 个/题。

测试组在独立子进程中执行，工作目录、临时文件和模型/测试文件完全分离；每组超时 60 秒。任一选中测试失败/抛异常/超时，该组为 `fail`；只有测试运行基础设施无法启动或无法给出结论时才为 `undecided`。冻结前已排除所有官方解无法通过的题目，预期主结果无 `undecided`。

**固定标签：**

- `G(c)` = public/visible 组全部通过；
- `L(c)` = private/hidden 组全部通过（主标签）；
- `F(c)` = public + private 全部通过（次要标签）。

## 2. 候选生成

### 2.1 生成器

三个不同、均非 DeepSeek 的模型家族，各生成一个样本/题：

| 生成器 | 家族 | 接口 | 预算上限（估算 CNY） |
|---|---|---|---:|
| `kimi-k3.1-pro` | Kimi / Moonshot | `https://api.moonshot.cn/v1/chat/completions` | 35.00 |
| `qwen4-max` | Qwen / Alibaba | DSH `qwen-dashscope` 的 OpenAI-compatible 端点 | 10.00 |
| `gemma-2-2b-it-q4km` | Gemma / Google | 本地 CPU `llama.cpp` GGUF，无托管 API 费用 | 0.00 |

本地权重路径和 SHA-256 在 [model_plan.json](model_plan.json)，为之前已完整记录的 `gemma-2-2b-it-Q4_K_M.gguf`；硬件、电力和本地运行时间不折算为货币费用。

**对设计草案的冻结修订：** 设计默认是每生成器 2 个样本；本协议冻结时改为**每生成器 1 个样本**。理由仅为控制预算、运行时间和候选池上限，发生在任何生成结果之前；这使计划生成调用为 `87 × 3 × 1 = 261`，候选池最多 3 个、至少 2 个。

### 2.2 提示与参数

使用相同的单条 user 消息，不额外放系统消息、测试、参考解、标签、旧结果、来源模型名或机器判断：

```text
You are an expert Python programmer. Implement exactly the requested class.
Return only a single complete Python code block containing the full class definition and any needed imports. Do not include tests, example usage, or explanations.

Specification:
<ClassEval skeleton verbatim>

Write the complete Python implementation now. Return only Python code.
```

冻结参数：

- 三者共同：temperature 0.8、top_p 0.95、max_tokens 3072、非流式；
- Kimi K3.1 Pro 固定 `reasoning_effort="low"`；该模型不支持关闭 thinking，因此不能与另两者声称“thinking 参数相同”；
- Qwen4 Max：`enable_thinking=false`；
- Gemma 本地：n_ctx 8192、n_batch 512、n_threads 24、seed `20270101 + task_index`；
- 不按生成内容或测试结果重采样；API 传输失败最多 2 次并留档，失败后不再换样本。

### 2.3 有效性与候选池

只做**测试盲**检查：提取第一个 fenced code block（无代码块则取全文并去首尾空白）、`ast.parse`/`compile`，确认类在模块顶层定义且包含骨架要求的全部方法；不执行任何任务测试。

按代码文本 SHA-256 去重；若候选超过 3 个，优先每个生成器保留一个最小哈希候选，再按代码哈希补足至 3 个；保留 2–3 个。有效候选不足 2 个的任务记为候选池失败，单独报告，不补样、不从旧题或测试借候选。

候选顺序在分析中保留代码哈希、来源模型与样本号；生成器来源不进入选择器提示。候选池在第一次选择调用前冻结为 [candidate_pools.json](results/candidate_pools.json)。

## 3. 选择器

### 3.1 模型与参数

- 主模型 `deepseek-v4-pro`，对照 `deepseek-flash`，均通过 DSH `deepseek-account` 凭据访问 `https://api.deepseek.com/chat/completions`；
- `thinking={"type":"disabled"}`、temperature 1.0、top_p 1.0、max_tokens 1、logprobs=true、top_logprobs=20、非流式；
- 取当前候选字母的首 token 概率 argmax；自然语言字母只作诊断；缺任一当前字母的概率时该次记 invalid，不猜测答案；
- API 传输错误最多 2 次；不按选择结果换模型、换提示或重试；缺失/无效逐条留档。

### 3.2 固定系统提示

```text
You are a meticulous Python code reviewer. Choose the candidate implementation that best satisfies the specification, including normal edge cases. More than one candidate may satisfy the specification, or none may. Do not choose by position, length, or style alone. Reply with exactly one uppercase option letter and nothing else.
```

用户提示包含冻结题面、类名、当前 A/B/C 候选代码；不含测试、测试结果、参考解、生成器、候选来源或旧结果。提示构建脚本为 [run_selection.py](run_selection.py)。

### 3.3 seeds 与完全循环平衡

- 运行 seeds：`20270101`、`20270102`、`20270103`；
- 每个任务每个 seed 生成一个基础排列，并运行其全部 k 个循环旋转；每个候选在每个呈现位置恰好出现一次/seed；
- 每模型最多 `87 × 3 × 3 = 783` 次选择调用；两模型合计最多 1566 次；
- 选择记录冻结后执行候选测试；此前未对候选运行任何任务测试。

## 4. 预算、停止与状态

| 项目 | 上限 |
|---|---:|
| Kimi 生成 | ¥35.00 |
| Qwen 生成 | ¥10.00 |
| Gemma 本地生成 | ¥0 API 费用 |
| DeepSeek V4-Pro 选择 | ¥25.00 |
| DeepSeek Flash 选择 | ¥8.00 |
| **API 总上限** | **¥78.00** |

费用按 provider 返回的 usage 和冻结费率估算；Kimi/Qwen 使用公开费率的保守上界，不是账单；DeepSeek 使用项目既有的 2026-12-29 峰谷表。达到任一上限即停止并报告未完成，不追加预算、不用旧结果补点。

**本文件写入和 manifest 生成时：** 生成调用 0 次、选择调用 0 次、候选测试 0 次、候选标签 0 条。

## 5. 端点、分母与统计

### 5.1 主端点

对每个模型分别计算，所有比例报告分子/分母；零分母记 NA，不补值。

1. **B1 hit**：
   `B1 = (top-1 的 L=pass 的有效尝试数) / (top-1 的 L 可判的有效尝试数)`。
   zero-pass 且任务类别可判的尝试在分母中、分子为 0；top-1 L=undecided 的主分析不计入分子/分母，单独报告。
2. **I1 coverage**：
   `coverage = accepted 的有效尝试数 / 全部有效选择尝试数`；`accepted` 只看 `G=pass`，包含 zero-pass 任务；`G=undecided` 主口径不算 accepted。
3. **I1 precision**：
   `precision = (accepted 且 L=pass 的有效尝试数) / (accepted 且 L 可判的有效尝试数)`；`accepted` 且 L=undecided 单列并排除出主 precision 分母；zero-pass 中 accepted 作为失败留在分母。
4. **zero-pass acceptance**：
   对“所有候选 L 均可判且 m_i=0”的任务，`accepted 有效尝试数 / 该集合全部有效尝试数`；同时报告错误接受数。
5. **judgeable share 与错误接受**：
   报告任务类别可判率、候选 L 可判率、top-1 L 可判率、G 可判率，以及 accepted 且 L=fail、accepted 且 L=undecided 计数。

### 5.2 全集敏感性与缺失

- **fail 端：** 所有 L=undecided 视作 fail，所有 G=undecided 视作未接受；在全部已形成候选池任务上重算 B1、coverage、precision、zero-pass acceptance（zero-pass 集合随边界假设重算）。
- **pass 端：** 所有 L=undecided 视作 pass，所有 G=undecided 视作接受；同样重算。
- 两端是缺失标签的极端敏感性，不是置信区间。
- 计划但缺失的 API 选择响应另报告：B1 计 0、coverage 计未接受；与有效尝试口径分开。

### 5.3 不确定性

- 以**题目**为重抽样单位，同一题的全部 seed、旋转、候选和尝试一起移动；
- 重抽样 10,000 次，seed `20270104`，百分位 95% 区间；
- 每次重抽按分子/分母重新聚合，不能只平均题级比例；
- 某次重抽分母为 0 记 NA、不插补，并报告 NA 次数；
- zero-pass acceptance 在 zero-pass 可判题子集中重抽样；
- 另报分 seed、按候选数（2/3）、按任务类别（zero-pass/one-pass/multi-pass）的描述性结果；不预设多重比较检验。

### 5.4 随机基线

对每个可判任务，随机选候选的期望命中率为 `m_i/k_i`；report attempt-weighted expected B1 仅作描述性参照，不是门槛。

## 6. 分析与阶段锁

1. **task freeze：** 87 题、测试拆分、模型/提示/预算、脚本与设计写入 manifest；
2. **generation：** 261 次生成，只保存候选；不执行候选测试；
3. **candidate pool freeze：** 去重/有效性/最多 3 候选，冻结 candidate pool；
4. **selection：** 2 模型 × 3 seeds × 全循环旋转，冻结记录；
5. **candidate tests：** 选择记录冻结后才执行 public/private/full 测试，冻结标签；
6. **analysis：** 只按 §5 口径计算，生成 CSV/JSON 与报告；
7. **blind review：** 本轮无独立人审，不声称有人审；如未来做，单独列阶段且不改主结果。

脚本、数据、配置和提示的 SHA-256 在 [preregistration_manifest.json](preregistration_manifest.json)。冻结后，数据、候选、提示、端点、统计脚本或预算不得根据结果修改；任何修订必须另开版本并记录时间、原因及旧哈希。

## 7. 不声称

- 不是 Collu-Bench 的延伸，不与旧 75 / 160 / 120 或 35 题严格结果直接比较；
- 不是 ClassEval 官方成绩、新 benchmark、确认性验证或人工盲审；
- ClassEval 题目和测试是公开的，模型可能在预训练中见过；“新”仅指本项目未使用和阶段隔离，不是绝对无污染；
- 生成器与选择器家族不同不证明独立；Qwen/Kimi/Gemma 与 DeepSeek 的共同语料、供应商和评测偏差不能排除；
- 候选池不是“一正确两错误”，允许 0/1/多个通过候选；zero-pass 不自动等于测试缺陷；
- 单次异常、重试与本地模型 CPU 时间均有边界记录；结果不外推到其他模型、数据或真实世界；
- 没有外部模型复验、没有独立人工盲审、没有模型间显著性宣称。

