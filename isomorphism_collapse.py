"""Isomorphism-constrained verification-cost collapse.

This is a *conditional, amortized* simulation, not a proof of P=NP.

The experiment models the cost of aligning two agents' representations before a
verification task.  If a shared mapping certificate can be retrieved in O(1)
from a locality-sensitive hash (LSH) index, online verification is polynomial.
If not, the verifier must search a residual alignment space whose entropy grows
with task size n and mismatch q = max(0, 1 - cosine_similarity).

Model
-----
T_map(n, q)    = c0 + c1*n + n^2 * (1 + kappa*q)
T_search(n, q) = c0 + c1*n + n^2 * 2^(H0*n*q)
T              = z*T_map + (1-z)*min(T_search, B)

where z = 1[LSH hit] * 1[same latent schema].  Time is measured in normalized
operation steps, not wall-clock seconds.

Critical similarity (search path hits the timeout budget):
    s_c(n) = 1 - log2(B/n^2) / (H0*n)

With n=128, B=2e6, H0=0.35 this gives s_c ~= 0.845, which is why 0.85 is used
as the operational threshold.  It is not a universal constant.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Iterable

import numpy as np

# Make terminal output readable on Windows where possible.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Matplotlib must be headless in scripts/CI; Jupyter keeps its inline backend.
_IS_NOTEBOOK = "ipykernel" in sys.modules
if not _IS_NOTEBOOK:
    os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".mplconfig"))

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# Chinese labels: Microsoft YaHei/SimHei on Windows, DejaVu fallback elsewhere.
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Config:
    """Simulation parameters.  Time unit = normalized operation step."""

    seed: int = 20261211

    # Agents and feature space
    n_agents: int = 1_000
    dim: int = 96
    n_archetypes: int = 40
    eta_low: float = 0.12
    eta_high: float = 0.65

    # LSH index: L tables, r bits per band
    lsh_tables: int = 128
    lsh_band_bits: int = 20

    # Sampling
    n_group_a: int = 1_200
    n_group_b: int = 1_200
    n_extra_random: int = 600
    n_extra_bridge: int = 150

    # Task size
    n_min: int = 64
    n_max: int = 192

    # Cost model
    entropy_bits: float = 0.35
    budget: float = 2_000_000.0
    fixed_cost: float = 32.0
    per_constraint_cost: float = 4.0
    poly_penalty: float = 0.25
    jitter_sigma: float = 0.10

    # Decision threshold
    threshold: float = 0.85

    # Monte Carlo
    bootstrap_rounds: int = 2_000
    scaling_samples: int = 4_000


CFG = Config()


# ---------------------------------------------------------------------------
# Agents, cosine similarity, LSH
# ---------------------------------------------------------------------------
@dataclass
class Population:
    features: np.ndarray       # (N, D)
    family: np.ndarray         # (N,)
    eta: np.ndarray            # (N,)
    bits: np.ndarray           # (N, L, r)
    similarity: np.ndarray     # (N, N)


def _row_normalize(x: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.maximum(norm, 1e-12)


def build_population(cfg: Config) -> Population:
    """Create heteroscedastic agents in a 96-d feature space.

    x_i = normalize(clip(c[family_i] + eta_i/sqrt(D) * noise_i, -1, 1))

    eta_i is heterogeneous so same-schema pairs cover roughly 0.70-0.99,
    rather than a synthetic binary "same family = 1" world.

    Feature blocks (interpretive only):
      0:32  life experience
      32:64 expectations of a good life
      64:96 capabilities / constraints
    """
    rng = np.random.default_rng(cfg.seed)

    centroids = rng.normal(size=(cfg.n_archetypes, cfg.dim))
    centroids = _row_normalize(centroids)

    family = rng.integers(0, cfg.n_archetypes, size=cfg.n_agents)
    eta = rng.uniform(cfg.eta_low, cfg.eta_high, size=cfg.n_agents)

    noise = rng.normal(size=(cfg.n_agents, cfg.dim))
    raw = centroids[family] + (eta / math.sqrt(cfg.dim))[:, None] * noise
    raw = np.clip(raw, -1.0, 1.0)
    features = _row_normalize(raw)

    # Cosine LSH: sign of random hyperplanes.
    projections = rng.normal(size=(cfg.dim, cfg.lsh_tables * cfg.lsh_band_bits))
    signature = (features @ projections) > 0.0
    bits = signature.reshape(cfg.n_agents, cfg.lsh_tables, cfg.lsh_band_bits)

    similarity = np.clip(features @ features.T, -1.0, 1.0)
    return Population(features, family, eta, bits, similarity)


def lsh_hit_probability(s: float | np.ndarray, cfg: Config,
                        tables: int | None = None,
                        band_bits: int | None = None) -> float | np.ndarray:
    """Analytic probability that at least one LSH table collides.

    p_band = (1 - arccos(s)/pi) ** r
    p_hit  = 1 - (1 - p_band) ** L
    """
    tables = cfg.lsh_tables if tables is None else tables
    band_bits = cfg.lsh_band_bits if band_bits is None else band_bits
    s_arr = np.clip(np.asarray(s, dtype=float), -1.0, 1.0)
    p_bit = np.clip(1.0 - np.arccos(s_arr) / np.pi, 0.0, 1.0)
    p_band = p_bit ** band_bits
    p_hit = 1.0 - (1.0 - p_band) ** tables
    return float(p_hit) if np.ndim(p_hit) == 0 else p_hit


def lsh_collision(bits: np.ndarray, i: np.ndarray, j: np.ndarray) -> np.ndarray:
    """Whether sampled pairs share at least one band in at least one table."""
    a = bits[i]  # (P, L, r)
    b = bits[j]
    return np.any(np.all(a == b, axis=2), axis=1)


# ---------------------------------------------------------------------------
# Sampling and cost model
# ---------------------------------------------------------------------------
@dataclass
class PairSample:
    i: np.ndarray
    j: np.ndarray
    s: np.ndarray
    group: np.ndarray
    n_task: np.ndarray
    same_schema: np.ndarray
    collision: np.ndarray
    mapped: np.ndarray
    false_positive: np.ndarray
    t_poly: np.ndarray
    t_search_uncapped: np.ndarray
    cost: np.ndarray
    timeout: np.ndarray


def sample_pairs(pop: Population, cfg: Config) -> PairSample:
    """Draw group A (random), group B (s>=threshold), and bridge samples."""
    rng = np.random.default_rng(cfg.seed + 1)
    iu = np.triu_indices(cfg.n_agents, 1)
    s_all = pop.similarity[iu]
    m = s_all.size

    # Group A: random pairings.  They may accidentally include a high-s pair.
    a_idx = rng.choice(m, size=min(cfg.n_group_a, m), replace=False)
    used = np.zeros(m, dtype=bool)
    used[a_idx] = True

    # Group B: high-isomorphism pairings.
    high_idx = np.flatnonzero((s_all >= cfg.threshold) & (~used))
    if high_idx.size < cfg.n_group_b:
        high_idx = np.argsort(s_all)[-cfg.n_group_b:]
    b_idx = rng.choice(high_idx, size=min(cfg.n_group_b, high_idx.size), replace=False)
    used[b_idx] = True

    # Extra random pairs for the scatter.
    remaining = np.flatnonzero(~used)
    extra_random = rng.choice(
        remaining, size=min(cfg.n_extra_random, remaining.size), replace=False
    )
    used[extra_random] = True

    # Bridge pairs in the intermediate-similarity region.
    bridge_parts: list[np.ndarray] = []
    for lo, hi in [(0.55, 0.65), (0.65, 0.75), (0.75, 0.80), (0.80, 0.85)]:
        cand = np.flatnonzero((s_all >= lo) & (s_all < hi) & (~used))
        if cand.size == 0:
            continue
        take = rng.choice(cand, size=min(cfg.n_extra_bridge, cand.size), replace=False)
        used[take] = True
        bridge_parts.append(take)

    extra_idx = np.concatenate([extra_random] + bridge_parts) if bridge_parts else extra_random
    pair_idx = np.concatenate([a_idx, b_idx, extra_idx])
    group = np.concatenate([
        np.full(a_idx.size, "A", dtype=object),
        np.full(b_idx.size, "B", dtype=object),
        np.full(extra_idx.size, "extra", dtype=object),
    ])

    i = iu[0][pair_idx]
    j = iu[1][pair_idx]
    s = s_all[pair_idx]
    same_schema = pop.family[i] == pop.family[j]
    collision = lsh_collision(pop.bits, i, j)

    # A certificate is valid only when LSH hits AND the latent schema matches.
    mapped = collision & same_schema
    false_positive = collision & (~same_schema)

    # Task size is independent of similarity to avoid a size confound.
    n_task = rng.integers(cfg.n_min, cfg.n_max + 1, size=pair_idx.size)

    q = np.clip(1.0 - s, 0.0, 1.5)
    n_f = n_task.astype(float)

    t_poly = cfg.fixed_cost + cfg.per_constraint_cost * n_f + (
        n_f ** 2
    ) * (1.0 + cfg.poly_penalty * q)

    log2_candidates = cfg.entropy_bits * n_f * q
    t_search_uncapped = cfg.fixed_cost + cfg.per_constraint_cost * n_f + (
        n_f ** 2
    ) * np.exp2(np.minimum(log2_candidates, 60.0))

    base = np.where(mapped, t_poly, np.minimum(t_search_uncapped, cfg.budget))
    jitter = rng.lognormal(mean=0.0, sigma=cfg.jitter_sigma, size=pair_idx.size)
    cost = np.minimum(base * jitter, cfg.budget)
    timeout = (~mapped) & (t_search_uncapped >= cfg.budget)

    return PairSample(
        i=i, j=j, s=s, group=group, n_task=n_task,
        same_schema=same_schema, collision=collision, mapped=mapped,
        false_positive=false_positive, t_poly=t_poly,
        t_search_uncapped=t_search_uncapped, cost=cost, timeout=timeout,
    )


def model_costs(s: np.ndarray, n_task: np.ndarray, mapped: np.ndarray,
                cfg: Config, rng: np.random.Generator | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Cost model used by scaling and ablation experiments."""
    s = np.asarray(s, dtype=float)
    n_f = np.asarray(n_task, dtype=float)
    q = np.clip(1.0 - s, 0.0, 1.5)

    t_poly = cfg.fixed_cost + cfg.per_constraint_cost * n_f + (
        n_f ** 2
    ) * (1.0 + cfg.poly_penalty * q)

    log2_candidates = cfg.entropy_bits * n_f * q
    t_search = cfg.fixed_cost + cfg.per_constraint_cost * n_f + (
        n_f ** 2
    ) * np.exp2(np.minimum(log2_candidates, 60.0))

    base = np.where(mapped, t_poly, np.minimum(t_search, cfg.budget))
    if rng is not None:
        base = base * rng.lognormal(0.0, cfg.jitter_sigma, size=base.size)
    cost = np.minimum(base, cfg.budget)
    timeout = (~mapped) & (t_search >= cfg.budget)
    return cost, timeout


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def describe_cost(cost: np.ndarray, timeout: np.ndarray,
                  mapped: np.ndarray | None = None) -> dict[str, float]:
    cost = np.asarray(cost, dtype=float)
    timeout = np.asarray(timeout, dtype=bool)
    out = {
        "n": int(cost.size),
        "mean": float(np.mean(cost)),
        "median": float(np.median(cost)),
        "q25": float(np.quantile(cost, 0.25)),
        "q75": float(np.quantile(cost, 0.75)),
        "p90": float(np.quantile(cost, 0.90)),
        "p99": float(np.quantile(cost, 0.99)),
        "geo_mean": float(np.exp(np.mean(np.log(np.maximum(cost, 1.0))))),
        "timeout_rate": float(np.mean(timeout)),
        "success_rate": float(1.0 - np.mean(timeout)),
    }
    if mapped is not None:
        out["mapped_rate"] = float(np.mean(mapped))
    return out


def bootstrap_drop(a: np.ndarray, b: np.ndarray, rng: np.random.Generator,
                   rounds: int = 2_000) -> dict[str, float]:
    """Bootstrap 95% CI for mean/median cost reduction from A to B."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    idx_a = rng.integers(0, a.size, size=(rounds, a.size))
    idx_b = rng.integers(0, b.size, size=(rounds, b.size))
    mean_a = a[idx_a].mean(axis=1)
    mean_b = b[idx_b].mean(axis=1)
    median_a = np.median(a[idx_a], axis=1)
    median_b = np.median(b[idx_b], axis=1)

    mean_drop = 1.0 - mean_b / mean_a
    median_drop = 1.0 - median_b / median_a
    return {
        "mean_drop": float(1.0 - b.mean() / a.mean()),
        "mean_drop_ci_low": float(np.quantile(mean_drop, 0.025)),
        "mean_drop_ci_high": float(np.quantile(mean_drop, 0.975)),
        "median_drop": float(1.0 - np.median(b) / np.median(a)),
        "median_drop_ci_low": float(np.quantile(median_drop, 0.025)),
        "median_drop_ci_high": float(np.quantile(median_drop, 0.975)),
        "p_b_less_a": float(np.mean(b[:, None] < a[None, :])),
    }


def binned_table(s: np.ndarray, cost: np.ndarray, timeout: np.ndarray,
                 mapped: np.ndarray) -> list[dict[str, Any]]:
    edges = [-1.0, 0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0001]
    rows: list[dict[str, Any]] = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (s >= lo) & (s < hi)
        if not np.any(mask):
            continue
        c = cost[mask]
        rows.append({
            "bin_low": float(lo),
            "bin_high": float(hi),
            "bin_center": float((lo + min(hi, 1.0)) / 2.0),
            "count": int(mask.sum()),
            "mean_s": float(np.mean(s[mask])),
            "median_cost": float(np.median(c)),
            "mean_cost": float(np.mean(c)),
            "q25": float(np.quantile(c, 0.25)),
            "q75": float(np.quantile(c, 0.75)),
            "timeout_rate": float(np.mean(timeout[mask])),
            "mapped_rate": float(np.mean(mapped[mask])),
        })
    return rows


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, Path):
        return str(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


# ---------------------------------------------------------------------------
# Core experiment
# ---------------------------------------------------------------------------
def run_core(cfg: Config) -> dict[str, Any]:
    pop = build_population(cfg)
    sample = sample_pairs(pop, cfg)

    gA = sample.group == "A"
    gB = sample.group == "B"
    stats_A = describe_cost(sample.cost[gA], sample.timeout[gA], sample.mapped[gA])
    stats_B = describe_cost(sample.cost[gB], sample.timeout[gB], sample.mapped[gB])

    rng = np.random.default_rng(cfg.seed + 2)
    drop = bootstrap_drop(sample.cost[gA], sample.cost[gB], rng, cfg.bootstrap_rounds)

    high = sample.s >= cfg.threshold
    low = sample.s < 0.5
    threshold_stats = {
        "n_high": int(high.sum()),
        "n_low": int(low.sum()),
        "high": describe_cost(sample.cost[high], sample.timeout[high], sample.mapped[high]),
        "low": describe_cost(sample.cost[low], sample.timeout[low], sample.mapped[low]),
        "mean_drop_high_vs_low": float(1.0 - sample.cost[high].mean() / sample.cost[low].mean()),
        "median_drop_high_vs_low": float(1.0 - np.median(sample.cost[high]) / np.median(sample.cost[low])),
    }

    bins = binned_table(sample.s, sample.cost, sample.timeout, sample.mapped)

    records = []
    for k in range(sample.s.size):
        records.append({
            "pair_id": int(k),
            "i": int(sample.i[k]),
            "j": int(sample.j[k]),
            "group": str(sample.group[k]),
            "s": float(sample.s[k]),
            "n_task": int(sample.n_task[k]),
            "same_schema": bool(sample.same_schema[k]),
            "lsh_collision": bool(sample.collision[k]),
            "mapped": bool(sample.mapped[k]),
            "false_positive": bool(sample.false_positive[k]),
            "cost": float(sample.cost[k]),
            "timeout": bool(sample.timeout[k]),
            "t_poly": float(sample.t_poly[k]),
            "t_search_uncapped": float(sample.t_search_uncapped[k]),
        })

    return {
        "population": {
            "n_agents": cfg.n_agents,
            "dim": cfg.dim,
            "n_archetypes": cfg.n_archetypes,
            "eta_low": cfg.eta_low,
            "eta_high": cfg.eta_high,
            "mean_similarity": float(np.mean(sample.s)),
        },
        "sample": {
            "n_total": int(sample.s.size),
            "n_group_a": int(gA.sum()),
            "n_group_b": int(gB.sum()),
            "n_extra": int(np.sum(sample.group == "extra")),
            "mean_n_task": float(np.mean(sample.n_task)),
            "mean_n_task_A": float(np.mean(sample.n_task[gA])),
            "mean_n_task_B": float(np.mean(sample.n_task[gB])),
        },
        "group_a": stats_A,
        "group_b": stats_B,
        "drop": drop,
        "threshold": threshold_stats,
        "bins": bins,
        "records": records,
        "arrays": {
            "s": sample.s,
            "cost": sample.cost,
            "timeout": sample.timeout,
            "mapped": sample.mapped,
            "group": sample.group,
            "n_task": sample.n_task,
            "t_poly": sample.t_poly,
            "t_search_uncapped": sample.t_search_uncapped,
        },
    }


# ---------------------------------------------------------------------------
# Figure 1: similarity vs cost
# ---------------------------------------------------------------------------
def _cost_formatter(x: float, _pos: int) -> str:
    if x >= 1e6:
        return f"{x/1e6:.1f}M"
    if x >= 1e3:
        return f"{x/1e3:.0f}k"
    return f"{x:.0f}"


def plot_scatter(core: dict[str, Any], cfg: Config, outdir: Path) -> Path:
    arr = core["arrays"]
    s, cost, timeout, mapped = arr["s"], arr["cost"], arr["timeout"], arr["mapped"]

    mapped_ok = mapped & (~timeout)
    fallback_ok = (~mapped) & (~timeout)
    timed_out = timeout

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10.5, 10.0),
        gridspec_kw={"height_ratios": [2.05, 1.0], "hspace": 0.32},
    )

    ax1.scatter(s[mapped_ok], cost[mapped_ok], s=16, c="#0f9d58", alpha=0.50,
                linewidths=0, label="映射命中：多项式校验", rasterized=True)
    ax1.scatter(s[fallback_ok], cost[fallback_ok], s=20, c="#f59e0b", alpha=0.52,
                linewidths=0, label="未命中：搜索成功", rasterized=True)
    ax1.scatter(s[timed_out], cost[timed_out], s=28, c="#7c3aed", alpha=0.52,
                marker="x", linewidths=0.8, label="超时（预算上限）", rasterized=True)

    ax1.axvspan(cfg.threshold, 1.0, color="#22c55e", alpha=0.055, zorder=0)
    ax1.axvline(cfg.threshold, color="#111827", ls="--", lw=1.4, zorder=1)
    ax1.axhline(cfg.budget, color="#7c3aed", ls=":", lw=1.0, alpha=0.7)
    ax1.set_xlim(-1.02, 1.0)
    ax1.set_yscale("log")
    ax1.set_ylim(4e3, 3.2e6)
    ax1.yaxis.set_major_formatter(FuncFormatter(_cost_formatter))
    ax1.set_xlabel("同构度  $s=\\cos(x_i,x_j)$", fontsize=12)
    ax1.set_ylabel("完成验证所需时间步（对数刻度）", fontsize=12)
    ax1.set_title(
        f"图 1｜同构约束下的验证成本相图（{cfg.n_agents:,} 智能体，"
        f"$n\\in[{cfg.n_min},{cfg.n_max}]$，超时预算 {cfg.budget:,.0f} 步）",
        fontsize=13, pad=12,
    )
    ax1.grid(True, which="both", alpha=0.18)
    ax1.legend(loc="lower left", frameon=True, framealpha=0.92, fontsize=10)

    d, a, b = core["drop"], core["group_a"], core["group_b"]
    text = (
        f"组 A（随机配对）: 中位 {a['median']:,.0f} 步，超时 {a['timeout_rate']:.1%}\n"
        f"组 B（$s\\geq{cfg.threshold:.2f}$）: 中位 {b['median']:,.0f} 步，超时 {b['timeout_rate']:.1%}\n"
        f"均值下降 {d['mean_drop']:.2%}；中位下降 {d['median_drop']:.2%}\n"
        f"95% CI（均值下降）: [{d['mean_drop_ci_low']:.1%}, {d['mean_drop_ci_high']:.1%}]"
    )
    ax1.text(
        0.015, 0.975, text, transform=ax1.transAxes, va="top", ha="left",
        fontsize=9.8, linespacing=1.55,
        bbox=dict(boxstyle="round,pad=0.45", fc="white", ec="#d1d5db", alpha=0.93),
    )
    ax1.annotate(
        f"{cfg.threshold:.2f} 操作阈值", xy=(cfg.threshold, cfg.budget * 0.70),
        xytext=(cfg.threshold - 0.22, cfg.budget * 0.70),
        fontsize=10, color="#111827",
        arrowprops=dict(arrowstyle="->", color="#111827", lw=1.1),
    )

    bins = core["bins"]
    x = np.arange(len(bins))
    med = np.array([r["median_cost"] for r in bins])
    q25 = np.array([r["q25"] for r in bins])
    q75 = np.array([r["q75"] for r in bins])
    ax2.fill_between(x, q25, q75, color="#60a5fa", alpha=0.18, linewidth=0)
    ax2.plot(x, med, "o-", color="#1d4ed8", lw=1.6, ms=5.5, label="中位数")
    ax2.set_yscale("log")
    ax2.set_ylim(4e3, 3.2e6)
    ax2.yaxis.set_major_formatter(FuncFormatter(_cost_formatter))
    ax2.set_xticks(x)
    ax2.set_xticklabels(
        [f"{r['bin_low']:.2f}–{min(r['bin_high'],1.0):.2f}\n(n={r['count']})" for r in bins],
        fontsize=8.2,
    )
    ax2.axvspan(4.5, len(bins) - 0.5, color="#22c55e", alpha=0.055, zorder=0)
    ax2.axhline(cfg.budget, color="#7c3aed", ls=":", lw=1.0, alpha=0.7)
    ax2.set_xlabel("同构度分箱", fontsize=12)
    ax2.set_ylabel("验证成本（时间步）", fontsize=12)
    ax2.set_title("分箱统计：中位数（线）与 25–75% 分位带（阴影）", fontsize=11, pad=8)
    ax2.grid(True, which="both", alpha=0.18)
    ax2.legend(loc="lower left", fontsize=9)

    fig.text(
        0.01, 0.005,
        "注：成本为归一化操作步数；超时点按预算 B 截尾。绿色=同构映射命中，橙色=未命中但搜索成功，紫色×=超时。",
        fontsize=8.2, color="#4b5563",
    )
    fig.subplots_adjust(left=0.09, right=0.985, top=0.94, bottom=0.09)

    path_png = outdir / "figures" / "fig1_similarity_vs_cost.png"
    path_pdf = outdir / "figures" / "fig1_similarity_vs_cost.pdf"
    path_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path_png, dpi=220, bbox_inches="tight")
    fig.savefig(path_pdf, bbox_inches="tight")
    plt.close(fig)
    return path_png


# ---------------------------------------------------------------------------
# Scaling experiment
# ---------------------------------------------------------------------------
def scaling_experiment(cfg: Config) -> tuple[list[dict[str, Any]], dict[str, float]]:
    rng = np.random.default_rng(cfg.seed + 3)
    s_grid = [0.20, 0.50, 0.70, 0.80, 0.85, 0.90, 0.95, 0.99]
    n_grid = [16, 24, 32, 48, 64, 96, 128, 192, 256]

    rows: list[dict[str, Any]] = []
    for s in s_grid:
        p_hit = float(lsh_hit_probability(s, cfg))
        for n_task in n_grid:
            mapped = rng.random(cfg.scaling_samples) < p_hit
            cost, timeout = model_costs(
                np.full(cfg.scaling_samples, s),
                np.full(cfg.scaling_samples, n_task),
                mapped, cfg, rng=rng,
            )
            q = max(0.0, 1.0 - s)
            t_poly = cfg.fixed_cost + cfg.per_constraint_cost * n_task + (
                n_task ** 2
            ) * (1.0 + cfg.poly_penalty * q)
            t_search = cfg.fixed_cost + cfg.per_constraint_cost * n_task + (
                n_task ** 2
            ) * 2.0 ** (cfg.entropy_bits * n_task * q)
            rows.append({
                "s": s,
                "n_task": n_task,
                "p_hit": p_hit,
                "median_cost": float(np.median(cost)),
                "mean_cost": float(np.mean(cost)),
                "timeout_rate": float(np.mean(timeout)),
                "t_poly": float(t_poly),
                "t_search_uncapped": float(t_search),
            })

    high = [r for r in rows if r["s"] == 0.95 and r["n_task"] >= 32]
    slope_high = float(np.polyfit(
        np.log10([r["n_task"] for r in high]),
        np.log10([r["median_cost"] for r in high]), 1,
    )[0])

    low = [r for r in rows if r["s"] == 0.20]
    slope_low = float(np.polyfit(
        [r["n_task"] for r in low],
        [math.log2(r["t_search_uncapped"]) for r in low], 1,
    )[0])

    fit = {
        "high_s_polynomial_loglog_slope": slope_high,
        "low_s_exponential_bits_per_constraint": slope_low,
        "theoretical_high_slope": 2.0,
        "theoretical_low_slope": float(cfg.entropy_bits * 0.8),
    }
    return rows, fit


def plot_scaling(rows: list[dict[str, Any]], fit: dict[str, float],
                 cfg: Config, outdir: Path) -> Path:
    s_grid = sorted({r["s"] for r in rows})
    colors = plt.cm.viridis(np.linspace(0.05, 0.95, len(s_grid)))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 6.2))

    for s, color in zip(s_grid, colors):
        sub = sorted([r for r in rows if r["s"] == s], key=lambda r: r["n_task"])
        ax1.plot(
            [r["n_task"] for r in sub], [r["median_cost"] for r in sub],
            "o-", color=color, lw=1.4, ms=4.2, label=f"s={s:.2f}",
        )
    ax1.axhline(cfg.budget, color="#7c3aed", ls=":", lw=1.2, label="超时预算 B")
    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_xlabel("任务规模 n（约束数，log）", fontsize=11)
    ax1.set_ylabel("中位验证成本（时间步，log）", fontsize=11)
    ax1.set_title("(a) 不同同构度下的标度曲线", fontsize=12)
    ax1.grid(True, which="both", alpha=0.18)
    ax1.legend(fontsize=8.2, ncol=2, loc="upper left", framealpha=0.9)
    ax1.text(
        0.03, 0.03,
        f"高同构 s=0.95：log–log 斜率 ≈ {fit['high_s_polynomial_loglog_slope']:.2f}（理论 2）\n"
        f"低同构 s=0.20：log2 T 斜率 ≈ {fit['low_s_exponential_bits_per_constraint']:.3f} bit/约束",
        transform=ax1.transAxes, fontsize=9.2, va="bottom",
        bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#d1d5db", alpha=0.9),
    )

    n_curve = np.linspace(24, 256, 300)
    with np.errstate(divide="ignore", invalid="ignore"):
        q_crit = np.log2(cfg.budget / (n_curve ** 2)) / (cfg.entropy_bits * n_curve)
    s_crit = 1.0 - q_crit
    valid = (s_crit > 0.0) & (s_crit < 1.0)
    ax2.plot(n_curve[valid], s_crit[valid], color="#dc2626", lw=2.0, label="$s_c(n)$")
    ax2.axhline(cfg.threshold, color="#111827", ls="--", lw=1.2,
                label=f"{cfg.threshold:.2f} 操作阈值")
    ax2.axvline(128, color="#6b7280", ls=":", lw=1.0)
    s_at_128 = float(1.0 - np.log2(cfg.budget / 128.0 ** 2) / (cfg.entropy_bits * 128.0))
    ax2.scatter([128], [s_at_128], s=60, color="#dc2626", zorder=5)
    ax2.annotate(
        f"n=128 → $s_c$≈{s_at_128:.3f}",
        xy=(128, s_at_128), xytext=(150, s_at_128 - 0.10),
        fontsize=10, arrowprops=dict(arrowstyle="->", color="#374151"),
    )
    ax2.text(
        0.05, 0.90,
        "临界线下方：搜索路径超出预算\n临界线上方：可由映射路径完成",
        transform=ax2.transAxes, fontsize=9.5, va="top",
        bbox=dict(boxstyle="round,pad=0.35", fc="#fff7ed", ec="#fdba74", alpha=0.95),
    )
    ax2.set_xlim(24, 256)
    ax2.set_ylim(0.35, 1.0)
    ax2.set_xlabel("任务规模 n", fontsize=11)
    ax2.set_ylabel("临界同构度 $s_c$", fontsize=11)
    ax2.set_title("(b) 临界同构度随任务规模上移", fontsize=12)
    ax2.grid(alpha=0.2)
    ax2.legend(fontsize=9, loc="lower right")

    fig.suptitle("图 2｜标度验证：映射路径近似 n²，搜索路径呈指数增长", fontsize=14, y=1.02)
    fig.tight_layout()
    path_png = outdir / "figures" / "fig2_scaling_and_threshold.png"
    path_pdf = outdir / "figures" / "fig2_scaling_and_threshold.pdf"
    path_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path_png, dpi=220, bbox_inches="tight")
    fig.savefig(path_pdf, bbox_inches="tight")
    plt.close(fig)
    return path_png


# ---------------------------------------------------------------------------
# Ablation
# ---------------------------------------------------------------------------
def ablation_experiment(core: dict[str, Any], cfg: Config) -> list[dict[str, Any]]:
    """Five modes: full, no_mapping, oracle_mapping, shuffled_gate, random_split."""
    arr = core["arrays"]
    s, n_task, mapped = arr["s"], arr["n_task"], arr["mapped"]
    gA = arr["group"] == "A"
    gB = arr["group"] == "B"

    rng = np.random.default_rng(cfg.seed + 4)
    rows: list[dict[str, Any]] = []

    full_cost, full_timeout = model_costs(s, n_task, mapped, cfg, rng=rng)

    def add_row(name: str, cost: np.ndarray, timeout: np.ndarray,
                mask_a: np.ndarray, mask_b: np.ndarray, gate: np.ndarray) -> None:
        a = describe_cost(cost[mask_a], timeout[mask_a], gate[mask_a])
        b = describe_cost(cost[mask_b], timeout[mask_b], gate[mask_b])
        rows.append({
            "mode": name,
            "mean_A": a["mean"], "median_A": a["median"], "timeout_A": a["timeout_rate"],
            "mean_B": b["mean"], "median_B": b["median"], "timeout_B": b["timeout_rate"],
            "drop_mean": float(1.0 - b["mean"] / a["mean"]),
            "drop_median": float(1.0 - b["median"] / a["median"]),
            "mapped_rate_A": a.get("mapped_rate", float("nan")),
            "mapped_rate_B": b.get("mapped_rate", float("nan")),
        })

    add_row("full", full_cost, full_timeout, gA, gB, mapped)

    for name, gate in {
        "no_mapping": np.zeros_like(mapped),
        "oracle_mapping": np.ones_like(mapped),
        "shuffled_gate": rng.permutation(mapped),
    }.items():
        cost, timeout = model_costs(s, n_task, gate, cfg, rng=rng)
        add_row(name, cost, timeout, gA, gB, gate)

    # Placebo: split random group A in half, keep the full mechanism.
    a_idx = np.flatnonzero(gA)
    rng.shuffle(a_idx)
    half = a_idx.size // 2
    mask_a2 = np.zeros_like(gA, dtype=bool)
    mask_b2 = np.zeros_like(gA, dtype=bool)
    mask_a2[a_idx[:half]] = True
    mask_b2[a_idx[half:]] = True
    add_row("random_split", full_cost, full_timeout, mask_a2, mask_b2, mapped)

    return rows


# ---------------------------------------------------------------------------
# Sensitivity
# ---------------------------------------------------------------------------
def sensitivity_experiment(cfg: Config) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    n_ref = 128

    for r in [16, 18, 20, 22, 24]:
        for L in [64, 128, 256]:
            p85 = float(lsh_hit_probability(0.85, cfg, tables=L, band_bits=r))
            p90 = float(lsh_hit_probability(0.90, cfg, tables=L, band_bits=r))
            p95 = float(lsh_hit_probability(0.95, cfg, tables=L, band_bits=r))
            q85 = 0.15
            t_map = cfg.fixed_cost + cfg.per_constraint_cost * n_ref + (
                n_ref ** 2
            ) * (1 + cfg.poly_penalty * q85)
            t_gen = cfg.fixed_cost + cfg.per_constraint_cost * n_ref + (
                n_ref ** 2
            ) * 2.0 ** (cfg.entropy_bits * n_ref * q85)
            mean_hi = p85 * t_map + (1.0 - p85) * min(t_gen, cfg.budget)
            baseline = min(
                cfg.fixed_cost + cfg.per_constraint_cost * n_ref
                + (n_ref ** 2) * 2.0 ** (cfg.entropy_bits * n_ref * 0.80),
                cfg.budget,
            )
            rows.append({
                "kind": "lsh",
                "param": f"r={r},L={L}",
                "r": r, "L": L,
                "p_hit_085": p85, "p_hit_090": p90, "p_hit_095": p95,
                "expected_drop_at_085": float(1.0 - mean_hi / baseline),
                "s_c_at_128": float("nan"),
            })

    for h0 in [0.20, 0.30, 0.35, 0.40, 0.50]:
        q_crit = math.log2(cfg.budget / (n_ref ** 2)) / (h0 * n_ref)
        rows.append({
            "kind": "entropy",
            "param": f"H0={h0:.2f}",
            "r": float("nan"), "L": float("nan"),
            "p_hit_085": float("nan"), "p_hit_090": float("nan"), "p_hit_095": float("nan"),
            "expected_drop_at_085": float("nan"),
            "s_c_at_128": float(1.0 - q_crit),
        })
    return rows


# ---------------------------------------------------------------------------
# Export / CLI
# ---------------------------------------------------------------------------
def _write_csv(path: Path, rows: Iterable[dict[str, Any]],
               fieldnames: list[str] | None = None) -> None:
    rows = list(rows)
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = fieldnames or list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def print_summary(core: dict[str, Any], cfg: Config) -> None:
    a, b, d, th = core["group_a"], core["group_b"], core["drop"], core["threshold"]
    print("=" * 78)
    print("同构约束下的验证成本坍缩：核心结果")
    print("=" * 78)
    print(f"智能体: {cfg.n_agents:,} | 特征维数: {cfg.dim} | 任务规模 n: {cfg.n_min}–{cfg.n_max}")
    print(f"组 A（随机配对）: n={a['n']}, 均值={a['mean']:,.0f}, 中位={a['median']:,.0f}, "
          f"超时={a['timeout_rate']:.2%}")
    print(f"组 B（s>={cfg.threshold:.2f}）: n={b['n']}, 均值={b['mean']:,.0f}, 中位={b['median']:,.0f}, "
          f"超时={b['timeout_rate']:.2%}")
    print(f"均值成本下降: {d['mean_drop']:.2%}  "
          f"95% CI [{d['mean_drop_ci_low']:.2%}, {d['mean_drop_ci_high']:.2%}]")
    print(f"中位成本下降: {d['median_drop']:.2%}  "
          f"[{d['median_drop_ci_low']:.2%}, {d['median_drop_ci_high']:.2%}]")
    print(f"高同构 vs 低同构（s<0.5）: 均值下降 {th['mean_drop_high_vs_low']:.2%}, "
          f"中位下降 {th['median_drop_high_vs_low']:.2%}")
    print(f"效应量 P(T_B < T_A): {d['p_b_less_a']:.4f}")
    print("-" * 78)
    print("分箱（中位数 / 超时率 / 映射命中率）:")
    for r in core["bins"]:
        print(f"  s∈[{r['bin_low']:.2f},{min(r['bin_high'],1.0):.2f})  n={r['count']:5d}  "
              f"median={r['median_cost']:10,.0f}  timeout={r['timeout_rate']:6.1%}  "
              f"mapped={r['mapped_rate']:6.1%}")
    print("=" * 78)


def run_all(cfg: Config = CFG, outdir: str | Path = ".") -> dict[str, Any]:
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "figures").mkdir(exist_ok=True)
    (outdir / "data").mkdir(exist_ok=True)

    core = run_core(cfg)
    scatter_path = plot_scatter(core, cfg, outdir)

    scaling_rows, scaling_fit = scaling_experiment(cfg)
    scaling_path = plot_scaling(scaling_rows, scaling_fit, cfg, outdir)

    ablation = ablation_experiment(core, cfg)
    sensitivity = sensitivity_experiment(cfg)

    _write_csv(outdir / "data" / "pairs.csv", core["records"])
    _write_csv(outdir / "data" / "bins.csv", core["bins"])
    _write_csv(outdir / "data" / "scaling.csv", scaling_rows)
    _write_csv(outdir / "data" / "ablation.csv", ablation)
    _write_csv(outdir / "data" / "sensitivity.csv", sensitivity)

    results = {
        "meta": {
            "title": "Isomorphism-constrained verification cost collapse",
            "unit": "normalized time steps, not wall-clock seconds",
            "caveat": "Not a proof of P=NP; a conditional, amortized online-cost simulation.",
        },
        "config": asdict(cfg),
        "core": {k: v for k, v in core.items() if k not in {"records", "arrays"}},
        "scaling_fit": scaling_fit,
        "scaling": scaling_rows,
        "ablation": ablation,
        "sensitivity": sensitivity,
        "artifacts": {
            "scatter_png": str(scatter_path),
            "scaling_png": str(scaling_path),
            "pairs_csv": str(outdir / "data" / "pairs.csv"),
            "bins_csv": str(outdir / "data" / "bins.csv"),
            "scaling_csv": str(outdir / "data" / "scaling.csv"),
            "ablation_csv": str(outdir / "data" / "ablation.csv"),
            "sensitivity_csv": str(outdir / "data" / "sensitivity.csv"),
        },
    }
    with (outdir / "data" / "results.json").open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=_jsonable)

    print_summary(core, cfg)
    print(f"图 1: {scatter_path}")
    print(f"图 2: {scaling_path}")
    print(f"数据: {outdir / 'data'}")
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="同构约束下的验证成本坍缩仿真")
    parser.add_argument("--outdir", default=".", help="输出目录")
    parser.add_argument("--seed", type=int, default=CFG.seed)
    parser.add_argument("--agents", type=int, default=CFG.n_agents)
    parser.add_argument("--group-size", type=int, default=CFG.n_group_a)
    parser.add_argument("--threshold", type=float, default=CFG.threshold)
    args = parser.parse_args(argv)

    cfg = replace(
        CFG, seed=args.seed, n_agents=args.agents,
        n_group_a=args.group_size, n_group_b=args.group_size,
        threshold=args.threshold,
    )
    run_all(cfg, args.outdir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
