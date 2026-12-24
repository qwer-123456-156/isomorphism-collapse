# Release notes — v0.3.1 public

**Date:** 2026-12-14  
**Status:** research prototype; no production service or deployment. Reader-guide update 2026-12-17; documentation/audit correction 2026-12-18; no experimental claims changed.

> **License history:** v0.3.1 was released under MIT. The current main branch is AGPL-3.0-or-later for code; prior MIT permissions remain valid. See `EVIDENCE_LEDGER.md`.

## 2026-12-24 — audit corrections, versioned evidence added

The old results/data remain as history; new corrected variants were added alongside them (see the updated reports for links and denominators):

- V3: true-schema graph (same latent family on every edge) gives base GCC 8.30%, 69 connected components, q_c 6.71%; old observed-similarity graph was 8.70%/20 components/4.16%. Code added: `isomorphism_collapse_v3_trueschema.py`; evidence: `data/v3_*_trueschema.*`, `figures/fig7_percolation_trueschema.png`.
- V1: 95% CIs now use an agent-cluster bootstrap: mean-drop CI [97.12%, 98.83%], median [99.06%, 99.23%]. Code: `v1_cluster_bootstrap.py`; evidence: `data/v1_cluster_bootstrap_*`.
- V1-interface: added an internal-FAR stop gate (5%, ≥20 pseudo attempts); 32/32 pseudo=5% verifier groups stop early; old full-run numbers stay as history. Code: `v1_interface_sim/run_v1_interface_sim_internal_far.py`; evidence: `v1_interface_sim/results_internal_far/`.
- V2: recomputed `false_reject`: candidate-check-failure 1.018→2.313%, same-schema total miss 2.550→3.825%. Code: `noise_false_reject_recalc.py`; evidence: `data/noise_false_reject_recalculated.csv`.

`manifest.json` and its `.sha256` were regenerated for this set. The new scripts write versioned names only; do not use the frozen old data JSON as if it were the updated value.

## What is included

- Synthetic experiments V1-multiagent, V1-interface, V2 and V3: code and reports.
- Real-data validation: AG News + MiniLM; negative result.
- Education pilot proposal and theoretical mechanism simulation.
- Public README, project charter, methods, limitations, FAQ, literature map, outreach templates, pilot options.
- Figures and derived metrics.
- Licenses and citation metadata.

## What is intentionally excluded

- Raw AG News texts and embeddings (redistribution/license caution; download script is included).
- Model caches, package caches, virtual environments, logs.
- Personal, military, school, medical, or other sensitive data.
- Private drafts, private correspondence, and internal notes.

## Naming changes for public release

To avoid misreading synthetic variables as empirical claims:

- The A/B groups are described as **96-d / 128-d synthetic groups**, not as real social classes.
- The “绝密” label was removed from public reports.
- “P=NP” appears only as an explicit disclaimer that this work is **not** a proof.

## How to read

Start with:

1. `README.md` — one-sentence finding and quick start.
2. `docs/ONE_PAGER_EN.md` — one-page summary for reviewers.
3. `REPORT_REAL.md` — the real-data negative result.
4. `docs/LIMITATIONS.md` — what the work cannot support.

## What would be a useful contribution

- A real dataset with independent task labels.
- A second embedding model and threshold-transfer curve.
- A real collaboration/teacher network for percolation.
- A measured semantic-cache or classroom pilot.
- A negative replication.

## Citation

`CITATION.cff` includes the repository URL and author/date placeholders; update them if needed.

## License

Code: AGPL-3.0-or-later. Documentation/reports: CC BY 4.0.
