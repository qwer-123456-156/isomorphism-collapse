# -*- coding: utf-8 -*-
"""Generate two DeepSeek candidate implementations per repaired task.

The generation prompt contains the original task specification plus the frozen
explicit contract. It never contains tests, labels, source-model metadata, or
the later candidate-pool selection rule.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


HERE = Path(__file__).resolve().parent
FRESH = HERE.parent / "collu_fresh_holdout_20261230"
sys.path.insert(0, str(FRESH))
import run_selector_holdout as sel  # noqa: E402


SYSTEM_PROMPT = (
    "You are an expert Python programmer. Implement exactly the requested function. "
    "Return only a single complete Python code block containing the function definition "
    "and any needed imports. Do not include tests, example usage, or explanations."
)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_user_prompt(original_spec: str, contract: dict) -> str:
    lines = [
        "Specification:",
        original_spec.strip(),
        "",
        "Contract:",
        f"- Function signature: {contract['function']}",
        f"- Return value: {contract['returns']}",
    ]
    clarification = (contract.get("clarification") or "").strip()
    if clarification:
        lines.append(f"- Clarification: {clarification}")
    lines += [
        "",
        "Write the complete Python implementation of the function. "
        "Return only Python code; do not return tests or an explanation.",
    ]
    return "\n".join(lines)


def extract_code(text: str) -> str:
    blocks = re.findall(r"```(?:python)?\s*(.*?)```", text, flags=re.DOTALL)
    if blocks:
        return max(blocks, key=len).strip()
    return text.strip()


def validate_code(code: str, fn_name: str):
    try:
        tree = ast.parse(code)
    except Exception as exc:
        return False, f"parse_error: {type(exc).__name__}: {str(exc)[:300]}"
    if not any(
        isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == fn_name
        for n in tree.body
    ):
        return False, f"function_not_defined_at_module_level: {fn_name}"
    try:
        compile(code, f"<generated:{fn_name}>", "exec")
    except Exception as exc:
        return False, f"compile_error: {type(exc).__name__}: {str(exc)[:300]}"
    return True, None


def generate_one(messages: list[dict], model: str, headers: dict, max_tokens: int,
                 request_timeout: float, max_retries: int) -> dict:
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.8,
        "top_p": 0.95,
        "thinking": {"type": "disabled"},
        "stream": False,
    }
    url = sel.API_BASE_DEFAULT.rstrip("/") + sel.API_CHAT_PATH
    last = None
    started = None
    elapsed = None
    payload = None
    attempts = 0
    for attempt in range(1, max_retries + 1):
        attempts = attempt
        started = datetime.now(sel.BJ)
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(
                url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                headers=headers, method="POST",
            )
            with urllib.request.urlopen(req, timeout=request_timeout) as r:
                raw = r.read()
                status = r.status
            elapsed = time.perf_counter() - t0
            if status != 200:
                raise RuntimeError(f"unexpected HTTP status {status}")
            payload = json.loads(raw.decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {sel._http_error_message(e.read())}"
            retryable = e.code in (408, 409, 429, 500, 502, 503, 504)
            if not retryable or attempt == max_retries:
                raise RuntimeError(last) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = f"{type(e).__name__}: {str(e)[:300]}"
            if attempt == max_retries:
                raise RuntimeError(last) from None
        sleep_for = min(30.0, (2 ** (attempt - 1)) + random.uniform(0.0, 1.0))
        print(f"retry {attempt}/{max_retries} after {last}; sleep {sleep_for:.1f}s", flush=True)
        time.sleep(sleep_for)
    if payload is None or started is None or elapsed is None:
        raise RuntimeError(f"generation failed: {last}")
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError("no choices in generation response")
    ch = choices[0]
    message = ch.get("message") or {}
    usage = payload.get("usage") or {}
    cost = sel.compute_call_cost(model, usage, started)
    return {
        "content": message.get("content") or "",
        "reasoning_content": message.get("reasoning_content") or "",
        "finish_reason": ch.get("finish_reason"),
        "api": {
            "url": url,
            "model_requested": model,
            "model_returned": payload.get("model"),
            "response_id": payload.get("id"),
            "system_fingerprint": payload.get("system_fingerprint"),
            "request_parameters": {k: v for k, v in body.items() if k != "messages"},
            "attempts": attempts,
            "started_at": started.isoformat(timespec="seconds"),
            "usage": usage,
            "forward_seconds": elapsed,
            **cost,
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=["deepseek-v4-pro", "deepseek-flash"])
    ap.add_argument("--samples-per-task", type=int, default=2)
    ap.add_argument("--max-tokens", type=int, default=900)
    ap.add_argument("--request-timeout", type=float, default=120.0)
    ap.add_argument("--max-retries", type=int, default=5)
    ap.add_argument("--budget-cny", type=float, default=2.0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    tasks_by_key = {t["task_key"]: t for t in data["tasks"]}
    contracts = load_json(HERE / "contract_specs.json")["tasks"]
    if len(contracts) != 35:
        raise SystemExit(f"expected 35 contracts, got {len(contracts)}")
    if "mbpp/743" in contracts:
        raise SystemExit("mbpp/743 must remain excluded")

    if args.dry_run:
        first = next(iter(contracts))
        user = make_user_prompt(tasks_by_key[first]["spec"], contracts[first])
        print(json.dumps({
            "contracts": len(contracts),
            "model": args.model,
            "samples_per_task": args.samples_per_task,
            "planned_generation_calls": len(contracts) * args.samples_per_task,
            "first_task": first,
            "first_prompt_chars": len(user),
            "system_prompt": SYSTEM_PROMPT,
            "first_prompt_preview": user[:1200],
        }, ensure_ascii=False, indent=2))
        return

    outdir = HERE / "results" / "generation" / args.model
    outdir.mkdir(parents=True, exist_ok=True)
    records = []
    if args.resume and (outdir / "generation_records.json").exists():
        records = load_json(outdir / "generation_records.json")
        print(f"resumed {len(records)} existing generation records", flush=True)
    done = {(r["task_key"], r["sample_index"]) for r in records}

    token = sel.read_dsh_account_token(
        Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"
    )
    headers = sel.auth_headers("account", token)
    budget = sel.ApiBudget(args.budget_cny)
    budget.add(sum(float(r["api_call"]["cost_cny"]) for r in records))

    for task_key, contract in contracts.items():
        task = tasks_by_key[task_key]
        user_prompt = make_user_prompt(task["spec"], contract)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        for sample_index in range(args.samples_per_task):
            if (task_key, sample_index) in done:
                continue
            budget.check()
            gen = generate_one(
                messages, args.model, headers, args.max_tokens,
                args.request_timeout, args.max_retries,
            )
            budget.add(gen["api"]["cost_cny"])
            code = extract_code(gen["content"])
            valid, error = validate_code(code, task["fn_name"])
            record = {
                "task_key": task_key,
                "task_index": task["task_index"],
                "fn_name": task["fn_name"],
                "generator_model": args.model,
                "sample_index": sample_index,
                "prompt_sha256": sha256_text(json.dumps(messages, ensure_ascii=False, sort_keys=True)),
                "system_prompt": SYSTEM_PROMPT,
                "user_prompt": user_prompt,
                "raw_content": gen["content"],
                "reasoning_content": gen["reasoning_content"],
                "extracted_code": code,
                "code_sha256": sha256_text(code),
                "valid": valid,
                "validation_error": error,
                "finish_reason": gen["finish_reason"],
                "api_call": gen["api"],
            }
            records.append(record)
            print(
                f"{task_key} sample {sample_index} valid={valid} "
                f"cost={gen['api']['cost_cny']:.6f} total={budget.spent_cny:.4f}",
                flush=True,
            )
        (outdir / "generation_records.json").write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    summary = {
        "experiment": "collu_contract_pilot_20261230",
        "model": args.model,
        "n_tasks": len(contracts),
        "samples_per_task": args.samples_per_task,
        "n_records": len(records),
        "n_valid": sum(1 for r in records if r["valid"]),
        "total_cost_cny": sum(float(r["api_call"]["cost_cny"]) for r in records),
        "budget_cap_cny": args.budget_cny,
        "api_model_returned": dict(sorted(__import__("collections").Counter(
            r["api_call"].get("model_returned") for r in records
        ).items())),
        "api_fingerprint": dict(sorted(__import__("collections").Counter(
            r["api_call"].get("system_fingerprint") for r in records
        ).items())),
    }
    (outdir / "summary_generation.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
