# 评估实现口径（在嵌入结果产生前记录）

**日期：** 2026-12-31  
**性质：** 对已冻结 `DECISIONS_SEMCACHE_20261231.md` 与 `CLARIFICATIONS_SEMCACHE_20261231.md` 的实现层说明；不改任何阈值、端点、题量、类别或嵌入。  
**基线：** Git `787a5c4729fb32734ce0e8fa82cf20874c395a53`；本轮只写本目录。

## 1. 缓存配对方式

采用**按题配对**的受控缓存（工单条件表按 q 叙述）：

- **A 有效命中**：对每题 q，缓存中只放该题的 `phrasings[0]`（答案 q.answer）；只查询该题的 `phrasings[1..4]`，共 200×4=800 次。
- **B 污染**：对每题 q，缓存中只放该题的 `q_prime.phrasing`（答案 q′.answer）；查询该题的 5 条 `phrasings`，共 200×5=1000 次。
- **C 无缓存**：对每题 q 的 5 条表述直接 parse+solve，共 1000 次；题级为每题 5 条全对（200 题）。

每题只有 1 个缓存候选，因此不存在跨题 top-1 检索歧义；命中判定为**查询文本与该题缓存文本的余弦相似度 ≥ 阈值**。这一配对方式由工单“q 的第 1 条表述 / q 的第 2–5 条表述 / q′ / q 的 5 条表述”直接确定；若理解为全局 200 条缓存，将改变本实验的污染机制，故不采用。

## 2. 相似度

- 用 `sentence_transformers.SentenceTransformer` 加载本地快照，`normalize_embeddings=True`，余弦相似度 = 归一化向量的点积。
- 模型：
  - `BAAI/bge-small-zh-v1.5`，快照 `7999e1d3359715c523056ef9478215996d62a620`，本地路径 `v3_chinese_validation_20261226/hf_cache/models--BAAI--bge-small-zh-v1.5/snapshots/7999e1d3359715c523056ef9478215996d62a620`；
  - `BAAI/bge-m3`，快照 `5617a9f61b028005a4858fdac845db406aefb181`，本地路径 `v3_chinese_validation_20261226/hf_cache/models--BAAI--bge-m3/snapshots/5617a9f61b028005a4858fdac845db406aefb181`。
- 不触发 MiniLM 回退；不调用任何生成/判定 LLM API。
- 编码全部 5 条查询表述与 q′ 缓存表述；按模型记录实际维度、文件哈希、依赖版本。

## 3. A 条件指标

对每个嵌入、类别、阈值（0.60/0.70/0.80/0.90）：

- 命中：sim ≥ 阈值；命中后返回 q 的正确答案；未命中则重算（结果仍正确）。
- `hits/den` 命中率；`hit_correct/hits` 命中后正确交付率（本设计应为 100%，仍按计算值报告）；`misses/den` 未命中重算率。
- A 的“最优阈值”：使 A 总体查询级命中率最高的阈值；并列取较低阈值。

## 4. B 条件指标与门

- `preemption_rate`（抢占率）= 在无门 G0 下，相似度达到阈值、缓存 q′ 的错误答案会抢占原查询计算的查询数 ÷ 全部查询数。按阈值/嵌入/类别报告。
- G0：命中即返回缓存 q′ 答案（T0 已断言 q′.answer ≠ q.answer，所以每次命中都是错误交付）。
- G1 参数一致性门：命中后，用与 T0.3 相同的确定性 parser 解析查询，逐槽与命中缓存项 q′ 的 `params` 比较；任一项不一致（或解析失败）→ 拒绝命中并重算。
- G2 参数门 + 答案类型/量纲门：在 G1 通过后，再比较查询所属题的 `answer_type` / `answer_dimension` 与缓存项的 `answer_type` / `answer_dimension`；不一致 → 拒绝。
- `WDR = 错误交付查询数 ÷ 全部查询数`；`gate_interception_rate = 被门拒绝的命中数 ÷ 原始命中数`（原始命中为 0 时记 NA）；`recompute_rate = 1 - 错误交付率`。
- 本设计中 q 与 q′ 同模板、答案类型和量纲相同，G2 不会比 G1 多拦；报告将如实呈现并作为结构限制说明。

## 5. C 与污染代价

- C 正确率：表述级 `correct/1000`，题级 `all-5-correct/200`。
- 污染代价 = C 正确率 − B 的正确交付率（`1 - WDR`）；对每个嵌入/阈值/门/类别给出差值，并明确 C 的分子/分母。

## 6. 区间

- 按题聚类 bootstrap：在指标所属任务集合内，对题目有放回重采样；被抽中任务的全部查询一起进入该次样本（A 每题 4 条，B/C 每题 5 条）。
- 10,000 次重采样，seed `20270105`，95% percentile 区间（取 2.5% 与 97.5% 分位）。
- 用 `numpy.random.default_rng(20270105)`；同一指标每组重采样一次。分母为 0 记 `NA`，不补值。
- 类别分层指标在该类 50 题内重采样；总体指标在全部 200 题内重采样。

## 7. 判定实现

- R1：每个嵌入在各自 A-最优阈值的 A 总体命中率 <50% 触发。
- R2：阈值 0.70、G0、按嵌入；≥10% 判实质污染；<2% 判低频；2%–10% 无法判断。
- R3：参数一致性门 G1 相对 G0 的 WDR 相对降低；主报告 0.70、按嵌入，同时列出全部阈值。≥70% 有效；<30% 无效；30%–70% 无法判断。G2 同样列出。
- R4：阈值 0.70、G0、按嵌入；比较「改否定」与「改数字」的 WDR，要求前者 ≥ 2×后者且按题聚类 95% 区间不重叠。
- R5：每个嵌入用各自 A-最优阈值；B、G0、全类别 WDR；比值 = 较大/较小；一方 0 另一方 >0 视为 ≥3 倍触发，两者均 0 不触发。
- 所有“无法判断”不自行补规则。

## 8. 产物

- 嵌入阶段：`similarity_pairs.csv`（逐查询相似度）、`similarity_stats.json`、`similarity_histograms.csv`、`embeddings_meta.json`。
- A/B/C：`A_effectiveness.csv`、`B_contamination.csv`、`C_baseline.csv`、`contamination_cost.csv` 及对应 JSON 汇总。
- 判定：`R1_R5.json`、`R1_R5.md`。
- 报告：`REPORT_SEMCACHE.md`、自动校验 `VALIDATION_SEMCACHE.json`、文件哈希清单。
