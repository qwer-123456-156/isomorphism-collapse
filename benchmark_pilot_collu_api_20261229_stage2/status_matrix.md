# 状态矩阵（阶段二）

**日期：** 2026-12-29（2026-12-30 追补）。图例：**DONE** = 已运行并保存结果；**SPEC_ONLY** = 只有规范/计划、未执行；**作者待填写/待口述** = 需要作者本人完成，harness 不能代做；**未跑** = 尚无计划执行。

| 项目 | 规范/预注册 | 模型/数据执行 | 分析/结果 | 当前状态 | 说明 |
|---|---|---|---|---|---|
| 旧 API pilot（75 题×3 seed，两模型） | DONE（冻结） | DONE | DONE | **DONE（冻结）** | commit `5f2cd28`；不改 |
| 阶段二 P0 修订、旧核心 before 快照 | DONE | — | DONE | **DONE** | commit `2cd24b00`；旧仓库 533 文件不变；展示层变更单列 |
| 成本/稳定性汇总（跨 seed、位置效应、API 可靠性） | DONE | — | DONE | **DONE** | `cost_and_stability.md` |
| 三遍自查（数据重算 / 文档口径 / 远端与线上） | DONE | — | DONE | **DONE** | `SELF_CHECK_3PASS_20261229.md`；修正费用合计、CI 舍入与口径 |
| 面试优化包：一页纸决策备忘 + 60 秒参考口述 + 图 | DONE（参考稿） | — | DONE | **DONE（作者待口述）** | `optimization_20261229/`；不代填作者答案 |
| 成本/决策盈亏平衡分析（基于既有记录） | DONE | 无新模型 | DONE | **DONE（假设性）** | 用 `c_fa/c_r` 临界值说明“更准≠更划算”，非真实人审成本 |
| 新分片数据构建（160 题） | DONE | DONE | DONE | **DONE** | shard 0–3；排除旧 75；与旧重叠 0 |
| 新分片预注册 + 两模型 480 task-runs | DONE | DONE | DONE | **DONE** | 能力门两模型均通过 |
| 新分片独立校验 | — | — | DONE | **DONE** | 59 项全过；`new_split_20261229/results/validation_checks.json` |
| 新分片口径追补：同题同 seed 交集、标签依赖、证据强弱 | — | 纯分析（无新模型） | DONE | **DONE（post hoc）** | `new_split_20261229/POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md`；旧结果不改 |
| 下一轮冻结清单草案（数据/预算留空） | DRAFT | — | — | **DRAFT（未冻结）** | `next_round_freeze_20261230/FREEZE_CHECKLIST_DRAFT.md` |
| 全新留出验证（shard 4 未用 120 题） | DONE（预注册 `bb3971ce`） | DONE（两模型各 360） | DONE（834 次测试状态 ok） | **DONE** | `collu_fresh_holdout_20261230/`；不是新 benchmark；无人工盲审 |
| 全新留出事后审计（零通过/多通过/覆盖率/MBPP 归因） | — | 纯分析（无新模型） | DONE | **DONE（post hoc）** | `collu_fresh_holdout_20261230/AUDIT_20261230.md`；36 题中 33 题题面/测试缺陷、3 题 hidden 过严、0 候选生成、0 选择器；原结果不改 |
| 全新留出接口归一化敏感性（仅测试侧） | DONE（post hoc 协议 `411d1b17`） | 纯分析（无新模型调用） | DONE | **DONE（post hoc）** | `collu_interface_normalization_20261230/`；L1 零通过 36→13，L3 零通过仅 `mbpp/743`（未修）；原文结果不改 |
| 全新留出候选顺序循环平衡扩展 | DONE（预注册 `3cc0c3d3`） | DONE（每模型新增 474；两模型 948） | DONE | **DONE** | `collu_order_balanced_20261230/`；每候选/位置等暴露；L3 平衡 coverage 84.05%/85.97%；未做任务/模型顺序交叉、人审、外部模型 |
| 全新留出契约修复开发试点（新候选生成/选择） | DONE（开发性预注册 `c07129e1`） | DONE（生成 140、选择 540；仅 DeepSeek） | DONE（L3 修复标签） | **DONE（非确认性）** | `collu_contract_pilot_20261230/`；32 池、无零通过、B1 98.89%/99.63%、precision 均 100%；无人工/外部验证 |
| 项目委托方确认后的严格契约与标签重算 | DONE（项目委托方签字，非独立审核） | 纯离线重算（无新模型调用） | DONE（strict 与 L3 对照） | **DONE（post hoc）** | `collu_author_confirmed_20261230/`；35 题、743 排除；旧候选新增 3 个零通过（737/787/794），新生成 90 个候选标签不变；119 题事后视图；严格校验 43/43；未做人审/外部模型 |
| 真二选一预注册 + 两模型各 600 次 | DONE | DONE | DONE | **DONE** | 冻结 75 题；非 fresh holdout |
| 真二选一主假设分析 | — | — | DONE | **DONE** | H1 成立、H2 不成立（主模型）；Flash 同向 |
| 门漏网 harness 证据预审（19 候选） | DONE | — | DONE | **DONE（仅 harness）** | 14 clear + 5 ambiguous；非作者/人审判定 |
| 作者单人审计（19 L + 12 R） | 工作簿/说明 DONE | — | — | **作者待填写** | `author_audit_form.csv` 全空白；计时也空 |
| 作者口述 5 问 + 阶段二追加 3 问 | 模板 DONE | — | — | **作者待口述（0/5 + 0/3）** | `author_5q_collu_api_pilot.md` |
| 30 秒 / 2 分钟口述稿 | 草稿 DONE | — | — | **作者待口述/签字** | `oral_scripts_30s_120s.md` |
| 半合成 visible 加强对照 | DONE | DONE（纯分析，无模型） | DONE | **DONE（不可部署）** | hidden 当额外门测试；oracle-leaking 上限 |
| 人审试点（Q 40 + A 40 + 可选 R 80） | DONE | — | — | **SPEC_ONLY** | 未联系外部人员、无真人数据 |
| 独立实验侧栏条目 + 作品集短句 | DONE | — | DONE | **DONE（已上线/已新增）** | 公共站独立页 + Atlas 独立入口 + 作品集新条目；旧核心不变 |
| 旧核心/外层文档哈希 before/after | DONE | — | DONE | **DONE（核心不变；展示层单列）** | repo 533 0 变化；外部 395 不变，3 展示文件更新+3 新增 |
| 全量 Collu-Bench 13,233 行 | — | — | — | **未跑** | 禁止把 160/75 题当全量 |
| 其他厂商、其他模型（含本地 1.5B/7B 之外） | — | — | — | **未跑** | 旧本地负结果保持冻结 |
| 带思考/工具模式、全量提示搜索 | — | — | — | **未跑** | 当前仅 thinking disabled、固定提示 |
| AlchemyBench | — | — | — | **SPEC_ONLY** | 未执行 |
| 真人复核/人工成本/一致性 | SPEC_ONLY | — | — | **SPEC_ONLY** | 无真人历史记录、无 Kappa/工时 |
| 阶段二结果提交 GitHub | — | — | — | **DONE** | 见 README 的提交与 `github_update_20261227/` 记录 |
