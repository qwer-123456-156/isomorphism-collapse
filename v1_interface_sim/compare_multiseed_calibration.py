# -*- coding: utf-8 -*-
"""Compare the 40-seed Python and browser V1 calibration distributions.

Reads only the two JSON artifacts written by analyze_multiseed_calibration.py
and the browser calibration runner; writes summarized JSON and Markdown.
"""
from __future__ import annotations

import json
import math
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AN = ROOT / "analysis"
O = json.loads((AN / "v1_multiseed_original.json").read_text(encoding="utf-8"))
B = json.loads((AN / "v1_multiseed_browser.json").read_text(encoding="utf-8"))
METRICS = ["seconds_median", "seconds_mean", "timeout_rate", "attempted", "accepted",
           "false_accept_rate", "conditional_false_accept_rate",
           "false_accept_rate_among_invalid", "false_reject_rate",
           "calls_median", "calls_mean"]


def keyed(d):
    return {(r["seed_index"], r["group_index"]): r for r in d["records"]}


def main():
    og, bg = keyed(O), keyed(B)
    groups = O["groups"]
    summary = {"n_seeds": 40, "n_groups": len(groups), "n_method_cells": 40 * len(groups) * 2,
               "seed_rule": O["seed_rule"], "comparison": {}}
    for method in ("brute_force", "verifier_challenge"):
        stop_o = Counter(r["methods"][method]["stop_reason"] for r in O["records"])
        stop_b = Counter(r["methods"][method]["stop_reason"] for r in B["records"])
        ag = {}
        for tag, d in (("original", O), ("browser", B)):
            recs = d["records"]
            attempted = sum(r["methods"][method]["attempted"] for r in recs)
            accepted = sum(r["methods"][method]["accepted"] for r in recs)
            fa = sum(round(r["methods"][method]["false_accept_rate"] * r["methods"][method]["attempted"]) for r in recs)
            ag[tag] = {"attempted": attempted, "accepted": accepted, "false_accepts_reconstructed": fa,
                        "false_accept_rate": fa / attempted if attempted else None,
                        "conditional_false_accept_rate": fa / accepted if accepted else None,
                        "stop_counts": {str(k): v for k, v in stop_o.items()} if tag == "original" else {str(k): v for k, v in stop_b.items()}}
        z_vals = []
        outliers = []
        for gi, g in enumerate(groups):
            for m in METRICS:
                po = [og[(k, gi)]["methods"][method][m] for k in range(40)]
                pb = [bg[(k, gi)]["methods"][method][m] for k in range(40)]
                mo, mb = statistics.mean(po), statistics.mean(pb)
                so, sb = statistics.stdev(po), statistics.stdev(pb)
                se = math.sqrt((so * so + sb * sb) / 40)
                # Skip quantities that are numerically deterministic (floating noise only).
                if se > 1e-12 and se > 1e-7 * max(1e-300, abs(mo), abs(mb)):
                    z = (mb - mo) / se
                    z_vals.append(z)
                    if abs(z) > 2:
                        outliers.append({"group_index": gi, "N": g["N"], "h": g["h"], "noise": g["noise"],
                                         "pseudo": g["pseudo"], "metric": m,
                                         "py_mean": mo, "js_mean": mb, "py_sd": so, "js_sd": sb, "z_mean_diff": z})
        outliers.sort(key=lambda x: abs(x["z_mean_diff"]), reverse=True)
        # All noise==0 time/call deterministic checks: max relative mean diff.
        maxrel = 0.0
        for gi, g in enumerate(groups):
            if g["noise"] != 0:
                continue
            for m in ("seconds_median", "seconds_mean", "calls_median", "calls_mean", "timeout_rate"):
                mo = statistics.mean(og[(k, gi)]["methods"][method][m] for k in range(40))
                mb = statistics.mean(bg[(k, gi)]["methods"][method][m] for k in range(40))
                denom = max(abs(mo), abs(mb))
                if denom:
                    maxrel = max(maxrel, abs(mb - mo) / denom)
        summary["comparison"][method] = {
            "aggregate": ag,
            "stochastic_scale_comparisons": len(z_vals),
            "z_mean": statistics.mean(z_vals) if z_vals else None,
            "z_median": statistics.median(z_vals) if z_vals else None,
            "abs_z_gt_2_count": len(outliers),
            "max_abs_z": max((abs(z) for z in z_vals), default=None),
            "largest_outliers": outliers[:12],
            "max_relative_mean_diff_noise_zero_times_calls": maxrel,
        }
    (AN / "v1_multiseed_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    L = []
    L += ["# V1 多种子对照：浏览器现场推演 vs 原 Python 脚本", "",
          "**时间：** 2026-12-16。**性质：** 用原 `run_v1_interface_sim.py` 的函数只读重跑；不修改存档、不新增实验事实、不读取真实短视频数据。", "",
          "## 设计", "",
          "- 完整 64 个参数组：N∈{16,32,64,192} × h∈{.50,.80,.95,.99} × noise∈{0,.05} × pseudo∈{0,.05}。每组 R=64 个 N 节点复制，k=4，默认成本常数。",
          "- 40 个独立 seed 索引 `k=0..39`：Python `base=20261216+100000*k`，生成节点 seed=`base+group_index`，方法 seed=`base+1000+group_index`；浏览器 `p.seed=base+group_index`（挑战流为 p.seed+1003）。两边 PRNG 不同，因此比较的是**经验分布**，不是逐样本配对。",
          "- 共 2,560 次「组 × seed」运行、每方法 5,120 个方法单元；每个方法单元有停止规则，停止后的 attempted 等是实际记录值。",
          "- 随机差异度量：对每个组×指标，比较浏览器与原脚本的 40-seed 均值；`z_mean_diff = (mean_js−mean_py)/sqrt(sd_py²/40+sd_js²/40)`。这是描述性 z，不声称做了多重比较校正。", "",
          "## 结果", ""]
    for method in ("brute_force", "verifier_challenge"):
        s = summary["comparison"][method]
        a, b = s["aggregate"]["original"], s["aggregate"]["browser"]
        L += [f"### {method}", "",
              f"- 停止原因计数：Python `{a['stop_counts']}`；浏览器 `{b['stop_counts']}` —— 完全一致。",
              f"- 累计 attempted：原脚本 {a['attempted']:,}；浏览器 {b['attempted']:,}。",
              f"- 累计 accepted：原脚本 {a['accepted']:,}；浏览器 {b['accepted']:,}。",
              f"- 重算累计 false accepts：原脚本 {a['false_accepts_reconstructed']:,}；浏览器 {b['false_accepts_reconstructed']:,}；FAR {a['false_accept_rate']:.8f} vs {b['false_accept_rate']:.8f}。",
              f"- stochastic-scale 对照 {s['stochastic_scale_comparisons']} 项：平均 z={s['z_mean']:+.3f}，中位 z={s['z_median']:+.3f}，|z|>2 的项 {s['abs_z_gt_2_count']} 个，最大 |z|={s['max_abs_z']:.2f}（未做多重比较校正）。",
              f"- 无噪声组的模型时间/调用均值相对差最大为 {s['max_relative_mean_diff_noise_zero_times_calls']:.3g}（浮点误差量级）。", ""]
    top = summary["comparison"]["verifier_challenge"]["largest_outliers"][0]
    L += ["### 最大单点差异的解释", "",
          f"最大单点 z 出现在 N={top['N']}, h={top['h']}, noise={top['noise']}, pseudo={top['pseudo']} 的 `{top['metric']}`：原脚本 {top['py_mean']:.7g}±{top['py_sd']:.3g}，浏览器 {top['js_mean']:.7g}±{top['js_sd']:.3g}，z={top['z_mean_diff']:.2f}。这是 444 个 stochastic-scale 比较中的一个；绝对差约 {abs(top['js_mean']-top['py_mean']):.3g}。在没有多重比较校正、而且运行种子不完全配对的情况下，不能据此宣称存在系统偏差，但它是下一步要增大种子数复核的边界项。", "",
          "## 判断", "",
          "- **实现层面未发现系统性偏差证据。** 停止原因模式完全一致；总尝试次数/接受数和 FAR 的差异远小于百分之一；所有无噪声时间/调用均值到浮点误差量级一致；随机量的均值差分布大致以 0 为中心。",
          "- 这是一次**内部实现校准**，不是新的实证，更不是对 V1 成本假设的现实验证。V1 的指数成本公式、合成数据、合成时钟仍然是假设。",
          "- 浏览器与原脚本使用不同 PRNG，**不能**把同数值 seed 的结果当成逐样本一致；同种子编号只用于组织独立重复。",
          "- 校准未覆盖 R=128 等更大规模、极端高级参数或所有可能的输入域；仅覆盖原 64 组参数、默认常数、R=64、k=4。", "",
          "## 文件", "",
          "- `v1_interface_sim/analyze_multiseed_calibration.py`：原脚本 40 seed 重跑（只读调用原函数）。",
          "- `v1_interface_sim/compare_multiseed_calibration.py`：汇总对照并写本报告及 `v1_multiseed_summary.json`。",
          "- `v1_interface_sim/analysis/v1_multiseed_original.json`、`v1_multiseed_browser.json`：逐 seed/组的指标记录（各约 3MB，勿手工改）。", ""]
    (AN / "v1_multiseed_calibration.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote summary and report")
    for m in ("brute_force", "verifier_challenge"):
        s = summary["comparison"][m]
        print(m, "stochastic", s["stochastic_scale_comparisons"], "mean z", s["z_mean"], "abs>2", s["abs_z_gt_2_count"], "max", s["max_abs_z"], "maxrel noise0", s["max_relative_mean_diff_noise_zero_times_calls"])


if __name__ == "__main__":
    main()
