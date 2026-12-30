# -*- coding: utf-8 -*-
"""Analyze the 2026-12-30 fresh holdout.

Primary labels: hidden tests only (gate tests are visible tests only).
Secondary sensitivity: all official tests (visible+hidden).
No human review / no semantic adjudication was performed.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
EXPECTED_DATA_SHA256 = "22f8a38b63a39f0569c0c91f52ea0d41957faeefbe1c1b29e365616ac603aebf"


def pass_of(rr: dict | None) -> bool:
    return bool(rr) and rr.get("status") == "ok" and all(rr.get("results") or [])


def ok_of(rr: dict | None) -> bool:
    return bool(rr) and rr.get("status") == "ok"


def frac(num, den):
    return (num / den) if den else None


def percentile_ci(vals: list[float]) -> dict:
    if not vals:
        return {"ci_low": None, "ci_high": None, "n": 0}
    vals = sorted(vals)
    n = len(vals)
    return {
        "ci_low": vals[int(0.025 * (n - 1))],
        "ci_high": vals[int(0.975 * (n - 1))],
        "n": n,
    }


def metric_from_rows(rows: list[dict], label: str) -> dict:
    # label = "hidden" or "full"
    jkey = f"judgeable_{label}"
    pkey = f"{label}_pass"
    mkey = f"m_{label}"
    judged = [r for r in rows if r[jkey]]
    b1_num = sum(1 for r in judged if r[f"top1_{pkey}"])
    b1_den = len(judged)
    acc = sum(1 for r in rows if r["accepted"])
    acc_den = len(rows)
    prec_num = sum(1 for r in judged if r["accepted"] and r[f"top1_{pkey}"])
    prec_den = sum(1 for r in judged if r["accepted"])
    zero_rows = [r for r in judged if r[mkey] == 0]
    zero_acc = sum(1 for r in zero_rows if r["accepted"])
    zero_den = len(zero_rows)
    random_sum = sum((r[mkey] / r["n_options"]) for r in judged)
    return {
        "n_attempts": len(rows),
        "judgeable_attempts": b1_den,
        "b1_hit": {"num": b1_num, "den": b1_den, "point": frac(b1_num, b1_den)},
        "i1_coverage": {"num": acc, "den": acc_den, "point": frac(acc, acc_den)},
        "i1_precision": {"num": prec_num, "den": prec_den, "point": frac(prec_num, prec_den)},
        "zero_pass_accept": {"num": zero_acc, "den": zero_den, "point": frac(zero_acc, zero_den)},
        "random_b1_baseline": frac(random_sum, b1_den),
        "judgeable_share": frac(b1_den, len(rows)),
    }


def bootstrap_ci(rows: list[dict], label: str, n_boot: int = 10000, seed: int = 20261230) -> dict:
    by_task = collections.defaultdict(list)
    for r in rows:
        by_task[r["task_index"]].append(r)
    task_ids = sorted(by_task)
    rng = random.Random(seed)
    traces = {k: [] for k in ("b1", "coverage", "precision", "zero_pass_accept")}
    for _ in range(n_boot):
        sample_ids = [task_ids[rng.randrange(len(task_ids))] for _ in task_ids]
        sample_rows = [r for ti in sample_ids for r in by_task[ti]]
        m = metric_from_rows(sample_rows, label)
        for trace_key, metric_key in (
            ("b1", "b1_hit"), ("coverage", "i1_coverage"),
            ("precision", "i1_precision"), ("zero_pass_accept", "zero_pass_accept"),
        ):
            val = m[metric_key]["point"]
            if val is not None:
                traces[trace_key].append(val)
    return {k: percentile_ci(v) for k, v in traces.items()}


def build_task_data(data: dict, tests: dict) -> dict:
    by_key = tests["results"]
    task_info = {}
    candidate_info = {}
    for t in data["tasks"]:
        ti = t["task_index"]
        k = len(t["options"])
        cands = []
        for o in t["options"]:
            ci = o["candidate_index"]
            key = f"{ti}:{ci}"
            rr = by_key.get(key, {})
            vis = rr.get("visible")
            hid = rr.get("hidden")
            full = rr.get("full")
            info = {
                "candidate_index": ci,
                "visible_status": (vis or {}).get("status"),
                "hidden_status": (hid or {}).get("status"),
                "full_status": (full or {}).get("status"),
                "visible_pass": pass_of(vis),
                "hidden_pass": pass_of(hid),
                "full_pass": pass_of(full),
                "visible_ok": ok_of(vis),
                "hidden_ok": ok_of(hid),
                "full_ok": ok_of(full),
            }
            cands.append(info)
            candidate_info[key] = info
        hidden_judgeable = all(c["hidden_ok"] for c in cands)
        full_judgeable = all(c["full_ok"] for c in cands)
        task_info[ti] = {
            "task_key": t["task_key"],
            "dataset": t["dataset"],
            "n_options": k,
            "options": cands,
            "judgeable_hidden": hidden_judgeable,
            "judgeable_full": full_judgeable,
            "m_hidden": sum(c["hidden_pass"] for c in cands) if hidden_judgeable else None,
            "m_full": sum(c["full_pass"] for c in cands) if full_judgeable else None,
        }
    return task_info, candidate_info


def build_rows(model: str, records: list[dict], task_info: dict) -> list[dict]:
    rec_map = {(r["run_seed"], r["task_index"]): r for r in records}
    seeds = sorted({r["run_seed"] for r in records})
    rows = []
    for ti, info in sorted(task_info.items()):
        for seed in seeds:
            rec = rec_map.get((seed, ti))
            if rec is None:
                raise RuntimeError(f"missing selector record {model} seed={seed} task={ti}")
            top1 = rec["top1_candidate"]
            c = info["options"][top1]
            # The accepted flag is the visible gate outcome. If visible execution is not ok,
            # conservatively treat it as not accepted (sent to review).
            accepted = bool(c["visible_ok"] and c["visible_pass"])
            row = {
                "model": model,
                "run_seed": seed,
                "task_index": ti,
                "task_key": info["task_key"],
                "dataset": info["dataset"],
                "n_options": info["n_options"],
                "top1_candidate": top1,
                "p_top1": rec["p_top1"],
                "visible_pass": c["visible_pass"],
                "visible_ok": c["visible_ok"],
                "accepted": accepted,
                "judgeable_hidden": info["judgeable_hidden"],
                "judgeable_full": info["judgeable_full"],
                "m_hidden": info["m_hidden"],
                "m_full": info["m_full"],
                "top1_hidden_pass": bool(c["hidden_pass"]),
                "top1_full_pass": bool(c["full_pass"]),
            }
            rows.append(row)
    return rows


def seed_point(rows: list[dict], label: str, seed: int) -> dict:
    sub = [r for r in rows if r["run_seed"] == seed]
    m = metric_from_rows(sub, label)
    return {
        "seed": seed,
        "b1_hit": m["b1_hit"]["point"],
        "i1_coverage": m["i1_coverage"]["point"],
        "i1_precision": m["i1_precision"]["point"],
        "zero_pass_accept": m["zero_pass_accept"]["point"],
        "n_attempts": m["n_attempts"],
    }


def subset_point(rows: list[dict], label: str, k: int) -> dict:
    sub = [r for r in rows if r["n_options"] == k]
    m = metric_from_rows(sub, label)
    m["bootstrap_ci95"] = bootstrap_ci(sub, label) if sub else {}
    return m


def by_dataset_point(rows: list[dict], label: str) -> dict:
    out = {}
    for ds in sorted({r["dataset"] for r in rows}):
        sub = [r for r in rows if r["dataset"] == ds]
        out[ds] = metric_from_rows(sub, label)
    return out


def by_task_class_point(rows: list[dict], label: str) -> dict:
    out = {}
    mkey = f"m_{label}"
    jkey = f"judgeable_{label}"
    for cls in range(0, 4):
        sub = [r for r in rows if r[jkey] and r[mkey] == cls]
        if sub:
            out[str(cls)] = metric_from_rows(sub, label)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data" / "collu_fresh_holdout_120.json"))
    ap.add_argument("--tests", default=str(HERE / "results" / "test_results.json"))
    ap.add_argument("--results-root", default=str(HERE / "results"))
    ap.add_argument("--out", default=str(HERE / "results" / "summary_metrics.json"))
    ap.add_argument("--csv-out", default=str(HERE / "results" / "predictions.csv"))
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--boot-seed", type=int, default=20261230)
    args = ap.parse_args()

    data_path = Path(args.data)
    data_sha = hashlib.sha256(data_path.read_bytes()).hexdigest()
    if data_sha != EXPECTED_DATA_SHA256:
        raise SystemExit(f"data SHA mismatch: {data_sha} != {EXPECTED_DATA_SHA256}")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    tests = json.loads(Path(args.tests).read_text(encoding="utf-8"))
    if tests.get("data_sha256") != data_sha:
        raise SystemExit("test_results data_sha256 does not match the frozen data file")
    task_info, candidate_info = build_task_data(data, tests)
    task_classes_hidden = collections.Counter(
        t["m_hidden"] for t in task_info.values() if t["judgeable_hidden"]
    )
    task_classes_full = collections.Counter(
        t["m_full"] for t in task_info.values() if t["judgeable_full"]
    )
    summary = {
        "experiment": "collu_fresh_holdout_20261230",
        "date": "2026-12-30",
        "primary_label": "hidden",
        "secondary_label": "full",
        "n_tasks": len(task_info),
        "candidate_count_distribution": dict(sorted(collections.Counter(t["n_options"] for t in task_info.values()).items())),
        "dataset_counts": dict(sorted(collections.Counter(t["dataset"] for t in task_info.values()).items())),
        "judgeable_tasks_hidden": sum(1 for t in task_info.values() if t["judgeable_hidden"]),
        "judgeable_tasks_full": sum(1 for t in task_info.values() if t["judgeable_full"]),
        "undecided_tasks_hidden": sum(1 for t in task_info.values() if not t["judgeable_hidden"]),
        "undecided_tasks_full": sum(1 for t in task_info.values() if not t["judgeable_full"]),
        "task_classes_hidden": {str(k): v for k, v in sorted(task_classes_hidden.items())},
        "task_classes_full": {str(k): v for k, v in sorted(task_classes_full.items())},
        "test_status_counts": tests.get("status_counts"),
        "test_all_status_ok": tests.get("all_status_ok"),
        "by_model": {},
        "note": "Primary labels use hidden tests only; visible tests are gate-only. Full-test labels are a secondary sensitivity check. No human review or semantic adjudication was performed. Candidate construction did not use test outcomes.",
    }
    all_rows = []
    for model in MODELS:
        rec_path = Path(args.results_root) / model / "records_all.json"
        records = json.loads(rec_path.read_text(encoding="utf-8"))
        rows = build_rows(model, records, task_info)
        all_rows.extend(rows)
        overall_hidden = metric_from_rows(rows, "hidden")
        overall_hidden["bootstrap_ci95"] = bootstrap_ci(rows, "hidden", args.n_boot, args.boot_seed)
        overall_full = metric_from_rows(rows, "full")
        overall_full["bootstrap_ci95"] = bootstrap_ci(rows, "full", args.n_boot, args.boot_seed)
        seeds = sorted({r["run_seed"] for r in rows})
        summary["by_model"][model] = {
            "primary_hidden": {
                "overall": overall_hidden,
                "by_seed": [seed_point(rows, "hidden", s) for s in seeds],
                "by_candidate_count": {
                    str(k): subset_point(rows, "hidden", k)
                    for k in sorted({r["n_options"] for r in rows})
                },
                "three_candidate_subset": subset_point(rows, "hidden", 3),
                "by_dataset": by_dataset_point(rows, "hidden"),
                "by_task_class": by_task_class_point(rows, "hidden"),
            },
            "secondary_full": {
                "overall": overall_full,
                "by_seed": [seed_point(rows, "full", s) for s in seeds],
            },
        }
        print(model, "hidden overall", json.dumps(overall_hidden, ensure_ascii=False))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    csv_path = Path(args.csv_out)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "model", "run_seed", "task_index", "task_key", "dataset", "n_options",
        "top1_candidate", "p_top1", "visible_pass", "visible_ok", "accepted",
        "judgeable_hidden", "judgeable_full", "m_hidden", "m_full",
        "top1_hidden_pass", "top1_full_pass",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in all_rows:
            w.writerow({k: r.get(k) for k in fieldnames})
    print("wrote", out, csv_path)
    print(json.dumps({
        "n_tasks": summary["n_tasks"],
        "candidate_counts": summary["candidate_count_distribution"],
        "dataset_counts": summary["dataset_counts"],
        "task_classes_hidden": summary["task_classes_hidden"],
        "task_classes_full": summary["task_classes_full"],
        "judgeable_hidden": summary["judgeable_tasks_hidden"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
