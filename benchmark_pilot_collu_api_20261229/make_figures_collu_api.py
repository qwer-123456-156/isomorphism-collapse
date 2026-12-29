# -*- coding: utf-8 -*-
"""Generate report figures from saved API-pilot JSON results (no model calls)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORKSPACE = REPO.parent
sys.path.insert(0, str(WORKSPACE / ".v3deps"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

MODELS = ["deepseek-v4-pro", "deepseek-flash"]
LABELS = ["V4-Pro (primary)", "V4.1-Flash (secondary)"]
COLORS = ["#4C72B0", "#DD8452"]
POLICY_COLORS = {"I1": "#55A868", "B2 matched": "#C44E52", "Random review": "#8172B3"}
OUT = HERE / "figures"


def load(model: str, name: str) -> dict:
    return json.loads((HERE / "results" / model / name).read_text(encoding="utf-8"))


def fig1_capability_and_gate() -> Path:
    post = {m: load(m, "posthoc_diagnostics.json") for m in MODELS}
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.5), gridspec_kw={"width_ratios": [1, 1.35]})
    ax = axes[0]
    b1 = [post[m]["capability_gate"]["point"] for m in MODELS]
    lo = [post[m]["capability_gate"]["ci_low"] for m in MODELS]
    hi = [post[m]["capability_gate"]["ci_high"] for m in MODELS]
    bars = ax.bar(LABELS, b1, color=COLORS, width=0.55)
    ax.errorbar(LABELS, b1, yerr=[np.array(b1) - np.array(lo), np.array(hi) - np.array(b1)],
                fmt="none", ecolor="black", capsize=4, lw=1.2)
    ax.axhline(1 / 3, color="0.45", ls="--", lw=1.0, label="Chance 33.3%")
    ax.axhline(0.45, color="#C44E52", ls=":", lw=1.2, label="Strict gate threshold 45%")
    for b, v, l, h in zip(bars, b1, lo, hi):
        ax.text(b.get_x() + b.get_width() / 2, min(0.98, h + 0.03), f"{v*100:.1f}%\n[{l*100:.1f}, {h*100:.1f}]",
                ha="center", va="bottom", fontsize=8)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("B1 top-1 accuracy")
    ax.set_title("A. Preregistered capability gate (B1)")
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.tick_params(axis="x", labelsize=8)

    ax = axes[1]
    x = np.arange(len(MODELS))
    policies = ["I1", "B2 matched", "Random review"]
    keys = {"I1": "i1", "B2 matched": "b2_matched", "Random review": "b6_random_review"}
    width = 0.23
    for k, pol in enumerate(policies):
        vals = [post[m]["policy_uncertainty_bootstrap"]["policies"][keys[pol]]["precision"]["point"] for m in MODELS]
        los = [post[m]["policy_uncertainty_bootstrap"]["policies"][keys[pol]]["precision"]["ci_low"] for m in MODELS]
        his = [post[m]["policy_uncertainty_bootstrap"]["policies"][keys[pol]]["precision"]["ci_high"] for m in MODELS]
        pos = x + (k - 1) * width
        ax.bar(pos, vals, width=width, color=POLICY_COLORS[pol], label=pol)
        ax.errorbar(pos, vals, yerr=[np.array(vals) - np.array(los), np.array(his) - np.array(vals)],
                    fmt="none", ecolor="black", capsize=3, lw=0.9)
    reviews = [post[m]["policy_uncertainty_bootstrap"]["policies"]["i1"]["review_fraction"]["point"] for m in MODELS]
    ax.set_xticks(x)
    ax.set_xticklabels([f"{lab}\nI1 review {r*100:.1f}%" for lab, r in zip(LABELS, reviews)], fontsize=8)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Precision among accepted candidates")
    ax.set_title("B. Gate vs same-review-budget controls")
    ax.legend(loc="upper center", ncol=3, fontsize=8, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.text(0.01, 0.01, "75 tasks x 3 seeds = 225 task-runs per model. Error bars: task-cluster bootstrap 95% CI. B2-matched and random-review controls use the same review count as I1.",
             fontsize=8, color="0.35")
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    out = OUT / "fig1_capability_and_gate.png"
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out


def fig2_calibration_and_sources() -> Path:
    post = {m: load(m, "posthoc_diagnostics.json") for m in MODELS}
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.5), gridspec_kw={"width_ratios": [1.05, 1]})
    ax = axes[0]
    ax.plot([0, 1], [0, 1], ls="--", color="0.45", lw=1.0, label="Perfect calibration")
    for m, lab, color in zip(MODELS, LABELS, COLORS):
        bins = post[m]["calibration"]["bins"]
        xs = [b["mean_confidence"] for b in bins if b["n"] > 0]
        ys = [b["accuracy"] for b in bins if b["n"] > 0]
        ns = [b["n"] for b in bins if b["n"] > 0]
        sizes = [25 + 1.6 * n for n in ns]
        ax.plot(xs, ys, marker="o", ms=5, lw=1.0, alpha=0.8, color=color,
                label=f"{lab}; ECE {post[m]['calibration']['ece_10bin']:.3f}")
        ax.scatter(xs, ys, s=sizes, color=color, alpha=0.22, edgecolors="none", zorder=1)
    ax.set_xlim(0.35, 1.02)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("Mean predicted probability (p_top1)")
    ax.set_ylabel("Observed top-1 accuracy")
    ax.set_title("A. Reliability diagram (B1; 10 bins)")
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.grid(alpha=0.2)

    ax = axes[1]
    source_keys = [("correct", "canonical correct", "#55A868"),
                   ("gpt4o_mini", "GPT-4o-mini wrong", "#C44E52"),
                   ("llama3_8b", "Llama3-8B wrong", "#8172B3")]
    ylabels = LABELS
    y = np.arange(len(MODELS))
    left = np.zeros(len(MODELS))
    for key, name, color in source_keys:
        vals = np.array([post[m]["source_style"]["top1_selected_source"].get(key, 0) / 225.0 for m in MODELS])
        ax.barh(y, vals, left=left, color=color, height=0.5, label=name)
        for i, v in enumerate(vals):
            if v > 0.06:
                ax.text(left[i] + v / 2, y[i], f"{v*100:.1f}%", ha="center", va="center", fontsize=8, color="white")
        left += vals
    ax.set_yticks(y)
    ax.set_yticklabels(ylabels, fontsize=8)
    ax.set_ylim(-0.55, 1.75)
    ax.set_xlim(0, 1.0)
    ax.set_xlabel("Share of 225 top-1 selections")
    ax.set_title("B. Selected top-1 candidate by source")
    ax.legend(loc="upper center", ncol=3, fontsize=7.5, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.text(0.01, 0.01, "Calibration uses confidence p_top1 and top-1 correctness. Option orders are independently permuted; top-1 source labels use the frozen candidate provenance.",
             fontsize=8, color="0.35")
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    out = OUT / "fig2_calibration_and_sources.png"
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    print(fig1_capability_and_gate())
    print(fig2_calibration_and_sources())


if __name__ == "__main__":
    main()
