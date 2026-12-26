# V3 post-hoc 2×2 control: data × embedding · 2026-12-26

> **Follow-up multilingual control:** `../v3_multilingual_control_20261226/v3_multilingual_control_report_20261226.md` — AG+multilingual calibrates (Sci/Tech worst 19/21) but TNEWS+multilingual is 0/21 calibrated; the model×data control is still incomplete.

**Post-hoc** completion of the 2×2 table: fill `AG+BGE-small-zh` and `TNEWS+MiniLM`; reuse `AG+MiniLM` (original) and `TNEWS+BGE` (Chinese validation).

## Read

- **Report:** `v3_2x2_control_report_20261226.md`
- **Pre-registration:** `preregistration_2x2_20261226.md` (+ sha file)
- **Summary:** `results/summary_4cells_20261226.json`
- **Provenance:** `data_manifest_2x2_20261226.json`

## Run

```powershell
python run_2x2_controls.py
```

- Checks pre-registration SHA first.
- The two missing embeddings exist in `data/` after the first run; reuse them on rerun. No original V3 files modified.
- Model cache is `../v3_chinese_validation_20261226/hf_cache` (BGE + MiniLM).
- Runtime after embeddings exist: ~15 s; first run encoding both new cells: ~40 s.

## Results in one breath

| cell | calibrated | recall mean | worst-topic counts |
|---|---:|---:|---|
| AG+MiniLM | 21/21 | 0.410% | Sci/Tech 21 |
| AG+BGE-zh | 21/21 | 0.333% | Sci/Tech 11, Sports 10 |
| TNEWS+MiniLM | **0/21** (max train precision 39–43%) | — | — |
| TNEWS+BGE-zh | 17/21 | 0.345% | Business 10, Sci/Tech 7 |

- **Low recall / unstable 80%-threshold** persists in all three valid cells.
- **Sci/Tech uniquely worst** is embedder-sensitive: on the same AG data it changes from 21/21 under MiniLM to 11/21 under BGE.
- **No complete 2×2**: TNEWS+MiniLM fails calibration entirely (English-only MiniLM on Chinese texts); common calibrated seeds across four cells = empty.
- Joint language/data/model changes remain confounded; not causal. Next useful control: one genuinely multilingual embedder on both datasets.
