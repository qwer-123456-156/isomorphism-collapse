# 维护与交接说明

## 版本冻结与基线

- 旧证据基线是本目录之外的 GitHub `main` 提交 `bf9dbcfc904c92a15716e088dfe5a70006bf722b`；本 `handoff_20261231/` 是新增交接内容，不改旧文件。
- 旧文件清单与 SHA-256 见 [OLD_FILES_SHA256_MANIFEST.csv](OLD_FILES_SHA256_MANIFEST.csv)；本目录文件哈希见 [HANDOFF_FILES_SHA256_MANIFEST.csv](HANDOFF_FILES_SHA256_MANIFEST.csv) 与 [HANDOFF_FREEZE_LOG.md](HANDOFF_FREEZE_LOG.md)。
- 若作者之后把它提交到 GitHub，应另记新 commit SHA；新 commit 不能反过来说成 `bf9dbcfc` 已经包含这些交接文件。
- 后续修订应另开版本/目录，记录修改原因、旧哈希与新哈希；不要改写旧实验文件和旧结果 JSON/CSV。

## Fork、复现与署名

- 在遵守 `LICENSE`、`LICENSE-DOCS`、第三方数据许可与模型许可的前提下，可自行 fork、clone、检查与复现。
- 外部复现者应注明基线 commit、是否使用原数据/原环境、是否重跑 API，以及与原结果的差异；不要把复现写成作者已完成。
- 作者为仓库署名作者谢佳峻；项目委托方签核与独立第三方评审不是同一回事。不要伪造作者、机构、导师、军方或合作方背书。

## 维护窗口与回复

- 这是个人研究作品的交接快照，**不承诺实时维护或 SLA**；作者可能在较长时间内不在线，具体安排以其本人公开说明为准（仓库没有据此编造个人计划）。
- 维护联系人使用公开 GitHub Issues：`https://github.com/qwer-123456-156/isomorphism-collapse/issues`；不要在 issue/仓库中提交个人联系方式、身份证件、私信原文或凭据。
- 若作者选择暂停维护，建议在仓库页面写明日期、可用联系渠道和“no warranty / 无实时回复”；不要给外部团队造成“已签署持续合作”的误解。

## 敏感、涉密与数据边界

- 本仓库是公开研究仓库；不得混入涉密、未授权、公司内部、含个人身份信息或受合同限制的数据。
- 外部合作/数据引进应先确认权限、许可、数据保护与用途边界，不能由 AI 代替作者签署任何协议；敏感合作应另走合规流程。
- 关系研究私信原文不公开；原始 AG News/TNEWS 文本和嵌入、模型权重按各数据卡/许可要求不重新分发。
- 任何真实用户研究（包括 T5）在开始前另行写知情同意、隐私、退出/删除和伦理审查方案。

## 对外表述

- 可用：公开代理任务上的早期评测/审计原型、预注册探索性对照、负结果、内部流程可复核、作者侧审计。
- 不可用：通用自动验证可靠、实际 LLM 长链降幻觉、人工确认、外部复现完成、生产/芯片/科研结论、已获专利或软件著作权（无证书不声称）。
- 本交接包本身不是独立审计结果；应让外部读者看 [ONE_PAGE_HANDOFF_SUMMARY.md](ONE_PAGE_HANDOFF_SUMMARY.md)、[UNFINISHED_AND_TEAM_RESOURCE_NEEDED.md](UNFINISHED_AND_TEAM_RESOURCE_NEEDED.md) 与原始结果后自行判断。
