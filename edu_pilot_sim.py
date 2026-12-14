"""Theoretical simulation: can AI + peer mentors + student confirmation
improve the weaknesses observed in V3?

This is NOT an empirical pilot. It is a mechanism simulation with explicit,
adjustable parameters. It compares:

- V3 high-threshold reference (real-data metrics, for direction only)
- AI-only candidate generation
- peer-only (no AI)
- AI + peer review
- AI + peer + student confirmation

Metrics: correct coverage, conditional false acceptance, unresolved rate,
relative cost per correct mapping. It also estimates how peer recalibration
changes V3's index invalidation, and discusses the percolation/topology point.
"""

from __future__ import annotations

import csv
import json
import math
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import numpy as np

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".mplconfig"))

import matplotlib
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "edu"
FIG = ROOT / "figures"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class EduConfig:
    seed: int = 20261214
    n_statements: int = 50_000
    sensitivity_n: int = 20_000

    # AI candidate generator (design target, not measured)
    p_ai: float = 0.80
    ai_precision: float = 0.75

    # Peer mentor
    peer_bridge: float = 0.55       # P(peer maps an AI miss)
    peer_quality: float = 0.92      # P(peer bridge is correct)
    peer_detect: float = 0.70       # P(peer catches an AI error)
    peer_false_reject: float = 0.04
    peer_recover: float = 0.85      # P(peer recovers after false reject)
    peer_correct: float = 0.90      # P(peer correction succeeds)

    # Student confirmation
    student_detect: float = 0.50
    student_false_reject: float = 0.04

    # Relative human/AI effort units
    cost_ai: float = 1.0
    cost_peer_review: float = 4.0
    cost_student_review: float = 1.0
    cost_peer_bridge: float = 8.0


CFG = EduConfig()


def simulate_mode(mode: str, cfg: EduConfig, rng: np.random.Generator,
                  n: int | None = None) -> dict[str, float]:
    n = cfg.n_statements if n is None else n
    correct = wrong = unresolved = 0
    total_cost = 0.0

    for _ in range(n):
        if mode == "peer_only":
            total_cost += cfg.cost_peer_bridge
            if rng.random() < cfg.peer_bridge:
                if rng.random() < cfg.peer_quality:
                    correct += 1
                else:
                    wrong += 1
            else:
                unresolved += 1
            continue

        total_cost += cfg.cost_ai
        if rng.random() < cfg.p_ai:
            ai_ok = rng.random() < cfg.ai_precision
            if mode == "ai_only":
                if ai_ok:
                    correct += 1
                else:
                    wrong += 1
                continue

            total_cost += cfg.cost_peer_review
            if ai_ok:
                if rng.random() < cfg.peer_false_reject:
                    if rng.random() < cfg.peer_recover:
                        correct += 1
                    else:
                        unresolved += 1
                else:
                    if mode == "ai_peer":
                        correct += 1
                    else:
                        total_cost += cfg.cost_student_review
                        if rng.random() < cfg.student_false_reject:
                            if rng.random() < cfg.peer_recover:
                                correct += 1
                            else:
                                unresolved += 1
                        else:
                            correct += 1
            else:
                if rng.random() < cfg.peer_detect:
                    if rng.random() < cfg.peer_correct:
                        correct += 1
                    else:
                        unresolved += 1
                else:
                    if mode == "ai_peer":
                        wrong += 1
                    else:
                        total_cost += cfg.cost_student_review
                        if rng.random() < cfg.student_detect:
                            if rng.random() < cfg.peer_correct:
                                correct += 1
                            else:
                                unresolved += 1
                        else:
                            wrong += 1
        else:
            if mode == "ai_only":
                unresolved += 1
            else:
                total_cost += cfg.cost_peer_bridge
                if rng.random() < cfg.peer_bridge:
                    if rng.random() < cfg.peer_quality:
                        correct += 1
                    else:
                        wrong += 1
                else:
                    unresolved += 1

    accepted = correct + wrong
    return {
        "mode": mode,
        "n": n,
        "correct_coverage": correct / n,
        "accepted_rate": accepted / n,
        "conditional_false_accept": wrong / accepted if accepted else 0.0,
        "precision": correct / accepted if accepted else 0.0,
        "unresolved_rate": unresolved / n,
        "cost_per_correct": total_cost / correct if correct else float("inf"),
    }


def sensitivity(cfg: EduConfig) -> list[dict[str, Any]]:
    rng = np.random.default_rng(cfg.seed + 10)
    rows = []
    ai_prec_grid = [0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
    student_detect_grid = [0.0, 0.2, 0.4, 0.5, 0.6, 0.8]
    for ai_prec in ai_prec_grid:
        for student_detect in student_detect_grid:
            c = EduConfig(
                **{**asdict(cfg), "ai_precision": ai_prec,
                   "student_detect": student_detect}
            )
            res = simulate_mode("ai_peer_student", c, rng, n=cfg.sensitivity_n)
            rows.append({
                "ai_precision": ai_prec,
                "student_detect": student_detect,
                "correct_coverage": res["correct_coverage"],
                "conditional_false_accept": res["conditional_false_accept"],
                "cost_per_correct": res["cost_per_correct"],
            })
    return rows


def index_maintenance() -> list[dict[str, float]]:
    """Use the real V3 invalidation at t=10 and an exponential drift model."""
    path = ROOT / "data" / "real" / "real_results.json"
    base = 0.12644787644787647
    if path.exists():
        payload = json.loads(path.read_text(encoding="utf-8"))
        base = float(payload["dynamic"]["invalidation_t10"])
    per_step = 1.0 - (1.0 - base) ** (1.0 / 10.0)
    rows = []
    for cadence in [1, 2, 2.5, 5, 10]:
        residual = 1.0 - (1.0 - per_step) ** cadence
        rows.append({
            "reindex_every_steps": cadence,
            "within_cycle_invalidation": residual,
            "at_t10_invalidation": base if cadence == 10 else float("nan"),
        })
    return rows


def plot_modes(rows: list[dict[str, Any]], v3_cov: float, v3_fa: float) -> Path:
    labels = ["AI only", "Peer only", "AI+Peer", "AI+Peer+Student"]
    keys = ["ai_only", "peer_only", "ai_peer", "ai_peer_student"]
    data = {r["mode"]: r for r in rows}
    colors = ["#dc2626", "#6b7280", "#d97706", "#0f9d58"]

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.0))
    x = np.arange(len(keys))

    ax = axes[0]
    vals = [data[k]["correct_coverage"] * 100 for k in keys]
    ax.bar(x, vals, color=colors, alpha=0.88)
    ax.axhline(v3_cov * 100, color="#111827", ls="--", lw=1.2)
    ax.text(2.5, v3_cov * 100 + 1.5, f"V3 real ref: {v3_cov*100:.2f}%", fontsize=8.5, ha="center")
    ax.set_xticks(x); ax.set_xticklabels(labels, rotation=18, fontsize=8.5)
    ax.set_ylabel("正确覆盖率（%）")
    ax.set_ylim(0, 100)
    ax.set_title("(a) 正确覆盖：多少学生能被准确翻译")
    ax.grid(axis="y", alpha=0.2)
    for i, v in enumerate(vals):
        ax.text(i, v + 1.5, f"{v:.1f}%", ha="center", fontsize=8)

    ax = axes[1]
    vals = [data[k]["conditional_false_accept"] * 100 for k in keys]
    ax.bar(x, vals, color=colors, alpha=0.88)
    ax.axhline(v3_fa * 100, color="#111827", ls="--", lw=1.2)
    ax.text(2.5, v3_fa * 100 + 1.2, f"V3 real ref: {v3_fa*100:.1f}%", fontsize=8.5, ha="center")
    ax.set_xticks(x); ax.set_xticklabels(labels, rotation=18, fontsize=8.5)
    ax.set_ylabel("条件错误接受率（%）")
    ax.set_ylim(0, 30)
    ax.set_title("(b) 错误接受：命中里有多少误读")
    ax.grid(axis="y", alpha=0.2)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.6, f"{v:.1f}%", ha="center", fontsize=8)

    ax = axes[2]
    vals = [data[k]["cost_per_correct"] for k in keys]
    ax.bar(x, vals, color=colors, alpha=0.88)
    ax.set_xticks(x); ax.set_xticklabels(labels, rotation=18, fontsize=8.5)
    ax.set_ylabel("每正确映射的相对时间成本")
    ax.set_ylim(0, max(vals) * 1.2)
    ax.set_title("(c) 人的时间是有代价的")
    ax.grid(axis="y", alpha=0.2)
    for i, v in enumerate(vals):
        ax.text(i, v + max(vals) * 0.03, f"{v:.1f}", ha="center", fontsize=8)

    fig.suptitle("图 1｜机制仿真：AI 提覆盖率，朋辈+学生确认压错误率", fontsize=13.5, y=1.02)
    fig.tight_layout()
    path = FIG / "fig_edu_modes.png"
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)
    return path


def plot_sensitivity(rows: list[dict[str, Any]], cfg: EduConfig) -> Path:
    ai_vals = sorted({r["ai_precision"] for r in rows})
    st_vals = sorted({r["student_detect"] for r in rows})
    mat = np.zeros((len(ai_vals), len(st_vals)))
    for r in rows:
        i = ai_vals.index(r["ai_precision"])
        j = st_vals.index(r["student_detect"])
        mat[i, j] = r["conditional_false_accept"] * 100

    fig, ax = plt.subplots(figsize=(8.2, 5.6))
    im = ax.imshow(mat, origin="lower", aspect="auto", cmap="YlOrRd",
                   vmin=0, vmax=max(15, float(np.nanmax(mat))))
    ax.set_xticks(range(len(st_vals))); ax.set_xticklabels([f"{v:.1f}" for v in st_vals])
    ax.set_yticks(range(len(ai_vals))); ax.set_yticklabels([f"{v:.2f}" for v in ai_vals])
    ax.set_xlabel("学生确认的检出率（student_detect）")
    ax.set_ylabel("AI 候选映射精度")
    ax.set_title(
        f"图 2｜条件错误接受率对“AI 精度 × 学生确认”的敏感性\n"
        f"当前设计点 ai_precision={cfg.ai_precision:.2f}, student_detect={cfg.student_detect:.2f}"
    )
    for i in range(len(ai_vals)):
        for j in range(len(st_vals)):
            ax.text(j, i, f"{mat[i,j]:.1f}", ha="center", va="center", fontsize=8,
                    color="black" if mat[i, j] < 10 else "white")
    fig.colorbar(im, ax=ax, label="条件错误接受率（%）")
    fig.tight_layout()
    path = FIG / "fig_edu_sensitivity.png"
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    cfg = CFG
    rng = np.random.default_rng(cfg.seed)
    modes = ["ai_only", "peer_only", "ai_peer", "ai_peer_student"]
    results = [simulate_mode(m, cfg, rng) for m in modes]

    real = json.loads((ROOT / "data" / "real" / "real_results.json").read_text(encoding="utf-8"))
    v3_cov = float(real["threshold"]["test_metrics"]["recall_coverage"])
    v3_fa = float(real["threshold"]["test_metrics"]["false_accept_conditional"])

    sens = sensitivity(cfg)
    idx = index_maintenance()
    fig1 = plot_modes(results, v3_cov, v3_fa)
    fig2 = plot_sensitivity(sens, cfg)

    with (OUT / "edu_modes.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader(); w.writerows(results)
    with (OUT / "edu_sensitivity.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(sens[0].keys()))
        w.writeheader(); w.writerows(sens)
    with (OUT / "edu_index_maintenance.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(idx[0].keys()))
        w.writeheader(); w.writerows(idx)

    payload = {
        "config": asdict(cfg),
        "v3_reference": {"coverage": v3_cov, "conditional_false_accept": v3_fa},
        "modes": results,
        "sensitivity": sens,
        "index_maintenance": idx,
        "artifacts": {"fig_modes": str(fig1), "fig_sensitivity": str(fig2)},
        "caveat": "Theoretical mechanism simulation with assumed parameters; not an empirical education pilot.",
    }
    (OUT / "edu_results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 86)
    print("AI+朋辈+学生确认：理论机制仿真")
    print("=" * 86)
    print(f"{'mode':18s} {'correct cov':>12s} {'cond FA':>10s} {'unresolved':>11s} {'cost/correct':>13s}")
    for r in results:
        print(f"{r['mode']:18s} {r['correct_coverage']:12.2%} {r['conditional_false_accept']:10.2%} "
              f"{r['unresolved_rate']:11.2%} {r['cost_per_correct']:13.2f}")
    print(f"V3 real reference: coverage={v3_cov:.4%}, cond FA={v3_fa:.2%}")
    print("Index maintenance (real V3 drift, illustrative):")
    for row in idx:
        print(f"  reindex every {row['reindex_every_steps']} steps -> "
              f"within-cycle invalidation {row['within_cycle_invalidation']:.2%}")
    print(f"图 1: {fig1}")
    print(f"图 2: {fig2}")


if __name__ == "__main__":
    main()
