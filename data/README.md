# Data

This repository distinguishes **derived metrics** from **raw third-party data**.

## Synthetic data

Generated deterministically by the scripts:

- `data/pairs.csv` — V1-multiagent pair-level sample
- `data/results.json` — V1-multiagent summary
- `data/noise_*.csv` — V2 contamination experiments
- `data/v3_*.csv` — V3 dynamics / percolation / energy
- `data/real/real_results.json` — real-data metrics

These are safe to redistribute; they contain no personal data.

## Real data (AG News)

- Source: AG News, via Hugging Face `datasets` (`ag_news`).
- Citation: Zhang, Zhao & LeCun (2015), *Character-level convolutional networks for text classification*.
- The 2,000 texts and 100 anchors are used for research validation.
- **Before redistributing raw AG News text, check the dataset card/license.** If the license is unclear, redistribute only:
  - the download script (`v3_real_validation.py`),
  - derived embeddings/metrics,
  - or a small sample with attribution.

The repository's `.gitignore` excludes the raw CSV and embedding files by default. To regenerate:

```bash
python v3_real_validation.py
```

The script downloads AG News and `all-MiniLM-L6-v2` via Hugging Face, then caches under `data/real/`.

## Files

| File | Description |
|---|---|
| `real/real_results.json` | full metrics, threshold, dynamic, cross-dim, percolation |
| `real/real_threshold_curve.csv` | precision/recall vs threshold |
| `real/real_dynamic.csv` | index invalidation over 10 steps |
| `real/real_percolation_curve.csv` | GCC vs translator density q |
| `real/agnews_2000.csv` | raw texts (excluded by default; check license) |
| `real/embeddings_384.npy` | MiniLM embeddings (excluded by default) |

## Privacy

No personal data, school records, medical records, military data, or scraped private content are included. If you add a dataset, document its license, consent, and redistribution terms.
