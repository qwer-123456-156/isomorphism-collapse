"""V3: dynamic, cross-dimensional, percolating isomorphism system.

TRUE-SCHEMA GRAPH VARIANT, created 2026-12-24 (review follow-up).
Only the base graph differs from the frozen original: every within-group
high-cosine edge (A-A and B-B) now also requires the same latent family.
The original already required the same family for cross-group edges.
This implements the "true schema graph" definition; the original
isomorphism_collapse_v3.py and its outputs are unchanged.

This upgrades the contaminated V2 model with four layers:

1. Dynamic random walk of each agent's latent belief vector over time.
   Index invalidation is measured against the t=0 LSH index.
2. Cross-dimensional mapping between A (96-d) and B (128-d), including
   linear translation cost, residual, coverage, and conflict/false-consensus
   probability.
3. Network percolation on 1,000 agents: intra-group high-isomorphism edges
   plus validated cross-group translation edges.  The critical *translator
   node density* q_c is the fraction of agents that must act as cross-schema
   bridges for a global high-isomorphism consensus component.
4. Physical translation: 0.1 J per normalized operation step, converted to
   kWh and CO2 at 0.581 kgCO2/kWh.

The A/B labels are synthetic group labels requested for the simulation; they
are not empirical claims about real populations.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

_IS_NOTEBOOK = "ipykernel" in sys.modules
if not _IS_NOTEBOOK:
    os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".mplconfig"))

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class V3Config:
    seed: int = 20261212

    n_total: int = 1_000
    n_a: int = 500
    n_b: int = 500
    dim_a: int = 96
    dim_b: int = 128
    latent_dim: int = 24
    n_families: int = 20
    private_dim: int = 8
    private_noise: float = 0.20
    latent_noise: float = 0.25
    tail_alpha: float = 2.5

    adversarial_fraction: float = 0.05  # total mimics (A and B combined)

    # Dynamics and index
    horizon: int = 60
    rw_sigma: float = 0.01             # relative random-walk step
    lsh_tables: int = 64
    lsh_band_bits: int = 20
    high_sim: float = 0.85

    # Cross-dimensional translation
    anchor_pairs: int = 100
    ops_per_step: float = 1_000.0      # one normalized step = 1,000 FLOPs

    # Percolation
    bridge_success: float = 0.85
    q_max: float = 0.30
    q_step: float = 0.01
    percolation_trials: int = 60
    consensus_fraction: float = 0.80

    # Physical conversion
    joules_per_step: float = 0.1
    carbon_kg_per_kwh: float = 0.581
    n_tasks_for_energy: int = 1_200


CFG = V3Config()


# ---------------------------------------------------------------------------
# Population and cross-dimensional translation
# ---------------------------------------------------------------------------
@dataclass
class V3Population:
    z: np.ndarray                  # (N, latent_dim) at t=0
    family: np.ndarray             # (N,)
    group: np.ndarray              # (N,) "A"/"B"
    features_a: np.ndarray         # (n_a, dim_a)
    features_b: np.ndarray         # (n_b, dim_b)
    a_indices: np.ndarray
    b_indices: np.ndarray
    adversarial: np.ndarray        # (N,)
    private_a: np.ndarray
    private_b: np.ndarray
    w_a: np.ndarray
    w_b: np.ndarray
    translation: np.ndarray        # (dim_a, dim_b)
    translation_residual: float
    cfg: V3Config


def _normalize(x: np.ndarray) -> np.ndarray:
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def build_population(cfg: V3Config) -> V3Population:
    """Build shared-latent A/B agents, with 5% cross-group mimics."""
    rng = np.random.default_rng(cfg.seed)
    n, r, k = cfg.n_total, cfg.latent_dim, cfg.n_families

    # Heavy-tailed family sizes.
    weights = rng.pareto(cfg.tail_alpha, size=k) + 1.0
    probs = weights / weights.sum()
    family = rng.choice(k, size=n, p=probs)
    group = np.array(["A"] * cfg.n_a + ["B"] * cfg.n_b, dtype=object)
    perm = rng.permutation(n)
    a_indices = np.sort(perm[:cfg.n_a])
    b_indices = np.sort(perm[cfg.n_a:])

    centroids = rng.normal(size=(k, r))
    centroids = _normalize(centroids)

    z = centroids[family] + cfg.latent_noise * rng.normal(size=(n, r)) / math.sqrt(r)
    z = _normalize(z)

    w_a = rng.normal(size=(r, cfg.dim_a))
    w_a /= np.maximum(np.linalg.norm(w_a, axis=0, keepdims=True), 1e-12)
    w_b = rng.normal(size=(r, cfg.dim_b))
    w_b /= np.maximum(np.linalg.norm(w_b, axis=0, keepdims=True), 1e-12)

    p_a = rng.normal(size=(cfg.private_dim, cfg.dim_a))
    p_a = _normalize(p_a)
    p_b = rng.normal(size=(cfg.private_dim, cfg.dim_b))
    p_b = _normalize(p_b)

    private_a = cfg.private_noise * (rng.normal(size=(n, cfg.private_dim)) @ p_a)
    private_b = cfg.private_noise * (rng.normal(size=(n, cfg.private_dim)) @ p_b)

    adversarial = np.zeros(n, dtype=bool)
    n_adv = int(round(cfg.adversarial_fraction * n))
    if n_adv > 0 and k >= 2:
        # Split mimics across groups; each mimics a family in the other group.
        n_adv_a = n_adv // 2
        n_adv_b = n_adv - n_adv_a
        adv_a = rng.choice(a_indices, size=n_adv_a, replace=False)
        adv_b = rng.choice(b_indices, size=n_adv_b, replace=False)
        for idx, other_family_pool, other_group in [
            (adv_a, family[b_indices], "B"),
            (adv_b, family[a_indices], "A"),
        ]:
            targets = other_family_pool[rng.integers(0, other_family_pool.size, size=idx.size)]
            z_target = centroids[targets] + cfg.latent_noise * rng.normal(size=(idx.size, r)) / math.sqrt(r)
            z_target = _normalize(z_target)
            z[idx] = z_target
            family[idx] = (targets + 1 + rng.integers(0, k - 1, size=idx.size)) % k
            adversarial[idx] = True

    features_a = _normalize(z[a_indices] @ w_a + private_a[a_indices])
    features_b = _normalize(z[b_indices] @ w_b + private_b[b_indices])

    # Paired anchors: create m calibration pairs from shared latent rows.
    # These are noisy paired observations, not the training agents themselves.
    m = min(cfg.anchor_pairs, n)
    za = z[:m]
    a_anchor = _normalize(
        za @ w_a + cfg.private_noise * (rng.normal(size=(m, cfg.private_dim)) @ p_a)
    )
    b_anchor = _normalize(
        za @ w_b + cfg.private_noise * (rng.normal(size=(m, cfg.private_dim)) @ p_b)
    )

    # Least-squares linear translation A -> B.
    translation = np.linalg.lstsq(a_anchor, b_anchor, rcond=None)[0]
    residual = float(np.mean((a_anchor @ translation - b_anchor) ** 2))

    return V3Population(
        z=z, family=family, group=group,
        features_a=features_a, features_b=features_b,
        a_indices=a_indices, b_indices=b_indices,
        adversarial=adversarial, private_a=private_a, private_b=private_b,
        w_a=w_a, w_b=w_b, translation=translation,
        translation_residual=residual, cfg=cfg,
    )


@dataclass
class TranslationResult:
    coverage: float
    conflict_all: float
    conflict_high: float
    precision: float
    residual: float
    mean_same: float
    mean_diff: float
    cost_per_pair_steps: float
    calibration_steps: float
    zero_pad_coverage: float
    zero_pad_conflict: float
    cross_pairs: int


def translation_analysis(pop: V3Population) -> TranslationResult:
    cfg = pop.cfg
    a = pop.features_a
    b = pop.features_b
    fam_a = pop.family[pop.a_indices]
    fam_b = pop.family[pop.b_indices]

    at = _normalize(a @ pop.translation)
    s = at @ b.T
    same = fam_a[:, None] == fam_b[None, :]
    pred = s >= cfg.high_sim

    coverage = float(pred[same].mean())
    conflict_all = float(pred[~same].mean())
    n_pred = int(pred.sum())
    precision = float(pred[same].sum() / n_pred) if n_pred else 0.0
    conflict_high = float(pred[~same].sum() / n_pred) if n_pred else 0.0

    # Dimension-mismatch baseline: zero-pad A to B's dimension.
    pad = np.zeros((a.shape[0], cfg.dim_b))
    pad[:, : cfg.dim_a] = a
    pad = _normalize(pad)
    s_pad = pad @ b.T
    pred_pad = s_pad >= cfg.high_sim
    zero_cov = float(pred_pad[same].mean())
    zero_conf = float(pred_pad[~same].mean())

    cost_per_pair = 2.0 * cfg.dim_a * cfg.dim_b / cfg.ops_per_step
    calibration = 2.0 * cfg.anchor_pairs * cfg.dim_a * cfg.dim_b / cfg.ops_per_step

    return TranslationResult(
        coverage=coverage,
        conflict_all=conflict_all,
        conflict_high=conflict_high,
        precision=precision,
        residual=float(pop.translation_residual),
        mean_same=float(s[same].mean()),
        mean_diff=float(s[~same].mean()),
        cost_per_pair_steps=float(cost_per_pair),
        calibration_steps=float(calibration),
        zero_pad_coverage=zero_cov,
        zero_pad_conflict=zero_conf,
        cross_pairs=int(same.size),
    )


# ---------------------------------------------------------------------------
# Dynamics and index invalidation
# ---------------------------------------------------------------------------
@dataclass
class IndexResult:
    time: np.ndarray
    a_invalidation: np.ndarray
    b_invalidation: np.ndarray
    a_bit_change: np.ndarray
    b_bit_change: np.ndarray
    a_edge_decay: np.ndarray
    b_edge_decay: np.ndarray
    a_indexed_edges: int
    b_indexed_edges: int



def _gcc_size(adj: np.ndarray, selected: np.ndarray | None = None) -> int:
    """Largest connected component size using iterative BFS."""
    n = adj.shape[0]
    seen = np.zeros(n, dtype=bool)
    best = 0
    for start in range(n):
        if selected is not None and not selected[start]:
            continue
        if seen[start]:
            continue
        stack = [start]
        seen[start] = True
        size = 0
        while stack:
            u = stack.pop()
            size += 1
            nbrs = np.flatnonzero(adj[u] & (~seen))
            for v in nbrs:
                seen[v] = True
                stack.append(int(v))
        best = max(best, size)
    return best


def simulate_dynamics(pop: V3Population) -> tuple[np.ndarray, dict[str, Any]]:
    """Random-walk latent beliefs and measure index invalidation."""
    cfg = pop.cfg
    rng = np.random.default_rng(cfg.seed + 20)
    n, r, t_max = cfg.n_total, cfg.latent_dim, cfg.horizon

    z_hist = np.empty((t_max + 1, n, r), dtype=np.float32)
    z_hist[0] = pop.z.astype(np.float32)
    z = pop.z.copy()
    for t in range(1, t_max + 1):
        noise = rng.normal(size=(n, r))
        noise = _normalize(noise)
        z = _normalize(z + cfg.rw_sigma * noise)
        z_hist[t] = z.astype(np.float32)

    # Features are deterministic functions of the latent state plus fixed
    # private factors, so the random walk is coherent across modalities.
    a_hist = np.einsum("tnr,rd->tnd", z_hist[:, pop.a_indices], pop.w_a)
    a_hist = a_hist + pop.private_a[pop.a_indices][None, :, :]
    a_hist = _normalize(a_hist.reshape(-1, cfg.dim_a)).reshape(t_max + 1, cfg.n_a, cfg.dim_a)
    b_hist = np.einsum("tnr,rd->tnd", z_hist[:, pop.b_indices], pop.w_b)
    b_hist = b_hist + pop.private_b[pop.b_indices][None, :, :]
    b_hist = _normalize(b_hist.reshape(-1, cfg.dim_b)).reshape(t_max + 1, cfg.n_b, cfg.dim_b)

    proj_a = rng.normal(size=(cfg.dim_a, cfg.lsh_tables * cfg.lsh_band_bits))
    proj_b = rng.normal(size=(cfg.dim_b, cfg.lsh_tables * cfg.lsh_band_bits))

    def sig(hist: np.ndarray, proj: np.ndarray) -> np.ndarray:
        bits = (hist @ proj) > 0.0
        return bits.reshape(hist.shape[0], cfg.lsh_tables, cfg.lsh_band_bits)

    def edge_series(hist: np.ndarray, proj: np.ndarray) -> tuple[np.ndarray, np.ndarray, int]:
        s0 = hist[0] @ hist[0].T
        iu = np.triu_indices(hist.shape[1], 1)
        s0v = s0[iu]
        high = s0v >= cfg.high_sim
        b0 = sig(hist[0], proj)
        initial_collision = np.any(np.all(b0[iu[0]] == b0[iu[1]], axis=2), axis=1)
        indexed = high & initial_collision
        inval = np.zeros(t_max + 1)
        decay = np.zeros(t_max + 1)
        bit_change = np.zeros(t_max + 1)
        for t in range(t_max + 1):
            st = np.sum(hist[t][iu[0]] * hist[t][iu[1]], axis=1)
            bt = sig(hist[t], proj)
            coll = np.any(np.all(bt[iu[0]] == bt[iu[1]], axis=2), axis=1)
            valid = indexed & (st >= cfg.high_sim) & coll
            inval[t] = 1.0 - valid.sum() / max(1, indexed.sum())
            decay[t] = 1.0 - (indexed & (st >= cfg.high_sim)).sum() / max(1, indexed.sum())
            bit_change[t] = np.mean(bt != b0)
        return inval, decay, bit_change, int(indexed.sum())

    a_inv, a_decay, a_bits, a_edges = edge_series(a_hist, proj_a)
    b_inv, b_decay, b_bits, b_edges = edge_series(b_hist, proj_b)

    result = IndexResult(
        time=np.arange(t_max + 1),
        a_invalidation=a_inv,
        b_invalidation=b_inv,
        a_bit_change=a_bits,
        b_bit_change=b_bits,
        a_edge_decay=a_decay,
        b_edge_decay=b_decay,
        a_indexed_edges=a_edges,
        b_indexed_edges=b_edges,
    )
    return z_hist, {
        "a": result,
        "a_features": a_hist,
        "b_features": b_hist,
        "z": z_hist,
    }


# ---------------------------------------------------------------------------
# Percolation
# ---------------------------------------------------------------------------
def build_base_graph(pop: V3Population) -> np.ndarray:
    cfg = pop.cfg
    n = cfg.n_total
    adj = np.zeros((n, n), dtype=bool)
    sa = pop.features_a @ pop.features_a.T
    sb = pop.features_b @ pop.features_b.T
    a = pop.a_indices
    b = pop.b_indices
    # TRUE-SCHEMA VARIANT: gate within-group edges by latent family too.
    # (The frozen original only applied this at the cross-group term.)
    same_a = pop.family[a][:, None] == pop.family[a][None, :]
    same_b = pop.family[b][:, None] == pop.family[b][None, :]
    adj[np.ix_(a, a)] = (sa >= cfg.high_sim) & same_a
    adj[np.ix_(b, b)] = (sb >= cfg.high_sim) & same_b
    at = _normalize(pop.features_a @ pop.translation)
    cross = (at @ pop.features_b.T) >= cfg.high_sim
    same = pop.family[a][:, None] == pop.family[b][None, :]
    adj[np.ix_(a, b)] = cross & same
    adj = adj | adj.T
    np.fill_diagonal(adj, False)
    return adj


def percolation_curve(pop: V3Population, adj: np.ndarray) -> tuple[list[dict[str, Any]], dict[str, float]]:
    cfg = pop.cfg
    rng = np.random.default_rng(cfg.seed + 30)
    q_grid = np.arange(0.0, cfg.q_max + 1e-9, cfg.q_step)
    rows = []
    for q in q_grid:
        vals = []
        for _ in range(cfg.percolation_trials):
            a = adj.copy()
            n_tr = int(round(q * cfg.n_total))
            translators = rng.choice(cfg.n_total, size=n_tr, replace=False)
            for i in translators:
                f = int(pop.family[i])
                target_f = (f + 1) % cfg.n_families
                cand = np.flatnonzero(pop.family == target_f)
                if cand.size == 0:
                    continue
                if rng.random() < cfg.bridge_success:
                    j = int(rng.choice(cand))
                    a[i, j] = a[j, i] = True
            vals.append(_gcc_size(a) / cfg.n_total)
        rows.append({"q": float(q), "gcc_fraction": float(np.mean(vals)),
                     "gcc_std": float(np.std(vals))})

    base = rows[0]["gcc_fraction"]
    q_c = float("nan")
    for i in range(1, len(rows)):
        if rows[i]["gcc_fraction"] >= cfg.consensus_fraction:
            x0, y0 = rows[i - 1]["q"], rows[i - 1]["gcc_fraction"]
            x1, y1 = rows[i]["q"], rows[i]["gcc_fraction"]
            q_c = x0 if y1 == y0 else x0 + (cfg.consensus_fraction - y0) * (x1 - x0) / (y1 - y0)
            break
    summary = {
        "base_gcc_fraction": float(base),
        "critical_translator_density": float(q_c),
        "critical_translator_nodes": float(q_c * cfg.n_total) if np.isfinite(q_c) else float("nan"),
        "consensus_fraction_target": cfg.consensus_fraction,
    }
    return rows, summary


def percolation_success_sweep(pop: V3Population, adj: np.ndarray) -> list[dict[str, Any]]:
    """Critical q vs bridge validation success (a phase diagram)."""
    cfg = pop.cfg
    rng = np.random.default_rng(cfg.seed + 31)
    rows = []
    q_grid = np.arange(0.0, 0.40 + 1e-9, 0.02)
    for success in [0.50, 0.60, 0.70, 0.80, 0.90, 1.00]:
        curve = []
        for q in q_grid:
            vals = []
            for _ in range(max(20, cfg.percolation_trials // 2)):
                a = adj.copy()
                n_tr = int(round(q * cfg.n_total))
                translators = rng.choice(cfg.n_total, size=n_tr, replace=False)
                for i in translators:
                    f = int(pop.family[i])
                    cand = np.flatnonzero(pop.family == (f + 1) % cfg.n_families)
                    if cand.size and rng.random() < success:
                        j = int(rng.choice(cand))
                        a[i, j] = a[j, i] = True
                vals.append(_gcc_size(a) / cfg.n_total)
            curve.append(float(np.mean(vals)))
        q_c = float("nan")
        for i in range(1, len(curve)):
            if curve[i] >= cfg.consensus_fraction:
                x0, y0 = q_grid[i - 1], curve[i - 1]
                x1, y1 = q_grid[i], curve[i]
                q_c = x0 if y1 == y0 else x0 + (cfg.consensus_fraction - y0) * (x1 - x0) / (y1 - y0)
                break
        rows.append({"bridge_success": success, "q_c": q_c,
                     "curve_q": q_grid.tolist(), "curve_gcc": curve})
    return rows


# ---------------------------------------------------------------------------
# Index plot
# ---------------------------------------------------------------------------
def plot_index(result: IndexResult, cfg: V3Config, outdir: Path) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))
    ax1.plot(result.time, result.a_invalidation, color="#dc2626", lw=1.8, label="A: 96d")
    ax1.plot(result.time, result.b_invalidation, color="#1d4ed8", lw=1.8, label="B: 128d")
    t5 = int(np.argmax(result.a_invalidation >= 0.05))
    if result.a_invalidation[t5] >= 0.05:
        ax1.axvline(t5, color="#111827", ls=":", lw=1.2)
        ax1.text(t5 + 1, 0.30, f"5% 失效 @ t={t5}", fontsize=8.5, color="#374151")
    ax1.set_xlabel("时间步 t")
    ax1.set_ylabel("索引失效率")
    ax1.set_ylim(0, 0.35)
    ax1.grid(alpha=0.2)
    ax1.legend()
    ax1.set_title("(a) 相对 t=0 索引的失效率")

    ax2.plot(result.time, result.a_bit_change, color="#dc2626", lw=1.6, label="A 位翻转率")
    ax2.plot(result.time, result.b_bit_change, color="#1d4ed8", lw=1.6, label="B 位翻转率")
    ax2.plot(result.time, result.a_edge_decay, "--", color="#f59e0b", lw=1.2, label="A 高相似边衰减")
    ax2.plot(result.time, result.b_edge_decay, "--", color="#0f9d58", lw=1.2, label="B 高相似边衰减")
    ax2.set_xlabel("时间步 t")
    ax2.set_ylabel("比例")
    ax2.set_ylim(0, 0.35)
    ax2.grid(alpha=0.2)
    ax2.legend(fontsize=8.5)
    ax2.set_title("(b) 签名位翻转与相似度边衰减")

    fig.suptitle("图 5｜动态随机游走下的索引失效率", fontsize=13.5, y=1.02)
    fig.tight_layout()
    path = outdir / "figures" / "fig5_index_invalidation.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# 3D evolution
# ---------------------------------------------------------------------------
def plot_3d_evolution(z_hist: np.ndarray, pop: V3Population, cfg: V3Config,
                      outdir: Path) -> Path:
    n, r = z_hist.shape[1], z_hist.shape[2]
    flat = z_hist.reshape(-1, r)
    mean = flat.mean(axis=0)
    _, _, vt = np.linalg.svd(flat - mean, full_matrices=False)
    components = vt[:3]
    y = (z_hist - mean) @ components.T  # (T+1,N,3)

    fig = plt.figure(figsize=(11.5, 8.8))
    ax = fig.add_subplot(111, projection="3d")

    # Background: all agents at t=0.
    for group, color, marker in [("A", "#2563eb", "o"), ("B", "#dc2626", "^")]:
        idx = pop.a_indices if group == "A" else pop.b_indices
        ax.scatter(
            y[0, idx, 0], y[0, idx, 1], y[0, idx, 2],
            s=6, marker=marker, color=color, alpha=0.13,
            depthshade=False, label=f"t=0 全体 {group}",
        )

    # Representative trajectories: largest displacement from t=0 to t=T.
    rng = np.random.default_rng(cfg.seed + 41)
    for group, color, marker in [("A", "#1d4ed8", "o"), ("B", "#b91c1c", "^")]:
        idx = pop.a_indices if group == "A" else pop.b_indices
        disp = np.linalg.norm(y[-1, idx] - y[0, idx], axis=1)
        pick = idx[np.argsort(disp)[-8:]]
        for k, agent in enumerate(pick):
            traj = y[:, agent]
            ax.plot(traj[:, 0], traj[:, 1], traj[:, 2], color=color,
                    lw=1.2, alpha=0.72)
            ax.scatter(traj[0, 0], traj[0, 1], traj[0, 2], s=14,
                       color=color, marker="o", alpha=0.9, depthshade=False)
            ax.scatter(traj[-1, 0], traj[-1, 1], traj[-1, 2], s=22,
                       color=color, marker=marker, alpha=0.95, depthshade=False)

    # Group centroid trajectory (thin, high contrast).
    for group, color in [("A", "#111827"), ("B", "#f59e0b")]:
        idx = pop.a_indices if group == "A" else pop.b_indices
        traj = y[:, idx, :].mean(axis=1)
        ax.plot(traj[:, 0], traj[:, 1], traj[:, 2], color=color, lw=1.8,
                ls="--", alpha=0.85, label=f"{group} 质心")

    ax.set_xlabel("潜空间 PC1")
    ax.set_ylabel("潜空间 PC2")
    ax.set_zlabel("潜空间 PC3")
    ax.set_title("图 6｜观念演化的 3D 潜空间：代表性个体轨迹（t=0→60）", fontsize=13, pad=14)
    ax.view_init(elev=22, azim=35)
    ax.legend(loc="upper left", fontsize=7.5, ncol=2, framealpha=0.9)
    ax.grid(alpha=0.15)

    fig.text(
        0.01, 0.01,
        "注：坐标为共享 24 维潜空间前三个主成分；浅色为 t=0 全体，实线/圆点/三角为位移最大的 8 个 A/B 个体的起点、轨迹与终点。",
        fontsize=7.8, color="#4b5563",
    )
    path = outdir / "figures" / "fig6_3d_evolution.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# Percolation plot
# ---------------------------------------------------------------------------
def plot_percolation(rows: list[dict[str, Any]], summary: dict[str, float],
                     sweep: list[dict[str, Any]], cfg: V3Config,
                     outdir: Path) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))

    q = np.array([r["q"] for r in rows])
    gcc = np.array([r["gcc_fraction"] for r in rows])
    ax1.plot(q * 100, gcc * 100, "o-", color="#0f766e", lw=2.0, ms=4.5,
             label="翻译使能网络")
    ax1.axhline(cfg.consensus_fraction * 100, color="#111827", ls="--", lw=1.1,
                label=f"GCC 阈值 {cfg.consensus_fraction:.0%}")
    ax1.axvline(summary["critical_translator_density"] * 100, color="#dc2626",
                ls=":", lw=1.4, label=f"$q_c$={summary['critical_translator_density']:.1%}")
    ax1.scatter([0], [summary["base_gcc_fraction"] * 100], color="#dc2626", zorder=5)
    ax1.annotate(
        f"q=0: GCC={summary['base_gcc_fraction']:.1%}\n网络碎裂为 20 个家族",
        xy=(0, summary["base_gcc_fraction"] * 100), xytext=(3, 32),
        fontsize=9, arrowprops=dict(arrowstyle="->", color="#374151"),
    )
    ax1.set_xlabel("翻译节点密度 q（%）", fontsize=11)
    ax1.set_ylabel("最大连通分量 GCC（%）", fontsize=11)
    ax1.set_ylim(0, 105)
    ax1.grid(alpha=0.2)
    ax1.legend(fontsize=8.5, loc="lower right")
    ax1.set_title("(a) 真 schema 图 GCC ≥80% 的渗流曲线", fontsize=12)

    for item in sweep:
        ax2.plot(np.array(item["curve_q"]) * 100, np.array(item["curve_gcc"]) * 100,
                 lw=1.4, label=f"验证成功率 {item['bridge_success']:.0%}")
        if np.isfinite(item["q_c"]):
            ax2.scatter([item["q_c"] * 100], [cfg.consensus_fraction * 100],
                        s=18, zorder=5)
    ax2.axhline(cfg.consensus_fraction * 100, color="#111827", ls="--", lw=1.0)
    ax2.set_xlabel("翻译节点密度 q（%）", fontsize=11)
    ax2.set_ylabel("GCC（%）", fontsize=11)
    ax2.set_ylim(0, 105)
    ax2.grid(alpha=0.2)
    ax2.legend(fontsize=8, loc="lower right")
    ax2.set_title("(b) 翻译质量—临界密度相图", fontsize=12)

    fig.suptitle("图 7｜真 schema 图：无翻译桥时只有同 schema 家族内分量，q_c 后 GCC 达 80%", fontsize=13.5, y=1.02)
    fig.tight_layout()
    path = outdir / "figures" / "fig7_percolation.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# Energy and carbon
# ---------------------------------------------------------------------------
def energy_analysis(cfg: V3Config, translation: TranslationResult) -> list[dict[str, Any]]:
    """Physical translation using V2 group-B online costs."""
    v2_path = Path("data/noise_results.json")
    defaults = {"clean": 39_197.0, "naive": 871_322.0, "robust": 141_891.0}
    costs = dict(defaults)
    if v2_path.exists():
        try:
            payload = json.loads(v2_path.read_text(encoding="utf-8"))
            for name in costs:
                costs[name] = float(payload["scenarios"][name]["group_b"]["mean_cost"])
        except Exception:
            pass

    dynamic_steps = (cfg.horizon + 1) * cfg.n_total
    index_steps = (cfg.horizon + 1) * cfg.n_total
    translation_steps = (
        cfg.n_tasks_for_energy * translation.cost_per_pair_steps
        + translation.calibration_steps
    )

    rows = []
    for name, online_per_task in costs.items():
        online_steps = cfg.n_tasks_for_energy * online_per_task
        total_steps = online_steps + translation_steps + dynamic_steps + index_steps
        joules = total_steps * cfg.joules_per_step
        kwh = joules / 3.6e6
        co2 = kwh * cfg.carbon_kg_per_kwh
        rows.append({
            "scenario": name,
            "online_steps": online_steps,
            "translation_steps": translation_steps,
            "dynamic_steps": dynamic_steps,
            "index_steps": index_steps,
            "total_steps": total_steps,
            "energy_MJ": joules / 1e6,
            "energy_kWh": kwh,
            "co2_kg": co2,
            "co2_kg_per_1M_tasks": co2 * (1_000_000 / cfg.n_tasks_for_energy),
        })

    clean = rows[0]
    for r in rows:
        r["delta_energy_MJ_vs_clean"] = r["energy_MJ"] - clean["energy_MJ"]
        r["delta_co2_kg_vs_clean"] = r["co2_kg"] - clean["co2_kg"]
    return rows


# ---------------------------------------------------------------------------
# Export / main
# ---------------------------------------------------------------------------
def _write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    rows = list(rows)
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, Path):
        return str(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def run_all(outdir: str | Path = ".", cfg: V3Config = CFG) -> dict[str, Any]:
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "figures").mkdir(exist_ok=True)
    (outdir / "data").mkdir(exist_ok=True)

    pop = build_population(cfg)
    trans = translation_analysis(pop)
    z_hist, dyn = simulate_dynamics(pop)
    index = dyn["a"]

    base_adj = build_base_graph(pop)
    perc_rows, perc_summary = percolation_curve(pop, base_adj)
    sweep = percolation_success_sweep(pop, base_adj)

    index_path = plot_index(index, cfg, outdir)
    evo_path = plot_3d_evolution(z_hist, pop, cfg, outdir)
    perc_path = plot_percolation(perc_rows, perc_summary, sweep, cfg, outdir)
    energy_rows = energy_analysis(cfg, trans)

    # Index summary at selected times.
    def at(t: int, group: str) -> float:
        arr = index.a_invalidation if group == "A" else index.b_invalidation
        return float(arr[t])

    index_summary = {
        "time_horizon": cfg.horizon,
        "a_indexed_edges": index.a_indexed_edges,
        "b_indexed_edges": index.b_indexed_edges,
        "a_invalidation_t30": at(min(30, cfg.horizon), "A"),
        "a_invalidation_t60": at(cfg.horizon, "A"),
        "b_invalidation_t30": at(min(30, cfg.horizon), "B"),
        "b_invalidation_t60": at(cfg.horizon, "B"),
        "a_bit_change_t60": float(index.a_bit_change[-1]),
        "b_bit_change_t60": float(index.b_bit_change[-1]),
        "reindex_threshold_5pct_t": int(np.argmax(index.a_invalidation >= 0.05)),
    }

    payload = {
        "meta": {
            "title": "V3 dynamic cross-dimensional percolation simulation — true-schema graph variant 2026-12-24",
            "classification": "INTERNAL / SIMULATION ONLY",
            "units": "normalized operation steps; 0.1 J/step; 0.581 kgCO2/kWh",
            "group_labels": "A=96d synthetic group, B=128d synthetic group; no empirical claim",
            "graph_definition": "true-schema graph: A-A/B-B and A-B edges all require same latent family plus cosine >= high_sim",
        },
        "config": asdict(cfg),
        "population": {
            "n_total": cfg.n_total,
            "n_a": cfg.n_a,
            "n_b": cfg.n_b,
            "n_adversarial": int(pop.adversarial.sum()),
            "family_max": int(np.bincount(pop.family).max()),
        },
        "translation": asdict(trans),
        "index": index_summary,
        "percolation": perc_summary,
        "percolation_curve": perc_rows,
        "percolation_sweep": sweep,
        "energy": energy_rows,
        "artifacts": {
            "index_png": str(index_path),
            "evolution_png": str(evo_path),
            "percolation_png": str(perc_path),
        },
    }

    _write_csv(outdir / "data" / "v3_translation.csv", [asdict(trans)])
    _write_csv(outdir / "data" / "v3_index.csv", [
        {"t": int(t), "a_invalidation": float(index.a_invalidation[t]),
         "b_invalidation": float(index.b_invalidation[t]),
         "a_bit_change": float(index.a_bit_change[t]),
         "b_bit_change": float(index.b_bit_change[t])}
        for t in range(cfg.horizon + 1)
    ])
    _write_csv(outdir / "data" / "v3_percolation.csv", perc_rows)
    _write_csv(outdir / "data" / "v3_energy.csv", energy_rows)
    with (outdir / "data" / "v3_results.json").open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=_jsonable)

    print("=" * 88)
    print("V3 动态 / 跨维 / 渗流 / 物理指标")
    print("=" * 88)
    print(f"翻译覆盖: {trans.coverage:.2%} | 冲突率(全部): {trans.conflict_all:.2%} | "
          f"冲突率(高相似): {trans.conflict_high:.2%} | 精度: {trans.precision:.2%}")
    print(f"翻译残差 MSE: {trans.residual:.6f} | 每对翻译成本: {trans.cost_per_pair_steps:.2f} 步")
    print(f"索引失效率 t=30/60: A {index_summary['a_invalidation_t30']:.2%}/"
          f"{index_summary['a_invalidation_t60']:.2%} | "
          f"B {index_summary['b_invalidation_t30']:.2%}/{index_summary['b_invalidation_t60']:.2%}")
    print(f"基础 GCC: {perc_summary['base_gcc_fraction']:.2%} | "
          f"临界翻译节点密度 q_c: {perc_summary['critical_translator_density']:.2%} "
          f"({perc_summary['critical_translator_nodes']:.0f} agents)")
    print("-" * 88)
    for e in energy_rows:
        print(f"{e['scenario']:8s} total={e['total_steps']/1e6:8.2f}M steps | "
              f"{e['energy_MJ']:8.2f} MJ | {e['co2_kg']:8.3f} kgCO2 | "
              f"Δ vs clean: {e['delta_co2_kg_vs_clean']:8.3f} kg")
    print(f"3D: {evo_path}")
    print(f"渗流: {perc_path}")
    print(f"数据: {outdir / 'data'}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="V3 动态跨维渗流仿真")
    parser.add_argument("--outdir", default=".")
    parser.add_argument("--seed", type=int, default=CFG.seed)
    args = parser.parse_args(argv)
    cfg = V3Config(seed=args.seed)
    run_all(args.outdir, cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
