# -*- coding: utf-8 -*-
"""Re-run the original V1 synthetic grid over 40 RNG seeds for calibration.

This only calls the existing ``run_v1_interface_sim`` functions read-only. It
does not rewrite any archived result. Seed 0 reproduces the archived seeds
exactly; seeds 1..39 use the same offset formula for both Python and browser.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np

import run_v1_interface_sim as v1

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)
N_SEEDS = 40
N_LIST = [16, 32, 64, 192]
H_LIST = [0.5, 0.8, 0.95, 0.99]
NOISE_LIST = [0.0, 0.05]
PSEUDO_LIST = [0.0, 0.05]
METRICS = [
    "seconds_median", "seconds_mean", "timeout_rate", "attempted", "accepted",
    "false_accept_rate", "conditional_false_accept_rate",
    "false_accept_rate_among_invalid", "false_reject_rate",
    "calls_median", "calls_mean", "stop_reason",
]


def main():
    t0 = time.perf_counter()
    groups = [(n, h, noise, pseudo) for n in N_LIST for h in H_LIST for noise in NOISE_LIST for pseudo in PSEUDO_LIST]
    records = []
    for k in range(N_SEEDS):
        base = v1.SEED + 100000 * k
        for gi, (n, h, noise, pseudo) in enumerate(groups):
            rng = np.random.default_rng(base + gi)
            ss, pp = [], []
            for _ in range(v1.REPLICATES):
                s, p = v1.make_node_observations(rng, n, h, noise, pseudo)
                ss.append(s); pp.append(p)
            s_all = np.concatenate(ss); p_all = np.concatenate(pp)
            meth = {}
            for method in ("brute_force", "verifier_challenge"):
                m, _rows = v1.run_method_cell(s_all, p_all, n, method, seed=base + 1000 + gi)
                from dataclasses import asdict
                d = asdict(m)
                meth[method] = {key: d[key] for key in METRICS}
            records.append({
                "seed_index": k, "group_index": gi,
                "N": n, "h": h, "noise": noise, "pseudo": pseudo,
                "browser_seed": base + gi,
                "methods": meth,
            })
        print("seed", k, "done", round(time.perf_counter() - t0, 1), flush=True)
    payload = {
        "kind": "v1_multiseed_original_calibration",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "n_seeds": N_SEEDS,
        "seed_rule": "base = SEED + 100000*k; generation seed = base + group_index; method seed = base + 1000 + group_index; k=0..39",
        "seed0_function": "SEED=20261216 from run_v1_interface_sim.py",
        "groups": [{"group_index": i, "N": n, "h": h, "noise": noise, "pseudo": pseudo} for i, (n, h, noise, pseudo) in enumerate(groups)],
        "metrics": METRICS, "records": records,
    }
    (OUT / "v1_multiseed_original.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT / "v1_multiseed_original.json", "records", len(records), "elapsed", round(time.perf_counter() - t0, 1))


if __name__ == "__main__":
    main()
