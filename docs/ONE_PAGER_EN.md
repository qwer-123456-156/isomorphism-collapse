# One-page brief (English)

## When does similarity reduce verification cost?

**A synthetic + real-data stress test of “isomorphism collapse”.**

### Problem

AI systems increasingly reuse answers, caches, indexes, and agent states when two inputs “look similar”. But high cosine similarity is not schema equivalence. When does similarity actually reduce verification cost, and when does it produce cheap but wrong acceptance?

### Method

- **Synthetic testbed**: 1,000 agents, 96-d features, LSH-retrieved mapping certificates, polynomial verification vs. exponential alignment search.
- **Contamination**: 5% feature jitter, 5% pseudo-isomorphic agents, heavy-tailed similarity.
- **Dynamics**: random-walk belief drift; edge-level LSH index invalidation.
- **Cross-dimensional simulation**: 96-d/128-d PCA projection with anchor-based linear translation.
- **Real data**: 2,000 AG News texts, `all-MiniLM-L6-v2` (384-d), stratified train/test threshold calibration.

### Three findings

1. **The 0.85 threshold does not transfer.**  
   Synthetic data: 35.4% of pairs have cosine ≥0.85. Real AG News + MiniLM: **0.0207%**.

2. **High precision can mean almost no coverage.**  
   At a calibrated threshold of 0.685: precision **85.4%**, coverage **0.28%**, conditional false acceptance **14.63%**.

3. **Real consensus graphs are fragmented.**  
   Base GCC **2.5%**; reaching 80% consensus requires **q_c ≈ 73%** translator nodes. Cross-dimensional translation coverage is **0.0079%** at the calibrated threshold.

### Why it matters

Semantic caches, RAG, agent handoff, and public-service AI all depend on “similar enough” decisions. If the high-confidence regime covers only 0.28% of pairs, the economics and the error profile are very different from synthetic benchmarks. We need **calibrated thresholds, conditional error rates, index maintenance, and translation coverage** — not a universal cosine cutoff.

### What I am asking for

Not endorsement. A 20-minute critique of one question:

> Is the calibration/coverage analysis methodologically sound? Which baseline or paper should I read next?

### Limitations

- AG News topic labels are a coarse proxy for “same schema”.
- The 96/128-d split is a PCA simulation, not two real embedding models.
- “5% noise” is relative vector norm per step.
- Percolation uses a KMeans-20 bridge topology.
- Energy estimates are illustrative, not measured.
- This is **not** a proof of P=NP or a prediction about real social groups.

### Links

- Repository: [`README.md`](../README.md)
- Real-data report: [`REPORT_REAL.md`](../REPORT_REAL.md)
- Figures: [`fig_real_vs_synthetic.png`](../figures/fig_real_vs_synthetic.png), [`fig_real_percolation.png`](../figures/fig_real_percolation.png)
- Methods: [`METHODS.md`](METHODS.md)
- Limitations: [`LIMITATIONS.md`](LIMITATIONS.md)

> **One sentence:** similarity is not schema equivalence; synthetic thresholds must be recalibrated, and real high-similarity networks are much more fragmented than the synthetic model suggests.
