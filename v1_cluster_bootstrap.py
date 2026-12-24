# -*- coding: utf-8 -*-
"""V1 revised uncertainty: agent-cluster bootstrap instead of pair bootstrap.

Reads/runs the frozen V1 module in memory only. Writes new files under this folder.
Each bootstrap draw: w ~ Multinomial(N_agents, 1/N_agents), then pair (i,j)
gets weight w_i*w_j. The same w is used for group A and B. This preserves the
shared-agent dependency that pair-level resampling ignores.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = HERE
OUT = HERE / "data"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / ".v3deps"))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def wmean(x, w):
    return float(np.dot(x, w) / np.sum(w))


def wmedian(x, w):
    order = np.argsort(x)
    xx, ww = x[order], w[order]
    nz = ww > 0
    xx, ww = xx[nz], ww[nz]
    cut = np.cumsum(ww).searchsorted(0.5 * ww.sum(), side="left")
    return float(xx[min(cut, len(xx) - 1)])


def main():
    m = load_module("v1_frozen_for_cluster_bootstrap", REPO / "isomorphism_collapse.py")
    cfg = m.CFG
    core = m.run_core(cfg)
    rec = [r for r in core["records"] if r["group"] in ("A", "B")]
    A = [r for r in rec if r["group"] == "A"]
    B = [r for r in rec if r["group"] == "B"]
    assert len(A) == cfg.n_group_a and len(B) == cfg.n_group_b
    i = np.array([r["i"] for r in A + B]); j = np.array([r["j"] for r in A + B])
    cost = np.array([r["cost"] for r in A + B])
    grp = np.array(["A"] * len(A) + ["B"] * len(B))
    a = grp == "A"; b = ~a

    # Original point estimate and old pair bootstrap (same RNG path as run_core).
    point_mean = 1 - cost[b].mean() / cost[a].mean()
    point_med = 1 - np.median(cost[b]) / np.median(cost[a])
    old = m.bootstrap_drop(cost[a], cost[b], np.random.default_rng(cfg.seed + 2), cfg.bootstrap_rounds)
    assert abs(point_mean - core["drop"]["mean_drop"]) < 1e-14

    # Agent-cluster bootstrap.
    Bdraws = 5000
    seed = 20261224
    rng = np.random.default_rng(seed)
    W = rng.multinomial(cfg.n_agents, np.full(cfg.n_agents, 1.0 / cfg.n_agents), size=Bdraws)
    rows = []
    for draw in range(Bdraws):
        w = W[draw].astype(float)
        pw = w[i] * w[j]
        pwa, pwb = pw[a], pw[b]
        mean_drop = 1 - wmean(cost[b], pwb) / wmean(cost[a], pwa)
        med_drop = 1 - wmedian(cost[b], pwb) / wmedian(cost[a], pwa)
        rows.append({"draw": draw, "mean_drop": mean_drop, "median_drop": med_drop,
                     "weight_sum_A": float(pwa.sum()), "weight_sum_B": float(pwb.sum())})
    md = np.array([r["mean_drop"] for r in rows]); dd = np.array([r["median_drop"] for r in rows])
    li, ui = np.percentile(md, [2.5, 97.5]); ld, ud = np.percentile(dd, [2.5, 97.5])
    summary = {
        "method": "agent-cluster bootstrap: w~Multinomial(1000,1/1000), pair weight w_i*w_j; same w for A/B; percentile CI",
        "B": Bdraws, "seed": seed, "n_agents": int(cfg.n_agents), "n_pairs_A": len(A), "n_pairs_B": len(B),
        "distinct_agents_in_AB": int(len(set(i.tolist()) | set(j.tolist()))),
        "point_mean_drop": point_mean, "point_median_drop": point_med,
        "old_pair_bootstrap": old,
        "cluster_mean_drop_ci": [float(li), float(ui)],
        "cluster_median_drop_ci": [float(ld), float(ud)],
        "cluster_mean_drop_ci_pct": [float(li * 100), float(ui * 100)],
        "cluster_median_drop_ci_pct": [float(ld * 100), float(ud * 100)],
        "bootstrap_mean_sd": float(md.std(ddof=1)), "bootstrap_median_sd": float(dd.std(ddof=1)),
        "ci_width_old_mean_pp": float((old["mean_drop_ci_high"] - old["mean_drop_ci_low"]) * 100),
        "ci_width_cluster_mean_pp": float((ui - li) * 100),
    }
    with (OUT / "v1_cluster_bootstrap_rounds.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT / "v1_cluster_bootstrap_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("CI width ratio cluster/pair:", summary["ci_width_cluster_mean_pp"] / summary["ci_width_old_mean_pp"])


if __name__ == "__main__":
    main()
