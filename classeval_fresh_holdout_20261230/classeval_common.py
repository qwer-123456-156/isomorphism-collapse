# -*- coding: utf-8 -*-
"""Shared, test-blind helpers for the ClassEval fresh holdout."""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW_DATA = HERE / "data" / "ClassEval_data.json"
TASKS_DATA = HERE / "data" / "classeval_tasks_87.json"
TEST_RUNNER = HERE / "run_selected_tests.py"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_tasks(path: Path = TASKS_DATA) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["tasks"]


def _dedupe(items: list[str]) -> list[str]:
    return sorted(set(items))


def test_class_methods(test_code: str, test_classes: list[str]) -> list[dict]:
    """Return (class, test method) pairs without changing test code."""
    tree = ast.parse(test_code)
    classes = {
        node.name: node for node in tree.body if isinstance(node, ast.ClassDef)
    }
    out: list[dict] = []
    for cls_name in test_classes:
        if cls_name not in classes:
            raise ValueError(f"test class not found in test AST: {cls_name}")
        node = classes[cls_name]
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                out.append({"test_class": cls_name, "test_method": item.name})
    if not out:
        raise ValueError("no test methods found")
    return out


def split_methods(task_id: str, methods: list[dict]) -> list[dict]:
    """Deterministic, test-result-blind public/private split at method level."""
    ordered = sorted(
        methods,
        key=lambda m: sha256_text(f"classeval-split|{task_id}|{m['test_class']}|{m['test_method']}"),
    )
    n = len(ordered)
    n_visible = max(2, n // 3)
    n_hidden = n - n_visible
    if n_visible < 2 or n_hidden < 4:
        raise ValueError(f"task {task_id}: need >=2 public and >=4 private methods, got {n} total")
    rows = []
    for i, item in enumerate(ordered):
        rows.append({
            **item,
            "side": "public" if i < n_visible else "private",
            "split_hash": sha256_text(f"classeval-split|{task_id}|{item['test_class']}|{item['test_method']}"),
        })
    return rows


def task_imports(tasks_data: dict) -> list[str]:
    return _dedupe([str(x) for x in (tasks_data.get("import_statement") or [])])


def required_method_names(skeleton: str, class_name: str) -> list[str]:
    tree = ast.parse(skeleton)
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return [
                item.name
                for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
    raise ValueError(f"class {class_name} not found in skeleton")


def validate_generated_code(code: str, class_name: str, required_methods: list[str]) -> tuple[bool, str | None, dict]:
    """Syntax/interface validation only; never executes task tests."""
    try:
        tree = ast.parse(code)
    except Exception as exc:
        return False, f"parse_error: {type(exc).__name__}: {str(exc)[:300]}", {}
    try:
        compile(code, f"<candidate:{class_name}>", "exec")
    except Exception as exc:
        return False, f"compile_error: {type(exc).__name__}: {str(exc)[:300]}", {}
    class_nodes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name]
    if not class_nodes:
        return False, f"class_not_defined_at_module_level: {class_name}", {}
    node = class_nodes[0]
    present = {
        item.name for item in node.body
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    missing = [m for m in required_methods if m not in present]
    info = {
        "class_defined": True,
        "methods_present": sorted(present),
        "required_methods": list(required_methods),
        "missing_required_methods": missing,
    }
    if missing:
        return False, f"missing_required_methods: {missing}", info
    return True, None, info


def extract_code(text: str) -> tuple[str, str | None]:
    """Extract the first fenced block; otherwise use the stripped response."""
    import re
    blocks = re.findall(r"```(?:python)?\s*(.*?)```", text or "", flags=re.DOTALL)
    if blocks:
        return blocks[0].strip(), "first_fenced_block"
    return (text or "").strip(), None


def external_imports(raw_task: dict) -> list[str]:
    src = "\n".join(
        [
            "\n".join(raw_task.get("import_statement") or []),
            raw_task["skeleton"],
            raw_task["solution_code"],
            raw_task["test"],
        ]
    )
    tree = ast.parse(src)
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                modules.add(node.module.split(".")[0])
    missing = []
    for mod in sorted(modules):
        if mod in sys.stdlib_module_names:
            continue
        if importlib.util.find_spec(mod) is None:
            missing.append(mod)
    return missing


def run_test_group(
    task: dict,
    candidate_code: str,
    methods: list[dict],
    workdir: Path,
    timeout_seconds: float = 60.0,
) -> dict:
    """Execute selected unittest methods in an isolated subprocess."""
    if not methods:
        raise ValueError("empty test method list")
    payload = [[m["test_class"], m["test_method"]] for m in methods]
    imports = "\n".join(task.get("imports") or [])
    full_source = (
        "# -*- coding: utf-8 -*-\n"
        + imports
        + "\n\n# ---- candidate code (do not modify) ----\n"
        + candidate_code
        + "\n\n# ---- frozen ClassEval tests (do not modify) ----\n"
        + task["test_code"]
        + "\n"
    )
    tdir = Path(workdir).resolve()
    if not tdir.is_dir():
        raise RuntimeError(f"pre-created workdir is required: {tdir}")
    candidate_path = tdir / "candidate_under_test.py"
    candidate_path.write_text(full_source, encoding="utf-8")
    env = {
        "SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"),
        "PATH": os.environ.get("PATH", r"C:\Windows\System32"),
        "TEMP": str(tdir),
        "TMP": str(tdir),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONHASHSEED": "0",
    }
    cmd = [
        sys.executable,
        "-I",
        str(TEST_RUNNER),
        str(candidate_path),
        json.dumps(payload, ensure_ascii=False),
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(tdir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
        )
        timed_out = False
        rc = proc.returncode
        stdout = proc.stdout
        stderr = proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = None
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
    marker = "__CLASSEVAL_RESULT__"
    result = None
    for line in stdout.splitlines():
        if line.startswith(marker):
            try:
                result = json.loads(line[len(marker):])
            except Exception:
                result = None
    if timed_out:
        status = "fail"
        reason = f"timeout>{timeout_seconds}s"
    elif result is not None:
        status = "pass" if result.get("success") else "fail"
        reason = None if status == "pass" else "unittest_failure_or_error"
    else:
        # Candidate syntax and class/interface are checked before this point.
        # No runner marker means importing/running the candidate failed.
        status = "fail"
        reason = "candidate_import_or_runner_failed_without_result"
    return {
        "status": status,
        "reason": reason,
        "timed_out": timed_out,
        "returncode": rc,
        "result": result,
        "stderr_tail": stderr[-2000:],
        "stdout_tail": stdout[-2000:],
    }
