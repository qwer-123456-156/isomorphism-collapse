# 预注册 · V3 的 2×2 事后拆因对照（数据×嵌入模型）

**日期：** 2026-12-26  
**性质：** **事后（post hoc）控制**。已看到两个格子：AG News+MiniLM（原 V3，21 seeds）、TNEWS+BGE-small-zh（中文第二外部验证，17/21可校准）。现在补齐两个缺失格子：**AG News+BGE-small-zh** 和 **TNEWS+MiniLM**。不是独立预注册验证，不用于“预先证实”；目的是看结果模式跟数据走还是跟模型走，仍只作描述。

## 四格

| 数据 | 嵌入 | 状态 |
|---|---|---|
| AG News 2000（英文；原V3，4类不均衡） | sentence-transformers/all-MiniLM-L6-v2（384维，英文模型） | 已有；不重编码（用原 `embeddings_384.npy`，labels同原 CSV） |
| AG News 2000 | BAAI/bge-small-zh-v1.5（512维，中文模型，快照 7999e1d3…） | **本轮新编码** |
| TNEWS 2000（中文；四类各500；去重后，样本 seed 20261226） | BGE-small-zh（512维） | 已有（中文验证，17/21校准） |
| TNEWS 2000 | MiniLM-L6-v2（384维） | **本轮新编码** |

- **AG 数据原样：** `isomorphism_collapse/data/real/agnews_2000.csv`（text、label_name）；classes World/Sports/Business/Sci/Tech；不重抽样；原来的 `embeddings_384.npy` 用。
- **TNEWS 数据原样：** `v3_chinese_validation_20261226/data/tnews_zh_2000.csv`（2,000条，四类各500，去重抽样已冻结）。
- **模型版本：** MiniLM snapshot `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`（safetensors sha 前16位 `53aa51172d142c89`）；BGE snapshot `7999e1d3359715c523056ef9478215996d62a620`（`354763b9b1357bc9`）。二者都只做 `SentenceTransformer` 默认 encode，`normalize_embeddings=True`，CPU，`batch_size=64`，不加提示词。MiniLM 下载镜像和缓存都在本地 `hf_cache`。
- **模型/语种限制（预先写明）：** BGE-small-zh 是中文模型用于英文 AG News；MiniLM 是英文模型用于中文 TNEWS。它们都可能是跨语言弱配；因此 2×2 的“模型效应”不是纯模型能力，包含语种适配。但这是最直接的现有控制。没有新标注、没有新抽样、没有第二数据源。

## 同一流程

- 每格均用 21 seeds = 0–19,42；`train_test_split(np.arange(2000), test_size=0.30, stratify=labels, random_state=seed)`；训练/留出。
- **阈值规则完全同 V3：** `calibrate_threshold(s_tr,y_tr,target_precision=0.80,min_hits=50)`，在 `np.linspace(0.05,0.90,171)` 内取第一个训练 precision≥0.80 且 TP≥50 的阈值；留出评估。**找不到不补、不调阈值、不换 seed，只记录为未校准。**
- 主报告格：每格可校准 seed 数、阈值/精度/同主题召回/条件误收/接受数的 mean/min/max；再报**四格都可校准的共同 seed 交集**上的同指标对比（避免不同 seed 集合造成比较偏差）。
- 主题：四格分别报四类同主题召回均值、**minimum topic count**（每个 seed 的最差主题）。
- 长度辅助：四格分别报未分主题的 4 个长度 quartile recall 与 topic-standardised 主题均值（与之前相同的全局同主题长度权重）。若时间允许，也报简单的跨主题 FAR 与复核预算同前，但**不以此本次作判断**。
- 不做 p 值/因果；不作“哪一格显著优于另一格”的显著性宣称；样本重叠、同一数据两模型共享 splits、同一文本在两个模型 reused，不是独立。

## 本轮要回答的问题（描述性）

1. Sci/Tech“唯一最差”是随数据还是随嵌入变？（看四格 worst-topic counts/mean topic recalls）
2. 低同主题召回/高precision目标 是否四格都在？还是主要是模型或数据的事？
3. 长度梯度、复核预算信号在四格的方向是否一致？（只作辅助）
4. 哪一格的阈值不可校准？说明阈值规则对数据×模型组合的敏感性（更强外部效度证据）。

## 预注册哈希

写入后记录 SHA-256 到 `preregistration_2x2_sha256.txt`。之后才运行新两格编码。
