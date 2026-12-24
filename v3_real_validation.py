"""V3 real-data validation on AG News + MiniLM embeddings.

Pipeline
--------
1. Load 2,000 AG News texts (4 topics) and encode with all-MiniLM-L6-v2.
2. Calibrate a real-similarity threshold on a stratified train split.
3. Compare synthetic vs real similarity distributions.
4. Dynamic 5%-relative random walk, LSH index invalidation.
5. Cross-dimensional A/B simulation: PCA to 96/128, anchor-based linear map.
6. Percolation on the real similarity graph with translator nodes.
7. Save JSON/CSV and two publication-quality figures.

The 4 AG News topics are used only as a *proxy* for "same schema"; they are
not a true schema label. This limitation is reported explicitly.
"""

from __future__ import annotations

import csv
import json
import math
import os
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".mplconfig"))
os.environ.setdefault("HF_HOME", str(Path.cwd() / ".hf"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120


ROOT = Path(__file__).resolve().parent
REAL_DIR = ROOT / "data" / "real"
FIG_DIR = ROOT / "figures"
REAL_DIR.mkdir(parents=True, exist_ok=True)
FIG_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Data preparation
# ---------------------------------------------------------------------------
def ensure_real_data() -> dict[str, Any]:
    """Load cached AG News embeddings; download/encode only if missing."""
    emb_path = REAL_DIR / "embeddings_384.npy"
    anchor_path = REAL_DIR / "anchor_embeddings_384.npy"
    csv_path = REAL_DIR / "agnews_2000.csv"
    anchor_csv = REAL_DIR / "agnews_anchors_100.csv"

    if not (emb_path.exists() and anchor_path.exists() and csv_path.exists()):
        # Lazy imports keep normal runs fast.
        import torch
        from datasets import load_dataset
        from sentence_transformers import SentenceTransformer

        torch.set_num_threads(4)
        print("Downloading AG News via HF mirror...")
        ds = load_dataset("ag_news", split="train[:2000]")
        anchors = load_dataset("ag_news", split="test[:100]")
        labels = ["World", "Sports", "Business", "Sci/Tech"]
        model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        print("Encoding 2,000 texts (CPU)...")
        E = model.encode(ds["text"], batch_size=64, normalize_embeddings=True,
                         convert_to_numpy=True, show_progress_bar=True)
        Ea = model.encode(anchors["text"], batch_size=64, normalize_embeddings=True,
                          convert_to_numpy=True, show_progress_bar=False)
        np.save(emb_path, E.astype(np.float32))
        np.save(anchor_path, Ea.astype(np.float32))
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f); w.writerow(["id", "text", "label", "label_name"])
            for i, (t, y) in enumerate(zip(ds["text"], ds["label"])):
                w.writerow([i, t, y, labels[y]])
        with anchor_csv.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f); w.writerow(["id", "text", "label", "label_name"])
            for i, (t, y) in enumerate(zip(anchors["text"], anchors["label"])):
                w.writerow([i, t, y, labels[y]])

    E = np.load(emb_path).astype(np.float64)
    Ea = np.load(anchor_path).astype(np.float64)
    texts, labels = [], []
    with csv_path.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            texts.append(r["text"])
            labels.append(int(r["label"]))
    labels = np.asarray(labels)
    label_names = ["World", "Sports", "Business", "Sci/Tech"]
    return {
        "E": E, "Ea": Ea, "texts": texts, "labels": labels,
        "label_names": label_names, "dim": int(E.shape[1]),
    }


# ---------------------------------------------------------------------------
# Similarity / threshold calibration
# ---------------------------------------------------------------------------
def pair_arrays(E: np.ndarray, labels: np.ndarray, ids: np.ndarray | None = None):
    if ids is not None:
        E = E[ids]
        labels = labels[ids]
    S = E @ E.T
    iu = np.triu_indices(E.shape[0], 1)
    s = S[iu]
    y = labels[iu[0]] == labels[iu[1]]
    return s, y


def calibrate_threshold(s: np.ndarray, y: np.ndarray,
                        target_precision: float = 0.80,
                        min_hits: int = 50) -> tuple[float, list[dict[str, float]]]:
    curve = []
    chosen = None
    for th in np.linspace(0.05, 0.90, 171):
        pred = s >= th
        tp = int(np.sum(pred & y))
        fp = int(np.sum(pred & (~y)))
        fn = int(np.sum((~pred) & y))
        precision = tp / max(tp + fp, 1)
        recall = tp / max(tp + fn, 1)
        curve.append({"threshold": float(th), "precision": precision,
                      "recall": recall, "tp": tp, "fp": fp})
        if chosen is None and precision >= target_precision and tp >= min_hits:
            chosen = float(th)
    if chosen is None:
        raise RuntimeError(
            "No threshold satisfies target_precision and min_hits; "
            "refusing the old silent fallback to 0.70."
        )
    return chosen, curve


def evaluate_at(s: np.ndarray, y: np.ndarray, th: float) -> dict[str, float | None]:
    pred = s >= th
    tp = int(np.sum(pred & y))
    fp = int(np.sum(pred & (~y)))
    fn = int(np.sum((~pred) & y))
    tn = int(np.sum((~pred) & (~y)))
    return {
        "threshold": float(th),
        "predictions": int(pred.sum()),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        # Undefined ratios stay None; they are not 0%.
        "precision": float(tp / (tp + fp)) if (tp + fp) else None,
        "recall_coverage": float(tp / (tp + fn)) if (tp + fn) else None,
        "false_accept_conditional": float(fp / (tp + fp)) if (tp + fp) else None,
        "false_accept_all": float(fp / (fp + tn)) if (fp + tn) else None,
        "false_reject_all": float(fn / (fn + tp)) if (fn + tp) else None,
    }


# ---------------------------------------------------------------------------
# Dynamic random walk and index invalidation
# ---------------------------------------------------------------------------
def lsh_signature(X: np.ndarray, proj: np.ndarray, tables: int, bits: int) -> np.ndarray:
    return ((X @ proj) > 0).reshape(len(X), tables, bits)


def dynamic_index(E: np.ndarray, threshold: float, horizon: int = 10,
                  noise_norm: float = 0.05, seed: int = 7) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    N, D = E.shape
    tables, bits = 32, 8
    proj = rng.normal(size=(D, tables * bits)).astype(np.float32)

    S0 = E @ E.T
    iu = np.triu_indices(N, 1)
    s0 = S0[iu]
    high = s0 >= threshold
    b0 = lsh_signature(E.astype(np.float32), proj, tables, bits)
    coll0 = np.any(np.all(b0[iu[0]] == b0[iu[1]], axis=2), axis=1)
    indexed = high & coll0
    edge_i, edge_j = iu[0][indexed], iu[1][indexed]

    X = E.copy()
    invalidation, bit_change, mean_cos, sim_edges = [], [], [], []
    sample = rng.choice(N, size=min(500, N), replace=False)
    for t in range(1, horizon + 1):
        eps = rng.normal(size=(N, D))
        eps /= np.maximum(np.linalg.norm(eps, axis=1, keepdims=True), 1e-12)
        X = X + noise_norm * eps
        X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)
        bt = lsh_signature(X.astype(np.float32), proj, tables, bits)
        st_edges = np.sum(X[edge_i] * X[edge_j], axis=1)
        coll = np.any(np.all(bt[edge_i] == bt[edge_j], axis=2), axis=1)
        valid = (st_edges >= threshold) & coll
        invalidation.append(float(1.0 - valid.mean()))
        bit_change.append(float(np.mean(bt != b0)))
        mean_cos.append(float(np.mean(np.sum(X[sample] * E[sample], axis=1))))
        sim_edges.append(float(st_edges.mean()))

    return {
        "horizon": horizon,
        "noise_norm_per_step": noise_norm,
        "high_similarity_edges": int(high.sum()),
        "indexed_edges": int(indexed.sum()),
        "invalidation": invalidation,
        "bit_change": bit_change,
        "mean_cosine_to_original": mean_cos,
        "mean_similarity_of_indexed_edges": sim_edges,
        "initial_mean_similarity_indexed": float(s0[indexed].mean()) if indexed.any() else 0.0,
        "invalidation_t10": invalidation[-1],
        "bit_change_t10": bit_change[-1],
        "mean_cosine_t10": mean_cos[-1],
    }


# ---------------------------------------------------------------------------
# Cross-dimensional A/B simulation
# ---------------------------------------------------------------------------
def pca_basis(X: np.ndarray, d: int) -> tuple[np.ndarray, np.ndarray]:
    mu = X.mean(axis=0)
    _, _, vt = np.linalg.svd(X - mu, full_matrices=False)
    return mu, vt[:d].T


def cross_dimension(E: np.ndarray, Ea: np.ndarray, labels: np.ndarray,
                    threshold: float, threshold_loose: float = 0.45,
                    seed: int = 42) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(E))
    A, B = idx[:1000], idx[1000:]
    mu_a, P_a = pca_basis(E[A], 96)
    mu_b, P_b = pca_basis(E[B], 128)
    Xa = (E[A] - mu_a) @ P_a
    Xb = (E[B] - mu_b) @ P_b
    Xa /= np.maximum(np.linalg.norm(Xa, axis=1, keepdims=True), 1e-12)
    Xb /= np.maximum(np.linalg.norm(Xb, axis=1, keepdims=True), 1e-12)

    # Paired anchors from held-out texts projected into both bases.
    Aa = (Ea - mu_a) @ P_a
    Bb = (Ea - mu_b) @ P_b
    Aa /= np.maximum(np.linalg.norm(Aa, axis=1, keepdims=True), 1e-12)
    Bb /= np.maximum(np.linalg.norm(Bb, axis=1, keepdims=True), 1e-12)
    T = np.linalg.lstsq(Aa, Bb, rcond=None)[0]
    residual = float(np.mean((Aa @ T - Bb) ** 2))

    At = Xa @ T
    At /= np.maximum(np.linalg.norm(At, axis=1, keepdims=True), 1e-12)
    S = At @ Xb.T
    same = labels[A][:, None] == labels[B][None, :]

    def metrics(th: float) -> dict[str, float]:
        pred = S >= th
        tp = int(np.sum(pred & same))
        fp = int(np.sum(pred & (~same)))
        return {
            "threshold": float(th),
            "predictions": int(pred.sum()),
            "coverage": float(tp / max(same.sum(), 1)),
            "conflict_all": float(fp / max((~same).sum(), 1)),
            "precision": float(tp / max(tp + fp, 1)),
            "false_accept_conditional": float(fp / max(tp + fp, 1)),
        }

    # Zero-padding baseline (A 96 -> B 128).
    pad = np.zeros((Xa.shape[0], 128))
    pad[:, :96] = Xa
    pad /= np.maximum(np.linalg.norm(pad, axis=1, keepdims=True), 1e-12)
    S_pad = pad @ Xb.T
    pred_pad = S_pad >= threshold
    zp_tp = int(np.sum(pred_pad & same))
    zp_fp = int(np.sum(pred_pad & (~same)))

    return {
        "n_a": 1000, "n_b": 1000,
        "dim_a": 96, "dim_b": 128,
        "anchor_pairs": int(len(Ea)),
        "translation_residual": residual,
        "mean_same": float(S[same].mean()),
        "mean_diff": float(S[~same].mean()),
        "metrics_at_threshold": metrics(threshold),
        "metrics_at_loose_threshold": metrics(threshold_loose),
        "zero_pad_coverage": float(zp_tp / max(same.sum(), 1)),
        "zero_pad_precision": float(zp_tp / max(zp_tp + zp_fp, 1)),
        "zero_pad_predictions": int(pred_pad.sum()),
        "cost_per_pair_steps": float(2 * 96 * 128 / 1000.0),
    }


# ---------------------------------------------------------------------------
# Percolation
# ---------------------------------------------------------------------------
def gcc_size(adj: np.ndarray) -> int:
    n = adj.shape[0]
    seen = np.zeros(n, dtype=bool)
    best = 0
    for start in range(n):
        if seen[start]:
            continue
        stack = [start]
        seen[start] = True
        size = 0
        while stack:
            u = stack.pop()
            size += 1
            for v in np.flatnonzero(adj[u] & (~seen)):
                seen[v] = True
                stack.append(int(v))
        best = max(best, size)
    return best


def percolation(E: np.ndarray, threshold: float, bridge_success: float = 0.85,
                trials: int = 50, seed: int = 0) -> dict[str, Any]:
    from sklearn.cluster import KMeans

    N = len(E)
    S = E @ E.T
    adj = S >= threshold
    np.fill_diagonal(adj, False)
    km = KMeans(n_clusters=20, n_init=10, random_state=0).fit(E)
    cluster = km.labels_
    rng = np.random.default_rng(seed)

    q_grid = np.arange(0.0, 1.0001, 0.05)
    curve = []
    for q in q_grid:
        vals = []
        for _ in range(trials):
            a = adj.copy()
            n_tr = int(round(q * N))
            translators = rng.choice(N, size=n_tr, replace=False)
            for i in translators:
                target = (int(cluster[i]) + 1) % 20
                cand = np.flatnonzero(cluster == target)
                if cand.size and rng.random() < bridge_success:
                    j = int(rng.choice(cand))
                    a[i, j] = a[j, i] = True
            vals.append(gcc_size(a) / N)
        curve.append({"q": float(q), "gcc_fraction": float(np.mean(vals)),
                      "gcc_std": float(np.std(vals))})

    base = curve[0]["gcc_fraction"]
    q_c = float("nan")
    for i in range(1, len(curve)):
        if curve[i]["gcc_fraction"] >= 0.80:
            x0, y0 = curve[i - 1]["q"], curve[i - 1]["gcc_fraction"]
            x1, y1 = curve[i]["q"], curve[i]["gcc_fraction"]
            q_c = x0 if y1 == y0 else x0 + (0.80 - y0) * (x1 - x0) / (y1 - y0)
            break

    return {
        "threshold": float(threshold),
        "edges": int(adj.sum() // 2),
        "mean_degree": float(adj.sum() / N),
        "base_gcc_fraction": float(base),
        "critical_translator_density": float(q_c),
        "critical_translator_nodes": float(q_c * N) if np.isfinite(q_c) else float("nan"),
        "bridge_success": bridge_success,
        "trials": trials,
        "curve": curve,
    }


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def plot_distributions(synthetic: np.ndarray, real: np.ndarray,
                       threshold: float, outdir: Path) -> Path:
    rng = np.random.default_rng(0)
    real_sample = rng.choice(real, size=min(300_000, real.size), replace=False)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.0))
    bins = np.linspace(-0.2, 1.0, 61)
    ax1.hist(synthetic, bins=bins, density=True, histtype="step", lw=1.8,
             color="#dc2626", label=f"合成（n={synthetic.size:,}）")
    ax1.hist(real_sample, bins=bins, density=True, histtype="step", lw=1.8,
             color="#1d4ed8", label=f"AG News 真实（样本 {real_sample.size:,}）")
    ax1.axvline(0.85, color="#111827", ls="--", lw=1.1)
    ax1.axvline(threshold, color="#0f766e", ls=":", lw=1.3)
    ax1.set_yscale("log")
    ax1.set_xlim(-0.2, 1.0)
    ax1.set_xlabel("余弦同构度")
    ax1.set_ylabel("概率密度（log）")
    ax1.set_title("(a) 同构度分布：合成 vs 真实")
    ax1.grid(alpha=0.2)
    ax1.legend(fontsize=8.5, loc="upper left")

    def ccdf(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        x = np.sort(x)
        return x, 1.0 - np.arange(1, x.size + 1) / x.size

    xs, ys = ccdf(synthetic)
    xr, yr = ccdf(real_sample)
    ax2.loglog(xs, ys, color="#dc2626", lw=1.8, label="合成")
    ax2.loglog(xr, yr, color="#1d4ed8", lw=1.8, label="真实")
    ax2.axvline(0.85, color="#111827", ls="--", lw=1.0)
    ax2.axvline(threshold, color="#0f766e", ls=":", lw=1.2)
    ax2.set_xlim(0.02, 1.0)
    ax2.set_ylim(1e-6, 1.0)
    ax2.set_xlabel("余弦同构度")
    ax2.set_ylabel("CCDF")
    ax2.set_title("(b) 尾部分布（log–log）")
    ax2.grid(alpha=0.2, which="both")
    ax2.legend(fontsize=9)

    fig.suptitle("图 1｜合成数据 vs 真实数据：0.85 阈值在真实 embedding 上几乎不可达",
                 fontsize=13.5, y=1.02)
    fig.tight_layout()
    path = outdir / "fig_real_vs_synthetic.png"
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)
    return path


def plot_percolation(perc: dict[str, Any], outdir: Path) -> Path:
    q = np.array([r["q"] for r in perc["curve"]]) * 100
    gcc = np.array([r["gcc_fraction"] for r in perc["curve"]]) * 100
    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    ax.plot(q, gcc, "o-", color="#0f766e", lw=1.8, ms=4.2, label="真实 AG News 网络")
    ax.axhline(80, color="#111827", ls="--", lw=1.1, label="80% 共识阈值")
    qc = perc["critical_translator_density"] * 100
    ax.axvline(qc, color="#dc2626", ls=":", lw=1.4, label=f"$q_c$={qc:.1f}%")
    ax.scatter([0], [perc["base_gcc_fraction"] * 100], color="#dc2626", zorder=5)
    ax.annotate(
        f"q=0: GCC={perc['base_gcc_fraction']:.1%}\n（真实高相似边仅 {perc['edges']:,} 条）",
        xy=(0, perc["base_gcc_fraction"] * 100), xytext=(8, 40),
        fontsize=9, arrowprops=dict(arrowstyle="->", color="#374151"),
    )
    ax.set_xlabel("翻译节点密度 q（%）", fontsize=11)
    ax.set_ylabel("最大连通分量 GCC（%）", fontsize=11)
    ax.set_ylim(0, 105)
    ax.set_xlim(-2, 102)
    ax.grid(alpha=0.2)
    ax.legend(fontsize=9, loc="lower right")
    ax.set_title(
        f"图 2｜真实数据渗流：阈值={perc['threshold']:.3f}，"
        f"$q_c$={qc:.1f}%，桥接成功率={perc['bridge_success']:.0%}",
        fontsize=12.5,
    )
    fig.tight_layout()
    path = outdir / "fig_real_percolation.png"
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def run() -> dict[str, Any]:
    data = ensure_real_data()
    E, Ea, labels = data["E"], data["Ea"], data["labels"]
    N = len(E)

    # Synthetic reference distribution from the clean V1 sample.
    synth_path = ROOT / "data" / "pairs.csv"
    synthetic = np.array([float(r["s"]) for r in csv.DictReader(
        synth_path.open(encoding="utf-8-sig")
    )])
    S = E @ E.T
    iu = np.triu_indices(N, 1)
    real_s = S[iu]
    real_y = labels[iu[0]] == labels[iu[1]]

    # Stratified train/test split for threshold calibration.
    from sklearn.model_selection import train_test_split
    idx = np.arange(N)
    tr, te = train_test_split(idx, test_size=0.30, stratify=labels, random_state=42)
    s_tr, y_tr = pair_arrays(E, labels, tr)
    s_te, y_te = pair_arrays(E, labels, te)
    chosen_th, curve = calibrate_threshold(s_tr, y_tr, target_precision=0.80, min_hits=50)
    test_metrics = evaluate_at(s_te, y_te, chosen_th)

    dyn = dynamic_index(E, chosen_th, horizon=10, noise_norm=0.05)
    cross = cross_dimension(E, Ea, labels, chosen_th, threshold_loose=0.45)
    perc = percolation(E, chosen_th, bridge_success=0.85, trials=50)
    dist_path = plot_distributions(synthetic, real_s, chosen_th, FIG_DIR)
    perc_path = plot_percolation(perc, FIG_DIR)

    # Similarity by label (real).
    same_mean = float(real_s[real_y].mean())
    diff_mean = float(real_s[~real_y].mean())
    summary = {
        "meta": {
            "dataset": "AG News (2000 texts, 4 topics)",
            "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
            "dimension": int(data["dim"]),
            "n": int(N),
            "label_proxy": "AG News topic label used as a coarse same-schema proxy",
            "noise": "5% relative Gaussian noise per time step",
            "caveat": "Synthetic A/B dimensional split + PCA; not two real models.",
        },
        "similarity": {
            "synthetic_mean": float(synthetic.mean()),
            "synthetic_median": float(np.median(synthetic)),
            "synthetic_q99": float(np.quantile(synthetic, 0.99)),
            "synthetic_frac_ge_085": float(np.mean(synthetic >= 0.85)),
            "real_mean": float(real_s.mean()),
            "real_median": float(np.median(real_s)),
            "real_q90": float(np.quantile(real_s, 0.90)),
            "real_q99": float(np.quantile(real_s, 0.99)),
            "real_q999": float(np.quantile(real_s, 0.999)),
            "real_frac_ge_085": float(np.mean(real_s >= 0.85)),
            "real_same_label_mean": same_mean,
            "real_diff_label_mean": diff_mean,
        },
        "threshold": {
            "chosen": chosen_th,
            "target_precision": 0.80,
            "train_curve": curve,
            "test_metrics": test_metrics,
            "synthetic_threshold": 0.85,
        },
        "dynamic": dyn,
        "cross_dimension": cross,
        "percolation": perc,
        "artifacts": {
            "fig1": str(dist_path),
            "fig2": str(perc_path),
            "results": str(REAL_DIR / "real_results.json"),
        },
    }

    (REAL_DIR / "real_results.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _write_csv(REAL_DIR / "real_threshold_curve.csv", curve)
    _write_csv(REAL_DIR / "real_percolation_curve.csv", perc["curve"])
    _write_csv(REAL_DIR / "real_dynamic.csv", [
        {"t": t + 1,
         "invalidation": dyn["invalidation"][t],
         "bit_change": dyn["bit_change"][t],
         "mean_cosine": dyn["mean_cosine_to_original"][t]}
        for t in range(dyn["horizon"])
    ])

    print("=" * 82)
    print("真实数据 V3 验证：AG News + MiniLM-384")
    print("=" * 82)
    print(f"真实相似度: mean={real_s.mean():.4f}, median={np.median(real_s):.4f}, "
          f"q99={np.quantile(real_s,0.99):.4f}, P(s>=0.85)={np.mean(real_s>=0.85):.6%}")
    print(f"校准阈值: {chosen_th:.3f} | test precision={test_metrics['precision']:.3f}, "
          f"coverage={test_metrics['recall_coverage']:.4%}, "
          f"条件错误接受={test_metrics['false_accept_conditional']:.2%}")
    print(f"动态 5% 游走 t=10: 索引失效={dyn['invalidation_t10']:.2%}, "
          f"bit change={dyn['bit_change_t10']:.2%}, mean cos={dyn['mean_cosine_t10']:.4f}")
    print(f"跨维翻译: coverage={cross['metrics_at_threshold']['coverage']:.4%}, "
          f"precision={cross['metrics_at_threshold']['precision']:.2%}, "
          f"条件冲突={cross['metrics_at_threshold']['false_accept_conditional']:.2%}")
    print(f"渗流: base GCC={perc['base_gcc_fraction']:.2%}, "
          f"q_c={perc['critical_translator_density']:.2%}, edges={perc['edges']:,}")
    print(f"图1: {dist_path}")
    print(f"图2: {perc_path}")
    print(f"JSON: {REAL_DIR / 'real_results.json'}")
    return summary


if __name__ == "__main__":
    run()
