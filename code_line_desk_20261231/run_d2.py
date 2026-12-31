# -*- coding: utf-8 -*-
"""T6 D2: split arithmetic vs gate mechanism on frozen ClassEval data.

Stage 1 rebuilds per-method outcomes by running all frozen tests once per
candidate (fallback to isolated per-method subprocesses when needed).  It then
validates reconstruction against the frozen public/private labels before
computing random-split leak rates and exact hypergeometric predictions.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common_t6 import (  # noqa: E402
    BASE,
    HERE,
    INPUT_HASHES,
    load_labels,
    load_pools,
    load_records,
    load_tasks,
    sha256_file,
    task_classes,
    verify_inputs,
    write_json,
)

PY = sys.executable
RUNNER = HERE / "run_all_tests.py"
WORK = HERE / "workdirs" / "d2"
PYTHON = "python"
NONFAIL = {"pass", "skip", "expected_failure"}
P_SPECS = [
    ("0.25", 1, 4),
    ("1/3", 1, 3),
    ("0.5", 1, 2),
    ("2/3", 2, 3),
]
SPLIT_SEEDS = list(range(20270106, 20270126))
MAX_WORKERS = 8
FULL_TIMEOUT = 120
SINGLE_TIMEOUT = 60


def method_key(m):
    return f"{m['test_class']}.{m['test_method']}"


def build_source(task: dict, code: str) -> str:
    imports = "\n".join(task.get("imports") or [])
    return (
        "# -*- coding: utf-8 -*-\n"
        + imports
        + "\n\n# ---- candidate code (do not modify) ----\n"
        + code
        + "\n\n# ---- frozen ClassEval tests (do not modify) ----\n"
        + task["test_code"]
        + "\n"
    )


def clean_dir(path: Path) -> None:
    resolved = path.resolve()
    base = WORK.resolve()
    # On Windows, Path.resolve() may prepend the extended-length prefix
    # (\\?\) for long paths, while WORK.resolve() may not have it. Compare
    # normalized strings after stripping that prefix; only the construction
    # below (under WORK) is allowed.
    norm = lambda p: os.path.normcase(str(p).replace("\\\\?\\", ""))
    base_s = norm(base)
    res_s = norm(resolved)
    if not (res_s == base_s or res_s.startswith(base_s + os.sep)):
        raise RuntimeError(f"refusing to clean outside T6 workdir: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved)
    resolved.mkdir(parents=True, exist_ok=True)


def run_subprocess(candidate_path: Path, methods: list[list[str]], timeout: int, cwd: Path) -> dict:
    env = {
        "SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"),
        "PATH": os.environ.get("PATH", r"C:\Windows\System32"),
        "TEMP": str(cwd),
        "TMP": str(cwd),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    cmd = [
        PY, "-I", "-B", str(RUNNER), str(candidate_path),
        json.dumps(methods, ensure_ascii=False),
    ]
    t0 = time.time()
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
        td = False
        rc = proc.returncode
        stdout = proc.stdout
        stderr = proc.stderr
    except subprocess.TimeoutExpired as exc:
        td = True
        rc = None
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
    payload = None
    for line in stdout.splitlines():
        if line.startswith("__T6_RESULT__"):
            try:
                payload = json.loads(line[len("__T6_RESULT__"):])
            except Exception:
                payload = None
    return {
        "payload": payload,
        "timed_out": td,
        "returncode": rc,
        "elapsed": round(time.time() - t0, 3),
        "stderr_tail": stderr[-1200:],
        "stdout_tail": stdout[-1200:],
    }


def run_candidate(task: dict, ci: int, code: str) -> dict:
    methods = [[m["test_class"], m["test_method"]] for m in task["test_methods"]]
    all_keys = [method_key(m) for m in task["test_methods"]]
    wd = WORK / f"full_t{task['task_index']:03d}_c{ci}"
    clean_dir(wd)
    src = build_source(task, code)
    script = wd / "candidate_under_test.py"
    script.write_text(src, encoding="utf-8")
    res = run_subprocess(script, methods, FULL_TIMEOUT, wd)
    payload = res["payload"]
    statuses = {}
    fallback_reason = None
    if res["timed_out"]:
        fallback_reason = "full_suite_timeout"
    elif payload is None:
        fallback_reason = "no_runner_marker"
    else:
        statuses = dict(payload.get("outcomes") or {})
        if any(k not in statuses for k in all_keys) or any(s == "running" for s in statuses.values()):
            fallback_reason = "missing_or_unfinished_method_outcomes"

    fallback = False
    if fallback_reason is not None:
        # Pre-registered fallback: one fresh subprocess per method.
        fallback = True
        statuses = {}
        for mi, (cls_name, meth_name) in enumerate(methods):
            key = f"{cls_name}.{meth_name}"
            wd2 = WORK / f"single_t{task['task_index']:03d}_c{ci}_m{mi:02d}"
            clean_dir(wd2)
            script2 = wd2 / "candidate_under_test.py"
            script2.write_text(src, encoding="utf-8")
            r2 = run_subprocess(script2, [[cls_name, meth_name]], SINGLE_TIMEOUT, wd2)
            if r2["timed_out"]:
                statuses[key] = "fail"
            elif r2["payload"] is None:
                # Import/runner failure for this isolated method: candidate failure.
                statuses[key] = "fail"
            else:
                statuses[key] = (r2["payload"].get("outcomes") or {}).get(key, "fail")
    # Normalize unexpected statuses conservatively.
    for key in all_keys:
        if key not in statuses:
            statuses[key] = "fail"
    return {
        "task_id": task["task_id"], "task_index": task["task_index"], "candidate_index": ci,
        "method_keys": all_keys, "outcomes": {k: statuses[k] for k in all_keys},
        "fallback": fallback, "fallback_reason": fallback_reason,
        "full_elapsed": res["elapsed"], "full_timed_out": res["timed_out"],
    }


def label_from_outcomes(cand: dict, task: dict, side: str) -> str:
    keys = [method_key(m) for m in task["test_methods"] if m["side"] == side]
    statuses = cand["outcomes"]
    return "pass" if all(statuses[k] in NONFAIL for k in keys) else "fail"


def load_candidates() -> tuple[dict, dict, list[dict]]:
    tasks = {t["task_id"]: t for t in load_tasks()}
    pools = {p["task_id"]: p for p in load_pools()}
    labels = load_labels()
    cands = []
    for tid, task in tasks.items():
        pool = pools[tid]
        for ci, opt in enumerate(pool["options"]):
            cands.append({
                "task_id": tid, "task_index": task["task_index"], "candidate_index": ci,
                "code": opt["code"], "generator_model": opt["generator_model"],
                "labels_frozen": labels[(tid, ci)],
            })
    return tasks, pools, cands


def main() -> None:
    t_start = time.time()
    verify_inputs()
    if not (HERE / "PROTOCOL_20261231.md").exists():
        raise SystemExit("T6 protocol missing")
    protocol_sha = sha256_file(HERE / "PROTOCOL_20261231.md")
    if protocol_sha != "9f28f6af3553cc68fe02267b5bafd9ec830909745bfbe1dd5322c6d595d1ed86":
        raise SystemExit(f"protocol hash changed: {protocol_sha}")
    tasks, pools, cands = load_candidates()
    if len(cands) != 257 or len(tasks) != 87:
        raise SystemExit(f"unexpected counts: tasks={len(tasks)} candidates={len(cands)}")

    print(f"Starting per-method test reconstruction for {len(cands)} candidates...", flush=True)
    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        fut = {ex.submit(run_candidate, tasks[c["task_id"]], c["candidate_index"], c["code"]): c for c in cands}
        done = 0
        for f in as_completed(fut):
            c = fut[f]
            try:
                r = f.result()
            except Exception as exc:  # noqa: BLE001
                r = {
                    "task_id": c["task_id"], "task_index": c["task_index"], "candidate_index": c["candidate_index"],
                    "method_keys": [method_key(m) for m in tasks[c["task_id"]]["test_methods"]],
                    "outcomes": {method_key(m): "fail" for m in tasks[c["task_id"]]["test_methods"]},
                    "fallback": False, "fallback_reason": f"worker_error: {type(exc).__name__}: {exc}",
                    "full_elapsed": None, "full_timed_out": None,
                }
            results.append(r)
            done += 1
            if done % 25 == 0 or done == len(cands):
                print(f"  {done}/{len(cands)} candidates, elapsed {time.time()-t_start:.1f}s", flush=True)
    results.sort(key=lambda r: (r["task_index"], r["candidate_index"]))

    # Reconstruct frozen public/private labels from per-method outcomes.
    mismatch = []
    for c in cands:
        r = next(x for x in results if x["task_id"] == c["task_id"] and x["candidate_index"] == c["candidate_index"])
        task = tasks[c["task_id"]]
        r["label_public_rebuilt"] = label_from_outcomes(r, task, "public")
        r["label_private_rebuilt"] = label_from_outcomes(r, task, "private")
        fr = c["labels_frozen"]
        if r["label_public_rebuilt"] != fr["public"] or r["label_private_rebuilt"] != fr["private"]:
            mismatch.append({
                "task_id": c["task_id"], "candidate_index": c["candidate_index"],
                "frozen_public": fr["public"], "frozen_private": fr["private"],
                "rebuilt_public": r["label_public_rebuilt"], "rebuilt_private": r["label_private_rebuilt"],
            })
    outcome_payload = {
        "analysis": "T6_D2_per_method_outcomes",
        "protocol_sha256": protocol_sha,
        "n_tasks": len(tasks), "n_candidates": len(results),
        "total_candidate_method_cells": sum(len(r["outcomes"]) for r in results),
        "n_fallback_candidates": sum(r["fallback"] for r in results),
        "fallback_reasons": dict(Counter(r["fallback_reason"] for r in results if r["fallback_reason"])),
        "label_rebuild_mismatches": mismatch,
        "candidates": results,
    }
    write_json(HERE / "D2_method_outcomes.json", outcome_payload)
    print(f"Reconstructed labels: mismatches={len(mismatch)} fallback={outcome_payload['n_fallback_candidates']}", flush=True)
    if mismatch:
        print("MISMATCHES: stopping before split arithmetic (protocol requires exact reconstruction).", flush=True)
        raise SystemExit(2)

    # label consistency summary
    print("All 257 candidates reproduced both frozen labels; continuing to split arithmetic.", flush=True)
    cand_by_key = {(c["task_id"], c["candidate_index"]): c for c in cands}
    out_by_key = {(r["task_id"], r["candidate_index"]): r for r in results}
    task_methods = {tid: t["test_methods"] for tid, t in tasks.items()}
    by_task = {tid: [] for tid in tasks}
    for c in cands:
        by_task[c["task_id"]].append(c["candidate_index"])

    # Precompute failing method index sets per candidate.
    fail_sets = {}
    n_methods_by_task = {}
    for tid, task in tasks.items():
        keys = [method_key(m) for m in task["test_methods"]]
        n_methods_by_task[tid] = len(keys)
        for ci in by_task[tid]:
            statuses = out_by_key[(tid, ci)]["outcomes"]
            fs = frozenset(i for i, k in enumerate(keys) if statuses[k] not in NONFAIL)
            fail_sets[(tid, ci)] = fs

    # Selection attempt weights per selector candidate (top1 counts).
    records = {m: load_records(m) for m in ("deepseek-v4-pro", "deepseek-flash")}
    attempt_weights = {}
    for model, recs in records.items():
        w = Counter((r["task_id"], r["top1_candidate"]) for r in recs)
        attempt_weights[model] = w
    for model, w in attempt_weights.items():
        if sum(w.values()) != 771:
            raise SystemExit(f"attempt weights do not sum to 771 for {model}")

    # Observed random splits.
    split_rows = []
    observed = {label: [] for label, _, _ in P_SPECS}
    observed_attempts = {model: {label: [] for label, _, _ in P_SPECS} for model in records}
    for label, num, den in P_SPECS:
        for split_seed in SPLIT_SEEDS:
            leak_candidate_total = 0
            leak_attempt_total = {model: 0 for model in records}
            for tid, task in tasks.items():
                n = n_methods_by_task[tid]
                k = max(2, (num * n) // den)
                if k >= n:
                    raise SystemExit(f"invalid k for {tid}: n={n}, k={k}, p={label}")
                seed_int = int.from_bytes(
                    hashlib.sha256(f"classeval-d2|{split_seed}|{tid}".encode("utf-8")).digest()[:8], "big"
                )
                public_idx = frozenset(random.Random(seed_int).sample(range(n), k))
                for ci in by_task[tid]:
                    fs = fail_sets[(tid, ci)]
                    # leak: some failing method exists but none is in public
                    leak = bool(fs) and len(fs & public_idx) == 0
                    if leak:
                        leak_candidate_total += 1
                        for model in records:
                            leak_attempt_total[model] += attempt_weights[model].get((tid, ci), 0)
            observed[label].append(leak_candidate_total / 257)
            row = {
                "p": label, "split_seed": split_seed,
                "candidate_leak_num": leak_candidate_total, "candidate_leak_den": 257,
                "candidate_leak_rate": leak_candidate_total / 257,
            }
            for model in records:
                observed_attempts[model][label].append(leak_attempt_total[model] / 771)
                row[f"{model}_leak_num"] = leak_attempt_total[model]
                row[f"{model}_leak_den"] = 771
                row[f"{model}_leak_rate"] = leak_attempt_total[model] / 771
            split_rows.append(row)

    # Exact hypergeometric expectations/variances for each p.
    def comb_prob(n, k, f_or_failset_size):
        if k > n - f_or_failset_size:
            return 0.0
        return math.comb(n - f_or_failset_size, k) / math.comb(n, k)

    p_results = {}
    for label, num, den in P_SPECS:
        expected_by_candidate = {}
        var_singles = {}
        cov_pairs = {}
        for tid, task in tasks.items():
            n = n_methods_by_task[tid]
            k = max(2, (num * n) // den)
            cis = by_task[tid]
            for ci in cis:
                fs = fail_sets[(tid, ci)]
                f = len(fs)
                p = comb_prob(n, k, f) if f > 0 else 0.0
                expected_by_candidate[(tid, ci)] = p
                var_singles[(tid, ci)] = p * (1 - p)
            for a in range(len(cis)):
                for b in range(a + 1, len(cis)):
                    i, j = cis[a], cis[b]
                    fi, fj = fail_sets[(tid, i)], fail_sets[(tid, j)]
                    if len(fi) == 0 or len(fj) == 0:
                        cov = 0.0
                    else:
                        union = len(fi | fj)
                        pij = comb_prob(n, k, union)
                        cov = pij - expected_by_candidate[(tid, i)] * expected_by_candidate[(tid, j)]
                    cov_pairs[(tid, i, j)] = cov
        E_total = sum(expected_by_candidate.values())
        var_total = sum(var_singles.values()) + 2 * sum(cov_pairs.values())
        E_frac = E_total / 257
        se_mean20 = math.sqrt(var_total) / (257 * math.sqrt(20))
        lo, hi = E_frac - 1.96 * se_mean20, E_frac + 1.96 * se_mean20
        obs = sum(observed[label]) / len(observed[label])
        pobj = {
            "p": label, "k_rule": f"max(2, floor({num}/{den} * n_i))",
            "observed_leak_mean": obs,
            "observed_leak_min": min(observed[label]),
            "observed_leak_max": max(observed[label]),
            "expected_leak": E_frac,
            "prediction_interval_95_normal": [lo, hi],
            "inside_prediction_interval": bool(lo <= obs <= hi),
            "observed_minus_expected": obs - E_frac,
            "expected_leak_num_equivalent": E_total,
            "var_single_split_total_leaks": var_total,
            "n_seeds": len(SPLIT_SEEDS),
            "attempt_level": {},
        }
        for model in records:
            weights = attempt_weights[model]
            E_att_total = sum(weights.get((tid, ci), 0) * expected_by_candidate[(tid, ci)]
                              for tid in tasks for ci in by_task[tid])
            var_att_total = 0.0
            for tid in tasks:
                for ci in by_task[tid]:
                    a = weights.get((tid, ci), 0)
                    var_att_total += (a ** 2) * var_singles[(tid, ci)]
                cis = by_task[tid]
                for x in range(len(cis)):
                    for y in range(x + 1, len(cis)):
                        i, j = cis[x], cis[y]
                        a = weights.get((tid, i), 0)
                        b = weights.get((tid, j), 0)
                        var_att_total += 2 * a * b * cov_pairs[(tid, i, j)]
            E_att_frac = E_att_total / 771
            se_att = math.sqrt(var_att_total) / (771 * math.sqrt(20))
            obs_att = sum(observed_attempts[model][label]) / len(observed_attempts[model][label])
            pobj["attempt_level"][model] = {
                "observed_leak_mean": obs_att,
                "observed_leak_min": min(observed_attempts[model][label]),
                "observed_leak_max": max(observed_attempts[model][label]),
                "expected_leak": E_att_frac,
                "prediction_interval_95_normal": [E_att_frac - 1.96 * se_att, E_att_frac + 1.96 * se_att],
                "inside_prediction_interval": bool(
                    E_att_frac - 1.96 * se_att <= obs_att <= E_att_frac + 1.96 * se_att
                ),
            }
        p_results[label] = pobj

    all_inside = all(x["inside_prediction_interval"] for x in p_results.values())
    d2_verdict = {
        "supported_compatibility": bool(all_inside),
        "statement": (
            "本次数据与‘gate leak 主要由测试抽样算术解释’相容（四个 p 的观测均值都在 95% 预测区间内）"
            if all_inside else
            "不支持/无法仅用测试抽样算术解释（至少一个 p 的观测均值在 95% 预测区间外）"
        ),
        "note": "描述性相容性检验，不证明算术是唯一原因；区间为正态近似。",
    }
    # Frozen original hash-based split reference.
    frozen_leak = [0, 0, 0, 0]
    by_key = labels = load_labels()
    c_pass_priv_fail = 0
    for (tid, ci), row in by_key.items():
        if row["public"] == "pass" and row["private"] == "fail":
            c_pass_priv_fail += 1
    frozen_attempt_leak = {}
    for model, recs in records.items():
        n = sum(1 for r in recs if by_key[(r["task_id"], r["top1_candidate"])]["public"] == "pass"
                and by_key[(r["task_id"], r["top1_candidate"])]["private"] == "fail")
        frozen_attempt_leak[model] = {"num": n, "den": 771}
    frozen_ref = {
        "candidate_leak_num": c_pass_priv_fail, "candidate_leak_den": 257,
        "candidate_leak_rate": c_pass_priv_fail / 257,
        "attempt_leak": frozen_attempt_leak,
        "note": "original deterministic hash split; reference only, not one of the 20 random seeds",
    }

    # CSV for split metrics
    csv_path = HERE / "D2_split_metrics.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(split_rows[0].keys()))
        w.writeheader(); w.writerows(split_rows)

    summary = {
        "analysis": "T6_D2_split_arithmetic",
        "status": "DONE",
        "protocol_sha256": protocol_sha,
        "n_tasks": 87, "n_candidates": 257, "n_test_methods_total": sum(len(t["test_methods"]) for t in tasks.values()),
        "n_candidate_method_cells": outcome_payload["total_candidate_method_cells"],
        "splits": [
            {"p": label, "k_rule": f"max(2, floor({num}/{den} * n_i))", "seeds": SPLIT_SEEDS, "n_seeds": 20}
            for label, num, den in P_SPECS
        ],
        "method_outcome_source": {
            "primary": "one full-suite subprocess per candidate; pre-specified fallback to isolated per-method subprocesses where needed",
            "fallback_candidates": outcome_payload["n_fallback_candidates"],
            "fallback_reasons": outcome_payload["fallback_reasons"],
        },
        "label_reconstruction": {
            "n_candidates": 257,
            "mismatches": len(mismatch),
            "all_public_private_match": len(mismatch) == 0,
            "mismatch_items": mismatch,
        },
        "primary_metric": "candidate-level leak fraction among all 257 candidates; 20-seed mean; primary denominator 257",
        "prediction_interval_method": "exact hypergeometric mean/variance with within-task covariance for shared public subsets; normal-approx 95% interval for the mean of 20 independent splits",
        "results_by_p": p_results,
        "d2_verdict": d2_verdict,
        "frozen_original_split_reference": frozen_ref,
        "limitations": [
            "Per-method labels were reconstructed from a full-suite run per candidate; if tests interact/order-depend, D2 assumption may fail despite matching frozen group labels.",
            "Prediction interval is a normal approximation using exact moments; it is a compatibility check, not a confirmatory test.",
            "The 20 deterministic seeds are treated as random split draws; no field/user sample was used.",
            "D3 was not run; top1-top2 logprob median cannot establish that position preference is an artifact.",
        ],
        "sources": {
            "tasks": "classeval_fresh_holdout_20261230/data/classeval_tasks_87.json",
            "pools": "classeval_fresh_holdout_20261230/results/candidate_pools.json",
            "labels": "classeval_fresh_holdout_20261230/results/candidate_labels.csv",
            "selection_records": "classeval_fresh_holdout_20261230/results/selection/*/records_all.json"
        },
        "runtime_seconds": round(time.time() - t_start, 1),
    }
    write_json(HERE / "D2_summary.json", summary)

    lines = [
        "# T6 D2：测试切分算术 vs 门机制",
        "",
        "**状态：** DONE（旧数据零新增 API；post hoc desk analysis）。",
        "**协议：** `PROTOCOL_20261231.md`，协议 SHA-256 `9f28f6af3553cc68fe02267b5bafd9ec830909745bfbe1dd5322c6d595d1ed86`。",
        "**范围：** ClassEval 87 题、257 候选、每选择器 771 条冻结选择记录；逐方法重建后验证与冻结标签 0 不一致。",
        "",
        "## 逐方法重建",
        "",
        f"- 逐方法单元：**{outcome_payload['total_candidate_method_cells']}** 个（候选 × 测试方法）；完整套件主运行 + 预注册逐方法 fallback。",
        f"- 需要 fallback 的候选：**{outcome_payload['n_fallback_candidates']}**；原因：{outcome_payload['fallback_reasons'] or '无'}。",
        f"- 用逐方法状态重建原 public/private 标签：**{257-len(mismatch)}/257 候选两侧全部一致**，不一致 {len(mismatch)} 条。",
        "- 与 `candidate_labels.csv` 的 public/private 逐候选核对；重建一致后才进入切分算术。",
        "",
        "## 结果（候选级主指标；分母 257）",
        "",
        "| p | 观测均值（20 seeds） | 观测 min–max | 理论预期 | 95% 预测区间（正态近似） | 是否在区间内 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for label, _, _ in P_SPECS:
        x = p_results[label]
        lo, hi = x["prediction_interval_95_normal"]
        lines.append(
            f"| {label} | {x['observed_leak_mean']*100:.2f}% | {x['observed_leak_min']*100:.2f}–{x['observed_leak_max']*100:.2f}% | {x['expected_leak']*100:.2f}% | {lo*100:.2f}–{hi*100:.2f}% | {'是' if x['inside_prediction_interval'] else '否'} |"
        )
    lines += [
        "",
        f"**D2 判定：** {d2_verdict['statement']}",
        "",
        "> 预测区间来自固定总量/每候选失败方法数的超几何均值/方差（同题候选共享 public 集，协方差已计入），再对 20 个种子的均值作正态近似；不是置信区间，也不是确认性检验。",
        "",
        "## 冻结原切分的参考（不是 20 个随机 seed 之一）",
        "",
        f"- 候选级 public pass/private fail：**{frozen_ref['candidate_leak_num']}/{frozen_ref['candidate_leak_den']} = {frozen_ref['candidate_leak_rate']*100:.2f}%**。",
        f"- 选后尝试级：V4-Pro **{frozen_ref['attempt_leak']['deepseek-v4-pro']['num']}/771**，Flash **{frozen_ref['attempt_leak']['deepseek-flash']['num']}/771**。",
        "",
        "## 次要：冻结 top-1 选择的尝试级随机切分（描述，不改判定）",
        "",
        "| p | 模型 | 观测均值 | 理论预期 | 95% 预测区间 | 是否在区间内 |",
        "|---|---|---:|---:|---:|---|",
    ]
    for label, _, _ in P_SPECS:
        for model in records:
            a = p_results[label]["attempt_level"][model]
            lo, hi = a["prediction_interval_95_normal"]
            lines.append(f"| {label} | {model} | {a['observed_leak_mean']*100:.2f}% | {a['expected_leak']*100:.2f}% | {lo*100:.2f}–{hi*100:.2f}% | {'是' if a['inside_prediction_interval'] else '否'} |")
    lines += [
        "",
        "## 限制和失败清单",
        "",
        f"- fallback 原因清单：{outcome_payload['fallback_reasons'] or '无'}；逐方法重建与冻结标签不一致：{len(mismatch)} 条。",
        "- 逐方法状态来自每个候选一次完整测试套件运行（或预注册 fallback）；若测试之间有顺序/状态交互，这个定义仍可能有局限；它与原冻结组标签完全一致只说明在这组切分上一致。",
        "- 主结论仅针对候选级；尝试级为次要描述。D2 不把 20 个 seed 当做独立题目。",
        "- 不做 D3：top1−top2 logprob 中位数不能推出位置偏好是伪影。",
        "- 本分析是 post hoc，不是确认性实验；不调用模型/嵌入 API，不修改旧文件。",
        "",
        "**原始数据/结果：** `D2_method_outcomes.json`、`D2_split_metrics.csv`、`D2_summary.json`；`D2_split_metrics.csv` 含每个 p×seed 的分子/分母。",
    ]
    (HERE / "D2.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "DONE",
        "mismatches": len(mismatch),
        "fallback_candidates": outcome_payload["n_fallback_candidates"],
        "d2_verdict": d2_verdict,
        "p_results": {k: {"obs": v["observed_leak_mean"], "exp": v["expected_leak"], "inside": v["inside_prediction_interval"]} for k, v in p_results.items()},
        "runtime_seconds": summary["runtime_seconds"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
