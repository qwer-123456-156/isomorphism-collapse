# Release notes — v0.3.1 public

**Date:** 2026-12-14  
**Status:** research prototype; no production service or deployment. Reader-guide update 2026-12-17; no experimental claims changed.

> **License history:** v0.3.1 was released under MIT. The current main branch is AGPL-3.0-or-later for code; prior MIT permissions remain valid. See `EVIDENCE_LEDGER.md`.

## What is included

- Synthetic V1–V3 code and reports.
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
