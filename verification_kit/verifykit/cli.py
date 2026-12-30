# -*- coding: utf-8 -*-
"""Command line interface for VerifyKit."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import KitError, build_run, manifest_tree, write_analysis, validate_run


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_build(args: argparse.Namespace) -> int:
    result = build_run(
        Path(args.items),
        Path(args.out),
        reviewers=args.reviewers,
        seed=args.seed,
        instructions_path=Path(args.instructions) if args.instructions else None,
        experiment_name=args.experiment_name,
    )
    _print(result)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    out = Path(args.run)
    summary = validate_run(out)
    # Write the full call audit next to the run; keep stdout short.
    (out / "validation.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _print({k: summary[k] for k in ("planned_calls", "files_present", "valid", "invalid", "missing_files", "by_reviewer")})
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    out = Path(args.run)
    analysis = write_analysis(out)
    _print(
        {
            "candidate_level": analysis["candidate_level"],
            "task_level": analysis["task_level"],
            "calls": analysis["calls"],
            "files": ["review_analysis.json", "pairwise_agreement.json", "validation.json", "review_items.csv", "review_tasks.csv", "a_counterexamples.json"],
        }
    )
    return 0


def cmd_manifest(args: argparse.Namespace) -> int:
    doc = manifest_tree(Path(args.run))
    _print({"manifest": "result_manifest.json", "file_count": doc["file_count"]})
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="verifykit", description="Dependency-free pilot toolkit for preregistered verification reviews.")
    p.add_argument("--version", action="version", version=f"verifykit {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="build blinded jobs and a call manifest from an items file")
    b.add_argument("--items", required=True, help="items JSON/JSONL with item_id, task_id, problem_statement, candidate_code")
    b.add_argument("--out", required=True, help="new output directory")
    b.add_argument("--reviewers", nargs="+", required=True, help="at least two reviewer labels")
    b.add_argument("--seed", type=int, default=20261230)
    b.add_argument("--instructions", help="override reviewer instructions markdown")
    b.add_argument("--experiment-name", help="label stored in metadata; not placed in job files")
    b.set_defaults(func=cmd_build)

    v = sub.add_parser("validate", help="validate every expected answer JSON")
    v.add_argument("--run", required=True, help="run directory created by build")
    v.set_defaults(func=cmd_validate)

    a = sub.add_parser("analyze", help="compute categories, agreement, and CSV/Markdown-ready tables")
    a.add_argument("--run", required=True, help="run directory containing answers")
    a.set_defaults(func=cmd_analyze)

    m = sub.add_parser("manifest", help="write SHA-256 manifest of a run directory")
    m.add_argument("--run", required=True, help="run directory")
    m.set_defaults(func=cmd_manifest)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KitError as exc:
        print(f"verifykit: error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"verifykit: missing file: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
