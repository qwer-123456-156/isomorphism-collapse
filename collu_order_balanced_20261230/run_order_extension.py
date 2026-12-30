# -*- coding: utf-8 -*-
"""Add complete cyclic rotations of the original candidate orders.

The original fresh-holdout run used one random presentation order per
(model, seed, task). This extension adds the missing cyclic rotations so that,
per (model, seed, task), each candidate appears in each presentation position
exactly once. Original records are retained; only missing conditions are called.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path


HERE = Path(__file__).resolve().parent
FRESH = HERE.parent / "collu_fresh_holdout_20261230"
sys.path.insert(0, str(FRESH))
import run_selector_holdout as sel  # noqa: E402

MODELS = ["deepseek-v4-pro", "deepseek-flash"]
SEEDS = sel.SEEDS


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=MODELS)
    ap.add_argument("--budget-cny", type=float, default=1.0)
    ap.add_argument("--request-timeout", type=float, default=120.0)
    ap.add_argument("--max-retries", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    data_path = FRESH / "data" / "collu_fresh_holdout_120.json"
    data_sha = sha256(data_path)
    if data_sha != sel.EXPECTED_DATA_SHA256:
        raise SystemExit(f"unexpected data SHA {data_sha}")
    data = load_json(data_path)
    tasks = data["tasks"]

    original = {
        model: load_json(FRESH / "results" / model / "records_all.json")
        for model in MODELS
    }
    order_maps = {
        model: {
            (r["run_seed"], r["task_index"]): r["option_order"]
            for r in original[model]
        }
        for model in MODELS
    }
    if order_maps[MODELS[0]] != order_maps[MODELS[1]]:
        raise SystemExit("original candidate orders differ across models")

    extra_conditions = []
    for seed in SEEDS:
        for task in tasks:
            n = len(task["options"])
            base_order = order_maps[MODELS[0]][(seed, task["task_index"])]
            for rot in range(1, n):
                extra_conditions.append(
                    {
                        "seed": seed,
                        "task_index": task["task_index"],
                        "task_key": task["task_key"],
                        "n_options": n,
                        "order_rotation": rot,
                        "option_order": base_order[rot:] + base_order[:rot],
                    }
                )
    print(
        "tasks", len(tasks),
        "seeds", SEEDS,
        "extra_conditions_per_model", len(extra_conditions),
        flush=True,
    )
    if args.dry_run:
        print(json.dumps(
            {
                "model": args.model,
                "extra_conditions": len(extra_conditions),
                "per_seed": dict(sorted(
                    collections.Counter(x["seed"] for x in extra_conditions).items()
                )),
                "by_n": dict(sorted(
                    collections.Counter(x["n_options"] for x in extra_conditions).items()
                )),
            },
            ensure_ascii=False,
            indent=2,
        ))
        return

    outdir = HERE / "results" / args.model
    outdir.mkdir(parents=True, exist_ok=True)
    token = sel.read_dsh_account_token(
        Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"
    )
    headers = sel.auth_headers("account", token)
    budget = sel.ApiBudget(args.budget_cny)

    all_extra = {}
    metas = {}
    for seed in SEEDS:
        rec_path = outdir / f"records_extra_{seed}.json"
        meta_path = outdir / f"meta_extra_{seed}.json"
        if args.resume and rec_path.exists() and meta_path.exists():
            all_extra[seed] = load_json(rec_path)
            metas[seed] = load_json(meta_path)
            budget.add(float(metas[seed].get("total_cost_cny", 0.0)))
            print("resumed seed", seed, flush=True)
            continue
        recs = []
        t0 = time.time()
        seed_conditions = [x for x in extra_conditions if x["seed"] == seed]
        for pos, cond in enumerate(seed_conditions):
            task = next(t for t in tasks if t["task_index"] == cond["task_index"])
            order = cond["option_order"]
            messages, prompt_text = sel.build_prompt(task, order)
            prompt_sha = hashlib.sha256(
                json.dumps(messages, ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest()
            budget.check()
            s = sel.api_score(
                messages, args.model, headers, sel.API_BASE_DEFAULT,
                args.request_timeout, args.max_retries, sel.LETTERS[:len(order)],
            )
            budget.add(s["api"]["cost_cny"])
            p_pres = s["probs"]
            p_by_candidate = [0.0] * len(order)
            for presentation_pos, original_index in enumerate(order):
                p_by_candidate[original_index] = p_pres[presentation_pos]
            top1_pos = max(range(len(order)), key=lambda i: p_pres[i])
            top1 = order[top1_pos]
            recs.append(
                {
                    "run_seed": seed,
                    "task_index": task["task_index"],
                    "task_key": task["task_key"],
                    "dataset": task["dataset"],
                    "task_id": task["task_id"],
                    "n_options": len(order),
                    "option_order": order,
                    "order_rotation": cond["order_rotation"],
                    "order_condition": f"cyclic_rotation_{cond['order_rotation']}",
                    "p_by_candidate": p_by_candidate,
                    "p_presentation": p_pres,
                    "top1_presentation_position": top1_pos,
                    "top1_candidate": top1,
                    "p_top1": float(p_pres[top1_pos]),
                    "prompt_sha256": prompt_sha,
                    "prompt_text": prompt_text,
                    "input_tokens": s["input_tokens"],
                    "forward_seconds": s["forward_seconds"],
                    "top_token_any": s["top_token_any"],
                    "api_call": s["api"],
                    "letter_evidence": s["letter_evidence"],
                    "missing_letters": s["missing_letters"],
                    "first_position_top_logprobs": s["first_position_top_logprobs"],
                    "generated_token": s["generated_token"],
                    "generated_logprob": s["generated_logprob"],
                    "finish_reason": s["finish_reason"],
                    "message_content": s["message_content"],
                }
            )
            if (pos + 1) % 20 == 0 or (pos + 1) == len(seed_conditions):
                print(
                    f"seed {seed}: {pos+1}/{len(seed_conditions)}; "
                    f"elapsed {time.time()-t0:.1f}s; cost {budget.spent_cny:.6f}",
                    flush=True,
                )
        apis = [r["api_call"] for r in recs]
        metas[seed] = {
            "run_seed": seed,
            "model_requested": args.model,
            "n_records": len(recs),
            "run_seconds": time.time() - t0,
            "total_cost_cny": sum(float(a["cost_cny"]) for a in apis),
            "total_input_tokens": sum(r["input_tokens"] for r in recs),
            "total_forward_seconds": sum(r["forward_seconds"] for r in recs),
            "missing_letter_records": sum(1 for r in recs if r.get("missing_letters")),
            "generated_letter_counts": dict(sorted(
                collections.Counter(r.get("generated_token") for r in recs).items()
            )),
            "finish_reason_counts": dict(sorted(
                collections.Counter(r.get("finish_reason") for r in recs).items()
            )),
            "api_model_returned": dict(sorted(
                collections.Counter(a.get("model_returned") for a in apis).items()
            )),
            "api_fingerprint": dict(sorted(
                collections.Counter(a.get("system_fingerprint") for a in apis).items()
            )),
        }
        all_extra[seed] = recs
        rec_path.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
        meta_path.write_text(json.dumps(metas[seed], ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"seed {seed} done; cost so far {budget.spent_cny:.6f}", flush=True)

    flat = [r for seed in SEEDS for r in all_extra[seed]]
    (outdir / "records_extra_all.json").write_text(
        json.dumps(flat, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary = {
        "experiment": "collu_order_balanced_20261230",
        "model_requested": args.model,
        "data_sha256": data_sha,
        "seeds": SEEDS,
        "n_tasks": len(tasks),
        "n_extra_records": len(flat),
        "conditions": "cyclic rotations 1..n_options-1 of the original order; original rotation 0 is in the fresh holdout",
        "total_cost_cny": sum(float(m.get("total_cost_cny", 0.0)) for m in metas.values()),
        "by_seed": {
            str(seed): {
                "n_records": len(all_extra[seed]),
                "total_cost_cny": metas[seed]["total_cost_cny"],
                "missing_letter_records": metas[seed]["missing_letter_records"],
                "api_model_returned": metas[seed]["api_model_returned"],
                "api_fingerprint": metas[seed]["api_fingerprint"],
            }
            for seed in SEEDS
        },
        "request_parameters": {
            "max_tokens": 1, "temperature": 1.0, "top_p": 1.0,
            "thinking": {"type": "disabled"}, "logprobs": True,
            "top_logprobs": 20, "stream": False,
        },
        "system_prompt": sel.SYSTEM_PROMPT,
        "note": "Only missing candidate-order conditions were called; no candidate, task, test, or label was changed.",
    }
    (outdir / "summary_extra.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
