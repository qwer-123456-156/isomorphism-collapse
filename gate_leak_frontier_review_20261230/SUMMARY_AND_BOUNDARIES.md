# 成果、证据边界与后续工作（2026-12-30）

**文档定位：** 本目录的统一汇总说明，覆盖预注册主分析、事后复现抽检、旧 visible/hidden 测试交叉核对。  
**状态：** 主分析 DONE；后续交叉核对为 post-hoc 补充。**没有独立人工评审。** 本目录不进入 core/Atlas，不修改旧核心、旧结果或旧测试。  
**相关文档：** [REPORT.md](REPORT.md)、[AUDIT_CROSSCHECK.md](AUDIT_CROSSCHECK.md)、[README.md](README.md)。

## 0. 最短结论

本目录可以支持：**在当前固定的 DSH 子智能体接口、三款模型与默认参数下，对这批 19 个已由旧证据标记的 gate-leak 候选，三款模型经两种内容顺序给出了高一致性的具体违规判定；15 个 A 候选的代表性反例在本地只读执行中全部复现；19 条候选在冻结测试数据上全部通过 visible 且至少失败 1 条 hidden。**

本目录不能支持：**人工确认的基准标签、题面与 hidden 断言一致性的裁定、严格盲审、准确率/误报率/漏检率估计、跨模型或跨任务泛化、因果解释、以及任何自动修改测试或更新 core/Atlas 的决定。**

## 1. 已完成与已冻结的内容

- **样本：** 19 个 candidate-level gate-leak 候选，覆盖 17 个唯一任务；`humaneval/154`（L08、L09）与 `mbpp/769`（L17、L18）各有两个候选，其余任务各一个。
- **设计：** 3 个模型 × 19 个候选 × 2 种顺序（`spec_first`、`code_first`），共 **114** 个计划调用；每模型 × 候选只有这 2 个 call，**没有同顺序 seed 重复**。
- **模型路由：** Kimi K3.1 Pro（`moonshotai-cn/kimi-k3.1-pro`）、Qwen4 Max（`qwen-dashscope/qwen4-max`）、DeepSeek V4 Pro（`deepseek-account/deepseek-v4-pro`）。
- **执行：** 114 个调用全部完成；114 个结果 JSON 全部存在、可直接解析并通过严格 schema；**0 missing、0 invalid、0 retry**。原始回答保存在 `results/raw/<model_id>/R01.json`–`R38.json`。
- **预注册：** 预注册提交 `c071fdb48647820c032d61645cfd7f0881fb8dfa`；50 个预注册文件的内容哈希未变；盲化样本 SHA-256 为 `edbfbbd20f2c5b4bee93cf1192496b8f9fce72526a87e9e6fc92c8dcf95d85cb`。
- **完整性：** 旧核心 scope 在运行前后均为 687 个文件，tree SHA-256 均为 `6986fda614dba81995877ec875e94c996b57e02efbce17158222550a19573cdc`；旧 `gate_leak_blind_review_20261230/`、旧结果、旧测试均未改。
- **提交记录：** 预注册 `c071fdb`；主结果 `5f38613cb33792bf9f6c8f15aebeebfde80b0780`；补充核对 `c62673fa641f933766ccefbaaccbcdb634c9651b`。

> **展示更新说明（2026-12-30）：** 为 GitHub 展示优化，仓库根 `README.md`、GitHub 仓库简介 / topics 与个人主页 README 已更新；研究代码、数据、原始结果、报告、预注册文件均未改。`core_hash_before.json` / `core_hash_after.json` 是 gate-leak 复核运行时的冻结快照，早于本次展示更新；当前仓库树的哈希会因展示文档改动而变化。

## 2. 结果数字（仅在本设定内）

### 2.1 调用级与候选级

- 调用级 verdict：**96 violates / 5 satisfies / 13 uncertain**。
  - Kimi K3.1 Pro：31 / 0 / 7；模型内两顺序一致 18/19 = 94.74%。
  - Qwen4 Max：33 / 1 / 4；模型内两顺序一致 17/19 = 89.47%。
  - DeepSeek V4 Pro：32 / 4 / 2；模型内两顺序一致 17/19 = 89.47%。
- 候选级主分类（同一模型两顺序均 valid 且同判才算该模型的 item verdict）：**A=15、B=4、C=0**（n=19）。
- 任务级保守汇总：**A=14、B=3、C=0**（n=17）。两个双候选任务：`humaneval/154` 两个候选均为 A，任务为 A；`mbpp/769` 两个候选均为 B，任务为 B。
- 次要 6-call pooled strict majority：候选级 `violates` 16、`uncertain` 1、`split` 2（不替换主分类）。

### 2.2 模型间一致性与旧结果并列

- 本轮 call-level exact agreement：Kimi–Qwen 35/38 = 92.11%，Kimi–DeepSeek 31/38 = 81.58%，Qwen–DeepSeek 33/38 = 86.84%。
- 上一轮本地小模型（Qwen2.5-Coder-7B、Gemma-2-2B-IT、Phi-3.5-mini-instruct）为 47.37%–54.67%；其模型内两顺序一致率为 52.63%–72.97%（另有 seed 变化 47.37%–81.08%）。
- 上一轮类别 × 本轮主分类：旧 B（15）→ 本轮 A 12、B 3；旧 C（4）→ 本轮 A 3、B 1。旧 C 中 B01/L01、B06/L03、B14/L13 变为 A，B18/L18 仍为 B。

### 2.3 与冻结 visible/hidden 测试的交叉核对（事后）

- 19/19 条候选通过全部 visible 测试：**41/41**。
- 19/19 条候选至少失败 1 条 hidden 测试：hidden 失败合计 **28/56**；失败测试字符串集合与旧 `gate_leak_evidence.json` 的 `failing_hidden` 逐条一致。
- 旧 harness 的 14 条 `clear`：本轮强模型 A=13、B=1（B16/L06）；旧 harness 的 5 条 `ambiguous_spec_or_label`：本轮 A=2（B13/L12、B07/L14）、B=3（B02/L16、B12/L17、B18/L18）。
- 15 个 A 候选的强模型代表反例：6 条直接使用实际失败的 hidden 测试输入；7 条识别同一缺陷但使用不同输入；2 条（L12/B13、L14/B07）的题面语义/下标约定需要人工裁定。

## 3. 本目录支持的结论

1. **在当前接口与设定内，强模型对这批已知候选给出了稳定、可复查的违规判定。** 15/19 达到三模型 × 两顺序全部 `violates`，15 个 A 的代表反例全部在本地只读复执中复现。
2. **强模型反例与旧 hidden 失败之间存在对应关系。** 15 个 A 中 6 个直接命中失败 hidden 测试输入，7 个指向同一缺陷类别。该对应关系是独立的具体证据补充，不等同于标签裁定。
3. **与旧本地模型相比，本轮模型间与顺序间一致性更高；旧 C 标签没有跨设定保持。** 该比较是描述性的，两轮设计、接口、模型集合不同。
4. **19 条候选在冻结测试数据上全部为通过 visible 但失败 hidden 的候选。** 本轮强模型 B 的 4 条仍然失败 hidden；B 只表示未达到“三模型 × 两顺序全部一致违规”的阈值。
5. **全过程可追溯。** 预注册文件、原始回答、分析脚本、分析产物、补充核对、运行日志、核心哈希与 GitHub 提交均可复查。

## 4. 本目录不能支持的结论

1. **不能作为人工确认的基准标签。** 没有独立人工评审；外部两人评审协议为 `SPEC_ONLY`、尚未执行；作者内部审计表仍未填写。A/B/C 是模型输出规则下的分类，不是人工裁定。
2. **不能判定题面与 hidden 断言一致，也不能判定题面是否充分。** L12/B13、L14/B07、L16/B02、L17/L18、L06/B16 均显示题面措辞/约定与 hidden 测试之间存在需要人工裁定的对应关系；强模型判定不能代替该裁定。
3. **不能称为严格盲审或无上下文影响的评审。** 评审由 DSH 子智能体完成；其系统上下文可见本项目关键记忆（包括上一轮盲审的存在与汇总）。任务文件只含题面/代码，但整个评审接口属于 **payload-blind / context-exposed agent-mediated review**。
4. **不能作为受控 API 采样或完整方差研究。** 没有设置 seed、temperature、reasoning_effort；没有同顺序 seed 重复；模型是带工具和上下文的子智能体，且各路由为默认设置。
5. **不能估计准确率、误报率、漏检率或泛化性能。** 样本中的 19 条全部来自旧 gate-leak 清单，没有正确答案/无违规候选的负对照，也不是随机抽样；没有覆盖可能未被旧清单记录的候选。
6. **不能把与上一轮的一致性变化完全归因于模型能力。** 两轮在模型集合、提示/接口、顺序设计、随机控制、上下文暴露上均不同。
7. **不能用于自动修改旧测试、旧标签、core 或 Atlas。** 当前结果仅支持将 A 项反例交人工核查；任何修订需新的协议、独立人工裁定和版本化留档。
8. **不能外推到其他模型、其他任务族或未来版本。** 本研究只覆盖该时间点的三条路由、17 个任务、19 个已知候选；公开题面可能被预训练认识，无法排除记忆影响。

## 5. 仍需补充的工作

### 5.1 必须补充：独立人工裁定

对 19 条候选（至少全部 A=15 与 B=4）进行独立人工评审，预先固定三项问题：

1. 题面是否明确说明被测试的行为？
2. hidden 测试的期望是否与题面一致？
3. 候选是否违反题面中的明确要求，并给出可复核输入？

优先处理 L12、L14、L16、L17、L18、L06。建议至少两名评审（作者之外的独立评审至少一名），保留分歧与最终裁定，记录在独立审计表中；不将旧 A/B/C 或本轮 LLM 结论作为评审输入。

### 5.2 必须补充：对照与随机样本

- 加入**无违规候选/正确实现**，以及通过 visible 与 hidden 的候选，估计误报率。
- 从目标总体中**预先随机抽样**，而不是只取旧 gate-leak 清单；在抽样框与分母固定后再估计发现率/漏检情况。
- 让样本覆盖不同的隐藏测试约定与不同任务族，避免仅集中在旧 19 条。

### 5.3 必须补充：重复性与隔离

- 对同一模型 × 候选做多次独立重复（多个 seed 或多个独立调用），估计随机波动；当前每模型 × 候选仅有 2 个顺序 call。
- 增加“无项目记忆、无旧结果、仅题面/代码”的干净会话或裸 API 对照，并固定参数，以区分模型判定与 DSH 子智能体上下文的影响。
- 设置新的 holdout 任务与更多模型族；对同一模型记录版本、路由和默认参数。

### 5.4 建议补充：版本化修订与决策分析

- 若人工裁定确认个别反例成立，应把“补充 visible 测试”或“澄清题面”的建议作为新版本提案，另行预注册、另行留档；不覆盖旧结果。
- 若要把模型评审用于门控，需进一步比较人工复核成本、误报代价、漏检代价与相对现有测试的增量价值；目前不是运行中的判分器。

## 6. 术语、分类与阅读规则

- **verdict / violates / satisfies / uncertain：** DSH 子智能体按冻结 JSON schema 输出的三个判定值；它们是模型答案，不是人工确认的缺陷标签。
- **A：** 同一模型 × 候选的两个顺序都 valid 且同判 `violates`，且三个模型均如此。
- **B：** 其余所有情况，包括 `split`、`uncertain` 或任一模型未一致。**B 不是“没有漏网”的同义词**；本批 4 个 B 都仍失败 hidden 测试。
- **C：** 三个模型均 `satisfies`（本轮 C=0）。C 不表示候选正确，也不表示题面/hidden 已经人工核对。
- **漏网（本目录定义）：** 旧 `gate_leak_evidence.json` 记录的“通过全部 visible、至少失败 1 条 hidden”的候选；它是操作性定义，不是规范或价值判断。
- **`ambiguous_spec_or_label` / `clear`：** 旧冻结 harness 的字段值，为可追溯保留；本文不将其当作人工裁定。
- **预注册文件冻结：** `experiment_spec.md`、`prompt_template.json`、`jobs/`、`call_manifest.json` 等保持原样，不因总结文档而改写。

## 7. 使用范围（可以直接引用与不能直接引用）

| 可以直接用于 | 不能直接用于 |
|---|---|
| 三模型在当前接口下的敏感性/复核记录 | 人工确认的基准标签或官方成绩 |
| 15 个 A 候选的反例清单，供人工逐条复核 | 自动修改 visible/hidden 测试 |
| 说明旧本地 C 标签对模型/设定变化敏感 | 证明旧 hidden 测试与题面一致或不一致 |
| 作为后续人审、对照、重复、holdout 研究的预注册依据 | 替换人审、更新 core/Atlas 或作为生产门控的唯一依据 |
| 复核协议与产物的完整审计追踪 | 估计准确率、误报率、漏检率或泛化性能 |

## 8. 文件地图

- 主报告与数字：[REPORT.md](REPORT.md)
- 事后测试复执与交叉核对：[AUDIT_CROSSCHECK.md](AUDIT_CROSSCHECK.md)、[results/hidden_test_crosscheck.json](results/hidden_test_crosscheck.json)
- 主分析：[results/review_analysis.json](results/review_analysis.json)、[results/pairwise_agreement.json](results/pairwise_agreement.json)、[results/category_table.csv](results/category_table.csv)、[results/task_category_table.csv](results/task_category_table.csv)
- A 类反例原文与复现：[results/a_item_counterexamples.json](results/a_item_counterexamples.json)、[results/counterexample_spotcheck.json](results/counterexample_spotcheck.json)
- 原始回答：`results/raw/<model_id>/R01.json`–`R38.json`
- 完整性：[core_hash_before.json](core_hash_before.json)、[core_hash_after.json](core_hash_after.json)、[run_log.json](run_log.json)、[results/results_manifest.json](results/results_manifest.json)
- 预注册与任务文件：[experiment_spec.md](experiment_spec.md)、[call_manifest.json](call_manifest.json)、[review_jobs.json](review_jobs.json)
