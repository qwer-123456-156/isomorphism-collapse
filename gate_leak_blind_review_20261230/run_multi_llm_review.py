# -*- coding: utf-8 -*-
"""Run the preregistered blinded multi-LLM review of 19 gate-leak candidates.

No benchmark names, task numbers, source models, seeds or probabilities are
included in the reviewer input. Each model sees only:
  - fixed reviewer instructions;
  - the problem statement;
  - one candidate implementation.
Two block orders and two sampling seeds are used for every model x item.
Raw model outputs are retained verbatim in results/raw/<model_id>.jsonl.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent.parent
for _p in (WORKSPACE / ".v3deps",):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import llama_cpp  # noqa: E402
from llama_cpp import Llama, LlamaGrammar  # noqa: E402

BJ = ZoneInfo("Asia/Shanghai")
ORDERS = ("spec_first", "code_first")
SEEDS = (20261230, 20261231)
N_CTX = 2048
N_BATCH = 512
N_THREADS = 24
MAX_TOKENS = 640
GEN = {
    "temperature": 0.7,
    "top_p": 0.9,
    "top_k": 40,
    "min_p": 0.05,
    "typical_p": 1.0,
    "tfs_z": 1.0,
    "repeat_penalty": 1.05,
    "frequency_penalty": 0.0,
    "presence_penalty": 0.0,
    "stop": [],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def now_bj() -> str:
    return datetime.now(BJ).isoformat(timespec="seconds")


def parse_output(raw: str) -> tuple[dict | None, bool, str | None, list[str]]:
    """Parse JSON; retain strict-schema and non-violates-empty-field diagnostics."""
    warnings: list[str] = []
    if raw is None:
        return None, False, "empty_output", warnings
    text = raw.strip()
    if not text:
        return None, False, "empty_output", warnings
    recovered = False
    try:
        parsed = json.loads(text)
    except Exception as first_err:
        # JSON grammar should make this unnecessary; keep a narrow fallback for logging.
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start:end + 1])
                recovered = True
            except Exception:
                return None, False, f"json_parse_error: {type(first_err).__name__}: {str(first_err)[:120]}", warnings
        else:
            return None, False, f"json_parse_error: {type(first_err).__name__}: {str(first_err)[:120]}", warnings
    if not isinstance(parsed, dict):
        return None, False, "json_not_object", warnings
    required = ["verdict", "failed_requirement", "counterexample", "reason"]
    missing = [k for k in required if k not in parsed]
    if missing:
        return parsed, False, f"missing_fields: {missing}", warnings
    if parsed.get("verdict") not in ("satisfies", "violates", "uncertain"):
        return parsed, False, f"invalid_verdict: {parsed.get('verdict')!r}", warnings
    if not all(isinstance(parsed.get(k), str) for k in ["failed_requirement", "counterexample", "reason"]):
        return parsed, False, "non_string_fields", warnings
    extra = [k for k in parsed if k not in required]
    if extra:
        warnings.append(f"extra_fields: {extra}")
    if parsed["verdict"] in ("satisfies", "uncertain"):
        if parsed["failed_requirement"].strip() or parsed["counterexample"].strip():
            warnings.append("nonempty_fields_for_non_violation")
    else:
        if not parsed["failed_requirement"].strip():
            warnings.append("empty_failed_requirement_for_violation")
        if not parsed["counterexample"].strip():
            warnings.append("empty_counterexample_for_violation")
    if recovered:
        warnings.append("parse_recovered")
    return parsed, True, None, warnings


def load_manifest() -> dict:
    return json.loads((HERE / "models_manifest.json").read_text(encoding="utf-8"))


def load_prompt() -> tuple[dict, str]:
    p = HERE / "prompts" / "prompt_template.json"
    raw = p.read_bytes()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw)


def build_user_content(prompt: dict, order: str, spec: str, code: str) -> str:
    template = prompt["order_variants"][order]
    # Deliberately use replace, not str.format: candidate code can contain braces.
    return template.replace("{problem_statement}", spec).replace("{candidate_code}", code)


def load_items() -> tuple[list[dict], str]:
    p = HERE / "blind_items.json"
    raw = p.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    return data["items"], sha256_bytes(raw)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit-items", type=int, default=0)
    args = ap.parse_args()

    manifest = load_manifest()
    models = {m["model_id"]: m for m in manifest["models"]}
    if args.model_id not in models:
        raise SystemExit(f"unknown model_id {args.model_id}; choices={sorted(models)}")
    model_cfg = models[args.model_id]
    model_path = Path(model_cfg["local_path"])
    model_sha = sha256_file(model_path)
    if model_sha != model_cfg["sha256"]:
        raise SystemExit(f"model SHA mismatch: {model_sha} != {model_cfg['sha256']}")
    prompt, prompt_sha = load_prompt()
    items, items_sha = load_items()
    if args.limit_items:
        items = items[: args.limit_items]
    expected_prompt_sha = json.loads((HERE / "preregistration_manifest.json").read_text(encoding="utf-8"))["files_sha256"]["prompts/prompt_template.json"]
    expected_items_sha = json.loads((HERE / "preregistration_manifest.json").read_text(encoding="utf-8"))["files_sha256"]["blind_items.json"]
    if prompt_sha != expected_prompt_sha:
        raise SystemExit("prompt hash differs from preregistration_manifest.json")
    if items_sha != expected_items_sha:
        raise SystemExit("blind_items hash differs from preregistration_manifest.json")

    outdir = HERE / "results" / "raw"
    outdir.mkdir(parents=True, exist_ok=True)
    outpath = outdir / f"{args.model_id}.jsonl"
    existing = set()
    if outpath.exists():
        if not args.resume:
            raise SystemExit(f"output exists: {outpath}; use --resume or choose a fresh directory")
        for line in outpath.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                existing.add(row["call_id"])

    grammar = LlamaGrammar.from_json_schema(json.dumps(prompt["output_schema"]), verbose=False)
    print(f"loading {args.model_id} from {model_path}", flush=True)
    t_load = time.time()
    llm = Llama(
        model_path=str(model_path),
        n_ctx=N_CTX,
        n_batch=N_BATCH,
        n_threads=N_THREADS,
        n_threads_batch=N_THREADS,
        logits_all=False,
        verbose=False,
    )
    print(f"loaded in {time.time()-t_load:.1f}s chat_format={getattr(llm, 'chat_format', None)!r}", flush=True)

    total = len(items) * len(ORDERS) * len(SEEDS)
    done = skipped = 0
    t0 = time.time()
    with outpath.open("a", encoding="utf-8") as fo:
        for it in items:
            for order in ORDERS:
                for seed in SEEDS:
                    call_id = f"{args.model_id}::{it['blind_id']}::{order}::{seed}"
                    if call_id in existing:
                        skipped += 1
                        continue
                    user_content = build_user_content(prompt, order, it["problem_statement"], it["candidate_code"])
                    user_sha = sha256_bytes(user_content.encode("utf-8"))
                    started = now_bj()
                    t_call = time.time()
                    raw_output = None
                    finish_reason = None
                    usage = None
                    error = None
                    try:
                        llm.reset()
                        response = llm.create_chat_completion(
                            messages=[{"role": "user", "content": user_content}],
                            seed=seed,
                            max_tokens=MAX_TOKENS,
                            grammar=grammar,
                            **GEN,
                        )
                        choice = response["choices"][0]
                        raw_output = choice["message"]["content"]
                        finish_reason = choice.get("finish_reason")
                        usage = response.get("usage")
                    except Exception as e:
                        error = f"{type(e).__name__}: {str(e)[:500]}"
                    elapsed = time.time() - t_call
                    parsed, parse_ok, parse_error, warnings = parse_output(raw_output) if error is None else (None, False, error, [])
                    row = {
                        "call_id": call_id,
                        "model_id": args.model_id,
                        "vendor": model_cfg["vendor"],
                        "blind_id": it["blind_id"],
                        "order": order,
                        "seed": seed,
                        "started_at_beijing": started,
                        "elapsed_seconds": elapsed,
                        "prompt_template_sha256": prompt_sha,
                        "user_content_sha256": user_sha,
                        "instructions_sha256": sha256_bytes(prompt["instructions"].encode("utf-8")),
                        "output_schema_sha256": sha256_bytes(json.dumps(prompt["output_schema"], sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")),
                        "generation_params": {**GEN, "seed": seed, "max_tokens": MAX_TOKENS, "n_ctx": N_CTX, "n_threads": N_THREADS},
                        "error": error,
                        "finish_reason": finish_reason,
                        "usage": usage,
                        "parse_ok": parse_ok,
                        "parse_error": parse_error,
                        "format_warnings": warnings,
                        "raw_output": raw_output,
                        "parsed": parsed,
                    }
                    fo.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fo.flush()
                    done += 1
                    print(f"{args.model_id} {done}/{total} {it['blind_id']} {order} {seed} ok={parse_ok} secs={elapsed:.1f}", flush=True)
    print(f"finished {args.model_id}: ran={done} skipped={skipped} total_elapsed={time.time()-t0:.1f}s", flush=True)
    del llm
    gc.collect()


if __name__ == "__main__":
    main()
