# 预注册 · V3 第二个外部验证：中文 TNEWS + bge-small-zh-v1.5

**冻结时间：** 2026-12-26（写入此文件时尚未对 TNEWS 抽样的 2,000 条文本运行任何 embedding/score）。  
**性质：** **同时更换语料与嵌入模型**的联合外部复验。若结果与 AG News 不同，不能把差异单独归因于语料或模型；要分离需再加 2×2 控制（本文件不做）。它不是因果、不是公平性评测、不是人类复核。

## 数据（TNEWS，CLUE 公开基准）

- 来源：CLUE 官方公开包 `https://storage.googleapis.com/cluebenchmark/tasks/tnews_public.zip`（2021-07-25 版，含 `train.json`、`dev.json`、`test.json`、`labels.json`、`README.txt`；下载到本地 `data/tnews_public.zip`，SHA-256 见 `data_manifest_20261226.json`）。
- **许可口径：** CLUE/TNEWS 是公开研究基准；TFDS 标注许可为“未知/无已知许可”（https://www.tensorflow.org/datasets/community_catalog/huggingface/clue ），包内 README 未给许可证。**只在本地做研究分析；报告只发布聚合指标与哈希；不重新分发原文。**
- 标签：TNEWS `label_desc`。选四类，对齐 AG News 的四个 topic：
  - World ↔ `news_world`（label 113）
  - Sports ↔ `news_sports`（label 103）
  - Business ↔ `news_finance`（label 104）
  - Sci/Tech ↔ `news_tech`（label 109）
- **防泄漏清洗（在看 embedding/score 前定）：** 只在 `train.json`（53,360行）里，将 `sentence` 的空白规范化并 `strip()`；**删除在全部 15 类中出现次数 >1 的所有规范化句子**（这是因为我们查过：重复 2,097 组，其中 548 组还跨类冲突；不复用重复/冲突句）。剩余四类数量分别约 tech 5185、finance 4778、world 4060、sports 3629（均 >500）。
- **确定性抽样：** 对每个目标类别，取按原行序排列的去重候选，用 Python `random.Random(20261226).sample(candidates, 500)` 抽 500 条；四类合计 **2,000 条文本**。保留每条原文的原始 `label_desc`，按 World、Sports、Business、Sci/Tech 的类别顺序存标签 0–3。写入本地 `data/tnews_zh_2000.csv`（含 sentence、label_name、label、source_row；只在本地）。采样/清洗代码随报告提交。
- **文本长度描述：** 以 `len(sentence)` 的字符数（中文一个字算1）作为长度；长度四分位边界在 2,000 条抽样文本的全部 1,999,000 无序对的均值长度上计算（与 AG 分析同一做法）。**预注册：** 另报逐主题内长度层（不设通过阈值）。

## 第二嵌入模型

- **BAAI/bge-small-zh-v1.5**，通过 `sentence-transformers` 3.3.1 加载；`SentenceTransformer('BAAI/bge-small-zh-v1.5', cache_folder=...)`，CPU，`encode(..., normalize_embeddings=True, convert_to_numpy=True)`。
- 本地镜像快照 commit：`7999e1d3359715c523056ef9478215996d62a620`；`model.safetensors` sha256 前16位 `354763b9b1357bc9`。许可 MIT（HF model card）。
- 512 维；模型自带的 pooling/normalize 照用；不改池化、不改提示词、不加 query instruction（V3 是 symmetric pair similarity）。

## 分割/校准/主指标（与 V3 原流程同）

- 21 个 seeds：0–19、42；`train_test_split(np.arange(2000), test_size=0.30, stratify=labels, random_state=seed)`；训练 1,400/留出 600。
- 对每个 seed：`evaluate_at` 的输入特征 = `cosine(E_i,E_j)`（归一化后的内积），标签 `y = (label_i==label_j)`。
- 阈值：**完全沿用** `v3_real_validation.calibrate_threshold(s_tr,y_tr,target_precision=0.80,min_hits=50)`：在 `np.linspace(0.05,0.90,171)` 内，**第一个**训练集 precision≥0.80 且 TP≥50 的阈值；留出集只评估。**若某 seed 找不到阈值，记录“不可校准”，不改阈值规则、不补替代；** 报失败数及其影响。
- **主要描述指标（不设事后 pass/fail 门槛）：** per seed 的 threshold、接受数、TP/FP/FN/TN、precision、同主题召回 `recall_coverage=TP/(TP+FN)`、条件误收 `FP/(TP+FP)`。报告 21 次的范围、均值、中位，以及精度<80 的 seed 数。**对照 AG News 的旧值：阈值0.58–0.73、精度72.25–85.37%、同主题召回0.205–0.581%。** 新数据/新模型只做描述对照，不作“原规律必然成立”的断言。
- **辅助分析（预注册）：**
  1. 四主题同主题召回均值、最差主题及出现次数。
  2. 长度：主题内长度四分位 recall + 全量同主题对长度权重的直接标准化均值（同 AG 的做法）。
  3. 复核预算模拟：只在 accepted pairs 上按 cosine 最低优先，B∈{5,10,20,30,50}%，类型=六个真实跨主题标签对；随机期望 D_t=B；报总体 audit recall、per-type D_t、事件/唯一 pair 数。**描述性，不做显著性检验。**
- **不做：** 不再调阈值/模型/提示词；不改抽样；不在看结果后选择子集；不把 AG News 或 TNEWS 的 topic 当人的公平性标签。
- 另记录数据与模型的 SHA-256、运行时间、`sentence-transformers`/torch 版本。

## 结果报告顺序

1. 先写数据/模型/版本/清洗、可复算 hash。
2. 原 V3 同流程的 21 seed 表+与原 AG 旧范围并列；没有通过“复现”事先设的硬性标准，如实说方向是否同/不同。
3. 主题、长度、复核预算辅助结果。
4. 局限：联合变更（数据+模型不可拆）、单模型/单数据、TNEWS 许可不明、标签是新闻主题代理、无人类复核、噪音/重复已按上述剔除等。

## 预注册哈希

写入后由 SHA-256 记入 `preregistration_chinese_sha256.txt`。
