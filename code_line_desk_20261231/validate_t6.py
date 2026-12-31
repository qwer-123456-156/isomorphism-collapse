# -*- coding: utf-8 -*-
"""Independent consistency validation for the T6 desk-analysis outputs (read-only)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
WS = HERE.parent.parent
BASE = HERE.parent / "classeval_fresh_holdout_20261230"
sys.path.insert(0, str(HERE))
from common_t6 import INPUT_HASHES, sha256_file  # noqa: E402

PROTOCOL_SHA = "9f28f6af3553cc68fe02267b5bafd9ec830909745bfbe1dd5322c6d595d1ed86"
OLD_MANIFEST_SHA = "1eadd39159702abf55f4276e30e7011ebf45602c26d96bdf3974cdf7e355763c"
P_SPECS = [("0.25", 1, 4), ("1/3", 1, 3), ("0.5", 1, 2), ("2/3", 2, 3)]
SPLIT_SEEDS = list(range(20270106, 20270126))
NONFAIL = {"pass", "skip", "expected_failure"}


def check(name, ok, detail=""):
    return {"name": name, "pass": bool(ok), "detail": str(detail)}


def main() -> None:
    checks = []
    checks.append(check("protocol_sha_unchanged", sha256_file(HERE / "PROTOCOL_20261231.md") == PROTOCOL_SHA))
    checks.append(check("input_hashes_unchanged", all(sha256_file(BASE / rel) == h for rel, h in INPUT_HASHES.items())))

    # Old-file manifest integrity / no old edits.
    old_manifest = HERE.parent / "handoff_20261231" / "OLD_FILES_SHA256_MANIFEST.csv"
    old_ok = old_manifest.exists() and sha256_file(old_manifest) == OLD_MANIFEST_SHA
    checks.append(check("old_manifest_sha_unchanged", old_ok))
    changed = []
    missing = []
    if old_manifest.exists():
        for r in csv.DictReader(old_manifest.open(encoding="utf-8-sig")):
            p = HERE.parent / r["path"]
            if not p.is_file():
                p = WS / ".tmp" / "github_sync" / "remote_only_docs" / r["path"]
            if not p.is_file():
                missing.append(r["path"]); continue
            if sha256_file(p) != r["sha256"] or p.stat().st_size != int(r["bytes"]):
                changed.append(r["path"])
    checks.append(check("old_files_1175_unchanged", not changed and not missing, {"changed": changed[:5], "missing": missing[:5]}))

    # D1: selector metrics agree with frozen summary; verdict rule consistent.
    d1 = json.loads((HERE / "D1_summary.json").read_text(encoding="utf-8"))
    sm = json.loads((BASE / "results" / "summary_metrics.json").read_text(encoding="utf-8"))
    selector_ok = True
    for m in ("deepseek-v4-pro", "deepseek-flash"):
        got = d1["selector_metrics_all_attempts"][m]
        exp = sm["models"][m]["primary"]
        selector_ok &= (
            got["B1_num"] == exp["B1"]["num"] and got["B1_den"] == exp["B1"]["den"]
            and got["coverage_num"] == exp["coverage"]["num"] and got["coverage_den"] == exp["coverage"]["den"]
            and got["precision_num"] == exp["precision"]["num"] and got["precision_den"] == exp["precision"]["den"]
        )
    checks.append(check("d1_selector_metrics_match_frozen", selector_ok))
    recomputed_trigger = {}
    for m in ("deepseek-v4-pro", "deepseek-flash"):
        sb = d1["selector_metrics_all_attempts"][m]["B1_rate"]
        hits = [k for k, v in d1["baseline_metrics_all_attempts"].items() if v["B1_rate"] >= sb - 0.01]
        recomputed_trigger[m] = hits
        checks.append(check(f"d1_verdict_{m}", hits == d1["verdict_by_selector"][m]["matching_baselines"],
                            {"recomputed": hits, "stored": d1["verdict_by_selector"][m]["matching_baselines"]}))
    checks.append(check("d1_overall_trigger_consistent",
                        d1["overall_triggered"] == any(recomputed_trigger[m] for m in recomputed_trigger)))
    checks.append(check("d1_attempt_denominator_771",
                        all(v["B1_den"] == 771 for v in d1["baseline_metrics_all_attempts"].values())
                        and all(d1["selector_metrics_all_attempts"][m]["B1_den"] == 771 for m in ("deepseek-v4-pro", "deepseek-flash"))))
    checks.append(check("d1_one_pass_denominator_135",
                        all(d1["one_pass_metrics"][k]["B1_den"] == 135 for k in d1["one_pass_metrics"])))

    # D2: structure, reconstruction, split CSV, and independent moment recomputation.
    d2 = json.loads((HERE / "D2_summary.json").read_text(encoding="utf-8"))
    outs = json.loads((HERE / "D2_method_outcomes.json").read_text(encoding="utf-8"))
    checks.append(check("d2_method_cells_5809", outs["total_candidate_method_cells"] == 5809))
    checks.append(check("d2_candidates_257", len(outs["candidates"]) == 257))
    checks.append(check("d2_rebuild_zero_mismatches", outs["label_rebuild_mismatches"] == [] and
                        d2["label_reconstruction"]["all_public_private_match"]))
    checks.append(check("d2_fallback_one_import_candidate", outs["n_fallback_candidates"] == 1))
    checks.append(check("d2_all_methods_accounted",
                        all(len(c["outcomes"]) == len(c["method_keys"]) for c in outs["candidates"])))

    split_rows = list(csv.DictReader((HERE / "D2_split_metrics.csv").open(encoding="utf-8-sig")))
    by_p = {}
    for row in split_rows:
        by_p.setdefault(row["p"], []).append(row)
    checks.append(check("d2_split_rows_80", len(split_rows) == 80))
    checks.append(check("d2_each_p_has_20_seeds", all(
        len(rows) == 20 and sorted(int(r["split_seed"]) for r in rows) == SPLIT_SEEDS
        for rows in by_p.values()
    )))
    csv_obs = {}
    for label, _, _ in P_SPECS:
        rows = by_p[label]
        vals = [int(r["candidate_leak_num"]) / int(r["candidate_leak_den"]) for r in rows]
        csv_obs[label] = sum(vals) / len(vals)
    summary_obs_ok = all(abs(csv_obs[p] - d2["results_by_p"][p]["observed_leak_mean"]) < 1e-15 for p in csv_obs)
    checks.append(check("d2_csv_observed_matches_summary", summary_obs_ok))
    checks.append(check("d2_all_inside_prediction_interval",
                        all(d2["results_by_p"][p]["inside_prediction_interval"] for p, _, _ in P_SPECS)))

    # independent recomputation of expected candidate-level probabilities and normal intervals
    labels = json.loads(json.dumps(outs))  # no-op copy to keep independent loading path honest below
    # Rebuild failing method index sets and task sizes directly from the task file/outcomes.
    tasks_raw = json.loads((BASE / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))["tasks"]
    tasks = {t["task_id"]: t for t in tasks_raw}
    by_key_out = {(c["task_id"], c["candidate_index"]): c for c in outs["candidates"]}
    n_by_task = {tid: len(t["test_methods"]) for tid, t in tasks.items()}
    fail_sets = {}
    for tid, t in tasks.items():
        keys = [f"{m['test_class']}.{m['test_method']}" for m in t["test_methods"]]
        for ci in range(len(next(p for p in json.loads((BASE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))["pools"] if p["task_id"] == tid)["options"])):
            c = by_key_out[(tid, ci)]
            fail_sets[(tid, ci)] = frozenset(i for i, k in enumerate(keys) if c["outcomes"][k] not in NONFAIL)
    pool_by_task = {p["task_id"]: p for p in json.loads((BASE / "results" / "candidate_pools.json").read_text(encoding="utf-8"))["pools"]}
    for label, num, den in P_SPECS:
        E = 0.0; V = 0.0
        n_by_task_local = n_by_task
        for tid, task in tasks.items():
            n = n_by_task_local[tid]; k = max(2, (num * n) // den)
            cis = list(range(len(pool_by_task[tid]["options"])))
            ps = {}
            for ci in cis:
                fs = fail_sets[(tid, ci)]; f = len(fs)
                p = (math.comb(n - f, k) / math.comb(n, k)) if (f > 0 and k <= n - f) else 0.0
                ps[ci] = p; E += p; V += p * (1 - p)
            for ai in range(len(cis)):
                for bi in range(ai + 1, len(cis)):
                    i, j = cis[ai], cis[bi]
                    fi, fj = fail_sets[(tid, i)], fail_sets[(tid, j)]
                    if not fi or not fj: continue
                    union = len(fi | fj)
                    pij = (math.comb(n - union, k) / math.comb(n, k)) if k <= n - union else 0.0
                    V += 2 * (pij - ps[i] * ps[j])
        E_frac = E / 257
        ci = 1.96 * math.sqrt(V) / (257 * math.sqrt(20))
        stored = d2["results_by_p"][label]
        checks.append(check(f"d2_independent_expected_{label}",
                            abs(E_frac - stored["expected_leak"]) < 1e-14
                            and abs((E_frac - ci) - stored["prediction_interval_95_normal"][0]) < 1e-12
                            and abs((E_frac + ci) - stored["prediction_interval_95_normal"][1]) < 1e-12,
                            {"recomputed": [E_frac, E_frac - ci, E_frac + ci]}))

    passed = sum(1 for c in checks if c["pass"])
    out = {
        "analysis": "T6_validation",
        "protocol_sha256": PROTOCOL_SHA,
        "checks_total": len(checks), "checks_passed": passed,
        "checks_failed": [c["name"] for c in checks if not c["pass"]],
        "checks": checks,
        "notes": [
            "Input/protocol/old-file hashes are checked against the frozen baseline and T6 freeze.",
            "D1 verdict is recomputed from stored B1 rates and the pre-registered 1pp rule.",
            "D2 expected values and normal intervals are independently recomputed from method outcomes; the split CSV is checked for 80 rows and 20 seeds/p.",
            "Artifact consistency checks do not validate test semantics or replace human/external review.",
        ],
    }
    (HERE / "T6_VALIDATION.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"checks_total": len(checks), "checks_passed": passed, "checks_failed": out["checks_failed"]}, ensure_ascii=False, indent=2))
    if passed != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
