# 预注册 · 强多语言候选固定清单（E5-small、BGE-M3）

**日期：** 2026-12-26  
**性质：** 在看到 paraphrase-multilingual-MiniLM 在 TNEWS 0/21 校准后，按上一轮明确列出的两个候选继续。是事后探索性对照；**两个候选都跑、两个数据都用、无论结果成败全报**，不在看到结果后追加模型或挑成功的报。不是独立验证，不做因果/显著性。

## 固定候选（不再换）

1. **`intfloat/multilingual-e5-small`**，MIT，HF sha `614241f622f53c4eeff9890bdc4f31cfecc418b3`（镜像 API 报告）。
   - 官方模型卡要求：**每个输入文本以 `query: ` 前缀开始**（即使非英语）；对称任务（语义相似度）用 `query: `，无需 passage 前缀。因此本次对 AG News 与 TNEWS 的每条文本都输入 `"query: " + text`。这是官方针对非 retrieval 的用法，不改其它。
   - `SentenceTransformer(..., device='cpu')`, default pooling/normalize；`encode(..., normalize_embeddings=True, convert_to_numpy=True, batch_size=64)`。
2. **`BAAI/bge-m3`**，MIT，HF sha `5617a9f61b028005a4858fdac845db406aefb181`。
   - 模型卡无 query/passage 前缀要求；**原文字符串直接 encode，不添加前缀**。默认 dense embedding / pooling / normalize。
   - 权重 2.27GB (pytorch_model.bin)；CPU 可跑但不保证速度；提交实际结果。

下载都到本地缓存（`v3_chinese_validation_20261226/hf_cache`），记录的 commit 与下载文件 sha256 写入 `data_manifest_multilingual_candidates_20261226.json`。不修改原仓库。

## 数据、分割、阈值（与之前完全一样）

- **AG News 2000**：`isomorphism_collapse/data/real/agnews_2000.csv`；四主题不均衡（477/338/408/777），不重抽。
- **TNEWS 2000**：`v3_chinese_validation_20261226/data/tnews_zh_2000.csv`；四类各500，已去重，样本种子20261226，不重抽。
- 每模型×每数据：21 seeds（0–19,42）；`train_test_split(np.arange(2000), test_size=.30, stratify=labels, random_state=seed)`。
- 阈值：完全同 V3 `calibrate_threshold(s_tr,y_tr,target_precision=0.80,min_hits=50)`，`np.linspace(0.05,0.90,171)` 取第一个；`evaluate_at`。**不能校准就记失败；不调阈值、不换seed、不补。**
- 主指标：可校准 seeds 数；threshold/precision/同主题 recall/条件误收/accepted 的均值与范围；precision<80 的 seed 数。
- 主题：四主题 recall 均值、每 seed 最差主题次数。
- 长度辅助：整体 quartile recall 与 cross FAR，同主题内长度直接标准化（AG用 word_count，TNEWS用 char_count，不可直接跨语言比绝对长度；只作为模式）。此轮不必跑审计预算。
- 汇总所有结果：**每一模型的两数据**，即便只有一数据校准也报其失败诊断（满足 TP≥50 的最高训练 precision 范围）。
- 若某候选两数据都校准：再做同模型跨数据对照（主题、recall等）并写入报告。若只有一数据校准：如实说没完成，不把失败当数据效应。
- 模型选择有限、不是随机抽样；“支持某语言”与“适合主题区分”仍不同；不将差异一般化为“模型族”。

## 预注册哈希

写入后记录到 `preregistration_multilingual_candidates_sha256.txt`；然后才下载/编码。
