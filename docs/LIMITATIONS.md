# Limitations

This repository is deliberately explicit about what it cannot support.

## 1. Synthetic → real transfer

- The synthetic 0.85 threshold is a **model-derived boundary**, not a universal law.
- On AG News + MiniLM, only 0.0207% of pairs exceed 0.85; the calibrated threshold is 0.685.
- Do not cite the synthetic 98%/99% cost reduction as a real-world production result.

## 2. Labels

- AG News has 4 topic labels. “Same topic” is a **coarse proxy** for “same schema”.
- Topic labels do not capture task equivalence, verification rules, or causal structure.
- A real study needs human task labels and inter-annotator agreement.

## 3. Cross-dimensional simulation

- The 96-d/128-d A/B split is a PCA projection of a single 384-d embedding model.
- It is **not** two real embedding models and not a real cross-lingual/cross-modal setting.
- The linear translation is a baseline; nonlinear/optimal-transport alignment may change coverage and conflict.

## 4. Noise model

- “5% noise” is interpreted as 5% of vector norm per step, not 5% per coordinate.
- Per-coordinate 5% in 384-d would be a much larger perturbation and would destroy most similarities.
- Real belief drift is not Gaussian; it is event-driven, strategic, and correlated.

## 5. Network model

- The percolation graph uses a high-similarity threshold and KMeans-20 translator topology.
- Real collaboration networks have hierarchy, community structure, directed edges, and power asymmetries.
- $q_c\approx73\%$ is a property of this graph construction, not a universal social constant.

## 6. Energy and carbon

- 0.1 J/step and 0.581 kgCO2/kWh are illustrative assumptions.
- Real energy depends on hardware, batching, cooling, network, and grid intensity.
- No GPU/cloud billing data were measured.

## 7. Causality

- The experiments are simulations and observational analyses, not randomized controlled trials.
- Ablations show mechanism sensitivity, not causal effects in real institutions.

## 8. Political/social claims

- The repository does **not** predict class conflict, social collapse, or the inevitability of any political system.
- “Translator nodes” are a network abstraction, not a prescription for manipulating people.
- Any public deployment requires ethics review, consent, appeal mechanisms, and legal compliance.

## 9. What would falsify the current claims

- A dataset where a fixed 0.85 threshold transfers across models/domains with high coverage and low conditional error.
- A real high-similarity network that percolates at very low translator density without synthetic bridges.
- A cross-dimensional mapping that achieves high coverage and low conflict without task-specific training.
- A measured energy saving that survives index maintenance and false-accept costs.

If you find one, open an issue. That is the point.
