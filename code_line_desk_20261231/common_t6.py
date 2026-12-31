# -*- coding: utf-8 -*-
"""Shared loaders and hash checks for the T6 desk analysis (read-only inputs)."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "classeval_fresh_holdout_20261230"

INPUT_HASHES = {
    "data/classeval_tasks_87.json": "49b673453215de301c4debd33ca07220f14f36804f2291e3afea0e0b192ea916",
    "results/candidate_pools.json": "003dfceaffd8f074cba3e0da9d4ef26f475b68ddcf87d9cac514d4e68b537d3d",
    "results/selection_frozen.json": "d33c1bf754781398027b5b6c494b8fad95f0c21e2381c890022294ca3c1fd905",
    "results/candidate_labels.csv": "da7165d742b2566013fd521c481c1b04d67a6d8b2085fd7b060ada4eb8025f90",
    "results/test_results.json": "6536512e1d056f51eb6a6fe56c222bdf67a2c91e7ec47313af8e7811785a2e17",
    "results/selection/deepseek-v4-pro/records_all.json": "c9c73a48e4218508292db724a19a39d1acf6dbb4dee49449f86342eb317ce9f0",
    "results/selection/deepseek-flash/records_all.json": "4ed2913b32b6fd82a29cc2a9ae46086437d07ae5909fd5d42664c6a8e18a4e54",
    "model_plan.json": "392db2d33d5db13ce1941615f6646b4b65945a2a4bc61d810c5302e79dda73ea",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_inputs() -> dict:
    got = {}
    for rel, expected in INPUT_HASHES.items():
        path = BASE / rel
        digest = sha256_file(path)
        if digest != expected:
            raise SystemExit(f"input hash mismatch: {rel}: {digest} != {expected}")
        got[rel] = digest
    return got


def load_tasks() -> dict:
    raw = json.loads((BASE / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))
    return raw["tasks"]


def load_pools() -> list[dict]:
    raw = json.loads((BASE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))
    return raw["pools"]


def load_labels() -> dict[tuple[str, int], dict]:
    out = {}
    with (BASE / "results" / "candidate_labels.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["task_id"], int(row["candidate_index"]))
            out[key] = {
                "task_id": row["task_id"],
                "task_index": int(row["task_index"]),
                "candidate_index": int(row["candidate_index"]),
                "generator_model": row["generator_model"],
                "public": row["public"],
                "private": row["private"],
                "full": row["full"],
            }
    return out


def load_records(model: str) -> list[dict]:
    path = BASE / "results" / "selection" / model / "records_all.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_summary() -> dict:
    return json.loads((BASE / "results" / "summary_metrics.json").read_text(encoding="utf-8"))


def task_classes(labels: dict[tuple[str, int], dict]) -> dict[str, list[str]]:
    by_task: dict[str, list[bool]] = {}
    for (task_id, _), row in labels.items():
        by_task.setdefault(task_id, []).append(row["private"] == "pass")
    out: dict[str, list[str]] = {"zero_pass": [], "one_pass": [], "multi_pass": []}
    for task_id, flags in by_task.items():
        n = sum(flags)
        out["zero_pass" if n == 0 else "one_pass" if n == 1 else "multi_pass"].append(task_id)
    return out


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
