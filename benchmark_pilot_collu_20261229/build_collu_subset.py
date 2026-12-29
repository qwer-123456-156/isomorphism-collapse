# -*- coding: utf-8 -*-
"""Build the Collu-Bench-derived code-candidate subset for the 2026-12-29 pilot.

This script is data-only: it assembles public code candidates, executes the
public tests in isolated subprocesses, and saves a fixed subset.  It does not
run the selection model.

Only one public Collu-Bench shard is used (the convenience subset documented in
experiment_spec.md).  Selection rules are deterministic and were written before
any model results were inspected.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORKSPACE = REPO.parent
sys.path.insert(0, str(WORKSPACE / ".v3deps"))

import pyarrow.parquet as pq  # noqa: E402

from collu_common import (  # noqa: E402
    assemble_code,
    execute_tests,
    fn_name_of,
    sha256_text,
    stable_int,
    test_split_indices,
    tests_of_row,
)

SEED = 20261229
DATASETS = ("humaneval", "mbpp")
READ_COLUMNS = ["idx", "model", "dataset", "task_id", "meta", "model_output", "closest_gt"]
MAX_WORKERS = 8


def read_rows(shard_dir: Path) -> tuple[list[dict], list[dict]]:
    files = sorted(shard_dir.glob("*.parquet"))
    if not files:
        raise SystemExit(f"No parquet files in {shard_dir}")
    rows = []
    file_info = []
    for p in files:
        table = pq.read_table(p, columns=READ_COLUMNS)
        rows.extend(table.to_pylist())
        file_info.append({"name": p.name, "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    return rows, file_info


def unique_candidates(items):
    seen = set()
    out = []
    for x in items:
        h = x["code_sha256"]
        if h not in seen:
            seen.add(h)
            out.append(x)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard-dir", required=True, help="directory containing the Collu-Bench parquet shard(s) to use")
    ap.add_argument("--out", default=str(HERE / "data" / "collu_selected_tasks.json"))
    ap.add_argument("--audit-out", default=str(HERE / "results" / "data_build_audit.json"))
    ap.add_argument("--n-tasks", type=int, default=0, help="0 = all eligible tasks")
    ap.add_argument("--wrong-per-task", type=int, default=2)
    ap.add_argument("--timeout", type=float, default=8.0)
    args = ap.parse_args()

    shard_dir = Path(args.shard_dir)
    rows, file_info = read_rows(shard_dir)
    rows = [r for r in rows if r.get("dataset") in DATASETS]
    groups: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for r in rows:
        groups[(str(r["dataset"]), str(r["task_id"]))].append(r)
    print(f"shard rows used: {len(rows)}; tasks: {len(groups)}; files: {len(file_info)}", flush=True)

    work = []
    group_meta = {}
    for key, rs in sorted(groups.items()):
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
                    "model": r.get("model"), "original_idx": r.get("idx"), "tests": tests, "setup": setup,
                })

    print(f"test-execution work items: {len(work)}", flush=True)
    t0 = time.time()
    results = {}
    failures = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {
            ex.submit(execute_tests, w["code"], w["tests"], w["setup"], args.timeout): w
            for w in work
        }
        done = 0
        for f in as_completed(futs):
            w = futs[f]
            try:
                rr = f.result()
            except Exception as e:
                rr = {"results": [False] * len(w["tests"]), "status": "error", "returncode": None, "stderr_tail": repr(e)[-500:]}
            if rr.get("status") != "ok":
                failures.append({"dataset": w["key"][0], "task_id": w["key"][1], "kind": w["kind"], "code_sha256": w["code_sha256"], "status": rr.get("status")})
            results[(w["key"], w["kind"], w["code_sha256"])] = rr
            done += 1
            if done % 100 == 0:
                print(f"tests {done}/{len(work)} secs {time.time()-t0:.1f}", flush=True)
    print(f"test execution done: {time.time()-t0:.1f}s; non-ok items: {len(failures)}", flush=True)

    eligible = []
    audit_tasks = {}
    for key, gm in sorted(group_meta.items()):
        rs = gm["rows"]
        tests = gm["tests"]
        # canonical: earliest passing assembled closest_gt (first in row order)
        gts, outs = [], []
        for r in rs:
            gt_code = assemble_code(r, r.get("closest_gt"))
            if gt_code:
                h = sha256_text(gt_code)
                rr = results.get((key, "gt", h))
                gts.append({"code": gt_code, "code_sha256": h, "original_idx": r.get("idx"), "result": rr})
            out_code = assemble_code(r, r.get("model_output"))
            if out_code:
                h = sha256_text(out_code)
                rr = results.get((key, "out", h))
                outs.append({
                    "code": out_code, "code_sha256": h, "model": r.get("model"),
                    "original_idx": r.get("idx"), "result": rr,
                })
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
        bad = unique_candidates(bad)
        models = sorted({o["model"] for o in bad if o.get("model")})
        audit_tasks[f"{key[0]}/{key[1]}"] = {
            "tests": len(tests),
            "canonical_pass": bool(canonical),
            "wrong_candidates": len(bad),
            "wrong_models": models,
        }
        if not canonical or len(models) < 2 or len(bad) < 2:
            continue
        eligible.append((key, gm, canonical, bad, models))

    # Candidate selection: prefer distinct source models, one candidate per model.
    # In this shard every eligible task has exactly two eligible candidates and
    # two models, so this reduces to using both.  The general rule is fixed.
    selectable = []
    for key, gm, canonical, bad, models in eligible:
        by_model = collections.defaultdict(list)
        for o in bad:
            by_model[o["model"]].append(o)
        models_order = list(by_model)
        import random
        random.Random(SEED + stable_int("option-models:" + "/".join(key))).shuffle(models_order)
        chosen = []
        for m in models_order[: args.wrong_per_task]:
            opts = sorted(by_model[m], key=lambda x: (x["code_sha256"], str(x["original_idx"])))
            chosen.append(dict(opts[0]))
        if len(chosen) < args.wrong_per_task:
            # Fill with any other unique model candidates (not expected here).
            used = {o["code_sha256"] for o in chosen}
            for o in bad:
                if len(chosen) >= args.wrong_per_task:
                    break
                if o["code_sha256"] not in used:
                    chosen.append(dict(o)); used.add(o["code_sha256"])
        if len(chosen) < args.wrong_per_task:
            continue
        selectable.append((key, gm, canonical, chosen))

    print(f"eligible tasks (>=2 wrong candidates, >=2 models): {len(eligible)}; selectable: {len(selectable)}", flush=True)
    if args.n_tasks and args.n_tasks > 0 and len(selectable) > args.n_tasks:
        # deterministic random task subsample, only if explicitly requested
        import random
        random.Random(SEED).shuffle(selectable)
        selectable = selectable[: args.n_tasks]
    selectable.sort(key=lambda x: (x[0][0], int(x[0][1]) if str(x[0][1]).isdigit() else 10**18, str(x[0][1])))

    tasks = []
    for task_index, (key, gm, canonical, chosen) in enumerate(selectable):
        dataset, task_id = key
        tests = gm["tests"]
        split_seed = SEED + stable_int("split:" + dataset + "/" + task_id)
        vis_idx, hid_idx = test_split_indices(len(tests), split_seed)
        visible = [tests[i] for i in vis_idx]
        hidden = [tests[i] for i in hid_idx]

        def opt_dict(o, is_correct, source):
            rr = o["result"]
            vals = rr.get("results", []) if rr else []
            return {
                "is_correct": bool(is_correct),
                "source": source,
                "source_model": o.get("model"),
                "original_idx": o.get("original_idx"),
                "code": o["code"],
                "code_sha256": o["code_sha256"],
                "full_test_results": vals,
                "pass_full": bool(vals) and all(vals),
                "pass_visible": bool(vals) and all(vals[i] for i in vis_idx),
                "pass_hidden": bool(vals) and all(vals[i] for i in hid_idx),
            }

        options = []
        # Use the earliest passing canonical; all options get the same tests.
        copt = opt_dict(canonical, True, "collu_closest_gt")
        if not copt["pass_full"]:
            continue
        options.append(copt)
        ok = True
        for o in chosen:
            wopt = opt_dict(o, False, "collu_model_output")
            if wopt["pass_full"]:
                ok = False
                break
            options.append(wopt)
        if not ok or len(options) != args.wrong_per_task + 1:
            continue
        # guarantee exactly one full-pass option and two different source models
        if sum(o["is_correct"] for o in options) != 1:
            continue
        tasks.append({
            "task_index": task_index,
            "task_key": f"{dataset}/{task_id}",
            "dataset": dataset,
            "task_id": task_id,
            "fn_name": gm["fn_name"],
            "spec": gm["spec"],
            "signature": (gm["rows"][0].get("meta") or {}).get("start_code") if dataset == "humaneval" else (gm["rows"][0].get("meta") or {}).get("fn_def"),
            "visible_tests": visible,
            "hidden_tests": hidden,
            "test_setup_code": gm["setup"],
            "visible_test_indices": vis_idx,
            "hidden_test_indices": hid_idx,
            "test_split_seed": split_seed,
            "options": options,
        })

    for i, t in enumerate(tasks):
        t["task_index"] = i

    source_models = collections.Counter()
    for t in tasks:
        for o in t["options"]:
            if not o["is_correct"]:
                source_models[o.get("source_model")] += 1
    audit = {
        "date": "2026-12-29",
        "seed": SEED,
        "shard_dir": str(shard_dir),
        "shard_files": file_info,
        "rows_in_datasets": len(rows),
        "tasks_total": len(groups),
        "test_execution": {
            "work_items": len(work), "seconds": round(time.time() - t0, 2),
            "non_ok_items": len(failures), "non_ok_examples": failures[:10],
        },
        "eligible_ge2_wrong_models": len(eligible),
        "selectable": len(selectable),
        "selected_tasks": len(tasks),
        "dataset_counts": dict(collections.Counter(t["dataset"] for t in tasks)),
        "wrong_source_model_counts": dict(source_models),
        "test_split": {
            "visible": dict(collections.Counter(len(t["visible_tests"]) for t in tasks)),
            "hidden": dict(collections.Counter(len(t["hidden_tests"]) for t in tasks)),
        },
        "wrong_candidate_visible_pass": dict(collections.Counter(
            "pass" if o["pass_visible"] else "fail"
            for t in tasks for o in t["options"] if not o["is_correct"]
        )),
        "wrong_candidate_hidden_pass": dict(collections.Counter(
            "pass" if o["pass_hidden"] else "fail"
            for t in tasks for o in t["options"] if not o["is_correct"]
        )),
        "wrong_candidates_passing_visible_but_failing_full": sum(
            1 for t in tasks for o in t["options"] if not o["is_correct"] and o["pass_visible"] and not o["pass_full"]
        ),
        "eligible_task_names": [f"{k[0]}/{k[1]}" for k, *_ in eligible],
        "audit_tasks": audit_tasks,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.audit_out).parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "metadata": {
            "dataset": "lt-asset/collu-bench",
            "hf_revision": "886c68053c5f4f63dfd41d9162b5b91e227e94c3",
            "license": "BSD-3-Clause-Clear",
            "source_url": "https://huggingface.co/datasets/lt-asset/collu-bench",
            "used_shards": [x["name"] for x in file_info],
            "note": "Collu-Bench-derived acceptance panel; not an official Collu-Bench score.",
            "protocol": "experiment_spec.md",
        },
        "n_tasks": len(tasks),
        "n_options": sorted(set(len(t["options"]) for t in tasks)),
        "tasks": tasks,
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.audit_out).write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in audit.items() if k not in ("audit_tasks", "shard_files")}, ensure_ascii=False, indent=2))
    print(f"saved {args.out} ({len(tasks)} tasks) and {args.audit_out}", flush=True)


if __name__ == "__main__":
    main()
