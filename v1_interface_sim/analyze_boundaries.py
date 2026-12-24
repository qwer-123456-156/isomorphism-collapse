# -*- coding: utf-8 -*-
"""Round-2 analytic diagnostics for the V1 interface cost model.

These are deterministic consequences of the V1-style formulas already used by
run_v1_interface_sim.py. They are not new measurements and do not read any
real Douyin data. Source files are read-only.
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WS = ROOT.parent
V1_JSON = ROOT / "results" / "v1_interface_results.json"
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)

C0, C1, KAPPA, H0 = 32.0, 4.0, 0.25, 0.35
CHECK_COST, K_DEFAULT = 128.0, 4
STEPS_PER_SECOND, TIMEOUT_SECONDS = 1_000_000.0, 60.0
P_TRUE, P_PSEUDO, PSEUDO_RATE = 0.998, 0.80, 0.05

def t_brute(N: int, s: float, k: int = K_DEFAULT) -> float:
    q = min(max(1.0 - s, 0.0), 1.5)
    return C0 + C1 * N + N * N * (2.0 ** min(H0 * N * q, 60.0))

def t_verify(N: int, s: float, k: int = K_DEFAULT) -> float:
    q = min(max(1.0 - s, 0.0), 1.5)
    return C0 + C1 * N + N * N * (1.0 + KAPPA * q) + k * CHECK_COST

def bisect(fn, lo: float, hi: float):
    flo, fhi = fn(lo), fn(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    if flo * fhi > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        fm = fn(mid)
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2

def boundary_for_N(N: int):
    cross = bisect(lambda s: t_brute(N, s) - t_verify(N, s), 0.0, 1.0)
    timeout = bisect(lambda s: t_brute(N, s) - TIMEOUT_SECONDS * STEPS_PER_SECOND, 0.0, 1.0)
    return {"N": N, "s_cost_crossover": cross, "s_timeout_boundary": timeout}

def ptrue_pass(k):
    return P_TRUE ** k

def ppseudo_pass(k):
    return P_PSEUDO ** k

def expected_rates(k, pseudo_rate=PSEUDO_RATE):
    pp, pt = ppseudo_pass(k), ptrue_pass(k)
    overall = pseudo_rate * pp
    accepted = overall + (1 - pseudo_rate) * pt
    return {
        "k": k,
        "p_pseudo_pass": pp,
        "p_true_pass": pt,
        "false_reject_rate_theory": 1 - pt,
        "overall_false_accept_rate_theory": overall,
        "conditional_false_accept_rate_theory": overall / accepted if accepted else 0.0,
    }

def main():
    data = json.loads(V1_JSON.read_text(encoding="utf-8"))
    clean = [g for g in data["groups"] if g["noise"] == 0 and g["pseudo"] == 0]
    boundaries = [boundary_for_N(N) for N in [16, 32, 64, 192]]
    bmap = {x["N"]: x for x in boundaries}
    sign_checks = 0
    time_checks = 0
    timeout_checks = 0
    mismatches = []
    for g in clean:
        b = g["methods"]["brute_force"]
        v = g["methods"]["verifier_challenge"]
        if b["stop_reason"] is not None or v["stop_reason"] is not None:
            # On timeout, inspect the underlying formula at s=h instead of the capped median.
            predicted_btimeout = t_brute(g["N"], g["h"]) > TIMEOUT_SECONDS * STEPS_PER_SECOND
            actual = b["stop_reason"] == "single_timeout_gt_60s"
            timeout_checks += 1
            if predicted_btimeout != actual:
                mismatches.append({"group": g["group_id"], "kind": "timeout", "expected": predicted_btimeout, "actual": actual})
            continue
        sign_checks += 1
        actual_brute_slower = b["seconds_median"] > v["seconds_median"]
        hc = bmap[g["N"]]["s_cost_crossover"]
        predicted = g["h"] < hc if hc is not None else None
        if predicted is not None and actual_brute_slower != predicted:
            mismatches.append({"group": g["group_id"], "kind": "cost_sign", "expected_brute_slower": predicted, "actual_brute_slower": actual_brute_slower})
        time_checks += 1
    k_values = [4, 8, 12, 14, 18, 20]
    out = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": "analytic consequences of V1 cost formulas; no new measurements; s=h, zero-noise",
        "constants": {"c0": C0, "c1": C1, "kappa": KAPPA, "H0": H0, "k": K_DEFAULT,
                       "check_cost": CHECK_COST, "timeout_seconds": TIMEOUT_SECONDS,
                       "steps_per_second": STEPS_PER_SECOND},
        "boundaries": boundaries,
        "k_tradeoff": [expected_rates(k) for k in k_values],
        "min_k_negative_pass_le_5pct_for_p_pseudo_0_80": next(k for k in range(65) if P_PSEUDO ** k <= 0.05),
        "consistency_with_archived_clean_grid": {
            "clean_groups": len(clean), "clean_completed_cost_signs_checked": sign_checks,
            "clean_timeout_signs_checked": timeout_checks, "clean_completed_groups_checked": time_checks,
            "mismatches": mismatches,
            "all_consistent": len(mismatches) == 0
        },
    }
    (OUT / "round2_analytic_boundaries.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = []
    lines += ["# V1 模型第二轮：解析临界点与 k 权衡", "", 
              "**性质：** 以下均由 V1 公式直接推导，不是新实测；使用 s=h 的洁净（零噪声、无停止）解析。浏览器里的随机抽样会波动。", "",
              "## 洁净成本交叉与暴力超时阈值", "",
              "| N | 成本交叉 h*（h 低于它 → 校验器更省时） | 暴力超时阈值 h_to（h 低于它 → 暴力会超过 60s 模型时间） |", "|---:|---:|---:|"]
    for row in boundaries:
        hc = "无交点" if row["s_cost_crossover"] is None else f'{row["s_cost_crossover"]:.4f}'
        ht = "无交点" if row["s_timeout_boundary"] is None else f'{row["s_timeout_boundary"]:.4f}'
        lines.append(f'| {row["N"]} | {hc} | {ht} |')
    lines += ["", "交叉方程为 `c0+c1·N+N²·2^min(H0·N·(1−s),60) = c0+c1·N+N²·(1+κ·(1−s))+k·checkCost`，默认 k=4、checkCost=128。", "", 
              "## 挑战次数 k 的解析权衡（π=5% 伪同构，p_true=.998，p_pseudo=.80）", "",
              "| k | 伪同构通过率 p_pseudo^k | 真映射通过率 p_true^k | 理论假拒绝率 | 全部尝试理论误接受率 | 理论条件误接受率 |", "|---:|---:|---:|---:|---:|---:|"]
    for r in out["k_tradeoff"]:
        lines.append(f'| {r["k"]} | {r["p_pseudo_pass"]:.2%} | {r["p_true_pass"]:.2%} | {r["false_reject_rate_theory"]:.2%} | {r["overall_false_accept_rate_theory"]:.4%} | {r["conditional_false_accept_rate_theory"]:.4%} |')
    lines += ["", f'在 p_pseudo=.80 下，要把**伪同构负例内部通过率**压低到 ≤5%，需要 k≥{out["min_k_negative_pass_le_5pct_for_p_pseudo_0_80"]}；k=14 时负例通过率约 4.40%，但真映射理论假拒绝率升到约 2.76%。它说明“4 次挑战不足”不是一个孤立的坏样本，而是 p_pseudo=.80 的解析后果；也说明加 k 有代价。', "", 
              "## 与存档干净网格的一致性", "",
              f'存档 64 组中，零噪声/零伪同构的 {len(clean)} 组用于符号核对。未停止的组：比较暴力/校验器中位时间大小是否与 h 相对 h* 的位置一致（检查 {sign_checks} 组）；超时组：比较 s=h 公式是否预测超时（检查 {timeout_checks} 组）。不一致数：{len(mismatches)}。', "", 
              "注意：噪声会把观测 s 往下推，因此实际超时/交叉点以浏览器现场抽样或含噪声模拟为准；上表是洁净解析边界，不应被当作实测。"]
    (OUT / "round2_analytic_boundaries.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT / "round2_analytic_boundaries.json", "and .md")
    print("boundaries", boundaries)
    print("sign checks", sign_checks, "timeout checks", timeout_checks, "mismatches", len(mismatches))

if __name__ == "__main__":
    main()
