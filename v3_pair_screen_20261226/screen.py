#!/usr/bin/env python3
"""Minimal V3 pair-screening demo.

Input: a labeled calibration CSV (id,text_a,text_b,label) and an unlabeled
query CSV (id,text_a,text_b). It embeds text pairs, chooses a cosine threshold
on a held-out subset of the labeled pairs, then outputs accept/review/reject.

This is a similarity-based screening heuristic, NOT a truth checker and not
the full V3/V1 challenge pipeline. See README.md for scope and limits.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

VERSION = "0.1-demo"


class ScreenError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_table(path: Path, labeled: bool) -> list[dict]:
    if not path.exists():
        raise ScreenError(f"file not found: {path}")
    required = ["id", "text_a", "text_b"] + (["label"] if labeled else [])
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        fields = rd.fieldnames or []
        missing = [c for c in required if c not in fields]
        if missing:
            raise ScreenError(f"{path.name}: missing column(s) {missing}; required {required}")
        rows = list(rd)
    if not rows:
        raise ScreenError(f"{path.name}: no rows")
    seen = set()
    out = []
    for line, r in enumerate(rows, 2):
        rid = (r.get("id") or "").strip()
        a, b = r.get("text_a"), r.get("text_b")
        if not rid:
            raise ScreenError(f"{path.name} line {line}: empty id")
        if rid in seen:
            raise ScreenError(f"{path.name} line {line}: duplicate id {rid!r}")
        seen.add(rid)
        if not isinstance(a, str) or not isinstance(b, str) or not a.strip() or not b.strip():
            raise ScreenError(f"{path.name} line {line}: text_a/text_b must be non-empty strings")
        if labeled:
            try:
                y = int(str(r["label"]).strip())
            except Exception:
                raise ScreenError(f"{path.name} line {line}: label must be 0 or 1")
            if y not in (0, 1):
                raise ScreenError(f"{path.name} line {line}: label must be 0 or 1")
            out.append({"id": rid, "text_a": a, "text_b": b, "label": y})
        else:
            out.append({"id": rid, "text_a": a, "text_b": b})
    return out


def stratified_split(y: np.ndarray, eval_fraction: float, seed: int):
    """Return fit/eval indices; both classes need >=2 rows for a valid split."""
    rng = np.random.default_rng(seed)
    fit, ev = [], []
    for cls in (0, 1):
        idx = np.flatnonzero(y == cls)
        if len(idx) < 2:
            raise ScreenError(f"calibration needs at least 2 rows of label {cls} for a fit/eval split; got {len(idx)}")
        idx = rng.permutation(idx)
        n_eval = int(round(len(idx) * eval_fraction))
        n_eval = max(1, min(len(idx) - 1, n_eval))
        ev.extend(idx[:n_eval].tolist())
        fit.extend(idx[n_eval:].tolist())
    return np.asarray(fit, dtype=int), np.asarray(ev, dtype=int)


def binary_metrics(scores: np.ndarray, y: np.ndarray, threshold: float) -> dict:
    pred = scores >= threshold
    tp = int(np.sum(pred & (y == 1)))
    fp = int(np.sum(pred & (y == 0)))
    fn = int(np.sum((~pred) & (y == 1)))
    tn = int(np.sum((~pred) & (y == 0)))
    return {
        "n": int(len(y)), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": float(tp / (tp + fp)) if tp + fp else None,
        "recall": float(tp / (tp + fn)) if tp + fn else None,
        "coverage": float((tp + fp) / len(y)) if len(y) else None,
        "false_accept_conditional": float(fp / (tp + fp)) if tp + fp else None,
    }


def choose_threshold(scores: np.ndarray, y: np.ndarray, target_precision: float, min_hits: int):
    """Lowest observed score threshold meeting precision>=target and TP>=min_hits.

    Returns (threshold|None, detail). If no threshold is feasible, detail gives
    the best precision among thresholds satisfying TP>=min_hits.
    """
    # Evaluate all observed thresholds once with cumulative counts (O(n log n)),
    # not by recomputing a full boolean mask for every candidate (O(n^2)).
    vals, inv = np.unique(scores, return_inverse=True)
    pos = np.bincount(inv, weights=y.astype(float)).astype(np.int64)
    neg = np.bincount(inv, weights=(1 - y).astype(float)).astype(np.int64)
    tp = np.cumsum(pos[::-1])[::-1]
    fp = np.cumsum(neg[::-1])[::-1]
    denom = tp + fp
    precision = np.divide(tp, denom, out=np.zeros(len(vals), dtype=float), where=denom > 0)
    feasible = (tp >= min_hits) & (denom > 0) & (precision >= target_precision)
    if feasible.any():
        i = int(np.flatnonzero(feasible)[0])       # values are ascending -> lowest threshold
        th = float(vals[i])
        return th, binary_metrics(scores, y, th)
    eligible = (tp >= min_hits) & (denom > 0)
    if not eligible.any():
        return None, None
    best_scores = np.where(eligible, precision, -1.0)
    i = int(np.argmax(best_scores))
    th = float(vals[i])
    return None, (th, binary_metrics(scores, y, th))


def make_summary_md(a) -> str:
    em = a["eval_metrics"]; c = a["input_counts"]
    def pct(x):
        return "—" if x is None else f"{100*x:.2f}%"
    return "\n".join([
        "# 相似度筛查结果摘要（demo）",
        "",
        "> ⚠️ 这是“相似度候选筛查”，不是事实核验、不是模型置信度、不是真伪判断。",
        "> 标签含义、阈值和抽样都由你的校准集决定；换数据/模型必须重新校准。",
        "",
        f"- 模型：`{a['model']}`（前缀：`{a['prefix']!r}`；维度：{a['embedding_dim']}）",
        f"- 阈值：`{a['threshold']:.4f}`（在拟合段选取；review band = {a['review_band']:.4f}）",
        f"- 校准数据：{a['calibration']['n_rows']} 对；拟合 {a['calibration']['n_fit']} / 评估 {a['calibration']['n_eval']}；"
        f"评估段 precision **{pct(em['precision'])}**、recall **{pct(em['recall'])}**、接受率 {pct(em['coverage'])}",
        f"- 待筛数据：{a['input']['n_rows']} 对；**accept {c['accept']} / review {c['review']} / reject {c['reject']}**",
        "",
        "## 决策口径",
        "",
        "- `accept`：相似度 ≥ 阈值。表示“达到校准集定义的相似候选”，**不是正确**。",
        "- `review`：阈值 − review_band ≤ 相似度 < 阈值。仅是需要人工看一眼的边界带，不是验收。",
        "- `reject`：低于 review 带。",
        "",
        "## 必须读的限制",
        "",
        "- 阈值只在你的校准集拟合段上选；评估段的数字也只在**校准集分布**下有效。",
        "- 这没有经过真实任务/人类复核验证；不能用于高风险决定。",
        "- 模型版本、数据分布、类别比例、文本长度变化都可能让 precision/recall 失效。",
        "- 输出 `decisions.csv` 保留了 user input id；如输入含敏感文本，请自行保护。",
        "",
        "## 文件",
        "",
        "- `summary.json`：阈值、拟合/评估指标、输入份数与计数、模型、文件哈希。",
        "- `summary.md`：本摘要。",
        "- `decisions.csv`：id, similarity, decision, threshold, review_band, model。",
    ])


def main():
    ap = argparse.ArgumentParser(description="V3 minimal pair-screen demo: calibrated cosine screening (not a truth checker)")
    ap.add_argument("--calibration", required=True, help="CSV with id,text_a,text_b,label (label 1=accept-class, 0=not)")
    ap.add_argument("--input", required=True, help="CSV with id,text_a,text_b to screen")
    ap.add_argument("--outdir", default="screen_out")
    ap.add_argument("--model", default="BAAI/bge-small-zh-v1.5", help="SentenceTransformer model id/path")
    ap.add_argument("--prefix", default="", help="text prefix for both sides; E5 models use 'query: '")
    ap.add_argument("--target-precision", type=float, default=0.80)
    ap.add_argument("--min-hits", type=int, default=50)
    ap.add_argument("--eval-fraction", type=float, default=0.30)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--review-band", type=float, default=0.01)
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--hf-cache", default=None, help="optional Hugging Face cache folder")
    args = ap.parse_args()

    if not (0 < args.target_precision <= 1):
        raise ScreenError("--target-precision must be in (0,1]")
    if args.min_hits < 1:
        raise ScreenError("--min-hits must be >=1")
    if not (0 < args.eval_fraction < 1):
        raise ScreenError("--eval-fraction must be in (0,1)")
    if args.review_band < 0:
        raise ScreenError("--review-band must be >=0")
    if args.batch_size < 1:
        raise ScreenError("--batch-size must be >=1")

    cal_path = Path(args.calibration); inp_path = Path(args.input)
    cal = read_table(cal_path, labeled=True); inp = read_table(inp_path, labeled=False)
    y = np.asarray([r["label"] for r in cal], dtype=int)
    if set(np.unique(y).tolist()) != {0, 1}:
        raise ScreenError("calibration must contain both label 0 and label 1")
    fit_idx, eval_idx = stratified_split(y, args.eval_fraction, args.seed)

    # Embed each distinct string once; calibration and query share the vector table.
    texts, seen = [], {}
    def add(t):
        if t not in seen:
            seen[t] = len(texts); texts.append(args.prefix + t)
    for r in cal + inp:
        add(r["text_a"]); add(r["text_b"])
    print(f"embedding {len(texts)} unique texts with {args.model} ...", flush=True)
    try:
        from sentence_transformers import SentenceTransformer
    except Exception as e:
        raise ScreenError("Install dependencies first: pip install numpy sentence-transformers  (" + str(e) + ")")
    model = SentenceTransformer(args.model, cache_folder=args.hf_cache, device="cpu")
    emb = np.asarray(model.encode(texts, batch_size=args.batch_size, normalize_embeddings=True,
                                  convert_to_numpy=True, show_progress_bar=False), dtype=np.float64)

    def pair_scores(rows):
        ia = np.asarray([seen[r["text_a"]] for r in rows], dtype=int)
        ib = np.asarray([seen[r["text_b"]] for r in rows], dtype=int)
        return np.einsum("ij,ij->i", emb[ia], emb[ib])

    cal_scores = pair_scores(cal); inp_scores = pair_scores(inp)
    fit_scores, fit_y = cal_scores[fit_idx], y[fit_idx]
    eval_scores, eval_y = cal_scores[eval_idx], y[eval_idx]

    th, detail = choose_threshold(fit_scores, fit_y, args.target_precision, args.min_hits)
    if th is None:
        if detail is None:
            msg = "no threshold on the fit split satisfies TP>=min_hits"
        else:
            best_th, best_m = detail
            msg = (f"no fit threshold satisfies precision>={args.target_precision:.4g} and TP>={args.min_hits}; "
                   f"best precision at TP>=min_hits is {best_m['precision']:.3f} at threshold {best_th:.4f} "
                   f"(TP={best_m['tp']}, FP={best_m['fp']})")
        raise ScreenError(msg + ". Try lower --target-precision, lower --min-hits, more labeled pairs, or another --model/--prefix.")

    fit_m = detail
    eval_m = binary_metrics(eval_scores, eval_y, th)

    # Decisions: accept at threshold; review is a band for human look just below it.
    decisions = []
    for r, sc in zip(inp, inp_scores):
        if sc >= th:
            dec = "accept"
        elif args.review_band > 0 and sc >= th - args.review_band:
            dec = "review"
        else:
            dec = "reject"
        decisions.append({"id": r["id"], "similarity": float(sc), "decision": dec,
                          "threshold": float(th), "review_band": float(args.review_band), "model": args.model})
    counts = Counter(d["decision"] for d in decisions)

    outdir = Path(args.outdir); outdir.mkdir(parents=True, exist_ok=True)
    with (outdir / "decisions.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(decisions[0].keys())); w.writeheader(); w.writerows(decisions)

    summary = {
        "tool_version": VERSION, "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "disclaimer": "Similarity screening heuristic from a calibrated embedding threshold; not truth, not human review, not the full V1/V2/V3 challenge pipeline.",
        "model": args.model, "prefix": args.prefix, "embedding_dim": int(emb.shape[1]),
        "target_precision": args.target_precision, "min_hits": args.min_hits,
        "eval_fraction": args.eval_fraction, "split_seed": args.seed, "review_band": args.review_band,
        "calibration_file": str(cal_path), "input_file": str(inp_path),
        "calibration_sha256": sha256_file(cal_path), "input_sha256": sha256_file(inp_path),
        "calibration": {"n_rows": len(cal), "n_positive": int(y.sum()), "n_negative": int((y == 0).sum()),
                        "n_fit": int(len(fit_idx)), "n_eval": int(len(eval_idx))},
        "threshold": float(th),
        "fit_at_threshold": fit_m, "eval_metrics": eval_m,
        "input": {"n_rows": len(inp)}, "input_counts": {k: int(counts.get(k, 0)) for k in ("accept", "review", "reject")},
    }
    (outdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "summary.md").write_text(make_summary_md(summary), encoding="utf-8")

    print(f"threshold={th:.4f} eval precision={eval_m['precision']} recall={eval_m['recall']}")
    print("input decisions:", summary["input_counts"])
    print("wrote", (outdir / "decisions.csv"), "and summary files")


if __name__ == "__main__":
    try:
        main()
    except ScreenError as e:
        print("ERROR:", e, file=sys.stderr)
        raise SystemExit(2)
