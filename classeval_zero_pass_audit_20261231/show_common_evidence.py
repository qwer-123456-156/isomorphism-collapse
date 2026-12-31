# -*- coding: utf-8 -*-
"""Print a compact, read-only evidence sheet for selected zero-pass tasks."""
from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "classeval_fresh_holdout_20261230"
RAW = HERE / "raw"


def test_method_sources(test_code: str, wanted: set[tuple[str, str]]) -> dict:
    tree = ast.parse(test_code)
    out = {}
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        for item in cls.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                key = (cls.name, item.name)
                if key in wanted:
                    out[key] = ast.get_source_segment(test_code, item)
    return out


def parse_blocks(stdout: str) -> dict:
    out = {}
    parts = re.split(r"(?m)^={70}\s*$", stdout)
    for part in parts:
        m = re.search(r"(?m)^(FAIL|ERROR): (\S+) \(([^)]+)\)", part)
        if not m:
            continue
        kind, test_name, dotted = m.groups()
        bits = dotted.split(".")
        cls_name, meth = bits[-2], bits[-1]
        out[(cls_name, meth)] = (kind, part.strip()[:1800])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("task_ids", nargs="+")
    args = ap.parse_args()
    tasks = {
        t["task_id"]: t
        for t in json.loads((PARENT / "data" / "classeval_tasks_87.json").read_text(encoding="utf-8"))["tasks"]
    }
    pools = {
        p["task_id"]: p
        for p in json.loads((PARENT / "results" / "candidate_pools.json").read_text(encoding="utf-8"))["pools"]
    }
    evidence = [
        json.loads(x)
        for x in (HERE / "results" / "failure_evidence.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    for tid in args.task_ids:
        t = tasks[tid]
        pool = pools[tid]
        rows = [r for r in evidence if r["task_id"] == tid]
        strong = [r for r in rows if r["generator_model"] in ("qwen4-max", "kimi-k3.1-pro")]
        common = None
        for r in strong:
            s = set()
            for header in r["sides"]["private"]["failure_headers"]:
                dotted = header.split("(", 1)[1].rsplit(")", 1)[0]
                bits = dotted.split(".")
                s.add((bits[-2], bits[-1]))
            common = s if common is None else (common & s)
        common = common or set()
        print("\n" + "#" * 80)
        print("TASK", tid, t["class_name"], "candidates", len(pool["options"]))
        print("#" * 80)
        print("SPEC:\n" + t["spec"])
        print("\nCOMMON PRIVATE FAILURES AMONG QWEN/KIMI:", sorted(common))
        sources = test_method_sources(t["test_code"], common)
        for key in sorted(sources):
            print("\nTEST SOURCE", key)
            print(sources[key])
        for r in rows:
            print("\nCANDIDATE", r["candidate_index"], r["generator_model"],
                  "public", r["sides"]["public"]["status"],
                  "private", r["sides"]["private"]["status"])
            for side in ("public", "private"):
                raw = json.loads((HERE / r["sides"][side]["raw_path"]).read_text(encoding="utf-8"))
                blocks = parse_blocks(raw["stdout"])
                for key in sorted(common):
                    if key in blocks:
                        kind, text = blocks[key]
                        print(f"  {side} {kind} {key}:")
                        print("   " + text[:900].replace("\n", "\n   "))
                        break
        print("\nOFFICIAL SOLUTION:\n" + t["source_solution"])


if __name__ == "__main__":
    main()
