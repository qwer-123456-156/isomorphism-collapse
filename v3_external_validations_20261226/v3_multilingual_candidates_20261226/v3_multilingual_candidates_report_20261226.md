# 多语言强候选对照（E5-small、BGE-M3）及五嵌入综合 · 2026-12-26

**预注册：** `preregistration_multilingual_candidates_20261226.md`，SHA-256 `ab07a1f9e97e4bbfba902c647182131bc1a44c12fe6e388f59915ee388acdce2`。固定两候选，两个都报（含失败）。  
**性质：** 之前结果后的探索性对照；不是独立验证；不报显著性（样本重叠）。

## 结论：数据差异 vs 嵌入差异，现在能说更清楚

1. **“极小同主题召回 / 阈值换种子不稳”在五个嵌入各自的可校准格子上仍然出现**（所有可校准格子的 recall 0.032%–0.514%）。这不是原 MiniLM 的偶然。
2. **AG News 的 Sci/Tech 低召回不是单一嵌入的偶然，但也不是“唯一最差21/21”那么铁。**
   - **5个嵌入**（MiniLM、BGE-zh、multilingual paraphrase-MiniLM、E5-small、BGE-M3）在 AG 上 **21/21 全部能校准**；**Sci/Tech 的均值在5个嵌入里都最低**。
   - 把每个 seed 的“最差主题”合起来：105个 seed×模型里，**Sci/Tech 82次、Sports 23次**。所以“SciTech 在 AG 常常最难”是跨嵌入重复的现象。
   - 但早先 MiniLM 的 21/21 独占不是稳定形态：BGE-zh 时 Sci/Tech 11、Sports 10（几乎并排）；E5 15/6；BGE-M3 16/5；paraphrase 19/2。**“每次唯一”不成立，“均值最低”成立。**
3. **换到中文 TNEWS 后，格局变化。** 五个模型里只有3个能在 TNEWS 校准（n=17/15/10）；能算的42个 seed×模型中，最差主题是 **Business 22、Sci/Tech 16、World3、Sports1**。Business 比 SciTech 更常垫底，虽然 SciTech 仍低。**“SciTech 总是最差”不是跨语料规律；TNEWS 的低召回更集中在财经/科技，且更常是 Business。**
4. **同一模型跨数据**也支持这一点：E5-small 同一批15个共同可校准 seeds 上，AG 最差 Sci/Tech 12/15；TNEWS 最差 Business 7、Sci/Tech 8。BGE-M3 共同10个 seeds，AG 最差 SciTech7/Sports3；TNEWS 则 Business5、World3、Sports1、SciTech1。**同模型、换数据，结果就不同** → 不能把 SciTech 模式说成模型的普遍癖好。
5. **能否校准取决于数据与模型适配。** TNEWS 上五个模型可校准数：MiniLM 0、paraphrase-multilingual 0、BGE-M3 10、E5-small 15、BGE-zh 17。语种支持不是充分条件；“多语言”模型也可能在主题区分上失败（如 paraphrase 多语言），而 E5/BGE-M3 能部分成功。

## 五嵌入 × 两数据总表

> 每一行是在该模型×数据上**可校准 seeds** 的均值；失败/不可校准按原规则保留。recall 均为同主题。

|模型|AG 可校准|AG recall|AG worst topic 次数|TNEWS 可校准|TNEWS recall|TNEWS worst topic 次数|
|---|---:|---:|---|---:|---:|---|
|MiniLM-L6-v2（英）|21/21|0.410%|SciTech 21|0/21|—|—|
|BGE-small-zh（中）|21/21|0.333%|SciTech 11、Sports 10|17/21|0.345%|Business 10、SciTech 7|
|paraphrase-multilingual-MiniLM（多语言）|21/21|0.391%|SciTech 19、Sports 2|0/21|—|—|
|**E5-small（多语言）**|**21/21**|**0.514%**|SciTech 15、Sports 6|**15/21**|**0.295%**|Business 7、SciTech 8|
|**BGE-M3（多语言）**|**21/21**|**0.360%**|SciTech 16、Sports 5|**10/21**|**0.032%**|Business 5、World 3、Sports 1、SciTech 1|

- AG：5/5 模型都能校准（21/21）；TNEWS：仅3/5，且还有6/4/11个 seed 失败。
- 以同样的原阈值规则，在 TNEWS 上校准失败的最常见情形是训练 precision 到不了80%（见各 summary 的 `failed` 诊断）。

## 新候选细节

### E5-small（first fixed candidate）
- 384维，MIT，commit `614241f6…`，按官方说明两侧都加 **`query: `** 前缀（对称任务）；threshold 都在0.885–0.900（接近网格上限0.90）。
- AG：21/21；阈值均值0.8917（0.885–0.900）；precision均值80.21%（75.21–88.66）；recall均值0.514%（0.370–0.609）；13/21 precision<80；接受均值320。
- TNEWS：15/21（失败 seed 2,3,5,12,14,18）；阈值0.890–0.900；precision均值76.97%（67.55–82.31）；recall均值0.295%（0.159–0.515）；10/15 precision<80；接受均值174。
- **限**：E5 的阈值在 AG 有1/21、TNEWS 有 **7/15** 正好取到网格最大0.90；`calibrate_threshold` 原网格 `np.linspace(0.05,0.90,171)` 在此可能截断。预注册不允许改网格，故 **E5在TNEWS的部分数值受网格上限影响，不能把“只能到此”当模型极限**。
- 共同可校准 seeds：**15个**（0,1,4,6,7,8,9,10,11,13,15,16,17,19,42）。同 seeds 比较：
  - AG：precision80.89%，recall0.498%，worst SciTech12/Sports3；
  - TNEWS：precision76.97%，recall0.295%，worst Business7/SciTech8。

### BGE-M3（second fixed candidate）
- 1024维，MIT，commit `5617a9f6…`，无前缀；阈值0.71–0.765（AG），0.625–0.705（TNEWS），不靠网格边缘。
- AG：21/21；precision均值79.09%（72.01–87.37）；recall均值0.360%（0.284–0.471）；14/21 precision<80；接受均值228。
- TNEWS：仅 **10/21**；precision均值76.82%（62.32–100%）；**recall均值0.032%**（0.013–0.096%）；接受均值仅 **19.6对**；6/10 precision<80。接受太少、主题 worst 次数（World3/Business5/Sports1/SciTech1）很不稳，只能描述不能说结论。
- 共同可校准 seeds：**10个**（0,5,7,8,10,11,15,17,18,19）。同 seeds：
  - AG precision79.52%，recall0.347%，worst SciTech7/Sports3；
  - TNEWS precision76.82%，recall0.032%，worst Business5/World3/Sports1/SciTech1。

## 对上一轮说法的校正（重要）

上一轮我写“换 BGE-zh 后 Sci/Tech 唯一最差消失”，这句容易听成“SciTech 不是难类”。更准确的现状是：

- **按均值，SciTech 在 AG 的5个嵌入下都最低**；这次E5/BGE-M3又各是SciTech均值最低。
- **“每个种子都只有它最差”** 不稳：BGE-zh 是11/21（Sports10）、E5 15/21、BGE-M3 16/21、paraphrase 19/21、MiniLM 21/21。
- **TNEWS下**低的是 Business/SciTech 且 Business 更常垫底（合并 worst counts 22 vs16）。所以准确说法是 **“AG News 上 SciTech 常常是最低召回类；这不是普适，且唯一性依嵌入而变”**，不是“模型决定”也不是“SciTech铁板钉钉”。

## 长度/其他辅助（简要）

- E5 AG 的 quartile recall：Q1 0.273→Q2 .507→Q3 .733→Q4 .604%；TNEWS Q1 .118→.169→.323→.604% 逐档升。cross FAR：AG .021→.091% 升；TNEWS .024→.039% 略升。
- BGE-M3 AG Q1 .176→Q4 .482%（Q3 .483≈Q4，非严格单调）；TNEWS 差别极小（.027→.038%，n=10，接受极少）。
- 仍是相关，非因果；本轮未再跑审计预算模拟。
- 此次目标只是补齐固定候选，不再加模型；E5/BGE-M3都来自公开sentence-transformers，不是随机抽样的嵌入代表。

## 过程/限制

- 预注册哈希先验通过。BGE-M3 首次加载失败是下载快照缺 `1_Pooling/config.json`（权重2.27GB已完整）；从同一commit镜像补齐该191字节配置后重跑成功，未改模型/判据/阈值。`data_manifest_multilingual_candidates_20261226.json` 记录模型快照commit、权重sha、嵌入sha。
- 因为同时换语料/语言/类别平衡/文本长度，不能把“数据”与“语言”完全分开；“embedded model”也非随机抽样。
- TNEWS许可未明：原始文本只本地保存，不公开重分发。
- 五个模型的结果不完全独立（同数据/同seeds）；无 p 值；不做因果断言。

## 文件

- `run_multilingual_candidates.py`、`summarize_common_seeds.py`
- `results/summary_e5small_20261226.json`、`summary_bgem3_20261226.json`
- `results/common_seed_summary_multilingual_candidates_20261226.json`
- 对应 `seed_metrics_*` / `topic_recall_by_seed_*` / `length_by_seed_*` CSV
- `data_manifest_multilingual_candidates_20261226.json`
