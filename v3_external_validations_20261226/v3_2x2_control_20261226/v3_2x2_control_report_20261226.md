# V3 的 2×2 事后控制：数据 × 嵌入模型（2026-12-26）

**预注册：** `preregistration_2x2_20261226.md`，SHA-256 `5a746b7e846313ab6078d927d6f178522626522e60b664d34da6a4715128672d`；写入后先记录哈希，再编码新两格。  
**性质：** **post hoc**（已看 AG+MiniLM 与 TNEWS+BGE 后补的对照），仅描述，不是独立验证，不做因果推断。原 V3 仓库未改。

## 先给结论

**四格没凑齐：TNEWS+MiniLM 的 21 个 seed 全部达不到校准阈值。** 因此 2×2 不能完整估计交互；只剩三个“有效格”。但已有两个重要信息：

1. **“高 precision 目标、同主题召回极低”在三个有效格都出现**，并不只属于原 MiniLM。
2. **“Sci/Tech 是唯一最差主题”不是 AG 数据的稳定性质**：在 AG 同一批数据上从 MiniLM 换成 BGE-zh，Sci/Tech 最低次数从 **21/21 变成 11/21**（另外 10 个 seed 是 Sports 最低）。因此不能把原来的 Sci/Tech 结论当成数据本身的固定结构。

## 四格表

| 数据 | 嵌入 | 可校准 | 阈值均值（范围） | 留出 precision 均值（范围） | 同主题 recall 均值（范围） | precision<80% | 最差主题次数 |
|---|---|---:|---:|---:|---:|---:|---|
| AG News（英，原2000） | MiniLM-L6-v2（英） | 21/21 | 0.640（0.580–0.730） | 78.59%（72.25–85.37%） | 0.410%（0.205–0.581%） | 13/21 | Sci/Tech 21 |
| AG News（英，原2000） | BGE-small-zh（中） | 21/21 | 0.836（0.780–0.865） | 78.99%（73.19–88.18%） | 0.333%（0.175–0.714%） | 13/21 | Sci/Tech 11，Sports 10 |
| TNEWS（中，2000） | MiniLM-L6-v2（英） | **0/21** | — | — | — | — | 不能算 |
| TNEWS（中，2000） | BGE-small-zh（中） | 17/21 | 0.593（0.560–0.680） | 78.29%（70.32–88.89%） | 0.345%（0.036–0.562%） | 11/17 | Business 10，Sci/Tech 7 |

> 阈值不能跨嵌入模型直接比较：BGE 的余弦尺度整体偏高（AG+BGE 阈值均值0.836），MiniLM在AG是0.640。要比较的是 precision/recall，不是阈值绝对数。

## 0/21 的 TNEWS+MiniLM 是什么情况

按预注册原规则，在 21 个 seed 的训练集上，满足 TP≥50 时能取得的最高 precision 只有 **38.98%–43.42%**（均值41.05%），离80%很远。不是阈值网格差一点，也不是单个 seed 问题；而是英文 MiniLM 在中文新闻上基本没有形成可用的“同主题 vs 跨主题”排序。  
**这条不算“数据效应为负”**：它只说明跨语种嵌入不匹配使这个格不可用。**必需前提：嵌入要语言适配**；不能拿一个没读懂的模型的结果归因给数据。

**结果：** 四个格都可校准的 seed 交集为 **空集**。因此无法做“同一公共 seed 集上的完整 2×2 比较”，下面的比较只是各有效格自己可校准的 marginal（边际）比较，且只有 AG 两模型严格共享全部21 seeds。预注册的 common-seed 汇总为空，未用其他 seed 拼凑。

## 主题：同数据换嵌入，Sci/Tech 的唯一性消失

- 同一 **AG News** 21个相同 seeds，比较 SciTech 与 Sports 的同主题召回：
  - MiniLM：SciTech<Sports 的 seeds **21/21**，worst 全部 SciTech。
  - BGE-zh：SciTech<Sports 的 seeds **11/21**，worst SciTech 11 / Sports 10。
- 同一数据换嵌入后，四主题均值也改了：
  - AG+MiniLM：World0.717%，Sports0.449%，Business0.701%，Sci/Tech0.207%。
  - AG+BGE：World0.415%，Sports0.227%，Business**0.861%**，Sci/Tech**0.175%**。Business 从“高但并第一”变成最高；SciTech与Sports并列最低。
- **BGE-zh** 下比较两份数据：AG 最低是 SciTech/Sports；TNEWS 最低是 Business/SciTech。这个方向也变了，但这里同时换了语言/样本平衡，不只是“数据内容”。
- **可以写：** Sci/Tech“唯一最差”对嵌入模型敏感，不能当作 AG 数据或 V3 方法的不变性质。  
- **不能写：** “数据没用/模型决定一切/换模型即可解决”。一个格已失效，四格不全，无法把效应分给数据或模型。

## 长度（辅助；仅有效格）

| 格 | Q1 | Q2 | Q3 | Q4 | Q4−Q1 方向 |
|---|---:|---:|---:|---:|---|
| AG+MiniLM 同主题 recall | 0.209% | 0.380% | 0.529% | 0.573% | 长更高 |
| AG+BGE 同主题 recall | 0.150% | 0.303% | 0.474% | 0.450% | 前三档升，Q4略回落 |
| TNEWS+BGE 同主题 recall | 0.169% | 0.233% | 0.372% | 0.639% | 长更高 |

- AG+MiniLM 与 AG+BGE 的 cross FAR 都随长度升：MiniLM 0.0139→0.1012%，BGE 0.008→0.087%。TNEWS+BGE的 cross FAR 基本平：0.031→0.035（非单调）。→ AG 的 FAR-长度关联不依赖 MiniLM 具体权重；TNEWS 的平是数据/语言/模型共同造成，未拆清。
- 这些仍是相关性；不能叫长度导致。

## 这次 2×2 真正支持什么

- **支持**：在同三格有效的数据×嵌入组合里，“阈值训练到80%却留出常不到80%、同主题召回约0.33–0.41%”反复出现。这是原 AG+MiniLM 之外的外部支撑。
- **不支持/需降级**：“Sci/Tech 唯一最差”是稳定规律。在同一 AG 数据上换 BGE 后变为 SciTech/Sports 并列最差；它依赖于嵌入模型。
- **不支持**：把数据变化和模型变化简单解释成“模型效应”。TNEWS+MiniLM 根本没校准，因此完整的2×2没有完成。
- **下一步最值**：用一个真正 multilingual 的嵌入模型（同一模型跑 AG 和 TNEWS），才可把“数据内容/语言”与嵌入效应拆得更清楚；而不是再堆更多仅单语模型。或者预先注册“Sci/Tech-specific”为被反驳的假设，不再当结论。

## 文件/复算

- `run_2x2_controls.py`（先验预注册 SHA，再编码/统计；exit0）。
- `data_manifest_2x2_20261226.json`：四格数据/嵌入文件的 SHA-256、模型 commit 与 safetensors hash。
- `results/summary_4cells_20261226.json`：四格所有数字（TNEWS+MiniLM的失败诊断也在 `cells.TNEWS_MiniLM.failed`）。
- `results/seed_metrics_4cells_20261226.csv`、`topic_recall_by_seed_4cells_20261226.csv`、`length_by_seed_4cells_20261226.csv`。
- 新编码数据：`data/agnews_2000_bge_small_zh.npy`、`data/tnews_zh_2000_minilm.npy`（均本地；未改原V3 `embeddings_384.npy`）。旧两格直接复用已有嵌入。
- 本轮**没有**重跑审计预算模拟（预注册中是可选的“若时间允许”）；预算结论仍限于之前的 AG+MiniLM 与 TNEWS+BGE 两格，不放大成 2×2 结论。
