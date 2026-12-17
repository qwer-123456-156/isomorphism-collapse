# Contributing

This project is a small, reproducible research testbed, not a product. Contributions are welcome if they make a claim **more falsifiable**, a result **more reproducible**, or a failure mode **more visible**.

## Ground rules

1. **No overclaiming.** Do not write “proves P=NP”, “solves alignment”, or “predicts social collapse”.
2. **No sensitive data.** No personal data, school/medical/military data, or scraped private content.
3. **Negative results are welcome.** A failed replication or a boundary condition is a contribution.
4. **Report conditional metrics.** Precision alone is not enough; report coverage, conditional false acceptance, and the denominator.
5. **Keep the public repo neutral.** Use “heterogeneous agents / cross-schema / cross-domain”, not real group or class labels.

## Five good first issues

**Not technical, or unsure where to start?** You can open an issue titled `Reader question: ...` and quote the sentence or number you did not understand. Asking what a term means is a contribution: if a newcomer cannot understand a claim, the problem is in the explanation. First-time readers do not need to propose code.

### 1. Add a second real dataset with task labels

- Candidate: 20 Newsgroups, DBpedia-14, MMLU, a public course-question dataset.
- Requirements: license-compatible, reproducible download, no personal data.
- Deliverable: `v3_real_validation_<dataset>.py`, `data/<dataset>/README.md`, a threshold/coverage table.

### 2. Add a second embedding model

- Candidate: `BAAI/bge-small-en-v1.5`, `intfloat/e5-small-v2`, a Chinese embedding model.
- Deliverable: threshold-transfer curve across two models; report where the threshold breaks.
- Acceptance: same 2,000 texts, same split, same metrics.

### 3. Implement a proper calibration curve

- Current repo has a simple precision-target threshold.
- Add: precision–recall–coverage curves, bootstrap confidence intervals, calibration by topic/domain.
- Acceptance: one figure + one CSV + a short methods note.

### 4. Replace KMeans bridges with a real network

- Current percolation uses KMeans clusters + synthetic translator edges.
- Replace with a real co-authorship, teacher-collaboration, or open-source contribution network.
- Acceptance: nodes/edges documented, q_c reported with confidence intervals.

### 5. Measure real energy, not normalized steps

- Use CodeCarbon, a wall-power meter, or cloud billing data.
- Report J/task, kWh/1k tasks, and CO2e with grid-intensity assumptions.
- Acceptance: measurement method, hardware, and uncertainty documented.

## Development

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-real.txt   # only if working on real embeddings
```

- Python 3.10+.
- Keep functions small and deterministic where possible.
- Use seeds; log them in the output JSON.
- Do not commit large caches, model weights, or raw datasets.

## Pull request checklist

- [ ] The change has a clear research question or bug.
- [ ] The command to reproduce is in the PR description.
- [ ] Outputs are saved under `data/` or `figures/` and documented.
- [ ] No sensitive data or credentials.
- [ ] Limitations are updated if the claim changes.
- [ ] The PR does not add a new “V4” layer without a real-data justification.

## Reporting a problem

Open an issue with:

- command,
- seed,
- Python/package versions,
- expected vs. observed,
- a minimal example if possible.

## Code of conduct

Be rigorous, be kind, and attack claims rather than people. People who disagree with the interpretation are useful collaborators, not enemies.
