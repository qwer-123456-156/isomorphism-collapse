# VerifyKit

**一句话**：给"AI 的判定"配一把能被人查的尺子——判定发生时留下依据，第三方能复算。

**三个可复算的数**（A/B 两组查询集与分母不同，只比比率，不相加）

- 语义缓存：同一嵌入、同一阈值下，正确与错误两组的命中率相差不足 1 个百分点，置信区间重叠（BGE-small 86.5% vs 85.6%；BGE-M3 94.25% vs 92.9%）。在这个水平上，相似度对“答案对不对”几乎没有区分力。
- 参数一致性门（同一道门的两侧）：漏——错误缓存拦截 987/987（bge-small-zh-v1.5 / 0.70 / B 池；其余格见 B_contamination.csv）。
- 参数一致性门：误杀——正对照 0/800。  
  （解析器与题集同源，不构成对自由文本的证明；脚本与输出见 `semcache_holdout_20261231/A_effectiveness_gated.csv`）

**你可以直接做的三件事**

1. 跑一遍：`verification_kit/`（纯标准库，约 2 秒，视机器，不联网）
2. 看主梁实验：`semcache_holdout_20261231/REPORT_SEMCACHE.md`（含 R3 增补）
3. 看全部实验：`reports/INDEX.md`

**与已有工作的关系**：本方法与 2026 年已发表的"确定性输入键 + 复用守卫"类工作（arXiv 2611.09254）同源；我的增量在判据形态（用结构化字段一致性替代模型判等价）与记账方式（同时报漏与误杀两个分母），以及判定依据是否可被第三方复核。

**边界**：纯合成题集、零 LLM 调用、无第三方复核、无真实用户。不主张可用于生产，也不主张该方法在自由文本上有效。

## 数字地图（四个数来自不同数据池，禁止横比）

| 数字 | 出自哪个池 | 它能说明什么 | 它不能说明什么 |
|---|---|---|---|
| 114/114，A=15 / B=4 / C=0 | gate-leak 19 候选，三模型两顺序 | 多模型复判可复跑、4 个 B 仍漏网 | 不是严格盲审，非人工确认 |
| 20.30%（27/133） | ClassEval 257 候选 | 可见测试通过、隐藏测试失败 | 不是模型正确率 |
| 27/27（11 冲突 + 16 未定义边界） | ClassEval 零通过题，作者侧归因 | 零通过题里判据存在缺口 | 不是“模型能力为零”，也非独立人审 |
| 85.37% | AG News 2,000 条 （对应代表作第二项） | 相似度阈值筛选的精度 | 不适用于代码判定 |

**以上四个数来自四个不同数据池，禁止相加、相除或横比；跨池比较只在同一行内做。**

> 注：数字地图中的 ClassEval 27/27 项为作者侧事后判定。

**诚实度：** 研究原型，不是生产系统或已验证分类器；多模型复核无独立人工评审、无严格盲审；零通过归因是作者侧事后审计、非确认性；合成安全治理为纯合成；“事后敏感性”与“非确认性”的原文边界保留在下方。外部评审协议当前为 SPEC_ONLY（只有协议，尚未执行）。

**可讨论的岗位 / 合作方向：** AI 评测 / 模型策略

## 3 分钟自己跑一遍

要求：Python 3.10+，无网络。

1. git clone 本仓库
2. 进入 `verification_kit`，执行 `python examples/check_published_frontier.py`
3. 应输出候选级 **A=15 / B=4 / C=0**、任务级 **A=14 / B=3 / C=0**

只依赖 Python 标准库；不调用模型、不执行候选代码；实际耗时取决于机器。

跑不通时先看 `verification_kit/README.md`「已知失败」；仍不通请开 Issue 并附脚本输出的前 20 行。

内置单元测试；更多说明见 [verification_kit/README.md](verification_kit/README.md) 与 [TUTORIAL.md](verification_kit/TUTORIAL.md)。

**主梁实验（语义缓存留出）**：[REPORT_SEMCACHE.md](semcache_holdout_20261231/REPORT_SEMCACHE.md) · [R3 修正增补](reports/semcache_R3_addendum_20261231.md) —— 纯合成（非实测）、非真实用户研究、未人工复核。

**第一次来，先看：** [交互全景台](https://qwer-123456-156.github.io/isomorphism-public/atlas_20261226/) · [核心研究摘要](README_SUMMARY.md) · [最新强模型复核（2026-12-30）](gate_leak_frontier_review_20261230/SUMMARY_AND_BOUNDARIES.md) · [开放验证工具包 v0.1](verification_kit/README.md) · [公开站](https://qwer-123456-156.github.io/isomorphism-public/) · [全部实验目录一览](reports/INDEX.md)

## 三项代表作

| 方向 | 我做了什么 | 可核验的结果 | 从这里看 |
|---|---|---|---|
| **多模型评测复核（gate-leak）** | 针对 19 个“通过 visible 测试、却失败 hidden 测试”的候选做预注册复核；强模型轮使用 Kimi K3.1 Pro、Qwen4 Max、DeepSeek V4 Pro，三模型 × 两种顺序 | **114/114** 个强模型回答有效，0 缺失 / 0 invalid / 0 retry；**15/19** 候选在三模型双顺序下均判 `violates`；**19/19** 在冻结 hidden 测试上至少失败 1 条（visible 41/41 通过） | [边界汇总](gate_leak_frontier_review_20261230/SUMMARY_AND_BOUNDARIES.md) · [审计简报](gate_leak_frontier_review_20261230/EXTERNAL_AUDIT_BRIEF.md) |
| **相似度门控与真实数据验证** | 2,000 条 AG News 文本、1,999,000 对；21 个划分种子；后续扩展 5 个嵌入模型 × 2 个语料 | 阈值 0.685 时留出集精度 **85.37%**、同主题召回仅 **0.2815%**；跨 21 seed 阈值 **0.58–0.73**；高精度伴随低覆盖 | [REPORT_REAL.md](REPORT_REAL.md) · [外部验证索引](v3_external_validations_20261226/README.md) |
| **ClassEval 零通过归因（作者侧事后审计）** | 对 27 道 zero-pass 题逐题做事后审计：检查题面/测试契约、共享隐藏测试失败与候选分布 | **27/27** 题存在题面/测试歧义（**11** 题直接契约冲突、**16** 题题面未定义边界）；**76/80** 个候选共享该共同阻塞；离线、0 API、不改冻结标签与主指标；作者侧事后审计，非独立、非人审、非确认性；不是原 ClassEval 作者或测试一定有错，不能外推全部 87 题 | [作者侧事后审计报告](classeval_zero_pass_audit_20261231/REPORT_20261231.md) |

**另：交互原型与合成安全治理** —— 五页可操作设计全景台、关系判断卡、12 个合成 action badcase、action schema 与审计清单；可在浏览器直接试用；安全治理部分明确为**纯合成**，不是现实效果或生产系统。见 [交互全景台](https://qwer-123456-156.github.io/isomorphism-public/atlas_20261226/) · [安全治理说明](synthetic_safety_governance_20261226/README.md)

**这些工作体现了什么能力：** 实验与对照设计；预注册、盲化与判分规则；Python 数据分析与可复算脚本；成本 / 误差 / 失败案例会计；交互原型与前端实现；把复杂结果写成非技术读者能读懂、审计者能复核的材料。

## 招聘方 / 非技术读者阅读路径

| 时间 | 建议读什么 |
|---|---|
| 30 秒 | 本页顶部 + [核心研究摘要](README_SUMMARY.md) |
| 3 分钟 | [最新强模型复核边界汇总](gate_leak_frontier_review_20261230/SUMMARY_AND_BOUNDARIES.md) + [交互全景台](https://qwer-123456-156.github.io/isomorphism-public/atlas_20261226/) |
| 10 分钟 | [真实数据验证报告](REPORT_REAL.md) + [gate-leak 主报告](gate_leak_frontier_review_20261230/REPORT.md) |
| 技术复核 | [gate-leak 外部审计简报](gate_leak_frontier_review_20261230/EXTERNAL_AUDIT_BRIEF.md) · [证据分级表](atlas_revision_20261227/evidence_grades_20261227.md) |

## 最新更新（2026-12-31）

- **A 多模型复核：** 19 候选、三模型两顺序、**114/114** 调用有效；候选级 **A=15 / B=4 / C=0**；**4 个 B 仍为漏网**，未达到强模型一致违规阈值（payload-blind / context-exposed，非严格盲审）。
- **B 20.30%：** ClassEval 池 257 个候选中 **27/133（20.30%）** 出现可见测试通过、隐藏测试失败；87 题中 27 题零通过（ClassEval 是公开的早期数据，没有时间索引防污染）。
- **C 零通过归因：** ClassEval **27/27** 题存在题面/测试歧义（**11** 题直接契约冲突、**16** 题题面未定义边界）；**76/80** 个候选共享该共同阻塞；作者侧事后审计，非独立、非人审、非确认性，不能外推全部 87 题。

<details>
<summary><b>A/B/C 展开说明（从明面压缩移入；原文保留）</b></summary>

- **A 多模型复核：** 完成两轮预注册多模型 gate-leak 复核；强模型轮 **114/114** 个回答有效，候选级 **A=15 / B=4 / C=0**（A=三模型双顺序均判违规；B=其余；C=三模型均判满足），任务级 **A=14 / B=3 / C=0**。冻结 hidden 测试复执：**19/19** 通过全部 visible（41/41），且至少失败 1 条 hidden（28/56）；**4 个 B 仍为漏网**，只是未达到强模型一致违规阈值。原始回答、复执对照、边界与已知操作偏差全部留档；**没有独立人工评审**，后续仍需人审、对照与重复实验。见 [边界汇总](gate_leak_frontier_review_20261230/SUMMARY_AND_BOUNDARIES.md)。
- **B 20.30%：** 完成 **ClassEval 类级新留出实验**（87 题、257 个测试盲候选；本项目首次使用这类任务；非官方成绩、无人工审查）：每题 3 seeds 且候选顺序完全循环平衡，V4-Pro B1/coverage/precision 为 **59.53%/70.30%/77.68%**，Flash 为 **61.35%/71.98%/77.12%**；27/87 题零通过，零通过题上仍分别接受 **37.92%/42.50%**；**27/133 个 public 通过候选在 private 失败（20.30%）**。完整性校验 **40/40 PASS**。ClassEval 是公开的早期数据，没有时间索引防污染，不能与 Collu-Bench 旧结果直接比较。见 [ClassEval 新留出报告](classeval_fresh_holdout_20261230/REPORT_20261231.md)。
- **C 零通过归因：** 完成 **ClassEval 27 道 zero-pass 题的作者侧事后审计**（离线、0 API、非独立、非人审，不改冻结标签与主指标）：Qwen4 Max 与 Kimi K3.1 Pro 在 **27/27** 题上共享至少一个隐藏测试失败；作者侧判定 **27/27 存在题面/测试歧义**（**11** 题直接契约冲突、**16** 题题面未定义边界）；76/80 个候选共享该共同阻塞。这只说明这些 zero-pass 不能直接当作“模型能力为零”，不是说原 ClassEval 作者或测试一定有错，也不能外推全部 87 题。见 [作者侧事后审计报告](classeval_zero_pass_audit_20261231/REPORT_20261231.md)。

</details>

<details>
<summary><b>其余 5 条更新（原样保留，点击展开）</b></summary>

- 完成**全新留出验证**（shard 4 未用的 120 题）：候选构造不看测试、visible 只做门控、hidden 只做最终评估，允许 0/1/多个通过候选。I1 precision **93.72% / 95.05%**、coverage **57.50% / 61.67%**；**36/120 题零通过（全部是 MBPP）**。这说明旧 95.01% / 99.07% 是构造条件下的自动接受 precision，不能当真实正确率。见 [全新留出验证报告](collu_fresh_holdout_20261230/REPORT.md)。逐题事后审计：36 个零通过题中 **33 题是题面/测试缺陷、3 题是 hidden 测试过严/边界未定义、0 题候选生成全错、0 题选择器全错**；覆盖率分母含零通过题，排除后会升到 79.76%/85.71%。见 [审计报告](collu_fresh_holdout_20261230/AUDIT_20261230.md)。
- 完成**接口归一化事后敏感性**（不调用新模型、不重跑选择器，只用原 top-1 重算标签）：只修函数名/冗余参数，36 个零通过题降到 **13**，coverage 升至 **72.78%/76.67%**；较宽接口/表示/精度修复后零通过只剩 **`mbpp/743`**（测试自身不一致，未修），coverage **81.94%/86.94%**、precision **94.58%/95.85%**。这说明原 coverage 瓶颈很大一部分来自测试/题面接口，不是选择器本身；但这是事后敏感性，不能替代原始主结果或当作确认性验证。未做人审/外部模型复验。见 [接口归一化敏感性](collu_interface_normalization_20261230/REPORT_20261230.md)。
- 完成**候选呈现顺序循环平衡扩展**（同一 120 题，仅 DeepSeek 两模型，额外 948 次调用、¥0.4174695；预注册 `3cc0c3d3`）：官方标签平衡后 B1/coverage/precision 为 **55.52%/57.67%/93.35%**（Pro）与 **57.67%/59.47%/93.95%**（Flash），与原始单顺序接近但 Flash 略低；top-1 全顺序一致率 **73.06% / 81.11%**，位置偏好方向相反。接口归一化 L3 标签下平衡 coverage 仍为 **84.05% / 85.97%**，说明覆盖提升不是原顺序偶然，但顺序敏感性仍是限制；未做人审/外部模型。见 [顺序平衡扩展](collu_order_balanced_20261230/REPORT_20261230.md)。
- 完成**契约修复开发试点**（35 题、仅 DeepSeek；开发性/非确认性）：140/140 生成样本有效；32 题形成候选池（3 题因去重后不足 2 个不同实现被剔除），90 个候选 85 个 hidden 通过、0 个零通过题。平衡顺序下 B1/coverage/precision：V4-Pro **98.89%/98.89%/100%**，Flash **99.63%/99.63%/100%**；但 22/32 题的 3 个候选全对，选择区分度不足，且 top-1 全顺序一致率仅 30.21%/33.33%。契约与测试修复是事后作者侧产物，未做人审/外部模型；不能当确认性验证。见 [契约试点报告](collu_contract_pilot_20261230/REPORT_20261230.md)。
- 收到**作者本人对 36 个零通过题的签字确认（非独立、非盲审，不构成外部验证）**：35 题接受、`mbpp/743` 排除；见 [确认记录](author_confirmation_20261230/CONFIRMATION_RECORD.md) 与 [逐题签核表](author_confirmation_20261230/author_review_form.csv)。确认者是作者本人，不是 MBPP 原始出题作者，也不是独立盲审。原确认包的离线一致性检查仍为 **61/61 PASS**。<br>完成**确认后的严格契约与标签重算**（纯离线，无新 API）：35 题按严格原生返回类型评测；旧 35 题 88 个候选中 18 个标签改变、hidden 通过从 54/88 降到 40/88，并新增 3 个零通过题（`mbpp/737`、`mbpp/787`、`mbpp/794`）；契约试点新生成的 90 个候选标签与 L3 完全一致、仍无零通过题。35 题旧候选平衡 B1/coverage/precision 为 Pro **67.05%/69.32%/95.08%**、Flash **70.08%/73.48%/93.81%**。附带 119 题事后视图（743 排除）原始顺序 B1/coverage/precision 为 Pro **77.03%/77.03%/96.36%**、Flash **81.23%/82.35%/96.60%**。严格校验 **43/43 PASS**。见 [严格契约报告](collu_author_confirmed_20261230/REPORT_20261230.md)。

</details>

## 开放验证工具包 v0.1

[**verification_kit/**](verification_kit/README.md) 是这一系列工作沉淀出的可复用试点基础设施，适合交课题组、评测团队或其他研究者直接试用：

- **可直接运行：** `python -m verifykit build --items <items.jsonl> --out <新目录> --reviewers <r1> <r2>`，随后 `validate`、`analyze`、`manifest`；只用 Python 标准库。完整参数见 [TUTORIAL.md](verification_kit/TUTORIAL.md)。
- **把流程固定下来：** 盲化任务生成、严格 JSON schema、跨顺序一致判定（A/B/C）、评审者两两一致率、任务级保守汇总、A 类反例导出、SHA-256 清单；
- **可复核：** 兼容复跑已发布 19 条 gate-leak 复核，重现 **A=15 / B=4 / C=0**；附人工试点协议、CSV 评审表单和试点申请 Issue 模板；
- **边界明确：** 不调用模型、不执行候选代码、不替代独立人工评审；当前是 v0.1 研究试点包。

详见 [verification_kit/README.md](verification_kit/README.md) 与 [PILOT_PROTOCOL.md](verification_kit/PILOT_PROTOCOL.md)。

## 证据状态（请先看）

- 本仓库是**独立研究原型集合**，不是生产系统、不是已验证分类器、不是 P=NP 证明。
- 多模型复核是 **payload-blind / context-exposed agent-mediated review**，不是严格盲审；没有控制 seed / temperature / reasoning_effort，没有同顺序 seed 重复。
- **没有独立人工评审**；外部两人评审协议为 SPEC_ONLY。公开题面可能被预训练认识。
- 原核心是真实数据与仿真混合；关系研究是小样本探索；合成安全治理是**纯合成**。不要把这些数字写成现实效果或准确率。
- 细粒度边界见 [gate-leak 边界汇总](gate_leak_frontier_review_20261230/SUMMARY_AND_BOUNDARIES.md)、[LIMITATIONS](docs/LIMITATIONS.md) 与 [证据分级表](atlas_revision_20261227/evidence_grades_20261227.md)。

---

## 研究地图（五个并列部分）

| 并列项 | 核心问题 | 先看这个 |
|---|---|---|
| **1 原始核心**（v0.3.1） | 用相似度省核验成本，什么时候会误接受？ | [核心研究摘要](README_SUMMARY.md) · [同构校验台](https://qwer-123456-156.github.io/isomorphism-public/review/index.html) · [报告索引](REPORT.md) |
| **2 关系判断**（探索性） | 同一个 AI 话题，评论 / 对话到底在不在回答同一个问题？ | [同题，未必同角](RELATION_STUDY_20261226.md) · [8 条小范围试用](https://qwer-123456-156.github.io/isomorphism-public/trial_relation_20261226/) |
| **3 交互原型**（可操作） | 不懂术语的人能自己开始、做完吗？ | [设计全景台](https://qwer-123456-156.github.io/isomorphism-public/atlas_20261226/) · [8 条小范围试用](https://qwer-123456-156.github.io/isomorphism-public/trial_relation_20261226/) · [早期五类关系卡](https://qwer-123456-156.github.io/isomorphism-public/relation_app/) |
| **4 合成安全治理**（纯合成） | 有不可逆副作用的动作，怎么分级、设门、回滚、记账？ | [12 badcase + Schema + 12 对抗 + 5 套利 + 审计清单](synthetic_safety_governance_20261226/README.md) |
| **5 全景与边界** | 上面几层怎么合起来看？哪些话不能说？ | [设计全景台](https://qwer-123456-156.github.io/isomorphism-public/atlas_20261226/) · 本页下方「非技术读者入口」 |

**一句话主线：相似不是证明；同主题不是同题；同向不是同构；补了锚点也不保证一致。所以要把分母、门控、回滚和边界写清楚。**

> **不是一条已打通的流水线。** 五项是并列的方法 / 原型，共用“相似不是证明”的问题意识。旧 V1 / V2 / V3 成本实验、关系判断小样本、合成安全治理各有自己的口径；**证据分层见 [2026-12-27 证据分级表](atlas_revision_20261227/evidence_grades_20261227.md) 与 [修订报告](atlas_revision_20261227/README.md)**。

## 2026-12-27 独立评审修订

- 口径与措辞按评审修订：三口径1000/40/3/10是**合成算术示例**；关系9/31、14/31、κ≈.318是**公开小样本探索**（不是准确率，κ不能跨类别数横比）；12个badcase/对抗是**纯合成**，不是实测效果。
- 把旧称“实际内容锚点”统一改称**派生材料锚点**：V01为观看者口述；V02/V03为平台AI摘要，非逐字原文。
- 31条评论的脱敏文本、人类标签与两轮AI复标标签/理由已公开：[关系证据包](atlas_revision_20261227/relation_evidence_20261227/README.md)。8条试用目前只是交互原型，**没有可用性结果**；5问自检**尚未完成**。
- 完整整改、无法验证清单与真实事故对照：[atlas_revision_20261227/README.md](atlas_revision_20261227/README.md)。

## 2026-12-26 更新

- **交互版设计全景台**：五页可点——全景 / 关系判断（内嵌8条试用）/ 动作风险（12个合成案例）/ 三口径（可改数字）/ 证据边界。
- **同题，未必同角**：3条公开视频31条评论 + 2段私信177条消息（原文不公开）。六类研究稿把“同题异角”与“同主题异问”拆开，记下资格审问、礼貌转移等动作；盲标/独立AI复标的一致率只是口径对照，**不是准确率**。
- **合成安全治理增补**：4档风险表、行动 Schema、12个合成 badcase、12个对抗/OOD、5个指标套利、独立审计清单、作者5问诚实模板。全部纯合成，**not_for_production**。
- **原核心的外部数据补充**：五嵌入、两语料补充显示低同主题召回/阈值不稳仍出现；Sci/Tech 不是永远最差（见下方折叠的原核心索引）。

<details>
<summary><b>原核心的版本号、报告索引与 2026-12-26 更新（展开）</b></summary>

### When does similarity reduce verification cost? A synthetic + real-data stress test

**Project:** Isomorphism-Collapse (同构约束下的计算复杂度坍缩仿真)  
**Author:** 谢佳峻  
**Project start:** 2026-12-11  
**First completed:** 2026-12-14  
**Current version:** v0.3.1 (real-validation milestone; proposed tag `v3-real-validation`)  
**Public release:** 2026-12-14
**Reader guide update:** 2026-12-17 — a non-specialist guide was added; no experimental claims changed since v0.3.1.

**Status**: research prototype `v0.3.1` · not a production system · not a proof of P=NP  
**Language**: Python 3.10+ · NumPy · Matplotlib · optional PyTorch / sentence-transformers  
**Reports**: [synthetic](REPORT.md) · [contaminated](REPORT_NOISE.md) · [dynamic/percolation](REPORT_V3.md) · [real-data validation](REPORT_REAL.md) · [education pilot simulation](REPORT_EDU_SIM.md)

**2026-12-26 external-validation addendum:** [five follow-up studies + preregistrations](v3_external_validations_20261226/README.md) — across five embedders and two topic corpora, the original low same-topic recall / unstable 80%-threshold pattern persists, but Sci/Tech is **not** always the uniquely worst topic (mean-lowest on AG under all five embedders; TNEWS frequently has Business lowest). The review-budget "audit starvation" signal is weak and exploratory. No raw TNEWS text or embeddings are redistributed. [Data access, model commits and reconstruction steps](v3_external_validations_20261226/DATA_ACCESS.md).

**Try it with your own data:** [minimal pair-screening CLI](v3_pair_screen_20261226/README.md) — a calibrated cosine screening demo that outputs accept/review/reject from your own labeled calibration pairs + unlabeled input pairs. It is a screening heuristic, **not truth checking or the full V3/V4 pipeline**; a labeled calibration set is required.

**点击式网页判断卡（早期五类原型）：** [同题，未必同角](v3_pair_screen_20261226/relation_app/README.md) — an offline single-page app that separates “same angle, different wording” from “same issue, different angle” using three user-answered questions (no model call; by hand). Five outcomes: same-angle paraphrase / same-angle conflict / same-issue different-angle / different-issue / cannot judge. **This is the early five-class prototype.** The later six-class research revision (exploratory) is documented in [the real-dialogue addendum](RELATION_STUDY_20261226.md); they are not the same taxonomy.

**2026-12-26 real-dialogue addendum (exploratory):** [同题，未必同角：从“同主题”到关系判断的探索记录](RELATION_STUDY_20261226.md) — a follow-up on real discourse: 3 public videos / 31 top-level comments and 2 private-chat threads / 177 message bubbles (not redistributed). It separates “same question, different angle” from “same theme, another question”, adds dialogue moves such as credential interrogations and polite deflection, and reports human/AI relabelling disagreements. **Exploratory method and prototype work, not a validated classifier; heuristic categories, not laws.**

**先看摘要：** [README_SUMMARY.md](README_SUMMARY.md) — 30 秒版、关键结果与边界，以及 5 分钟 V3 快验入口。

**名称口径（2026-12-18）：** **V1** 是总称，包含两个不同实验：**V1-multiagent** = 多智能体同构坍缩（1,000 agents、96 维、3,455 对；`isomorphism_collapse.py`、`REPORT.md`）；**V1-interface** = 接口层成本模型（N=64/h=.50、9.636268s vs 5.408ms；`v1_interface_sim/`、`LATEST_MODEL_RESULTS_20261216.md` 的接口表）。**V2、V3** 编号不变；**v0.3.1** 是项目发布版本名，不是 V1 的版本号。

</details>

---

## 非技术读者入口（先看这里）

**这个仓库在问什么：** 当两段文字“看起来很像”时，能不能省掉逐一核验的成本？实际测的是：把 2,000 条新闻文本变成向量后，用相似度阈值筛选文本对，会命中多少同主题的文本对（同主题对召回率），以及被接受的文本对里有多少是不同主题的（错收率）。它**没有**把这些比例折算成省下的核验工时或算力。

**先知道两个词：** 把每条新闻变成一串数字，叫**嵌入**（embedding）；比较两串数字的方向有多接近，叫**余弦相似度**（越接近 1 越像）。它不等于两段文字在任务上等价。以下非技术入口中的数字是 **2026-12-24 的 AG News+MiniLM 基线**；2026-12-26 的多嵌入/中文补充见顶部 addendum。

**三件最该先知道的事：**

- 在全部 2,000 条 AG News 文本两两组成的 1,999,000 个无序对中，余弦相似度 ≥0.85 的只占 **0.0207%**。在固定的一次 70% 训练 / 30% 留出（600 条文本，179,700 对；`random_state=42`）划分里，把阈值校准到 **0.685** 后，留出集精度 **85.37%**：164 对被接受，其中 140 对同主题、24 对不同主题，也就是被接受的对里 **14.63%** 是错收的；对按主题标签算作同主题的 49,734 对，只命中了 **0.2815%**（140 / 49,734）。**“精度高”可能只是“几乎什么都不要”。**
- 这所有数字都限定在 AG News 文本 + MiniLM 嵌入 + 合成实验里；**不是**现实人群、学校、招聘或贷款的证据。这里“同主题”只是 AG News 的 4 个主题标签，是“同 Schema”的粗代理，不是严格的任务等价。
- **它不是“证明 P=NP”，也不是“AI 会统治社会”的预测**；它没有部署、没有真实用户，也没有运营中的系统。
- **0.685 不是稳定常数：** 换 21 个划分种子重做同样流程，阈值在 **0.58–0.73**，留出集精度 **72.25%–85.37%**，同主题对召回 **0.205%–0.581%**；21 次里 13 次留出精度低于 80%。同主题召回极低这个方向还在，但具体数字随划分而变。
- **不确定性比二项区间大：** 按 600 个留出文本做 2,000 次 document-level bootstrap，精度 95% 区间约 **72.4%–95.2%**、同主题对召回约 **0.183%–0.408%**、条件误收约 **4.8%–27.6%**。动态游走 5 个种子的 t=10 失效率为 **12.17%–13.72%**；跨维 PCA 4 个种子在阈值 0.685 下的预测数 16–66、精度 66.7%–95.7%，**极不稳定，只能当机制演示**。原 seed=42 的一端偏高精度、低覆盖。
- 上述 Wilson 近似区间按二项独立“对”算会偏窄，只作参照。文档级 cluster bootstrap（固定 seed=42、阈值 0.685、600 条留出文本、2,000 次、权重 m_i m_j、排除同文副本互配）只覆盖留出文档抽样变异；不覆盖训练/留出划分种子、阈值选择、嵌入模型变更、AG News 2,000 条文本抽样，也不是全不确定性区间。

**术语或数字看不明白？** 先看 [这份中文读者指南](docs/READER_GUIDE_ZH.md)，再按 [中文一页纸](docs/ONE_PAGER.md) → [FAQ](docs/FAQ.md) → [LIMITATIONS](docs/LIMITATIONS.md) 读。哪一句不清楚，欢迎开一个 issue 引用原句——我们会补清楚；不需要技术背景。这里的 “translator node” 只是网络模型中的节点，不是对某种人的称呼或预测。

**想帮一点：** 见 [CONTRIBUTING.md](CONTRIBUTING.md) 的五个起点；2026-12-26 已补上第二套主题语料与五个嵌入的对照（见 addendum）——现在最缺的是**真实任务标签、真实 LLM 长链实验、人工复核、实测成本，以及独立复现/失败复现**。

---

## One-sentence finding

On 2,000 AG News texts embedded with `all-MiniLM-L6-v2`, only **0.0207%** of pairs (414/1,999,000) have cosine similarity **≥0.85**. A threshold of **0.685**, calibrated on one 70% training split (`random_state=42`), reaches **85.4%** precision on the 600-text holdout but only **0.28%** recall on same-topic pairs (140/49,734 = **0.2815%**); 164 pairs are accepted (0.091% of the 179,700 holdout pairs). Across 21 split seeds, thresholds were 0.58–0.73, holdout precision 72.25–85.37%, and same-topic recall 0.205–0.581%. In a simulated 2,000-node network (KMeans clusters plus random synthetic bridges), the interpolated translator density at which the mean largest connected component reaches 80% is **~73%**—not a measure of agreement or consensus.

> **Similarity is not schema equivalence. In this dataset, high precision comes with tiny recall on same-topic pairs. Thresholds must be calibrated, not borrowed.**

---

## Project positioning

> 真实语义嵌入环境下，同构约束的在线验证成本校准、动态索引鲁棒性与跨维/网络渗流预实验仿真。

This is a **preliminary simulation study**. It is not a production system, not a proof of P=NP, and not a direct prediction about real social or military systems.

---

## Why this matters

AI systems increasingly mediate access to knowledge, public services, and collective decisions. If semantic reuse only works on a narrow, high-confidence slice, we need to measure:

- **who is covered** by the reuse;
- **who is misclassified** by high similarity;
- **who maintains** the index when beliefs drift;
- **who can appeal** when a cheap wrong answer is accepted.

This repository is a testbed for those questions. It is deliberately small, reproducible, and explicit about its limits.

---

## Results at a glance

| Metric | Synthetic baseline | Real AG News + MiniLM |
|---|---:|---:|
| Mean cosine similarity | 0.4296 | **0.0555** |
| Median cosine similarity | 0.2424 | **0.0424** |
| 99th percentile | 0.9716 | **0.3675** |
| $P(s\geq0.85)$ | **35.40%** | **0.0207%** |
| Calibrated threshold | 0.85 (model-derived) | **0.685** |
| Precision at threshold | — | **85.37%** |
| Recall on same-topic pairs (holdout) | — | **0.2815%** (140/49,734) |
| Conditional false accept | — | **14.63%** |
| Base GCC | 8.30% | **2.50%** |
| Interpolated $q_c$ for mean GCC ≥80% (simulated) | **6.71%** | **73.0%** |

> Synthetic similarity statistics are from the V1-multiagent pair sample; synthetic GCC/$q_c$ are from the V3 1,000-agent **true-schema graph** (updated 2026-12-24: all edges require the same latent family plus cosine≥0.85; 69 components, GCC 8.30%, q_c 6.71%). The previous observed-similarity graph gave 8.70% and 4.16% and is kept only as the old definition. The synthetic V3 graph uses 20 Pareto-weighted latent families, **not KMeans**. Real similarity statistics (including 0.0207%) are over all 2,000 texts and 1,999,000 pairs. Real precision/recall are on the 600-text holdout (179,700 pairs; 49,734 same-topic). Real GCC/$q_c$ are over all 2,000 nodes in a 50-trial simulated network. They are not a controlled head-to-head benchmark; see REPORT_REAL.md §3 and §6 for definitions and denominators.

See [REPORT_REAL.md](REPORT_REAL.md) for definitions and caveats.

---

### V2 contamination: 1000-seed implementation diagnostic

The V2 table below in `REPORT_NOISE.md` (seed 20261211) is an **original-Python single-seed archive**. A 1,000-seed comparison (seeds 20261211–20262210) of the original Python script against the browser's analytic-LSH variant (1,200 group-B pairs per seed) is in [round8_v2_naive_discrepancy_1000.md](docs/round8_v2_naive_discrepancy_1000.md):

- Mean differences (browser − original) were small and not nominally significant: timeout −0.108pp (p=.16), false-accept rate −0.019pp (p=.26), candidate rate +0.098pp (p=.23). This is **not** proof of equivalence.
- But analytic LSH reduces seed-to-seed variance: candidate-rate SD 2.107→1.527pp, accept-rate SD 2.093→1.542pp; accept-rate<50% seeds 85/1000→37/1000; median-cost>100,000-step seeds 78/1000→33/1000.
- Median-cost mean 55,037±73,297 vs 43,001±28,157; Welch p=1.25e−6, permutation p<1e−4, bootstrap 95% CI [−17,198, −7,498]; 95th percentile 170,809 vs 40,779.
- Conclusion: an analytic-LSH **variance effect**, not demonstrated mean bias. The two implementations are variants; do **not** mix archived 39.08% and browser 35.08% as if they came from one distribution. Use the original Python script for seed intervals/tails.

---

### Additional real-data findings

- **Dynamic random walk (5% relative noise)**: t=10 joint index invalidation over the initial 2,072 indexed edges **12.64%**; mean cosine between 500 sampled perturbed vectors and their originals **0.9877**.
- **Cross-dimensional linear translation**: at threshold **0.685**, coverage **0.0079%**, conditional conflict **4.35%**; at **0.45**, coverage **0.153%**, conditional conflict **19.92%**.
- **Real percolation simulation**: at threshold 0.685 the graph has **2,107** edges, mean degree **2.11**, and base largest connected component **2.50%**; the interpolated $q_c$ at which mean GCC reaches 80% is **≈73.0%** (about **1,460 / 2,000** simulated translator nodes in a KMeans-20 + random-bridge network).

---

## What this is not

- **Not a proof of P=NP**, nor a claim that “P=NP under isomorphism” has been demonstrated.
- **Not a social theory** or a prediction about real groups/classes.
- **Not a production benchmark**: time is normalized operation steps, not wall-clock.
- **Not a claim that 0.85 is universal**; the real-data section shows the opposite.
- **Not a claim that “translator nodes” are people to manipulate**; it is a network abstraction.
- **Not legal/ethical advice** for deploying AI in schools, militaries, or public services.
- **Not a direct prediction for social or military systems**; no deployment or operational advice is provided.
- **Not a software copyright certificate or registration claim**; see [PATENT_COPYRIGHT_NOTICE.md](PATENT_COPYRIGHT_NOTICE.md).

---

## Limitations

- AG News’ four topic labels are a **coarse proxy** for “same schema”; they are not task-equivalence labels.
- The 96-d / 128-d cross-dimensional setup is a **PCA simulation**, not two real embedding models.
- The real-data percolation setup uses **KMeans 20 clusters + synthetic translator edges**, not a real collaboration network. (The synthetic V3 graph uses 20 Pareto-weighted latent families, not KMeans.)
- This is not a causal experiment and has no production deployment.
- The 0.85 threshold, 6.71% synthetic true-schema q_c, and 73.0% real-data q_c are **conditional on the data and parameters**; do not reuse them as universal constants.
- Raw AG News text is not redistributed; check the dataset license before redistributing it.
- The project is not a proof of P=NP, not a social theory, and not a direct prediction for real groups or military systems.

---

## Repository map

```text
isomorphism_collapse.py             # synthetic V1-multiagent: verification-cost simulation
isomorphism_collapse_noisy.py       # V2: jitter, pseudo-isomorphism, heavy tails
isomorphism_collapse_v3.py          # V3: random walk, index decay, cross-dim, percolation
v3_real_validation.py               # real-data validation: AG News + MiniLM
REPORT*.md                          # full technical reports
PROJECT_CHARTER.md                  # values, evidence standard, red lines, 90-day plan
docs/                               # methods, limitations, literature, roadmap, FAQ
scripts/make_manifest.py            # SHA-256 manifest generator
EVIDENCE_LEDGER.md                  # dates, tags, hashes, publication records
PATENT_COPYRIGHT_NOTICE.md          # copyright and patent risk notice
ETHICAL_USE.md                      # non-binding ethical expectations
HARNESS_REMEDIATION.md              # compliance remediation report
LICENSE / LICENSE-DOCS              # AGPL-3.0-or-later (code) / CC BY 4.0 (docs)
data/                               # derived metrics and small data samples
figures/                            # publication-quality figures
requirements.txt                    # core synthetic dependencies
requirements-real.txt               # real embedding dependencies
```

---

## Quick start

### Synthetic V1-multiagent, V2, V3

```bash
cd isomorphism_collapse
pip install -r requirements.txt

python isomorphism_collapse.py --outdir .
python isomorphism_collapse_noisy.py --outdir .
python isomorphism_collapse_v3.py --outdir .
```

> 上面三条原命令复现的是**旧定义**（V3 同模态余弦图、V1 pair bootstrap、旧 false_reject）。2026-12-24 修订后的可复跑入口如下；旧文件仍保留不动。

### 2026-12-24 corrected variants

```bash
cd isomorphism_collapse
python isomorphism_collapse_v3_trueschema.py --outdir v3_trueschema_repro   # separate dir; do not overwrite old data
python v1_cluster_bootstrap.py      # rewrites data/v1_cluster_bootstrap_summary.json + rounds.csv
python noise_false_reject_recalc.py # writes data/noise_false_reject_recalculated.csv
cd ..
python v1_interface_sim/run_v1_interface_sim_internal_far.py   # writes v1_interface_sim/results_internal_far/
```

### Real-data validation

```bash
pip install -r requirements-real.txt
python v3_real_validation.py
```

The first real-data run downloads AG News and `all-MiniLM-L6-v2` via Hugging Face. If direct access is unavailable:

```bash
# Windows PowerShell
$env:HF_ENDPOINT="https://hf-mirror.com"
python v3_real_validation.py
```

The script caches embeddings under `data/real/` and writes:

- `data/real/real_results.json`
- `figures/fig_real_vs_synthetic.png`
- `figures/fig_real_percolation.png`

---

## Data and model

- **Synthetic**: generated in-code; deterministic seeds; no personal data.
- **Real**: AG News (2,000 texts, 4 topics), encoded with `sentence-transformers/all-MiniLM-L6-v2` (384-d, L2-normalized).
- **Labels**: AG News topic labels are a **coarse proxy** for “same schema”, not a true task-equivalence label.
- **No personal data, no scraped private content, no military data.**

See [data/README.md](data/README.md) for files and licensing notes.

---

## Reproducibility

- Every experiment is seeded.
- `data/real/real_results.json` records the exact metrics.
- All figures are generated from scripts in this repository.
- Negative results are reported, not hidden.
- If a result cannot be reproduced, open an issue with the command, seed, and environment.
- Generate a source/report/figure hash manifest with `python scripts/make_manifest.py` (writes `manifest.json`).

---

## Contributing

We especially welcome:

1. **Another public dataset** with real task labels (not topic proxies).
2. **A second embedding model** (BGE, E5, Chinese models) and threshold-transfer curves.
3. **A real collaboration/teacher/co-authorship network** for percolation.
4. **A real semantic-cache pilot** measuring tokens/GPU-hours, not synthetic steps.
5. **An energy measurement** with CodeCarbon or a power meter.

See [CONTRIBUTING.md](CONTRIBUTING.md) for acceptance criteria and five “good first issues”.

---

## Docs

- [Methods](docs/METHODS.md)
- [Evidence ledger](EVIDENCE_LEDGER.md)
- [Patent/copyright notice](PATENT_COPYRIGHT_NOTICE.md)
- [Ethical use expectations](ETHICAL_USE.md)
- [One-page brief (中文)](docs/ONE_PAGER.md) · [English](docs/ONE_PAGER_EN.md)
- [Limitations](docs/LIMITATIONS.md)
- [Literature map](docs/LITERATURE.md) · [Annotated notes](docs/LITERATURE_NOTES.md)
- [Roadmap](docs/ROADMAP.md)
- [Maintenance handoff](docs/HANDOFF.md)
- [Outreach protocol](docs/OUTREACH.md) · [Email drafts](docs/OUTREACH_EMAILS.md)
- [Pilot options](docs/PILOT_OPTIONS.md) · [Two-week pilot template](docs/PILOT_TEMPLATE.md)
- [AI + peer-led general education pilot](docs/EDU_PILOT_PROPOSAL.md)
- [Education pilot mechanism simulation](REPORT_EDU_SIM.md)
- [FAQ](docs/FAQ.md)
- [Launch post templates](docs/LAUNCH_POST.md)
- [Release notes](RELEASE_NOTES.md)
- [Project charter](PROJECT_CHARTER.md)

---

## Citation

If you use this code or the negative result, cite the repository and the relevant report. `CITATION.cff` records the author and release metadata; keep these consistent with the copyright notice.

---

## License and use

Copyright (C) 2026 谢佳峻. Attribution must be preserved.

- Code: **AGPL-3.0-or-later** (see [LICENSE](LICENSE)).
- Documentation and reports: **CC BY 4.0** (see [LICENSE-DOCS](LICENSE-DOCS)).
- [ETHICAL_USE.md](ETHICAL_USE.md) records the author’s ethical expectations; these are **not additional license conditions**.

> **License history:** the public `v0.3.1` release was published under MIT. The current main branch is AGPL-3.0-or-later for code from the compliance revision onward; prior MIT permissions remain valid and cannot be revoked retroactively. See [EVIDENCE_LEDGER.md](EVIDENCE_LEDGER.md).

> **External links and packaging (2026-12-18):** v0.3.1 is historically MIT; newly added code on current main is AGPL-3.0-or-later and docs are CC BY 4.0. The old MIT grant cannot be revoked. External emails should cite a **commit-pinned** link (e.g. `https://github.com/qwer-123456-156/isomorphism-collapse/blob/0833cec23a58fd831973b5d58cd7ea9d25e0bde7/README.md`) and attach a static one-page PDF/CSV; do not make a rotating localhost.run URL the only link. See [docs/OUTREACH_EMAILS.md](docs/OUTREACH_EMAILS.md).

No software copyright registration number is claimed; see [PATENT_COPYRIGHT_NOTICE.md](PATENT_COPYRIGHT_NOTICE.md).

---

## Contact

Open a GitHub issue with:

- the command you ran,
- the seed,
- the environment (`python --version`, package versions),
- what you expected vs. what happened.

> **The goal is not to defend a thesis. The goal is to make the claim falsifiable, the failure modes visible, and the tool useful to someone else.**
