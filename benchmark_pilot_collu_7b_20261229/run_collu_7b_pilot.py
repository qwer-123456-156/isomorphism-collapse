# -*- coding: utf-8 -*-
"""Stronger-selector follow-up for benchmark_pilot_collu_7b_20261229.

Task data, test split and all policy/metric definitions are intentionally the
same as the frozen 1.5B pilot.  The only substantive change is the selector:
Qwen2.5-Coder-7B-Instruct (GGUF Q4_K_M) via llama.cpp, CPU.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORKSPACE = REPO.parent
PREV = REPO / "benchmark_pilot_collu_20261229"
for _p in (WORKSPACE / ".v3deps", PREV):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402
from llama_cpp import Llama, LogitsProcessorList  # noqa: E402

# The previous runner contains the frozen metric/policy/prompt definitions.
import run_collu_acceptance_pilot as prior  # noqa: E402

SEEDS = list(prior.SEEDS)
K_SC = prior.K_SC
SC_TEMPERATURE = prior.SC_TEMPERATURE
P_THRESHOLD = prior.P_THRESHOLD
LETTERS = list("ABCDEFGHIJKLM")
MAX_OPTIONS = prior.MAX_OPTIONS
N_CTX = 1024
N_BATCH = 512
N_THREADS = 24
EXPECTED_DATA_SHA256 = "44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df"


class CaptureLogits:
    """Callable logits processor that captures the first sampling-step scores."""

    def __init__(self):
        self.scores = None
        self.calls = 0

    def __call__(self, input_ids, scores):
        self.calls += 1
        if self.scores is None:
            self.scores = np.array(scores, dtype=np.float32, copy=True).reshape(-1)
        return scores


def load_data(path: Path):
    return prior.load_data(path)


def load_model(gguf: str, tokenizer_dir: str):
    tok = prior.AutoTokenizer.from_pretrained(tokenizer_dir, local_files_only=True)
    t0 = time.time()
    llm = Llama(
        model_path=gguf,
        n_ctx=N_CTX,
        n_batch=N_BATCH,
        n_threads=N_THREADS,
        n_threads_batch=N_THREADS,
        logits_all=False,
        verbose=False,
    )
    print(f"model loaded in {time.time()-t0:.1f}s", flush=True)
    return tok, llm


def score_prompt(llm, tok, messages, letter_ids):
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    prompt_ids = tok(text, add_special_tokens=False)["input_ids"]
    cap = CaptureLogits()
    t0 = time.time()
    # Full reset per prompt avoids relying on llama.cpp prompt-cache truncation
    # across differing option orders; correctness is more important than the
    # small shared system-prefix saving.
    llm.reset()
    resp = llm.create_completion(
        prompt=prompt_ids,
        max_tokens=1,
        temperature=0.0,
        top_p=1.0,
        min_p=0.0,
        top_k=1,
        repeat_penalty=1.0,
        frequency_penalty=0.0,
        presence_penalty=0.0,
        logits_processor=LogitsProcessorList([cap]),
        echo=False,
    )
    elapsed = time.time() - t0
    if cap.scores is None:
        raise RuntimeError(f"llama.cpp logits processor captured no scores: {resp!r}")
    scores = cap.scores
    if len(scores) < max(letter_ids.values()) + 1:
        raise RuntimeError(f"unexpected score vector length {len(scores)}")
    lid_vec = np.array([scores[letter_ids[x]] for x in LETTERS[:MAX_OPTIONS]], dtype=np.float64)
    lid_vec -= lid_vec.max()
    probs = np.exp(lid_vec)
    probs = probs / probs.sum()
    top_idx = np.argsort(scores)[-10:][::-1]
    top_tokens = []
    for i in top_idx:
        try:
            dec = llm.detokenize([int(i)]).decode("utf-8", errors="ignore")
        except Exception:
            dec = "<decode-error>"
        top_tokens.append({"token": dec, "id": int(i), "logit": float(scores[int(i)])})
    best = int(top_idx[0])
    usage = resp.get("usage", {}) if isinstance(resp, dict) else {}
    return {
        "probs": [float(x) for x in probs],
        "input_tokens": int(usage.get("prompt_tokens", len(prompt_ids))),
        "forward_seconds": float(elapsed),
        "top_token_any": {"token": llm.detokenize([best]).decode("utf-8", errors="ignore"), "id": best},
        "top_tokens": top_tokens,
        "generated_probe_text": (resp.get("choices", [{}])[0].get("text", "") if isinstance(resp, dict) else ""),
        "capture_calls": int(cap.calls),
    }


def gate(task, candidate_index, timeout):
    return prior.gate(task, candidate_index, timeout)


def run_one_seed(seed, tasks, model, tok, letter_ids, gate_timeout, diagnostics=False):
    records = []
    run_t0 = time.time()
    pipeline = None
    for pos, task in enumerate(tasks):
        ti = task["task_index"]
        n = len(task["options"])
        order = list(range(n))
        random.Random(seed + 100000 + ti).shuffle(order)
        messages = prior.build_prompt(task, order)
        s = score_prompt(model, tok, messages, letter_ids)
        if diagnostics and pos == 0:
            pipeline = {
                "task_key": task["task_key"],
                "order": order,
                "first_prompt_tokens": s["input_tokens"],
                "first_top_tokens": s["top_tokens"],
                "first_scored_probs_by_presentation": s["probs"],
                "first_generated_probe_text": s["generated_probe_text"],
            }
        p_pres = s["probs"]
        p_by_candidate = [0.0] * n
        for presentation_pos, original_index in enumerate(order):
            p_by_candidate[original_index] = p_pres[presentation_pos]
        top1_pos = max(range(n), key=lambda i: p_pres[i])
        top1 = order[top1_pos]
        p_top1 = float(p_pres[top1_pos])
        weights = [max(0.0, x) ** (1.0 / SC_TEMPERATURE) for x in p_pres]
        rng_sc = random.Random(seed + 200000 + ti)
        draws = rng_sc.choices(range(n), weights=weights, k=K_SC)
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
        }
        rec["policies"] = prior.policies_for_record(rec)
        records.append(rec)
        if (pos + 1) % 10 == 0 or (pos + 1) == len(tasks):
            print(f"seed {seed}: {pos+1}/{len(tasks)} tasks; elapsed {time.time()-run_t0:.1f}s", flush=True)
    meta = {
        "run_seed": seed,
        "run_seconds": time.time() - run_t0,
        "n_tasks": len(records),
        "total_input_tokens": sum(r["input_tokens"] for r in records),
        "mean_input_tokens": sum(r["input_tokens"] for r in records) / len(records),
        "max_input_tokens": max(r["input_tokens"] for r in records),
        "total_forward_seconds": sum(r["forward_seconds"] for r in records),
        "mean_forward_seconds": sum(r["forward_seconds"] for r in records) / len(records),
        "total_gate_seconds": sum(r["gate_top1_seconds"] + r["gate_sc_seconds"] for r in records),
        "unique_gate_executions": sum(r["gate_executed_unique_n"] for r in records),
        "pipelines": pipeline,
    }
    return records, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data" / "collu_selected_tasks.json"))
    ap.add_argument("--gguf", required=True)
    ap.add_argument("--tokenizer-dir", required=True)
    ap.add_argument("--out-dir", default=str(HERE / "results"))
    ap.add_argument("--seeds", default=",".join(str(s) for s in SEEDS))
    ap.add_argument("--limit-tasks", type=int, default=0)
    ap.add_argument("--gate-timeout", type=float, default=8.0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--aggregate-only", action="store_true")
    args = ap.parse_args()
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    data, tasks = load_data(Path(args.data))
    if args.limit_tasks:
        tasks = tasks[: args.limit_tasks]
    for i, t in enumerate(tasks):
        t["task_index"] = i
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    data_hash = hashlib.sha256(Path(args.data).read_bytes()).hexdigest()
    if data_hash != EXPECTED_DATA_SHA256:
        raise SystemExit(f"data SHA mismatch: {data_hash} != {EXPECTED_DATA_SHA256}; refusing to run a different task set")
    tok = model = None
    letter_ids = None
    diagnostics = {}
    per_run = {}
    run_metas = {}
    for seed in seeds:
        rec_path = outdir / f"run_records_{seed}.json"
        meta_path = outdir / f"run_meta_{seed}.json"
        if (args.resume or args.aggregate_only) and rec_path.exists() and meta_path.exists():
            per_run[seed] = json.loads(rec_path.read_text(encoding="utf-8"))
            run_metas[seed] = json.loads(meta_path.read_text(encoding="utf-8"))
            print("resumed seed", seed, flush=True)
            continue
        if args.aggregate_only:
            raise SystemExit(f"missing {rec_path} for aggregate-only")
        if model is None:
            tok, model = load_model(args.gguf, args.tokenizer_dir)
            letter_ids = {}
            for letter in LETTERS[:MAX_OPTIONS]:
                ids = tok.encode(letter, add_special_tokens=False)
                if len(ids) != 1:
                    raise RuntimeError(f"letter {letter} is not one token: {ids}")
                letter_ids[letter] = int(ids[0])
            diagnostics.update({
                "backend": "llama-cpp-python",
                "llama_cpp_version": __import__("llama_cpp").__version__,
                "gguf": args.gguf,
                "tokenizer_dir": args.tokenizer_dir,
                "n_ctx": N_CTX,
                "n_batch": N_BATCH,
                "n_threads": N_THREADS,
                "letter_token_ids": letter_ids,
                "device": "cpu",
                "dtype": "GGUF Q4_K_M (llama.cpp quantized)",
            })
            llm_letter_ids = {}
            for letter in LETTERS[:MAX_OPTIONS]:
                ids = model.tokenize(letter.encode("utf-8"), add_bos=False, special=True)
                if len(ids) != 1:
                    raise RuntimeError(f"llama.cpp letter {letter} is not one token: {ids}")
                llm_letter_ids[letter] = int(ids[0])
            if llm_letter_ids != letter_ids:
                raise RuntimeError(f"tokenizer/GGUF letter ids differ: HF={letter_ids} GGUF={llm_letter_ids}")
            diagnostics["gguf_letter_token_ids"] = llm_letter_ids
            (outdir / "model_diagnostics.json").write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
        recs, run_meta = run_one_seed(seed, tasks, model, tok, letter_ids, args.gate_timeout, diagnostics=(seed == seeds[0]))
        per_run[seed] = recs
        run_metas[seed] = run_meta
        rec_path.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
        meta_path.write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        if seed == seeds[0] and run_meta.get("pipelines"):
            diag_path = outdir / "model_diagnostics.json"
            diag = json.loads(diag_path.read_text(encoding="utf-8")) if diag_path.exists() else diagnostics
            diag["pipeline_probe"] = run_meta["pipelines"]
            diag_path.write_text(json.dumps(diag, ensure_ascii=False, indent=2), encoding="utf-8")
    all_records = [r for seed in seeds for r in per_run[seed]]
    (outdir / "records_all.json").write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")
    cfg = {"data_path": str(Path(args.data)), "model_dir": args.gguf, "seeds": seeds, "model_kind": "Qwen2.5-Coder-7B-Instruct-GGUF-Q4_K_M", "tokenizer_dir": args.tokenizer_dir}
    prior.aggregate_to_dir(all_records, run_metas, tasks, data_hash, cfg, outdir)


if __name__ == "__main__":
    main()
