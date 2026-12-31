# -*- coding: utf-8 -*-
"""Order-balanced DeepSeek selector calls on frozen ClassEval candidate pools."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path

from api_helpers import deepseek_select
from classeval_common import HERE, sha256_text

PLAN = json.loads((HERE / "model_plan.json").read_text(encoding="utf-8"))
POOLS_PATH = HERE / "results" / "candidate_pools.json"
PROMPTS_PATH = HERE / "data" / "classeval_prompts.json"
LETTERS = list("ABC")

SYSTEM_PROMPT = (
    "You are a meticulous Python code reviewer. Choose the candidate implementation "
    "that best satisfies the specification, including normal edge cases. More than one "
    "candidate may satisfy the specification, or none may. Do not choose by position, "
    "length, or style alone. Reply with exactly one uppercase option letter and nothing else."
)


def build_prompt(task: dict, options: list[dict], order: list[int]) -> tuple[list[dict], str]:
    letters = LETTERS[:len(order)]
    lines = [
        "Specification:",
        task["spec"].strip(),
        "",
        f"Required class: {task['class_name']}",
        "All candidates below compile and define that class. More than one candidate may satisfy the specification, or none may.",
        "The order of options is arbitrary.",
        "",
    ]
    for pos, original_index in enumerate(order):
        letter = letters[pos]
        lines.append(f"===== Candidate {letter} =====")
        lines.append(options[original_index]["code"].rstrip())
        lines.append(f"===== End Candidate {letter} =====")
        lines.append("")
    lines.append(
        "Which candidate is the best answer? Reply with exactly one uppercase letter among "
        + "/".join(letters) + " and nothing else."
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]
    return messages, messages[1]["content"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit-tasks", type=int, default=0)
    args = ap.parse_args()
    selector = next((s for s in PLAN["selectors"] if s["model"] == args.model), None)
    if selector is None:
        raise SystemExit(f"selector not in frozen model plan: {args.model}")

    pools_data = json.loads(POOLS_PATH.read_text(encoding="utf-8"))
    pools = pools_data["pools"]
    if args.limit_tasks:
        pools = pools[: args.limit_tasks]
    prompt_tasks = {
        t["task_id"]: t for t in json.loads(PROMPTS_PATH.read_text(encoding="utf-8"))["tasks"]
    }
    seeds = [int(x) for x in PLAN["run_seeds"]]
    planned = sum(len(p["options"]) * len(seeds) for p in pools)
    if args.dry_run:
        first = pools[0]
        task = prompt_tasks[first["task_id"]]
        messages, _ = build_prompt(task, first["options"], list(range(first["n_options"])))
        print(json.dumps({
            "model": args.model,
            "n_pool_tasks": len(pools),
            "seeds": seeds,
            "planned_calls": planned,
            "budget_cap_cny": selector["budget_cap_cny"],
            "first_prompt_chars": len(messages[1]["content"]),
            "candidate_counts": dict(sorted({str(k): sum(p["n_options"] == k for p in pools)
                                              for k in {p["n_options"] for p in pools}}.items())),
        }, ensure_ascii=False, indent=2))
        return

    outdir = HERE / "results" / "selection" / args.model
    outdir.mkdir(parents=True, exist_ok=True)
    budget_cap = float(selector["budget_cap_cny"])
    all_records = []
    spent = 0.0
    for seed in seeds:
        rec_path = outdir / f"records_{seed}.json"
        existing = json.loads(rec_path.read_text(encoding="utf-8")) if rec_path.exists() else []
        spent += sum(float((r.get("api") or {}).get("cost_cny") or 0.0) for r in existing)
        # Any recorded call (including a recorded invalid/API error) is not retried
        # at resume time; transport retries happen only inside one request.
        done = {(r["task_id"], r["order_rotation"]) for r in existing}
        records = list(existing)
        for pool in pools:
            task = prompt_tasks[pool["task_id"]]
            n = pool["n_options"]
            base = list(range(n))
            random.Random(seed + 100000 + pool["task_index"]).shuffle(base)
            for rotation in range(n):
                if (pool["task_id"], rotation) in done:
                    continue
                if spent >= budget_cap:
                    raise SystemExit(
                        f"budget cap reached for {args.model}: {spent:.6f} >= {budget_cap}"
                    )
                order = base[rotation:] + base[:rotation]
                letters = LETTERS[:n]
                messages, prompt_text = build_prompt(task, pool["options"], order)
                prompt_sha = hashlib.sha256(
                    json.dumps(messages, ensure_ascii=False, sort_keys=True).encode("utf-8")
                ).hexdigest()
                base_rec = {
                    "status": "ok",
                    "experiment": "classeval_fresh_holdout_20261230",
                    "selector_model": args.model,
                    "run_seed": seed,
                    "task_id": pool["task_id"],
                    "task_index": pool["task_index"],
                    "class_name": pool["class_name"],
                    "n_options": n,
                    "base_order": base,
                    "order_rotation": rotation,
                    "option_order": order,
                    "generator_models_by_candidate": [o["generator_model"] for o in pool["options"]],
                    "option_code_sha256": [o["code_sha256"] for o in pool["options"]],
                    "prompt_sha256": prompt_sha,
                    "prompt_text": prompt_text,
                }
                try:
                    s = deepseek_select(
                        args.model,
                        messages,
                        letters,
                        request_timeout=120.0,
                        max_retries=int(PLAN["max_transport_retries"]),
                    )
                except Exception as exc:
                    base_rec.update({
                        "status": "api_error",
                        "error": f"{type(exc).__name__}: {str(exc)[:1000]}",
                        "valid": False,
                    })
                    records.append(base_rec)
                    rec_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"ERROR {args.model} seed={seed} {pool['task_id']} rot={rotation}: {base_rec['error'][:300]}", flush=True)
                    raise
                cost = float(s["api"].get("cost_cny") or 0.0)
                spent += cost
                p_pres = s["probs"]
                missing = s.get("missing_letters") or []
                valid = not missing and len(p_pres) == n
                p_by_candidate = [0.0] * n
                for presentation_pos, original_index in enumerate(order):
                    p_by_candidate[original_index] = p_pres[presentation_pos]
                if valid:
                    top1_pos = max(range(n), key=lambda i: p_pres[i])
                    top1 = order[top1_pos]
                else:
                    top1_pos = None
                    top1 = None
                base_rec.update({
                    "valid": valid,
                    "invalid_reason": None if valid else f"missing_letter_probabilities:{missing}",
                    "p_presentation": p_pres,
                    "p_by_candidate": p_by_candidate,
                    "top1_presentation_position": top1_pos,
                    "top1_candidate": top1,
                    "p_top1": float(p_pres[top1_pos]) if valid else None,
                    "generated_token": s.get("generated_token"),
                    "finish_reason": s.get("finish_reason"),
                    "missing_letters": missing,
                    "letter_evidence": s.get("letter_evidence"),
                    "first_position_top_logprobs": s.get("first_position_top_logprobs"),
                    "api": s["api"],
                })
                records.append(base_rec)
                rec_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
                print(
                    f"{args.model} seed={seed} {pool['task_id']} rot={rotation} "
                    f"valid={valid} top1={top1} cost_so_far={spent:.4f}",
                    flush=True,
                )
        all_records.extend(records)
        print(f"seed {seed} complete: {len(records)} records; cost_so_far={spent:.6f}", flush=True)

    # Re-read all seeds so a resumed run has complete combined records.
    combined = []
    for seed in seeds:
        p = outdir / f"records_{seed}.json"
        if p.exists():
            combined.extend(json.loads(p.read_text(encoding="utf-8")))
    (outdir / "records_all.json").write_text(
        json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary = {
        "experiment": "classeval_fresh_holdout_20261230",
        "selector_model": args.model,
        "selector_role": selector["role"],
        "n_pool_tasks": len(pools),
        "seeds": seeds,
        "planned_calls": planned,
        "n_records": len(combined),
        "n_valid": sum(bool(r.get("valid")) for r in combined),
        "n_api_errors": sum(r.get("status") == "api_error" for r in combined),
        "n_missing_letter_records": sum(bool(r.get("missing_letters")) for r in combined),
        "total_cost_cny": sum(float((r.get("api") or {}).get("cost_cny") or 0.0) for r in combined),
        "budget_cap_cny": budget_cap,
        "order_balance": "all cyclic rotations per task/seed/model",
        "note": "No candidate tests were executed or consulted in this stage.",
    }
    (outdir / "summary_selection.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
