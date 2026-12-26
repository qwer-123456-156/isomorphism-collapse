# V3 multilingual-control (post-hoc) · 2026-12-26

> **Next fixed candidates:** `../v3_multilingual_candidates_20261226/v3_multilingual_candidates_report_20261226.md` (E5-small and BGE-M3). E5 calibrates AG21/TNEWS15; BGE-M3 AG21/TNEWS10. With both, Sci/Tech is the AG lowest-mean topic, but its seed-level dominance varies with the embedder.

Same genuinely multilingual model on both datasets: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384d, Apache-2.0, snapshot `e8f8c211…`), applied to AG News 2000 and TNEWS 2000 with the original V3 21-seed threshold protocol.

## Read

- **Report:** `v3_multilingual_control_report_20261226.md`
- **Pre-registration:** `preregistration_multilingual_control_20261226.md` (+ `preregistration_multilingual_sha256.txt`)
- **Summary:** `results/summary_multilingual_20261226.json`
- **Provenance:** `data_manifest_multilingual_20261226.json`

## Run

```powershell
python run_multilingual_control.py
```

Runtime after embeddings exist: ~10 s; first encoding is slower.

## One-paragraph result

- **AG News:** 21/21 calibrated; precision mean 78.93%, recall 0.391%, threshold 0.565–0.695; 12/21 precision<80; **Sci/Tech lowest in 19/21 seeds** (Sports 2). Looks almost identical to original MiniLM (SciTech worst 21/21, recall 0.410%).
- **TNEWS:** **0/21 calibrated**; max train precision at TP>=50 only 62.86–70.85% (mean 66.43%). No primary metrics; no same-model cross-dataset comparison possible.
- So "multilingual support" does **not** imply topic-discriminative embeddings suited to our thresholding; only BGE-small-zh calibrates TNEWS among the models tried. We did not fish further models.
