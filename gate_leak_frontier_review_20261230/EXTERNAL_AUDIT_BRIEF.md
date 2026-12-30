# 外部审计简报：强模型 gate-leak 复核（2026-12-30）

**用途：** 可直接转交移动端豆包或 DSH 审计的简明材料。  
**仓库：** `qwer-123456-156/isomorphism-collapse`  
**目录：** `isomorphism_collapse/gate_leak_frontier_review_20261230/`  
**定位：** 探索性 LLM 敏感性复核；无独立人工评审；不进入 core/Atlas，不修改旧核心、旧结果或旧测试。

## 1. 做了什么

- 样本：上一轮 19 个 candidate-level gate-leak 候选，共 17 个唯一任务。
- 模型：Kimi K3.1 Pro（`moonshotai-cn/kimi-k3.1-pro`）、Qwen4 Max（`qwen-dashscope/qwen4-max`）、DeepSeek V4 Pro（`deepseek-account/deepseek-v4-pro`）。
- 设计：3 模型 × 19 候选 × 2 种顺序（`spec_first`、`code_first`），共 **114** 个计划调用；无同顺序 seed 重复。
- 执行：**114/114** 个结果文件存在且直接可解析、通过严格 schema；**0 缺失、0 invalid、0 retry**。
- 接口：每次由 DSH 子智能体经 read/write 文件完成；不是裸 API。未控制 seed、temperature、reasoning_effort，使用各路由默认设置。
- 盲法限制：任务文件只含 instructions + 题面 + 候选代码；但子智能体系统上下文可见“本项目关键记忆”（含上一轮盲审存在与汇总）。因此为 **payload-blind / context-exposed agent-mediated review**，不是严格盲审。
- 其他风险：公开题面可能被预训练认识；DeepSeek V4 Pro 与旧 selector 同厂商；子智能体工具使用依赖元提示约束，不是硬隔离。

## 2. 核心结果

- 预注册主分类：**候选级 A=15、B=4、C=0**；**任务级 A=14、B=3、C=0**（17 个唯一任务）。
- 规则：每模型 × 候选须两个顺序都 valid 且同判，才得到该模型 item verdict；A=三模型均为 `violates`；C=三模型均为 `satisfies`；其余为 B（含 split/uncertain）。
- 调用级：**96 violates / 5 satisfies / 13 uncertain**。分模型：Kimi 31/0/7；Qwen 33/1/4；DeepSeek 32/4/2。
- 模型内两顺序一致率：Kimi 18/19 = 94.74%；Qwen 17/19 = 89.47%；DeepSeek 17/19 = 89.47%。
- 模型两两 call-level exact agreement：Kimi–Qwen 92.11%、Kimi–DeepSeek 81.58%、Qwen–DeepSeek 86.84%。
- 上一轮本地小模型：候选级 A=0/B=15/C=4；其两两一致率 47.37%–54.67%。两轮模型、接口、设计不同，**只能作描述性并列，不能作直接数值比较或因果归因**。
- 上一轮 4 个 C 候选中，B01/L01、B06/L03、B14/L13 本轮为 A，B18/L18 仍为 B。

## 3. 反例与旧 hidden 测试的交叉核对（post-hoc）

- 用冻结的 `gate_leak_evidence.json` 重新执行：19/19 候选通过全部 visible 测试（**41/41**）；19/19 至少失败 1 条 hidden 测试（**28/56** 失败）；失败测试字符串集合与旧证据完全一致。
- 结论：在旧数据操作性定义下，**全部 19 条都是漏网候选**；4 个 B 仍失败 hidden，只是未达到强模型一致违规的 A 阈值，**B 不等于“没有漏网”**。
- 15 个 A 的强模型代表反例：**6 条直接使用实际失败的 hidden 测试输入；7 条识别同一缺陷但用不同输入；2 条（L12/B13、L14/B07）需人工裁定题面语义/下标约定**。
- 15 个 A 的代表反例经本地只读执行复现 **15/15**（非预注册补充）。
- 旧 harness `clear` 14 条 → 强模型 A=13、B=1（B16/L06）；旧 harness 标为需人工确认的 5 条 → A=2（B13/L12、B07/L14）、B=3（B02/L16、B12/L17、B18/L18）。

## 4. 能说明什么，不能说明什么

**能说明：**
- 在该固定接口与默认设置下，三个强模型对这批已知候选给出了一致的违规判定，并给出可复现反例。
- 15 个 A 的结果可作为后续独立人工核查的候选清单与反例清单。

**不能说明：**
- 不能作为人工确认的基准标签、官方成绩或 benchmark 准确率；没有独立人工评审，外部两人评审协议仍是 SPEC_ONLY，作者内部审计表为空。
- 不能判定题面与 hidden 测试是否一致，也不能判定题面是否充分；L12/B13、L14/B07、L16/B02、L17/L18、L06/B16 均需人工裁定。
- 不能声称严格盲审、受控 API 采样或独立重采样；没有 seed 重复与参数控制；子智能体上下文可见项目记忆。
- 不能估计误报率、漏检率、准确率或泛化性能：19 条均为旧清单中的已知漏网，没有正确候选/负对照，也不是随机抽样；没有覆盖新候选的发现能力。
- 不能把与上一轮的一致性变化全部归因于模型能力提升。
- 不能据此自动修改旧测试、更新 core/Atlas，或替代人审。

## 5. 仍需补充

1. **独立人工裁定（最高优先级）：** 对全部 19 条（至少 A=15 与 B=4）按固定三问评审——题面是否明确、hidden 是否与题面一致、候选是否违反；重点先处理 L12、L14、L16、L17、L18、L06。至少两名评审，记录分歧与最终裁定，不把旧标签或 LLM 结果作为评审输入。
2. **对照与随机样本：** 加入正确候选/无违规候选，并从目标总体随机抽样；估计误报与未知漏检。
3. **重复性与隔离：** 增加同顺序多次独立运行；增加无项目记忆的干净会话或裸 API 对照；使用新 holdout 与更多模型族。
4. **版本化修订：** 人审确认后，再提出题面澄清或 visible 测试补充；另行预注册，不覆盖旧结果。
5. **用于门控前：** 计算人工复核成本、误报/漏检代价与相对现有测试的增量价值。

## 6. 审计入口与完整性

- 统一汇总与边界：`SUMMARY_AND_BOUNDARIES.md`
- 主报告：`REPORT.md`
- 事后的 hidden 测试交叉核对：`AUDIT_CROSSCHECK.md`
- 主分析：`results/review_analysis.json`
- 原始 114 个回答：`results/raw/<model_id>/R01.json`–`R38.json`
- 逐项交叉核对：`results/hidden_test_crosscheck.json`
- 结果清单：`results/results_manifest.json`（127 个文件，SHA-256 全部校验通过）
- 预注册清单：`preregistration_manifest.json`（50 个文件哈希未变）
- 旧核心快照：`core_hash_before.json` / `core_hash_after.json`（均为 687 个文件，tree SHA-256 相同）
- 提交链：`c071fdb`（预注册）→ `5f38613`（主结果）→ `c62673f`（hidden 交叉核对）→ `f4fafb9`（边界与措辞定稿）
- 已知操作偏差：`qwen4-max__R38` 的父元提示遗漏一句描述性短语（任务文件、实质指令、输出 schema 未变；输出有效；按预注册未重试）；若干 DeepSeek 子智能体的聊天回复附带了 verdict 摘要，正式数据仅取 JSON 文件。所有偏差详见 `run_log.json`。

**一句话结论：** 本轮能证明的是“在当前接口下，三款模型能一致识别这 19 个已知 gate-leak 候选并给出可复现的违规反例”；不能证明的是人工确认结论、题面与测试一致、严格盲法、准确率/泛化或因果归因。后续必须补独立人工裁定、对照与抽样、重复性与隔离实验。
