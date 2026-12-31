# Run amendments

This directory records the only post-freeze changes or operational retries:

1. [AMENDMENT_01_KIMI_TEMPERATURE.md](AMENDMENT_01_KIMI_TEMPERATURE.md) / [amendment_01.json](amendment_01.json) — Moonshot rejected temperature 0.8; Kimi K3.1 Pro uses 1.0. No result-driven change.
2. [EXECUTION_NOTE_02_GEMMA_ACCESS.md](EXECUTION_NOTE_02_GEMMA_ACCESS.md) / [gemma_access_failed_call.json](gemma_access_failed_call.json) — local dependency read permission blocked before model inference; archived and retried under the original frozen prompt/parameters.
3. [ERRATUM_03_MANIFEST_ACTUAL_GENERATOR_COUNT.md](ERRATUM_03_MANIFEST_ACTUAL_GENERATOR_COUNT.md) — wording correction: one local generator (Gemma) and two hosted API generators (Kimi, Qwen).

No task, test split, candidate-pool rule, selector, seed, endpoint, or budget cap was changed.

