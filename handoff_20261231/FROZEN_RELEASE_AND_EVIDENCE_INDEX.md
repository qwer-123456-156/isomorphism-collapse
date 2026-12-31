# 冻结基线、证据等级与索引

**日期：** 2026-12-31。  
**旧证据基线：** GitHub `qwer-123456-156/isomorphism-collapse`，`main` 提交 `bf9dbcfc904c92a15716e088dfe5a70006bf722b`（父提交 `83760934...`）。  
**本目录状态：** 基于该提交新增的本地 handoff 文件；**不是**新实验、**不是**新 benchmark、**不是**新的 GitHub release/tag。是否提交新 commit 由作者决定。  
**旧文件完整性：** 旧基线文档和产物不在本交接中修改。1175 个旧文件的逐文件 SHA-256 见 [OLD_FILES_SHA256_MANIFEST.csv](OLD_FILES_SHA256_MANIFEST.csv)，其文件 SHA-256 为 `1eadd39159702abf55f4276e30e7011ebf45602c26d96bdf3974cdf7e355763c`。本目录文件哈希见 [HANDOFF_FILES_SHA256_MANIFEST.csv](HANDOFF_FILES_SHA256_MANIFEST.csv) 与 [HANDOFF_FREEZE_LOG.md](HANDOFF_FREEZE_LOG.md)。

> 这个文件是证据地图，不是新结论。所有结论须回到原始报告与结果文件；自动一致性校验不能替代语义审计、独立人审或外部复现。

## 1. 证据等级（请不要把不同层混在一起说）

| 等级 | 内容 | 代表位置 | 能说什么 |
|---|---|---|---|
| E1 原始核心：仿真与公开嵌入 | V1/V2/V3 合成仿真、AG News + MiniLM、五嵌入/两语料外部验证 | `REPORT.md`、`REPORT_NOISE.md`、`REPORT_V3.md`、`REPORT_REAL.md`、`v3_external_validations_20261226/` | 在给定合成参数或主题代理标签下，高 precision 可伴随极低 recall、阈值不稳；**不是**真实 LLM 长链实验，不是 P=NP，不是社会结论 |
| E2 预注册/探索性代码评测 | Collu-Bench fresh 120；ClassEval 87；gate-leak 预注册复核 | `collu_fresh_holdout_20261230/`、`classeval_fresh_holdout_20261230/`、`gate_leak_blind_review_20261230/`、`gate_leak_frontier_review_20261230/` | 在明确数据、模型、候选池与冻结规则下的描述性结果；无独立人审/外部复现；不能把 precision 当总体正确率 |
| E3 事后敏感性与作者侧审计 | 接口归一化 L1/L2/L2b/L3、候选顺序平衡、契约修复试点、严格契约重算、ClassEval zero-pass 审计 | `collu_interface_normalization_20261230/`、`collu_order_balanced_20261230/`、`collu_contract_pilot_20261230/`、`collu_author_confirmed_20261230/`、`classeval_zero_pass_audit_20261231/` | 可显示标签/契约/顺序对结论的影响；全部是 post hoc 或作者侧；不能回填或冒充原主结果 |
| E4 早期 pilot 负结果与弱模型对照 | TruthfulQA 200 题（0.5B）；1.5B/7B 本地选择器；旧 75 题 95% 条件精度轮次；B2/置信度/ECE/Brier；旧 API 75 题 | `benchmark_pilot_20261229/`、`benchmark_pilot_collu_20261229/`、`benchmark_pilot_collu_7b_20261229/`、`benchmark_pilot_collu_api_20261229/` 及其 `stage2` | 保留机制探索与失败经验；**不是**独立确认；旧 75 题多次复用，构造条件需说明 |
| E5 关系研究、交互原型、纯合成治理 | 关系判断 31 条公开评论 + 177 条私信消息（原文不公开）；五页交互原型；12 个合成 action badcase 等 | `RELATION_STUDY_20261226.md`、`atlas_revision_20261227/`、`synthetic_safety_governance_20261226/`、`verification_kit/` | 方法/界面/合成治理设计；不是验证分类器、无可用性结果、不是现实效果 |
| E6 工具与流程 | VerifyKit 盲化/校验/分析/manifest 研究原型 | `verification_kit/` | 可复用流程；不调用模型、不执行候选代码、不替代人审、无外部人工试点数据 |
| U 未具备/不可验证 | 独立双人盲审、原始数据集作者确认、外部复现、时间隔离防污染、真实 LLM 长链、真实 token/墙钟/能耗/人工成本、真实场景落地 | — | 目前**没有**；不能写成已做 |

**特别注意：** 2026-12-30 的 `author_confirmation_20261230/` 是**项目委托方（用户）签字确认**，不是 MBPP 原始作者确认、不是独立人工盲审；`collu_author_confirmed_20261230/` 是项目方签核后的严格契约重算，属事后、非独立。详见 [HUMAN_REVIEW_PILOT_SPEC_ONLY.md](HUMAN_REVIEW_PILOT_SPEC_ONLY.md) 与旧确认记录。

## 2. 数据来源与许可

| 数据 | 来源/固定点 | 许可/分发注意 |
|---|---|---|
| ClassEval 87 | `FudanSELab/ClassEval` commit `b65913a7980a8a59f77a1f2b97f7bca78c2d0909`，MIT；原始 100 题中排除 13 题 | `classeval_fresh_holdout_20261230/data/ClassEval_data.json`；公开数据，无时间索引，不能声称模型未见过 |
| Collu-Bench | revision `886c68053c5f4f63dfd41d9162b5b91e227e94c3`；旧 75 题、新 160 题、shard-4 fresh 120 题 | BSD-3-Clause-Clear（见旧 pilot 结果卡/数据卡）；是公开基准的派生任务，不是官方成绩 |
| TruthfulQA | `multiple_choice` validation；固定 200 题（seed 20261229），Apache-2.0；HF revision 记录在旧 pilot 的 `experiment_spec.md` | 结果卡与固定子集已公开；不是全量成绩 |
| AG News / TNEWS | AG News 2,000 条；TNEWS 2,000 条（抽样规则见 `v3_external_validations_20261226/DATA_ACCESS.md`）；五嵌入两语料 | **原文/嵌入不重新分发**；TNEWS 上游许可标记不明；AG News 许可/再分发需上游核对；这是主题代理标签，不是任务等价标签 |
| 关系研究公开评论/私信 | 31 条公开视频评论；177 条私信消息（私信原文不公开） | 单人类便利样本；不是分类器准确率；不要猜私信内容 |
| 合成安全治理、V1/V2/V3、关系原型 | 纯合成/自生成 | 不是现实效果、不是生产系统 |

代码许可：当前仓库代码 **AGPL-3.0-or-later**，文档 **CC BY 4.0**；公开 `v0.3.1` 发布时为 MIT，已授予的 MIT 权限不可追溯撤销。详见 `LICENSE`、`LICENSE-DOCS`、`EVIDENCE_LEDGER.md`。本文件不构成法律意见。

## 3. API/模型版本与记录缺口

- **ClassEval 生成器：** `kimi-k3.1-pro`（Moonshot；`reasoning_effort=low`，temperature 修订为 1.0）、`qwen4-max`（Alibaba；`enable_thinking=false`）、本地 `gemma-2-2b-it-q4km`（Q4_K_M，权重 SHA-256 记录于 `model_plan.json`）。选择器：`deepseek-v4-pro`、`deepseek-flash`，3 seeds（20270101–20270103），bootstrap seed 20270104。详见 `classeval_fresh_holdout_20261230/model_plan.json`。
- **Collu-Bench 线：** 旧 75 题选择器 Qwen2.5-Coder-1.5B/7B（本地）、托管 DeepSeek V4-Pro/V4.1-Flash；旧 75 与 fresh 120 的候选来源为 GPT-4o-mini、Llama3-8B；契约试点生成器/选择器均为 DeepSeek。具体响应模型名、路由、指纹与修正见各实验报告/结果卡。
- **Gate-leak：** 本地 Qwen2.5-Coder-7B-Instruct、Gemma-2-2B-IT、Phi-3.5-mini-instruct；强模型轮 Kimi K3.1 Pro、Qwen4 Max、DeepSeek V4 Pro（通过 DSH 子智能体，带上下文；不是裸 API）。
- **原始核心：** `all-MiniLM-L6-v2`、`BAAI/bge-small-zh-v1.5`、`paraphrase-multilingual-MiniLM-L12-v2`、`intfloat/multilingual-e5-small`、`BAAI/bge-m3`；HF commits、权重 SHA-256、依赖版本和编码约定见 `v3_external_validations_20261226/DATA_ACCESS.md`。
- **缺口：** 不是每个 API 模型都有带日期的权重快照；部分只有当时的路由名、响应模型名/指纹与报告记录。不能把当前 API 名称等同于确定不变的权重版本；外部审计应把这些视为未独立验证项。

## 4. 成本估算（不是供应商账单）

| 轮次 | 估算 CNY | 来源/备注 |
|---|---:|---|
| 旧 API 75 题选择器（两模型） | ≈¥0.6986 | `benchmark_pilot_collu_api_20261229/RESULT_CARD.md`；报告值约 0.6986，结果目录含 per-model cost；未含人工/门/会话 |
| Collu-Bench fresh 120 选择器 | ¥0.45706084 | `collu_fresh_holdout_20261230/REPORT.md`；V4-Pro + Flash |
| Fresh 120 顺序平衡扩展 | ¥0.4174695 | `collu_order_balanced_20261230/REPORT_20261230.md`；948 次额外调用；累计选择器 ¥0.87453034 |
| 契约修复开发试点 | ¥0.60901072 | `collu_contract_pilot_20261230/REPORT_20261230.md`；生成 + 选择，仅 DeepSeek；候选池近天花板 |
| ClassEval 新留出 | ¥18.74451（上限 ¥78） | `classeval_fresh_holdout_20261230/REPORT_20261231.md`；生成 ¥13.03607 + 选择 ¥5.70844；本地 Gemma 未计费 |
| 本地小模型/TruthfulQA/嵌入实验 | API 费用 ¥0（本地 CPU） | 未折算硬件/电力/时间；不应写成实际总成本 |

**共同限制：** 金额是 usage × 冻结费率/公开费率的估算；不是供应商账单；没有实测真实 LLM 长链 token/墙钟/能耗/人工复核工时；没有把本地硬件/电费/会话成本折成货币。

## 5. 离线核对命令

在仓库根目录、已准备 Python 3.10+ 的环境执行下列命令（不调用模型 API；只用旧产物）：

```powershell
python author_confirmation_20261230\verify_saved_claims.py
python collu_author_confirmed_20261230\verify_strict_results.py
python verification_kit\examples\check_published_frontier.py
python -m unittest discover -s verification_kit\tests -v
```

2026-12-31 本地核对结果：`verify_saved_claims.py` 输出 `61/61 checks passed`；`verify_strict_results.py` 输出 `43/43 checks passed`；published-frontier 兼容检查重现 candidate-level `A=15/B=4/C=0`、task-level `A=14/B=3/C=0`；VerifyKit 单元测试 7 个全部通过。  
这些命令检查**保存产物与报告数字的一致性**；它们不验证语义修复是否正确，不重跑付费 API，不替代独立人审。其他脚本可能写出/覆盖分析产物，若要做完整复算请在 fork/副本中运行并按各报告说明操作。

## 6. 关键结果索引（全部数字请回源文件）

- **ClassEval 新留出：** `classeval_fresh_holdout_20261230/REPORT_20261231.md`、`experiment_spec.md`、`results/summary_metrics.json`、`results/primary_metrics.csv`、`results/candidate_labels.csv`、`results/validation_checks.json`（40/40 PASS）；87 题、257 候选、每模型 771 次；V4-Pro/Flash B1 59.53%/61.35%，coverage 70.30%/71.98%，precision 77.68%/77.12%，zero-pass acceptance 37.92%/42.50%；27/87 零通过；审计/结论边界见报告。
- **ClassEval zero-pass 作者侧审计：** `classeval_zero_pass_audit_20261231/REPORT_20261231.md`、`results/task_audit.csv`、`results/candidate_audit.csv`、`results/audit_validation.json`（16/16）；27 题、80 候选、160 个测试组复执 0 不一致；27/27 为 `spec_or_test_ambiguity`（11 direct conflict / 16 underspecified）；76/80 共享共同阻塞；非独立、非人审、0 API。 
- **Collu-Bench fresh 120：** `collu_fresh_holdout_20261230/REPORT.md`、`AUDIT_20261230.md`、`results/validation_checks.json`（38/38 PASS）；120 题、278 候选；V4-Pro/Flash precision 93.72%/95.05%，coverage 57.50%/61.67%，B1 56.11%/60.28%，36/120 零通过（全部 MBPP）。 
- **事后接口归一化：** `collu_interface_normalization_20261230/REPORT_20261230.md`（L1/L2/L2b/L3；L1 零通过 36→13；L3 除 `mbpp/743` 外零通过消除；全部 post hoc）。
- **顺序平衡：** `collu_order_balanced_20261230/REPORT_20261230.md`（额外 948 次；官方标签平衡 B1/coverage/precision 55.52/57.67/93.35 与 57.67/59.47/93.95；单次 top-1 仍对位置敏感）。
- **契约试点与严格重算：** `collu_contract_pilot_20261230/REPORT_20261230.md`、`collu_author_confirmed_20261230/REPORT_20261230.md`（项目方签核、非独立；严格校验 43/43；旧 35 题平衡 B1/coverage/precision 67.05/69.32/95.08 与 70.08/73.48/93.81；均不可与 ClassEval 直接比较）。
- **Gate-leak：** `gate_leak_blind_review_20261230/REPORT.md`（本地小模型 228 计划调用、227 有效；A=0/B=15/C=4）；`gate_leak_frontier_review_20261230/EXTERNAL_AUDIT_BRIEF.md`、`SUMMARY_AND_BOUNDARIES.md`（114/114 有效；A=15/B=4/C=0；无独立人审、payload-blind/context-exposed）。
- **原始核心：** `REPORT_REAL.md`、`README_SUMMARY.md`、`v3_external_validations_20261226/README.md`（阈值为条件值；无真实 LLM 长链实验）。
- **负结果旧 pilot：** `benchmark_pilot_20261229/`、`benchmark_pilot_collu_20261229/`、`benchmark_pilot_collu_7b_20261229/`、`benchmark_pilot_collu_api_20261229/` 与 `_stage2/`（已保留，不在本交接中改写）。

## 7. 无法验证/未做清单（必须原样保留）

- 无独立双人人工盲审/第三仲裁；项目方签核不是独立人审；作者自检 0/5 + 0/3 未完成。
- 无外部团队复现；没有独立实验室/外部模型对核心结论的复验。
- 无时间隔离/防污染数据；ClassEval 等公开数据可能被预训练认识，且 ClassEval 无时间索引。
- 无真实 LLM 长链实验、无真实用户研究/可用性结果、无生产部署、无真实人力/硬件/能耗成本。
- 关系研究是单人类便利样本，私信原文不可公开；合成安全治理是纯合成; VerifyKit 无外部人工试点数据。
- 模型版本、API 指纹、数据许可和费用均有记录边界；本索引不能替代对原始文件的独立审计。
