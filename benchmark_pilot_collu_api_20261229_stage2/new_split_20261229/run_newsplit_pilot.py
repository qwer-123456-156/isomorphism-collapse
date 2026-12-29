# -*- coding: utf-8 -*-
"""Hosted-API selector pilot on the independent stage2 new split (160 tasks).

Tasks come from unused Collu-Bench shards 0-3, exclude the old 75 task keys and
are balanced 80 HumanEval + 80 MBPP. Prompts, option-order seeds, SC rule,
visible gate and metric/policy definitions are reused from the frozen 1.5B pilot.
The selector is hosted DeepSeek Chat Completions, scored from first-token A/B/C
logprobs with thinking disabled.
"""
from __future__ import annotations

import argparse
import collections
import csv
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
STAGE = HERE.parent
REPO = STAGE.parent
WORKSPACE = REPO.parent
PREV = REPO / "benchmark_pilot_collu_20261229"
for _p in (PREV, WORKSPACE / ".v3deps"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# Frozen prompt/metric/policy definitions from the 1.5B pilot.
import run_collu_acceptance_pilot as prior  # noqa: E402

SEEDS = list(prior.SEEDS)
EXPECTED_DATA_SHA256 = "39758cdfe8d7624ff4d717d3a6e851feece751a25898f0ab61247e74b23adb4d"
LETTERS = list("ABC")
API_BASE_DEFAULT = "https://api.deepseek.com"
API_CHAT_PATH = "/chat/completions"
PRICE_AS_OF = "2026-12-29"
PRICE_SOURCE = "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/"
PRICE_UNIT = "CNY per million tokens"
BJ = ZoneInfo("Asia/Shanghai")
POLICIES = ["b1", "b2", "b3", "b4", "b5", "i1", "i2", "b2_matched", "b6_random_review"]

# Official list prices, 2026-12-29: CNY per million tokens.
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
    """Read the deepseek-account-platform/default token without logging it."""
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
        "User-Agent": "DSH-collu-api-pilot/1.0",
    }
    if auth_mode == "account":
        headers["x-dsh-auth-token"] = token
    else:
        headers["Authorization"] = "Bearer " + token
    return headers


def is_peak_beijing(dt: datetime) -> bool:
    d = dt.astimezone(BJ)
    # Official weekday rule. This run (2026-12-29, Tuesday) is not a holiday.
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
            msg = str(err.get("message") or "")[:500]
            typ = str(err.get("type") or "")
            return f"{typ}: {msg}".strip(": ")
    except Exception:
        pass
    return text[:500].replace("\n", " ")


def api_score(messages: list[dict], model: str, headers: dict, api_base: str,
              request_timeout: float, max_retries: int) -> dict:
    """One first-token scored Chat Completions call, with retry and cost metadata."""
    url = api_base.rstrip("/") + API_CHAT_PATH
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": 1,
        "temperature": 1.0,
        "top_p": 1.0,
        "thinking": {"type": "disabled"},
        "logprobs": True,
        "top_logprobs": 20,
        "stream": False,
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
                status = r.status
                raw = r.read()
            elapsed = time.perf_counter() - t0
            if status != 200:
                raise RuntimeError(f"unexpected HTTP status {status}")
            payload = json.loads(raw.decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            code = e.code
            raw = e.read()
            msg = _http_error_message(raw)
            last = f"HTTP {code}: {msg}"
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
    groups = {L: [] for L in LETTERS}
    for item in tops:
        name = str(item.get("token") or "").strip()
        if name in groups:
            groups[name].append({
                "token": item.get("token"), "logprob": float(item.get("logprob")),
                "bytes": item.get("bytes"),
            })
    weights = {}
    for L in LETTERS:
        weights[L] = sum(math.exp(v["logprob"]) for v in groups[L])
    total = sum(weights.values())
    if total <= 0:
        raise RuntimeError("no A/B/C letter token was present in first-position top_logprobs")
    missing = [L for L in LETTERS if not groups[L]]
    probs = [weights[L] / total for L in LETTERS]
    usage = payload.get("usage") or {}
    cost = compute_call_cost(model, usage, started)
    top_any = max(tops, key=lambda x: float(x.get("logprob", float("-inf")))) if tops else None
    return {
        "probs": [float(x) for x in probs],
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


def gate(task: dict, candidate_index: int, timeout: float):
    return prior.gate(task, candidate_index, timeout)


def run_one_seed(seed: int, tasks: list[dict], model: str, headers: dict, api_base: str,
                 gate_timeout: float, request_timeout: float, max_retries: int,
                 budget: ApiBudget, diagnostics: bool = False) -> tuple[list[dict], dict]:
    records = []
    run_t0 = time.time()
    pipeline = None
    for pos, task in enumerate(tasks):
        ti = task["task_index"]
        n = len(task["options"])
        order = list(range(n))
        random.Random(seed + 100000 + ti).shuffle(order)
        messages = prior.build_prompt(task, order)
        budget.check()
        s = api_score(messages, model, headers, api_base, request_timeout, max_retries)
        budget.add(s["api"]["cost_cny"])
        if diagnostics and pos == 0:
            pipeline = {
                "task_key": task["task_key"],
                "order": order,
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
        weights = [max(0.0, x) ** (1.0 / prior.SC_TEMPERATURE) for x in p_pres]
        rng_sc = random.Random(seed + 200000 + ti)
        draws = rng_sc.choices(range(n), weights=weights, k=prior.K_SC)
        votes = [0] * n
        for d in draws:
            votes[order[d]] += 1
        max_v = max(votes)
        tied = [i for i, v in enumerate(votes) if v == max_v]
        sc_winner = max(tied, key=lambda i: p_by_candidate[i])
        random_candidate = random.Random(seed + 300000 + ti).randrange(n)
        gate_top1_pass, gate_top1_secs, gate_top1_detail = gate(task, top1, gate_timeout)
        if sc_winner == top1:
            gate_sc_pass, gate_sc_secs, gate_sc_detail = gate_top1_pass, 0.0, dict(gate_top1_detail)
        else:
            gate_sc_pass, gate_sc_secs, gate_sc_detail = gate(task, sc_winner, gate_timeout)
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
            "top1_candidate": top1,
            "top1_presentation_position": order.index(top1),
            "correct_candidate": next(i for i, o in enumerate(task["options"]) if o["is_correct"]),
            "correct_presentation_position": order.index(next(i for i, o in enumerate(task["options"]) if o["is_correct"])),
            "p_top1": p_top1,
            "top1_correct": bool(task["options"][top1]["is_correct"]),
            "sc_votes": votes,
            "sc_winner": sc_winner,
            "sc_support": max_v,
            "sc_tie": len(tied) > 1,
            "sc_winner_correct": bool(task["options"][sc_winner]["is_correct"]),
            "random_candidate": int(random_candidate),
            "random_candidate_correct": bool(task["options"][random_candidate]["is_correct"]),
            "gate_top1_pass": bool(gate_top1_pass),
            "gate_top1_seconds": float(gate_top1_secs),
            "gate_top1_detail": gate_top1_detail,
            "gate_sc_pass": bool(gate_sc_pass),
            "gate_sc_seconds": float(gate_sc_secs),
            "gate_sc_detail": gate_sc_detail,
            "gate_executed_unique_n": 1 if sc_winner == top1 else 2,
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
        rec["policies"] = prior.policies_for_record(rec)
        records.append(rec)
        if (pos + 1) % 10 == 0 or (pos + 1) == len(tasks):
            print(f"seed {seed}: {pos+1}/{len(tasks)} tasks; elapsed {time.time()-run_t0:.1f}s; "
                  f"api cost {budget.spent_cny:.6f} CNY", flush=True)
    apis = [r["api_call"] for r in records]
    meta = {
        "run_seed": seed,
        "run_seconds": time.time() - run_t0,
        "n_tasks": len(records),
        "model_requested": model,
        "total_input_tokens": sum(r["input_tokens"] for r in records),
        "mean_input_tokens": sum(r["input_tokens"] for r in records) / len(records),
        "max_input_tokens": max(r["input_tokens"] for r in records),
        "total_forward_seconds": sum(r["forward_seconds"] for r in records),
        "mean_forward_seconds": sum(r["forward_seconds"] for r in records) / len(records),
        "total_gate_seconds": sum(r["gate_top1_seconds"] + r["gate_sc_seconds"] for r in records),
        "unique_gate_executions": sum(r["gate_executed_unique_n"] for r in records),
        "total_completion_tokens": sum(int(a["usage"].get("completion_tokens") or 0) for a in apis),
        "total_prompt_cache_hit_tokens": sum(int(a.get("cache_hit_tokens") or 0) for a in apis),
        "total_prompt_cache_miss_tokens": sum(int(a.get("cache_miss_tokens") or 0) for a in apis),
        "total_cost_cny": sum(float(a["cost_cny"]) for a in apis),
        "peak_request_count": sum(bool(a["peak"]) for a in apis),
        "offpeak_request_count": sum(not bool(a["peak"]) for a in apis),
        "max_api_retries_observed": max(int(a["attempts"]) for a in apis),
        "pipelines": pipeline,
    }
    return records, meta


def cluster_bootstrap_top1(records: list[dict], n_boot: int = 10000, seed: int = 20261229) -> dict:
    by_task = collections.defaultdict(list)
    for r in records:
        by_task[r["task_index"]].append(1.0 if r["top1_correct"] else 0.0)
    tasks = [ti for ti in sorted(by_task) if by_task[ti]]
    vals = [sum(by_task[ti]) / len(by_task[ti]) for ti in tasks]
    point = sum(vals) / len(vals) if vals else None
    if not vals:
        return {"point": None, "ci_low": None, "ci_high": None, "n_tasks": 0, "n_boot": n_boot, "seed": seed}
    rng = random.Random(seed)
    n = len(vals)
    boots = []
    for _ in range(n_boot):
        total = 0.0
        for _j in range(n):
            total += vals[rng.randrange(n)]
        boots.append(total / n)
    boots.sort()
    lo = boots[int(0.025 * (n_boot - 1))]
    hi = boots[int(0.975 * (n_boot - 1))]
    return {"point": point, "ci_low": lo, "ci_high": hi, "n_tasks": n, "n_boot": n_boot, "seed": seed}


def aggregate_to_dir(records: list[dict], metas: dict[int, dict], tasks: list[dict],
                     data_hash: str, cfg: dict, outdir: Path) -> None:
    """Primary metrics plus API cost/audit artifacts for one model."""
    tasks_by_index = {t["task_index"]: t for t in tasks}
    by_run = {}
    for seed in sorted({r["run_seed"] for r in records}):
        rs = [r for r in records if r["run_seed"] == seed]
        rows = prior.policy_records(rs, metas[seed])
        by_run[str(seed)] = {}
        for policy in POLICIES:
            by_run[str(seed)][policy] = prior.compute_metrics([r for r in rows if r["policy"] == policy], tasks_by_index)
    all_rows = []
    for seed in sorted({r["run_seed"] for r in records}):
        all_rows.extend(prior.policy_records([r for r in records if r["run_seed"] == seed], metas[seed]))
    pooled = {p: prior.compute_metrics([r for r in all_rows if r["policy"] == p], tasks_by_index) for p in POLICIES}
    threshold_rows = []
    for th in [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
        for seed in sorted({r["run_seed"] for r in records}):
            rs = [r for r in records if r["run_seed"] == seed]
            rows = []
            for r in rs:
                rows.append({
                    "run_seed": seed, "task_index": r["task_index"], "task_key": r["task_key"],
                    "dataset": r["dataset"], "task_id": r["task_id"], "policy": "b2",
                    "candidate": r["top1_candidate"], "review": r["p_top1"] < th, "reason": "threshold_sensitivity",
                    "p_top1": r["p_top1"], "top1_candidate": r["top1_candidate"],
                    "sc_winner": r["sc_winner"], "sc_support": r["sc_support"],
                })
            threshold_rows.append({"threshold": th, "run_seed": seed, **prior.compute_metrics(rows, tasks_by_index)})
    support = collections.Counter(r["sc_support"] for r in records)
    tie_count = sum(1 for r in records if r["sc_tie"])
    top1_pos = collections.Counter(r["top1_presentation_position"] for r in records)
    correct_pos = collections.Counter(r["correct_presentation_position"] for r in records)
    acc_by_gold_pos = collections.defaultdict(lambda: [0, 0])
    for r in records:
        acc_by_gold_pos[r["correct_presentation_position"]][1] += 1
        if r["top1_correct"]:
            acc_by_gold_pos[r["correct_presentation_position"]][0] += 1
    gate = cluster_bootstrap_top1(records)
    gate["threshold_point"] = 0.45
    gate["threshold_ci_low"] = 1.0 / 3.0
    gate["passed"] = bool(gate["point"] is not None and gate["point"] >= 0.45 and gate["ci_low"] > 1.0 / 3.0)
    apis = [r["api_call"] for r in records]
    returned_models = collections.Counter(str(a.get("model_returned")) for a in apis)
    finish_reasons = collections.Counter(str(r["finish_reason"]) for r in records)
    missing_counter = collections.Counter(tuple(r["missing_letters"]) for r in records)
    letter_token_variants = collections.defaultdict(collections.Counter)
    for r in records:
        for L, vals in r["letter_evidence"].items():
            for v in vals:
                letter_token_variants[L][str(v.get("token"))] += 1
    summary = {
        "metadata": {
            "experiment": "benchmark_pilot_collu_newsplit_20261229",
            "status": "DONE (exploratory independent new-split pilot; see report for verdict)",
            "data_hash": data_hash,
            "n_tasks": len(tasks),
            "n_options": prior.MAX_OPTIONS,
            "run_seeds": sorted({r["run_seed"] for r in records}),
            "task_runs": len(records),
            "data": cfg["data_path"],
            "model": cfg["model_requested"],
            "models_returned": dict(returned_models),
            "api_base": cfg["api_base"],
            "request_parameters": cfg["request_parameters"],
            "threshold": prior.P_THRESHOLD,
            "sc_k": prior.K_SC,
            "sc_temperature": prior.SC_TEMPERATURE,
            "chance_top1_accuracy": 1.0 / prior.MAX_OPTIONS,
            "price_as_of": PRICE_AS_OF,
            "price_source": PRICE_SOURCE,
            "capability_gate": {"point_estimate_min": 0.45, "cluster_ci_low_min": 1.0 / 3.0,
                                 "resamples": 10000, "seed": 20261229},
        },
        "capability_gate": gate,
        "by_run": by_run,
        "pooled": pooled,
        "threshold_sensitivity": threshold_rows,
        "sc_support_distribution": {str(k): v for k, v in sorted(support.items())},
        "sc_tie_tasks": tie_count,
        "top1_presentation_position_counts": {str(k): v for k, v in sorted(top1_pos.items())},
        "correct_presentation_position_counts": {str(k): v for k, v in sorted(correct_pos.items())},
        "accuracy_by_correct_presentation_position": {
            str(k): {"correct": v[0], "n": v[1], "accuracy": (v[0] / v[1]) if v[1] else None}
            for k, v in sorted(acc_by_gold_pos.items())
        },
        "api_audit": {
            "n_requests": len(apis),
            "model_returned_counts": dict(returned_models),
            "finish_reason_counts": dict(finish_reasons),
            "missing_letters_counts": {str(list(k)): v for k, v in missing_counter.items()},
            "letter_token_variants": {L: dict(c) for L, c in letter_token_variants.items()},
            "total_cost_cny": sum(float(a["cost_cny"]) for a in apis),
            "total_prompt_tokens": sum(int(a["usage"].get("prompt_tokens") or 0) for a in apis),
            "total_completion_tokens": sum(int(a["usage"].get("completion_tokens") or 0) for a in apis),
            "total_cache_hit_tokens": sum(int(a.get("cache_hit_tokens") or 0) for a in apis),
            "total_cache_miss_tokens": sum(int(a.get("cache_miss_tokens") or 0) for a in apis),
            "peak_requests": sum(bool(a["peak"]) for a in apis),
            "offpeak_requests": sum(not bool(a["peak"]) for a in apis),
            "max_retry_attempts": max(int(a["attempts"]) for a in apis),
        },
        "run_metadata": {str(k): v for k, v in metas.items()},
    }
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "summary_metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    with (outdir / "run_metrics.csv").open("w", encoding="utf-8-sig", newline="") as f:
        keys = ["run_seed", "policy"] + list(next(iter(by_run.values()))["b1"].keys())
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for seed, policies in by_run.items():
            for policy, m in policies.items():
                w.writerow({"run_seed": seed, "policy": policy, **m})
    with (outdir / "pooled_metrics.csv").open("w", encoding="utf-8-sig", newline="") as f:
        keys = ["policy"] + list(next(iter(pooled.values())).keys())
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for policy, m in pooled.items():
            w.writerow({"policy": policy, **m})
    with (outdir / "threshold_sensitivity.csv").open("w", encoding="utf-8-sig", newline="") as f:
        keys = ["threshold", "run_seed"] + [k for k in threshold_rows[0] if k not in ("threshold", "run_seed")]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(threshold_rows)
    with (outdir / "predictions.csv").open("w", encoding="utf-8-sig", newline="") as f:
        keys = ["run_seed", "task_index", "task_key", "dataset", "task_id", "policy", "candidate", "review", "reason", "p_top1", "top1_candidate", "sc_winner", "sc_support", "candidate_correct", "top1_correct"]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in all_rows:
            w.writerow({
                **{k: r[k] for k in keys[:-2]},
                "candidate_correct": tasks_by_index[r["task_index"]]["options"][r["candidate"]]["is_correct"],
                "top1_correct": tasks_by_index[r["task_index"]]["options"][r["top1_candidate"]]["is_correct"],
            })
    costs = {
        "price_as_of": PRICE_AS_OF,
        "price_source": PRICE_SOURCE,
        "price_unit": PRICE_UNIT,
        "price_table_cny_per_million": PRICE_TABLE,
        "per_run": {str(k): {kk: vv for kk, vv in v.items() if kk != "pipelines"} for k, v in metas.items()},
        "total_cost_cny": sum(float(a["cost_cny"]) for a in apis),
        "note": "API cost computed from each response's usage and the official list price for the call's Beijing-time bucket. This excludes the cost of the interactive DSH session exploring the account. B3 is a draw from the same first-letter distribution; no extra model generations were purchased for SC.",
    }
    (outdir / "cost.json").write_text(json.dumps(costs, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "gate_audit.json").write_text(json.dumps({
        "gate": "visible unit test execution only; no model answer or hidden test used",
        "visible_test_executions_unique": sum(r["gate_executed_unique_n"] for r in records),
        "gate_top1_pass_count": sum(r["gate_top1_pass"] for r in records),
        "gate_sc_pass_count": sum(r["gate_sc_pass"] for r in records),
        "gate_consistency_with_build": sum(r["gate_top1_detail"]["consistent"] + r["gate_sc_detail"]["consistent"] for r in records),
        "gate_consistency_total": 2 * len(records),
        "gate_timeout_or_error_top1": sum(r["gate_top1_detail"]["status"] != "ok" for r in records),
        "gate_timeout_or_error_sc": sum(r["gate_sc_detail"]["status"] != "ok" for r in records),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "api_audit.json").write_text(json.dumps(summary["api_audit"], ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "model": cfg["model_requested"],
        "capability_gate": gate,
        "pooled": {p: {"coverage": pooled[p]["coverage"], "precision": pooled[p]["precision"],
                        "review_n": pooled[p]["review_n"], "net": pooled[p]["net_correct_accepted"]}
                   for p in pooled},
        "total_cost_cny": costs["total_cost_cny"],
    }, ensure_ascii=False, indent=2), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data" / "collu_newsplit_160.json"))
    ap.add_argument("--model", required=True, choices=["deepseek-v4-pro", "deepseek-flash"])
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--seeds", default=",".join(str(s) for s in SEEDS))
    ap.add_argument("--limit-tasks", type=int, default=0)
    ap.add_argument("--gate-timeout", type=float, default=8.0)
    ap.add_argument("--request-timeout", type=float, default=120.0)
    ap.add_argument("--max-retries", type=int, default=5)
    ap.add_argument("--auth-mode", choices=["account", "api-key"], default="account")
    ap.add_argument("--token-file", default=str(Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"))
    ap.add_argument("--api-key-env", default="DEEPSEEK_API_KEY")
    ap.add_argument("--api-base", default=API_BASE_DEFAULT)
    ap.add_argument("--budget-cny", type=float, default=5.0)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    data_path = Path(args.data)
    data, tasks = prior.load_data(data_path)
    if args.limit_tasks:
        tasks = tasks[: args.limit_tasks]
    for i, t in enumerate(tasks):
        t["task_index"] = i
    data_hash = hashlib.sha256(data_path.read_bytes()).hexdigest()
    if data_hash != EXPECTED_DATA_SHA256:
        raise SystemExit(f"data SHA mismatch: {data_hash} != {EXPECTED_DATA_SHA256}; refusing to run a different task set")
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
    cfg = {
        "data_path": str(data_path), "model_requested": args.model, "seeds": seeds,
        "api_base": args.api_base, "request_parameters": request_parameters,
    }
    budget = ApiBudget(args.budget_cny)
    per_run = {}
    run_metas = {}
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
        recs, run_meta = run_one_seed(
            seed, tasks, args.model, headers, args.api_base, args.gate_timeout,
            args.request_timeout, args.max_retries, budget, diagnostics=(seed == seeds[0]),
        )
        per_run[seed] = recs
        run_metas[seed] = run_meta
        rec_path.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
        meta_path.write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        if seed == seeds[0]:
            diagnostics = {
                "experiment": "benchmark_pilot_collu_newsplit_20261229",
                "model_requested": args.model,
                "api_base": args.api_base,
                "endpoint": args.api_base.rstrip("/") + API_CHAT_PATH,
                "auth_mode": args.auth_mode,
                "request_parameters": request_parameters,
                "price_as_of": PRICE_AS_OF,
                "price_source": PRICE_SOURCE,
                "price_table_cny_per_million": PRICE_TABLE,
                "data_hash": data_hash,
                "pipeline_probe": run_meta.get("pipelines"),
                "note": "First-position A/B/C probabilities are computed from server-returned top_logprobs; no tokenizer or full-vocab logits are available through this API.",
            }
            (outdir / "model_diagnostics.json").write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"seed {seed} done: model={args.model} cost_so_far={budget.spent_cny:.6f} CNY", flush=True)
    all_records = [r for seed in seeds for r in per_run[seed]]
    (outdir / "records_all.json").write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")
    aggregate_to_dir(all_records, run_metas, tasks, data_hash, cfg, outdir)


if __name__ == "__main__":
    main()
