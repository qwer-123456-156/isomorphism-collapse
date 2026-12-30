# -*- coding: utf-8 -*-
"""Core implementation for VerifyKit v0.1.

Design choices:
- Standard library only.
- No execution of candidate code. Running untrusted code is outside this toolkit.
- A v0.1 run requires at least two named reviewers and both hard-coded orders.
- Primary classification is the conservative, cross-order consensus rule.
"""
from __future__ import annotations

import collections
import csv
import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.1.1"
VERDICTS = ("satisfies", "violates", "uncertain")
ORDERS = ("spec_first", "code_first")
REQUIRED_KEYS = {"verdict", "failed_requirement", "counterexample", "reason"}
POLICY = (
    "Per reviewer x item: all expected orders must be valid and have the same verdict; "
    "otherwise the reviewer item verdict is split. A = every reviewer item verdict is violates; "
    "C = every reviewer item verdict is satisfies; B = everything else. "
    "Task level is conservative: A only if all its candidates are A, C only if all are C, else B."
)
ACTION = {
    "A": "priority_verify_counterexample",
    "B": "keep_for_independent_review",
    "C": "record_no_unanimous_violation",
}
DEFAULT_INSTRUCTIONS = Path(__file__).resolve().parent.parent / "templates" / "reviewer_instructions.md"


class KitError(ValueError):
    """Raised for invalid kit inputs or unsafe run layouts."""


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_items(path: Path) -> list[dict[str, Any]]:
    """Read items from a JSON list or JSONL and validate required fields."""
    text = path.read_text(encoding="utf-8-sig")
    data: Any
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            # A normal JSON object may be either {"items": [...]} or a single item.
            data = data["items"] if "items" in data else [data]
    except json.JSONDecodeError:
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    if not isinstance(data, list):
        raise KitError("items must be a JSON list, a JSON object with an 'items' list, or JSONL")

    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, raw in enumerate(data):
        if not isinstance(raw, dict):
            raise KitError(f"item #{index} is not an object")
        for key in ("item_id", "task_id", "problem_statement", "candidate_code"):
            if key not in raw:
                raise KitError(f"item #{index} is missing required field {key!r}")
            if not isinstance(raw[key], str):
                raise KitError(f"item #{index} field {key!r} must be a string")
        item_id = raw["item_id"].strip()
        task_id = raw["task_id"].strip()
        if not item_id or not task_id:
            raise KitError(f"item #{index} has an empty item_id or task_id")
        if item_id in seen:
            raise KitError(f"duplicate item_id: {item_id!r}")
        if not raw["problem_statement"].strip():
            raise KitError(f"item {item_id!r} has an empty problem_statement")
        if not raw["candidate_code"].strip():
            raise KitError(f"item {item_id!r} has an empty candidate_code")
        seen.add(item_id)
        meta = raw.get("meta", {})
        if not isinstance(meta, dict):
            raise KitError(f"item {item_id!r} meta must be an object when present")
        items.append(
            {
                "item_id": item_id,
                "task_id": task_id,
                "problem_statement": raw["problem_statement"],
                "candidate_code": raw["candidate_code"],
                "meta": meta,
            }
        )
    if not items:
        raise KitError("items must not be empty")
    return items


def _render_job(item: dict[str, Any], order: str, instructions: str) -> str:
    problem = item["problem_statement"].rstrip()
    code = item["candidate_code"].rstrip()
    problem_block = (
        "<<<PROBLEM_STATEMENT>>>\n" + problem + "\n<<<END_PROBLEM_STATEMENT>>>"
    )
    code_block = "<<<CANDIDATE_CODE>>>\n" + code + "\n<<<END_CANDIDATE_CODE>>>"
    if order == "spec_first":
        body = problem_block + "\n\n" + code_block
    elif order == "code_first":
        body = code_block + "\n\n" + problem_block
    else:
        raise KitError(f"unsupported order: {order!r}")
    return instructions.rstrip() + "\n\n" + body + "\n\nReturn only the JSON object now.\n"


def build_run(
    items_path: Path,
    out_dir: Path,
    reviewers: list[str],
    seed: int = 20261230,
    instructions_path: Path | None = None,
    experiment_name: str | None = None,
) -> dict[str, Any]:
    """Build blinded job files and a call manifest."""
    reviewers = [r.strip() for r in reviewers if r.strip()]
    if len(reviewers) < 2:
        raise KitError("v0.1 requires at least two distinct named reviewers")
    if len(set(reviewers)) != len(reviewers):
        raise KitError("reviewer names must be unique")
    if any("/" in r or "\\" in r or r in {".", ".."} for r in reviewers):
        raise KitError("reviewer names must be simple path-safe labels")

    items = read_items(items_path)
    instr_path = instructions_path or DEFAULT_INSTRUCTIONS
    if not instr_path.exists():
        raise KitError(f"reviewer instructions not found: {instr_path}")
    instructions = instr_path.read_text(encoding="utf-8-sig")
    if not instructions.strip():
        raise KitError("reviewer instructions must not be empty")

    out_dir = out_dir.resolve()
    if out_dir.exists() and any(out_dir.iterdir()):
        raise KitError("output directory is not empty; choose a new directory")
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs_dir = out_dir / "jobs"
    jobs_dir.mkdir(exist_ok=True)
    for reviewer in reviewers:
        (out_dir / "responses" / reviewer).mkdir(parents=True, exist_ok=True)

    pairs = [(item, order) for item in items for order in ORDERS]
    random.Random(seed).shuffle(pairs)
    width = max(2, len(str(len(pairs))))
    jobs: list[dict[str, Any]] = []
    for i, (item, order) in enumerate(pairs, start=1):
        token = f"J{i:0{width}d}"
        content = _render_job(item, order, instructions)
        job_path = jobs_dir / f"{token}.md"
        job_path.write_text(content, encoding="utf-8")
        jobs.append(
            {
                "job_token": token,
                "item_id": item["item_id"],
                "task_id": item["task_id"],
                "order": order,
                "job_sha256": _sha256_file(job_path),
            }
        )

    review_jobs = {
        "kit_version": VERSION,
        "experiment_name": experiment_name or items_path.stem,
        "seed": seed,
        "reviewers": reviewers,
        "orders": list(ORDERS),
        "jobs": jobs,
        "note": "This mapping is for the coordinator only. It must not be given to blinded reviewers.",
    }
    write_json(out_dir / "review_jobs.json", review_jobs)

    calls: list[dict[str, Any]] = []
    for reviewer in reviewers:
        for job in jobs:
            calls.append(
                {
                    "call_id": f"{reviewer}__{job['job_token']}",
                    "reviewer": reviewer,
                    "job_token": job["job_token"],
                    "item_id": job["item_id"],
                    "task_id": job["task_id"],
                    "order": job["order"],
                    "output_file": f"responses/{reviewer}/{job['job_token']}.json",
                }
            )
    call_manifest = {
        "kit_version": VERSION,
        "experiment_name": experiment_name or items_path.stem,
        "planned_calls": len(calls),
        "reviewers": reviewers,
        "orders": list(ORDERS),
        "calls": calls,
    }
    write_json(out_dir / "call_manifest.json", call_manifest)

    items_meta = {
        "kit_version": VERSION,
        "items": [
            {"item_id": item["item_id"], "task_id": item["task_id"], "meta": item["meta"]}
            for item in items
        ],
    }
    write_json(out_dir / "items_meta.json", items_meta)

    build_info = {
        "kit_version": VERSION,
        "experiment_name": experiment_name or items_path.stem,
        "created_at_utc": _now_utc(),
        "seed": seed,
        "item_count": len(items),
        "job_count": len(jobs),
        "reviewer_count": len(reviewers),
        "planned_calls": len(calls),
        "orders": list(ORDERS),
        "reviewers": reviewers,
        "items_sha256": _sha256_file(items_path),
        "instructions_sha256": _sha256_file(instr_path),
        "job_sha256": {job["job_token"]: job["job_sha256"] for job in jobs},
    }
    write_json(out_dir / "build_info.json", build_info)

    return {
        "out_dir": str(out_dir),
        "items": len(items),
        "jobs": len(jobs),
        "reviewers": reviewers,
        "planned_calls": len(calls),
    }


def validate_response_object(obj: Any) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(obj, dict):
        return {"valid": False, "errors": ["not_a_json_object"], "verdict": None}
    keys = set(obj.keys())
    if keys != REQUIRED_KEYS:
        errors.append(
            "wrong_keys:missing="
            + ",".join(sorted(REQUIRED_KEYS - keys))
            + ";extra="
            + ",".join(sorted(keys - REQUIRED_KEYS))
        )
    if not all(isinstance(obj.get(k), str) for k in REQUIRED_KEYS):
        errors.append("non_string_field")
        return {"valid": False, "errors": errors, "verdict": None}
    verdict = obj.get("verdict")
    if verdict not in VERDICTS:
        errors.append("invalid_verdict")
    if not obj.get("reason", "").strip():
        errors.append("empty_reason")
    if verdict == "violates":
        if not obj.get("failed_requirement", "").strip():
            errors.append("empty_failed_requirement_for_violation")
        if not obj.get("counterexample", "").strip():
            errors.append("empty_counterexample_for_violation")
    elif verdict in {"satisfies", "uncertain"}:
        if obj.get("failed_requirement", "").strip():
            errors.append("nonempty_failed_requirement_for_nonviolation")
        if obj.get("counterexample", "").strip():
            errors.append("nonempty_counterexample_for_nonviolation")
    return {"valid": not errors, "errors": errors, "verdict": verdict}


def parse_call_file(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "file_present": path.exists(),
        "valid": False,
        "errors": [],
        "verdict": None,
        "parsed": None,
    }
    if not path.exists():
        result["errors"].append("missing_output_file")
        return result
    raw = path.read_bytes()
    result["file_bytes"] = len(raw)
    result["file_sha256"] = _sha256_bytes(raw)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        result["errors"].append("utf8_decode_error")
        return result
    try:
        obj = json.loads(text)
    except Exception as exc:
        result["errors"].append(f"json_parse_error:{type(exc).__name__}:{exc}")
        return result
    result["parsed"] = obj
    check = validate_response_object(obj)
    result.update(check)
    return result


def _load_run(out_dir: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    review_jobs = load_json(out_dir / "review_jobs.json")
    call_manifest = load_json(out_dir / "call_manifest.json")
    items_meta = load_json(out_dir / "items_meta.json")
    return review_jobs, call_manifest, items_meta


def _call_path(out_dir: Path, call: dict[str, Any]) -> Path:
    return out_dir / call["output_file"]


def validate_run(out_dir: Path) -> dict[str, Any]:
    _, call_manifest, _ = _load_run(out_dir)
    audits = []
    for call in call_manifest["calls"]:
        res = parse_call_file(_call_path(out_dir, call))
        audits.append(
            {
                "call_id": call["call_id"],
                "reviewer": call["reviewer"],
                "job_token": call["job_token"],
                "item_id": call["item_id"],
                "task_id": call["task_id"],
                "order": call["order"],
                "output_file": call["output_file"],
                **res,
            }
        )
    valid = sum(1 for a in audits if a["valid"])
    missing = sum(1 for a in audits if not a["file_present"])
    summary = {
        "kit_version": VERSION,
        "planned_calls": len(audits),
        "files_present": sum(1 for a in audits if a["file_present"]),
        "valid": valid,
        "invalid": len(audits) - valid,
        "missing_files": missing,
        "by_reviewer": {},
        "calls": audits,
    }
    for reviewer in call_manifest["reviewers"]:
        rows = [a for a in audits if a["reviewer"] == reviewer]
        summary["by_reviewer"][reviewer] = {
            "planned": len(rows),
            "valid": sum(1 for a in rows if a["valid"]),
            "missing_files": sum(1 for a in rows if not a["file_present"]),
        }
    return summary


def _pct(same: int, total: int) -> float | None:
    return round(same / total, 6) if total else None


def analyze_run(out_dir: Path) -> dict[str, Any]:
    review_jobs, call_manifest, items_meta = _load_run(out_dir)
    validation = validate_run(out_dir)
    reviewers = list(call_manifest["reviewers"])
    orders = list(call_manifest["orders"])
    audits = validation["calls"]

    by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for a in audits:
        by_key[(a["reviewer"], a["item_id"], a["order"])] = a

    items: list[dict[str, Any]] = []
    for meta in items_meta["items"]:
        item_id = meta["item_id"]
        per_reviewer: dict[str, Any] = {}
        pooled: collections.Counter = collections.Counter()
        for reviewer in reviewers:
            calls: dict[str, Any] = {}
            for order in orders:
                a = by_key[(reviewer, item_id, order)]
                calls[order] = {
                    "call_id": a["call_id"],
                    "valid": a["valid"],
                    "verdict": a["verdict"],
                    "errors": a["errors"],
                }
                if a["valid"]:
                    pooled[a["verdict"]] += 1
            valid_all = all(c["valid"] for c in calls.values())
            verdicts = {c["verdict"] for c in calls.values() if c["valid"]}
            if valid_all and len(verdicts) == 1:
                item_verdict = next(iter(verdicts))
            else:
                item_verdict = "split"
            per_reviewer[reviewer] = {"item_verdict": item_verdict, "calls": calls}
        verdicts_by_reviewer = [per_reviewer[r]["item_verdict"] for r in reviewers]
        if all(v == "violates" for v in verdicts_by_reviewer):
            category = "A"
        elif all(v == "satisfies" for v in verdicts_by_reviewer):
            category = "C"
        else:
            category = "B"
        valid_calls = sum(pooled.values())
        if valid_calls == 0:
            pooled_majority = "no_valid_calls"
        else:
            top, count = pooled.most_common(1)[0]
            pooled_majority = top if count * 2 > valid_calls else "split"
        items.append(
            {
                "item_id": item_id,
                "task_id": meta["task_id"],
                "meta": meta.get("meta", {}),
                "per_reviewer": per_reviewer,
                "category": category,
                "action": ACTION[category],
                "pooled_counts": {v: pooled.get(v, 0) for v in VERDICTS},
                "pooled_valid_calls": valid_calls,
                "pooled_majority": pooled_majority,
            }
        )

    tasks: list[dict[str, Any]] = []
    by_task: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for item in items:
        by_task[item["task_id"]].append(item)
    for task_id in sorted(by_task):
        members = by_task[task_id]
        cats = [m["category"] for m in members]
        if all(c == "A" for c in cats):
            tc = "A"
        elif all(c == "C" for c in cats):
            tc = "C"
        else:
            tc = "B"
        tasks.append(
            {
                "task_id": task_id,
                "item_ids": [m["item_id"] for m in members],
                "candidate_categories": cats,
                "task_category": tc,
                "action": ACTION[tc],
            }
        )

    # Pairwise exact agreement over matched valid calls.
    pairwise = []
    for i, r1 in enumerate(reviewers):
        for r2 in reviewers[i + 1 :]:
            matched = 0
            same = 0
            by_order: dict[str, dict[str, Any]] = {}
            for order in orders:
                mo = 0
                so = 0
                for meta in items_meta["items"]:
                    a1 = by_key[(r1, meta["item_id"], order)]
                    a2 = by_key[(r2, meta["item_id"], order)]
                    if a1["valid"] and a2["valid"]:
                        mo += 1
                        matched += 1
                        if a1["verdict"] == a2["verdict"]:
                            so += 1
                            same += 1
                by_order[order] = {"matched_valid_cells": mo, "same": so, "agreement": _pct(so, mo)}
            pairwise.append(
                {
                    "reviewers": [r1, r2],
                    "matched_valid_cells": matched,
                    "same": same,
                    "agreement": _pct(same, matched),
                    "by_order": by_order,
                }
            )

    intra = []
    for reviewer in reviewers:
        paired = 0
        same = 0
        details = []
        for meta in items_meta["items"]:
            calls = [by_key[(reviewer, meta["item_id"], o)] for o in orders]
            valid_all = all(c["valid"] for c in calls)
            verdicts = [c["verdict"] for c in calls]
            is_same = valid_all and len(set(verdicts)) == 1
            if valid_all:
                paired += 1
                if is_same:
                    same += 1
            details.append(
                {
                    "item_id": meta["item_id"],
                    "all_expected_calls_valid": valid_all,
                    "same": is_same,
                    "verdicts": dict(zip(orders, verdicts)),
                }
            )
        intra.append(
            {
                "reviewer": reviewer,
                "paired_items": paired,
                "same": same,
                "agreement": _pct(same, paired),
                "items": details,
            }
        )

    call_audit = {}
    for reviewer in reviewers:
        rows = [a for a in audits if a["reviewer"] == reviewer]
        counts = collections.Counter(a["verdict"] for a in rows if a["valid"])
        call_audit[reviewer] = {
            "planned": len(rows),
            "valid": sum(1 for a in rows if a["valid"]),
            "missing_files": sum(1 for a in rows if not a["file_present"]),
            "verdicts": {v: counts.get(v, 0) for v in VERDICTS},
        }

    category_counts = collections.Counter(i["category"] for i in items)
    table_counts = collections.Counter(t["task_category"] for t in tasks)
    pooled_majority_counts = collections.Counter(i["pooled_majority"] for i in items)
    analysis = {
        "kit_version": VERSION,
        "experiment_name": review_jobs.get("experiment_name"),
        "policy": POLICY,
        "reviewers": reviewers,
        "orders": orders,
        "calls": {
            "planned": validation["planned_calls"],
            "files_present": validation["files_present"],
            "valid": validation["valid"],
            "invalid": validation["invalid"],
            "missing_files": validation["missing_files"],
        },
        "candidate_level": {
            "n_items": len(items),
            "category_counts": {k: category_counts.get(k, 0) for k in ("A", "B", "C")},
            "pooled_majority_counts": {k: pooled_majority_counts.get(k, 0) for k in ("violates", "satisfies", "uncertain", "split", "no_valid_calls")},
        },
        "task_level": {
            "n_tasks": len(tasks),
            "category_counts": {k: table_counts.get(k, 0) for k in ("A", "B", "C")},
        },
        "items": items,
        "tasks": tasks,
        "call_audit": call_audit,
        "pairwise_agreement": pairwise,
        "intra_reviewer_order": intra,
        "validation": {
            "by_reviewer": validation["by_reviewer"],
        },
    }
    return analysis


def write_analysis(out_dir: Path) -> dict[str, Any]:
    analysis = analyze_run(out_dir)
    validation = validate_run(out_dir)
    audit_by_call = {a["call_id"]: a for a in validation["calls"]}
    write_json(out_dir / "review_analysis.json", analysis)
    write_json(out_dir / "pairwise_agreement.json", analysis["pairwise_agreement"])
    write_json(out_dir / "validation.json", validation)

    reviewers = analysis["reviewers"]
    with (out_dir / "review_items.csv").open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["item_id", "task_id", *[f"verdict_{r}" for r in reviewers], "pooled_violates", "pooled_satisfies", "pooled_uncertain", "category"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for item in analysis["items"]:
            row = {"item_id": item["item_id"], "task_id": item["task_id"], **{f"verdict_{r}": item["per_reviewer"][r]["item_verdict"] for r in reviewers}, **{f"pooled_{v}": item["pooled_counts"][v] for v in VERDICTS}, "category": item["category"]}
            w.writerow(row)
    with (out_dir / "review_tasks.csv").open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["task_id", "item_ids", "candidate_categories", "task_category"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for task in analysis["tasks"]:
            w.writerow({"task_id": task["task_id"], "item_ids": "|".join(task["item_ids"]), "candidate_categories": "|".join(task["candidate_categories"]), "task_category": task["task_category"]})
    a_items = []
    for item in analysis["items"]:
        if item["category"] != "A":
            continue
        evidences = []
        for reviewer in reviewers:
            for order, call in item["per_reviewer"][reviewer]["calls"].items():
                a = audit_by_call[call["call_id"]]
                if a["valid"] and a["parsed"]:
                    evidences.append({"call_id": a["call_id"], "reviewer": reviewer, "order": order, "failed_requirement": a["parsed"].get("failed_requirement"), "counterexample": a["parsed"].get("counterexample"), "reason": a["parsed"].get("reason")})
        a_items.append({"item_id": item["item_id"], "task_id": item["task_id"], "evidences": evidences})
    write_json(out_dir / "a_counterexamples.json", {"A_items": a_items})
    return analysis


def manifest_tree(root: Path) -> dict[str, Any]:
    root = root.resolve()
    files: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel == "result_manifest.json":
            continue
        if "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        files[rel] = _sha256_file(p)
    doc = {
        "kit_version": VERSION,
        "created_at_utc": _now_utc(),
        "file_count": len(files),
        "files_sha256": files,
    }
    write_json(root / "result_manifest.json", doc)
    return doc
