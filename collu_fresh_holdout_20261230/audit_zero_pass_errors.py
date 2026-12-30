# -*- coding: utf-8 -*-
"""Capture first failing-test exception types for the 36 zero-pass tasks.

This is a post hoc audit, not a new preregistered endpoint. It does not change
labels or results; it only explains why candidates failed the frozen tests.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
HARNESS = r'''
import json, traceback
CODE = __CODE__
SETUP = __SETUP__
TESTS = __TESTS__
ns = {}
out = []
try:
    if SETUP:
        exec(compile(SETUP, "<setup>", "exec"), ns)
    exec(compile(CODE, "<candidate>", "exec"), ns)
except BaseException as e:
    print("RESULT:" + json.dumps({"load_error": type(e).__name__ + ": " + str(e)[:300]}))
    raise SystemExit(0)
for t in TESTS:
    try:
        exec(compile(t, "<test>", "exec"), ns)
        out.append({"ok": True})
    except BaseException as e:
        out.append({"ok": False, "type": type(e).__name__, "message": str(e)[:300]})
print("RESULT:" + json.dumps(out))
'''


def minimal_env():
    keep = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PATH", "PATHEXT", "PYTHONIOENCODING", "PYTHONUTF8", "TEMP", "TMP"}
    env = {k: os.environ[k] for k in os.environ if k in keep}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def run_case(code: str, tests: list[str], setup: str, timeout: float) -> dict:
    src = (HARNESS.replace("__CODE__", repr(code)).replace("__SETUP__", repr(setup or "")).replace("__TESTS__", repr(tests)))
    fd, path = tempfile.mkstemp(prefix="zeroaudit_", suffix=".py", dir=tempfile.gettempdir())
    os.close(fd)
    Path(path).write_text(src, encoding="utf-8")
    try:
        q = subprocess.run([sys.executable, "-I", path], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=minimal_env(), cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired:
        Path(path).unlink(missing_ok=True)
        return {"status": "timeout", "results": [{"ok": False, "type": "TimeoutExpired", "message": ""}] * len(tests)}
    Path(path).unlink(missing_ok=True)
    for line in reversed((q.stdout or "").splitlines()):
        if line.startswith("RESULT:"):
            try:
                val = json.loads(line[len("RESULT:"):])
            except Exception:
                break
            if isinstance(val, dict) and "load_error" in val:
                return {"status": "load_error", **val, "results": [{"ok": False, "type": "LoadError", "message": val["load_error"]}] * len(tests)}
            if isinstance(val, list) and len(val) == len(tests):
                return {"status": "ok", "results": val}
            break
    return {"status": "error", "stderr_tail": (q.stderr or "")[-500:], "results": [{"ok": False, "type": "HarnessError", "message": ""}] * len(tests)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--out", default=str(BASE / "results" / "zero_pass_exception_diagnostics.json"))
    args = ap.parse_args()
    data = json.loads((BASE / "data" / "collu_fresh_holdout_120.json").read_text(encoding="utf-8"))
    tests = json.loads((BASE / "results" / "test_results.json").read_text(encoding="utf-8"))["results"]
    zp = json.loads((BASE / "results" / "zero_pass_tasks_raw.json").read_text(encoding="utf-8"))
    task_by_index = {t["task_index"]: t for t in data["tasks"]}
    out = {}
    t0 = time.time()
    for z in zp:
        ti = z["task_index"]
        task = task_by_index[ti]
        rows = []
        for o in task["options"]:
            key = f"{ti}:{o['candidate_index']}"
            rr = tests[key]
            vis_fail = [i for i, ok in enumerate(rr["visible"]["results"]) if not ok]
            hid_fail = [i for i, ok in enumerate(rr["hidden"]["results"]) if not ok]
            vdiag = run_case(o["code"], task["visible_tests"], task["test_setup_code"], args.timeout)
            hdiag = run_case(o["code"], task["hidden_tests"], task["test_setup_code"], args.timeout)
            rows.append({
                "candidate_index": o["candidate_index"],
                "source": o["source"],
                "source_model": o.get("source_model"),
                "visible_pass": not vis_fail,
                "hidden_pass": not hid_fail,
                "visible_failing_indices": vis_fail,
                "hidden_failing_indices": hid_fail,
                "visible_first_failure": next((x for x in vdiag["results"] if not x.get("ok")), None),
                "hidden_first_failure": next((x for x in hdiag["results"] if not x.get("ok")), None),
                "visible_status": vdiag["status"],
                "hidden_status": hdiag["status"],
            })
        out[z["task_key"]] = {
            "task_index": ti,
            "fn_name": task["fn_name"],
            "spec": task["spec"],
            "n_options": len(task["options"]),
            "tests_total": len(task["visible_tests"]) + len(task["hidden_tests"]),
            "candidates": rows,
        }
        print("done", z["task_key"], flush=True)
    dest = Path(args.out)
    dest.write_text(json.dumps({"date": "2026-12-30", "seconds": time.time() - t0, "tasks": out}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", dest)
    # compact console summary: first failure types
    for k, v in out.items():
        parts = []
        for c in v["candidates"]:
            vf = c["visible_first_failure"] or {}
            hf = c["hidden_first_failure"] or {}
            parts.append(f"{c['source']}:{c.get('source_model')} v={vf.get('type')} h={hf.get('type')}")
        print(k, " | ".join(parts))


if __name__ == "__main__":
    main()
