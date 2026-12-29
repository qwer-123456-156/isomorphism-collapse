# -*- coding: utf-8 -*-
"""Make the single decision chart from the frozen stage2 decision table.

No new model calls. All values are read from cost_decision_table.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[2]
V3DEPS = WORKSPACE / ".v3deps"
if V3DEPS.exists():
    sys.path.insert(0, str(V3DEPS))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA = json.loads((HERE / "cost_decision_table.json").read_text(encoding="utf-8"))
KEYS = [
    ("old_api_75/deepseek-v4-pro", "旧 75 题\nV4-Pro"),
    ("old_api_75/deepseek-flash", "旧 75 题\nFlash"),
    ("new_split_160/deepseek-v4-pro", "新分片 160 题\nV4-Pro"),
    ("new_split_160/deepseek-flash", "新分片 160 题\nFlash"),
]

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.facecolor"] = "#f4efe4"
plt.rcParams["axes.facecolor"] = "#fffdf8"
plt.rcParams["axes.edgecolor"] = "#d8cdb8"
plt.rcParams["text.color"] = "#203536"
plt.rcParams["axes.labelcolor"] = "#203536"
plt.rcParams["xtick.color"] = "#33494b"
plt.rcParams["ytick.color"] = "#33494b"

teal, gold, muted, red = "#0f6c60", "#bf8a36", "#9aa5a3", "#9b3f32"
fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.2))
labels = [label for _, label in KEYS]
x = list(range(len(KEYS)))
w = 0.25

# Panel A: precision at the same review budget
ax = axes[0]
series = [
    ("I1：可执行测试门", [DATA[k]["i1"]["precision"] * 100 for k, _ in KEYS], teal),
    ("B2-matched：同复核量阈值", [DATA[k]["b2_matched"]["precision"] * 100 for k, _ in KEYS], gold),
    ("B6：同复核量随机送审", [DATA[k]["b6_random_review"]["precision"] * 100 for k, _ in KEYS], muted),
]
for j, (name, vals, color) in enumerate(series):
    xs = [i + (j - 1) * w for i in x]
    bars = ax.bar(xs, vals, width=w, label=name, color=color, edgecolor="white", linewidth=0.5)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}", ha="center", va="bottom", fontsize=8.5)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=9.5)
ax.set_ylim(0, 112)
ax.set_ylabel("precision（已接受集合，%）")
ax.set_title("A · 同一复核预算下的接受精度", fontsize=12, fontweight="bold", pad=10)
ax.grid(axis="y", color="#e5dccb", linewidth=0.8)
ax.set_axisbelow(True)
ax.legend(fontsize=8.3, loc="lower left", frameon=True, facecolor="#fffdf8", edgecolor="#d8cdb8")

# Panel B: review workload and wrong auto-accepts per 1000 candidates under I1
ax = axes[1]
vals_review = [DATA[k]["i1"]["review_per_1000"] for k, _ in KEYS]
vals_wrong = [DATA[k]["i1"]["wrong_accept_per_1000"] for k, _ in KEYS]
bars1 = ax.bar([i - 0.18 for i in x], vals_review, width=0.36, color=teal, label="送审 / 1000")
bars2 = ax.bar([i + 0.18 for i in x], vals_wrong, width=0.36, color=red, label="错误自动接受 / 1000")
for bars in (bars1, bars2):
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 9, f"{b.get_height():.0f}", ha="center", va="bottom", fontsize=8.5)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=9.5)
ax.set_ylim(0, 560)
ax.set_ylabel("每 1,000 个候选的条数")
ax.set_title("B · I1 的复核负担与误收暴露", fontsize=12, fontweight="bold", pad=10)
ax.grid(axis="y", color="#e5dccb", linewidth=0.8)
ax.set_axisbelow(True)
ax.legend(fontsize=8.5, loc="upper right", frameon=True, facecolor="#fffdf8", edgecolor="#d8cdb8")

# Panel C: break-even ratio vs full manual review
ax = axes[2]
ratios = [DATA[k]["breakeven_c_false_accept_over_c_review_vs_full_review"] for k, _ in KEYS]
bars = ax.bar(x, ratios, width=0.58, color=gold, edgecolor="white")
for b, v in zip(bars, ratios):
    ax.text(b.get_x() + b.get_width() / 2, v + 2.4, f"{v:.1f}", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels([label.replace("\n", " ") for label in labels], fontsize=8.6, rotation=12, ha="right")
ax.set_ylim(0, 125)
ax.set_ylabel("临界比值  c_误收 / c_复核")
ax.set_title("C · 何时比“全部送审”更划算", fontsize=12, fontweight="bold", pad=10)
ax.grid(axis="y", color="#e5dccb", linewidth=0.8)
ax.set_axisbelow(True)
ax.text(0.02, 0.96, "低于该比值：I1 更省复核成本\n高于该比值：全人工更划算\n（假设人工复核全查准、无其他成本）", transform=ax.transAxes, va="top", fontsize=8.2, color="#607270", bbox=dict(boxstyle="round,pad=0.35", facecolor="#f8f3e8", edgecolor="#d8cdb8"))

fig.suptitle("可执行测试门：精度增益、复核代价与成本临界点", fontsize=15, fontweight="bold", y=1.02)
fig.text(0.5, -0.035, "注：旧 75 题与新分片 160 题为不同任务/不同错误来源，不能直接比较难度或合并分母；B2-matched 与 B6 与 I1 使用相同复核条数。无真人复核，本图只是决策辅助。", ha="center", fontsize=8.5, color="#607270")
fig.tight_layout()
out = HERE / "figures" / "precision_review_budget_20261229.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, dpi=220, bbox_inches="tight", facecolor=fig.get_facecolor())
print("saved", out, out.stat().st_size)
