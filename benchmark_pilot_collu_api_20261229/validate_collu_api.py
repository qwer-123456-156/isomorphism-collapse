# -*- coding: utf-8 -*-
"""Independent consistency checks for the hosted-API pilot.

This script reads the saved records and summaries; it does not call a model.
"""
from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["deepseek-v4-pro", "deepseek-flash"]
EXPECTED_DATA_SHA = "44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df"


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

    data_path = HERE / "data" / "collu_selected_tasks.json"
    data_hash = sha(data_path)
    check("data_sha256_expected", data_hash == EXPECTED_DATA_SHA, data_hash)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    tbi = {t["task_index"]: t for t in tasks}
    check("task_count", len(tasks) == 75, len(tasks))
    check("option_count_all_three", all(len(t["options"]) == 3 for t in tasks))
    check("one_correct_each", all(sum(int(o["is_correct"]) for o in t["options"]) == 1 for t in tasks))

    manifest = json.loads((HERE / "preregistration_manifest_before_full_run.json").read_text(encoding="utf-8"))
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
        check(f"{model}:record_count_225", len(recs) == 225, len(recs))
        by_seed = collections.Counter(r["run_seed"] for r in recs)
        check(f"{model}:three_seeds_75_each", set(by_seed) == {20261229, 20261230, 20261231} and all(v == 75 for v in by_seed.values()), dict(by_seed))
        check(f"{model}:unique_seed_task_pairs", len({(r["run_seed"], r["task_index"]) for r in recs}) == 225)
        check(f"{model}:unique_response_ids", len({r["api_call"].get("response_id") for r in recs}) == 225)
        check(f"{model}:all_returned_requested_model", all(r["api_call"].get("model_returned") == model for r in recs))
        check(f"{model}:all_attempts_one", all(int(r["api_call"].get("attempts") or 0) == 1 for r in recs))
        check(f"{model}:no_missing_letters", all(not r.get("missing_letters") for r in recs))
        check(f"{model}:all_finish_length", all(r.get("finish_reason") == "length" for r in recs))
        check(f"{model}:completion_tokens_one", all(int((r["api_call"].get("usage") or {}).get("completion_tokens") or 0) == 1 for r in recs))
        check(f"{model}:p_sums_one", all(abs(sum(r["p_by_candidate"]) - 1.0) < 1e-9 for r in recs))
        check(f"{model}:top1_is_argmax", all(r["top1_candidate"] == max(range(len(r["p_by_candidate"])), key=lambda i: r["p_by_candidate"][i]) for r in recs))
        check(f"{model}:top1_position_consistent", all(r["top1_presentation_position"] == r["option_order"].index(r["top1_candidate"]) for r in recs))
        check(f"{model}:p_top1_is_max", all(abs(r["p_top1"] - max(r["p_by_candidate"])) < 1e-9 for r in recs))
        check(f"{model}:labels_consistent", all(r["top1_correct"] == bool(tbi[r["task_index"]]["options"][r["top1_candidate"]]["is_correct"]) for r in recs))
        check(f"{model}:all_letters_evidence", all(all(L in r["letter_evidence"] and r["letter_evidence"][L] for L in "ABC") for r in recs))
        check(f"{model}:option_order_permutation", all(sorted(r["option_order"]) == [0, 1, 2] for r in recs))

        # Recompute primary policy counts directly from records.
        b1_correct = sum(int(bool(r["top1_correct"])) for r in recs)
        i1_acc = [r for r in recs if r["gate_top1_pass"]]
        i1_correct = sum(int(bool(r["top1_correct"])) for r in i1_acc)
        i1_precision = i1_correct / len(i1_acc) if i1_acc else None
        i2_acc = [r for r in recs if r["gate_sc_pass"]]
        i2_correct = sum(int(bool(r["sc_winner_correct"])) for r in i2_acc)
        i2_precision = i2_correct / len(i2_acc) if i2_acc else None
        b2_acc = [r for r in recs if r["p_top1"] >= 0.5]
        b2_correct = sum(int(bool(r["top1_correct"])) for r in b2_acc)
        b2_precision = b2_correct / len(b2_acc) if b2_acc else None
        check(f"{model}:b1_correct_recomputed",
              b1_correct == summary["pooled"]["b1"]["correct_accepted"]
              and summary["pooled"]["b1"]["accepted"] == 225
              and abs(summary["pooled"]["b1"]["precision"] - b1_correct / 225) < 1e-12,
              b1_correct)
        check(f"{model}:i1_counts_recomputed",
              len(i1_acc) == summary["pooled"]["i1"]["accepted"] and i1_correct == summary["pooled"]["i1"]["correct_accepted"] and i1_precision == summary["pooled"]["i1"]["precision"],
              {"accepted": len(i1_acc), "correct": i1_correct, "precision": i1_precision})
        check(f"{model}:i2_counts_recomputed",
              len(i2_acc) == summary["pooled"]["i2"]["accepted"] and i2_correct == summary["pooled"]["i2"]["correct_accepted"] and i2_precision == summary["pooled"]["i2"]["precision"],
              {"accepted": len(i2_acc), "correct": i2_correct, "precision": i2_precision})
        check(f"{model}:b2_counts_recomputed",
              len(b2_acc) == summary["pooled"]["b2"]["accepted"] and b2_precision == summary["pooled"]["b2"]["precision"],
              {"accepted": len(b2_acc), "precision": b2_precision})

        # Recompute each per-call cost from the prices stored with its usage.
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
        check(f"{model}:gate_audit_matches_records",
              gate_audit["gate_top1_pass_count"] == len(i1_acc) and gate_audit["gate_sc_pass_count"] == len(i2_acc) and gate_audit["gate_consistency_total"] == 450 and gate_audit["gate_timeout_or_error_top1"] == 0 and gate_audit["gate_timeout_or_error_sc"] == 0,
              {k: gate_audit[k] for k in ["gate_top1_pass_count", "gate_sc_pass_count", "gate_consistency_with_build", "gate_consistency_total", "gate_timeout_or_error_top1", "gate_timeout_or_error_sc"]})

        summary_out[model] = {
            "records": len(recs),
            "by_seed": dict(by_seed),
            "b1_correct": b1_correct,
            "i1_accepted": len(i1_acc),
            "i1_correct": i1_correct,
            "i1_precision": i1_precision,
            "i1_review": 225 - len(i1_acc),
            "i2_accepted": len(i2_acc),
            "i2_correct": i2_correct,
            "i2_precision": i2_precision,
            "i2_review": 225 - len(i2_acc),
            "b2_accepted": len(b2_acc),
            "b2_precision": b2_precision,
            "cost_cny": cost_sum,
            "gate_consistency": f"{gate_audit['gate_consistency_with_build']}/{gate_audit['gate_consistency_total']}",
        }

    # Optional secret-leak check: the locally stored token must not occur in any
    # repository file in this experiment directory. Never print the token.
    leaked = None
    try:
        from pathlib import Path
        import re
        cred = Path.home() / ".dsh" / ".credentials.yaml"
        if cred.exists():
            token = None
            lines = cred.read_text(encoding="utf-8").splitlines()
            start = next(i for i, ln in enumerate(lines) if ln.strip() == "deepseek-account-platform/default:")
            for ln in lines[start + 1:]:
                if ln.strip() and (len(ln) - len(ln.lstrip(" "))) <= 2:
                    break
                m = re.match(r"^\s+token:\s*(.+?)\s*$", ln)
                if m:
                    token = m.group(1).strip().strip("\"'")
                    break
            if token:
                hits = []
                for p in HERE.rglob("*"):
                    if p.is_file() and p.suffix.lower() in {".md", ".json", ".csv", ".txt", ".py", ".yaml", ".yml"}:
                        try:
                            if token in p.read_text(encoding="utf-8", errors="ignore"):
                                hits.append(p.relative_to(HERE).as_posix())
                        except Exception:
                            pass
                leaked = len(hits)
                check("no_dsh_token_in_experiment_text_files", not hits, hits)
    except Exception as e:
        check("token_leak_scan", False, type(e).__name__ + ": " + str(e)[:200])

    failed = [c for c in checks if not c["ok"]]
    out = {
        "experiment": "benchmark_pilot_collu_api_20261229",
        "data_sha256": data_hash,
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "failed_checks": failed,
        "token_leak_scan_hits": leaked,
        "models": summary_out,
        "checks": checks,
    }
    (HERE / "validation_checks.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ["checks_total", "checks_passed", "checks_failed", "token_leak_scan_hits", "models"]}, ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
