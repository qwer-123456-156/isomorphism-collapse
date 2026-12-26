# Strong multilingual candidates (E5-small, BGE-M3) · 2026-12-26

Fixed, pre-registered two-candidate extension of the multilingual control: both candidates are reported whether they work or not (no fishing). Data and original V3 threshold rule unchanged.

## Read

- **Report:** `v3_multilingual_candidates_report_20261226.md`
- **Pre-registration:** `preregistration_multilingual_candidates_20261226.md` (+ sha file)
- **Summaries:** `results/summary_e5small_20261226.json`, `results/summary_bgem3_20261226.json`
- **Common-seed comparison:** `results/common_seed_summary_multilingual_candidates_20261226.json`
- **Provenance:** `data_manifest_multilingual_candidates_20261226.json`

## Run

```powershell
python run_multilingual_candidates.py e5small
python run_multilingual_candidates.py bgem3
python summarize_common_seeds.py
```

Models cache in `../v3_chinese_validation_20261226/hf_cache`.

## Headline results

| Model | AG calibrated | AG recall | AG worst counts | TNEWS calibrated | TNEWS recall | TNEWS worst counts |
|---|---:|---:|---|---:|---:|---|
| E5-small (prefix `query: ` both sides) | 21/21 | 0.514% | SciTech15/Sports6 | 15/21 | 0.295% | Business7/SciTech8 |
| BGE-M3 (no prefix) | 21/21 | 0.360% | SciTech16/Sports5 | 10/21 | 0.032% | Business5/World3/Sports1/SciTech1 |

Across five embedders, AG is calibratable on all 21 seeds for every model; TNEWS only for 3/5 (BGE-zh 17, E5-small 15, BGE-M3 10). Sci/Tech has the lowest mean recall on AG under all five models; its "unique worst in every seed" is not stable (BGE-zh was 11/21). Across all AG models, Sci/Tech is the worst topic in 82/105 seed×model cells. On TNEWS among valid cells, Business 22 vs Sci/Tech 16 of 42.

**Caveats:** E5 thresholds hit the pre-registered grid ceiling 0.90 in 1/21 AG seeds and 7/15 TNEWS seeds (grid was not extended per protocol); BGE-M3's TNEWS cell has only 10 calibrated seeds and avg 19.6 accepted pairs (too sparse for strong topic claims). BGE-M3 initial load failed because its downloaded snapshot missed a tiny pooling config; fetched from the same commit and reran; not a model result. Joint language/data changes remain confounded.
