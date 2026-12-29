# -*- coding: utf-8 -*-
"""Shared helpers for benchmark_pilot_collu_20261229.

Only standard-library code lives here so the data-builder and the model runner
use the exact same code-assembly and isolated test-execution routines.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# Built at runtime with repr(), so braces/backslashes in test or candidate code
# cannot break Python format strings.  Each test is executed in the same
# candidate namespace, in the order supplied by the caller.
HARNESS_TEMPLATE = r'''
import json

CODE = __CODE__
SETUP = __SETUP__
TESTS = __TESTS__

ns = {}
try:
    if SETUP:
        exec(compile(SETUP, "<test_setup_code>", "exec"), ns)
    exec(compile(CODE, "<candidate>", "exec"), ns)
except BaseException:
    print("RESULT:" + json.dumps([False] * len(TESTS)))
else:
    out = []
    for t in TESTS:
        try:
            exec(compile(t, "<test>", "exec"), ns)
            out.append(True)
        except BaseException:
            out.append(False)
    print("RESULT:" + json.dumps(out))
'''


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stable_int(text: str) -> int:
    """Non-cryptographic deterministic integer for a string."""
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)


def fn_name_of(row: dict) -> str | None:
    meta = row.get("meta") or {}
    name = meta.get("fn_name")
    return name if isinstance(name, str) and name else None


def tests_of_row(row: dict) -> tuple[list[str], str]:
    meta = row.get("meta") or {}
    dataset = row.get("dataset")
    if dataset == "humaneval":
        raw = meta.get("test_list") or []
    elif dataset == "mbpp":
        raw = meta.get("test") or []
    else:
        raw = []
    tests = [t for t in raw if isinstance(t, str) and t.strip()]
    setup = meta.get("test_setup_code") or ""
    return tests, setup if isinstance(setup, str) else ""


def assemble_code(row: dict, body: str | None) -> str | None:
    """Turn a Collu-Bench model_output/closest_gt body into full Python code.

    Returns only code that parses and defines the requested function at module
    level.  A candidate that cannot be assembled is not silently fixed; it is
    excluded as non-compilable.
    """
    if not isinstance(body, str) or not body.strip():
        return None
    meta = row.get("meta") or {}
    name = meta.get("fn_name")
    if not isinstance(name, str) or not name:
        return None
    base = meta.get("start_code") if row.get("dataset") == "humaneval" else meta.get("fn_def")
    base = base or ""
    candidates = []
    if re.search(r"(?m)^def\s+" + re.escape(name) + r"\s*\(", body):
        candidates.append(body)
    candidates.append(base + "\n" + body)
    for code in candidates:
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError, TypeError):
            continue
        if any(
            isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name
            for n in tree.body
        ):
            return code
    return None


def _minimal_env() -> dict:
    keep = {
        "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PATH", "PATHEXT",
        "PYTHONIOENCODING", "PYTHONUTF8", "TEMP", "TMP",
    }
    env = {k: v for k, v in os.environ.items() if k in keep}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def execute_tests(code: str, tests: list[str], setup: str = "", timeout: float = 8.0) -> dict:
    """Execute public benchmark code in an isolated Python subprocess.

    Returns {'results': [bool, ...], 'status': 'ok'/'timeout'/'error',
             'returncode': int|None, 'stderr_tail': str}.  The process is
    environment-stripped and timed out, but this is NOT a security sandbox
    for hostile code.  The code here comes from the public Collu-Bench rows.
    """
    tests = [t for t in tests if isinstance(t, str) and t.strip()]
    src = (
        HARNESS_TEMPLATE
        .replace("__CODE__", repr(code))
        .replace("__SETUP__", repr(setup or ""))
        .replace("__TESTS__", repr(tests))
    )
    fd, path = tempfile.mkstemp(prefix="collu_eval_", suffix=".py", dir=tempfile.gettempdir())
    os.close(fd)
    Path(path).write_text(src, encoding="utf-8")
    try:
        q = subprocess.run(
            [sys.executable, "-I", path],
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            env=_minimal_env(),
            cwd=tempfile.gettempdir(),
        )
    except subprocess.TimeoutExpired:
        Path(path).unlink(missing_ok=True)
        return {"results": [False] * len(tests), "status": "timeout", "returncode": None, "stderr_tail": ""}
    except Exception as e:  # defensive: record, never silently pass
        Path(path).unlink(missing_ok=True)
        return {"results": [False] * len(tests), "status": "error", "returncode": None, "stderr_tail": repr(e)[-500:]}
    Path(path).unlink(missing_ok=True)
    for line in reversed((q.stdout or "").splitlines()):
        if line.startswith("RESULT:"):
            try:
                vals = json.loads(line[len("RESULT:"):])
            except Exception:
                break
            if isinstance(vals, list) and len(vals) == len(tests):
                return {
                    "results": [bool(x) for x in vals],
                    "status": "ok",
                    "returncode": q.returncode,
                    "stderr_tail": (q.stderr or "")[-500:],
                }
    return {
        "results": [False] * len(tests),
        "status": "error",
        "returncode": q.returncode,
        "stderr_tail": (q.stderr or "")[-500:],
    }


def test_split_indices(n: int, seed: int) -> tuple[list[int], list[int]]:
    """Random visible/hidden split; visible = floor(n/2), preserving order."""
    if n < 2:
        raise ValueError("at least two tests are required for a split")
    idx = list(range(n))
    random.Random(seed).shuffle(idx)
    visible_n = n // 2
    visible = sorted(idx[:visible_n])
    hidden = sorted(idx[visible_n:])
    return visible, hidden


if __name__ == "__main__":
    # Tiny smoke test, not an experiment.
    code = "def f(x):\n    return x + 1\n"
    r = execute_tests(code, ["assert f(1) == 2", "assert f(2) == 4"])
    print(json.dumps(r, ensure_ascii=False))
