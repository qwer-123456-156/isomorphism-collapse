"""Contaminated isomorphism-collapse simulation.

Upgrade of ``isomorphism_collapse.py`` with three real-world contaminants:

1. Feature jitter: additive Gaussian noise with sigma=0.05 on every feature
   coordinate, at every verification observation.  With D=96 this is a large
   perturbation (noise norm ~= 0.49), which is exactly the point: "5% per
   coordinate" is not "5% of vector norm".
2. Pseudo-isomorphic adversaries: 5% of agents are placed near a target
   schema centroid with cosine similarity ~0.90, but carry a different schema
   label.  They can collide in LSH and pass some certificate checks.
3. Heavy-tailed population: schema-family sizes follow a Pareto(alpha=2.5)
   law, and individual fidelity follows a Beta(0.55, 2.5) law.  The resulting
   pair-similarity distribution has a long upper tail.

We report both timeout rate and false-accept rate.  A false accept is a cheap
but wrong verification: the mapping certificate was accepted although the two
agents do not share a schema.  This is the key danger of "similarity-only"
gating.

The clean baseline is still available in ``isomorphism_collapse.py``.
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

import isomorphism_collapse as base

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class NoiseConfig:
    """Contamination parameters layered on top of the clean simulation."""

    base_cfg: base.Config = base.CFG

    # Heavy-tailed population
    heavy_tail: bool = True
    tail_alpha: float = 2.5          # Pareto family-size exponent
    eta_low: float = 0.08
    eta_high: float = 1.20
    eta_beta_a: float = 0.55
    eta_beta_b: float = 2.50

    # Adversarial pseudo-isomorphism
    adversarial_fraction: float = 0.05
    adversarial_similarity: float = 0.90

    # Feature jitter
    jitter_sigma: float = 0.05       # per-coordinate Gaussian sigma
    jitter_observations: int = 1     # m independent observations averaged

    # Certificate verification
    check_samples: int = 4           # k checks per certificate
    p_genuine_pass: float = 0.998    # per-check pass rate for true mapping
    p_adversarial_pass: float = 0.80 # per-check pass rate for pseudo-isomorphic
    p_random_pass: float = 0.50      # per-check pass rate for random wrong mapping

    # Cost of contamination controls (normalized steps)
    observation_cost: float = 256.0
    check_cost: float = 128.0

    def label(self) -> str:
        return (
            f"tail={self.heavy_tail}, adv={self.adversarial_fraction:.0%}, "
            f"jit={self.jitter_sigma:.2f}, m={self.jitter_observations}, k={self.check_samples}"
        )


def scenario_specs() -> dict[str, NoiseConfig]:
    """Five scenarios: clean, tail+adversary, naive noise, avg-only, robust."""
    common = base.CFG
    clean = NoiseConfig(
        base_cfg=common, heavy_tail=False, adversarial_fraction=0.0,
        jitter_sigma=0.0, jitter_observations=1, check_samples=4,
    )
    tail_adv = NoiseConfig(
        base_cfg=common, heavy_tail=True, adversarial_fraction=0.05,
        jitter_sigma=0.0, jitter_observations=1, check_samples=4,
    )
    naive = NoiseConfig(
        base_cfg=common, heavy_tail=True, adversarial_fraction=0.05,
        jitter_sigma=0.05, jitter_observations=1, check_samples=4,
    )
    avg_only = NoiseConfig(
        base_cfg=common, heavy_tail=True, adversarial_fraction=0.05,
        jitter_sigma=0.05, jitter_observations=8, check_samples=4,
    )
    robust = NoiseConfig(
        base_cfg=common, heavy_tail=True, adversarial_fraction=0.05,
        jitter_sigma=0.05, jitter_observations=8, check_samples=12,
    )
    return {
        "clean": clean,
        "tail_adv": tail_adv,
        "naive": naive,
        "avg_only": avg_only,
        "robust": robust,
    }


# ---------------------------------------------------------------------------
# Population
# ---------------------------------------------------------------------------
@dataclass
class NoisyPopulation:
    features: np.ndarray
    family: np.ndarray
    eta: np.ndarray
    adversarial: np.ndarray
    bits: np.ndarray
    similarity: np.ndarray
    projections: np.ndarray
    cfg: base.Config


def _normalize_rows(x: np.ndarray) -> np.ndarray:
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def build_population(spec: NoiseConfig) -> NoisyPopulation:
    """Heavy-tailed population + 5% pseudo-isomorphic adversaries."""
    cfg = spec.base_cfg
    rng = np.random.default_rng(cfg.seed)
    n, d, k = cfg.n_agents, cfg.dim, cfg.n_archetypes

    centroids = _normalize_rows(rng.normal(size=(k, d)))

    if spec.heavy_tail:
        # Pareto family sizes: a few large schemas dominate the high-similarity tail.
        weights = rng.pareto(spec.tail_alpha, size=k) + 1.0
        probs = weights / weights.sum()
        family = rng.choice(k, size=n, p=probs)
        # Beta fidelity has a heavy left tail near 0 -> many near-duplicates.
        u = rng.beta(spec.eta_beta_a, spec.eta_beta_b, size=n)
        eta = spec.eta_low + (spec.eta_high - spec.eta_low) * u
    else:
        family = rng.integers(0, k, size=n)
        eta = rng.uniform(cfg.eta_low, cfg.eta_high, size=n)

    raw = centroids[family] + (eta / math.sqrt(d))[:, None] * rng.normal(size=(n, d))
    features = _normalize_rows(np.clip(raw, -1.0, 1.0))

    adversarial = np.zeros(n, dtype=bool)
    n_adv = int(round(spec.adversarial_fraction * n))
    if n_adv > 0 and k >= 2:
        adv_idx = rng.choice(n, size=n_adv, replace=False)
        # Size-biased targets: large families attract more mimics.
        targets = family[rng.integers(0, n, size=n_adv)]
        delta = math.sqrt(max(1.0 / spec.adversarial_similarity ** 2 - 1.0, 0.0))
        for a, target in zip(adv_idx, targets):
            v = rng.normal(size=d)
            v -= np.dot(v, centroids[target]) * centroids[target]
            v /= max(np.linalg.norm(v), 1e-12)
            x = centroids[target] + delta * v
            features[a] = _normalize_rows(np.clip(x[None, :], -1.0, 1.0))[0]
            # The true schema is different from the target schema.
            family[a] = (int(target) + 1 + int(rng.integers(0, k - 1))) % k
            adversarial[a] = True

    # LSH is built on the clean reference embeddings.
    projections = rng.normal(size=(d, cfg.lsh_tables * cfg.lsh_band_bits))
    signatures = (features @ projections) > 0.0
    bits = signatures.reshape(n, cfg.lsh_tables, cfg.lsh_band_bits)
    similarity = np.clip(features @ features.T, -1.0, 1.0)

    return NoisyPopulation(features, family, eta, adversarial, bits, similarity, projections, cfg)


# ---------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------
@dataclass
class NoiseSample:
    i: np.ndarray
    j: np.ndarray
    s_clean: np.ndarray
    group: np.ndarray
    n_task: np.ndarray
    same_schema: np.ndarray
    adv_pair: np.ndarray


def sample_pairs(pop: NoisyPopulation, spec: NoiseConfig) -> NoiseSample:
    """Group A random, group B clean-similarity >=0.85, plus scatter extras."""
    cfg = spec.base_cfg
    rng = np.random.default_rng(cfg.seed + 1)
    iu = np.triu_indices(cfg.n_agents, 1)
    s_all = pop.similarity[iu]
    m = s_all.size

    a_idx = rng.choice(m, size=min(cfg.n_group_a, m), replace=False)
    used = np.zeros(m, dtype=bool)
    used[a_idx] = True

    high_idx = np.flatnonzero((s_all >= cfg.threshold) & (~used))
    if high_idx.size < cfg.n_group_b:
        high_idx = np.argsort(s_all)[-cfg.n_group_b:]
    b_idx = rng.choice(high_idx, size=min(cfg.n_group_b, high_idx.size), replace=False)
    used[b_idx] = True

    remaining = np.flatnonzero(~used)
    extra_random = rng.choice(
        remaining, size=min(cfg.n_extra_random, remaining.size), replace=False
    )
    used[extra_random] = True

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
    s_clean = s_all[pair_idx]
    same_schema = pop.family[i] == pop.family[j]
    adv_pair = (pop.adversarial[i] | pop.adversarial[j]) & (~same_schema)
    n_task = rng.integers(cfg.n_min, cfg.n_max + 1, size=pair_idx.size)

    return NoiseSample(i, j, s_clean, group, n_task, same_schema, adv_pair)


# ---------------------------------------------------------------------------
# Contaminated evaluation
# ---------------------------------------------------------------------------
@dataclass
class NoiseResult:
    spec: NoiseConfig
    s_clean: np.ndarray
    s_obs: np.ndarray
    cost: np.ndarray
    timeout: np.ndarray
    candidate: np.ndarray
    accepted: np.ndarray
    correct: np.ndarray
    false_accept: np.ndarray
    false_reject: np.ndarray
    n_task: np.ndarray
    group: np.ndarray
    same_schema: np.ndarray
    adv_pair: np.ndarray


def evaluate(pop: NoisyPopulation, sample: NoiseSample, spec: NoiseConfig,
             seed_offset: int = 100) -> NoiseResult:
    """Add jitter, retrieve LSH candidates, verify certificates, compute cost."""
    cfg = spec.base_cfg
    rng = np.random.default_rng(cfg.seed + seed_offset)
    p = sample.i.size
    d = cfg.dim

    idx = np.concatenate([sample.i, sample.j])
    if spec.jitter_sigma > 0.0:
        # Averaging m observations is equivalent to one observation with sigma/sqrt(m).
        sigma_eff = spec.jitter_sigma / math.sqrt(max(1, spec.jitter_observations))
        obs = pop.features[idx] + sigma_eff * rng.normal(size=(2 * p, d))
        obs = _normalize_rows(obs)
    else:
        obs = pop.features[idx].copy()

    bi, bj = obs[:p], obs[p:]
    bits_i = ((bi @ pop.projections) > 0.0).reshape(
        p, cfg.lsh_tables, cfg.lsh_band_bits
    )
    bits_j = ((bj @ pop.projections) > 0.0).reshape(
        p, cfg.lsh_tables, cfg.lsh_band_bits
    )
    candidate = np.any(np.all(bits_i == bits_j, axis=2), axis=1)
    s_obs = np.sum(bi * bj, axis=1)

    # Certificate verification: k independent checks.
    p_pass = np.where(
        sample.same_schema, spec.p_genuine_pass,
        np.where(sample.adv_pair, spec.p_adversarial_pass, spec.p_random_pass),
    )
    p_accept = p_pass ** spec.check_samples
    accepted = candidate & (rng.random(p) < p_accept)

    correct = accepted & sample.same_schema
    false_accept = accepted & (~sample.same_schema)
    false_reject = candidate & sample.same_schema & (~accepted)

    # Cost model: same n^2 / exponential envelopes as the clean simulation,
    # plus the real cost of m observations and k verification checks.
    q = np.clip(1.0 - s_obs, 0.0, 1.5)
    n_f = sample.n_task.astype(float)
    overhead = (
        spec.jitter_observations * spec.observation_cost
        + spec.check_samples * spec.check_cost
    )
    t_map = cfg.fixed_cost + cfg.per_constraint_cost * n_f + (
        n_f ** 2
    ) * (1.0 + cfg.poly_penalty * q) + overhead
    t_search = cfg.fixed_cost + cfg.per_constraint_cost * n_f + (
        n_f ** 2
    ) * np.exp2(np.minimum(cfg.entropy_bits * n_f * q, 60.0)) + overhead

    cost = np.where(accepted, t_map, np.minimum(t_search, cfg.budget))
    timeout = (~accepted) & (t_search >= cfg.budget)

    return NoiseResult(
        spec=spec, s_clean=sample.s_clean, s_obs=s_obs, cost=cost,
        timeout=timeout, candidate=candidate, accepted=accepted,
        correct=correct, false_accept=false_accept, false_reject=false_reject,
        n_task=sample.n_task, group=sample.group, same_schema=sample.same_schema,
        adv_pair=sample.adv_pair,
    )


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def describe(res: NoiseResult, mask: np.ndarray) -> dict[str, float]:
    cost = res.cost[mask]
    accepted = res.accepted[mask]
    correct = res.correct[mask]
    fa = res.false_accept[mask]
    fr = res.false_reject[mask]
    timeout = res.timeout[mask]
    candidate = res.candidate[mask]
    n_acc = int(accepted.sum())
    n_correct = int(correct.sum())
    return {
        "n": int(mask.sum()),
        "mean_cost": float(cost.mean()),
        "median_cost": float(np.median(cost)),
        "p99_cost": float(np.quantile(cost, 0.99)),
        "candidate_rate": float(candidate.mean()),
        "accept_rate": float(accepted.mean()),
        "correct_accept_rate": float(correct.mean()),
        "timeout_rate": float(timeout.mean()),
        "false_accept_rate": float(fa.mean()),
        "false_accept_conditional": float(fa.sum() / n_acc) if n_acc else 0.0,
        "false_reject_rate": float(fr.mean()),
        "precision": float(n_correct / n_acc) if n_acc else 0.0,
        "cost_per_correct": float(cost.sum() / n_correct) if n_correct else float("inf"),
        "mean_s_clean": float(res.s_clean[mask].mean()),
        "mean_s_obs": float(res.s_obs[mask].mean()),
    }


def binned(res: NoiseResult, use_clean: bool = False,
           edges: list[float] | None = None) -> list[dict[str, Any]]:
    """Bin metrics by observed similarity (default) or true/clean similarity."""
    edges = edges or [-1.0, 0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0001]
    score = res.s_clean if use_clean else res.s_obs
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (score >= lo) & (score < hi)
        if not np.any(mask):
            continue
        d = describe(res, mask)
        rows.append({
            "bin_low": float(lo), "bin_high": float(hi),
            "bin_center": float((lo + min(hi, 1.0)) / 2.0),
            **{k: d[k] for k in [
                "n", "timeout_rate", "false_accept_rate",
                "false_accept_conditional", "correct_accept_rate",
                "mean_cost", "median_cost", "precision",
            ]},
        })
    return rows


def run_scenario(name: str, spec: NoiseConfig) -> dict[str, Any]:
    pop = build_population(spec)
    sample = sample_pairs(pop, spec)
    res = evaluate(pop, sample, spec)

    gA = res.group == "A"
    gB = res.group == "B"
    clean_high = res.s_clean >= spec.base_cfg.threshold
    obs_high = res.s_obs >= spec.base_cfg.threshold
    obs_near = (res.s_obs >= 0.80) & (res.s_obs < 0.85)
    adv_high = sample.adv_pair & clean_high

    return {
        "name": name,
        "spec": spec,
        "population": {
            "n_agents": spec.base_cfg.n_agents,
            "n_adversarial": int(pop.adversarial.sum()),
            "n_families": spec.base_cfg.n_archetypes,
            "family_size_max": int(np.bincount(pop.family).max()),
            "similarity_q90": float(np.quantile(pop.similarity[np.triu_indices(spec.base_cfg.n_agents, 1)], 0.90)),
            "similarity_q99": float(np.quantile(pop.similarity[np.triu_indices(spec.base_cfg.n_agents, 1)], 0.99)),
            "n_adv_high_s": int(adv_high.sum()),
            "mean_s_adv_high": float(res.s_clean[adv_high].mean()) if np.any(adv_high) else 0.0,
        },
        "overall": describe(res, np.ones(res.cost.size, dtype=bool)),
        "group_a": describe(res, gA),
        "group_b": describe(res, gB),
        "clean_high": describe(res, clean_high),
        "obs_high": describe(res, obs_high),
        "obs_near": describe(res, obs_near),
        "bins": binned(res),
        "bins_clean": binned(res, use_clean=True),
        "res": res,
    }


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def _cost_formatter(x: float, _pos: int) -> str:
    if x >= 1e6:
        return f"{x/1e6:.1f}M"
    if x >= 1e3:
        return f"{x/1e3:.0f}k"
    return f"{x:.0f}"


def plot_phase(results: dict[str, dict[str, Any]], outdir: Path) -> Path:
    names = ["tail_adv", "naive", "robust"]
    titles = {
        "tail_adv": "(a) 无抖动：5% 伪同构 + 重尾",
        "naive": "(b) 朴素 5% 抖动：m=1",
        "robust": "(c) 鲁棒：m=8, k=12",
    }
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.6), sharey=True)

    for ax, name in zip(axes, names):
        r = results[name]
        res = r["res"]
        correct = res.correct & (~res.timeout)
        fa = res.false_accept
        to = res.timeout
        fb = (~res.accepted) & (~res.timeout)

        ax.scatter(res.s_obs[correct], res.cost[correct], s=12, c="#0f9d58",
                   alpha=0.42, linewidths=0, label="正确验证", rasterized=True)
        ax.scatter(res.s_obs[fb], res.cost[fb], s=14, c="#f59e0b",
                   alpha=0.45, linewidths=0, label="回退后成功", rasterized=True)
        ax.scatter(res.s_obs[fa], res.cost[fa], s=34, c="#dc2626", marker="^",
                   alpha=0.85, linewidths=0.4, label="错误接受", rasterized=True)
        ax.scatter(res.s_obs[to], res.cost[to], s=22, c="#7c3aed", marker="x",
                   alpha=0.45, linewidths=0.7, label="超时", rasterized=True)

        ax.axvline(0.85, color="#111827", ls="--", lw=1.2)
        ax.axhline(r["spec"].base_cfg.budget, color="#7c3aed", ls=":", lw=1.0, alpha=0.6)
        ax.set_yscale("log")
        ax.set_ylim(4e3, 3.2e6)
        ax.set_xlim(-1.02, 1.0)
        ax.yaxis.set_major_formatter(FuncFormatter(_cost_formatter))
        ax.set_xlabel("观测同构度 $s_{obs}$", fontsize=10.5)
        if ax is axes[0]:
            ax.set_ylabel("验证成本（时间步）", fontsize=11)
        ax.set_title(titles[name], fontsize=11.5)
        ax.grid(True, which="both", alpha=0.16)

        gb = r["group_b"]
        text = (
            f"组 B（真 $s\\geq0.85$）\n"
            f"观测 $s\\geq0.85$: {r['obs_high']['n']} 条\n"
            f"超时: {gb['timeout_rate']:.1%}\n"
            f"错误接受: {gb['false_accept_rate']:.1%}\n"
            f"中位成本: {gb['median_cost']:,.0f}"
        )
        ax.text(
            0.015, 0.975, text, transform=ax.transAxes, va="top", fontsize=8.8,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#d1d5db", alpha=0.93),
        )

    axes[0].legend(loc="lower left", fontsize=8.4, framealpha=0.92)
    fig.suptitle(
        "图 3｜污染环境下的同构—验证成本相图：抖动把高同构区推离 0.85，错误接受以红色三角标出",
        fontsize=13.5, y=1.02,
    )
    fig.tight_layout()
    path_png = outdir / "figures" / "fig3_noise_phase.png"
    path_pdf = outdir / "figures" / "fig3_noise_phase.pdf"
    path_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path_png, dpi=220, bbox_inches="tight")
    fig.savefig(path_pdf, bbox_inches="tight")
    plt.close(fig)
    return path_png


def plot_metrics(results: dict[str, dict[str, Any]], outdir: Path) -> Path:
    names = ["tail_adv", "naive", "avg_only", "robust"]
    labels = {
        "tail_adv": "无抖动（仅伪同构+重尾）",
        "naive": "朴素抖动 m=1",
        "avg_only": "仅平均 m=8, k=4",
        "robust": "平均+挑战 m=8, k=12",
    }
    colors = {
        "tail_adv": "#111827",
        "naive": "#dc2626",
        "avg_only": "#d97706",
        "robust": "#0f9d58",
    }
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.6), sharex=True)

    for name in names:
        bins = results[name]["bins_clean"]
        x = [b["bin_center"] for b in bins]
        ax1.plot(x, [b["timeout_rate"] for b in bins], "o-", color=colors[name],
                 lw=1.6, ms=4.5, label=labels[name])
        ax2.plot(x, [b["false_accept_rate"] for b in bins], "o-", color=colors[name],
                 lw=1.6, ms=4.5, label=labels[name])

    for ax, title, ylabel in [
        (ax1, "(a) 超时率 vs 真实同构度", "超时率"),
        (ax2, "(b) 错误接受率 vs 真实同构度", "错误接受率"),
    ]:
        ax.axvline(0.85, color="#111827", ls="--", lw=1.1)
        ax.set_ylim(-0.02, 1.02)
        ax.set_xlim(-1.02, 1.0)
        ax.set_xlabel("真实同构度 $s_{clean}$", fontsize=11)
        ax.set_ylabel(ylabel, fontsize=11)
        ax.set_title(title, fontsize=12)
        ax.grid(alpha=0.2)
        ax.legend(fontsize=8.5, loc="upper right", framealpha=0.9)

    ax1.text(0.02, 0.05, "0.85 左侧：朴素抖动造成超时墙", transform=ax1.transAxes,
             fontsize=9, color="#7f1d1d",
             bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec="#fca5a5", alpha=0.95))
    ax2.text(0.02, 0.52, "高同构区：伪同构被错误接受", transform=ax2.transAxes,
             fontsize=9, color="#7f1d1d",
             bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec="#fca5a5", alpha=0.95))

    fig.suptitle("图 4｜按真实同构度分箱：0.85 附近的超时率与错误接受率", fontsize=13.5, y=1.02)
    fig.tight_layout()
    path_png = outdir / "figures" / "fig4_noise_metrics.png"
    path_pdf = outdir / "figures" / "fig4_noise_metrics.pdf"
    fig.savefig(path_png, dpi=220, bbox_inches="tight")
    fig.savefig(path_pdf, bbox_inches="tight")
    plt.close(fig)
    return path_png


# ---------------------------------------------------------------------------
# Export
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


def _compact(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "n", "mean_cost", "median_cost", "p99_cost", "candidate_rate",
        "accept_rate", "correct_accept_rate", "timeout_rate",
        "false_accept_rate", "false_accept_conditional", "false_reject_rate",
        "precision", "cost_per_correct", "mean_s_clean", "mean_s_obs",
    ]
    return {k: row[k] for k in keys}


def run_all(outdir: str | Path = ".",
            specs: dict[str, NoiseConfig] | None = None) -> dict[str, Any]:
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "figures").mkdir(exist_ok=True)
    (outdir / "data").mkdir(exist_ok=True)

    specs = specs or scenario_specs()
    results = {name: run_scenario(name, spec) for name, spec in specs.items()}

    phase_path = plot_phase(results, outdir)
    metrics_path = plot_metrics(results, outdir)

    summary_rows = []
    bin_rows = []
    for name, r in results.items():
        row = {"scenario": name, "label": r["spec"].label()}
        row.update(_compact(r["group_b"]))
        summary_rows.append(row)
        for b in r["bins"]:
            bin_rows.append({"scenario": name, "score": "observed", **b})
        for b in r["bins_clean"]:
            bin_rows.append({"scenario": name, "score": "clean", **b})

    _write_csv(outdir / "data" / "noise_scenarios.csv", summary_rows)
    _write_csv(outdir / "data" / "noise_bins.csv", bin_rows)

    payload = {
        "meta": {
            "title": "Contaminated isomorphism-collapse simulation",
            "unit": "normalized operation steps",
            "jitter": "per-coordinate Gaussian sigma=0.05; m observations averaged",
            "error_definition": "false accept = accepted certificate with different latent schema",
        },
        "scenarios": {
            name: {
                "spec": {**asdict(r["spec"]), "base_cfg": asdict(r["spec"].base_cfg)},
                "population": r["population"],
                "overall": r["overall"],
                "group_a": r["group_a"],
                "group_b": r["group_b"],
                "clean_high": r["clean_high"],
                "obs_high": r["obs_high"],
                "obs_near": r["obs_near"],
                "bins": r["bins"],
                "bins_clean": r["bins_clean"],
            }
            for name, r in results.items()
        },
        "artifacts": {
            "phase_png": str(phase_path),
            "metrics_png": str(metrics_path),
            "summary_csv": str(outdir / "data" / "noise_scenarios.csv"),
            "bins_csv": str(outdir / "data" / "noise_bins.csv"),
        },
    }
    with (outdir / "data" / "noise_results.json").open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=_jsonable)

    print("=" * 88)
    print("污染环境下的同构坍缩：场景汇总（组 B = 真实 s>=0.85）")
    print("=" * 88)
    print(f"{'scenario':10s} {'timeout':>8s} {'FA':>8s} {'FA|acc':>8s} {'correct':>8s} "
          f"{'median':>10s} {'mean':>10s} {'cost/correct':>14s}")
    for r in summary_rows:
        print(f"{r['scenario']:10s} {r['timeout_rate']:8.2%} {r['false_accept_rate']:8.2%} "
              f"{r['false_accept_conditional']:8.2%} {r['correct_accept_rate']:8.2%} "
              f"{r['median_cost']:10,.0f} {r['mean_cost']:10,.0f} {r['cost_per_correct']:14,.0f}")
    print("-" * 88)
    for name, r in results.items():
        print(f"{name:10s} 观测 s>=0.85: {r['obs_high']['n']:5d} 条 | "
              f"真 s>=0.85 组 B 超时: {r['group_b']['timeout_rate']:.2%} | "
              f"错误接受: {r['group_b']['false_accept_rate']:.2%}")
    for name in ["naive", "robust"]:
        near = results[name]["obs_near"]
        print(f"{name:10s} 观测 s∈[0.80,0.85): n={near['n']}, "
              f"timeout={near['timeout_rate']:.2%}, FA={near['false_accept_rate']:.2%}")
    print(f"图 3: {phase_path}")
    print(f"图 4: {metrics_path}")
    print(f"数据: {outdir / 'data'}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="污染环境下的同构坍缩仿真")
    parser.add_argument("--outdir", default=".")
    parser.add_argument("--seed", type=int, default=base.CFG.seed)
    args = parser.parse_args(argv)

    specs = scenario_specs()
    seeded = {
        name: replace(spec, base_cfg=replace(spec.base_cfg, seed=args.seed))
        for name, spec in specs.items()
    }
    run_all(args.outdir, specs=seeded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
