# Methods

This document describes the operational model behind the repository. It is a **simulation / evaluation testbed**, not a trained neural network and not a theory of society.

## 1. Synthetic V1-multiagent: verification-cost model

For agents $i,j$ with L2-normalized feature vectors $x_i,x_j$:

$$
s_{ij}=\cos(x_i,x_j),\qquad q_{ij}=\max(0,1-s_{ij}).
$$

A shared mapping certificate is retrieved by cosine LSH. If retrieved and schema-consistent (`z=1`), verification is polynomial:

$$
T_{\text{map}}=c_0+c_1n+n^2(1+\kappa q).
$$

If not (`z=0`), the verifier searches a residual alignment space:

$$
T_{\text{search}}=c_0+c_1n+n^2\,2^{H_0nq}.
$$

Observed cost:

$$
T=\begin{cases}
T_{\text{map}},&z=1,\\
\min(T_{\text{search}},B),&z=0.
\end{cases}
$$

The timeout boundary satisfies:

$$
s_c(n)=1-\frac{\log_2(B/n^2)}{H_0n}.
$$

With $n=128$, $B=2\times10^6$, $H_0=0.35$, $s_c\approx0.845$. This is why the synthetic model uses 0.85. **It is not a universal threshold.**

## 2. V2: contamination

- **Feature jitter**: additive Gaussian noise with $\sigma=0.05$ per coordinate; optional averaging over $m$ observations.
- **Pseudo-isomorphic agents**: 5% of agents placed near a target schema with cosine ≈0.90 but a different latent label.
- **Heavy tails**: Pareto family sizes + Beta fidelity.
- **Certificate checks**: $k$ independent checks; true mapping pass rate $p_{\text{true}}$, adversarial pass rate $p_{\text{adv}}$.

A false accept is an accepted certificate with a different latent schema. A false reject is a valid certificate rejected by checks.

## 3. V3: dynamics, cross-dimension, percolation

### Dynamics

Latent beliefs follow a relative random walk:

$$
z_i(t+1)=\operatorname{normalize}\left(z_i(t)+\sigma_{rw}\frac{\epsilon_i(t)}{\|\epsilon_i(t)\|}\right).
$$

Index invalidation at time $t$:

$$
\text{Invalidation}(t)=1-\frac{\#\{\text{initially indexed edges still valid at }t\}}{\#\{\text{initially indexed edges}\}}.
$$

### Cross-dimensional translation

A 96-d group and a 128-d group are simulated by PCA projection of real embeddings. A linear map $T$ is fit on paired anchors:

$$
T=\arg\min_T\|A_{\text{anchor}}T-B_{\text{anchor}}\|_F^2.
$$

Coverage = fraction of same-label pairs with translated cosine ≥ threshold. Conditional conflict = fraction of accepted cross pairs with different labels.

### Percolation

Nodes are agents; edges are high-similarity pairs. A fraction $q$ of nodes act as translators, each adding a validated cross-cluster edge. GCC is the largest connected component. $q_c$ is the smallest $q$ with GCC ≥ 80%.

## 4. Real-data validation

- Dataset: AG News, 2,000 texts, 4 topics.
- Embedding: `all-MiniLM-L6-v2`, 384-d, L2-normalized.
- Labels: AG News topic used as a **coarse proxy** for same-schema.
- Split: stratified 70/30 train/test.
- Threshold: smallest training threshold with precision ≥ 0.80 and at least 50 true positives.
- Metrics: precision, coverage/recall, conditional false acceptance, overall false acceptance.
- Dynamic: 5% relative Gaussian noise per step, 10 steps, LSH 32 tables × 8 bits.
- Cross-dimension: PCA 96/128, 100 anchors.
- Percolation: threshold from calibration, KMeans-20 bridge topology, 50 trials, bridge success 0.85.

## 5. Units and caveats

- Time is **normalized operation steps**, not wall-clock.
- Energy assumes 0.1 J/step and 0.581 kgCO2/kWh; these are illustrative, not measured.
- The real-data A/B split is a **simulation of dimensional difference**, not two real embedding models.
- The AG News topic label is not a true task-schema label.
- See `docs/LIMITATIONS.md` for the full list.
