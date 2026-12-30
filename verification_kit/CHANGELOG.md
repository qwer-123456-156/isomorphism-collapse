# Changelog

## 0.1.1 — 2026-12-30

- Fix single-item JSONL/JSON input parsing (a one-line item file was misread as a wrapper object).
- Add a regression test for single-item JSONL and single-item JSON object inputs.

## 0.1.0 — 2026-12-30

- Initial pilot infrastructure: blinded job builder, strict response validation, cross-order consensus analysis, pairwise agreement, task-level summaries, A-item counterexample export, SHA-256 manifest.
- Standard-library-only CLI: `python -m verifykit build|validate|analyze|manifest`.
- Human pilot protocol draft and CSV review form.
- Synthetic smoke demo and read-only compatibility check against the published 19-item gate-leak review.
- Explicitly not included: model calls, candidate-code execution, hidden-test execution, human recruitment, or automatic truth adjudication.
