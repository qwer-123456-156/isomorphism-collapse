# -*- coding: utf-8 -*-
"""Strict evaluator for the 35 project-owner-confirmed task contracts.

The candidate code is never edited.  A small adapter around the candidate's
function enforces the confirmed native return type FIRST, and only then maps a
valid native value back to the representation used by the original assertions.
This keeps the original assertions while preventing L2/L2b-style leniency from
changing the final pass label.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FRESH = ROOT / "collu_fresh_holdout_20261230"
sys.path.insert(0, str(FRESH))
from collu_common import execute_tests  # noqa: E402


BOOL_LABEL_MAP = {
    "mbpp/16": ("Found a match!", "Not matched!"),
    "mbpp/70": (
        "All tuples have same length",
        "All tuples do not have same length",
    ),
    "mbpp/285": ("Found a match!", "Not matched!"),
    "mbpp/454": ("Found a match!", "Not matched!"),
    "mbpp/643": ("Found a match!", "Not matched!"),
    "mbpp/737": ("Valid", "Invalid"),
    "mbpp/760": ("YES", "NO"),
    "mbpp/787": ("Found a match!", "Not matched!"),
    "mbpp/794": ("Found a match!", "Not matched!"),
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def success(split_result: dict) -> bool:
    return split_result["status"] == "ok" and all(split_result["results"])


def adjusted_tests(task: dict, contract_doc: dict):
    """Apply only the three confirmed test adjustments."""
    key = task["task_key"]
    visible = list(task["visible_tests"])
    hidden = list(task["hidden_tests"])
    edits = contract_doc["test_repairs"]
    if key == "mbpp/137":
        tol = edits[key]["abs_tol"]
        pattern = re.compile(r"^assert zero_count\((.+)\)\s*==\s*([0-9.]+)$")
        changed = 0

        def rewrite_137(m):
            nonlocal changed
            changed += 1
            return (
                f"assert abs(zero_count({m.group(1)}) - {m.group(2)}) "
                f"<= {tol}"
            )

        visible = [pattern.sub(rewrite_137, s) for s in visible]
        hidden = [pattern.sub(rewrite_137, s) for s in hidden]
        if changed != 3:
            raise AssertionError(("mbpp/137 expected 3 assertions", changed))
    elif key == "mbpp/626":
        needle = edits[key]["contains"]
        before = len(hidden)
        hidden = [s for s in hidden if needle not in s]
        if len(hidden) != before - 1:
            raise AssertionError(("mbpp/626 expected one dropped test", before, hidden))
    elif key == "mbpp/742":
        rel = edits[key]["rel_tol"]
        a_tol = edits[key]["abs_tol"]
        pattern = re.compile(
            r"^assert area_tetrahedron\((\d+)\)\s*==\s*([0-9.]+)$"
        )
        changed = 0

        def rewrite_742(m):
            nonlocal changed
            changed += 1
            return (
                f"assert __import__('math').isclose("
                f"area_tetrahedron({m.group(1)}), {m.group(2)}, "
                f"rel_tol={rel}, abs_tol={a_tol})"
            )

        visible = [pattern.sub(rewrite_742, s) for s in visible]
        hidden = [pattern.sub(rewrite_742, s) for s in hidden]
        if changed != 3:
            raise AssertionError(("mbpp/742 expected 3 assertions", changed))
    return visible, hidden


def adapter_code(task: dict, contract: dict) -> str:
    """Build a test-side adapter that checks the confirmed return type."""
    key = task["task_key"]
    original_name = task["fn_name"]
    test_name = contract["test_name"]
    indices = contract["arg_indices"]
    if indices is None:
        call = "__strict_orig(*args)"
    else:
        call = "__strict_orig(" + ", ".join(f"args[{i}]" for i in indices) + ")"
    return_type = contract["return_type"]
    parts = [f"__strict_orig = {original_name}", f"def {test_name}(*args):", f"    r = {call}"]
    if return_type == "bool":
        parts.append("    if type(r) is not bool:")
        parts.append("        raise TypeError('strict contract: expected bool')")
        mapping = BOOL_LABEL_MAP.get(key)
        if mapping:
            true_label, false_label = mapping
            parts.append(
                "    return "
                + repr(true_label)
                + " if r else "
                + repr(false_label)
            )
        else:
            parts.append("    return r")
    elif return_type == "int":
        parts.append("    if type(r) is not int:")
        parts.append("        raise TypeError('strict contract: expected int')")
        if key == "mbpp/757":
            # Native int is required; original assertions still display a count
            # as a string.  Mapping happens only after the type check above.
            parts.append("    return str(r)")
        else:
            parts.append("    return r")
    elif return_type == "numeric_not_bool":
        parts.append("    if type(r) not in (int, float):")
        parts.append(
            "        raise TypeError('strict contract: expected numeric, not bool')"
        )
        parts.append("    return r")
    elif return_type == "tuple2_int_or_none":
        parts.append("    if r is None:")
        parts.append("        return 'No solution'")
        parts.append(
            "    if not (type(r) is tuple and len(r) == 2 "
            "and type(r[0]) is int and type(r[1]) is int):"
        )
        parts.append(
            "        raise TypeError('strict contract: expected (int, int) or None')"
        )
        parts.append("    return ('x = ', r[0], ', y = ', r[1])")
    elif return_type == "str_even_odd":
        parts.append("    if type(r) is not str:")
        parts.append("        raise TypeError('strict contract: expected str')")
        parts.append("    return r")
    else:
        raise ValueError((key, return_type))
    return "\n".join(parts) + "\n"


def labels_for_task(task: dict, contract_doc: dict, timeout: float = 8.0) -> dict:
    key = task["task_key"]
    contract = contract_doc["tasks"][key]
    visible, hidden = adjusted_tests(task, contract_doc)
    adapter = adapter_code(task, contract)
    out = {}
    for option in task["options"]:
        ci = option["candidate_index"]
        code = option["code"] + "\n" + adapter
        compile(code, f"<strict:{key}:{ci}>", "exec")
        vis = execute_tests(
            code,
            visible,
            setup=task.get("test_setup_code") or "",
            timeout=timeout,
        )
        hid = execute_tests(
            code,
            hidden,
            setup=task.get("test_setup_code") or "",
            timeout=timeout,
        )
        out[ci] = {
            "visible": vis,
            "hidden": hid,
            "full": {
                "status": "ok" if vis["status"] == "ok" and hid["status"] == "ok" else "error",
                "results": list(vis["results"]) + list(hid["results"]),
                "stderr_tail": (
                    vis.get("stderr_tail", "") + hid.get("stderr_tail", "")
                )[-500:],
            },
        }
    return out


def summarize_tasks(tasks: list[dict], labels_by_task: dict) -> dict:
    classes = collections.Counter()
    matrix = collections.Counter()
    hidden_counts = {}
    visible_counts = {}
    zero_tasks = []
    status_counts = collections.Counter()
    for task in tasks:
        key = task["task_key"]
        nh = nv = 0
        for option in task["options"]:
            ci = option["candidate_index"]
            lab = labels_by_task[key][ci]
            v = success(lab["visible"])
            h = success(lab["hidden"])
            nv += int(v)
            nh += int(h)
            matrix[(v, h)] += 1
            for split in ("visible", "hidden", "full"):
                status_counts[f"{split}:{lab[split]['status']}"] += 1
        classes[nh] += 1
        hidden_counts[key] = nh
        visible_counts[key] = nv
        if nh == 0:
            zero_tasks.append(key)
    return {
        "n_tasks": len(tasks),
        "n_candidates": sum(len(t["options"]) for t in tasks),
        "task_classes_hidden": {str(k): v for k, v in sorted(classes.items())},
        "zero_pass_tasks": sorted(zero_tasks),
        "hidden_pass_count_by_task": hidden_counts,
        "visible_pass_count_by_task": visible_counts,
        "candidate_visible_hidden_matrix": {
            f"visible_{str(v).lower()}_hidden_{str(h).lower()}": n
            for (v, h), n in sorted(matrix.items())
        },
        "test_status_counts": dict(sorted(status_counts.items())),
    }


def assert_adapter_behavior(contract_doc: dict):
    """Small offline checks that the strict adapter rejects wrong types."""
    probes = [
        (
            {
                "task_key": "mbpp/16",
                "fn_name": "text_lowercase_underscore",
                "visible_tests": ["assert text_lowercase_underscore('a_b') == ('Found a match!')"],
                "hidden_tests": [],
                "options": [
                    {"candidate_index": 0, "code": "def text_lowercase_underscore(text):\n    return True\n"},
                    {"candidate_index": 1, "code": "def text_lowercase_underscore(text):\n    return 'Found a match!'\n"},
                ],
            },
            {0: True, 1: False},
        ),
        (
            {
                "task_key": "mbpp/781",
                "fn_name": "count_divisors",
                "visible_tests": ['assert count_Divisors(100) == "Odd"'],
                "hidden_tests": [],
                "options": [
                    {"candidate_index": 0, "code": "def count_divisors(n):\n    return 'Odd'\n"},
                    {"candidate_index": 1, "code": "def count_divisors(n):\n    return True\n"},
                    {"candidate_index": 2, "code": "def count_divisors(n):\n    return 2\n"},
                ],
            },
            {0: True, 1: False, 2: False},
        ),
        (
            {
                "task_key": "mbpp/757",
                "fn_name": "count_reverse_pairs",
                "visible_tests": ["assert count_reverse_pairs(['a','a']) == '1'"],
                "hidden_tests": [],
                "options": [
                    {"candidate_index": 0, "code": "def count_reverse_pairs(x):\n    return 1\n"},
                    {"candidate_index": 1, "code": "def count_reverse_pairs(x):\n    return '1'\n"},
                ],
            },
            {0: True, 1: False},
        ),
        (
            {
                "task_key": "mbpp/160",
                "fn_name": "find_solution",
                "visible_tests": ["assert solution(2, 3, 7) == ('x = ', 2, ', y = ', 1)"],
                "hidden_tests": [],
                "options": [
                    {
                        "candidate_index": 0,
                        "code": "def find_solution(a, b, n):\n    return (2, 1)\n",
                    },
                    {
                        "candidate_index": 1,
                        "code": "def find_solution(a, b, n):\n    return ('x = ', 2, ', y = ', 1)\n",
                    },
                    {
                        "candidate_index": 2,
                        "code": "def find_solution(a, b, n):\n    return (2.0, 1)\n",
                    },
                ],
            },
            {0: True, 1: False, 2: False},
        ),
    ]
    checks = []
    for task, expected in probes:
        labels = labels_for_task(task, contract_doc)
        for ci, want in expected.items():
            got = success(labels[ci]["visible"])
            checks.append({
                "task_key": task["task_key"],
                "candidate_index": ci,
                "expected": want,
                "got": got,
                "ok": got == want,
            })
    failed = [c for c in checks if not c["ok"]]
    if failed:
        raise AssertionError(("strict adapter smoke test failed", failed))
    return checks


def main():
    contract_doc = load_json(HERE / "strict_contracts.json")
    data = load_json(FRESH / "data" / "collu_fresh_holdout_120.json")
    tasks = {t["task_key"]: t for t in data["tasks"]}
    checks = assert_adapter_behavior(contract_doc)
    print("strict adapter smoke checks", sum(c["ok"] for c in checks), "/", len(checks))
    for key in contract_doc["tasks"]:
        task = tasks[key]
        visible, hidden = adjusted_tests(task, contract_doc)
        adapter = adapter_code(task, contract_doc["tasks"][key])
        compile("def _probe():\n    pass\n" + adapter, f"<adapter:{key}>", "exec")
        print(
            "adapter", key, contract_doc["tasks"][key]["return_type"],
            "tests", len(task["visible_tests"]), "->", len(visible),
            len(task["hidden_tests"]), "->", len(hidden),
        )


if __name__ == "__main__":
    main()
