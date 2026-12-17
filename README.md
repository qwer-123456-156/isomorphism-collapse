# Public AI Interoperability Lab

### When does similarity reduce verification cost? A synthetic + real-data stress test

**Project:** Isomorphism-Collapse (同构约束下的计算复杂度坍缩仿真)  
**Author:** 谢佳峻  
**Project start:** 2026-12-11  
**First completed:** 2026-12-14  
**Current version:** v0.3.1 (real-validation milestone; proposed tag `v3-real-validation`)  
**Public release:** 2026-12-14
**Reader guide update:** 2026-12-17 — a non-specialist guide was added; no experimental claims changed since v0.3.1.

**Status**: research prototype `v0.3.1` · not a production system · not a proof of P=NP  
**Language**: Python 3.10+ · NumPy · Matplotlib · optional PyTorch / sentence-transformers  
**Reports**: [synthetic](REPORT.md) · [contaminated](REPORT_NOISE.md) · [dynamic/percolation](REPORT_V3.md) · [real-data validation](REPORT_REAL.md) · [education pilot simulation](REPORT_EDU_SIM.md)

---

## 非技术读者入口（先看这里）

**这个仓库在问什么：** 当两段文字“看起来很像”时，能不能省掉逐一核验的成本？实际测的是：把 2,000 条新闻文本变成向量后，用相似度阈值筛选文本对，会命中多少同主题的文本对（同主题对召回率），以及被接受的文本对里有多少是不同主题的（错收率）。它**没有**把这些比例折算成省下的核验工时或算力。

**先知道两个词：** 把每条新闻变成一串数字，叫**嵌入**（embedding）；比较两串数字的方向有多接近，叫**余弦相似度**（越接近 1 越像）。它不等于两段文字在任务上等价。

**三件最该先知道的事：**

- 在全部 2,000 条 AG News 文本两两组成的 1,999,000 个无序对中，余弦相似度 ≥0.85 的只占 **0.0207%**。在固定的一次 70% 训练 / 30% 留出（600 条文本，179,700 对；`random_state=42`）划分里，把阈值校准到 **0.685** 后，留出集精度 **85.37%**：164 对被接受，其中 140 对同主题、24 对不同主题，也就是被接受的对里 **14.63%** 是错收的；对按主题标签算作同主题的 49,734 对，只命中了 **0.2815%**（140 / 49,734）。**“精度高”可能只是“几乎什么都不要”。**
- 这所有数字都限定在 AG News 文本 + MiniLM 嵌入 + 合成实验里；**不是**现实人群、学校、招聘或贷款的证据。这里“同主题”只是 AG News 的 4 个主题标签，是“同 Schema”的粗代理，不是严格的任务等价。
- **它不是“证明 P=NP”，也不是“AI 会统治社会”的预测**；它没有部署、没有真实用户，也没有运营中的系统。
- **0.685 不是稳定常数：** 换 21 个划分种子重做同样流程，阈值在 **0.58–0.73**，留出集精度 **72.25%–85.37%**，同主题对召回 **0.205%–0.581%**；21 次里 13 次留出精度低于 80%。同主题召回极低这个方向还在，但具体数字随划分而变。
- **不确定性比二项区间大：** 按 600 个留出文本做 2,000 次 document-level bootstrap，精度 95% 区间约 **72.4%–95.2%**、同主题对召回约 **0.183%–0.408%**、条件误收约 **4.8%–27.6%**。动态游走 5 个种子的 t=10 失效率为 **12.17%–13.72%**；跨维 PCA 4 个种子在阈值 0.685 下的预测数 16–66、精度 66.7%–95.7%，**极不稳定，只能当机制演示**。原 seed=42 的一端偏高精度、低覆盖。

**术语或数字看不明白？** 先看 [这份中文读者指南](docs/READER_GUIDE_ZH.md)，再按 [中文一页纸](docs/ONE_PAGER.md) → [FAQ](docs/FAQ.md) → [LIMITATIONS](docs/LIMITATIONS.md) 读。哪一句不清楚，欢迎开一个 issue 引用原句——我们会补清楚；不需要技术背景。这里的 “translator node” 只是网络模型中的节点，不是对某种人的称呼或预测。

**想帮一点：** 见 [CONTRIBUTING.md](CONTRIBUTING.md) 的五个起点；最缺的是第二份有真实任务标签的数据、第二个嵌入模型、真实协作网络、实测能耗，以及**一个失败的复现**。

---

## One-sentence finding

On 2,000 AG News texts embedded with `all-MiniLM-L6-v2`, only **0.0207%** of pairs (414/1,999,000) have cosine similarity **≥0.85**. A threshold of **0.685**, calibrated on one 70% training split (`random_state=42`), reaches **85.4%** precision on the 600-text holdout but only **0.28%** recall on same-topic pairs (140/49,734 = **0.2815%**); 164 pairs are accepted (0.091% of the 179,700 holdout pairs). Across 21 split seeds, thresholds were 0.58–0.73, holdout precision 72.25–85.37%, and same-topic recall 0.205–0.581%. In a simulated 2,000-node network (KMeans clusters plus random synthetic bridges), the interpolated translator density at which the mean largest connected component reaches 80% is **~73%**—not a measure of agreement or consensus.

> **Similarity is not schema equivalence. In this dataset, high precision comes with tiny recall on same-topic pairs. Thresholds must be calibrated, not borrowed.**

---

## Project positioning

> 真实语义嵌入环境下，同构约束的在线验证成本校准、动态索引鲁棒性与跨维/网络渗流预实验仿真。

This is a **preliminary simulation study**. It is not a production system, not a proof of P=NP, and not a direct prediction about real social or military systems.

---

## Why this matters

AI systems increasingly mediate access to knowledge, public services, and collective decisions. If semantic reuse only works on a narrow, high-confidence slice, we need to measure:

- **who is covered** by the reuse;
- **who is misclassified** by high similarity;
- **who maintains** the index when beliefs drift;
- **who can appeal** when a cheap wrong answer is accepted.

This repository is a testbed for those questions. It is deliberately small, reproducible, and explicit about its limits.

---

## Results at a glance

| Metric | Synthetic baseline | Real AG News + MiniLM |
|---|---:|---:|
| Mean cosine similarity | 0.4296 | **0.0555** |
| Median cosine similarity | 0.2424 | **0.0424** |
| 99th percentile | 0.9716 | **0.3675** |
| $P(s\geq0.85)$ | **35.40%** | **0.0207%** |
| Calibrated threshold | 0.85 (model-derived) | **0.685** |
| Precision at threshold | — | **85.37%** |
| Recall on same-topic pairs (holdout) | — | **0.2815%** (140/49,734) |
| Conditional false accept | — | **14.63%** |
| Base GCC | 8.70% | **2.50%** |
| Interpolated $q_c$ for mean GCC ≥80% (simulated) | 4.16% | **73.0%** |

> Synthetic similarity statistics are from the V1 pair sample; synthetic GCC/$q_c$ are from the V3 1,000-agent network. Real similarity statistics (including 0.0207%) are over all 2,000 texts and 1,999,000 pairs. Real precision/recall are on the 600-text holdout (179,700 pairs; 49,734 same-topic). Real GCC/$q_c$ are over all 2,000 nodes in a 50-trial simulated network. They are not a controlled head-to-head benchmark; see REPORT_REAL.md §3 and §6 for definitions and denominators.

See [REPORT_REAL.md](REPORT_REAL.md) for definitions and caveats.

---

### Additional real-data findings

- **Dynamic random walk (5% relative noise)**: t=10 joint index invalidation over the initial 2,072 indexed edges **12.64%**; mean cosine between 500 sampled perturbed vectors and their originals **0.9877**.
- **Cross-dimensional linear translation**: at threshold **0.685**, coverage **0.0079%**, conditional conflict **4.35%**; at **0.45**, coverage **0.153%**, conditional conflict **19.92%**.
- **Real percolation simulation**: at threshold 0.685 the graph has **2,107** edges, mean degree **2.11**, and base largest connected component **2.50%**; the interpolated $q_c$ at which mean GCC reaches 80% is **≈73.0%** (about **1,460 / 2,000** simulated translator nodes in a KMeans-20 + random-bridge network).

---

## What this is not

- **Not a proof of P=NP**, nor a claim that “P=NP under isomorphism” has been demonstrated.
- **Not a social theory** or a prediction about real groups/classes.
- **Not a production benchmark**: time is normalized operation steps, not wall-clock.
- **Not a claim that 0.85 is universal**; the real-data section shows the opposite.
- **Not a claim that “translator nodes” are people to manipulate**; it is a network abstraction.
- **Not legal/ethical advice** for deploying AI in schools, militaries, or public services.
- **Not a direct prediction for social or military systems**; no deployment or operational advice is provided.
- **Not a software copyright certificate or registration claim**; see [PATENT_COPYRIGHT_NOTICE.md](PATENT_COPYRIGHT_NOTICE.md).

---

## Limitations

- AG News’ four topic labels are a **coarse proxy** for “same schema”; they are not task-equivalence labels.
- The 96-d / 128-d cross-dimensional setup is a **PCA simulation**, not two real embedding models.
- The percolation setup uses **KMeans 20 clusters + synthetic translator edges**, not a real collaboration network.
- This is not a causal experiment and has no production deployment.
- The 0.85 threshold, 4.16% synthetic q_c, and 73.0% real-data q_c are **conditional on the data and parameters**; do not reuse them as universal constants.
- Raw AG News text is not redistributed; check the dataset license before redistributing it.
- The project is not a proof of P=NP, not a social theory, and not a direct prediction for real groups or military systems.

---

## Repository map

```text
isomorphism_collapse.py             # synthetic V1: verification-cost simulation
isomorphism_collapse_noisy.py       # V2: jitter, pseudo-isomorphism, heavy tails
isomorphism_collapse_v3.py          # V3: random walk, index decay, cross-dim, percolation
v3_real_validation.py               # real-data validation: AG News + MiniLM
REPORT*.md                          # full technical reports
PROJECT_CHARTER.md                  # values, evidence standard, red lines, 90-day plan
docs/                               # methods, limitations, literature, roadmap, FAQ
scripts/make_manifest.py            # SHA-256 manifest generator
EVIDENCE_LEDGER.md                  # dates, tags, hashes, publication records
PATENT_COPYRIGHT_NOTICE.md          # copyright and patent risk notice
ETHICAL_USE.md                      # non-binding ethical expectations
HARNESS_REMEDIATION.md              # compliance remediation report
LICENSE / LICENSE-DOCS              # AGPL-3.0-or-later (code) / CC BY 4.0 (docs)
data/                               # derived metrics and small data samples
figures/                            # publication-quality figures
requirements.txt                    # core synthetic dependencies
requirements-real.txt               # real embedding dependencies
```

---

## Quick start

### Synthetic V1–V3

```bash
cd isomorphism_collapse
pip install -r requirements.txt

python isomorphism_collapse.py --outdir .
python isomorphism_collapse_noisy.py --outdir .
python isomorphism_collapse_v3.py --outdir .
```

### Real-data validation

```bash
pip install -r requirements-real.txt
python v3_real_validation.py
```

The first real-data run downloads AG News and `all-MiniLM-L6-v2` via Hugging Face. If direct access is unavailable:

```bash
# Windows PowerShell
$env:HF_ENDPOINT="https://hf-mirror.com"
python v3_real_validation.py
```

The script caches embeddings under `data/real/` and writes:

- `data/real/real_results.json`
- `figures/fig_real_vs_synthetic.png`
- `figures/fig_real_percolation.png`

---

## Data and model

- **Synthetic**: generated in-code; deterministic seeds; no personal data.
- **Real**: AG News (2,000 texts, 4 topics), encoded with `sentence-transformers/all-MiniLM-L6-v2` (384-d, L2-normalized).
- **Labels**: AG News topic labels are a **coarse proxy** for “same schema”, not a true task-equivalence label.
- **No personal data, no scraped private content, no military data.**

See [data/README.md](data/README.md) for files and licensing notes.

---

## Reproducibility

- Every experiment is seeded.
- `data/real/real_results.json` records the exact metrics.
- All figures are generated from scripts in this repository.
- Negative results are reported, not hidden.
- If a result cannot be reproduced, open an issue with the command, seed, and environment.
- Generate a source/report/figure hash manifest with `python scripts/make_manifest.py` (writes `manifest.json`).

---

## Contributing

We especially welcome:

1. **Another public dataset** with real task labels (not topic proxies).
2. **A second embedding model** (BGE, E5, Chinese models) and threshold-transfer curves.
3. **A real collaboration/teacher/co-authorship network** for percolation.
4. **A real semantic-cache pilot** measuring tokens/GPU-hours, not synthetic steps.
5. **An energy measurement** with CodeCarbon or a power meter.

See [CONTRIBUTING.md](CONTRIBUTING.md) for acceptance criteria and five “good first issues”.

---

## Docs

- [Methods](docs/METHODS.md)
- [Evidence ledger](EVIDENCE_LEDGER.md)
- [Patent/copyright notice](PATENT_COPYRIGHT_NOTICE.md)
- [Ethical use expectations](ETHICAL_USE.md)
- [One-page brief (中文)](docs/ONE_PAGER.md) · [English](docs/ONE_PAGER_EN.md)
- [Limitations](docs/LIMITATIONS.md)
- [Literature map](docs/LITERATURE.md) · [Annotated notes](docs/LITERATURE_NOTES.md)
- [Roadmap](docs/ROADMAP.md)
- [Maintenance handoff](docs/HANDOFF.md)
- [Outreach protocol](docs/OUTREACH.md) · [Email drafts](docs/OUTREACH_EMAILS.md)
- [Pilot options](docs/PILOT_OPTIONS.md) · [Two-week pilot template](docs/PILOT_TEMPLATE.md)
- [AI + peer-led general education pilot](docs/EDU_PILOT_PROPOSAL.md)
- [Education pilot mechanism simulation](REPORT_EDU_SIM.md)
- [FAQ](docs/FAQ.md)
- [Launch post templates](docs/LAUNCH_POST.md)
- [Release notes](RELEASE_NOTES.md)
- [Project charter](PROJECT_CHARTER.md)

---

## Citation

If you use this code or the negative result, cite the repository and the relevant report. `CITATION.cff` records the author and release metadata; keep these consistent with the copyright notice.

---

## License and use

Copyright (C) 2026 谢佳峻. Attribution must be preserved.

- Code: **AGPL-3.0-or-later** (see [LICENSE](LICENSE)).
- Documentation and reports: **CC BY 4.0** (see [LICENSE-DOCS](LICENSE-DOCS)).
- [ETHICAL_USE.md](ETHICAL_USE.md) records the author’s ethical expectations; these are **not additional license conditions**.

> **License history:** the public `v0.3.1` release was published under MIT. The current main branch is AGPL-3.0-or-later for code from the compliance revision onward; prior MIT permissions remain valid and cannot be revoked retroactively. See [EVIDENCE_LEDGER.md](EVIDENCE_LEDGER.md).

No software copyright registration number is claimed; see [PATENT_COPYRIGHT_NOTICE.md](PATENT_COPYRIGHT_NOTICE.md).

---

## Contact

Open a GitHub issue with:

- the command you ran,
- the seed,
- the environment (`python --version`, package versions),
- what you expected vs. what happened.

> **The goal is not to defend a thesis. The goal is to make the claim falsifiable, the failure modes visible, and the tool useful to someone else.**
