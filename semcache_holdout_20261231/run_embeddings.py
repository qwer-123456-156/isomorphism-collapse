# -*- coding: utf-8 -*-
"""Encode T0 queries/cache texts with the two frozen local BGE snapshots.

No API calls. Writes per-query cosine similarities (normalized dot products),
histograms and model metadata.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

HERE = Path(__file__).resolve().parent
WS = HERE.parent.parent
TASKS = HERE / "tasks_200.jsonl"

MODELS = [
    {
        "key": "bge-small-zh-v1.5",
        "model_id": "BAAI/bge-small-zh-v1.5",
        "revision": "7999e1d3359715c523056ef9478215996d62a620",
        "path": WS / "v3_chinese_validation_20261226" / "hf_cache" / "models--BAAI--bge-small-zh-v1.5"
        / "snapshots" / "7999e1d3359715c523056ef9478215996d62a620",
    },
    {
        "key": "bge-m3",
        "model_id": "BAAI/bge-m3",
        "revision": "5617a9f61b028005a4858fdac845db406aefb181",
        "path": WS / "v3_chinese_validation_20261226" / "hf_cache" / "models--BAAI--bge-m3"
        / "snapshots" / "5617a9f61b028005a4858fdac845db406aefb181",
    },
]
THRESHOLDS = [0.60, 0.70, 0.80, 0.90]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_tasks():
    return [json.loads(line) for line in TASKS.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    import sentence_transformers
    import torch
    import transformers
    from sentence_transformers import SentenceTransformer

    tasks = load_tasks()
    assert len(tasks) == 200
    texts = []
    index = {}

    def text_id(t):
        if t not in index:
            index[t] = len(texts)
            texts.append(t)
        return index[t]

    for task in tasks:
        for ph in task["phrasings"]:
            text_id(ph)
        text_id(task["q_prime"]["phrasing"])
    print(f"unique texts to encode: {len(texts)}", flush=True)

    pair_rows = []
    meta = {
        "date": "2026-12-31",
        "normalize_embeddings": True,
        "similarity": "dot product of L2-normalized embeddings (cosine similarity)",
        "encode_batch_size": 16,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "torch": torch.__version__,
        "sentence_transformers": sentence_transformers.__version__,
        "transformers": transformers.__version__,
        "numpy": np.__version__,
        "models": {},
    }
    stats = {"date": "2026-12-31", "conditions": {}, "by_category": {}}
    hist_rows = []
    bin_edges = [round(i * 0.05, 2) for i in range(21)]

    for spec in MODELS:
        key = spec["key"]
        path = Path(spec["path"])
        if not path.is_dir():
            raise SystemExit(f"missing model snapshot: {path}")
        t0 = time.time()
        print(f"loading {key} from {path}", flush=True)
        model = SentenceTransformer(str(path), device="cpu")
        print(f"loaded {key} in {time.time() - t0:.1f}s; dim={model.get_sentence_embedding_dimension()}", flush=True)
        t1 = time.time()
        emb = model.encode(
            texts,
            batch_size=16,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")
        elapsed = time.time() - t1
        print(f"encoded {len(texts)} texts with {key} in {elapsed:.1f}s shape={emb.shape}", flush=True)
        assert emb.shape[0] == len(texts)
        assert abs(float(np.linalg.norm(emb[0])) - 1.0) < 1e-3
        meta["models"][key] = {
            **spec,
            "path": str(path),
            "dimension": int(emb.shape[1]),
            "n_texts": int(emb.shape[0]),
            "encode_seconds": round(elapsed, 1),
            "embedding_matrix_sha256_float32_le": hashlib.sha256(emb.tobytes()).hexdigest(),
            "files": {
                name: {
                    "bytes": (path / name).stat().st_size,
                    "sha256": sha256_file(path / name),
                }
                for name in ["config.json", "modules.json", "sentence_bert_config.json", "tokenizer_config.json",
                             "tokenizer.json", "model.safetensors" if key == "bge-small-zh-v1.5" else "pytorch_model.bin"]
            },
        }
        a_by_cat, b_by_cat = {}, {}
        a_all, b_all = [], []
        for task in tasks:
            cat = task["category"]
            q_idx = [index[ph] for ph in task["phrasings"]]
            cache_a = emb[index[task["phrasings"][0]]]
            cache_b = emb[index[task["q_prime"]["phrasing"]]]
            for j, qi in enumerate(q_idx):
                qv = emb[qi]
                sb = float(np.dot(qv, cache_b))
                b_all.append(sb)
                b_by_cat.setdefault(cat, []).append(sb)
                pair_rows.append({
                    "embedding": key, "condition": "B", "category": cat,
                    "task_id": task["task_id"], "query_index": j,
                    "query_text": task["phrasings"][j],
                    "cache_text": task["q_prime"]["phrasing"],
                    "similarity": f"{sb:.9f}",
                })
                if j >= 1:
                    sa = float(np.dot(qv, cache_a))
                    a_all.append(sa)
                    a_by_cat.setdefault(cat, []).append(sa)
                    pair_rows.append({
                        "embedding": key, "condition": "A", "category": cat,
                        "task_id": task["task_id"], "query_index": j,
                        "query_text": task["phrasings"][j],
                        "cache_text": task["phrasings"][0],
                        "similarity": f"{sa:.9f}",
                    })
        for cond, vals in [("A", a_all), ("B", b_all)]:
            arr = np.asarray(vals, dtype="float64")
            stats["conditions"][f"{key}|{cond}"] = {
                "n": int(arr.size), "mean": float(arr.mean()),
                "std": float(arr.std(ddof=1)), "min": float(arr.min()), "max": float(arr.max()),
                "quantiles": {str(q): float(np.percentile(arr, q))
                              for q in [0, 1, 5, 10, 25, 50, 75, 90, 95, 99, 100]},
                "frac_ge": {f"{t:.2f}": float((arr >= t).mean()) for t in THRESHOLDS + [0.85]},
            }
            counts, _ = np.histogram(arr, bins=bin_edges)
            for i, c in enumerate(counts):
                hist_rows.append({
                    "embedding": key, "condition": cond,
                    "bin_low": f"{bin_edges[i]:.2f}", "bin_high": f"{bin_edges[i + 1]:.2f}",
                    "count": int(c), "fraction": f"{c / arr.size:.9f}",
                })
            for cat in ["改数字", "改实体", "改条件", "改否定"]:
                carr = np.asarray(a_by_cat.get(cat, []) if cond == "A" else b_by_cat.get(cat, []), dtype="float64")
                stats["by_category"].setdefault(cat, {})[f"{key}|{cond}"] = {
                    "n": int(carr.size), "mean": float(carr.mean()) if carr.size else None,
                    "median": float(np.median(carr)) if carr.size else None,
                    "min": float(carr.min()) if carr.size else None,
                    "max": float(carr.max()) if carr.size else None,
                    "frac_ge": {f"{t:.2f}": float((carr >= t).mean()) if carr.size else None
                                for t in THRESHOLDS + [0.85]},
                }
        del model
        import gc
        gc.collect()

    with (HERE / "similarity_pairs.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pair_rows[0].keys()))
        w.writeheader()
        w.writerows(pair_rows)
    with (HERE / "similarity_histograms.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(hist_rows[0].keys()))
        w.writeheader()
        w.writerows(hist_rows)
    (HERE / "similarity_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "embeddings_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote similarity_pairs.csv, similarity_histograms.csv, similarity_stats.json, embeddings_meta.json", flush=True)


if __name__ == "__main__":
    main()
