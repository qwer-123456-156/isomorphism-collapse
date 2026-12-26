# V3 Chinese external validation (TNEWS + BAAI/bge-small-zh-v1.5) · 2026-12-26

Second external validation for V3, changing **both** the corpus (English AG News → Chinese TNEWS) and embedder (MiniLM → BGE-small-zh). It does not modify `isomorphism_collapse/`.

> **Follow-up 2×2 control (post-hoc):** `../v3_2x2_control_20261226/v3_2x2_control_report_20261226.md` — AG+BGE shows Sci/Tech uniquely-worst is embedder-sensitive (21→11 of 21 seeds); TNEWS+MiniLM fails calibration 0/21 (max train precision ~41%).

## Run

```powershell
python run_chinese_validation.py
```

- Requires existing `.v3deps` (numpy, sklearn, torch, transformers, sentence-transformers); model snapshot is already in `hf_cache/`.
- Script first verifies the pre-registration SHA-256; it then samples TNEWS, encodes 2,000 texts with CPU BGE-small-zh, runs the original V3 calibration functions on 21 splits.
- Wall time here: ~20–30 s after the model is cached.

## Read first

- **Results report:** `v3_chinese_validation_report_20261226.md`
- **Pre-registration:** `preregistration_chinese_tnews_bge_20261226.md` (+ `preregistration_chinese_sha256.txt`)
- **Summary:** `results/zh_summary_20261226.json`
- **Provenance:** `data_manifest_20261226.json`

## Data/licence caution

TNEWS is a public research benchmark (CLUE; Google Storage URL in the manifest). **Its licence is not known/declared** in the package or TFDS (TFDS says “no known license”). Raw TNEWS sentences and the sample CSV/embedding files stay **local**; do not redistribute raw text or derived sentence-level datasets. This report/public deliverable only provides aggregate metrics, hashes and code. If this matters for publication, get permission/clarify licence first or choose a CC-licensed corpus.

## Key scope

- TNEWS four classes: `news_world`, `news_sports`, `news_finance`, `news_tech`; all duplicate-normalized train sentences removed globally; 500 unique texts per class sampled with seed 20261226 (n=2000).
- Model: `BAAI/bge-small-zh-v1.5`, MIT, snapshot commit `7999e1d3359715c523056ef9478215996d62a620`, dim 512.
- 21 splits: 0–19 and 42, same original V3 threshold rule (`train precision≥0.80 and TP≥50`, first on 0.05–0.90 grid). **4 splits (3,6,12,14) cannot find such a threshold; recorded as failures, not replaced.** Main table has n=17.
- Joint change of data+model: cannot attribute any difference to one factor. Also class balance/text length/language changed; these are external-validity confounds.
- Results: core “low same-topic recall despite training precision target” replicated on the 17 calibrated seeds (recall mean 0.345%); **Sci/Tech uniquely worst did NOT replicate** (Business 10/17 worst vs Sci/Tech 7/17, means 0.240% vs 0.227%); **within-topic length recall gradient exists** (unlike AG); **no dramatic audit starvation** (B10 has Business–Sci/Tech 9.27%<10 but flips at B30/50).
