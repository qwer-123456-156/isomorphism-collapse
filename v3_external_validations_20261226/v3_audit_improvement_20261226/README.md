# V3 audit visibility analysis · 2026-12-26

> **Second external validation (Chinese TNEWS + BGE-small-zh):** `../v3_chinese_validation_20261226/v3_chinese_validation_report_20261226.md` — joint dataset+embedder change; Sci/Tech uniquely-worst did not replicate; 4/21 splits could not calibrate; core low-recall pattern persisted among the 17 calibrated splits.

Independent, read-only analysis over the original V3 real-data validation. **It does not modify `isomorphism_collapse/` or any core hash.**

## Run

```powershell
python run_analysis.py
# then: python run_followup.py
```

- Python 3.12 bundled runtime + the existing `.v3deps` (numpy / scikit-learn) and `isomorphism_collapse/v3_real_validation.py`.
- Reads `isomorphism_collapse/data/real/{agnews_2000.csv,embeddings_384.npy}` (sha256 in summary). No network, no new data, no retraining.
- Wall time here: ~10–15 s.

## Files

- `preregistration_new_seeds_43_62_20261226.md` — 冻结的新 seeds 预注册（hash `preregistration_sha256.txt`）。
- `run_followup.py` — 预注册复核脚本（先验证预注册 SHA，再跑 seeds 43–62）；exit 0。
- `v3_audit_followup_report_20261226.md` — 新 seeds 43–62 的预注册检验：H1/H2 复现，H3 仅弱过线。
- `results/followup_summary_20261226.json`、`results/followup_*_20261226.csv` — 跟进数据。
- `results/v3_seed_metrics_20261226.csv` — 21-seed thresholds, accepted counts, TP/FP/FN/TN, precision, recall, worst-topic.
- `results/v3_topic_recall_by_seed_20261226.csv` — same-topic recall by the 4 AG News topics per seed.
- `results/v3_length_recall_by_seed_20261226.csv` — 4 length quartiles (mean word count of the two documents; global quantile edges 32.5/38.5/45); same-topic recall plus cross-topic false-accept rate per seed.
- `results/v3_cross_topic_far_by_seed_20261226.csv` — all six unordered cross-topic label-pair false-accept rates per seed.
- `results/v3_review_budget_by_seed_20261226.csv` — exploratory review simulation: seed × budget × type.
- `results/v3_review_budget_pooled_20261226.csv` — descriptive pooled view (events overlap; not independent).
- `results/v3_audit_summary_20261226.json` — all summary numbers, definitions, input sha256, reproduction check.

## What this analysis is (and isn't)

**It is:** a diagnostic against the *same* V3 labels, same split, same threshold calibration, adding group/slice reporting and one budgeted-review thought experiment.

**It is not:**
- an independent validation of the AG News “same topic” proxy;
- a new trained model or a measure of real human welfare;
- proof that a topic or text length “causes” lower recall;
- a real human-audit experiment (the review budget is simulated using cosine margin only);
- causal evidence: the 21 splits overlap, so “events across seeds” are not independent samples.

## Key limits for the review simulation

- Only **accepted pairs** are candidates for review. Budget B is a fraction of accepted pairs.
- Policy = lowest cosine similarity among accepted (closest to threshold) first. This is a plausible heuristic, **not** the likelihood-ratio score or an optimal monitor from the paper.
- Violation type = unordered pair of true AG News labels among false accepts (4 of 6 types occur; 2 types have zero observations).
- Random expectation: uniform random review gives each type D_t = B. The comparison is descriptive; no p-values because events overlap.
- Type is not a social group. `Sci/Tech` etc. are corpus topics, not “vulnerable people”; no fairness/consumer-harm claim.

## Reproduction check

Our rerun from the original `v3_real_validation.py` matches the previously published 21-seed ranges: threshold 0.58–0.73; precision 72.25–85.37%; same-topic recall 0.205–0.581%; 13/21 precision below 80%; accepted 122–400. See `reproduction_check_vs_published_21_seed_ranges` in the summary.
