# 预注册 · 同一多语言嵌入模型跨两数据对照（V3 事后控制）

**日期：** 2026-12-26  
**性质：** 在看到前面结果后（AG+MiniLM、TNEWS+BGE、AG+BGE 21/21、TNEWS+MiniLM 0/21）设计的**事后对照**，不是独立确认性验证。目的：用一个同时支持中英文的同一嵌入模型，分别跑 AG News 与 TNEWS，减少“语言不匹配模型”这个障碍，观察原有模式跟数据/语言走还是跟嵌入模型走。

## 模型

- **sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2**，384维，12层；license Apache-2.0。
- HF commit `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`（本地 snapshot），`model.safetensors` 470,641,600 bytes，sha256 前缀 `eaa086f0ffee582a`（完整值写进 manifest）。
- 用 `SentenceTransformer(..., device='cpu')` 默认模块和默认 pooling；`encode(texts, normalize_embeddings=True, convert_to_numpy=True, batch_size=64)`。**不加任何 query/passage instruction、不改池化。**
- 只有这一个多语言模型；不是“所有 multilingual 模型”的代表。

## 数据（沿用已冻结的两套）

1. **AG News 2000**：`isomorphism_collapse/data/real/agnews_2000.csv` 原文；`World/Sports/Business/Sci/Tech`；不用新抽样；类别不均衡（477/338/408/777）。同原 V3。
2. **TNEWS 2000**：`v3_chinese_validation_20261226/data/tnews_zh_2000.csv`；四类各500；该文件已经按之前预注册清洗抽样。这里直接用，不改样本。

## 分割、阈值、指标

- 两数据各自 21 seeds（0–19,42）；`train_test_split(np.arange(2000),test_size=.30,stratify=labels,random_state=seed)`（与原 V3 同）。
- **阈值规则完全同 V3：** `calibrate_threshold(s_tr,y_tr,target_precision=0.80,min_hits=50)`；阈值网格 `np.linspace(0.05,0.90,171)`；取第一个满足；`evaluate_at`。**任何 seed 找不到阈值不补、不换、不调，只记为未校准**。
- 主要指标：每数据可校准 seed 数、threshold、留出 precision、同主题 recall（TP/(TP+FN)）、条件误收 FP/(TP+FP)、accepted 数；阈值、precision、recall 的均值/范围。
- 主题：四主题同主题 recall 均值、每 seed 最差主题的次数（**明确检验原“Sci/Tech 唯一最差”在 AG+M 中是否再次出现**；对 TNEWS+M 报最差主题分布）。
- 长度辅助：全样本 pair 均值长度 quartile（AG用 word_count；TNEWS用 char_count，单位不同不能直接跨语种比较）；各主题内长度 recall + 以全局同主题 pair 长度分布权重做的 direct standardization（与之前同）；可再报 cross FAR 的 quartile 图（辅助）。**不做显著性检验、不做因果声称。**
- 参考比较：与前面 Grid 的三有效格并排；不用“共同 seed 交集”门槛（这里只有两格，若都能校准另报交集描述）。若任一数据未校准，也如实说不能比较。
- 不更改数据/模型/阈值，不事后挑 seed；只做上述描述。
- 不重跑审计预算模拟（本轮只回答数据/语言与嵌入的混淆）。

## 报告要回答

1. 用同一多语言模型，AG 的 Sci/Tech 唯一最差是否仍出现（次数/均值）？TNEWS 最差主题是什么？
2. 低同主题 recall 与阈值不稳是否仍见于两数据？是否出现新的校准失败？
3. 与前两套单语配置相比，结果更像“数据/语言决定”，还是“嵌入模型决定”，还是无法分？

## 预注册哈希

写入后记录到 `preregistration_multilingual_sha256.txt`；之后才编码/计算。
