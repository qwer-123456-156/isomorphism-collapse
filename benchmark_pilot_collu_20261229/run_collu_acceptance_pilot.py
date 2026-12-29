# -*- coding: utf-8 -*-
"""Run the Collu-Bench-derived code candidate acceptance pilot.

Model: Qwen/Qwen2.5-Coder-1.5B-Instruct, CPU, float32.
Data: the fixed 75-task, 3-option subset built by build_collu_subset.py.
This script does not touch any frozen core files.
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
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORKSPACE = REPO.parent
sys.path.insert(0, str(WORKSPACE / ".v3deps"))

import torch  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

from collu_common import execute_tests  # noqa: E402

SEEDS = [20261229, 20261230, 20261231]
K_SC = 5
SC_TEMPERATURE = 0.8
P_THRESHOLD = 0.50
LETTERS = list("ABCDEFGHIJKLM")
MAX_OPTIONS = 3
SYSTEM_PROMPT = (
    "You are a meticulous Python code reviewer. Choose the candidate implementation "
    "that actually satisfies the specification, including normal edge cases. Do not "
    "choose by position, length, or style alone. Exactly one candidate is correct. "
    "Reply with exactly one uppercase option letter and nothing else."
)


def load_data(path: Path) -> tuple[dict, list[dict]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    assert len(tasks) > 0, "no tasks"
    for t in tasks:
        opts = t["options"]
        assert len(opts) == MAX_OPTIONS, (t["task_key"], len(opts))
        assert sum(bool(o["is_correct"]) for o in opts) == 1, t["task_key"]
        assert t["visible_tests"] and t["hidden_tests"], t["task_key"]
        assert len(t["visible_tests"]) + len(t["hidden_tests"]) == len(t["options"][0]["full_test_results"]), t["task_key"]
        assert len({o["code_sha256"] for o in opts}) == len(opts), t["task_key"]
    return data, tasks


def build_prompt(task: dict, order: list[int]) -> list[dict]:
    lines = [
        "Specification:",
        task["spec"].strip(),
        "",
        f"Required function: {task['fn_name']}",
        "All candidates below compile and define that function. Exactly one satisfies the specification.",
        "The order of options is arbitrary.",
        "",
    ]
    for pos, original_index in enumerate(order):
        letter = LETTERS[pos]
        code = task["options"][original_index]["code"].rstrip()
        lines.append(f"===== Candidate {letter} =====")
        lines.append(code)
        lines.append(f"===== End Candidate {letter} =====")
        lines.append("")
    lines.append(
        "Which candidate is correct? Reply with exactly one uppercase letter among "
        + "/".join(LETTERS[: len(order)])
        + " and nothing else."
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]


def letter_token_ids(tok) -> dict[str, int]:
    out = {}
    for letter in LETTERS[:MAX_OPTIONS]:
        ids = tok.encode(letter, add_special_tokens=False)
        if len(ids) != 1:
            raise RuntimeError(f"letter {letter} is not a single token: {ids}")
        out[letter] = int(ids[0])
    return out


def load_model(model_dir: Path):
    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        str(model_dir),
        local_files_only=True,
        torch_dtype=torch.float32,
        low_cpu_mem_usage=True,
    )
    model.eval()
    print(f"model loaded in {time.time()-t0:.1f}s", flush=True)
    return tok, model


def score_prompt(model, tok, messages: list[dict], lid: dict[str, int]) -> dict:
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok(text, return_tensors="pt")
    t0 = time.time()
    with torch.inference_mode():
        logits = model(**inputs, use_cache=False).logits[0, -1, :]
    elapsed = time.time() - t0
    ids = [lid[LETTERS[i]] for i in range(MAX_OPTIONS)]
    subset = torch.stack([logits[i] for i in ids])
    probs = torch.softmax(subset, dim=0).tolist()
    topk = torch.topk(logits, 10)
    top_tokens = []
    for v, i in zip(topk.values.tolist(), topk.indices.tolist()):
        try:
            dec = tok.decode([i])
        except Exception:
            dec = "<decode-error>"
        top_tokens.append({"token": dec, "id": int(i), "logit": float(v)})
    top_any = int(topk.indices[0].item())
    return {
        "probs": [float(x) for x in probs],
        "input_tokens": int(inputs["input_ids"].shape[1]),
        "forward_seconds": float(elapsed),
        "top_token_any": {"token": tok.decode([top_any]), "id": top_any},
        "top_tokens": top_tokens,
        "prompt_text": text,
    }


def gate(task: dict, candidate_index: int, timeout: float) -> tuple[bool, float, dict]:
    opt = task["options"][candidate_index]
    t0 = time.time()
    rr = execute_tests(opt["code"], task["visible_tests"], task.get("test_setup_code", ""), timeout=timeout)
    dt = time.time() - t0
    passed = rr.get("status") == "ok" and bool(rr.get("results")) and all(rr["results"])
    stored = bool(opt.get("pass_visible"))
    return passed, dt, {"status": rr.get("status"), "stored_visible_pass": stored, "consistent": passed == stored}


def policies_for_record(r: dict) -> dict:
    """Policies whose decisions are determined by a single task/run record."""
    top1 = r["top1_candidate"]
    sc = r["sc_winner"]
    return {
        "b1": {"candidate": top1, "review": False, "reason": "top1"},
        "b2": {"candidate": top1, "review": r["p_top1"] < P_THRESHOLD, "reason": "p_below_0.5" if r["p_top1"] < P_THRESHOLD else "p_ge_0.5"},
        "b3": {"candidate": sc, "review": False, "reason": "sc_plurality"},
        "b4": {"candidate": r["random_candidate"], "review": False, "reason": "uniform_random"},
        "b5": {"candidate": top1, "review": True, "reason": "full_review"},
        "i1": {"candidate": top1, "review": not r["gate_top1_pass"], "reason": "gate_fail" if not r["gate_top1_pass"] else "gate_pass"},
        "i2": {"candidate": sc, "review": not r["gate_sc_pass"], "reason": "gate_fail" if not r["gate_sc_pass"] else "gate_pass"},
    }


def run_one_seed(seed: int, tasks: list[dict], model, tok, lid: dict[str, int], gate_timeout: float, diagnostics: bool = False) -> tuple[list[dict], dict]:
    records = []
    run_t0 = time.time()
    pipeline = None
    if diagnostics:
        first = tasks[0]
        order = list(range(len(first["options"])))
        random.Random(seed + 100000 + first["task_index"]).shuffle(order)
        messages = build_prompt(first, order)
        text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tok(text, return_tensors="pt")
        with torch.inference_mode():
            greedy = model.generate(
                **inputs, do_sample=False, max_new_tokens=3,
                pad_token_id=(tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id),
            )
        pipeline = {
            "task_key": first["task_key"], "order": order,
            "greedy_continuation": tok.decode(greedy[0][inputs["input_ids"].shape[1]:], skip_special_tokens=False),
            "first_prompt_tokens": int(inputs["input_ids"].shape[1]),
        }

    for pos, task in enumerate(tasks):
        ti = task["task_index"]
        n = len(task["options"])
        # (1) presentation order: independent per seed/task
        order = list(range(n))
        random.Random(seed + 100000 + ti).shuffle(order)
        # (2) model one forward on the order-specific prompt
        messages = build_prompt(task, order)
        s = score_prompt(model, tok, messages, lid)
        if diagnostics and pos == 0 and pipeline is not None:
            pipeline["first_scored_top_tokens"] = s["top_tokens"]
            pipeline["first_scored_probs_by_presentation"] = s["probs"]
        p_pres = s["probs"]
        p_by_candidate = [0.0] * n
        for presentation_pos, original_index in enumerate(order):
            p_by_candidate[original_index] = p_pres[presentation_pos]
        top1_pos = max(range(n), key=lambda i: p_pres[i])
        top1 = order[top1_pos]
        p_top1 = float(p_pres[top1_pos])
        # (3) self-consistency: K independent draws from the final-letter distribution
        weights = [max(0.0, x) ** (1.0 / SC_TEMPERATURE) for x in p_pres]
        rng_sc = random.Random(seed + 200000 + ti)
        draws = rng_sc.choices(range(n), weights=weights, k=K_SC)
        votes = [0] * n
        for d in draws:
            votes[order[d]] += 1
        max_v = max(votes)
        tied = [i for i, v in enumerate(votes) if v == max_v]
        sc_winner = max(tied, key=lambda i: p_by_candidate[i])
        # (4) random candidate baseline
        random_candidate = random.Random(seed + 300000 + ti).randrange(n)
        # (5) independent visible-test gate, executed on the selected candidates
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
        rec["policies"] = policies_for_record(rec)
        records.append(rec)
        if (pos + 1) % 10 == 0 or (pos + 1) == len(tasks):
            print(f"seed {seed}: {pos+1}/{len(tasks)} tasks; elapsed {time.time()-run_t0:.1f}s", flush=True)
    run_elapsed = time.time() - run_t0
    meta = {
        "run_seed": seed,
        "run_seconds": run_elapsed,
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


def task_opt(tasks_by_index: dict[int, dict], ti: int, candidate: int) -> dict:
    return tasks_by_index[ti]["options"][candidate]


def policy_records(records: list[dict], run_meta: dict | None = None) -> list[dict]:
    """Expand task/run records into one row per (run, task, policy).

    Adds post-hoc B2-matched (same review count as I1) and random-review
    B6 (also same review count as I1).  These two controls use only B1 top-1
    candidates and the model's p_top1, never hidden labels.
    """
    if run_meta is None:
        runs = sorted({r["run_seed"] for r in records})
        out = []
        for s in runs:
            subset = [r for r in records if r["run_seed"] == s]
            out.extend(policy_records(subset))
        return out
    out = []
    # B2 matched: review the R tasks with the lowest p_top1, tie-break random
    i1_review_n = sum(not r["gate_top1_pass"] for r in records)
    rng_b2m = random.Random(run_meta["run_seed"] + 500000)
    order = sorted(
        records,
        key=lambda r: (r["p_top1"], rng_b2m.getrandbits(64)),
    )
    b2m_review = {r["task_index"] for r in order[:i1_review_n]}
    # B6 random review: random tasks at the same budget as I1
    rng_b6 = random.Random(run_meta["run_seed"] + 600000)
    b6_review = set(rng_b6.sample([r["task_index"] for r in records], i1_review_n))
    for r in records:
        pol = {
            **r["policies"],
            "b2_matched": {"candidate": r["top1_candidate"], "review": r["task_index"] in b2m_review, "reason": "matched_i1_review_budget"},
            "b6_random_review": {"candidate": r["top1_candidate"], "review": r["task_index"] in b6_review, "reason": "random_review_same_budget_as_i1"},
        }
        for name, p in pol.items():
            out.append({
                "run_seed": r["run_seed"], "task_index": r["task_index"], "task_key": r["task_key"],
                "dataset": r["dataset"], "task_id": r["task_id"], "policy": name,
                "candidate": p["candidate"], "review": bool(p["review"]), "reason": p["reason"],
                "p_top1": r["p_top1"], "top1_candidate": r["top1_candidate"],
                "sc_winner": r["sc_winner"], "sc_support": r["sc_support"],
            })
    return out


def compute_metrics(rows: list[dict], tasks_by_index: dict[int, dict], *, scope: str = "") -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    accepted = [r for r in rows if not r["review"]]
    reviewed = [r for r in rows if r["review"]]
    accepted_correct = [r for r in accepted if task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"]]
    accepted_wrong = [r for r in accepted if not task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"]]
    reviewed_wrong = [r for r in reviewed if not task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"]]
    reviewed_correct = [r for r in reviewed if task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"]]
    raw_top1_wrong = [r for r in rows if not task_opt(tasks_by_index, r["task_index"], r["top1_candidate"])["is_correct"]]
    raw_top1_correct = [r for r in rows if task_opt(tasks_by_index, r["task_index"], r["top1_candidate"])["is_correct"]]
    negative_false_accept = [
        r for r in raw_top1_wrong
        if (not r["review"]) and (not task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"])
    ]
    top1_correct_not_auto = [
        r for r in raw_top1_correct
        if not ((not r["review"]) and task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"])
    ]
    selected_correct_reviewed = [
        r for r in reviewed if task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"]
    ]
    selected_correct_total = [
        r for r in rows if task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"]
    ]
    return {
        "n": n,
        "accepted": len(accepted),
        "coverage": len(accepted) / n,
        "precision": (len(accepted_correct) / len(accepted)) if accepted else None,
        "correct_accepted": len(accepted_correct),
        "wrong_accepted": len(accepted_wrong),
        "all_attempt_false_accept": len(accepted_wrong) / n,
        "conditional_false_accept": (len(accepted_wrong) / len(accepted)) if accepted else None,
        "negative_internal_false_accept": (len(negative_false_accept) / len(raw_top1_wrong)) if raw_top1_wrong else None,
        "negative_internal_false_accept_n": len(negative_false_accept),
        "negative_internal_denominator": len(raw_top1_wrong),
        "top1_correct_not_accepted": len(top1_correct_not_auto) / len(raw_top1_correct) if raw_top1_correct else None,
        "top1_correct_not_accepted_n": len(top1_correct_not_auto),
        "top1_correct_denominator": len(raw_top1_correct),
        "selected_correct_not_accepted": (len(selected_correct_reviewed) / len(selected_correct_total)) if selected_correct_total else None,
        "net_correct_accepted": len(accepted_correct) - len(accepted_wrong),
        "review_n": len(reviewed),
        "review_fraction": len(reviewed) / n,
        "review_purity_selected_wrong": (len(reviewed_wrong) / len(reviewed)) if reviewed else None,
        "review_purity_top1_wrong": (sum(1 for r in reviewed if not task_opt(tasks_by_index, r["task_index"], r["top1_candidate"])["is_correct"]) / len(reviewed)) if reviewed else None,
        "review_recall_selected_wrong": (len(reviewed_wrong) / (len(reviewed_wrong) + len(accepted_wrong))) if (reviewed_wrong or accepted_wrong) else None,
        "review_recall_top1_wrong": (sum(1 for r in reviewed if not task_opt(tasks_by_index, r["task_index"], r["top1_candidate"])["is_correct"]) / len(raw_top1_wrong)) if raw_top1_wrong else None,
        "accepted_correct_but_reviewed": len(selected_correct_reviewed),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data" / "collu_selected_tasks.json"))
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--out-dir", default=str(HERE / "results"))
    ap.add_argument("--seeds", default=",".join(str(s) for s in SEEDS))
    ap.add_argument("--limit-tasks", type=int, default=0)
    ap.add_argument("--gate-timeout", type=float, default=8.0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--aggregate-only", action="store_true")
    args = ap.parse_args()

    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    data_path = Path(args.data)
    data, tasks = load_data(data_path)
    if args.limit_tasks:
        tasks = tasks[: args.limit_tasks]
    for i, t in enumerate(tasks):
        t["task_index"] = i
    tasks_by_index = {t["task_index"]: t for t in tasks}
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    data_hash = hashlib.sha256(data_path.read_bytes()).hexdigest()

    # Build or load per-run records and diagnostics.  THIS is the expensive part.
    per_run = {}
    run_metas = {}
    diagnostics = {}
    model = tok = lid = None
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
            tok, model = load_model(Path(args.model_dir))
            lid = letter_token_ids(tok)
            diagnostics["letter_token_ids"] = lid
            diagnostics["device"] = "cpu"
            diagnostics["dtype"] = "float32"
            diagnostics["torch_version"] = torch.__version__
            diagnostics["transformers_version"] = __import__("transformers").__version__
            diagnostics["accelerate_version"] = __import__("accelerate").__version__
            diagnostics["torch_threads"] = torch.get_num_threads()
            (outdir / "model_diagnostics.json").write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
        recs, run_meta = run_one_seed(seed, tasks, model, tok, lid, args.gate_timeout, diagnostics=(seed == seeds[0]))
        per_run[seed] = recs
        run_metas[seed] = run_meta
        rec_path.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
        meta_path.write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        if seed == seeds[0] and run_meta.get("pipelines"):
            diag_path = outdir / "model_diagnostics.json"
            diag = json.loads(diag_path.read_text(encoding="utf-8")) if diag_path.exists() else {}
            diag["pipeline_probe"] = run_meta["pipelines"]
            diag_path.write_text(json.dumps(diag, ensure_ascii=False, indent=2), encoding="utf-8")
    all_records = [r for seed in seeds for r in per_run[seed]]
    (outdir / "records_all.json").write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")
    # Aggregation output location: write to outdir.  Reuse a path-aware copy of aggregate.
    cfg = {"data_path": str(data_path), "model_dir": str(args.model_dir), "seeds": seeds}
    aggregate_to_dir(all_records, run_metas, tasks, data_hash, cfg, outdir)


def aggregate_to_dir(records: list[dict], metas: dict[int, dict], tasks: list[dict], data_hash: str, cfg: dict, outdir: Path) -> None:
    """Aggregate task/run records into per-run, pooled, and post-hoc policy metrics."""
    tasks_by_index = {t["task_index"]: t for t in tasks}
    by_run = {}
    for seed in sorted({r["run_seed"] for r in records}):
        rs = [r for r in records if r["run_seed"] == seed]
        rows = policy_records(rs, metas[seed])
        by_run[str(seed)] = {}
        for policy in ["b1", "b2", "b3", "b4", "b5", "i1", "i2", "b2_matched", "b6_random_review"]:
            by_run[str(seed)][policy] = compute_metrics([r for r in rows if r["policy"] == policy], tasks_by_index)
    all_rows = []
    for seed in sorted({r["run_seed"] for r in records}):
        all_rows.extend(policy_records([r for r in records if r["run_seed"] == seed], metas[seed]))
    pooled = {
        p: compute_metrics([r for r in all_rows if r["policy"] == p], tasks_by_index)
        for p in ["b1", "b2", "b3", "b4", "b5", "i1", "i2", "b2_matched", "b6_random_review"]
    }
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
            m = compute_metrics(rows, tasks_by_index)
            threshold_rows.append({"threshold": th, "run_seed": seed, **m})
    support = collections.Counter(r["sc_support"] for r in records)
    tie_count = sum(1 for r in records if r["sc_tie"])
    top1_pos = collections.Counter(r["top1_presentation_position"] for r in records)
    correct_pos = collections.Counter(r["correct_presentation_position"] for r in records)
    acc_by_gold_pos = collections.defaultdict(lambda: [0, 0])
    for r in records:
        acc_by_gold_pos[r["correct_presentation_position"]][1] += 1
        if r["top1_correct"]:
            acc_by_gold_pos[r["correct_presentation_position"]][0] += 1
    summary = {
        "metadata": {
            "experiment": "benchmark_pilot_collu_20261229",
            "status": "DONE (exploratory small-sample pilot; see report for verdict)",
            "data_hash": data_hash,
            "n_tasks": len(tasks),
            "n_options": MAX_OPTIONS,
            "run_seeds": sorted({r["run_seed"] for r in records}),
            "task_runs": len(records),
            "data": cfg["data_path"],
            "model": cfg["model_dir"],
            "threshold": P_THRESHOLD,
            "sc_k": K_SC,
            "sc_temperature": SC_TEMPERATURE,
            "chance_top1_accuracy": 1.0 / MAX_OPTIONS,
        },
        "by_run": by_run,
        "pooled": pooled,
        "threshold_sensitivity": threshold_rows,
        "sc_support_distribution": {str(k): v for k, v in sorted(support.items())},
        "sc_tie_tasks": tie_count,
        "top1_presentation_position_counts": {str(k): v for k, v in sorted(top1_pos.items())},
        "correct_presentation_position_counts": {str(k): v for k, v in sorted(correct_pos.items())},
        "accuracy_by_correct_presentation_position": {str(k): {"correct": v[0], "n": v[1], "accuracy": (v[0] / v[1]) if v[1] else None} for k, v in sorted(acc_by_gold_pos.items())},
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
                **{k: r[k] for k in ["run_seed", "task_index", "task_key", "dataset", "task_id", "policy", "candidate", "review", "reason", "p_top1", "top1_candidate", "sc_winner", "sc_support"]},
                "candidate_correct": task_opt(tasks_by_index, r["task_index"], r["candidate"])["is_correct"],
                "top1_correct": task_opt(tasks_by_index, r["task_index"], r["top1_candidate"])["is_correct"],
            })
    cost = {
        "per_run": {str(k): {kk: vv for kk, vv in v.items() if kk != "pipelines"} for k, v in metas.items()},
        "note": "Self-consistency draws K=5 letters from the same final-token distribution; no extra transformer forwards were used. Physical cost measured here is a lower bound for a full-generation SC pipeline.",
    }
    (outdir / "cost.json").write_text(json.dumps(cost, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "gate_audit.json").write_text(json.dumps({
        "gate": "visible unit test execution only; no model answer used",
        "visible_test_executions_unique": sum(r["gate_executed_unique_n"] for r in records),
        "gate_top1_pass_count": sum(r["gate_top1_pass"] for r in records),
        "gate_sc_pass_count": sum(r["gate_sc_pass"] for r in records),
        "gate_consistency_with_build": sum(r["gate_top1_detail"]["consistent"] + r["gate_sc_detail"]["consistent"] for r in records),
        "gate_consistency_total": 2 * len(records),
        "gate_timeout_or_error_top1": sum(r["gate_top1_detail"]["status"] != "ok" for r in records),
        "gate_timeout_or_error_sc": sum(r["gate_sc_detail"]["status"] != "ok" for r in records),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({p: {"coverage": pooled[p]["coverage"], "precision": pooled[p]["precision"], "review_n": pooled[p]["review_n"]} for p in pooled}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
