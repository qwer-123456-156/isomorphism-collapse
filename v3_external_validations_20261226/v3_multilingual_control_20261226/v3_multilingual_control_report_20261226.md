# V3 多语言嵌入对照（post-hoc）· 2026-12-26

**预注册：** `preregistration_multilingual_control_20261226.md`，SHA-256 `f5412c87315af04bf60507b13488dcb912045780998880a10363febb54432491`（11:00:55，运行前）。  
**模型：** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`（384维，Apache-2.0，commit `e8f8c211…`）。同一个模型分别编码 **AG News 2000** 与 **TNEWS 2000**；其余流程同原 V3。  
**性质：** 看到 2×2 失败后的事后对照；不是独立确认性验证，不做显著性/因果。

## 结论先写

**“支持中英文的多语言嵌入”也不保证能把 TNEWS 的同主题区分开。**

- **AG News + multilingual：21/21 可校准**；同主题召回均值 **0.391%**、precision 均值 **78.93%**；**Sci/Tech 最差 19/21**（另2个 seed 是 Sports）。这和原 MiniLM 几乎一个样（原 SciTech 21/21，recall .410%）。
- **TNEWS + multilingual：0/21 可校准**；满足 TP≥50 的最高训练 precision 仅 **62.86%–70.85%**（均值66.43%），离80%很远。无法进入主指标，也无法与 AG 做同模型跨数据对照。
- 因此：**同一多语言模型“两数据都跑通”的目标没实现；结果只是一次失败的对照尝试。** 不能拿“multilingual”三字当适配保证。

## 六格总表（含之前的结果）

| 数据 | MiniLM-L6-v2（英，384d） | bge-small-zh-v1.5（中，512d） | paraphrase-multilingual-MiniLM-L12-v2（384d） |
|---|---|---|---|
| **AG News 2000** | 21/21校准；recall **0.410%**；worst Sci/Tech **21** | 21/21；recall **0.333%**；worst Sci/Tech 11、Sports 10 | 21/21；recall **0.391%**；worst Sci/Tech **19**、Sports 2 |
| **TNEWS 2000** | **0/21**（最高训练precision≈39–43%） | 17/21；recall **0.345%**；worst Business 10、Sci/Tech 7 | **0/21**（最高训练precision62.86–70.85%） |

- 校准规则对每个 model×data 都一样（训练 precision≥80%、TP≥50，网格取第一个；找不到不补）。
- **目前唯一能在 TNEWS 上稳定的嵌入仍是 BGE-small-zh**；因此 TNEWS 的主题结论与这个模型高度绑定。
- 阈值不跨模型比较：不同嵌入的 cosine 尺度和几何不同。

## 这次多语言对照的细节（AG）

- 21/21校准；阈值 **0.565–0.695**（均值0.6298，中位0.635）。
- 留出 precision **70.60–86.46%**（均值78.93%）；**12/21 <80%**。
- 同主题 recall **0.241–0.565%**（均值0.391%，中位0.396%）；条件误收均值21.07%。
- 主题均值：World 0.679%，Sports 0.394%，Business 0.668%，**Sci/Tech 0.206%**；最差次数 Sci/Tech 19、Sports 2。
- 长度标准化后主题：World 0.674，Sports 0.394，Business 0.675，Sci/Tech 0.208（%），几乎不变；长度仍呈 Q1 0.213→Q4 0.520%（主题混合），cross FAR Q1 0.016%→Q4 0.089%。与之前 AG 两嵌入同方向。
- 失败 TNEWS 的21个seed最高训练precision均<80%，范围62.86–70.85%；逐seed诊断在 `summary_multilingual_20261226.json` 的 `cells.TNEWS.failed`。

## 这能说明什么（谨慎地）

1. **对 AG，Sci/Tech 最差不是 MiniLM 独有。** 另一个 paraphrase 系的多语言模型也呈现 Sci/Tech 为 19/21 最差。这提高了“AG News 中 SciTech 常是最难被同主题召回的一类”在某个模型族里的重复性，但并非普适：BGE-zh（中文模型）在 AG 上已把它变成 Sci/Tech 与 Sports 接近平手。不同模型族的归纳偏置会改变主题排序。
2. **“多语言模型能跨语言”≠“该嵌入保留主题可区分性”。** paraphrase 多语言模型在 TNEWS 上的最大训练 precision只有约2/3；它更擅长释义相似，不代表主题分类可用。**嵌入的“任务适配”和“语言覆盖”是两件事。** 这是本次最有价值的方法学发现。
3. **数据 vs 模型仍未拆清。** 3个模型里只有 BGE-zh 通过 TNEWS 阈值；没有“同一模型在两数据都校准”的组合。可能的解释（语言适配、训练目标、训练数据、维度/阈值尺度）无法单靠现有6格分离。
4. **我们不再马上换更多模型直到成功。** 那会变成挑模型。若继续，应该预注册候选（如 multilingual-E5-small / BGE-M3），并报告所有尝试失败与成功，而不能只报跑通的那个。

## 局限

- 事后；同一数据反复用，seeds 重叠；无 p 值/置信区间；没有新标注/人类评价。
- 模型不是随机抽样的（一个模型一个点），不能把差异泛化为“模型类型”一般效应。
- TNEWS 的许可未明——原文仍只在本地，不重新分发。
- 本轮没跑预算模拟，不扩大之前结果。
- 我们没有尝试 “multilingual-E5-small” 或 “BGE-M3”；这两个是下一步候选，不是当前结果。

## 文件/复算

- `run_multilingual_control.py`（先验预注册SHA；exit0）。
- `results/summary_multilingual_20261226.json`：AG与TNEWS各自指标、失败诊断、长度、哈希。
- `results/seed_metrics_2cells_multilingual_20261226.csv`、`topic_recall_by_seed_2cells_multilingual_20261226.csv`、`length_by_seed_2cells_multilingual_20261226.csv`。
- `data_manifest_multilingual_20261226.json`：模型 commit/权重SHA、两个嵌入文件 SHA。
- 新嵌入：`data/ag_2000_paraphrase_multilingual.npy`、`data/tnews_2000_paraphrase_multilingual.npy`（本地）。
