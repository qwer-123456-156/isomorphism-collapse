# -*- coding: utf-8 -*-
"""True binary source-balanced diagnostic on the frozen 75-task set.

For each task, construct two actual two-option prompts:
  correct canonical vs GPT-4o-mini wrong
  correct canonical vs Llama3-8B wrong
Use four seeds with exact position balance (2 correct-first / 2 correct-second).
No execution gate and no self-consistency in this experiment.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent
REPO = STAGE.parent
WORKSPACE = REPO.parent
OLD_API = REPO / "benchmark_pilot_collu_api_20261229"
OLD_PILOT = REPO / "benchmark_pilot_collu_20261229"
for _p in (OLD_API, OLD_PILOT, WORKSPACE / ".v3deps"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import run_collu_acceptance_pilot as prior  # noqa: E402
from run_collu_api_pilot import (  # noqa: E402
    ApiBudget, PRICE_AS_OF, PRICE_SOURCE, PRICE_TABLE, api_score, auth_headers, read_dsh_account_token,
)

SEEDS = [20261229, 20261230, 20261231, 20261232]
CONDITIONS = ["gpt4o_mini", "llama3_8b"]
DATA = OLD_API / "data" / "collu_selected_tasks.json"
EXPECTED_DATA_SHA = "44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df"
API_BASE = "https://api.deepseek.com"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=["deepseek-v4-pro", "deepseek-flash"])
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--seeds", default=",".join(str(s) for s in SEEDS))
    ap.add_argument("--limit-tasks", type=int, default=0)
    ap.add_argument("--request-timeout", type=float, default=120.0)
    ap.add_argument("--max-retries", type=int, default=5)
    ap.add_argument("--auth-mode", choices=["account", "api-key"], default="account")
    ap.add_argument("--token-file", default=str(Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"))
    ap.add_argument("--api-key-env", default="DEEPSEEK_API_KEY")
    ap.add_argument("--budget-cny", type=float, default=5.0)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    data_hash = hashlib.sha256(DATA.read_bytes()).hexdigest()
    if data_hash != EXPECTED_DATA_SHA:
        raise SystemExit(f"data SHA mismatch {data_hash}")
    data, tasks = prior.load_data(DATA)
    if args.limit_tasks:
        tasks = tasks[: args.limit_tasks]
        for i, t in enumerate(tasks):
            t["task_index"] = i
    outdir = Path(args.out_dir) if args.out_dir else HERE / "results" / args.model
    outdir.mkdir(parents=True, exist_ok=True)
    token = read_dsh_account_token(Path(args.token_file)) if args.auth_mode == "account" else os.environ.get(args.api_key_env, "")
    if not token:
        raise SystemExit("missing token")
    headers = auth_headers(args.auth_mode, token)
    budget = ApiBudget(args.budget_cny)
    all_records = {}
    run_meta = {}

    for seed in seeds:
        rec_path = outdir / f"records_{seed}.json"
        meta_path = outdir / f"meta_{seed}.json"
        if args.resume and rec_path.exists() and meta_path.exists():
            all_records[seed] = json.loads(rec_path.read_text(encoding="utf-8"))
            run_meta[seed] = json.loads(meta_path.read_text(encoding="utf-8"))
            budget.add(float(run_meta[seed].get("total_cost_cny", 0.0)))
            print("resumed seed", seed, flush=True)
            continue
        seed_index = SEEDS.index(seed)
        correct_first = (seed_index % 2 == 0)  # slots 0,2 correct-first; 1,3 correct-second
        records = []
        t0 = time.time()
        for pos, task in enumerate(tasks):
            options = task["options"]
            correct_idx = next(i for i, o in enumerate(options) if o["is_correct"])
            for condition in CONDITIONS:
                wrong_idxs = [i for i, o in enumerate(options) if (not o["is_correct"]) and o.get("source_model") == condition]
                if len(wrong_idxs) != 1:
                    raise RuntimeError(f"{task['task_key']} {condition}: wrong indices {wrong_idxs}")
                wrong_idx = wrong_idxs[0]
                order = [correct_idx, wrong_idx] if correct_first else [wrong_idx, correct_idx]
                messages = prior.build_prompt(task, order)
                budget.check()
                s = api_score(messages, args.model, headers, API_BASE, args.request_timeout, args.max_retries)
                budget.add(s["api"]["cost_cny"])
                p_a, p_b, p_c = s["probs"]
                ab_sum = p_a + p_b
                if ab_sum <= 0:
                    raise RuntimeError(f"zero A+B mass for {task['task_key']} {condition} seed {seed}: {s['probs']}")
                p_binary = [p_a / ab_sum, p_b / ab_sum]
                correct_position = order.index(correct_idx)
                p_correct = p_binary[correct_position]
                p_wrong = p_binary[1 - correct_position]
                top1_correct = bool(p_correct > p_wrong)
                records.append({
                    "model": args.model, "run_seed": seed, "slot_index": seed_index,
                    "task_index": task["task_index"], "task_key": task["task_key"],
                    "dataset": task["dataset"], "task_id": task["task_id"],
                    "condition": condition, "correct_option_index": correct_idx,
                    "wrong_option_index": wrong_idx, "wrong_source_model": condition,
                    "option_order": order, "correct_position": correct_position,
                    "position_label": "A" if correct_position == 0 else "B",
                    "p_letter_A": p_a, "p_letter_B": p_b, "p_letter_C": p_c,
                    "p_correct": p_correct, "p_wrong": p_wrong,
                    "top1_correct": top1_correct, "tie": bool(abs(p_correct - p_wrong) < 1e-12),
                    "generated_token": s["generated_token"], "finish_reason": s["finish_reason"],
                    "letter_evidence": s["letter_evidence"], "missing_letters": s["missing_letters"],
                    "api_call": s["api"], "input_tokens": s["input_tokens"], "api_seconds": s["forward_seconds"],
                })
            if (pos + 1) % 10 == 0 or (pos + 1) == len(tasks):
                print(f"seed {seed} slot {seed_index} {pos+1}/{len(tasks)} tasks; elapsed {time.time()-t0:.1f}s; cost {budget.spent_cny:.4f}", flush=True)
        meta = {
            "model": args.model, "run_seed": seed, "slot_index": seed_index,
            "correct_first": correct_first, "n_tasks": len(tasks), "n_conditions": len(CONDITIONS),
            "n_requests": len(records), "seconds": time.time() - t0,
            "total_cost_cny": sum(float(r["api_call"]["cost_cny"]) for r in records),
            "total_input_tokens": sum(int(r["input_tokens"]) for r in records),
            "mean_input_tokens": sum(int(r["input_tokens"]) for r in records) / len(records),
            "api_seconds": sum(float(r["api_seconds"]) for r in records),
            "missing_letters": sum(bool(r["missing_letters"]) for r in records),
            "retries": sum(int(r["api_call"].get("attempts") or 0) - 1 for r in records),
        }
        all_records[seed] = records
        run_meta[seed] = meta
        rec_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"seed {seed} slot {seed_index} done: {len(records)} calls, cost {meta['total_cost_cny']:.4f}, elapsed {meta['seconds']:.1f}s", flush=True)

    flat = [r for seed in seeds for r in all_records[seed]]
    (outdir / "records_all.json").write_text(json.dumps(flat, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "experiment": "benchmark_pilot_collu_binary_source_20261229",
        "status": "DONE", "model": args.model, "data_sha256": data_hash,
        "n_tasks": len(tasks), "seeds": seeds, "positions": "slot 0/2 correct at A; slot 1/3 correct at B",
        "conditions": CONDITIONS, "n_requests": len(flat),
        "total_cost_cny": sum(float(r["api_call"]["cost_cny"]) for r in flat),
        "total_input_tokens": sum(int(r["input_tokens"]) for r in flat),
        "total_api_seconds": sum(float(r["api_seconds"]) for r in flat),
        "api_models_returned": dict(collections.Counter(str(r["api_call"].get("model_returned")) for r in flat)),
        "api_finish_reasons": dict(collections.Counter(str(r.get("finish_reason")) for r in flat)),
        "missing_letter_calls": sum(bool(r["missing_letters"]) for r in flat),
        "max_attempts": max(int(r["api_call"].get("attempts") or 0) for r in flat),
        "price_as_of": PRICE_AS_OF, "price_source": PRICE_SOURCE,
        "price_table_cny_per_million": PRICE_TABLE,
        "api_snapshot_file": str(HERE / "api_model_snapshot_before_run.json"),
        "note": "True two-option diagnostic on the frozen 75 tasks; same tasks were used in earlier rounds, not a fresh holdout. No gate or human review in this experiment.",
    }
    (outdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
