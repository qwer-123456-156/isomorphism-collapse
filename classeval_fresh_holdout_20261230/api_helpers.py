# -*- coding: utf-8 -*-
"""Small stdlib API helpers; credentials are read locally and never logged."""
from __future__ import annotations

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
FRESH = HERE.parent / "collu_fresh_holdout_20261230"
if str(FRESH) not in sys.path:
    sys.path.insert(0, str(FRESH))
import run_selector_holdout as dsel  # noqa: E402

BJ = ZoneInfo("Asia/Shanghai")
_LOCAL_LLM = None
_LOCAL_KEY = None


def read_ref_token(name: str) -> str:
    path = Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"
    lines = path.read_text(encoding="utf-8").splitlines()
    in_refs = False
    for line in lines:
        if line.strip() == "refs:":
            in_refs = True
            continue
        if in_refs:
            if line.strip() and not line.startswith(" "):
                break
            match = re.match(r"^\s{4}([A-Za-z0-9_]+):\s*(.+?)\s*$", line)
            if match and match.group(1) == name:
                value = match.group(2).strip().strip("\"'").rstrip(",")
                if value:
                    return value
    raise RuntimeError(f"credential ref not found: {name}")


def deepseek_account_token() -> str:
    path = Path(os.environ.get("DSH_HOME", str(Path.home() / ".dsh"))) / ".credentials.yaml"
    return dsel.read_dsh_account_token(path)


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


def post_json(
    url: str,
    headers: dict,
    body: dict,
    request_timeout: float = 300.0,
    max_retries: int = 2,
) -> dict:
    last = None
    started = None
    elapsed = None
    payload = None
    attempts = 0
    for attempt in range(1, max_retries + 1):
        attempts = attempt
        started = datetime.now(BJ)
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=request_timeout) as response:
                raw = response.read()
                status = response.status
            elapsed = time.perf_counter() - t0
            if status != 200:
                raise RuntimeError(f"unexpected HTTP status {status}")
            payload = json.loads(raw.decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}: {_http_error_message(exc.read())}"
            retryable = exc.code in (408, 409, 429, 500, 502, 503, 504)
            if not retryable or attempt == max_retries:
                raise RuntimeError(last) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            last = f"{type(exc).__name__}: {str(exc)[:300]}"
            if attempt == max_retries:
                raise RuntimeError(last) from None
        sleep_for = min(15.0, (2 ** (attempt - 1)) + random.uniform(0.0, 1.0))
        time.sleep(sleep_for)
    if payload is None or started is None or elapsed is None:
        raise RuntimeError(f"API call failed after {attempts} attempts: {last}")
    return {
        "payload": payload,
        "started_at": started,
        "elapsed_seconds": elapsed,
        "attempts": attempts,
        "request_body": {k: v for k, v in body.items() if k != "messages"},
    }


def generate_chat(
    generator: dict,
    prompt: str,
    local_seed: int | None = None,
    request_timeout: float = 600.0,
    max_retries: int = 2,
) -> dict:
    """Generate code through an OpenAI-compatible provider or local llama.cpp."""
    if generator["api"] == "local-llama-cpp":
        workspace = HERE.parent.parent
        deps = workspace / ".v3deps"
        if str(deps) not in sys.path:
            sys.path.insert(0, str(deps))
        from llama_cpp import Llama  # noqa: E402
        params = generator["request_parameters"]
        model_path = Path(generator["model_path"])
        if not model_path.is_file():
            raise RuntimeError(f"local model missing: {model_path}")
        global _LOCAL_LLM, _LOCAL_KEY
        key = (
            str(model_path), int(params["n_ctx"]), int(params["n_batch"]),
            int(params["n_threads"]),
        )
        if _LOCAL_LLM is None or _LOCAL_KEY != key:
            # Model hash is checked once by run_generation.py before calls.
            _LOCAL_LLM = Llama(
                model_path=str(model_path),
                n_ctx=int(params["n_ctx"]),
                n_batch=int(params["n_batch"]),
                n_threads=int(params["n_threads"]),
                n_threads_batch=int(params["n_threads"]),
                verbose=False,
            )
            _LOCAL_KEY = key
        started = datetime.now(BJ)
        t0 = time.perf_counter()
        response = _LOCAL_LLM.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=params["temperature"],
            top_p=params["top_p"],
            max_tokens=params["max_tokens"],
            seed=int(local_seed if local_seed is not None else params.get("seed_base")),
        )
        elapsed = time.perf_counter() - t0
        choice = (response.get("choices") or [None])[0]
        if not choice:
            raise RuntimeError("local generation returned no choices")
        message = choice.get("message") or {}
        usage = response.get("usage") or {}
        return {
            "content": message.get("content") or "",
            "reasoning_content": message.get("reasoning_content") or "",
            "finish_reason": choice.get("finish_reason"),
            "api": {
                "model_requested": generator["model_id"],
                "model_returned": response.get("model"),
                "response_id": response.get("id"),
                "started_at": started.isoformat(timespec="seconds"),
                "elapsed_seconds": elapsed,
                "attempts": 1,
                "request_parameters": params,
                "usage": usage,
                "cost_estimate_cny": 0.0,
                "cost_basis": "local CPU execution; no hosted API fee; hardware/electricity excluded",
                "response_keys": sorted(response.keys()),
            },
        }

    token = read_ref_token(generator["credential_ref"])
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
        "User-Agent": "DSH-classeval-fresh-holdout/1.0",
    }
    body = {
        "model": generator["model_id"],
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }
    body.update(generator["request_parameters"])
    r = post_json(generator["url"], headers, body, request_timeout, max_retries)
    payload = r["payload"]
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError("API returned no choices")
    choice = choices[0]
    message = choice.get("message") or {}
    usage = payload.get("usage") or {}
    prices = generator["pricing_cny_per_million"]
    prompt_tokens = int(usage.get("prompt_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or 0)
    cost = (prompt_tokens * prices["input"] + completion_tokens * prices["output"]) / 1_000_000.0
    return {
        "content": message.get("content") or "",
        "reasoning_content": message.get("reasoning_content") or "",
        "finish_reason": choice.get("finish_reason"),
        "api": {
            "url": generator["url"],
            "model_requested": generator["model_id"],
            "model_returned": payload.get("model"),
            "response_id": payload.get("id"),
            "system_fingerprint": payload.get("system_fingerprint"),
            "response_created": payload.get("created"),
            "started_at": r["started_at"].isoformat(timespec="seconds"),
            "elapsed_seconds": r["elapsed_seconds"],
            "attempts": r["attempts"],
            "request_parameters": r["request_body"],
            "usage": usage,
            "cost_estimate_cny": cost,
            "cost_basis": "prompt_tokens * input + completion_tokens * output; conservative, not an invoice",
        },
    }


def deepseek_select(
    model: str,
    messages: list[dict],
    letters: list[str],
    request_timeout: float = 120.0,
    max_retries: int = 2,
) -> dict:
    token = deepseek_account_token()
    headers = dsel.auth_headers("account", token)
    return dsel.api_score(
        messages,
        model,
        headers,
        dsel.API_BASE_DEFAULT,
        request_timeout,
        max_retries,
        letters,
    )
