# -*- coding: utf-8 -*-
"""Build the 2026-12-30 fresh holdout from unused shard-4 tasks.

No tests are executed in this script. Candidate membership is chosen only from
metadata and code strings:
- exclude old 75 task keys and the 2026-12-29 new-split 160 task keys;
- require at least two official tests, a function name and specification;
- include all distinct assembled model_output codes (no test-based filtering);
- add one deterministic canonical code (the smallest SHA-256 among distinct
  assembled closest_gt codes);
- keep tasks with at least two distinct candidates;
- split tests into visible=floor(n/2) and hidden=rest with a fixed seed.

The output contains no test results and no pass/fail labels.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORKSPACE = REPO.parent
for _p in (HERE, WORKSPACE / ".v3deps"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pyarrow.parquet as pq  # noqa: E402
from collu_common import assemble_code, fn_name_of, sha256_text, stable_int, test_split_indices, tests_of_row  # noqa: E402

DATASETS = ("humaneval", "mbpp")
READ_COLUMNS = ["idx", "model", "dataset", "task_id", "meta", "model_output", "closest_gt"]
DEFAULT_SHARD = Path(r"C:\Users\21182\AppData\Local\Temp\dsh_collu_shards\train-00004-of-00005.parquet")
OLD_DATA = REPO / "benchmark_pilot_collu_api_20261229" / "data" / "collu_selected_tasks.json"
NEW_DATA = REPO / "benchmark_pilot_collu_api_20261229_stage2" / "new_split_20261229" / "data" / "collu_newsplit_160.json"
TEST_SPLIT_SEED_BASE = 20261230


def load_keys(path: Path) -> set[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {t["task_key"] for t in payload["tasks"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", default=str(DEFAULT_SHARD))
    ap.add_argument("--old-data", default=str(OLD_DATA))
    ap.add_argument("--new-data", default=str(NEW_DATA))
    ap.add_argument("--out", default=str(HERE / "data" / "collu_fresh_holdout_120.json"))
    ap.add_argument("--audit-out", default=str(HERE / "results" / "data_build_audit.json"))
    args = ap.parse_args()

    shard_path = Path(args.shard)
    old_keys = load_keys(Path(args.old_data))
    new_keys = load_keys(Path(args.new_data))
    rows = [r for r in pq.read_table(shard_path, columns=READ_COLUMNS).to_pylist() if r.get("dataset") in DATASETS]
    shard_sha = hashlib.sha256(shard_path.read_bytes()).hexdigest()

    groups: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for r in rows:
        groups[(str(r["dataset"]), str(r["task_id"]))].append(r)

    eligible = []
    exclusions = collections.Counter()
    for key, rs in sorted(groups.items()):
        task_key = f"{key[0]}/{key[1]}"
        if task_key in old_keys:
            exclusions["old_75"] += 1
            continue
        if task_key in new_keys:
            exclusions["new_160"] += 1
            continue

        first = rs[0]
        tests, setup = tests_of_row(first)
        fn_name = fn_name_of(first)
        spec = (first.get("meta") or {}).get("text") or ""
        if len(tests) < 2:
            exclusions["lt2_tests"] += 1
            continue
        if not fn_name or not str(spec).strip():
            exclusions["missing_name_or_spec"] += 1
            continue

        outs: dict[str, dict] = {}
        gts: dict[str, dict] = {}
        for r in rs:
            out_code = assemble_code(r, r.get("model_output"))
            if out_code:
                outs.setdefault(out_code, {
                    "models": set(), "original_idxs": [], "shards": [],
                })
                outs[out_code]["models"].add(str(r.get("model")))
                outs[out_code]["original_idxs"].append(r.get("idx"))
                outs[out_code]["shards"].append(r.get("_shard", shard_path.name))
            gt_code = assemble_code(r, r.get("closest_gt"))
            if gt_code:
                gts.setdefault(gt_code, {
                    "original_idxs": [], "shards": [],
                })
                gts[gt_code]["original_idxs"].append(r.get("idx"))
                gts[gt_code]["shards"].append(r.get("_shard", shard_path.name))

        if not outs:
            exclusions["no_model_output_code"] += 1
            continue
        if not gts:
            exclusions["no_canonical_code"] += 1
            continue

        canonical = min(gts, key=sha256_text)
        all_codes = sorted(set(outs) | {canonical}, key=sha256_text)
        if len(all_codes) < 2:
            exclusions["lt2_candidates"] += 1
            continue

        options = []
        for code in all_codes:
            sha = sha256_text(code)
            in_out = code in outs
            is_canonical = code == canonical
            if is_canonical and in_out:
                source = "canonical+model_output"
            elif is_canonical:
                source = "canonical"
            else:
                source = "model_output"
            models = sorted(outs[code]["models"]) if in_out else []
            options.append({
                "candidate_index": len(options),
                "code": code,
                "code_sha256": sha,
                "source": source,
                "source_model": ",".join(models) if models else None,
                "original_idxs": sorted(set(x for x in (
                    (outs[code]["original_idxs"] if in_out else []) +
                    (gts[code]["original_idxs"] if is_canonical else [])
                ) if x is not None)),
                "source_shards": sorted(set(
                    (outs[code]["shards"] if in_out else []) +
                    (gts[code]["shards"] if is_canonical else [])
                )),
            })

        # Tests are split only; they are not executed here.
        split_seed = TEST_SPLIT_SEED_BASE + stable_int("fresh-holdout:" + task_key)
        vis_idx, hid_idx = test_split_indices(len(tests), split_seed)
        visa = [tests[i] for i in vis_idx]
        hida = [tests[i] for i in hid_idx]
        meta = first.get("meta") or {}
        signature = meta.get("start_code") if first.get("dataset") == "humaneval" else meta.get("fn_def")
        eligible.append({
            "task_key": task_key,
            "dataset": key[0],
            "task_id": key[1],
            "fn_name": fn_name,
            "spec": str(spec).strip(),
            "signature": signature,
            "visible_tests": visa,
            "hidden_tests": hida,
            "visible_test_indices": vis_idx,
            "hidden_test_indices": hid_idx,
            "test_split_seed": split_seed,
            "test_setup_code": setup,
            "options": options,
        })

    # Deterministic task order: dataset, then numeric task_id when possible.
    eligible.sort(key=lambda t: (t["dataset"], int(t["task_id"]) if str(t["task_id"]).isdigit() else 10**18, str(t["task_id"])))
    for i, t in enumerate(eligible):
        t["task_index"] = i

    payload = {
        "experiment": "collu_fresh_holdout_20261230",
        "date": "2026-12-30",
        "source": {
            "dataset": "lt-asset/collu-bench",
            "revision": "886c68053c5f4f63dfd41d9162b5b91e227e94c3",
            "shard_file": shard_path.name,
            "shard_sha256": shard_sha,
            "shard_bytes": shard_path.stat().st_size,
        },
        "n_tasks": len(eligible),
        "candidate_count_distribution": dict(sorted(collections.Counter(len(t["options"]) for t in eligible).items())),
        "dataset_counts": dict(sorted(collections.Counter(t["dataset"] for t in eligible).items())),
        "n_tests_distribution": dict(sorted(collections.Counter(len(t["visible_tests"]) + len(t["hidden_tests"]) for t in eligible).items())),
        "source_model_counts": dict(sorted(collections.Counter(o.get("source_model") for t in eligible for o in t["options"] if o.get("source_model")).items())),
        "test_split_seed_base": TEST_SPLIT_SEED_BASE,
        "test_split_rule": "visible=floor(n/2), hidden=rest; seed=20261230+stable_int('fresh-holdout:'+task_key)",
        "canonical_rule": "smallest SHA-256 among distinct assembled closest_gt codes",
        "candidate_rule": "all distinct assembled model_output codes + deterministic canonical; no test outcomes used",
        "old_task_keys_excluded_count": len(old_keys),
        "new_task_keys_excluded_count": len(new_keys),
        "rows_in_datasets": len(rows),
        "unique_tasks_in_dataset_shard": len(groups),
        "after_old_new_exclusion": len(groups) - exclusions["old_75"] - exclusions["new_160"],
        "exclusion_reasons_after_old_new": dict(exclusions),
        "note": "No tests were executed in this builder. No pass/fail labels are stored. Candidate selection is metadata/code-only and cannot use final hidden tests.",
        "tasks": eligible,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    audit = {
        "date": "2026-12-30",
        "shard_sha256": shard_sha,
        "shard_file": shard_path.name,
        "rows_in_datasets": len(rows),
        "unique_tasks": len(groups),
        "old_excluded": exclusions["old_75"],
        "new_excluded": exclusions["new_160"],
        "after_old_new_exclusion": len(groups) - exclusions["old_75"] - exclusions["new_160"],
        "exclusion_reasons_after_old_new": dict(exclusions),
        "selected_tasks": len(eligible),
        "candidate_count_distribution": payload["candidate_count_distribution"],
        "dataset_counts": payload["dataset_counts"],
        "test_split_seed_base": TEST_SPLIT_SEED_BASE,
        "tests_executed": False,
        "pass_labels_stored": False,
        "task_keys": [t["task_key"] for t in eligible],
    }
    audit_path = Path(args.audit_out)
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "out": str(out), "audit": str(audit_path), "n_tasks": len(eligible),
        "candidate_counts": payload["candidate_count_distribution"],
        "dataset_counts": payload["dataset_counts"], "shard_sha256": shard_sha,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
