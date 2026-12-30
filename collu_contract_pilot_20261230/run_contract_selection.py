# -*- coding: utf-8 -*-
"""Run order-balanced selector calls on contract-pilot candidate pools."""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path


HERE = Path(__file__).resolve().parent
FRESH = HERE.parent / "collu_fresh_holdout_20261230"
sys.path.insert(0, str(FRESH))
import run_selector_holdout as sel  # noqa: E402

MODELS = ["deepseek-v4-pro", "deepseek-flash"]
SEEDS = sel.SEEDS


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def pilot_spec(original_spec: str, contract: dict) -> str:
    lines = [
        original_spec.strip(),
        "",
        "Contract:",
        f"- Function signature: {contract['function']}",
        f"- Return value: {contract['returns']}",
    ]
    clarification = (contract.get("clarification") or "").strip()
    if clarification:
        lines.append(f"- Clarification: {clarification}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=MODELS)
    ap.add_argument("--budget-cny", type=float, default=1.0)
    ap.add_argument("--request-timeout", type=float, default=120.0)
    ap.add_argument("--max-retries", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    tasks = {t["task_key"]: t for t in data["tasks"]}
    contracts = load_json(HERE / "contract_specs.json")["tasks"]
    pools = load_json(HERE / "results" / "candidate_pools.json")["pools"]
    total_conditions = sum(p["n_options"] * len(SEEDS) for p in pools)
    if args.dry_run:
        print(json.dumps({
            "model": args.model,
            "pool_tasks": len(pools),
            "planned_calls": total_conditions,
            "pool_sizes": {
                str(k): sum(p["n_options"] == k for p in pools)
                for k in sorted({p["n_options"] for p in pools})
            },
        }, ensure_ascii=False, indent=2))
        return

    outdir = HERE / "results" / "selection" / args.model
    outdir.mkdir(parents=True, exist_ok=True)
    token = sel.read_dsh_account_token(
        Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"
    )
    headers = sel.auth_headers("account", token)
    budget = sel.ApiBudget(args.budget_cny)

    all_records = []
    for seed in SEEDS:
        rec_path = outdir / f"records_{seed}.json"
        existing = []
        if rec_path.exists():
            existing = load_json(rec_path)
            all_records.extend(existing)
            budget.add(sum(float(r["api_call"]["cost_cny"]) for r in existing))
            print(f"loaded {len(existing)} existing records for seed {seed}", flush=True)
        done = {(r["task_key"], r["order_rotation"]) for r in existing}
        new_records = []
        for pool in pools:
            key = pool["task_key"]
            t = tasks[key]
            spec = pilot_spec(t["spec"], contracts[key])
            n = pool["n_options"]
            base = list(range(n))
            random.Random(seed + 100000 + pool["task_index"]).shuffle(base)
            task_view = {
                "spec": spec,
                "fn_name": pool["fn_name"],
                "options": [{"code": o["code"]} for o in pool["options"]],
            }
            for rot in range(n):
                if (key, rot) in done:
                    continue
                order = base[rot:] + base[:rot]
                messages, prompt_text = sel.build_prompt(task_view, order)
                budget.check()
                s = sel.api_score(
                    messages, args.model, headers, sel.API_BASE_DEFAULT,
                    args.request_timeout, args.max_retries, sel.LETTERS[:n],
                )
                budget.add(s["api"]["cost_cny"])
                p_pres = s["probs"]
                p_by_candidate = [0.0] * n
                for presentation_pos, ci in enumerate(order):
                    p_by_candidate[ci] = p_pres[presentation_pos]
                top1_pos = max(range(n), key=lambda i: p_pres[i])
                top1 = order[top1_pos]
                rec = {
                    "experiment": "collu_contract_pilot_20261230",
                    "run_seed": seed,
                    "task_key": key,
                    "task_index": pool["task_index"],
                    "n_options": n,
                    "base_order": base,
                    "order_rotation": rot,
                    "option_order": order,
                    "p_by_candidate": p_by_candidate,
                    "p_presentation": p_pres,
                    "top1_presentation_position": top1_pos,
                    "top1_candidate": top1,
                    "p_top1": float(p_pres[top1_pos]),
                    "generator_sources_by_candidate": pool["source_models_by_candidate"],
                    "top1_generator_sources": pool["source_models_by_candidate"][top1],
                    "prompt_sha256": __import__("hashlib").sha256(
                        json.dumps(messages, ensure_ascii=False, sort_keys=True).encode("utf-8")
                    ).hexdigest(),
                    "prompt_text": prompt_text,
                    "input_tokens": s["input_tokens"],
                    "forward_seconds": s["forward_seconds"],
                    "api_call": s["api"],
                    "missing_letters": s["missing_letters"],
                    "generated_token": s["generated_token"],
                    "finish_reason": s["finish_reason"],
                }
                new_records.append(rec)
                print(
                    f"seed {seed} {key} rot {rot}: top1 {top1} "
                    f"(pos {top1_pos}, p {rec['p_top1']:.4f}) cost {budget.spent_cny:.4f}",
                    flush=True,
                )
        combined = existing + new_records
        combined.sort(key=lambda r: (r["task_key"], r["order_rotation"]))
        rec_path.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
        all_records = []
        for prior_seed in SEEDS:
            prior_path = outdir / f"records_{prior_seed}.json"
            if prior_path.exists():
                all_records.extend(load_json(prior_path))
        summary = {
            "experiment": "collu_contract_pilot_20261230",
            "model": args.model,
            "n_seeds": len(SEEDS),
            "n_pool_tasks": len(pools),
            "n_records": len(all_records),
            "total_cost_cny": sum(float(r["api_call"]["cost_cny"]) for r in all_records),
            "budget_cap_cny": args.budget_cny,
            "missing_letter_records": sum(1 for r in all_records if r.get("missing_letters")),
            "api_model_returned": dict(sorted(__import__("collections").Counter(
                r["api_call"].get("model_returned") for r in all_records
            ).items())),
            "api_fingerprint": dict(sorted(__import__("collections").Counter(
                r["api_call"].get("system_fingerprint") for r in all_records
            ).items())),
        }
        (outdir / "summary_selection.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"seed {seed} complete; total calls {len(all_records)} cost {budget.spent_cny:.4f}", flush=True)


if __name__ == "__main__":
    main()
