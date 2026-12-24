# Maintenance handoff

**Status:** research prototype `v0.3.1`; no new experiments in the 2026-12-17/18 documentation and audit revision cycle. This file keeps the project resumable without losing the evidence trail.

## What is done

- Synthetic V1-multiagent, V1-interface, V2 and V3 code and reports.
- Real-data validation: AG News + MiniLM; negative result.
- Public README, charter, one-pager, outreach emails, pilot options.
- Education pilot proposal and theoretical mechanism simulation.
- Reproducible metrics under `data/` and figures under `figures/`.

## What is intentionally not done

- No new 2-week pilot in the current cycle.
- No V4 synthetic layer.
- No advisor commitment the project cannot honor while paused.
- No publication claiming P=NP or social prediction.

## Handoff note for a future collaborator

The most useful next step is **not** another synthetic model. It is:

1. a public dataset with real task labels (not topic proxies);
2. a second embedding model and a threshold-transfer curve;
3. a real collaboration network for percolation;
4. a measured energy/cost experiment.

The current negative result is the starting point: **0.85 does not transfer; high precision means low coverage; real high-similarity graphs are fragmented.**

## If work resumes

- Resume with the repo, not from memory.
- Read `README.md` and rerun the quick-start commands.
- Choose one domain: physics education, public-service FAQ, code retrieval, or the AI+peer general-education pilot in `docs/EDU_PILOT_PROPOSAL.md`.
- Recalibrate thresholds; do not reuse 0.85.
- Rebuild the collaboration network with real edges.
- Ask for criticism before asking for endorsement.

## Maintenance rules

- Keep the public repo neutral: use “heterogeneous agents / cross-schema / cross-domain”.
- No personal, school, medical, or other sensitive data.
- Do not add a V4 synthetic layer without real-data justification.
- Update limitations whenever a claim changes.
- Report negative results, including failed replications.

## Minimum maintenance (optional)

- 1–2 hours/week: read one paper or one chapter; write 5 bullet notes.
- Keep a private list of open questions, not answers about private systems.
- 2–3 times/year: contact one mentor with a short update; do not ask for favors.

## Six-month catch-up

1. Month 1: refresh Python, NumPy, PyTorch basics; rerun the public repo.
2. Month 2: read 10 recent papers in evaluation/retrieval; write a 1-page gap note.
3. Month 3: one real-data project with public data; no synthetic V4.
4. Month 4: rebuild two mentor relationships; ask for criticism.
5. Month 5: apply to graduate school / relevant technical roles / teaching roles.
6. Month 6: publish a small negative result or tool; do not overclaim.

The field will have changed. The durable assets are: evaluation judgment, statistics, systems thinking, domain knowledge, writing, and the ability to learn quickly.
