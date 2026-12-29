# -*- coding: utf-8 -*-
"""Build the independent balanced new split from unused Collu-Bench shards 0-3.

This is a data-only builder. It never calls a selection model. Pre-registered
design (to be frozen in experiment_spec.md before the model run):
- source: train-00000 ... train-00003 (shard 4 used by earlier rounds excluded)
- exclude all 75 task_keys used by the previous rounds
- pool candidates across shards; require one full-pass canonical, at least one
  wrong candidate from each of at least two distinct source models
- take 80 HumanEval + 80 MBPP with deterministic selection seed
- visible = floor(n/2), as in prior rounds
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent
REPO = STAGE.parent
WORKSPACE = REPO.parent
for _p in (HERE, WORKSPACE / ".v3deps"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pyarrow.parquet as pq  # noqa: E402
from collu_common import (  # noqa: E402
    assemble_code, execute_tests, fn_name_of, sha256_text,
    stable_int, test_split_indices, tests_of_row,
)

DATASETS = ("humaneval", "mbpp")
READ_COLUMNS = ["idx", "model", "dataset", "task_id", "meta", "model_output", "closest_gt"]
OLD_DATA = REPO / "benchmark_pilot_collu_api_20261229" / "data" / "collu_selected_tasks.json"
DEFAULT_SHARD_DIR = Path(r"C:\Users\21182\AppData\Local\Temp\dsh_collu_cache_stage2\data")
SELECTION_SEED = 20261229
TEST_SPLIT_SEED = 20261229
MAX_WORKERS = 8


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard-dir", default=str(DEFAULT_SHARD_DIR))
    ap.add_argument("--out", default=str(HERE / "data" / "collu_newsplit_160.json"))
    ap.add_argument("--audit-out", default=str(HERE / "results" / "data_build_audit.json"))
    ap.add_argument("--target-per-dataset", type=int, default=80)
    ap.add_argument("--timeout", type=float, default=8.0)
    args = ap.parse_args()
    shard_dir = Path(args.shard_dir)
    files = sorted(shard_dir.glob("*.parquet"))
    if not files:
        raise SystemExit(f"no parquet files in {shard_dir}")

    rows = []
    file_info = []
    for p in files:
        table = pq.read_table(p, columns=READ_COLUMNS)
        got = table.to_pylist()
        for r in got:
            r["_shard"] = p.name
        rows.extend(got)
        file_info.append({"name": p.name, "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    rows = [r for r in rows if r.get("dataset") in DATASETS]
    old_payload = json.loads(OLD_DATA.read_text(encoding="utf-8"))
    old_keys = {t["task_key"] for t in old_payload["tasks"]}
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(str(r["dataset"]), str(r["task_id"]))].append(r)

    pre_models = {k: len({r["model"] for r in v}) for k, v in groups.items()}
    keep = {k: v for k, v in groups.items() if f"{k[0]}/{k[1]}" not in old_keys and pre_models[k] >= 2}
    print(f"rows in HE/MBPP: {len(rows)}; unique tasks: {len(groups)}; "
          f"non-old with >=2 models: {len(keep)}; old excluded: {sum(1 for k in groups if f'{k[0]}/{k[1]}' in old_keys)}", flush=True)

    # Execute tests on candidate outputs and canonical solutions for the prefiltered tasks.
    work = []
    group_meta = {}
    for key, rs in sorted(keep.items()):
        first = rs[0]
        tests, setup = tests_of_row(first)
        if len(tests) < 2:
            continue
        name = fn_name_of(first)
        spec = (first.get("meta") or {}).get("text") or ""
        if not name or not str(spec).strip():
            continue
        group_meta[key] = {"tests": tests, "setup": setup, "rows": rs, "fn_name": name, "spec": str(spec).strip()}
        for r in rs:
            for field, kind in (("closest_gt", "gt"), ("model_output", "out")):
                code = assemble_code(r, r.get(field))
                if not code:
                    continue
                work.append({
                    "key": key, "kind": kind, "code": code, "code_sha256": sha256_text(code),
                    "model": r.get("model"), "original_idx": r.get("idx"), "shard": r.get("_shard"),
                    "tests": tests, "setup": setup,
                })
    print(f"test work items: {len(work)} for {len(group_meta)} tasks", flush=True)
    results = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(execute_tests, w["code"], w["tests"], w["setup"], args.timeout): w for w in work}
        done = 0
        for f in as_completed(futs):
            w = futs[f]
            try:
                rr = f.result()
            except Exception as e:
                rr = {"results": [False] * len(w["tests"]), "status": "error", "returncode": None, "stderr_tail": repr(e)[-500:]}
            results[(w["key"], w["kind"], w["code_sha256"])] = rr
            done += 1
            if done % 250 == 0:
                print(f"tests {done}/{len(work)} secs {time.time()-t0:.1f}", flush=True)
    print(f"test execution done {time.time()-t0:.1f}s", flush=True)

    eligible = []
    audit_tasks = {}
    for key, gm in sorted(group_meta.items()):
        rs = gm["rows"]
        tests = gm["tests"]
        gts, outs = [], []
        for r in rs:
            gt_code = assemble_code(r, r.get("closest_gt"))
            if gt_code:
                h = sha256_text(gt_code)
                gts.append({"code": gt_code, "code_sha256": h, "original_idx": r.get("idx"),
                            "shard": r.get("_shard"), "result": results.get((key, "gt", h))})
            out_code = assemble_code(r, r.get("model_output"))
            if out_code:
                h = sha256_text(out_code)
                outs.append({"code": out_code, "code_sha256": h, "model": r.get("model"),
                             "original_idx": r.get("idx"), "shard": r.get("_shard"),
                             "result": results.get((key, "out", h))})
        canonical = None
        for g in sorted(gts, key=lambda x: x["original_idx"] if x["original_idx"] is not None else 10**18):
            rr = g["result"]
            if rr and rr.get("status") == "ok" and all(rr.get("results", [])):
                canonical = g
                break
        bad = []
        for o in outs:
            rr = o["result"]
            if rr and rr.get("status") == "ok" and rr.get("results") and not all(rr["results"]):
                bad.append(o)
        # Deduplicate by code hash, preserving deterministic sorted order.
        seen, uniq = set(), []
        for o in sorted(bad, key=lambda x: (x["code_sha256"], str(x["model"]), str(x["original_idx"]))):
            if o["code_sha256"] not in seen:
                seen.add(o["code_sha256"]); uniq.append(o)
        bad = uniq
        models = sorted({o["model"] for o in bad if o.get("model")})
        audit_tasks[f"{key[0]}/{key[1]}"] = {
            "tests": len(tests), "canonical_pass": bool(canonical), "wrong_candidates": len(bad),
            "wrong_models": models, "visible_n_if_selected": len(tests) // 2,
        }
        if not canonical or len(models) < 2 or len(bad) < 2:
            continue
        eligible.append((key, gm, canonical, bad, models))

    print(f"eligible tasks (canonical passes, >=2 wrong candidates, >=2 source models): {len(eligible)}; "
          f"by dataset={dict(collections.Counter(k[0] for k, *_ in eligible))}", flush=True)

    selectable = []
    for key, gm, canonical, bad, models in eligible:
        by_model = collections.defaultdict(list)
        for o in bad:
            by_model[o["model"]].append(o)
        models_order = list(by_model)
        random.Random(SELECTION_SEED + stable_int("option-models:" + "/".join(key))).shuffle(models_order)
        chosen = []
        for m in models_order[:2]:
            opts = sorted(by_model[m], key=lambda x: (x["code_sha256"], str(x["original_idx"])))
            chosen.append(dict(opts[0]))
        if len(chosen) < 2:
            continue
        selectable.append((key, gm, canonical, chosen))

    pools = {ds: [x for x in selectable if x[0][0] == ds] for ds in DATASETS}
    print("selectable pools:", {ds: len(v) for ds, v in pools.items()}, flush=True)
    if any(len(pools[ds]) < args.target_per_dataset for ds in DATASETS):
        raise SystemExit(f"not enough selectable tasks for target {args.target_per_dataset}: {[ (ds,len(pools[ds])) for ds in DATASETS]}")

    selected = {}
    for ds in DATASETS:
        pool = list(pools[ds])
        random.Random(SELECTION_SEED + stable_int("stage2-select:" + ds)).shuffle(pool)
        selected[ds] = pool[:args.target_per_dataset]
        print(f"selected {ds}: {len(selected[ds])}", flush=True)
    chosen_all = selected["humaneval"] + selected["mbpp"]
    chosen_all.sort(key=lambda x: (x[0][0], int(x[0][1]) if str(x[0][1]).isdigit() else 10**18, str(x[0][1])))

    tasks = []
    for task_index, (key, gm, canonical, chosen) in enumerate(chosen_all):
        dataset, task_id = key
        tests = gm["tests"]
        split_seed = TEST_SPLIT_SEED + stable_int("split:" + dataset + "/" + task_id)
        vis_idx, hid_idx = test_split_indices(len(tests), split_seed)
        visible = [tests[i] for i in vis_idx]
        hidden = [tests[i] for i in hid_idx]

        def opt_dict(o, is_correct, source):
            rr = o["result"]
            vals = rr.get("results", []) if rr else []
            return {
                "is_correct": bool(is_correct), "source": source, "source_model": o.get("model"),
                "original_idx": o.get("original_idx"), "source_shard": o.get("shard"),
                "code": o["code"], "code_sha256": o["code_sha256"],
                "full_test_results": vals,
                "pass_full": bool(vals) and all(vals),
                "pass_visible": bool(vals) and all(vals[i] for i in vis_idx),
                "pass_hidden": bool(vals) and all(vals[i] for i in hid_idx),
            }

        copt = opt_dict(canonical, True, "collu_closest_gt")
        if not copt["pass_full"]:
            raise RuntimeError(f"selected task {key} canonical failed full tests")
        options = [copt]
        for o in chosen:
            wopt = opt_dict(o, False, "collu_model_output")
            if wopt["pass_full"]:
                raise RuntimeError(f"selected task {key} chosen wrong candidate passes full tests")
            options.append(wopt)
        if len({o["source_model"] for o in options[1:]}) != 2:
            raise RuntimeError(f"selected task {key} wrong models are not distinct")
        tasks.append({
            "task_index": task_index,
            "task_key": f"{dataset}/{task_id}",
            "dataset": dataset, "task_id": task_id,
            "fn_name": gm["fn_name"], "spec": gm["spec"],
            "signature": (gm["rows"][0].get("meta") or {}).get("start_code") if dataset == "humaneval" else (gm["rows"][0].get("meta") or {}).get("fn_def"),
            "visible_tests": visible, "hidden_tests": hidden,
            "test_setup_code": gm["setup"],
            "visible_test_indices": vis_idx, "hidden_test_indices": hid_idx,
            "test_split_seed": split_seed,
            "options": options,
        })

    source_models = collections.Counter()
    pair_counts = collections.Counter()
    for t in tasks:
        wrong = [o for o in t["options"] if not o["is_correct"]]
        pair = tuple(sorted(o["source_model"] for o in wrong))
        pair_counts[pair] += 1
        for o in wrong:
            source_models[o["source_model"]] += 1
    audit = {
        "date": "2026-12-29", "selection_seed": SELECTION_SEED, "test_split_seed_base": TEST_SPLIT_SEED,
        "shard_dir": str(shard_dir), "shard_files": file_info,
        "source_models_all": dict(collections.Counter(r["model"] for r in rows)),
        "old_task_keys_excluded_count": len(old_keys),
        "rows_in_datasets": len(rows), "tasks_total_unique": len(groups),
        "prefilter_non_old_ge2_models": len(keep),
        "eligible_ge2_wrong_models": len(eligible),
        "eligible_by_dataset": dict(collections.Counter(k[0] for k, *_ in eligible)),
        "selectable_pools": {ds: len(v) for ds, v in pools.items()},
        "selected_tasks": len(tasks), "dataset_counts": dict(collections.Counter(t["dataset"] for t in tasks)),
        "wrong_source_model_counts": dict(source_models),
        "selected_wrong_model_pair_counts": {" | ".join(k): v for k, v in sorted(pair_counts.items())},
        "task_shard_overlap_counts": dict(collections.Counter(len({o.get("source_shard") for o in t["options"]}) for t in tasks)),
        "test_split": {
            "visible": dict(collections.Counter(len(t["visible_tests"]) for t in tasks)),
            "hidden": dict(collections.Counter(len(t["hidden_tests"]) for t in tasks)),
        },
        "wrong_candidate_visible_pass": dict(collections.Counter(
            "pass" if o["pass_visible"] else "fail" for t in tasks for o in t["options"] if not o["is_correct"]
        )),
        "test_execution": {"work_items": len(work), "seconds": round(time.time() - t0, 2)},
        "audit_tasks": audit_tasks,
    }
    payload = {
        "metadata": {
            "dataset": "lt-asset/collu-bench", "hf_revision": "886c68053c5f4f63dfd41d9162b5b91e227e94c3",
            "license": "BSD-3-Clause-Clear", "source_url": "https://huggingface.co/datasets/lt-asset/collu-bench",
            "used_shards": [x["name"] for x in file_info],
            "note": "Independent new split: unused shards 0-3, old 75 task keys excluded, balanced 80 HumanEval + 80 MBPP; not an official Collu-Bench score; labels are official full tests, not human-certified.",
            "selection_seed": SELECTION_SEED, "test_split_seed_base": TEST_SPLIT_SEED,
            "excluded_old_task_keys_file": str(OLD_DATA), "excluded_old_task_count": len(old_keys),
        },
        "n_tasks": len(tasks), "n_options": [3], "tasks": tasks,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.audit_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    # Remove full audit_tasks from the saved audit? Keep, for auditability.
    Path(args.audit_out).write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in audit.items() if k not in ("audit_tasks", "shard_files")}, ensure_ascii=False, indent=2), flush=True)
    print("saved", args.out, args.audit_out, flush=True)


if __name__ == "__main__":
    main()
