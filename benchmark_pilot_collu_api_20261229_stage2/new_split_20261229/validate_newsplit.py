# -*- coding: utf-8 -*-
"""Independent consistency checks for the stage2 new-split pilot (no model calls)."""
from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
EXPECTED_DATA_SHA = "39758cdfe8d7624ff4d717d3a6e851feece751a25898f0ab61247e74b23adb4d"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    checks = []

    def check(name: str, ok: bool, detail=None) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    data_path = HERE / "data" / "collu_newsplit_160.json"
    data_hash = sha(data_path)
    check("data_sha256_expected", data_hash == EXPECTED_DATA_SHA, data_hash)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    tbi = {t["task_index"]: t for t in tasks}
    check("task_count_160", len(tasks) == 160, len(tasks))
    check("dataset_80_80", dict(collections.Counter(t["dataset"] for t in tasks)) == {"humaneval": 80, "mbpp": 80})
    check("option_count_all_three", all(len(t["options"]) == 3 for t in tasks))
    check("one_correct_each", all(sum(int(o["is_correct"]) for o in t["options"]) == 1 for t in tasks))
    old = json.loads((HERE.parent.parent / "benchmark_pilot_collu_api_20261229" / "data" / "collu_selected_tasks.json").read_text(encoding="utf-8"))
    old_keys = {t["task_key"] for t in old["tasks"]}
    check("zero_overlap_with_old_75", len({t["task_key"] for t in tasks} & old_keys) == 0)

    manifest = json.loads((HERE / "preregistration_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in manifest["files_sha256"].items():
        actual = sha(HERE / rel)
        check(f"prereg_hash:{rel}", actual == expected, {"expected": expected, "actual": actual})

    summary_out = {}
    for model in MODELS:
        d = HERE / "results" / model
        recs = json.loads((d / "records_all.json").read_text(encoding="utf-8"))
        summary = json.loads((d / "summary_metrics.json").read_text(encoding="utf-8"))
        cost = json.loads((d / "cost.json").read_text(encoding="utf-8"))
        gate_audit = json.loads((d / "gate_audit.json").read_text(encoding="utf-8"))
        check(f"{model}:record_count_480", len(recs) == 480, len(recs))
        by_seed = collections.Counter(r["run_seed"] for r in recs)
        check(f"{model}:three_seeds_160_each", set(by_seed) == {20261229, 20261230, 20261231} and all(v == 160 for v in by_seed.values()), dict(by_seed))
        check(f"{model}:unique_seed_task_pairs", len({(r["run_seed"], r["task_index"]) for r in recs}) == 480)
        check(f"{model}:unique_response_ids", len({r["api_call"].get("response_id") for r in recs}) == 480)
        check(f"{model}:all_returned_requested_model", all(r["api_call"].get("model_returned") == model for r in recs))
        check(f"{model}:all_attempts_one", all(int(r["api_call"].get("attempts") or 0) == 1 for r in recs))
        check(f"{model}:no_missing_abc_letters", all(not r.get("missing_letters") for r in recs))
        check(f"{model}:all_finish_length", all(r.get("finish_reason") == "length" for r in recs))
        check(f"{model}:completion_tokens_one", all(int((r["api_call"].get("usage") or {}).get("completion_tokens") or 0) == 1 for r in recs))
        check(f"{model}:p_sums_one", all(abs(sum(r["p_by_candidate"]) - 1.0) < 1e-9 for r in recs))
        check(f"{model}:top1_is_argmax", all(r["top1_candidate"] == max(range(len(r["p_by_candidate"])), key=lambda i: r["p_by_candidate"][i]) for r in recs))
        check(f"{model}:top1_position_consistent", all(r["top1_presentation_position"] == r["option_order"].index(r["top1_candidate"]) for r in recs))
        check(f"{model}:p_top1_is_max", all(abs(r["p_top1"] - max(r["p_by_candidate"])) < 1e-9 for r in recs))
        check(f"{model}:labels_consistent", all(r["top1_correct"] == bool(tbi[r["task_index"]]["options"][r["top1_candidate"]]["is_correct"]) for r in recs))
        check(f"{model}:all_letters_evidence", all(all(L in r["letter_evidence"] and r["letter_evidence"][L] for L in "ABC") for r in recs))
        check(f"{model}:option_order_permutation", all(sorted(r["option_order"]) == [0, 1, 2] for r in recs))
        gen = collections.Counter(str(r.get("generated_token")) for r in recs)
        if model == "deepseek-flash":
            check("deepseek-flash:generated_D_anomaly_recorded_3_of_480", gen.get("D") == 3, dict(gen))

        b1_correct = sum(int(bool(r["top1_correct"])) for r in recs)
        i1_acc = [r for r in recs if r["gate_top1_pass"]]
        i1_correct = sum(int(bool(r["top1_correct"])) for r in i1_acc)
        check(f"{model}:b1_counts_recomputed",
              b1_correct == summary["pooled"]["b1"]["correct_accepted"]
              and summary["pooled"]["b1"]["accepted"] == 480
              and abs(summary["pooled"]["b1"]["precision"] - b1_correct / 480) < 1e-12,
              b1_correct)
        check(f"{model}:i1_counts_recomputed",
              len(i1_acc) == summary["pooled"]["i1"]["accepted"] and i1_correct == summary["pooled"]["i1"]["correct_accepted"]
              and abs(summary["pooled"]["i1"]["precision"] - i1_correct / len(i1_acc)) < 1e-12,
              {"accepted": len(i1_acc), "correct": i1_correct})
        check(f"{model}:gate_counts_match_summary",
              gate_audit["gate_top1_pass_count"] == len(i1_acc) and gate_audit["gate_consistency_total"] == 960
              and gate_audit["gate_timeout_or_error_top1"] == 0 and gate_audit["gate_timeout_or_error_sc"] == 0,
              {k: gate_audit[k] for k in ["gate_top1_pass_count", "gate_consistency_with_build", "gate_consistency_total", "gate_timeout_or_error_top1", "gate_timeout_or_error_sc"]})

        cost_sum = 0.0
        cost_ok = True
        for r in recs:
            a = r["api_call"]
            prices = a["prices"]
            recalculated = (a["cache_hit_tokens"] * prices["cache_hit"] + a["cache_miss_tokens"] * prices["cache_miss"] + a["completion_tokens"] * prices["output"]) / 1_000_000.0
            if abs(recalculated - a["cost_cny"]) > 1e-12:
                cost_ok = False
            cost_sum += recalculated
        check(f"{model}:per_call_cost_recomputed", cost_ok)
        check(f"{model}:total_cost_matches_summary", abs(cost_sum - cost["total_cost_cny"]) < 1e-9 and abs(cost_sum - summary["api_audit"]["total_cost_cny"]) < 1e-9, cost_sum)
        check(f"{model}:capability_gate_passed", bool(summary["capability_gate"]["passed"]))
        summary_out[model] = {
            "records": len(recs), "by_seed": dict(by_seed),
            "b1_correct": b1_correct, "b1_precision": b1_correct / 480,
            "capability_gate": summary["capability_gate"],
            "i1_accepted": len(i1_acc), "i1_precision": i1_correct / len(i1_acc),
            "total_cost_cny": cost_sum, "generated_tokens": dict(gen),
        }

    failed = [c for c in checks if not c["ok"]]
    out = {"experiment": "benchmark_pilot_collu_newsplit_20261229_validation",
           "data_sha256": data_hash, "n_checks": len(checks), "n_failed": len(failed),
           "all_ok": not failed, "checks": checks, "summary": summary_out}
    (HERE / "results" / "validation_checks.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"n_checks": len(checks), "n_failed": len(failed), "all_ok": not failed,
                      "failed": failed, "summary": summary_out}, ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
