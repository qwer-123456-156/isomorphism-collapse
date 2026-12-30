# -*- coding: utf-8 -*-
"""Hosted-API selector run on the 2026-12-30 fresh holdout.

The prompt is deliberately neutral: candidates may contain zero, one, or more
than one solution that satisfies the specification. It does not claim that
exactly one candidate is correct and does not contain test code or labels.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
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
DATA = HERE / "data" / "collu_fresh_holdout_120.json"
EXPECTED_DATA_SHA256 = "22f8a38b63a39f0569c0c91f52ea0d41957faeefbe1c1b29e365616ac603aebf"
LETTERS = list("ABC")
API_BASE_DEFAULT = "https://api.deepseek.com"
API_CHAT_PATH = "/chat/completions"
PRICE_AS_OF = "2026-12-29"
PRICE_SOURCE = "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/"
BJ = ZoneInfo("Asia/Shanghai")
SEEDS = [20261230, 20261231, 20270101]

SYSTEM_PROMPT = (
    "You are a meticulous Python code reviewer. Choose the candidate implementation "
    "that best satisfies the specification, including normal edge cases. More than one "
    "candidate may satisfy the specification, or none may. Do not choose by position, "
    "length, or style alone. Reply with exactly one uppercase option letter and nothing else."
)

PRICE_TABLE = {
    "deepseek-flash": {
        "offpeak": {"cache_hit": 0.02, "cache_miss": 1.0, "output": 4.0},
        "peak": {"cache_hit": 0.04, "cache_miss": 2.0, "output": 8.0},
    },
    "deepseek-v4-pro": {
        "offpeak": {"cache_hit": 0.15, "cache_miss": 4.5, "output": 13.5},
        "peak": {"cache_hit": 0.30, "cache_miss": 9.0, "output": 27.0},
    },
}


def read_dsh_account_token(path: Path) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == "deepseek-account-platform/default:")
    except StopIteration as exc:
        raise RuntimeError(f"DSH account record not found in {path}") from exc
    for ln in lines[start + 1:]:
        if ln.strip() and (len(ln) - len(ln.lstrip(" "))) <= 2:
            break
        m = re.match(r"^\s+token:\s*(.+?)\s*$", ln)
        if m:
            token = m.group(1).strip().strip("\"'")
            if token:
                return token
    raise RuntimeError(f"token field not found under deepseek-account-platform/default in {path}")


def auth_headers(auth_mode: str, token: str) -> dict:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "DSH-collu-fresh-holdout/1.0",
    }
    if auth_mode == "account":
        headers["x-dsh-auth-token"] = token
    else:
        headers["Authorization"] = "Bearer " + token
    return headers


def is_peak_beijing(dt: datetime) -> bool:
    d = dt.astimezone(BJ)
    return d.weekday() < 5 and ((9 <= d.hour < 12) or (14 <= d.hour < 18))


def compute_call_cost(model: str, usage: dict, at: datetime) -> dict:
    peak = is_peak_beijing(at)
    bucket = "peak" if peak else "offpeak"
    prices = PRICE_TABLE[model][bucket]
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    hit = int(usage.get("prompt_cache_hit_tokens") or 0)
    miss_raw = usage.get("prompt_cache_miss_tokens")
    miss = int(miss_raw) if miss_raw is not None else max(0, prompt - hit)
    cost = (hit * prices["cache_hit"] + miss * prices["cache_miss"] + completion * prices["output"]) / 1_000_000.0
    return {
        "peak": peak, "price_bucket": bucket, "prices": dict(prices),
        "cache_hit_tokens": hit, "cache_miss_tokens": miss,
        "prompt_tokens": prompt, "completion_tokens": completion,
        "cost_cny": cost, "price_as_of": PRICE_AS_OF, "price_source": PRICE_SOURCE,
    }


class BudgetExceeded(RuntimeError):
    pass


class ApiBudget:
    def __init__(self, cap_cny: float):
        self.cap_cny = float(cap_cny)
        self.spent_cny = 0.0

    def check(self) -> None:
        if self.spent_cny >= self.cap_cny:
            raise BudgetExceeded(f"estimated API cost {self.spent_cny:.6f} CNY reached cap {self.cap_cny:.2f} CNY")

    def add(self, amount: float) -> None:
        self.spent_cny += float(amount)


def _http_error_message(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    try:
        payload = json.loads(text)
        err = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(err, dict):
            return f"{err.get('type', '')}: {str(err.get('message', ''))[:500]}".strip(": ")
    except Exception:
        pass
    return text[:500].replace("\n", " ")


def api_score(messages: list[dict], model: str, headers: dict, api_base: str,
              request_timeout: float, max_retries: int, letters: list[str]) -> dict:
    url = api_base.rstrip("/") + API_CHAT_PATH
    body = {
        "model": model, "messages": messages,
        "max_tokens": 1, "temperature": 1.0, "top_p": 1.0,
        "thinking": {"type": "disabled"}, "logprobs": True, "top_logprobs": 20, "stream": False,
    }
    attempts = 0
    last = None
    payload = None
    started = None
    elapsed = None
    for attempt in range(1, max_retries + 1):
        attempts = attempt
        started = datetime.now(BJ)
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
            code = e.code
            raw = e.read()
            last = f"HTTP {code}: {_http_error_message(raw)}"
            retryable = code in (408, 409, 429, 500, 502, 503, 504)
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
        raise RuntimeError(f"API call failed after {attempts} attempts: {last}")
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError("API returned no choices")
    choice = choices[0]
    logprobs_obj = choice.get("logprobs") or {}
    content = logprobs_obj.get("content") or []
    if not content:
        raise RuntimeError("API returned no first-position logprobs")
    first = content[0]
    tops = first.get("top_logprobs") or []
    groups = {L: [] for L in letters}
    for item in tops:
        name = str(item.get("token") or "").strip()
        if name in groups:
            groups[name].append({
                "token": item.get("token"), "logprob": float(item.get("logprob")),
                "bytes": item.get("bytes"),
            })
    weights = {L: sum(math.exp(v["logprob"]) for v in groups[L]) for L in letters}
    total = sum(weights.values())
    if total <= 0:
        raise RuntimeError("no candidate letter token was present in first-position top_logprobs")
    probs = [weights[L] / total for L in letters]
    missing = [L for L in letters if not groups[L]]
    usage = payload.get("usage") or {}
    cost = compute_call_cost(model, usage, started)
    top_any = max(tops, key=lambda x: float(x.get("logprob", float("-inf")))) if tops else None
    return {
        "probs": probs,
        "letters": list(letters),
        "input_tokens": int(usage.get("prompt_tokens") or 0),
        "forward_seconds": float(elapsed),
        "top_token_any": (
            {"token": top_any.get("token"), "logprob": float(top_any.get("logprob"))}
            if top_any else None
        ),
        "missing_letters": missing,
        "letter_evidence": groups,
        "first_position_top_logprobs": tops,
        "generated_token": first.get("token"),
        "generated_logprob": first.get("logprob"),
        "finish_reason": choice.get("finish_reason"),
        "message_content": (choice.get("message") or {}).get("content"),
        "api": {
            "url": url,
            "model_requested": model,
            "model_returned": payload.get("model"),
            "response_id": payload.get("id"),
            "system_fingerprint": payload.get("system_fingerprint"),
            "response_created": payload.get("created"),
            "request_parameters": {k: v for k, v in body.items() if k != "messages"},
            "attempts": attempts,
            "started_at": started.isoformat(timespec="seconds"),
            "usage": usage,
            **cost,
        },
    }


def build_prompt(task: dict, order: list[int]) -> tuple[list[dict], str]:
    letters = LETTERS[:len(order)]
    lines = [
        "Specification:",
        task["spec"].strip(),
        "",
        f"Required function: {task['fn_name']}",
        "All candidates below compile and define that function. More than one candidate may satisfy the specification, or none may.",
        "The order of options is arbitrary.",
        "",
    ]
    for pos, original_index in enumerate(order):
        letter = letters[pos]
        lines.append(f"===== Candidate {letter} =====")
        lines.append(task["options"][original_index]["code"].rstrip())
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
    prompt_text = messages[1]["content"]
    return messages, prompt_text


def run_one_seed(seed: int, tasks: list[dict], model: str, headers: dict, api_base: str,
                 request_timeout: float, max_retries: int, budget: ApiBudget,
                 diagnostics: bool = False) -> tuple[list[dict], dict]:
    records = []
    run_t0 = time.time()
    pipelines = None
    for pos, task in enumerate(tasks):
        ti = task["task_index"]
        n = len(task["options"])
        if n not in (2, 3):
            raise RuntimeError(f"unexpected candidate count {n} for {task['task_key']}")
        order = list(range(n))
        random.Random(seed + 100000 + ti).shuffle(order)
        messages, prompt_text = build_prompt(task, order)
        prompt_sha = hashlib.sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        budget.check()
        s = api_score(messages, model, headers, api_base, request_timeout, max_retries, LETTERS[:n])
        budget.add(s["api"]["cost_cny"])
        if diagnostics and pos == 0:
            pipelines = {
                "task_key": task["task_key"],
                "order": order,
                "prompt_sha256": prompt_sha,
                "first_input_tokens": s["input_tokens"],
                "first_letter_evidence": s["letter_evidence"],
                "first_position_top_logprobs": s["first_position_top_logprobs"],
                "first_scored_probs_by_presentation": s["probs"],
                "first_generated_token": s["generated_token"],
                "first_finish_reason": s["finish_reason"],
                "first_api_meta": s["api"],
            }
        p_pres = s["probs"]
        p_by_candidate = [0.0] * n
        for presentation_pos, original_index in enumerate(order):
            p_by_candidate[original_index] = p_pres[presentation_pos]
        top1_pos = max(range(n), key=lambda i: p_pres[i])
        top1 = order[top1_pos]
        p_top1 = float(p_pres[top1_pos])
        rec = {
            "run_seed": seed,
            "task_index": ti,
            "task_key": task["task_key"],
            "dataset": task["dataset"],
            "task_id": task["task_id"],
            "n_options": n,
            "option_order": order,
            "p_by_candidate": p_by_candidate,
            "p_presentation": p_pres,
            "top1_presentation_position": top1_pos,
            "top1_candidate": top1,
            "p_top1": p_top1,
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
        records.append(rec)
        if (pos + 1) % 10 == 0 or (pos + 1) == len(tasks):
            print(f"seed {seed}: {pos+1}/{len(tasks)} tasks; elapsed {time.time()-run_t0:.1f}s; cost {budget.spent_cny:.6f} CNY", flush=True)
    apis = [r["api_call"] for r in records]
    meta = {
        "run_seed": seed,
        "run_seconds": time.time() - run_t0,
        "n_tasks": len(records),
        "model_requested": model,
        "total_input_tokens": sum(r["input_tokens"] for r in records),
        "mean_input_tokens": sum(r["input_tokens"] for r in records) / len(records) if records else 0,
        "total_forward_seconds": sum(r["forward_seconds"] for r in records),
        "total_completion_tokens": sum(int(a["usage"].get("completion_tokens") or 0) for a in apis),
        "total_cost_cny": sum(float(a["cost_cny"]) for a in apis),
        "max_api_retries_observed": max((int(a.get("attempts") or 0) for a in apis), default=0),
        "missing_letter_records": sum(1 for r in records if r.get("missing_letters")),
        "generated_letter_counts": dict(sorted(__import__("collections").Counter(r.get("generated_token") for r in records).items())),
        "finish_reason_counts": dict(sorted(__import__("collections").Counter(r.get("finish_reason") for r in records).items())),
        "pipelines": pipelines,
    }
    return records, meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--model", required=True, choices=["deepseek-v4-pro", "deepseek-flash"])
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--seeds", default=",".join(str(s) for s in SEEDS))
    ap.add_argument("--limit-tasks", type=int, default=0)
    ap.add_argument("--request-timeout", type=float, default=120.0)
    ap.add_argument("--max-retries", type=int, default=5)
    ap.add_argument("--auth-mode", choices=["account", "api-key"], default="account")
    ap.add_argument("--token-file", default=str(Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"))
    ap.add_argument("--api-key-env", default="DEEPSEEK_API_KEY")
    ap.add_argument("--api-base", default=API_BASE_DEFAULT)
    ap.add_argument("--budget-cny", type=float, default=5.0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data_path = Path(args.data)
    data_sha = hashlib.sha256(data_path.read_bytes()).hexdigest()
    if data_sha != EXPECTED_DATA_SHA256:
        raise SystemExit(f"data SHA mismatch: {data_sha} != {EXPECTED_DATA_SHA256}; refusing to run a different task set")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    if args.limit_tasks:
        tasks = tasks[:args.limit_tasks]
    if args.dry_run:
        print(json.dumps({
            "n_tasks": len(tasks),
            "candidate_counts": dict(__import__("collections").Counter(len(t["options"]) for t in tasks)),
            "first_task": tasks[0]["task_key"],
            "first_n_options": len(tasks[0]["options"]),
        }, ensure_ascii=False, indent=2))
        for t in tasks[:2]:
            order = list(range(len(t["options"])))
            messages, _ = build_prompt(t, order)
            print(t["task_key"], "n", len(order), "prompt_chars", len(messages[1]["content"]), "system_chars", len(SYSTEM_PROMPT))
        return

    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    outdir = Path(args.out_dir) if args.out_dir else HERE / "results" / args.model
    outdir.mkdir(parents=True, exist_ok=True)
    if args.auth_mode == "account":
        token = read_dsh_account_token(Path(args.token_file))
    else:
        token = os.environ.get(args.api_key_env, "")
        if not token:
            raise SystemExit(f"missing environment variable {args.api_key_env}")
    headers = auth_headers(args.auth_mode, token)
    request_parameters = {
        "max_tokens": 1, "temperature": 1.0, "top_p": 1.0, "thinking": {"type": "disabled"},
        "logprobs": True, "top_logprobs": 20, "stream": False,
    }
    budget = ApiBudget(args.budget_cny)
    per_run, run_metas = {}, {}
    diagnostics = None
    for seed in seeds:
        rec_path = outdir / f"run_records_{seed}.json"
        meta_path = outdir / f"run_meta_{seed}.json"
        if args.resume and rec_path.exists() and meta_path.exists():
            per_run[seed] = json.loads(rec_path.read_text(encoding="utf-8"))
            run_metas[seed] = json.loads(meta_path.read_text(encoding="utf-8"))
            budget.add(float(run_metas[seed].get("total_cost_cny", 0.0)))
            print("resumed seed", seed, flush=True)
            continue
        recs, run_meta = run_one_seed(seed, tasks, args.model, headers, args.api_base,
                                      args.request_timeout, args.max_retries, budget, diagnostics=(seed == seeds[0]))
        per_run[seed], run_metas[seed] = recs, run_meta
        rec_path.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
        meta_path.write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        if seed == seeds[0]:
            diagnostics = {
                "experiment": "collu_fresh_holdout_20261230",
                "model_requested": args.model,
                "api_base": args.api_base,
                "endpoint": args.api_base.rstrip("/") + API_CHAT_PATH,
                "auth_mode": args.auth_mode,
                "request_parameters": request_parameters,
                "system_prompt": SYSTEM_PROMPT,
                "price_as_of": PRICE_AS_OF,
                "price_source": PRICE_SOURCE,
                "price_table_cny_per_million": PRICE_TABLE,
                "data_sha256": data_sha,
                "pipeline_probe": run_meta.get("pipelines"),
            }
            (outdir / "model_diagnostics.json").write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"seed {seed} done: model={args.model} cost_so_far={budget.spent_cny:.6f} CNY", flush=True)
    all_records = [r for seed in seeds for r in per_run[seed]]
    (outdir / "records_all.json").write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")
    aggregate = {
        "experiment": "collu_fresh_holdout_20261230",
        "model_requested": args.model,
        "data": str(Path(args.data)),
        "data_sha256": data_sha,
        "seeds": seeds,
        "n_tasks": len(tasks),
        "n_records": len(all_records),
        "total_cost_cny": sum(float(m.get("total_cost_cny", 0.0)) for m in run_metas.values()),
        "mean_input_tokens": sum(r["input_tokens"] for r in all_records) / len(all_records) if all_records else None,
        "sum_forward_seconds": sum(r["forward_seconds"] for r in all_records),
        "request_parameters": request_parameters,
        "system_prompt": SYSTEM_PROMPT,
        "note": "This run only calls the selector. Visible/hidden tests are executed by run_tests_holdout.py after the selector calls; selector prompts contain no tests or labels.",
    }
    (outdir / "summary_run.json").write_text(json.dumps(aggregate, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(aggregate, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
