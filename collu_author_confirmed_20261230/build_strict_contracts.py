# -*- coding: utf-8 -*-
"""Freeze the project-owner-confirmed contracts in strict form.

This does not call any model or modify frozen artefacts.  It copies the
35 explicit contracts from the contract pilot, adds strict native return-type
contracts, and records the three confirmed test adjustments.
"""
from __future__ import annotations

import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PILOT = ROOT / "collu_contract_pilot_20261230"
NORM = ROOT / "collu_interface_normalization_20261230"

RETURN_TYPES = {
    "bool": [
        "mbpp/16", "mbpp/70", "mbpp/285", "mbpp/454", "mbpp/576",
        "mbpp/643", "mbpp/737", "mbpp/751", "mbpp/760", "mbpp/787",
        "mbpp/794", "mbpp/803", "mbpp/804",
    ],
    "int": [
        "mbpp/57", "mbpp/119", "mbpp/125", "mbpp/167", "mbpp/245",
        "mbpp/468", "mbpp/471", "mbpp/597", "mbpp/620", "mbpp/626",
        "mbpp/633", "mbpp/734", "mbpp/757", "mbpp/763", "mbpp/777",
        "mbpp/782", "mbpp/793",
    ],
    "numeric_not_bool": ["mbpp/137", "mbpp/721", "mbpp/742"],
    "tuple2_int_or_none": ["mbpp/160"],
    "str_even_odd": ["mbpp/781"],
}

EXTRA_CLARIFICATIONS = {
    "mbpp/137": (
        "Return numeric zeros/len(nums). The confirmed test comparison allows "
        "an absolute tolerance of 0.005 (two-decimal tolerance)."
    ),
    "mbpp/620": (
        "Return an int size. The final test does not accept a list of subset "
        "elements, even if a leniency layer could convert it."
    ),
    "mbpp/643": (
        "Words are delimited by whitespace; z may not be the first or last "
        "character of a word. Return bool, not a list or message string."
    ),
    "mbpp/737": "Return bool; do not return a regex match object.",
    "mbpp/781": (
        "Return exactly the strings 'Even' or 'Odd'; do not return bool or "
        "an integer divisor count."
    ),
    "mbpp/794": (
        "Return bool, not a list or regex match object; the matched substring "
        "must end at the end of the whole input text."
    ),
}


def main():
    contracts = json.loads((PILOT / "contract_specs.json").read_text(encoding="utf-8"))
    rules = json.loads((NORM / "repair_rules.json").read_text(encoding="utf-8"))["rules"]
    type_by_task = {
        key: kind
        for kind, keys in RETURN_TYPES.items()
        for key in keys
    }
    assert len(type_by_task) == len(contracts["tasks"]) == 35
    assert set(type_by_task) == set(contracts["tasks"]) == set(rules) - {"mbpp/743"}

    tasks = {}
    for key, contract in contracts["tasks"].items():
        rule = rules[key]
        task = dict(contract)
        task["return_type"] = type_by_task[key]
        task["api_repair"] = bool(rule.get("api_repair"))
        task["test_name"] = rule.get("test_name") or contract["function"].split("(")[0]
        task["arg_indices"] = rule.get("arg_indices")
        task["strict_type_check"] = True
        if key in EXTRA_CLARIFICATIONS:
            task["clarification"] = EXTRA_CLARIFICATIONS[key]
        tasks[key] = task

    out = {
        "experiment": "collu_author_confirmed_20261230",
        "status": "PROJECT_OWNER_CONFIRMED_STRICT_CONTRACTS",
        "date": "2026-12-30",
        "confirmation": {
            "reviewer": "user (project owner) via chat",
            "date": "2026-12-30",
            "form": "author_confirmation_20261230/author_review_form.csv",
            "record": "author_confirmation_20261230/CONFIRMATION_RECORD.md",
            "identity_note": (
                "This is the project owner's sign-off, not the original MBPP "
                "author and not independent human blind review."
            ),
        },
        "source_contracts": "collu_contract_pilot_20261230/contract_specs.json",
        "source_api_rules": "collu_interface_normalization_20261230/repair_rules.json",
        "excluded_tasks": {
            "mbpp/743": (
                "Confirmed excluded. Official tests themselves are inconsistent "
                "(expected lengths 9 and 13 from a 10-element input); no "
                "fabricated repair."
            )
        },
        "test_repairs": {
            "mbpp/137": {
                "kind": "absolute_tolerance",
                "abs_tol": 0.005,
                "reason": "Confirmed two-decimal tolerance for zeros/len(nums).",
            },
            "mbpp/626": {
                "kind": "drop_hidden_test",
                "contains": "triangle_area(-1)",
                "reason": "Confirmed negative radius is undefined.",
            },
            "mbpp/742": {
                "kind": "math_isclose",
                "rel_tol": 1e-12,
                "abs_tol": 1e-12,
                "reason": "Confirmed regular-tetrahedron area and tolerance.",
            },
        },
        "strictness": {
            "bool": "type(result) is bool",
            "int": "type(result) is int (bool is rejected)",
            "numeric_not_bool": "type(result) is int or float (bool is rejected)",
            "tuple2_int_or_none": (
                "result is None, or type(result) is tuple of length 2 with "
                "type(x) is int and type(y) is int"
            ),
            "str_even_odd": "type(result) is str; tests require 'Even' or 'Odd'",
            "note": (
                "L2/L2b representation leniency is not part of final labels. "
                "Test-side mapping after a strict type check only restores the "
                "original assertion's display representation."
            ),
        },
        "tasks": tasks,
    }
    path = HERE / "strict_contracts.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", path, "tasks", len(tasks), "types", {
        kind: len(keys) for kind, keys in RETURN_TYPES.items()
    })


if __name__ == "__main__":
    main()
