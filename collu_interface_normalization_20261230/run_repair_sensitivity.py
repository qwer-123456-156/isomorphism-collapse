# -*- coding: utf-8 -*-
"""Post hoc interface/representation normalization sensitivity.

Uses only the frozen fresh-holdout data, test labels, and original top-1
selections. It performs no model calls and changes no original files.
"""
from __future__ import annotations

import collections
import csv
import json
import math
import re
import sys
import time
import hashlib
from pathlib import Path


BASE = Path(__file__).resolve().parent
HOLDOUT = BASE.parent / "collu_fresh_holdout_20261230"
sys.path.insert(0, str(HOLDOUT))
from collu_common import execute_tests  # noqa: E402

MODELS = ["deepseek-v4-pro", "deepseek-flash"]
LEVELS = [
    "L0_original",
    "L1_api",
    "L2_representation",
    "L2b_representation_plus",
    "L3_precision_edge",
]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def success(split_result: dict) -> bool:
    return split_result["status"] == "ok" and all(split_result["results"])


def frac(num: int, den: int):
    return {"num": num, "den": den, "value": (num / den) if den else None}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


NORM_SOURCE = {
    "match_labels": r'''
def _repair_norm(r):
    if isinstance(r, str) and r in ("Found a match!", "Not matched!"):
        return r
    return "Found a match!" if bool(r) else "Not matched!"
'''.strip(),
    "valid_invalid": r'''
def _repair_norm(r):
    if isinstance(r, str):
        if r in ("Valid", "Invalid"):
            return r
        return "Valid" if r else "Invalid"
    return "Valid" if bool(r) else "Invalid"
'''.strip(),
    "equal_length_labels": r'''
def _repair_norm(r):
    if isinstance(r, str):
        if r in ("All tuples have same length", "All tuples do not have same length"):
            return r
        return "All tuples have same length" if r else "All tuples do not have same length"
    return "All tuples have same length" if bool(r) else "All tuples do not have same length"
'''.strip(),
    "unique_labels": r'''
def _repair_norm(r):
    if isinstance(r, str):
        if r in ("YES", "NO"):
            return r
        return "YES" if r else "NO"
    return "YES" if bool(r) else "NO"
'''.strip(),
    "count_string": r'''
def _repair_norm(r):
    if isinstance(r, int) and not isinstance(r, bool):
        return str(r)
    return r
'''.strip(),
    "solution_repr": r'''
def _repair_norm(r):
    if r is None or r == "No solution":
        return "No solution"
    if isinstance(r, tuple):
        if len(r) == 2:
            return ("x = ", r[0], ", y = ", r[1])
        if len(r) == 5 and r[0] == "x = " and r[2] == ", y = ":
            return r
    return r
'''.strip(),
    "largest_subset_count": r'''
def _repair_norm(r):
    if isinstance(r, (list, tuple, set)):
        vals = list(r)
        ok = True
        for i in range(len(vals)):
            for j in range(i + 1, len(vals)):
                if vals[i] % vals[j] != 0 and vals[j] % vals[i] != 0:
                    ok = False
                    break
            if not ok:
                break
        if ok:
            return len(vals)
    return r
'''.strip(),
    "divisor_parity_strict": r'''
def _repair_norm(r):
    if isinstance(r, str):
        return r
    if isinstance(r, bool):
        return "Even" if r else "Odd"
    return r
'''.strip(),
    "divisor_parity_plus": r'''
def _repair_norm(r):
    if isinstance(r, str):
        return r
    if isinstance(r, bool):
        return "Even" if r else "Odd"
    if isinstance(r, int):
        return "Even" if r % 2 == 0 else "Odd"
    return r
'''.strip(),
    "round2": r'''
def _repair_norm(r):
    return round(r, 2)
'''.strip(),
}


def active_norm(rule: dict, level: str):
    if level == "L1_api":
        return None
    if level == "L2_representation":
        return rule.get("norm_strict")
    if level == "L2b_representation_plus":
        return rule.get("norm_plus")
    if level == "L3_precision_edge":
        return rule.get("norm_l3") or rule.get("norm_plus")
    return None


def adapter_code(task: dict, rule: dict, level: str) -> str:
    if level == "L0_original":
        return ""
    api_active = bool(rule.get("api_repair")) and level in (
        "L1_api",
        "L2_representation",
        "L2b_representation_plus",
        "L3_precision_edge",
    )
    norm_mode = active_norm(rule, level)
    if not api_active and not norm_mode:
        return ""
    fn = task["fn_name"]
    test_name = rule.get("test_name") or fn
    indices = rule.get("arg_indices")
    if indices is None:
        call = f"__repair_orig(*args)"
    else:
        call = f"__repair_orig({', '.join(f'args[{i}]' for i in indices)})"
    parts = []
    if norm_mode:
        parts.append(NORM_SOURCE[norm_mode])
    parts.append(f"__repair_orig = {fn}")
    parts.append(f"def {test_name}(*args):")
    if norm_mode:
        parts.append(f"    return _repair_norm({call})")
    else:
        parts.append(f"    return {call}")
    return "\n".join(parts) + "\n"


def adjusted_tests(task: dict, level: str):
    visible = list(task["visible_tests"])
    hidden = list(task["hidden_tests"])
    if level == "L3_precision_edge":
        if task["task_key"] == "mbpp/626":
            hidden = [s for s in hidden if "triangle_area(-1)" not in s]
        if task["task_key"] == "mbpp/742":
            def rewrite(s: str) -> str:
                m = re.fullmatch(
                    r"assert area_tetrahedron\((\d+)\)\s*==\s*([0-9.]+)",
                    s.strip(),
                )
                if not m:
                    raise ValueError("unexpected mbpp/742 test: " + s)
                side, expected = m.groups()
                return (
                    f"assert __import__('math').isclose("
                    f"area_tetrahedron({side}), {expected}, "
                    f"rel_tol=1e-12, abs_tol=1e-12)"
                )
            visible = [rewrite(s) for s in visible]
            hidden = [rewrite(s) for s in hidden]
    return visible, hidden


def labels_for(task: dict, level: str, rule: dict, original: dict):
    visible, hidden = adjusted_tests(task, level)
    code_adapter = adapter_code(task, rule, level)
    results = {}
    for option in task["options"]:
        ci = option["candidate_index"]
        if level == "L0_original":
            results[ci] = original
            continue
        code = option["code"] + "\n" + code_adapter
        compile(code, f"<repaired:{task['task_key']}:{ci}>", "exec")
        vis = execute_tests(code, visible, timeout=8.0)
        hid = execute_tests(code, hidden, timeout=8.0)
        results[ci] = {
            "visible": vis,
            "hidden": hid,
            "full": {
                "status": "ok" if vis["status"] == "ok" and hid["status"] == "ok" else "error",
                "results": list(vis["results"]) + list(hid["results"]),
                "stderr_tail": (vis.get("stderr_tail", "") + hid.get("stderr_tail", ""))[-500:],
            },
        }
    return results


def task_labels_original(tests: dict, task: dict):
    return {
        o["candidate_index"]: tests[f"{task['task_index']}:{o['candidate_index']}"]
        for o in task["options"]
    }


def compute_metrics(tasks, records, candidate_labels_by_task):
    by_model = {}
    for model in MODELS:
        rows = records[model]
        accepted = accepted_correct = accepted_wrong = 0
        false_rejects = 0
        b1 = 0
        zero_accept = zero_attempts = 0
        zero_keys = {
            t["task_key"] for t in tasks
            if sum(
                success(candidate_labels_by_task[t["task_key"]][o["candidate_index"]]["hidden"])
                for o in t["options"]
            ) == 0
        }
        for r in rows:
            t = next(x for x in tasks if x["task_index"] == r["task_index"])
            lab = candidate_labels_by_task[t["task_key"]][r["top1_candidate"]]
            v = success(lab["visible"])
            h = success(lab["hidden"])
            b1 += int(h)
            if v:
                accepted += 1
                accepted_correct += int(h)
                accepted_wrong += int(not h)
            if (not v) and h:
                false_rejects += 1
            if t["task_key"] in zero_keys:
                zero_attempts += 1
                zero_accept += int(v)
        by_model[model] = {
            "n_attempts": len(rows),
            "b1_hit": frac(b1, len(rows)),
            "coverage": frac(accepted, len(rows)),
            "precision": frac(accepted_correct, accepted),
            "accepted_correct": frac(accepted_correct, len(rows)),
            "accepted_wrong": frac(accepted_wrong, len(rows)),
            "top1_false_reject": frac(false_rejects, len(rows)),
            "zero_pass_attempts": zero_attempts,
            "zero_pass_accept": frac(zero_accept, zero_attempts),
        }
    candidate_matrix = collections.Counter()
    task_classes = collections.Counter()
    hidden_counts = {}
    for t in tasks:
        n_hidden = 0
        for o in t["options"]:
            v = success(candidate_labels_by_task[t["task_key"]][o["candidate_index"]]["visible"])
            h = success(candidate_labels_by_task[t["task_key"]][o["candidate_index"]]["hidden"])
            candidate_matrix[(v, h)] += 1
            n_hidden += int(h)
        task_classes[n_hidden] += 1
        hidden_counts[t["task_key"]] = n_hidden
    return {
        "by_model": by_model,
        "candidate_matrix": {
            f"visible_{str(v).lower()}_hidden_{str(h).lower()}": n
            for (v, h), n in sorted(candidate_matrix.items())
        },
        "task_classes_hidden": dict(sorted(task_classes.items())),
        "zero_pass_tasks": sorted(k for k, v in hidden_counts.items() if v == 0),
        "hidden_pass_count_by_task": hidden_counts,
    }


def main():
    started = time.time()
    rules = load_json(BASE / "repair_rules.json")
    manifest = load_json(BASE / "repair_manifest.json")
    data = load_json(HOLDOUT / "data" / "collu_fresh_holdout_120.json")
    tests = load_json(HOLDOUT / "results" / "test_results.json")["results"]
    records = {
        m: load_json(HOLDOUT / "results" / m / "records_all.json")
        for m in MODELS
    }
    tasks = data["tasks"]
    assert len(tasks) == 120
    hash_checks = {}
    for rel, expected in manifest["inputs_sha256"].items():
        actual = sha256(HOLDOUT / rel)
        hash_checks[rel] = actual == expected
        assert actual == expected, (rel, expected, actual)
    for rel, expected in manifest.get("analysis_files_sha256", {}).items():
        actual = sha256(BASE / rel)
        hash_checks[rel] = actual == expected
        assert actual == expected, (rel, expected, actual)
    assert len(rules["rules"]) == 36
    orig_zero = {
        t["task_key"] for t in tasks
        if all(
            not success(tests[f"{t['task_index']}:{o['candidate_index']}"]["hidden"])
            for o in t["options"]
        )
    }
    assert set(rules["rules"]) == orig_zero
    print("tasks", len(tasks), "rules", len(rules["rules"]))

    # Identity check: raw candidate code plus original tests must reproduce the
    # frozen labels for all 36 audit tasks, using the same harness.
    identity_mismatch = []
    zero_tasks = [t for t in tasks if t["task_key"] in rules["rules"]]
    assert len(zero_tasks) == 36
    for t in zero_tasks:
        original = task_labels_original(tests, t)
        for o in t["options"]:
            ci = o["candidate_index"]
            vis = execute_tests(o["code"], t["visible_tests"], timeout=8.0)
            hid = execute_tests(o["code"], t["hidden_tests"], timeout=8.0)
            if not (
                vis["status"] == original[ci]["visible"]["status"]
                and vis["results"] == original[ci]["visible"]["results"]
                and hid["status"] == original[ci]["hidden"]["status"]
                and hid["results"] == original[ci]["hidden"]["results"]
            ):
                identity_mismatch.append(
                    {"task_key": t["task_key"], "candidate_index": ci}
                )
    identity = {
        "tasks_checked": len(zero_tasks),
        "candidates_checked": sum(len(t["options"]) for t in zero_tasks),
        "identity_mismatch": identity_mismatch,
    }
    print("identity mismatches", len(identity_mismatch))

    labels_by_level = {}
    for level in LEVELS:
        labels_by_level[level] = {}
        for t in tasks:
            key = t["task_key"]
            original = task_labels_original(tests, t)
            if level == "L0_original" or key not in rules["rules"]:
                labels_by_level[level][key] = original
                continue
            rule = rules["rules"][key]
            if rule.get("unresolved"):
                labels_by_level[level][key] = original
                continue
            labels_by_level[level][key] = labels_for(t, level, rule, original)

    # Write candidate labels for the repaired 36 tasks.
    candidate_rows = []
    for t in zero_tasks:
        key = t["task_key"]
        for o in t["options"]:
            ci = o["candidate_index"]
            row = {
                "task_key": key,
                "candidate_index": ci,
                "source": o["source"],
                "source_model": o.get("source_model"),
                "unresolved": bool(rules["rules"][key].get("unresolved")),
            }
            for level in LEVELS:
                lab = labels_by_level[level][key][ci]
                row[f"{level}_visible"] = success(lab["visible"])
                row[f"{level}_hidden"] = success(lab["hidden"])
                row[f"{level}_visible_status"] = lab["visible"]["status"]
                row[f"{level}_hidden_status"] = lab["hidden"]["status"]
            candidate_rows.append(row)
    candidate_csv = BASE / "results" / "repair_candidate_labels.csv"
    candidate_csv.parent.mkdir(parents=True, exist_ok=True)
    with candidate_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(candidate_rows[0].keys()))
        writer.writeheader()
        writer.writerows(candidate_rows)

    # Per-task labels/counts.
    task_rows = []
    for t in zero_tasks:
        key = t["task_key"]
        row = {
            "task_key": key,
            "fn_name": t["fn_name"],
            "n_options": len(t["options"]),
            "unresolved": bool(rules["rules"][key].get("unresolved")),
            "original_hidden_pass_candidates": sum(
                success(labels_by_level["L0_original"][key][o["candidate_index"]]["hidden"])
                for o in t["options"]
            ),
        }
        for level in LEVELS[1:]:
            row[f"{level}_hidden_pass_candidates"] = sum(
                success(labels_by_level[level][key][o["candidate_index"]]["hidden"])
                for o in t["options"]
            )
        task_rows.append(row)
    task_csv = BASE / "results" / "repair_task_labels.csv"
    with task_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(task_rows[0].keys()))
        writer.writeheader()
        writer.writerows(task_rows)

    by_level = {}
    non_ok_statuses = []
    for level in LEVELS:
        candidate_labels_by_task = labels_by_level[level]
        by_level[level] = compute_metrics(tasks, records, candidate_labels_by_task)
        status_counts = collections.Counter()
        for t in tasks:
            for o in t["options"]:
                lab = candidate_labels_by_task[t["task_key"]][o["candidate_index"]]
                for split in ("visible", "hidden", "full"):
                    status_counts[f"{split}:{lab[split]['status']}"] += 1
                    if lab[split]["status"] != "ok":
                        non_ok_statuses.append(
                            {
                                "level": level,
                                "task_key": t["task_key"],
                                "candidate_index": o["candidate_index"],
                                "split": split,
                                "status": lab[split]["status"],
                            }
                        )
        by_level[level]["test_status_counts"] = dict(sorted(status_counts.items()))
    summary = {
        "experiment": "collu_interface_normalization_20261230",
        "description": "Post hoc test-side interface/representation normalization sensitivity; original top-1 choices reused; no model calls.",
        "levels": LEVELS,
        "base_commit": manifest["base_commit"],
        "identity_harness_check": identity,
        "input_hash_checks": hash_checks,
        "non_ok_statuses": non_ok_statuses,
        "seconds": round(time.time() - started, 3),
        "unresolved_tasks": rules["unresolved_tasks"],
        "source_inputs_sha256": manifest["inputs_sha256"],
        "by_level": by_level,
        "counts": {
            "tasks": 120,
            "candidates": 278,
            "attempts_per_model": 360,
            "zero_pass_audit_tasks": 36,
            "resolved_tasks": 35,
            "unresolved_tasks": 1,
        },
        "notes": [
            "Original labels are L0; L1/L2/L2b/L3 are test-side repair levels.",
            "No selector prompt, candidate text, candidate order, or top-1 choice was changed.",
            "Only one candidate status is non-ok after repair: mbpp/160 llama3_8b times out because its loop never terminates when called; it is counted as a candidate failure, not used as a pass.",
            "All results are post hoc and descriptive; no human review or external-model validation.",
        ],
    }
    summary_path = BASE / "results" / "repair_sensitivity_summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print("wrote", candidate_csv)
    print("wrote", task_csv)
    print("wrote", summary_path)
    for level in LEVELS:
        print(level, json.dumps(by_level[level]["task_classes_hidden"], ensure_ascii=False), {
            m: {
                "b1": by_level[level]["by_model"][m]["b1_hit"]["num"],
                "cov": by_level[level]["by_model"][m]["coverage"]["num"],
                "prec": (by_level[level]["by_model"][m]["precision"]["num"],
                         by_level[level]["by_model"][m]["precision"]["den"]),
                "zero": len(by_level[level]["zero_pass_tasks"]),
            }
            for m in MODELS
        })


if __name__ == "__main__":
    main()
