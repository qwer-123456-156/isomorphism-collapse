# -*- coding: utf-8 -*-
"""Make descriptive figures for the T4 report (no inference, no API)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)


def main():
    rows = []
    with (HERE / "similarity_pairs.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    vals = {}
    for r in rows:
        vals.setdefault((r["embedding"], r["condition"]), []).append(float(r["similarity"]))
    colors = {"bge-small-zh-v1.5": "#1f77b4", "bge-m3": "#d62728"}
    labels = {"bge-small-zh-v1.5": "BGE-small-zh-v1.5", "bge-m3": "BGE-M3"}
    bins = np.arange(0.60, 1.0001, 0.025)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, cond, title in [
        (axes[0], "A", "A: query vs correct cache text (n=800 per model)"),
        (axes[1], "B", "B: query vs q-prime cache text (n=1000 per model)"),
    ]:
        for emb in ["bge-small-zh-v1.5", "bge-m3"]:
            arr = np.asarray(vals[(emb, cond)])
            ax.hist(arr, bins=bins, weights=np.ones_like(arr) / arr.size,
                    histtype="step", linewidth=2, color=colors[emb], label=labels[emb])
        ax.axvline(0.70, color="gray", linestyle="--", linewidth=1)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("cosine similarity")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("fraction of pairs per 0.025 bin")
    fig.tight_layout()
    fig.savefig(FIG / "similarity_histograms.png", dpi=180)
    plt.close(fig)

    # Threshold curves from the frozen CSV outputs.
    a_rows = list(csv.DictReader((HERE / "A_effectiveness.csv").open(encoding="utf-8-sig")))
    b_rows = list(csv.DictReader((HERE / "B_contamination.csv").open(encoding="utf-8-sig")))
    thresholds = [0.60, 0.70, 0.80, 0.90]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for emb in ["bge-small-zh-v1.5", "bge-m3"]:
        a = []
        b = []
        for t in thresholds:
            ar = next(r for r in a_rows if r["embedding"] == emb and r["category"] == "ALL" and r["threshold"] == f"{t:.2f}")
            br = next(r for r in b_rows if r["embedding"] == emb and r["gate"] == "G0" and r["category"] == "ALL" and r["threshold"] == f"{t:.2f}")
            a.append(float(ar["hit_rate"]))
            b.append(float(br["wdr"]))
        axes[0].plot(thresholds, a, marker="o", color=colors[emb], label=labels[emb])
        axes[1].plot(thresholds, b, marker="o", color=colors[emb], label=labels[emb])
    axes[0].set_title("A hit rate by threshold", fontsize=10)
    axes[1].set_title("B WDR (G0, no gate) by threshold", fontsize=10)
    for ax in axes:
        ax.set_xlabel("threshold")
        ax.set_ylim(-0.02, 1.02)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("rate")
    fig.tight_layout()
    fig.savefig(FIG / "threshold_curves.png", dpi=180)
    plt.close(fig)
    print("wrote figures/similarity_histograms.png and figures/threshold_curves.png")


if __name__ == "__main__":
    main()
