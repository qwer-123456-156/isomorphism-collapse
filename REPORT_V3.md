# V3 动态跨维渗流仿真报告

**分类标签**：SIMULATION ONLY  
**说明**：本报告是合成数据上的工程仿真，不含真实机密、真实群体数据或真实政治判断。A/B 仅作为 96 维与 128 维两个合成种群的标签。  
**代码**：[`isomorphism_collapse_v3.py`](isomorphism_collapse_v3.py)  
**真实数据验证**：[`REPORT_REAL.md`](REPORT_REAL.md) · [`v3_real_validation.py`](v3_real_validation.py)  
**上游模型**：[`isomorphism_collapse_noisy.py`](isomorphism_collapse_noisy.py) · [`REPORT_NOISE.md`](REPORT_NOISE.md)  
**数据（2026-12-24 true-schema 版）**：[`data/v3_results_trueschema.json`](data/v3_results_trueschema.json)；旧定义结果 [`data/v3_results.json`](data/v3_results.json) 保留作历史。

---

## 0. 摘要

V3 在 V2 的“5% 抖动 + 5% 伪同构 + 重尾”基础上，叠加了四项能力：

1. **动态衰减**：1,000 个智能体的 24 维潜变量按相对随机游走演化 60 步；
2. **跨维翻译**：A 组 96 维、B 组 128 维，用 100 对锚点拟合线性翻译，测量覆盖率、冲突率、残差与成本；
3. **网络渗流**：在 1,000 节点的真 schema 图上，寻找最大连通分量（GCC）首次达到 80% 的临界翻译节点密度；
4. **物理折算**：每步 0.1 J，按 0.581 kgCO₂/kWh 折算能耗与碳排。

核心结果：

| 指标 | 结果 |
|---|---:|
| 跨维翻译覆盖率（同 Schema 且 $s_{hat}\geq0.85$） | **85.79%** |
| 跨维冲突率（全部异 Schema 对） | **0.50%** |
| 跨维冲突率（高相似命中中） | **9.52%** |
| 翻译精度（命中中真同 Schema） | **90.48%** |
| 翻译残差 MSE | **0.000282** |
| 每对翻译成本 | **24.58 步** |
| 索引失效率 $t=30$ / $t=60$（A 组） | **8.95% / 12.08%** |
| 索引失效率 $t=30$ / $t=60$（B 组） | **6.55% / 10.52%** |
| 无翻译节点时最大连通分量 GCC | **8.30%**（83 节点，69 个连通分量） |
| GCC 达到 80% 的临界翻译节点密度 $q_c$ | **6.71%（约 67 个智能体）** |
| 干净系统能耗 / 碳排（1,200 任务） | **4.72 MJ / 0.762 kgCO₂** |
| 污染朴素系统能耗 / 碳排 | **104.57 MJ / 16.877 kgCO₂** |
| 鲁棒系统能耗 / 碳排 | **17.04 MJ / 2.750 kgCO₂** |

> **Scope of the q_c result (updated 2026-12-24, true-schema graph):** the **6.71%** critical density is a synthetic result for the 1,000-node graph with 20 Pareto-weighted latent families, all edges requiring the same latent family plus cosine ≥0.85, and `bridge_success=0.85` in the main curve. The previous observed-similarity graph (within-group cosine only) gave 4.16%, and is kept only as an old-definition reference. The real-data validation in `REPORT_REAL.md` gives q_c≈73% under the AG News topic proxy; the two are not interchangeable.

一句话结论：

> **在本次合成设定下，最稀缺的资源不是算力，而是“翻译节点”。** 没有翻译桥时，真 schema 图有 69 个同 schema 连通分量、GCC **8.30%**（83 节点）；在 1,000 节点、20 个 Pareto 重尾 latent family、`bridge_success=0.85` 的条件下，约 **6.71%** 的智能体承担跨 family 翻译后，GCC 才达到 80%。这个数不可外推。真实数据验证（阈值 0.685、AG News 主题代理）给出的 q_c 约为 **73%**，说明真实 embedding 图在此模拟下需要更多翻译节点。翻译质量越差，合成网络中的临界密度越高：成功率 50% 时需 **11.47%**，100% 时需 **6.56%**（2026-12-24 true-schema 重算；旧同模态余弦图为 7.91%/3.60%）。

---

## 1. 模型升级

### 1.1 动态随机游走

每个智能体有一个共享的 24 维潜变量 $z_i(t)$：

$$
z_i(t+1)=\operatorname{normalize}\left(z_i(t)+\sigma_{rw}\frac{\epsilon_i(t)}{\|\epsilon_i(t)\|}\right),
\qquad \sigma_{rw}=0.01.
$$

A/B 特征由潜变量经各自的投影矩阵生成：

$$
x_i^A=\operatorname{normalize}(z_iW_A+\eta_i^A),\qquad
x_i^B=\operatorname{normalize}(z_iW_B+\eta_i^B),
$$

其中 $\eta_i$ 为固定的 8 维私有噪声，$\sigma_{\text{private}}=0.20$。这样“观念演变”会同时传递到两个维度空间，而不是只漂移一个模态。

### 1.2 索引失效率

t=0 建立 LSH 索引（64 张表 × 20 位 band）。在 t 时刻，一个 t=0 时可检索的高相似边被视为“有效”，当且仅当：

$$
s_{ij}(t)\geq0.85\quad\text{且}\quad \operatorname{LSH}(x_i(t),x_j(t))\text{ 仍同桶}.
$$

索引失效率：

$$
\text{Invalidation}(t)=1-\frac{\#\{\text{有效边}_t\}}{\#\{\text{索引边}_0\}}.
$$

同时记录签名位翻转率（相对 t=0）和相似度边衰减率。

### 1.3 跨维翻译

- A：500 个智能体，96 维；B：500 个智能体，128 维。A/B 是合成群体标签，不代表真实群体。
- 100 对锚点：同一潜变量分别生成 A/B 的带噪观测。
- 线性翻译：

$$
T=\arg\min_T\|A_{\text{anchor}}T-B_{\text{anchor}}\|_F^2.
$$

- 对 A 做 $A T$，再与 B 做余弦：

$$
\hat{s}_{ij}=\cos(A_iT,B_j).
$$

- **覆盖率**：同 Schema 对中 $\hat{s}\geq0.85$ 的比例；
- **冲突率**：异 Schema 对中 $\hat{s}\geq0.85$ 的比例；
- **高相似冲突率**：所有 $\hat{s}\geq0.85$ 的命中中，异 Schema 的比例；
- **精度**：命中中真同 Schema 的比例；
- **翻译成本**：每次 A→B 投影 $2d_Ad_B$ FLOPs；本实验取 1 个归一化时间步 = 1,000 FLOPs，所以每对 **24.58 步**；100 对锚点标定约 **2,457.6 步**。

### 1.4 网络渗流

- 1,000 个节点，20 个 Pareto 重尾 latent family 的中心（无 KMeans；最大原始 family 87 个节点，但 true-schema 图最大连通分量是 83）。
- 基础边：
  - A-A、B-B 内：余弦 $s\geq0.85$ 且**同一 latent family**（2026-12-24 true-schema 修订）；
  - A-B 跨维：翻译后 $\hat{s}\geq0.85$ 且**同一 latent family**。
- 基础图在 q=0 时有 **69 个连通分量**，最大 83 节点，GCC=**8.30%**；跨 family 边为 0，但同一 family 内也未必全连通（不能说“20 个家族碎片”）。
- 翻译节点密度 $q$：随机选 $qN$ 个节点作为“翻译者”，每个翻译者向**相邻家族**（家族环）加一条**已验证的跨 Schema 边**，验证成功率 85%。
- GCC 判据：GCC ≥ **80%** 总节点（只是连通比例，不是共识/同意率）。
- 临界密度 $q_c$：GCC 首次达到 80% 的 $q$。

### 1.5 物理折算

$$
E = N_{\text{steps}}\times0.1\,\text{J},\qquad
\text{kWh}=\frac{E}{3.6\times10^6},\qquad
\text{CO}_2=\text{kWh}\times0.581\,\text{kg}.
$$

总步数包含：

- 在线验证步数（沿用 V2 组 B 的平均成本 × 1,200 任务）；
- 跨维翻译步数（1,200 × 24.58 + 2,457.6）；
- 动态演化步数（61 × 1,000）；
- 索引维护步数（61 × 1,000）。

---

## 2. 跨维翻译结果

| 指标 | 数值 | 解释 |
|---|---:|---|
| 同 Schema 覆盖 | **85.79%** | 翻译后仍能在 0.85 以上识别同族 |
| 异 Schema 冲突（全部） | **0.50%** | 25 万跨维对中的假阳性 |
| 高相似命中中的冲突 | **9.52%** | 一旦命中，约 1/10 是“假朋友” |
| 精度 | **90.48%** | 命中中真同 Schema 的比例 |
| 残差 MSE | **0.000282** | 线性翻译的归一化残差 |
| 同 Schema 平均余弦 | **0.8136** | 低于 0.85 阈值，说明覆盖不是 100% |
| 异 Schema 平均余弦 | **0.0140** | 整体区分度仍高 |
| 零填充基线覆盖 | **0.00%** | 直接把 96 维补零到 128 维完全不可用 |

关键发现：

1. **线性翻译是必要的**：零填充覆盖率为 0，说明“维度不同”不是简单补零能解决的。
2. **整体冲突率低，但条件冲突率高**：全部跨维对只有 0.50% 冲突，但一旦模型认为“高相似”，其中 **9.52%** 是错的。这就是“高精度幻觉”——系统看起来 90% 准，但在高价值命中里每 10 个就有 1 个错。
3. **5% 伪同构**（50 个智能体）足以把条件冲突推到 9.52%；真实系统应把“高相似命中中的冲突率”作为核心风控指标，而不是只看整体错误率。

---

## 3. 动态衰减与索引失效

![图 5：动态随机游走下的索引失效率](figures/fig5_index_invalidation.png)

| 指标 | A 组（96d） | B 组（128d） |
|---|---:|---:|
| t=0 可索引高相似边 | 4,180 | 5,210 |
| t=30 失效率 | **8.95%** | **6.55%** |
| t=60 失效率 | **12.08%** | **10.52%** |
| t=60 签名位翻转率 | 2.31% | 2.35% |
| 首次达到 5% 失效 | **t=10** | **t=17** |

解释：

- 签名位翻转只有 2.3%，但**边级失效率 12%**：少量位翻转足以让 band 不再完全相等，说明 LSH 的 band 结构对漂移很敏感。
- 如果不重建索引，60 步后约 **1/8** 的高相似边不可检索；这些边会退化为“搜索/超时”，而不是“慢一点”。
- **t=10 是第一个 5% 失效点**：这给了一个可操作的 reindex 周期——在高频系统里，约每 10 个时间步做一次增量重索引，或使用 drift-aware LSH。
- B 组维度更高、投影空间更大，但失效率略低；这不是“B 更稳定”，而是 B 的初始高相似边更多、分母更大。报告时应同时看绝对边数和失效率。

---

## 4. 网络渗流：GCC 达到 80% 需要“翻译节点”

![图 7：网络渗流相变图（true-schema 图）](figures/fig7_percolation_trueschema.png)

| 指标 | 数值 |
|---|---:|
| q=0 时 GCC | **8.30%** |
| 基础图连通分量数 | **69 个**（同 family 内也未必连通） |
| GCC 阈值 | 80% |
| 临界翻译节点密度 $q_c$ | **6.71%** |
| 临界翻译节点数 | **约 67 个 / 1,000** |
| q=5% 时 GCC | 63.30% |
| q=10% 时 GCC | 93.21% |

> These numbers are for the synthetic 1,000-node network. They are not a universal constant and should not be transferred to real embedding or collaboration networks without recalibration; see `REPORT_REAL.md`.

翻译质量—临界密度关系：

| 翻译验证成功率 | $q_c$ |
|---:|---:|
| 50% | **11.47%** |
| 60% | 9.54% |
| 70% | 8.84% |
| 80% | 7.30% |
| 90% | 6.10% |
| 100% | **6.56%** |

关键发现：

1. **高同构本身不能带来全局连通**。q=0 时，true-schema 图有 69 个同 schema 连通分量，GCC 8.30%；跨 family 没有边，连通性卡在 family 断层。
2. **GCC 的跳升取决于翻译节点密度**，不是“相似度阈值”的相变。q 从 0 到 5%，GCC 从 8.30% 到 63.30%；q=10% 到 93.21%；这是连通性模拟。
3. **翻译质量直接决定临界密度**：验证成功率从 100% 降到 50%，$q_c$ 从 6.56% 升到 11.47%（此扫描的90%→100%有小幅非单调，属MC波动）。
4. 对系统设计：**不要把预算全花在“让所有人更像”，要花在“让少数人可翻译”**。约 67 个高质量翻译节点，才可能把真 schema 图 GCC 推到 80%。

---

## 5. 3D 演化图

![图 6：观念演化的 3D 潜空间轨迹](figures/fig6_3d_evolution.png)

- 坐标为共享 24 维潜空间的前三个主成分；
- 浅色点为 t=0 全体；
- 实线为位移最大的 8 个 A/B 个体的 60 步轨迹；
- 圆点为起点，三角为终点；
- 虚线为 A/B 质心轨迹。

读图：

- 个体在各自家族簇内做随机游走，60 步内位移不大，但足以让 LSH band 失效（12% 边失效）；
- A/B 质心轨迹几乎不动，说明**群体平均稳定，个体索引不稳定**；这解释了为什么“宏观看起来没变，微观缓存却大量失效”；
- 真正需要监控的是**分布尾部/个体漂移**，而不是均值。

---

## 6. 物理指标：能耗与碳排

按 1,200 个高同构任务、每步 0.1 J、0.581 kgCO₂/kWh：

| 场景 | 总步数 | 能耗 | 碳排 | 相对干净基线 |
|---|---:|---:|---:|---:|
| `clean` | 47.19M | **4.72 MJ** | **0.762 kg** | — |
| `naive`：5% 抖动 + 伪同构 | 1,045.74M | **104.57 MJ** | **16.877 kg** | **+99.85 MJ / +16.115 kg** |
| `robust`：平均 + 挑战 | 170.42M | **17.04 MJ** | **2.750 kg** | **+12.32 MJ / +1.989 kg** |

按 1,000,000 任务外推：

| 场景 | 碳排 / 1M 任务 | 相对干净基线 |
|---|---:|---:|
| `clean` | **634.7 kgCO₂** | — |
| `naive` | **14,064.2 kgCO₂** | **+13.43 tCO₂** |
| `robust` | **2,292.0 kgCO₂** | **+1.66 tCO₂** |

解读：

- 污染朴素系统的能耗是干净基线的 **22 倍**，碳排是 **22 倍**；这不是“模型慢一点”，而是**单位经济性被击穿**。
- 鲁棒系统把碳排压到干净基线的 **3.6 倍**，仍显著高于干净，但比朴素污染低 **6.1 倍**。
- 翻译/动态/索引的直接能耗只有约 **0.015 MJ**（31.9k 翻译步 + 122k 动态/索引步），真正的大头仍是**在线验证的超时重试**。这给优化顺序一个明确信号：**先修召回/超时，再修翻译开销**。

---

## 7. 鲁棒性建议（V3 版）

### 7.1 索引：把 reindex 做成“10 步节拍”

- 5% 失效在 t≈10 出现，12% 失效在 t=60；建议**每 10 步做增量重索引**，或在 band 级做 drift-aware 更新。
- 监控：边级失效率、签名位翻转率、命中率、p99；不要只看平均相似度。
- 对高价值边做**主动刷新**（hot-edge refresh），不要等全量重建。

### 7.2 跨维：翻译层要独立监控“条件冲突率”

- 整体冲突 0.50%，但高相似命中中冲突 **9.52%**；这两个指标必须分开报。
- 翻译残差 MSE 0.000282 很小，但残差小不等于冲突低——伪同构专门攻击“高相似”区域。
- 建议：
  - 用**锚点一致性**和**留出集冲突率**双门槛；
  - 对翻译结果做 **schema 结构检查**，不要只信余弦；
  - 高价值域把条件冲突率压到 <1%，否则宁可回退到人工/多模态验证。

### 7.3 渗流：投资“翻译节点”，而不是“全体同质化”

- GCC 达到80%的临界密度 $q_c\approx6.71\%$（仅限本 true-schema 合成网络与桥接设定；真实数据验证中约为 **73%**）；如果翻译成功率只有 50%，合成网络中的 $q_c$ 升到 **11.47%**。旧同模态余弦图4.16%仅作历史口径。
- 建议把 5%–8% 的节点培养成**双语/跨 Schema 翻译节点**，并给它们更高的验证预算；
- 监控 GCC、q、翻译成功率；当 q 接近 $q_c$ 时，系统对翻译节点故障极度敏感，需要冗余。

### 7.4 物理：碳感知调度

- 朴素污染的 16.9 kgCO₂/1,200 任务，外推到 1M 任务是 **14.06 tCO₂**；这不是“绿色 AI”能忽略的量级。
- 建议：
  - 把超时重试纳入碳预算；
  - 在低置信/高冲突时**早停**，不要用 2M 步预算硬扛；
  - 用碳强度低的时段做重索引/离线翻译标定。

### 7.5 动态：个体漂移 ≠ 群体漂移

- 3D 图显示质心几乎不动，但个体索引 60 步失效率 12%；监控要下钻到个体/边级。
- 对高价值个体做**轨迹异常检测**；对群体只做慢变统计会漏掉缓存失效。

---

## 8. 局限

- A/B 是合成标签，不是真实群体数据；96/128 维是人为设定。
- 线性翻译是基线，真实跨模态可能需要非线性/对抗对齐；冲突率会随方法变化。
- 渗流网络是家族环 + 翻译节点的简化模型，真实网络有社区、层级、时变边。
- 物理折算只含操作步电能，不含 GPU 待机、冷却、网络、存储；0.581 kgCO2/kWh 是示例电网因子。
- 时间步是归一化操作，不是墙钟秒；1 步 = 1,000 FLOPs 的假设会影响翻译成本绝对值。
- 结论是模型内的条件结论，不是对真实社会的预测，也不是 $P=NP$ 的证明。

---

## 9. 复现

```bash
cd isomorphism_collapse
pip install -r requirements.txt

python isomorphism_collapse_v3_trueschema.py --outdir v3_trueschema_repro   # 新目录，避免覆盖旧定义 data/ 与图
```

产物：

- [`figures/fig5_index_invalidation.png`](figures/fig5_index_invalidation.png)
- [`figures/fig6_3d_evolution.png`](figures/fig6_3d_evolution.png)
- [`figures/fig7_percolation_trueschema.png`](figures/fig7_percolation_trueschema.png)
- [`data/v3_results_trueschema.json`](data/v3_results_trueschema.json)
- [`data/v3_translation_trueschema.csv`](data/v3_translation_trueschema.csv)
- [`data/v3_index_trueschema.csv`](data/v3_index_trueschema.csv)
- [`data/v3_percolation_trueschema.csv`](data/v3_percolation_trueschema.csv)
- [`data/v3_energy_trueschema.csv`](data/v3_energy_trueschema.csv)
- [`data/v3_trueschema_delta.json`](data/v3_trueschema_delta.json)（新旧对照）

> 旧原始文件（`data/v3_results.json`等）仍是旧定义，只作历史；这张表与图已按 2026-12-24 真 schema 图版本更新。源代码变体：`isomorphism_collapse_v3_trueschema.py`。

> **报告结论**：V3 的核心不是“更强的同构”，而是“更可翻译的同构”。动态漂移会持续侵蚀索引，跨维翻译会产生条件冲突，真 schema 图的 GCC 达到80%依赖少数跨 family 翻译节点。把这三件事分开度量、分别治理，系统才有可审计的鲁棒性。
