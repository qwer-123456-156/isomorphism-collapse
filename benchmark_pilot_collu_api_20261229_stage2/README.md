# Collu-Bench 托管 API pilot · 阶段二（独立新分片 + 真二选一 + 门漏网审计）

**日期：** 2026-12-29。**性质：** 公开代理任务上的探索性小样本 pilot；不是 Collu-Bench 官方成绩、不是全量 13,233 行、不是生产/科研结论；**无真人复核**；**未进核心**（公共站只在 Atlas 总览下方设独立实验入口，不并入五项主结构、不混用数字）。

> **2026-12-30 口径追补（重要）：** 本文的 **95.01% / 99.07%** 是**构造后的固定三选一集合**上 I1 自动接受部分的 precision，不是全量正确率或真实世界正确率。错误候选由最终同一套官方完整测试筛选（canonical 必须全过、错误候选至少挂一条完整测试；每题固定 1 对 2 错；visible/hidden 在筛选后才切分，hidden 也参与构造），标签与候选构造不独立；全程无人工盲审。同题同 seed 交集、标签依赖、证据强弱与下一轮待冻结口径见 [POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md](new_split_20261229/POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md)。旧结果文件不改，引用旧数字须按追补解读。

本目录是旧冻结 API pilot（`../benchmark_pilot_collu_api_20261229/`，commit `5f2cd28`）之后的阶段二。旧文件、旧 JSON/CSV/分母/种子、TruthfulQA 与本地 1.5B/7B 负结果均不改。受保护旧核心的 before/after 哈希比较见 [old_core_hash_after.json](old_core_hash_after.json)：旧仓库 533 文件 **0 变化**；旧外层 398 文件中 395 个不变，P2 只更新了 3 个公共站展示文件并新增 3 个展示/作品集文件，逐项记录见 [presentation_sync_20261229.md](presentation_sync_20261229.md)。

## 一句话结果

1. **独立新分片**（shard 0–3；排除旧 75 题；80 HE + 80 MBPP；错解来源为 DeepSeek-Coder/CodeLlama/StarCoder2）：V4-Pro B1 **79.375%**（CI 73.958–84.583），I1 precision **95.01%**、coverage 83.54%；Flash B1 88.542%、I1 precision 99.07%。两模型均通过预注册能力门槛。**注意：这两个 I1 precision 是构造后的固定三选一集合上自动接受部分的 precision，不是真实正确率；见下方 2026-12-30 追补。** 新分片明显比旧 75 题容易，且候选来源也换了，**不是同难度复制**。
2. **真二选一来源平衡诊断**（冻结 75 题，非 fresh holdout）：主模型 H1 成立（GPT-4o-mini 错项条件 p_correct 比 Llama 错项条件低 **−0.2721**，CI −0.3352 到 −0.2082）；H2 不成立（GPT 条件均值 0.4829，CI 0.4122–0.5534，跨 0.5）。**相对区分度更弱，不能写成“偏向 GPT-4o-mini 错解”。**
3. **门漏网审计**：19 个候选级泄漏 / 17 题；harness 预审 14 clear + 5 ambiguous（5 个 ambiguous 含 `mbpp/77|1`）；active 6 个全 clear。**作者单人审计表全空白（待作者填写/口述）；不是人审。** visible 加强对照只是半合成上限分析。

## 目录

| 路径 | 内容 | 状态 |
|---|---|---|
| [RESULT_CARD.md](RESULT_CARD.md) | 阶段二一页结果卡（含旧轮 recap、修正后的示例） | DONE |
| [cost_and_stability.md](cost_and_stability.md) | 直接 API 成本、跨 seed 波动、二选一位置效应、API 可靠性/异常 | DONE |
| [SELF_CHECK_3PASS_20261229.md](SELF_CHECK_3PASS_20261229.md) | 三遍自查记录：原始记录重算、文档口径/链接、远端/线上/冻结哈希；含发现与修正 | DONE |
| [optimization_20261229/](optimization_20261229/) | 面向面试/模型数据策略的优化包：一页纸决策备忘、60 秒口述参考、同复核预算图、成本/决策盈亏平衡分析 | DONE（作者口述/真人复核仍待本人） |
| [summary_pilot.json](summary_pilot.json) | 机器可读汇总：结论、分母、CI、版本、限制、复现命令 | DONE |
| [status_matrix.md](status_matrix.md) | 完成 / SPEC_ONLY / 待作者矩阵 | DONE |
| [boundaries_and_unverifiable.md](boundaries_and_unverifiable.md) | 边界与不可验证项 | DONE |
| [old_core_hash_before.json](old_core_hash_before.json) / [old_core_hash_after.json](old_core_hash_after.json) | 受保护旧核心与外层文档/站点的前后哈希 | DONE；repo 533 不变；展示层改动已列明 |
| [presentation_sync_20261229.md](presentation_sync_20261229.md) | P2 Atlas/公共站/作品集展示层同步记录、逐文件哈希、旧词回归检查 | DONE |
| [new_split_20261229/](new_split_20261229/) | 数据构建、预注册、两模型 480 task-runs、诊断、校验、报告 | DONE（[REPORT.md](new_split_20261229/REPORT.md)） |
| [new_split_20261229/POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md](new_split_20261229/POSTHOC_OVERLAP_AND_NEXT_ROUND_20261230.md) | 2026-12-30 口径追补：同题同 seed 交集、标签依赖、证据强弱、下一轮端点草案 | POST_HOC DONE |
| [next_round_freeze_20261230/FREEZE_CHECKLIST_DRAFT.md](next_round_freeze_20261230/FREEZE_CHECKLIST_DRAFT.md) | 下一轮冻结清单草案（数据/预算留空，未冻结） | DRAFT |
| [../collu_fresh_holdout_20261230/](../collu_fresh_holdout_20261230/) | 2026-12-30 全新留出验证：shard 4 未用 120 题；候选构造不看测试，允许 0/1/多通过候选 | DONE（[REPORT.md](../collu_fresh_holdout_20261230/REPORT.md)） |
| [binary_source_20261229/](binary_source_20261229/) | 真实 A/B 二选一预注册、两模型各 600 次、题级 bootstrap | DONE（[REPORT.md](binary_source_20261229/REPORT.md)） |
| [gate_leak_audit_20261229/](gate_leak_audit_20261229/) | 19 个漏网证据、harness 预审、半盲作者证据包与空白表、12 条复核队列样本、visible 加强对照 | harness DONE；**作者待填写**（[REPORT.md](gate_leak_audit_20261229/REPORT.md)） |
| [human_review_pilot_spec.md](human_review_pilot_spec.md) | 人审试点协议（Q 40 + A 40 + 可选 R 80） | **SPEC_ONLY**，未执行 |
| [author_5q_collu_api_pilot.md](author_5q_collu_api_pilot.md) / [oral_scripts_30s_120s.md](oral_scripts_30s_120s.md) | 作者 5 问 + 30 秒/2 分钟口述稿 | **作者待口述** |
| [portfolio_sidebar/](portfolio_sidebar/) | 独立实验侧栏条目与作品集短句；线上独立页/Atlas 入口与作品集新条目 | DONE（见 [README](portfolio_sidebar/README.md)） |

## 预注册与提交

- 阶段二 P0 + 新分片预注册：commit [`2cd24b0063a268785ae59470712b4abf105d690e`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/2cd24b0063a268785ae59470712b4abf105d690e)。新分片数据 SHA-256 `39758cdfe8d7624ff4d717d3a6e851feece751a25898f0ab61247e74b23adb4d`。
- 真二选一预注册：commit [`91f0cd32667061fbad3748070e967b4d50707589`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/91f0cd32667061fbad3748070e967b4d50707589)。冻结 75 题数据 SHA-256 `44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df`。
- 旧 API pilot 冻结：commit [`5f2cd287cf3d0280b0d022b0b4b3a5c204cfe31a`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/5f2cd287cf3d0280b0d022b0b4b3a5c204cfe31a)。
- 阶段二结果与文档：commit [`f8c0111fcf55e93dbce525633e1af52b7e87b74e`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/f8c0111fcf55e93dbce525633e1af52b7e87b74e)（新分片、二选一、门漏网预审、半合成对照、全部报告与侧栏条目）。
- P2 成本/稳定性与展示同步：commit [`c1463aabc80ed6a7e3083abf72b934553686223f`](https://github.com/qwer-123456-156/isomorphism-collapse/commit/c1463aabc80ed6a7e3083abf72b934553686223f)；公共站独立实验页/Atlas 入口已推送至 `isomorphism-public`（公共站记录见 [presentation_sync_20261229.md](presentation_sync_20261229.md)）。

## 关键数字

**新分片（160 题 × 3 seed = 480 task-runs/模型）：**

| 模型 | B1 top-1（题级聚类 95% CI） | I1 precision（95% CI） | coverage | 复核 | 净正确接受 | 成本 CNY |
|---|---:|---:|---:|---:|---:|---:|
| V4-Pro | 79.375%（73.958–84.583） | 95.01%（91.36–98.16） | 83.54% | 79 | +361 | 1.4213622 |
| Flash | 88.542%（84.167–92.500） | 99.07%（97.43–100） | 89.38% | 51 | +421 | 0.32978176 |

I1 − B2-matched precision：Pro +11.22pp（CI +6.84 到 +16.02）；Flash +5.36pp（+2.64 到 +8.50）。Flash−Pro B1 差 +9.17pp（+3.96 到 +14.38，post hoc）。Flash 3/480 生成字母 `D` 的异常已记录，评分用概率 argmax。

**真二选一（75 题，4 seeds，600 次/模型）：**

| 条件 | V4-Pro mean p_correct（CI） | V4-Pro top-1 | Flash mean p_correct（CI） | Flash top-1 |
|---|---:|---:|---:|---:|
| GPT-4o-mini 错项 | 0.4829（0.4122–0.5534） | 46.67% | 0.6191（0.5310–0.7055） | 62.00% |
| Llama3-8B 错项 | 0.7550（0.6914–0.8163） | 76.00% | 0.8538（0.7855–0.9131） | 87.00% |

主模型 H1 差 −0.2721（CI −0.3352 到 −0.2082）；H2 不成立。Pro 132/600 次 top-20 缺 C（C 非选项、A/B 全在，不影响计分）。成本 Pro ¥0.7726488、Flash ¥0.27211968。

## 环境与复现

Python：`C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`；依赖位于工作区 `.v3deps`（标准 Python 库之外只在数据构建/测试执行处使用 `.v3deps`）。设置 `PYTHONDONTWRITEBYTECODE=1` 以避免缓存写入。API token 从 `~/.dsh/.credentials.yaml` 读取，**不写入仓库**。

```powershell
cd benchmark_pilot_collu_api_20261229_stage2/new_split_20261229
python build_new_split.py
python run_newsplit_pilot.py --model deepseek-v4-pro --out-dir results/deepseek-v4-pro --resume
python run_newsplit_pilot.py --model deepseek-flash --out-dir results/deepseek-flash --resume
python analyze_newsplit_pilot.py
python validate_newsplit.py

cd ../binary_source_20261229
python run_binary_source_pilot.py --model deepseek-v4-pro --out-dir results/deepseek-v4-pro --resume
python run_binary_source_pilot.py --model deepseek-flash --out-dir results/deepseek-flash --resume
python analyze_binary_source.py

cd ../gate_leak_audit_20261229
python build_gate_leak_audit.py
python visible_test_augmentation_20261229/run_visible_augmentation.py
```

运行前必须确认 `preregistration_manifest.json` 的 hash 与数据一致；完整运行与 API 调用会产生费用（本轮已跑完，复现请自备预算并替换为新的输出目录，勿覆盖已冻结结果）。**不要重跑/改写旧 API pilot 或旧核心。**

## 必须保留的限制

- 新分片是 160 题，不是全量；新分片与旧 75 题不重叠，但候选来源模型族、难度分布不同；不要把新分片 I1 增益幅度与旧 75 题直接比大小。
- 真二选一仍是已多轮复用的 75 题，不是 fresh holdout；代码内容与来源混杂，不能作纯风格因果结论。
- 门漏网审计的作者表未填；人审协议未执行；无真人时长、一致性、纠正率数据。
- **候选构造依赖评估标签：** 新分片的错误候选由最终同一套官方完整测试筛选（canonical 全过、错误候选至少挂一条；每题固定 1 对 2 错；hidden 也参与构造），标签与候选构造不独立；95.01% / 99.07% 是构造条件下的自动接受 precision，不能当真实世界无偏正确率或独立确认。
- 未跑：全量 13,233 行、其他厂商、思考/工具模式、全量提示搜索、AlchemyBench 等。
- 旧 API pilot 的结果与负结果是冻结历史，不改分母；新分片 480 task-runs 和真二选一 600 次调用不并入旧 225 task-runs。
- 本目录未进入核心；展示层只在公共 Atlas 总览下方加独立实验入口并新增独立页/作品集条目，不并入五项主结构；旧仓库 533 个受保护文件 0 变化，展示层变更见 [presentation_sync_20261229.md](presentation_sync_20261229.md)。
