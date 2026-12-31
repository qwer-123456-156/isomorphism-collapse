# -*- coding: utf-8 -*-
"""Generate one ClassEval candidate per generator model, with no test execution."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from api_helpers import generate_chat
from classeval_common import (
    HERE,
    extract_code,
    sha256_file,
    sha256_text,
    validate_generated_code,
)

PLAN_PATH = HERE / "model_plan.json"
PROMPTS_PATH = HERE / "data" / "classeval_prompts.json"

GENERATION_INSTRUCTIONS = (
    "You are an expert Python programmer. Implement exactly the requested class.\n"
    "Return only a single complete Python code block containing the full class definition "
    "and any needed imports. Do not include tests, example usage, or explanations."
)


def make_prompt(spec: str) -> str:
    return (
        GENERATION_INSTRUCTIONS
        + "\n\nSpecification:\n"
        + spec.strip()
        + "\n\nWrite the complete Python implementation now. Return only Python code."
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit-tasks", type=int, default=0)
    args = ap.parse_args()

    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    gen = next((g for g in plan["generators"] if g["model_id"] == args.model_id), None)
    if gen is None:
        raise SystemExit(f"generator not in frozen model plan: {args.model_id}")
    prompts = json.loads(PROMPTS_PATH.read_text(encoding="utf-8"))["tasks"]
    if args.limit_tasks:
        prompts = prompts[: args.limit_tasks]
    if never_should_leak := ("test_code" in prompts[0] or "source_solution" in prompts[0]):
        raise SystemExit("test-blind prompt data contains test/solution fields")

    outdir = HERE / "results" / "generation" / args.model_id
    if args.dry_run:
        print(json.dumps({
            "model_id": args.model_id,
            "vendor": gen["vendor"],
            "n_tasks": len(prompts),
            "planned_calls": len(prompts),
            "budget_cap_cny": gen["budget_cap_cny"],
            "request_parameters": gen["request_parameters"],
            "sample_prompt_chars": len(make_prompt(prompts[0]["spec"])),
            "system_or_instructions": GENERATION_INSTRUCTIONS,
        }, ensure_ascii=False, indent=2))
        return

    outdir.mkdir(parents=True, exist_ok=True)
    outpath = outdir / "generation_records.json"
    records = json.loads(outpath.read_text(encoding="utf-8")) if outpath.exists() else []
    # A recorded transport failure is final for this freeze; do not silently retry
    # it on resume or replace it with a different sample.
    done = {r["task_id"] for r in records}
    spent = sum(float((r.get("api") or {}).get("cost_estimate_cny") or 0.0) for r in records)

    if gen["api"] == "local-llama-cpp":
        model_path = Path(gen["model_path"])
        actual_sha = sha256_file(model_path)
        if actual_sha != gen["model_sha256"]:
            raise SystemExit(f"local model SHA mismatch: {actual_sha} != {gen['model_sha256']}")

    for prompt_task in prompts:
        if prompt_task["task_id"] in done:
            continue
        if spent >= float(gen["budget_cap_cny"]) and gen["budget_cap_cny"] > 0:
            raise SystemExit(
                f"budget cap reached for {args.model_id}: {spent:.6f} >= {gen['budget_cap_cny']}"
            )
        prompt = make_prompt(prompt_task["spec"])
        messages_sha = sha256_text(json.dumps(
            [{"role": "user", "content": prompt}], ensure_ascii=False, sort_keys=True
        ))
        print(f"generating {args.model_id} {prompt_task['task_id']} chars={len(prompt)}", flush=True)
        try:
            result = generate_chat(
                gen,
                prompt,
                local_seed=(int(gen["request_parameters"].get("seed_base", 20270101))
                            + int(prompt_task["task_index"])),
                request_timeout=600.0,
                max_retries=int(plan["max_transport_retries"]),
            )
        except Exception as exc:
            records.append({
                "status": "api_error",
                "task_id": prompt_task["task_id"],
                "task_index": prompt_task["task_index"],
                "generator_model": args.model_id,
                "sample_index": 0,
                "error": f"{type(exc).__name__}: {str(exc)[:1000]}",
            })
            outpath.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
            raise
        raw = result["content"]
        code, extraction_method = extract_code(raw)
        valid, validation_error, interface_info = validate_generated_code(
            code, prompt_task["class_name"], prompt_task["required_methods"]
        )
        record = {
            "status": "ok",
            "task_id": prompt_task["task_id"],
            "task_index": prompt_task["task_index"],
            "generator_model": args.model_id,
            "sample_index": 0,
            "prompt_sha256": messages_sha,
            "prompt_text": prompt,
            "raw_content": raw,
            "reasoning_content": result.get("reasoning_content") or "",
            "finish_reason": result.get("finish_reason"),
            "extracted_code": code,
            "extraction_method": extraction_method,
            "code_sha256": sha256_text(code),
            "valid": valid,
            "validation_error": validation_error,
            "interface_info": interface_info,
            "api": result["api"],
        }
        records.append(record)
        spent += float((result["api"] or {}).get("cost_estimate_cny") or 0.0)
        outpath.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            f"{args.model_id} {prompt_task['task_id']} valid={valid} "
            f"finish={record['finish_reason']} cost_so_far={spent:.4f}",
            flush=True,
        )
    print(json.dumps({
        "model_id": args.model_id,
        "records": len(records),
        "ok": sum(r.get("status") == "ok" for r in records),
        "valid": sum(bool(r.get("valid")) for r in records),
        "estimated_cost_cny": spent,
        "out": str(outpath),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
