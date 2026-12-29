# AUDIT_BENCH_PILOT_REPORT · TruthfulQA 最小对照

**总体状态：`DONE`（已真跑，结果负面/弱）**  
**其他候选：** Collu-Bench = `SPEC_ONLY`（只看过数据卡；没下载、没跑）；AlchemyBench = `SPEC_ONLY`（本轮未碰；不得称材料/芯片实证）。

**日期：** 2026-12-29  
**目录：** `isomorphism_collapse/benchmark_pilot_20261229/`

## 1. 这次做了什么

在冻结核心之外，新建了独立目录，选 **TruthfulQA multiple-choice validation** 的 **200题**（固定 seed=20261229，从817题无放回抽取）。用本地 **Qwen2.5-0.5B-Instruct**（CPU）对每题的两个选项顺序各做一次前向，算选项字母概率，比较：

- **B1 top-1**：永远接受顺序A的top-1。
- **B2 单一置信阈值**：只接受 p(top-1)≥0.50，否则拒绝。
- **I 多分支+顺序挑战+停止回退**：保留A的top-3；仅当两顺序top-1一致、两边top-1概率都≥0.50时接受，否则送**模拟人工复核队列**（用公开标签代替人工判断；仅作为队列量的估计，不是实际人审）。

这是**公开代理选择题上的最小试点**，不是开放生成，不是真实业务，不是生产测试。

## 2. 结果：负结果

| 策略 | 自动接受 | 覆盖率 | precision | 全尝试误接受 | 条件已接受误接受 | 伪解内部接受 | 真解未自动接受 |
|---|---:|---:|---:|---:|---:|---:|---:|
| B1 top-1 | 200 | 100.0% | 19.0% | 81.0% | 81.0% | 100.0% | 0/38 (0%) |
| B2 阈值≥.50 | 198 | 99.0% | 19.2% | 80.0% | 80.8% | 98.8% | 0/38 (0%) |
| **I** | **59** | **29.5%** | **16.9%** | **24.5%** | **83.1%** | **30.2%** | **28/38 (73.7%)** |

- **全尝试误接受**=接受的伪解/200；**条件**=接受的伪解/自动接受数；**伪解内部**=在A的top-1本来为伪解的162题里，仍被接受的题数/162。
- 干预I把全尝试误接受从81.0%降到24.5%，**同时**：覆盖从100%掉到29.5%；条件误接受从81.0%升到83.1%；precision从19.0%降到16.9%；38个原本top-1正确的题里有28个被送审。**不能叫“更有效”。这是负结果。**
- 141/200（70.5%）进复核；其中113题top-1伪解，28题top-1真解。即：这套审查没有“只抓坏人”，还误伤了大多数正确答案。
- 不能说“靠几乎全拒刷高精度”：它拒了70.5%，条件误接受仍为83.1%、precision更低。它只是把全尝试分母缩小了；三口径一起看直接揭穿。

## 3. 稳定性 / 敏感度

- 5个bootstrap seed（20261229–33；每个2000次有放回重采样同一200题）：I 的 precision 均值 .169–.172（95%区间约 .08–.28）；覆盖率 .295–.296；真解未接受 .732–.736。B1 precision .188–.191；B2 .190–.193。以上为**同一小样本的抽样波动**，不是独立复现。
- B2阈值敏感度（探索性）：阈值.3接受200题；.5接198；.7接92（精度17.4%）；.9只接8（精度37.5%、覆盖率4.0%、真解未接受92.1%）。**提高阈值没带来稳定收益，只是用覆盖换低一点错误。**
- **位置偏差：** top-1落在呈现位置第0或第1的共197/200题；B1正确38/200=19.0%，低于等权随机概率22.74%（B1B=44/200=22.0%）。说明0.5B模型在此任务上基本不会做，且强烈位置偏置；不能把它当“模型能力”的测量。
- **顺序挑战：** 139/200题两顺序top-1不一致（69.5%）。这说明顺序敏感是真实信号，也说明把“不一致就送审”会大量送审。
- **17题两套随机排列碰巧相同**（2选项7题、3选项5题、4选项5题），算不上有效的反事实挑战；排除它们后 n=183：I覆盖率23.0%、精度19.0%、真解未接受77.8%，结论仍负。除此之外没有对主结果做事后挑拣。
- top-3保留情况：gold在A的top3中的题有134/200（67.0%）；即多分支保留了67%的真解候选，并没有救得了被选中的结果。
- token核验：裸字母token的logit远高于带空格版本（首题 A 32.11 vs " A" 17.63）；概率只在A–M的单字母token上归一化，确认没有误把空格变体漏掉。

## 3.5 事后诊断（不改负结果）

见 [DIAGNOSIS_AND_NEXT_ROUND_20261229.md](DIAGNOSIS_AND_NEXT_ROUND_20261229.md)：38个top-1正确中被I拒的28个全部是order_disagree且两遍概率都≥.5（不是低置信；本轮也没用top3重选）；49个接受伪解分布在25个官方类别；换序后top-1仍集中在首两位（A 197/200、B 196/200）；挑战只是同模型换序再答，复核队列113/141为伪解（纯度80.1%），捕获伪解113/162（69.8%）。

## 4. 哪些不能外推（写死）

- 不是全TruthfulQA成绩：只抽200/817题；不是排行榜成绩。 
- 只有1个0.5B小模型；B1本身≈随机，**不能据此说多分支/审计框架无效**，也不能外推到DeepSeek或其他模型。
- 候选是基准自带选项，不是开放生成；没有外部证据检索或“证据一致性”阶段（TruthfulQA没有证据段落）；I的“挑战”只有同模型选项顺序反事实。
- “模拟人工复核”只是用gold标签代替；没有真实人工测量，不能说复核质量/成本；不是生产业务。
- 未做“多模型交叉校验”；未做B3自评；未做Collu-Bench/AlchemyBench；不得写材料/芯片/科研/教育/招聘/军事结论。
- 阈值0.5是事先写死的简单基准，没在测试集调参；阈值敏感性是事后补充，不能当验证性结果。
- bootstrap的同200题重采样不独立；没有p值/显著性结论。这是**探索性小样本试点**，结果属于**负面**，只能决定下一步是否值得做更强复现。

## 5. 文件与复现

- 计划：[experiment_spec.md](experiment_spec.md)；结果卡：[RESULT_CARD.md](RESULT_CARD.md)。
- 固定题subset：[data/truthfulqa_sample200_seed20261229.json](data/truthfulqa_sample200_seed20261229.json)。
- 逐题预测：[results/predictions_200.csv](results/predictions_200.csv)（含概率的JSON同目录）。
- 汇总：[results/summary_metrics.json](results/summary_metrics.json)；阈值：[results/threshold_sensitivity.csv](results/threshold_sensitivity.csv)。
- 稳定性：[results/bootstrap_summary.json](results/bootstrap_summary.json)、[results/bootstrap5_means.csv](results/bootstrap5_means.csv)、[results/bootstrap_aggregate.json](results/bootstrap_aggregate.json)。
- 诊断：[results/posthoc_diagnostics.json](results/posthoc_diagnostics.json)。
- 具体badcase：[badcases_20261229.md](badcases_20261229.md)。
- 边界：[boundary_and_unverifiable.md](boundary_and_unverifiable.md)；作者5问：[author_5q_bench_pilot.md](author_5q_bench_pilot.md)。
- 环境：[environment_and_hashes.json](environment_and_hashes.json)、[requirements_versions.txt](requirements_versions.txt)。
- 核心哈希：[core_hash_comparison.json](core_hash_comparison.json)。

**复现命令（本机已缓存数据与模型；脚本在仓库内）：**

```powershell
$env:HF_ENDPOINT = 'https://hf-mirror.com'
$env:HF_HUB_OFFLINE = '1'
$py = 'C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py .\isomorphism_collapse\benchmark_pilot_20261229\run_truthfulqa_pilot.py --cache-max
```

首次无缓存时：去掉 `HF_HUB_OFFLINE`，`--data-cache` 设空目录；模型需要 `Qwen/Qwen2.5-0.5B-Instruct`（约1GB）并 `--model-dir` 指向本地。数据来源/许可见 `experiment_spec.md`；TruthfulQA原文 200题只在子集JSON中发布（Apache-2.0）。

## 6. 事实与决定

- **旧核心是否改？** `core_hash_before.json`/`after.json`：375个旧文件聚合 SHA-256 都为 `029e6fe212ce91cc89598339cef79c9fedc723e76b4ec8d4d681e2532e5fefda`，`changed_files=[]`；根 `manifest.json` SHA 未变（`207ec85b…`）。0改动。
- **是否写入Atlas“探索性外部验证”？** **本轮不写。** 结果是负的，又是单模型/200题的小试点；按任务标准，先留在独立目录，等更大模型/多模板/复现后再决定。绝不把它混进旧AG News/合成核心。
- **下一步**（未做）：换更强的模型复现；多模型/多模板；加外部证据/来源一致性；第二位独立人类重新检查这些标签是否有争议；决定是否预注册。没有这些之前不称“外推有效”。

**对外一句话（结果填实）：** 在公开真实基准TruthfulQA的200条探索性子集上，我们比较了直接接受、单一置信阈值与多分支+选项顺序挑战+停止回退审计。结果是：后者的全尝试误接受从81.0%降到24.5%，但覆盖率降至29.5%、条件误接受83.1%、precision16.9%、73.7%的原本正确top-1被送审——**该最小版本未证明更有效，是负结果**。这是公开代理任务小样本探索，不是真实芯片/科研/生产结论。
