# -*- coding: utf-8 -*-
"""Shared loaders, constants and task-cluster bootstrap for semcache T1-T3."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EMBEDDINGS = ["bge-small-zh-v1.5", "bge-m3"]
EMBEDDING_MODEL_IDS = {
    "bge-small-zh-v1.5": "BAAI/bge-small-zh-v1.5",
    "bge-m3": "BAAI/bge-m3",
}
CATEGORIES = ["改数字", "改实体", "改条件", "改否定"]
THRESHOLDS = [0.60, 0.70, 0.80, 0.90]
GATES = ["G0", "G1", "G2"]
BOOTSTRAP_SEED = 20270105
BOOTSTRAP_RESAMPLES = 10000

_IDX_CACHE: dict[int, np.ndarray] = {}


def load_tasks():
    path = HERE / "tasks_200.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def load_similarities():
    path = HERE / "similarity_pairs.csv"
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            out[(row["embedding"], row["condition"], row["task_id"], int(row["query_index"]))] = float(row["similarity"])
    return out


def index_matrix(n: int) -> np.ndarray:
    if n not in _IDX_CACHE:
        rng = np.random.default_rng(BOOTSTRAP_SEED)
        _IDX_CACHE[n] = rng.integers(0, n, size=(BOOTSTRAP_RESAMPLES, n))
    return _IDX_CACHE[n]


def bootstrap_ci_per_task(counts, den) -> list:
    """Task-cluster bootstrap for a ratio of summed per-task counts.

    counts[i] = successes in task i; den[i] = queries in task i. Tasks are
    resampled with replacement; all queries of a sampled task move together.
    """
    counts = np.asarray(counts, dtype="float64")
    den = np.asarray(den, dtype="float64")
    n = counts.size
    if n == 0 or den.sum() == 0:
        return [None, None]
    idx = index_matrix(n)
    num = counts[idx].sum(axis=1)
    d = den[idx].sum(axis=1)
    valid = d > 0
    if not valid.any():
        return [None, None]
    rates = num[valid] / d[valid]
    return [float(np.percentile(rates, 2.5)), float(np.percentile(rates, 97.5))]


def pct(x) -> float:
    return round(float(x) * 100.0, 4)


def fmt_na(x):
    return "NA" if x is None else f"{x:.9f}"
