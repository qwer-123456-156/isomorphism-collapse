# 2026-12-26 · V3 外部验证与审计可见性记录

**状态：探索性复核；未同行评审；不是生产系统，也不是“降幻觉”的证明。**  
本目录记录 V3 之后一轮连续的追问：原来的“高 precision、极低同主题召回”是 AG News+MiniLM 的偶然，还是跨嵌入/跨语料还会出现？哪些只是数据选择造成的？

**一句话结论：** 低同主题召回和“按训练集选阈值、留出仍不稳”在 **五个嵌入、两套主题语料**的多个可校准组合里反复出现；但 **“Sci/Tech 唯一最差”不是稳定规律**：它在 AG 的5个嵌入中平均 recall 都最低，却并非每个 seed 唯一最差；换到 TNEWS 后最常垫底的是 Business。仍需真实任务与人工复核；这里全是主题代理与嵌入阈值。

## 先读哪个

1. [审计可见性：seed/主题/长度分层 + 复核预算](v3_audit_improvement_20261226/README.md) — 原21 seed + 新 seeds 43–62。看到 Sci/Tech 低召回、长度构成不是主因、审计饥饿只出现弱信号。
2. [中文外部验证：TNEWS + bge-small-zh](v3_chinese_validation_20261226/v3_chinese_validation_report_20261226.md) — 17/21 可校准，4 个 seed 达不到训练目标；Sci/Tech 不再唯一最差。
3. [2×2 控制：AG/TNEWS × MiniLM/BGE](v3_2x2_control_20261226/v3_2x2_control_report_20261226.md) — TNEWS+MiniLM 0/21 校准；AG+BGE 让 SciTech 的独占性降到11/21。
4. [真多语言模型：paraphrase-multilingual-MiniLM](v3_multilingual_control_20261226/v3_multilingual_control_report_20261226.md) — AG 21/21、TNEWS 0/21；“支持中英文”不等于主题可区分。
5. [强多语言固定候选：E5-small、BGE-M3 + 五嵌入综合](v3_multilingual_candidates_20261226/v3_multilingual_candidates_report_20261226.md) — 两候选都分别可校准两数据；五嵌入总表、共同 seed 对照、需修正的过头表述。

## 五嵌入一眼看完

| 嵌入 | AG 可校准 | AG recall 均值 | AG worst 主题次数 | TNEWS 可校准 | TNEWS recall 均值 | TNEWS worst 主题次数 |
|---|---:|---:|---|---:|---:|---|
| MiniLM-L6-v2 | 21/21 | 0.410% | SciTech 21 | 0/21 | — | — |
| BGE-small-zh | 21/21 | 0.333% | SciTech 11、Sports 10 | 17/21 | 0.345% | Business 10、SciTech 7 |
| paraphrase-multilingual-MiniLM | 21/21 | 0.391% | SciTech 19、Sports 2 | 0/21 | — | — |
| E5-small | 21/21 | 0.514% | SciTech 15、Sports 6 | 15/21 | 0.295% | Business 7、SciTech 8 |
| BGE-M3 | 21/21 | 0.360% | SciTech 16、Sports 5 | 10/21 | 0.032% | Business 5、World 3、Sports 1、SciTech 1 |

`recall 均值` 为可校准 seeds 的平均同主题召回。所有数值以及下限/上限/失败原因都在各子目录 `results/` 的 JSON/CSV 里。

## 这轮改写了什么

- **保留：**“按训练 precision≥80%选阈值→留出 precision 常低于80%、同主题 recall 极低。”最高 0.514%，低到0.032%；可校准格都不足0.6%。高 precision 很可能来自几乎不接受任何对。
- **保留（作为跨嵌入现象）：** AG News 上五个嵌入的平均 recall 最低主题都是 Sci/Tech；105个 seed×模型里 Sci/Tech 82次 worst、Sports 23次。**但“21/21唯一最差”不稳**（BGE-zh 11对Sports10，E5 15，BGE-M3 16）。不能再说“换一个嵌入它就不存在”，也不能说“铁打唯一”。
- **替换：** TNEWS 中最低的是 Business/SciTech；可校准的42个 seed×模型里 Business 22、SciTech 16、World 3、Sports 1。**“SciTech 总是最差”不是跨语料规律。**
- **支持：** TNEWS 上五嵌入只有3个能在部分 seeds 校准（17/15/10），两个0/21。语义检索式嵌入的“语言支持”不等于主题区分适配。
- **限制：** E5阈值在AG 1/21、TNEWS 7/15 撞到0.90网格上限；BGE-M3 TNEWS只10 seeds、平均接受19.6对；多语数据/语言/类别平衡/长度不可完全分离。审计预算模拟只是“accepted pairs里按余弦低优先”的启发式，不是完整 robust LP；类型是主题词对，不是人群。

## 文件结构

```
v3_audit_improvement_20261226/        # 审计可见性、新seeds、length、预算模拟
v3_chinese_validation_20261226/       # 中文验证：TNEWS + bge-small-zh
v3_2x2_control_20261226/              # AG+BGE, TNEWS+MiniLM
v3_multilingual_control_20261226/     # paraphrase-multilingual-MiniLM
v3_multilingual_candidates_20261226/  # E5-small、BGE-M3 + 五嵌入综合
```

每个子目录里：`*report*.md` 看结果；`preregistration*.md` + `*sha256.txt` 是运行前冻结的判据；`results/` 是可复算汇总；`run*.py` 是运行时脚本；`data_manifest*.json` 是数据/模型/嵌入哈希。

## 预注册与复现范围（很重要）

- **数据/模型的官方来源、独立重建脚本与 SHA-256 清单：[DATA_ACCESS.md](DATA_ACCESS.md)。** TNEWS 样本可用 `v3_chinese_validation_20261226/recreate_tnews_sample.py` 从官方包重建并自动校验 SHA；本仓库不重发原文。
- 第一份审计可见性（21 seeds）是探索性；之后的 **seeds 43–62**、中文 TNEWS、2×2、多语言、E5/BGE-M3 都有运行前写好的预注册与哈希（在该子目录）。它们是事后对照/复核，不是独立确认性试验。
- 预注册哈希与实际运行文件一致；但分析输入/模型和脚本在本地工作区运行，**没有提供一键环境**。
- **没有分发原始 TNEWS 文本/嵌入或模型缓存**：TNEWS 是 CLUE 公开研究基准，TFDS 标注“no known license”，包内 README 无许可证；所以本仓库只收聚合指标与代码。AG News/原始嵌入原本就不随公开仓库分发。详见各 `data_manifest` 和报告。
- `run*.py` 是冻结的运行副本，仍假设原先的 sibling-workspace 布局（需要另备数据、模型与依赖）；用于审计而非 clone 后一键复现。要对接真实长任务/人工复核，不应把这些代理结果当效果证明。

## 下一缺口

真实任务标签（如物理题分步可行性）、独立人类复核、真实 Agent/长链实验、外部复现。不要再在这套同主题代理上继续堆嵌入或追某个主题的排序；它是诊断，不是产品。

想拿自己的两列文本对试一个最小入口？见 [`../v3_pair_screen_20261226/README.md`](../v3_pair_screen_20261226/README.md)：**需要带标签校准集**，输出只是校准后的相似候选筛查（`accept/review/reject`），不是真伪判断或 V4。
