# 独立实验侧栏 / 作品集短句（阶段二）

**原则：** 新 pilot 单独放“独立实验（未进核心）”一类，不与旧 V1/V2/V3、关系判断、合成治理/对抗、合成算术数字混排或共享分母。旧实验核心、旧结果/旧作品集文件不改；P2 展示层同步只修改公共 Atlas 总览入口、公共站 README/manifest 并新增独立页与作品集条目，逐文件哈希和允许改动记录见 [../presentation_sync_20261229.md](../presentation_sync_20261229.md) 与 [../old_core_hash_after.json](../old_core_hash_after.json)。

## 已落地入口

- **公开实验页：** <https://qwer-123456-156.github.io/isomorphism-public/experiments/collu_api_stage2/>（独立页面，不调用模型；只展示阶段二冻结结果）。
- **Atlas 独立入口：** <https://qwer-123456-156.github.io/isomorphism-public/atlas_20261226/#independentExperiment>（全景总览五项卡片下方的独立实验卡，明确“未进核心、不与五项并列、不混用数字”）。
- **作品集独立条目：** [portfolio_deepseek_ext/11_INDEPENDENT_PILOT_20261229.md](../../../portfolio_deepseek_ext/11_INDEPENDENT_PILOT_20261229.md)（新增文件，不替换 00 一页纸主证）。
- **简历一句话素材：** [application_materials_deepseek_20261225/20261229_update/portfolio_one_liner.md](../../../application_materials_deepseek_20261225/20261229_update/portfolio_one_liner.md)（逐字使用批准短语；既有 PDF/DOCX 未改）。

## 侧栏条目

**标题：** 探索性正向 pilot（公开代理、小样本、单分片、无真人复核、未进核心）

**正文（阶段二补充，事实版）：**
> 公开代理任务上的探索性正向 pilot：Collu-Bench 派生代码候选接受。旧冻结 75 题（单分片、已多轮复用）上，两个托管选择器通过预注册能力门槛；visible 测试门在相同复核预算下优于阈值基线与随机送审。阶段二在未使用分片新取 160 题（80 HumanEval + 80 MBPP）做新题 + 新来源的探索性复验（非独立确认），两模型仍通过同一门槛；并在真实二选一诊断中确认：面对 GPT-4o-mini 错解时相对区分度更弱，但未证实“偏向错解”。无真人复核、不是全量/官方成绩、未进核心。

**2026-12-30 口径追补：** 新分片 95.01% / 99.07% 是构造后的固定三选一集合上自动接受部分的 precision；错误候选由最终同一套官方完整测试筛选（hidden 也参与构造），标签与候选构造不独立；无人工盲审。不能当真实正确率或独立确认。详见 [口径追补](../new_split_20261229/POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md)。

**链接：** [阶段二结果卡](../RESULT_CARD.md) · [新分片报告](../new_split_20261229/REPORT.md) · [口径追补](../new_split_20261229/POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md) · [二选一报告](../binary_source_20261229/REPORT.md) · [机器可读汇总](../summary_pilot.json)

**状态标记：** `探索性 / 公开代理 / 小样本 / 无真人复核 / 未进核心`；阶段二补充数据集为 160 题（来自 shard 0–3），但旧轮为单分片 75 题，两轮都未进核心，不合并分母。

## 作品集/简历一句话

[resume_one_liner.txt](resume_one_liner.txt) 只保存已批准的定位短语，逐字使用，不添加“全量/官方/生产/人工验证”等词：

```
探索性正向 pilot（公开代理、小样本、单分片、无真人复核、未进核心）
```

**不直接改二进制简历/PDF：** 现有 `.pdf` / `.docx` 保持原样；新增作品集条目与一句话素材，不覆盖旧文件。需要写入简历时，由作者把这句已批准短语并入自己的简历源文件并重新导出；本目录只提供可核对的口径与素材。若要把“阶段二 160 题的新题 + 新来源探索性复验”加入简历，另写一句并保留“非独立确认 / 候选构造复用同套测试标签 / 探索性 / 无真人复核 / 未进核心”限定，不得覆盖上面的批准短语或改动旧核心。

## 不能混用

- 不写“五层一条线 / 彼此扣在一起”“数字都是合成示例”“实际内容锚点”等过期说法；P2 已重扫当前公共站，三项命中均为 0（见 presentation_sync 记录与 `atlas_revision_20261227/`）。
- 不把新 pilot 的 75/160 题、480/600 次调用与旧 V1/V2/V3、关系判断 31 条评论、合成治理/对抗、合成算术示例放在同一张分母表里。
- 不给新 pilot 用“已进核心/已上 Atlas/已生产验证/真人复核”等标签。
- 不把新分片 Flash 点估计更高写成“Flash 全面更强”；旧 75 题模型差 CI 跨 0，主模型预注册仍是 V4-Pro。
- 不把新分片 95.01% / 99.07% 说成真实正确率或独立确认；候选由最终同套完整测试筛选，标签与候选构造不独立。
- 不把半合成 visible 加强（hidden 当额外门测试）写成可部署测试方案。
