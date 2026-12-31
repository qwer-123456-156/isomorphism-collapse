# Isomorphism-Collapse Handoff · 2026-12-31

**基线：** GitHub `qwer-123456-156/isomorphism-collapse` 的 `main` 提交 `bf9dbcfc904c92a15716e088dfe5a70006bf722b`。  
**性质：** 交接冻结包；不是新实验、不是新的 release/tag、不是独立审计、不是已完成的真人复核。

## 先读

1. [ONE_PAGE_HANDOFF_SUMMARY.md](ONE_PAGE_HANDOFF_SUMMARY.md) — 一页大白话：项目问什么、支持什么、不支持什么、缺什么。
2. [FROZEN_RELEASE_AND_EVIDENCE_INDEX.md](FROZEN_RELEASE_AND_EVIDENCE_INDEX.md) — 基线、证据等级、数据/许可、模型/版本、成本、复现命令和文件清单。
3. [UNFINISHED_AND_TEAM_RESOURCE_NEEDED.md](UNFINISHED_AND_TEAM_RESOURCE_NEEDED.md) — 个人+AI 补不了的项、所需角色和最小可行版本。

## 审计与接手

- [REVIEW_TASK_CARDS/](REVIEW_TASK_CARDS/README.md) — 三张挑错卡，每张只问 2–3 个封闭问题；不求背书或合作承诺。
- [AUTHOR_SELF_CHECK_CARDS.md](AUTHOR_SELF_CHECK_CARDS.md) — 10 个作者自检追问与空白回答位，全部标 `[作者待口述]`；不是已通过。
- [HUMAN_REVIEW_PILOT_SPEC_ONLY.md](HUMAN_REVIEW_PILOT_SPEC_ONLY.md) — 外部人工盲审协议；状态 `SPEC_ONLY`，未招募、未执行。
- [MAINTENANCE_AND_HANDOFF_NOTE.md](MAINTENANCE_AND_HANDOFF_NOTE.md) — 维护、fork、联系和敏感数据边界。

## 机器可读与核对

- [summary_for_external_ai.json](summary_for_external_ai.json) — 给外部 AI 的结构化摘要，含支持/不支持主张、分母定义、关键指标、负结果、证据等级、未验证项。
- [OLD_FILES_SHA256_MANIFEST.csv](OLD_FILES_SHA256_MANIFEST.csv) — `bf9dbcfc` 下 1175 个旧文件的 SHA-256 基线。
- [HANDOFF_FILES_SHA256_MANIFEST.csv](HANDOFF_FILES_SHA256_MANIFEST.csv) — 本目录实质性交接文件的哈希清单。
- [HANDOFF_FREEZE_LOG.md](HANDOFF_FREEZE_LOG.md) — 冻结时间戳与哈希记录。
- [HANDOFF_ACCEPTANCE_REPORT.md](HANDOFF_ACCEPTANCE_REPORT.md) — 各项状态、旧文件未改动证明、待作者完成的提醒。

## 边界

- 本目录不修改 `bf9dbcfc` 下的任何旧文件；它本身是新增内容。是否把它提交到 GitHub 由作者决定。
- 自动校验（hashing、离线一致性检查）只证明产物一致，不证明语义正确、外部效度或独立确认。
- **没有独立人工评审、没有外部复现、没有时间隔离数据、没有真实 LLM 长链实验、没有真实用户/成本测量。**
- **没有真实人工评审之前，不要把任何模型输出、项目方签核或本交接包写成“人工确认”。**
