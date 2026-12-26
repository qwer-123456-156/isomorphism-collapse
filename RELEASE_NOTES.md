# Release notes — v0.3.1 public

**Date:** 2026-12-14  
**Status:** research prototype; no production service or deployment. Reader-guide update 2026-12-17; documentation/audit correction 2026-12-18; external-validation addendum 2026-12-26.

> **License history:** v0.3.1 was released under MIT. The current main branch is AGPL-3.0-or-later for code; prior MIT permissions remain valid. See `EVIDENCE_LEDGER.md`.

## 2026-12-26 — external-validation addendum (exploratory)

Added `v3_external_validations_20261226/` with five reports, their preregistration records (where applicable), summary tables and frozen analysis scripts. No existing 12-24 claim was silently rewritten; new evidence qualifies its generality.

- **Audit visibility**: with the seed-42 threshold protocol, same-topic recall is lowest for Sci/Tech in 21/21 original splits (mean 0.207%); it is still lowest in 19/20 new splits (43–62). Within-topic length standardisation leaves the topic gap unchanged. A heuristic review-budget simulation (lowest-cosine accepted pairs first) shows some type-level below-budget signals but is exploratory, not a proof of audit starvation.
- **Chinese TNEWS + bge-small-zh**: only 17/21 splits calibrate (4 have no threshold meeting training precision≥0.80 and TP≥50). Among calibrated splits, mean held-out precision is 78.29% and same-topic recall 0.345%. Sci/Tech is not uniquely worst (Business 10, Sci/Tech 7 of 17); World/Sports are higher.
- **Five-embedder synthesis**: under five embedders (MiniLM, BGE-zh, paraphrase-multilingual-MiniLM, E5-small, BGE-M3), AG News is calibratable on all 21 splits for every model and mean same-topic recall is only 0.333–0.514%. TNEWS calibrates for only three of five (17, 15, 10 splits). Sci/Tech has the lowest mean recall on AG under all five, but its seed-level "unique worst" status varies (21/21, 11/21, 19/21, 15/21, 16/21). On TNEWS, Business is most often worst (22 of 42 calibrated seed×model cells vs Sci/Tech 16). Sci/Tech is therefore not a cross-corpus universal.
- **Limits recorded with the data**: E5 thresholds hit the pre-registered 0.90 grid ceiling in 1/21 AG and 7/15 TNEWS splits; BGE-M3 TNEWS has only 10 calibrated splits and 19.6 accepted pairs on average; E5-small adds the official `query: ` prefix to both sides; "multilingual" does not imply topic-discriminative. No raw TNEWS text, embeddings or model caches are redistributed (TNEWS is a public benchmark with unknown/no declared license).
- **Data-access follow-up**: added `v3_external_validations_20261226/DATA_ACCESS.md` and a stdlib `recreate_tnews_sample.py` helper (verified to rebuild the frozen sample SHA-256) with model commits, weight/embedding hashes and the full rerun order. Corrected the TNEWS `duplicate_groups` provenance field from 27 to **2097** (27 was the count of distinct repeated-frequency values); no sample/result metrics changed.
- **Minimal user-facing pair-screen demo**: `v3_pair_screen_20261226/screen.py` (with README, requirements and CSV templates). It takes a small labeled calibration CSV and an unlabeled pair CSV, embeds with a chosen SentenceTransformer model, picks a threshold only on a held-out calibration-fit split, reports held-out calibration precision/recall, and writes `accept/review/reject` decisions. Requires labels and works only as a similarity screen, not a truth checker. Smoke-tested locally on TNEWS pairs (not a new validation); raw smoke inputs are not included.
- **Offline relation-decomposer web app:** `v3_pair_screen_20261226/relation_app/` — a no-install single-page judgement card that asks three user-answered questions (same issue? same angle? same/opposite direction?) and returns one of five relations: same-angle paraphrase, same-angle conflict, same-issue different-angle, different issue, or cannot judge. It is deliberately manual/structured (no LLM claim) and stores history only in the browser. Includes JS logic tests, a headless-Edge interaction check, and a mobile preview.

`manifest.json` and its `.sha256` were regenerated for this addendum. The initial audit-visibility screen was exploratory; the later seed-43–62, Chinese, 2×2 and multilingual checks have frozen pre-registration hashes in their subdirectories. They are post-hoc controls, not independent confirmatory trials.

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
