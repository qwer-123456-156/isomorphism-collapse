# 交接验收报告

**日期：** 2026-12-31。  
**旧证据基线：** `bf9dbcfc904c92a15716e088dfe5a70006bf722b`。  
**冻结时间：** 2026-12-31T07:43:25Z（15:43:25 +08:00），见 [HANDOFF_FREEZE_LOG.md](HANDOFF_FREEZE_LOG.md)。  
**结论：** 交接文档已生成；**但作者自检未完成、外部人审未执行、外部复现未做、T5/T7 未启动**。这不是“已掌握”或“已确认”的证明。

## 1. 交付物状态

| 交付物 | 状态 | 说明 |
|---|---|---|
| `FROZEN_RELEASE_AND_EVIDENCE_INDEX.md` | **DONE** | 基线、证据等级、数据/许可、模型/版本、成本、离线核对命令、索引、不可验证项 |
| `ONE_PAGE_HANDOFF_SUMMARY.md` | **DONE** | 一页大白话摘要，含支持/不支持、负结果、缺什么、作者自检未完成 |
| `UNFINISHED_AND_TEAM_RESOURCE_NEEDED.md` | **DONE** | 独立双人盲审、新数据、外部复现、真实成本、真实 LLM 长链、工程集成、伦理等 |
| `REVIEW_TASK_CARDS/`（3 张卡） | **DONE** | 统计/评测、数据/工程、教育/治理/公共场景；每张只问 2–3 个封闭问题，不求背书/合作 |
| `AUTHOR_SELF_CHECK_CARDS.md` | **模板 DONE；`作者待口述`** | 10 个追问均已写好，但回答栏全为空白；没有作者口述或通过记录 |
| `HUMAN_REVIEW_PILOT_SPEC_ONLY.md` | **SPEC_ONLY** | 仅协议；未招募、未收集真人判断、未第三仲裁；不得写成已人审 |
| `MAINTENANCE_AND_HANDOFF_NOTE.md` | **DONE** | 版本冻结、fork/复现、维护/联系、敏感数据和不承诺 SLA 的边界 |
| `summary_for_external_ai.json` | **DONE** | 有效 JSON；含项目状态、支持/不支持、分母定义、带分子/分母的关键指标、负结果、证据等级、不可验证项、复现命令、许可、联系占位 |
| `HANDOFF_ACCEPTANCE_REPORT.md` | **DONE** | 本文件 |
| `OLD_FILES_SHA256_MANIFEST.csv` | **DONE** | `bf9dbcfc` 下 1175 个旧文件 SHA-256 基线；旧文件未改证明 |
| `HANDOFF_FILES_SHA256_MANIFEST.csv` | **DONE** | 13 个实质性交接文件的 SHA-256 |
| `HANDOFF_FREEZE_LOG.md` | **DONE** | 冻结时间戳与哈希 |
| T0–T4 semcache、T5 真人用户研究、T7 盲审 | **NOT_STARTED / OUT_OF_SCOPE** | 本次只做交接冻结与已批准的独立零成本复算；没有启动新语义缓存实验；T5/T7 未开始 |

## 2. 修改文件与旧核心未改证明

- **新增（仅新目录）：** `isomorphism_collapse/handoff_20261231/` 下的 README、索引、摘要、清单、卡片、协议与 JSON；13 个实质性文件列在 [HANDOFF_FILES_SHA256_MANIFEST.csv](HANDOFF_FILES_SHA256_MANIFEST.csv) 中。
- **修改旧文件：** **0 个**。旧基线 1175 个文件的 SHA-256 逐项对比结果：**0 缺失、0 变化**。
- **旧文件基线 manifest：** [OLD_FILES_SHA256_MANIFEST.csv](OLD_FILES_SHA256_MANIFEST.csv)，文件 SHA-256 `1eadd39159702abf55f4276e30e7011ebf45602c26d96bdf3974cdf7e355763c`。
- **远端状态（冻结时）：** 远端 `main` 仍为 `bf9dbcfc904c92a15716e088dfe5a70006bf722b`；本 handoff 目录尚未提交为新的 GitHub commit。
- **说明：** 旧文件的“0 改动”只针对 `bf9dbcfc` 的 1175 个文件；仓库外的旧 handoff 工作文件或新目录不属于此比较。旧文件中的历史哈希（例如 gate-leak 的 687 文件快照、pilot 的 533 文件快照）有各自范围，不能混为一个“旧核心”数字；本交接采用逐文件 manifest 作为验证。

## 3. 已经做过的离线核对

- 旧文件清单从 GitHub commit `bf9dbcfc` 的 tree 获取（1175 个 blob），本地找不到的 2 个远端独有 docs 从该 commit 的 GitHub contents 读取后纳入 manifest；逐项 SHA-256 核验通过。
- 交接 JSON 可解析（24 个顶层字段、25 条带分母的关键指标）；HANDOFF 文件哈希清单生成；旧文件清单哈希核对。
- 旧结果的离线检查（在交接冻结前已跑）：`verify_saved_claims.py` **61/61**；`verify_strict_results.py` **43/43**；VerifyKit published-frontier 复跑 **A=15/B=4/C=0**、task **A=14/B=3/C=0**；VerifyKit 单元测试 **7 个通过**。
- 本轮**没有**调用生成/选择/嵌入 API；没有修改旧实验数据、标签、模型输出或报告。

## 4. 不能据此声称的内容

- 不能把这份交接包当作独立人工评审、外部复现、同行评审或生产验证。
- 不能把作者自检模板当作作者已口述/已掌握。旧有作者 5 问 + 阶段二追加 3 问仍为 **0/5 + 0/3 未完成**；本目录 10 问同样全部 `[作者待口述]`。
- 不能把 LLM 复核、项目方签核、自动校验或 `41/43/61/40/16/38` 等一致性检查说成人类真值或外部确认。
- 不能把 75/160/120/87 题池、不同候选构造条件、后验修复标签和严格重算数字混为一个趋势。
- 不能声称已验证通用自动验证、真实 LLM 长链降幻觉、已生产/已解决科研或芯片问题。

## 5. 给作者的强制提醒

**必须用大白话逐项复述本交接包的重要结论与边界；不能复述的标为 `[作者学习项]`，不得当作已掌握成果外发。**  
本报告由 AI/工程整理生成，不能替代作者本人的理解、签字与对外责任；外部团队接手前，请作者先完成 [AUTHOR_SELF_CHECK_CARDS.md](AUTHOR_SELF_CHECK_CARDS.md) 的口述/书面复述，并把结果另存为新记录，不要回填成“已完成”。

## 6. 下一步（尚未执行）

- 按用户已批准路线，下一步另行做 **T6 D1/D2 旧数据零成本复算**；其结果应另开目录/记录，以免改写本冻结包。
- 是否将本 handoff 目录提交到 GitHub、是否启动 `semcache` T0–T4、是否招募真人，均需作者另行决定；本交接不自动触发。
