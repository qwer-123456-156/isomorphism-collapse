# RESULT_CARD · Collu-Bench 托管复测（阶段二汇总版）

**状态：** 旧 API pilot + 独立新分片 + 真二选一诊断均已 DONE；**门漏网审计仅 harness 预审 DONE，作者单人审计 = 作者待填写**；**人审协议 SPEC_ONLY**；**未进核心**（公共站仅在 Atlas 总览下方设独立实验入口，不并入五项主结构）。  
**日期：** 2026-12-29。**定位：** 公开代理任务上的探索性小样本 pilot；不是全量 Collu-Bench、不是官方成绩、不是生产/科研/芯片落地；**全程无真人复核**。

> **2026-12-30 口径追补（重要）：** 新分片 **95.01% / 99.07%** 是构造后的固定三选一集合上 I1 自动接受部分的 precision，不是全量正确率或真实世界正确率。错误候选由最终同一套官方完整测试筛选（canonical 必须全过、错误候选至少挂一条完整测试；每题固定 1 对 2 错；visible/hidden 在筛选后才切分，hidden 也参与构造），标签与候选构造不独立；全程无人工盲审。详见 [口径追补](new_split_20261229/POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md)。

**版本与提交：** 原 API pilot 冻结于 [`5f2cd28`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/5f2cd287cf3d0280b0d022b0b4b3a5c204cfe31a)；阶段二 P0 + 新分片预注册 [`2cd24b00`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/2cd24b0063a268785ae59470712b4abf105d690e)；二选一预注册 [`91f0cd32`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/91f0cd32667061fbad3748070e967b4d50707589)；阶段二结果与文档 [`f8c0111f`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/f8c0111fcf55e93dbce525633e1af52b7e87b74e)；P2 成本/稳定性与展示同步 [`c1463aab`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/c1463aabc80ed6a7e3083abf72b934553686223f)。模型版本按官方价格页/API 轮口径为 V4-Pro-0813 与 V4.1-Flash-1214；API `/models` 快照列 `deepseek-v4-pro`、`deepseek-flash`。

## 一、旧 API pilot（冻结，不改）

75 题 × 3 seed = 225 task-runs/模型；单分片 `train-00004`；错误候选来自 GPT-4o-mini / Llama3-8B。门槛 B1 top-1 ≥45% 且题级聚类 95% CI 下界 >33.3%。

| 选择器 | B1 top-1（CI） | I1 precision（CI） | I1 coverage | 复核 | 净正确接受 |
|---|---:|---:|---:|---:|---:|
| V4-Pro（预注册主模型） | 50.2%（40.0–60.4） | 91.1%（83.2–97.6） | 55.1% | 101（44.9%） | +102 |
| Flash（对照） | 57.3%（46.7–67.6） | 97.7%（92.5–100） | 58.7% | 93（41.3%） | +126 |

I1 三口径 Pro：11/225=4.9%、11/124=8.9%、11/112=9.8%；Flash：3/225=1.33%、3/132=2.27%、3/96=3.13%；真解误拒 0/113 与 0/129。I1 − B2-matched precision：Pro +40.3pp（+27.6 到 +53.9）、Flash +26.5pp（+15.3 到 +39.1）。B2(.5) 覆盖 98.7%、precision 50.0/58.1。旧 75 题 Flash−Pro B1 差 +7.1pp，95% CI **−1.3 到 +16.0（跨 0）**，不能事后换主模型。旧 API 成本合计 **¥0.69856584**（旧报告约 ¥0.6986）。

**来源偏置的旧结论：** top-1 所选错项中 GPT-4o-mini 远多于 Llama3-8B（Pro 93 vs 19；Flash 69 vs 27）；旧 3 选 1 概率推的强制二选一只是 post hoc，已由下面的真实二选一诊断验证其相对差异。

## 二、独立新分片复验（160 题，新题 + 新来源）

从**未使用**的 Collu-Bench shard 0–3 中排除旧 75 题，取 **80 HumanEval + 80 MBPP = 160 题**，每题 1 canonical + 2 个来自不同来源模型的错解（来源为 DeepSeek-Coder / CodeLlama / StarCoder2，不同于旧 75 题的 GPT-4o-mini / Llama3-8B）；3 seed = 每模型 480 task-runs。数据 SHA-256 `39758cdfe8d7624ff4d717d3a6e851feece751a25898f0ab61247e74b23adb4d`；与旧 75 题重叠 0。**这是新题 + 新来源的独立复验，不是同难度复制；新分片明显比旧 75 题容易。**

| 模型 | B1 top-1（95% CI） | 门槛 | I1 precision（95% CI） | coverage | 复核 | 净正确接受 |
|---|---:|---|---:|---:|---:|---:|
| V4-Pro（主模型） | **79.375%**（73.958–84.583） | 通过 | **95.01%**（91.36–98.16） | 83.54% | 79（16.46%） | +361 |
| Flash（对照） | **88.542%**（84.167–92.500） | 通过 | **99.07%**（97.43–100） | 89.38% | 51（10.63%） | +421 |

- 同预算 I1 − B2-matched precision：Pro +11.22pp（CI +6.84 到 +16.02）；Flash +5.36pp（+2.64 到 +8.50）；I1 − 随机送审：Pro +15.46pp（+10.88 到 +20.30）；Flash +10.49pp（+6.55 到 +14.74）。
- 三口径：Pro wrong/accepted 20/401=4.99%、20/480=4.17%、20/99=20.20%；Flash 4/429=0.93%、4/480=0.83%、4/55=7.27%。真解误拒 Pro 0/381、Flash 0/425；门对错误 top-1 召回 Pro 79.80%、Flash 92.73%。
- 门候选级（480 候选 = 160 正确 + 320 错误）：正确 160 pass/0 fail，错误 39 pass/281 fail；pass 精度 80.40%，错误泄漏率 12.19%。门一致性 960/960，超时/错误 0。
- 校准：Pro 平均置信 .890 / 实际 .794 / Brier .148 / ECE .115；Flash .964 / .885 / Brier .092 / ECE .086。位置均衡 B1：Pro 78.64%、Flash 88.40%。
- 新分片 Flash−Pro B1 差 **+9.17pp**（CI +3.96 到 +14.38），I1 precision +4.06pp（+1.28 到 +7.40）；这与旧 75 题跨 0 的模型差不相同。主模型仍为 V4-Pro。
- **同题同 seed 交集（2026-12-30 post hoc）：** 共同接受 378、仅 Pro 接受 23、仅 Flash 接受 51、都拒绝 28；所有完整测试失败都在共同接受集（Pro 20、Flash 4），独有接受集均 0 失败。共同接受中 362 个 top1 相同（358 双过、4 双败）、16 个不同（Pro 错/Flash 对）；4 个同候选双失败 cell 去重后只有 2 题（mbpp/722 task146×3 seed、humaneval/79 task28×1 seed）。按题去重，Pro 20 个失败 cell 来自 9 道题、Flash 4 个来自 2 道题。按题配对 bootstrap 的整体 Flash−Pro I1 precision 差 +4.06pp（+1.28~+7.40）；共同接受集内 +4.23pp（+1.32~+7.77）。只是 post hoc，不是因果定论。
- 成本：Pro ¥1.4213622、Flash ¥0.32978176，合计 **¥1.75114396**。
- **异常：** Flash 有 3/480 次生成字母为 `D`（选项只有 A/B/C）；两模型 480 次均能提取完整 A/B/C 概率、无缺失字母，评分始终取概率 argmax，不取生成字母。详见 [新分片报告](new_split_20261229/REPORT.md) 与 `results/deepseek-flash/posthoc_diagnostics.json`。
- 独立校验 [validate_newsplit.py](new_split_20261229/validate_newsplit.py)：59 项全部通过（`results/validation_checks.json`）。

## 三、真二选一来源平衡诊断（冻结 75 题；不是 fresh holdout）

每题 canonical 分别与 GPT-4o-mini 错解、Llama3-8B 错解组成真实 A/B 两选项；4 seeds，位置精确平衡；两模型各 600 次调用。以 75 题为聚类单位，题级配对 bootstrap（10,000 次，seed 20261229）。

| 假设（主模型 V4-Pro） | 点估计 | 95% CI | 结论 |
|---|---:|---:|---|
| H1：p_correct(GPT) − p_correct(Llama) < 0 | **−0.2721** | **[−0.3352, −0.2082]** | **成立** |
| H2：p_correct(GPT) < 0.5 | 0.4829 | [0.4122, 0.5534] | **不成立** |

- 条件均值（主模型）：GPT-4o-mini 错项条件 0.4829（CI 0.4122–0.5534），top-1 46.67%（38.33–55.00）；Llama3-8B 错项条件 0.7550（0.6914–0.8163），top-1 76.00%（68.67–82.67）。**相对区分度更弱；H2 不成立，不能说“偏向 GPT-4o-mini 错解”。**
- 对照 Flash：GPT 条件 0.6191（0.5310–0.7055），top-1 62.00%；Llama 条件 0.8538（0.7855–0.9131），top-1 87.00%；H1 差 −0.2347（−0.3235 到 −0.1455），H2 不成立（CI 高于 0.5）。
- **强位置效应（post hoc）：** 位置平衡下 Pro 的 GPT 条件 p_correct 在 A 位 0.2976、B 位 0.6682（Llama：0.6035 vs 0.9064）；Flash 的方向相反（GPT：A 0.7077 vs B 0.5305；Llama：0.8895 vs 0.8180）。两个位置内 GPT 条件都低于 Llama 条件，H1 不由位置不平衡驱动；逐 seed 不能单独解读。详见 [cost_and_stability.md](cost_and_stability.md)。
- 两条件都位置精确平衡；模型返回、finish reason、无重试全部正常。Pro 132/600 次 top-20 中缺 `C`（C 不是二选一选项；A/B 全部存在，不影响计分）。生成字母全 A/B，无平局。成本 Pro ¥0.7726488、Flash ¥0.27211968，合计 **¥1.04476848**。
- 边界：75 题已被多轮复用；代码内容/错误类型与来源混杂，不能隔离纯“风格”效应；本诊断不替代新分片外部验证。详见 [二选一报告](binary_source_20261229/REPORT.md)。

## 四、门漏网审计与作者空白工作簿

- 旧 API 轮 I1 残差误收来自 19 个候选级 gate leak（17 个唯一任务；GPT-4o-mini 12、Llama3-8B 7；HE 9、MBPP 10；10 个 visible 只有 1 条断言）。其中 6 个曾被模型 top-1 或 SC 选中（active），6 个全为通常规范下 clear；其余 13 个为 latent。
- **harness 预审（不是作者/人审裁定）：** 14 clear（13 个普通规范 clear + 1 个 standard positive rotation clear，`mbpp/9`），5 ambiguous（`mbpp/77|1`、`mbpp/260|2`、`mbpp/592|2`、`mbpp/769|1`、`mbpp/769|2`）。active 6 个均 clear：L01 `humaneval/65`、L02 `humaneval/77`、L03 `humaneval/91`、L06 `humaneval/120`、L11 `mbpp/72`、L19 `mbpp/801`。
- **修正：** `mbpp/77 is_Diff` 的“even/odd digits”题面可指数值奇偶或位置奇偶，canonical 用 `n%11==0`，属于 ambiguous；旧结果卡把它当“清晰漏网”的例子不再使用。清晰例子改用 `humaneval/91 is_bored` 或 `mbpp/72 dif_Square`。
- **作者待填写：** `gate_leak_audit_20261229/author_audit_form.csv` 的 19 个 L + 12 个 R 条目判断/计时/理由全部空白；`author_audit_dossier.md` 是半盲证据；`author_audit_key.json`、`badcase_taxonomy.json` 作者判完再看。**0/19、0/12 已填，不得写成“人审/作者确认完成”。**
- 半合成 visible 加强对照（gate-only、无新模型调用、hidden 测试当额外门测试，属 oracle-leaking 上限）：r=1 时 Pro 期望误接受 11→6.58、Flash 3→2.00；r=all 时两者误接受 0、正确 top-1 误拒结构性为 0。不可部署，只证“测试覆盖上升会减少漏网”。详见 [审计报告](gate_leak_audit_20261229/REPORT.md) 与 [半合成报告](gate_leak_audit_20261229/visible_test_augmentation_20261229/REPORT.md)。

## 五、人审、未跑项与阶段二总账

- **人审：** [human_review_pilot_spec.md](human_review_pilot_spec.md) 为 **SPEC_ONLY**；未联系外部人员、未收集数据、无真人复核/成本/一致性数据。作者单人审计不是真人队列。
- **未跑：** 全量 13,233 行、其他 Collu-Bench 分片（仅用旧 shard 4 与阶段二 shard 0–3）、其他厂商、思考/工具模式、全量提示搜索、AlchemyBench 等均未跑/SPEC_ONLY。
- **旧结果保护：** TruthfulQA、本地 1.5B/7B 负结果、旧 API 三口径/分母/种子/JSON/CSV 与旧核心哈希均不改。`old_core_hash_before.json` 与 `old_core_hash_after.json` 显示仓库受保护 **533 文件 0 变化**（tree hash `507ec284…` 前后一致）；外层旧 398 文件中 395 个不变，P2 展示层只更新 3 个公共站文件并新增 3 个展示/作品集文件，逐项见 [presentation_sync_20261229.md](presentation_sync_20261229.md)。
- **阶段二直接 API 成本：** 新分片 ¥1.75114396 + 二选一 ¥1.04476848 = **¥2.79591244**；加旧 API pilot 精确 ¥0.69856584 共 **¥3.49447828**（实验 API 价，均高峰价；不含 DSH 会话、人审、运维。旧 API 报告中 ¥0.6986 为四舍五入值）。
- **当前一句话结论：** 在独立的新题 + 新来源上，主模型与对照模型均通过预注册能力门槛；visible 测试门在相同复核预算下仍优于 B2-matched 与随机送审，但增益幅度小于旧 75 题（新分片更易、候选来源更弱，且新分片 B1 更高）。真二选一确认：面对 GPT-4o-mini 错解时相对区分度更弱，但未证实“偏向错解”。这些仍是公开代理任务上的探索性 pilot，未进入核心；公共 Atlas 仅有独立实验入口，不并入五项主结构。

## 六、必读文件

- [README.md](README.md)（目录、状态、复现命令）、[summary_pilot.json](summary_pilot.json)（机器可读）、[status_matrix.md](status_matrix.md)（完成/待办矩阵）、[boundaries_and_unverifiable.md](boundaries_and_unverifiable.md)（边界）。
- [cost_and_stability.md](cost_and_stability.md)（费用、跨 seed 波动、二选一位置效应与 API 可靠性）。
- [presentation_sync_20261229.md](presentation_sync_20261229.md)（P2 公共站独立实验页、Atlas 入口、作品集条目、逐文件哈希与旧词回归扫描）。
- [新分片报告](new_split_20261229/REPORT.md)、[二选一报告](binary_source_20261229/REPORT.md)、[门漏网审计](gate_leak_audit_20261229/REPORT.md)、[半合成 visible 对照](gate_leak_audit_20261229/visible_test_augmentation_20261229/REPORT.md)、[人审协议](human_review_pilot_spec.md)。
- **作者待口述/签字：** [author_5q_collu_api_pilot.md](author_5q_collu_api_pilot.md)、[oral_scripts_30s_120s.md](oral_scripts_30s_120s.md)、[author_audit_form.csv](gate_leak_audit_20261229/author_audit_form.csv)。**未口述、未填写前不得当已掌握成果外发。**
