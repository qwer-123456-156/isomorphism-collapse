"""V1 interface-layer synthetic simulation (independent, no real Douyin data).

INTERNAL-FAR STOP GATE VARIANT, created 2026-12-24 (review follow-up).
The frozen original is v1_interface_sim/run_v1_interface_sim.py. This variant
keeps its data, seeds and old all-attempt FAR gate, and adds a safety gate on
false_accepts / invalid_attempts > 5% once at least 20 pseudo attempts exist.

This is a *synthetic cost/call model* built around the V1 verification-cost
equations from the repository.  It asks whether, for an N-node homogeneous
isomorphism cluster under one FIFO scheduler, a certificate verifier plus
challenge checks stays polynomial while exhaustive candidate search grows
exponentially.

Important: this is not a wall-clock benchmark of a production verifier.
Validation "seconds" are converted from V1 normalized operation steps at a
nominal synthetic clock of 1,000,000 steps/second.  No real Douyin data is read
or written and no file in the upstream repository is modified.
"""

from __future__ import annotations

import csv
import json
import math
import time
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results_internal_far"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Experiment configuration
# ---------------------------------------------------------------------------
N_LIST = [16, 32, 64, 192]
H_LIST = [0.5, 0.8, 0.95, 0.99]
NOISE_LIST = [0.0, 0.05]
PSEUDO_LIST = [0.0, 0.05]

SEED = 20261216
DIM = 96
REPLICATES = 64                  # independent N-node graphs per parameter group
CHALLENGE_CHECKS = 4             # k=4 follows the V2 real-data validation default
P_GENUINE_CHECK = 0.998          # per-check pass probability for a true mapping
P_PSEUDO_CHECK = 0.80            # per-check pass probability for a pseudo-isomorphic mapping
CHECK_COST = 128.0               # normalized operation steps per challenge check

# V1 cost model constants (read from the public source, copied here rather than
# importing/altering the repo at runtime).
C0 = 32.0
C1 = 4.0
KAPPA = 0.25
H0 = 0.35

STEPS_PER_SECOND = 1_000_000.0   # synthetic clock, NOT measured wall-clock speed
TIMEOUT_SECONDS = 60.0
TIMEOUT_STEPS = TIMEOUT_SECONDS * STEPS_PER_SECOND
FAR_STOP_THRESHOLD = 0.05
FAR_CHECK_MIN_ATTEMPTS = 200
FAR_INTERNAL_STOP_THRESHOLD = 0.05
FAR_INTERNAL_MIN_INVALID = 20


@dataclass
class MethodMetrics:
    attempted: int
    completed: int
    timeouts: int
    timeout_rate: float
    accepted: int
    true_accepts: int
    false_accepts: int
    valid_attempts: int
    invalid_attempts: int
    false_accept_rate: float
    conditional_false_accept_rate: float
    false_accept_rate_among_invalid: float
    false_reject_rate: float
    validation_steps_median: float | None
    validation_steps_mean: float | None
    validation_steps_p95: float | None
    seconds_median: float | None
    seconds_mean: float | None
    seconds_p95: float | None
    time_average_seconds: float | None
    seconds_median_completed: float | None
    seconds_mean_completed: float | None
    calls_median: float | None
    calls_mean: float | None
    total_seconds: float
    total_steps: float
    stop_reason: str | None


def make_node_observations(rng: np.random.Generator, n: int, h: float,
                           noise: float, pseudo_rate: float):
    """Generate N synthetic node observations.

    A shared unit template represents the target schema.  A clean node is
    constructed at exact cosine h to that template (or near h when random
    orthogonal vectors happen to be slightly noisy).  With probability
    pseudo_rate the node is pseudo-isomorphic: its observable vector still
    looks like the template but its latent schema is different.  Noise is
    coordinate-wise Gaussian sigma in {0, 0.05} in 96-D, following the V2
    jitter convention.
    """
    c = rng.normal(size=DIM)
    c /= np.linalg.norm(c)
    # Draw orthogonal directions around c.
    z = rng.normal(size=(n, DIM))
    z -= (z @ c)[:, None] * c[None, :]
    z /= np.maximum(np.linalg.norm(z, axis=1, keepdims=True), 1e-12)
    clean = h * c[None, :] + math.sqrt(max(0.0, 1.0 - h * h)) * z
    if noise > 0:
        obs = clean + noise * rng.normal(size=(n, DIM))
        obs /= np.maximum(np.linalg.norm(obs, axis=1, keepdims=True), 1e-12)
    else:
        obs = clean
    s_obs = np.clip(obs @ c, -1.0, 1.0)
    # Keep the model in the positive-similarity region.  (Rare, but can occur
    # for h=0.5 with 5% coordinate noise.)
    s_obs = np.maximum(s_obs, 0.05)
    pseudo = rng.random(n) < pseudo_rate
    return s_obs, pseudo


def v1_brute_steps_seconds(n: int, s: np.ndarray):
    """V1 exhaustive search cost, normalized steps and synthetic seconds."""
    q = np.clip(1.0 - s, 0.0, 1.5)
    exponent = H0 * n * q
    # Cap exponent at 60 in the same way as the V1 code; beyond that the
    # result is far above any possible 60 s budget anyway.
    t_search = C0 + C1 * n + n * n * np.exp2(np.minimum(exponent, 60.0))
    return t_search, exponent, q


def v1_verifier_steps(n: int, s: np.ndarray, challenge_checks: int):
    """V1 polynomial mapping check plus k challenge checks."""
    q = np.clip(1.0 - s, 0.0, 1.5)
    t_map = C0 + C1 * n + n * n * (1.0 + KAPPA * q) + challenge_checks * CHECK_COST
    return t_map, q


def brute_candidate_calls(n: int, s: np.ndarray):
    """Number of candidate mappings enumerated / checker calls for brute force.

    V1 sizes the residual alignment search space as 2^(H0*n*(1-s)); we round
    it to at least one candidate.  The number is a model-derived estimate, not
    a counted oracle trace in a real graph implementation.
    """
    q = np.clip(1.0 - s, 0.0, 1.5)
    return np.maximum(1.0, np.ceil(np.exp2(np.minimum(H0 * n * q, 60.0))))


def run_method_cell(nodes_s, nodes_pseudo, n: int, method: str,
                    seed: int) -> tuple[MethodMetrics, list[dict]]:
    """Run one method cell under one FIFO scheduler, stopping on faults.

    Each node in the conceptual sequence is one independent verification.
    A new 60-second budget applies per verification; a single >60 s validation
    stops this method cell.  FAR is checked every 20 attempts after at least
    200 attempted validations; a rate >5% also stops the cell.  The higher
    minimum avoids stopping on a single chance pseudo-isomorphic acceptance
    in a tiny sample.
    """
    rng = np.random.default_rng(seed)
    total_nodes = len(nodes_s)
    attempt_rows = []
    accepted = []
    false_accept = []
    timeout = []

    # A method cell's order is a single deterministic FIFO walk over the N
    # nodes of each replicate.  We stop immediately on a timeout.  Each node
    # gets one fixed challenge outcome; both methods see the same node stream.
    # Independent challenge outcomes for each node.
    rga = rng.random(total_nodes)
    challenge_accept_verifier = np.where(
        nodes_pseudo,
        rga < (P_PSEUDO_CHECK ** CHALLENGE_CHECKS),
        rga < (P_GENUINE_CHECK ** CHALLENGE_CHECKS),
    )

    if method == "brute_force":
        t_steps, exponent, q = v1_brute_steps_seconds(n, nodes_s)
        calls = brute_candidate_calls(n, nodes_s)
        # A true mapping is accepted; a pseudo-isomorphic claim is rejected by
        # the exhaustive exact constraint check.  Exact brute force has zero
        # false accept rate by construction in this synthetic model.
        outcome_accept = ~nodes_pseudo
    elif method == "verifier_challenge":
        t_steps, q = v1_verifier_steps(n, nodes_s, CHALLENGE_CHECKS)
        calls = np.full(total_nodes, 1.0 + CHALLENGE_CHECKS)  # one certificate check + k challenges
        outcome_accept = challenge_accept_verifier
    else:
        raise ValueError(method)

    t_seconds = t_steps / STEPS_PER_SECOND
    stop_reason = None

    for idx in range(total_nodes):
        is_timeout = bool(t_seconds[idx] > TIMEOUT_SECONDS)
        # Accepted includes the timeout flag excluded.
        is_accepted = bool((not is_timeout) and outcome_accept[idx])
        is_false = bool(is_accepted and nodes_pseudo[idx])
        attempt_rows.append({
            "index": idx,
            "replicate": idx // n,
            "node": idx % n,
            "s_obs": float(nodes_s[idx]),
            "pseudo": bool(nodes_pseudo[idx]),
            "timeout": is_timeout,
            "accepted": is_accepted,
            "false_accept": is_false,
            "steps": float(t_steps[idx]),
            "seconds": float(t_seconds[idx]),
            "calls": float(calls[idx]),
        })
        accepted.append(int(is_accepted))
        false_accept.append(int(is_false))
        timeout.append(int(is_timeout))

        if is_timeout:
            stop_reason = "single_timeout_gt_60s"
            break
        # Check FAR only after a minimal number of attempts, then every 20.
        attempted_so_far = len(attempt_rows)
        if attempted_so_far >= FAR_CHECK_MIN_ATTEMPTS and attempted_so_far % 20 == 0:
            far_now = sum(false_accept) / attempted_so_far
            if far_now > FAR_STOP_THRESHOLD:
                stop_reason = "false_accept_rate_gt_5pct"
                break
            invalid_so_far = int(np.sum(nodes_pseudo[:attempted_so_far]))
            if invalid_so_far >= FAR_INTERNAL_MIN_INVALID:
                internal_far_now = sum(false_accept) / invalid_so_far
                if internal_far_now > FAR_INTERNAL_STOP_THRESHOLD:
                    stop_reason = "false_accept_rate_among_invalid_gt_5pct"
                    break
    # Check the tail too, in case the final attempt count is not a multiple of 20.
    if stop_reason is None and len(attempt_rows) >= FAR_CHECK_MIN_ATTEMPTS:
        if (sum(false_accept) / len(attempt_rows)) > FAR_STOP_THRESHOLD:
            stop_reason = "false_accept_rate_gt_5pct"
    if stop_reason is None:
        invalid_so_far = int(np.sum(nodes_pseudo[:len(attempt_rows)]))
        if invalid_so_far >= FAR_INTERNAL_MIN_INVALID:
            if (sum(false_accept) / invalid_so_far) > FAR_INTERNAL_STOP_THRESHOLD:
                stop_reason = "false_accept_rate_among_invalid_gt_5pct"

    attempted = len(attempt_rows)
    accepted_arr = np.array(accepted, dtype=bool)
    false_arr = np.array(false_accept, dtype=bool)
    timeout_arr = np.array(timeout, dtype=bool)
    pseudo_attempted = nodes_pseudo[:attempted]
    valid_attempted = ~pseudo_attempted
    invalid_attempted = pseudo_attempted
    completed_mask = ~timeout_arr

    # For a timeout, the requested time is capped at 60s for descriptive
    # latency statistics; completed-only stats are also reported.
    seconds_for_stats = np.minimum(
        np.array([r["seconds"] for r in attempt_rows], dtype=float), TIMEOUT_SECONDS
    )
    steps_for_stats = np.array([r["steps"] for r in attempt_rows], dtype=float)
    calls_arr = np.array([r["calls"] for r in attempt_rows], dtype=float)
    seconds_completed = seconds_for_stats[completed_mask]

    n_acc = int(accepted_arr.sum())
    n_fa = int(false_arr.sum())
    n_valid = int(valid_attempted.sum())
    n_invalid = int(invalid_attempted.sum())
    far = n_fa / attempted if attempted else 0.0
    cfar = n_fa / n_acc if n_acc else 0.0
    far_invalid = n_fa / n_invalid if n_invalid else 0.0
    fr = int((valid_attempted & (~accepted_arr) & completed_mask).sum()) / n_valid if n_valid else 0.0

    m = MethodMetrics(
        attempted=attempted,
        completed=int(completed_mask.sum()),
        timeouts=int(timeout_arr.sum()),
        timeout_rate=float(timeout_arr.mean()) if attempted else 0.0,
        accepted=n_acc,
        true_accepts=n_acc - n_fa,
        false_accepts=n_fa,
        valid_attempts=n_valid,
        invalid_attempts=n_invalid,
        false_accept_rate=float(far),
        conditional_false_accept_rate=float(cfar),
        false_accept_rate_among_invalid=float(far_invalid),
        false_reject_rate=float(fr),
        validation_steps_median=float(np.median(steps_for_stats)) if attempted else None,
        validation_steps_mean=float(np.mean(steps_for_stats)) if attempted else None,
        validation_steps_p95=float(np.quantile(steps_for_stats, 0.95)) if attempted else None,
        seconds_median=float(np.median(seconds_for_stats)) if attempted else None,
        seconds_mean=float(np.mean(seconds_for_stats)) if attempted else None,
        seconds_p95=float(np.quantile(seconds_for_stats, 0.95)) if attempted else None,
        time_average_seconds=float(np.mean(seconds_for_stats)) if attempted else None,
        seconds_median_completed=float(np.median(seconds_completed)) if seconds_completed.size else None,
        seconds_mean_completed=float(np.mean(seconds_completed)) if seconds_completed.size else None,
        calls_median=float(np.median(calls_arr)) if attempted else None,
        calls_mean=float(np.mean(calls_arr)) if attempted else None,
        total_seconds=float(seconds_for_stats.sum()),
        total_steps=float(steps_for_stats.sum()),
        stop_reason=stop_reason,
    )
    return m, attempt_rows


def main():
    t0 = time.perf_counter()
    groups = []
    all_rows = []
    group_index = 0
    for n in N_LIST:
        for h in H_LIST:
            for noise in NOISE_LIST:
                for pseudo in PSEUDO_LIST:
                    group_id = f"N{n:03d}_h{h:.2f}_noise{noise:.2f}_pseudo{pseudo:.2f}"
                    rng = np.random.default_rng(SEED + group_index)
                    # Generate REPLICATES * n nodes once; both methods see same stream.
                    s_obs = []
                    pseudo_arr = []
                    for rep in range(REPLICATES):
                        s, p = make_node_observations(rng, n, h, noise, pseudo)
                        s_obs.append(s)
                        pseudo_arr.append(p)
                    s_all = np.concatenate(s_obs)
                    p_all = np.concatenate(pseudo_arr)

                    method_results = {}
                    for method in ("brute_force", "verifier_challenge"):
                        # Different RNG streams for challenge acceptance; seed derived
                        # from group id + method.
                        m, rows = run_method_cell(
                            s_all, p_all, n, method,
                            seed=SEED + 1000 + group_index,
                        )
                        method_results[method] = asdict(m)
                        for r in rows:
                            rr = {
                                "group_id": group_id, "N": n, "h": h,
                                "noise": noise, "pseudo": pseudo,
                                "method": method, **r,
                            }
                            all_rows.append(rr)
                    groups.append({
                        "group_id": group_id, "N": n, "h": h,
                        "noise": noise, "pseudo": pseudo,
                        "n_nodes": n, "replicates": REPLICATES,
                        "planned_verifications": int(n * REPLICATES),
                        "methods": method_results,
                    })
                    group_index += 1
                    print(group_id, "brute_stop=", method_results["brute_force"]["stop_reason"],
                          "verifier_stop=", method_results["verifier_challenge"]["stop_reason"], flush=True)

    elapsed = time.perf_counter() - t0

    # High-level summary without hiding stopped cells.
    def stop_counts(method):
        c = Counter()
        for g in groups:
            m = g["methods"][method]
            c[m["stop_reason"] or "completed"] += 1
        return dict(c)

    summary = {
        "n_groups": len(groups),
        "n_method_cells": len(groups) * 2,
        "method_stop_counts": {
            m: stop_counts(m) for m in ("brute_force", "verifier_challenge")
        },
        "far_stops": [
            {"group_id": g["group_id"], "method": m,
             "false_accept_rate": g["methods"][m]["false_accept_rate"],
             "conditional_false_accept_rate": g["methods"][m]["conditional_false_accept_rate"]}
            for g in groups for m in ("brute_force", "verifier_challenge")
            if g["methods"][m]["stop_reason"] == "false_accept_rate_gt_5pct"
        ],
        "internal_far_stops": [
            {"group_id": g["group_id"], "method": m,
             "attempted": g["methods"][m]["attempted"],
             "invalid_attempts": g["methods"][m]["invalid_attempts"],
             "false_accepts": g["methods"][m]["false_accepts"],
             "false_accept_rate_among_invalid": g["methods"][m]["false_accept_rate_among_invalid"]}
            for g in groups for m in ("brute_force", "verifier_challenge")
            if g["methods"][m]["stop_reason"] == "false_accept_rate_among_invalid_gt_5pct"
        ],
        "timeout_stops": [
            {"group_id": g["group_id"], "method": m,
             "attempted": g["methods"][m]["attempted"],
             "timeout_rate": g["methods"][m]["timeout_rate"]}
            for g in groups for m in ("brute_force", "verifier_challenge")
            if g["methods"][m]["stop_reason"] == "single_timeout_gt_60s"
        ],
    }
    for method in ("brute_force", "verifier_challenge"):
        cells = [g["methods"][method] for g in groups]
        att = sum(c["attempted"] for c in cells)
        fa = sum(c["false_accepts"] for c in cells)
        acc = sum(c["accepted"] for c in cells)
        inv = sum(c["invalid_attempts"] for c in cells)
        summary.setdefault("overall_by_method", {})[method] = {
            "attempted": att,
            "completed_cells": sum(c["stop_reason"] is None for c in cells),
            "timeout_stopped_cells": sum(c["stop_reason"] == "single_timeout_gt_60s" for c in cells),
            "far_stopped_cells": sum(c["stop_reason"] == "false_accept_rate_gt_5pct" for c in cells),
            "internal_far_stopped_cells": sum(c["stop_reason"] == "false_accept_rate_among_invalid_gt_5pct" for c in cells),
            "false_accepts": fa,
            "accepted": acc,
            "invalid_attempts": inv,
            "false_accept_rate": fa / att if att else 0.0,
            "conditional_false_accept_rate": fa / acc if acc else 0.0,
            "false_accept_rate_among_invalid": fa / inv if inv else 0.0,
            "max_group_false_accept_rate": max(c["false_accept_rate"] for c in cells),
            "max_group_conditional_false_accept_rate": max(c["conditional_false_accept_rate"] for c in cells),
        }
    summary["verifier_by_pseudo"] = {}
    for pseudo in PSEUDO_LIST:
        cells = [g["methods"]["verifier_challenge"] for g in groups if g["pseudo"] == pseudo]
        att = sum(c["attempted"] for c in cells)
        fa = sum(c["false_accepts"] for c in cells)
        acc = sum(c["accepted"] for c in cells)
        inv = sum(c["invalid_attempts"] for c in cells)
        summary["verifier_by_pseudo"][str(pseudo)] = {
            "attempted": att, "false_accepts": fa, "accepted": acc,
            "invalid_attempts": inv,
            "false_accept_rate": fa / att if att else 0.0,
            "conditional_false_accept_rate": fa / acc if acc else 0.0,
            "false_accept_rate_among_invalid": fa / inv if inv else 0.0,
        }

    # Compact comparison for the clean ablation (noise=0, pseudo=0) by N/h.
    clean_table = []
    for g in groups:
        if g["noise"] == 0.0 and g["pseudo"] == 0.0:
            b = g["methods"]["brute_force"]; v = g["methods"]["verifier_challenge"]
            clean_table.append({
                "N": g["N"], "h": g["h"],
                "brute_seconds_median": b["seconds_median"],
                "brute_seconds_mean": b["seconds_mean"],
                "brute_timeout_rate": b["timeout_rate"],
                "brute_stop_reason": b["stop_reason"],
                "verifier_seconds_median": v["seconds_median"],
                "verifier_seconds_mean": v["seconds_mean"],
                "verifier_timeout_rate": v["timeout_rate"],
                "verifier_stop_reason": v["stop_reason"],
                "brute_calls_median": b["calls_median"],
                "verifier_calls_median": v["calls_median"],
            })

    payload = {
        "meta": {
            "experiment": "V1 interface-layer synthetic verification-cost simulation",
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "harness_run_elapsed_seconds": round(elapsed, 3),
            "random_seed": SEED,
            "data_source": "purely synthetic node observations; no Douyin/real data read",
            "repo_core_modified": False,
            "not_for_extrapolation": ["real hardware performance", "society", "military"],
        },
        "model": {
            "description": "N-node homogeneous isomorphism cluster; each node has an interface claim verified against a shared template schema.",
            "N": N_LIST, "h": H_LIST, "noise": NOISE_LIST, "pseudo": PSEUDO_LIST,
            "replicates_per_group": REPLICATES,
            "challenge_checks_k": CHALLENGE_CHECKS,
            "p_genuine_check": P_GENUINE_CHECK,
            "p_pseudo_check": P_PSEUDO_CHECK,
            "check_cost_steps": CHECK_COST,
            "v1_cost_constants": {"c0": C0, "c1": C1, "kappa": KAPPA, "H0": H0},
            "brute_force": {
                "steps_formula": "c0 + c1*N + N^2 * 2^(min(H0*N*(1-s_obs),60))",
                "calls_definition": "number of candidate mappings enumerated (one full checker call per candidate)",
                "acceptance_rule": "exact exhaustive check: true claims accepted, pseudo-isomorphic claims rejected",
                "false_accept_model": "zero by exactness assumption",
            },
            "verifier_challenge": {
                "steps_formula": "c0 + c1*N + N^2*(1 + kappa*(1-s_obs)) + k*check_cost",
                "calls_definition": "1 full constraint-check call + k independent challenge-check calls",
                "acceptance_rule": "candidate passes full constraint check and all k challenge checks; pseudo-isomorphic candidates pass each challenge with P_PSEUDO_CHECK",
            },
            "noise": "Coordinate-wise Gaussian sigma = 0 or 0.05 in 96-D, applied to the clean feature vector and L2-renormalized (V2 jitter convention).",
            "pseudo_isomorphism": "Probability per node of being pseudo-isomorphic: observable vector points toward template but latent schema differs.",
            "scheduler": "unified single FIFO worker; no parallel retries; one 60s per-validation timeout; error-rate stop checked every 20 attempts after >=200 attempts",
            "clock": {
                "steps_per_second": STEPS_PER_SECOND,
                "timeout_seconds": TIMEOUT_SECONDS,
                "timeout_steps": TIMEOUT_STEPS,
                "note": "seconds are synthetic clock units converted from V1 normalized steps, NOT measured wall-clock or production SLA",
            },
            "metrics_definition": {
                "timeout_rate": "timeouts / attempted validations within the method cell until stop",
                "false_accept_rate": "false accepts / attempted validations",
                "conditional_false_accept_rate": "false accepts / all accepted validations",
                "false_accept_rate_among_invalid": "false accepts / attempted invalid (pseudo-isomorphic) validations",
                "time_average_seconds": "arithmetic mean of synthetic per-validation seconds over attempted validations, timeout capped at 60s",
                "seconds_median": "median synthetic per-validation seconds over attempted validations, timeout capped at 60s",
                "calls": "checker calls as defined per method for the attempted validation",
            },
            "stop_rule": {
                "timeout": "single validation > 60 synthetic seconds => record and stop that method cell (no further attempts)",
                "false_accept": "after >=200 attempts, if attempted-level false_accept_rate > 0.05 at a 20-attempt check => record and stop that method cell (minimum avoids tiny-sample false alarms)",
                "group_interpretation": "each (N,h,noise,pseudo) parameter group has two independent method cells; a stop applies to the triggering method cell and the other method cell is still reported for comparison",
            },
        },
        "summary": summary,
        "clean_ablation_comparison": clean_table,
        "groups": groups,
    }

    (OUT / "v1_interface_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # CSV flat export for easy inspection.
    with (OUT / "v1_interface_attempts_sample.csv").open("w", encoding="utf-8-sig", newline="") as f:
        if all_rows:
            w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
            w.writeheader()
            w.writerows(all_rows[:20000])
    # Compact per-group/method CSV (all 128 cells, even stopped ones).
    group_rows = []
    for g in groups:
        for method, m in g["methods"].items():
            rr = {"group_id": g["group_id"], "N": g["N"], "h": g["h"],
                  "noise": g["noise"], "pseudo": g["pseudo"], "method": method}
            rr.update(m)
            group_rows.append(rr)
    with (OUT / "v1_interface_cells.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(group_rows[0].keys()))
        w.writeheader()
        w.writerows(group_rows)

    print("groups", len(groups), "cells", len(group_rows), "elapsed", round(elapsed, 3))
    print("summary", json.dumps(summary, ensure_ascii=False, indent=2)[:3000])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
