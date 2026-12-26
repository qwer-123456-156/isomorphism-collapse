# -*- coding: utf-8 -*-
"""Supporting verification for the SYNTHETIC governance add-on: verify that the frozen root manifest and 211 listed files are unchanged.

Run from anywhere:
    python isomorphism_collapse/synthetic_safety_governance_20261226/core_integrity/verify_frozen_core.py

This script only reads old files and the frozen baseline; it writes a report under this new directory.
It does NOT modify the root manifest or any old file.
"""
from pathlib import Path
import hashlib, json
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]  # .../isomorphism_collapse


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    base = json.loads((HERE / "frozen_core_baseline.json").read_text(encoding="utf-8"))
    man = ROOT / "manifest.json"
    man_sha = sha(man)
    declared = (ROOT / "manifest.json.sha256").read_text(encoding="utf-8").strip().split()[0]
    data = json.loads(man.read_text(encoding="utf-8"))
    missing, mismatch, size_mismatch = [], [], []
    for rec in data["files"]:
        p = ROOT / rec["path"]
        if not p.exists():
            missing.append(rec["path"]); continue
        if sha(p) != rec["sha256"]:
            mismatch.append(rec["path"])
        if p.stat().st_size != rec["bytes"]:
            size_mismatch.append(rec["path"])
    expect_manifest_sha = base["root_manifest"]["sha256"]
    report = {
        "status": "synthetic_task_integrity_check_not_a_security_audit",
        "labels": ["synthetic", "simulation_only", "not_for_production"],
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "baseline": "core_integrity/frozen_core_baseline.json (captured before this new directory)",
        "root_manifest": str(man.relative_to(ROOT)),
        "root_manifest_sha256_now": man_sha,
        "root_manifest_sha256_baseline": expect_manifest_sha,
        "root_manifest_matches_baseline": man_sha == expect_manifest_sha,
        "manifest_hash_file_sha256_now": sha(ROOT / "manifest.json.sha256"),
        "manifest_hash_file_sha256_baseline": base["root_manifest"]["manifest_hash_file_sha256"],
        "manifest_hash_file_declared_manifest_sha256": declared,
        "manifest_hash_file_matches_baseline": sha(ROOT / "manifest.json.sha256") == base["root_manifest"]["manifest_hash_file_sha256"],
        "manifest_self_declaration_matches_bytes": declared == man_sha,
        "manifest_file_count_field": data.get("file_count"),
        "manifest_listed_files": len(data["files"]),
        "old_files_checked": len(data["files"]),
        "missing": missing,
        "hash_mismatch": mismatch,
        "size_mismatch": size_mismatch,
        "all_old_listed_files_unchanged": not missing and not mismatch and not size_mismatch,
        "root_manifest_was_not_extended_for_new_directory": len(data["files"]) == base["old_files_checked"],
        "note": "This is a hash integrity check of old files, not evidence that old claims are true or secure. New files live only in the new independent directory and have their own manifest.",
    }
    report["PASS"] = bool(report["root_manifest_matches_baseline"] and report["manifest_hash_file_matches_baseline"] and report["manifest_self_declaration_matches_bytes"] and report["all_old_listed_files_unchanged"] and report["root_manifest_was_not_extended_for_new_directory"])
    (HERE / "core_integrity_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["PASS", "root_manifest_matches_baseline", "all_old_listed_files_unchanged", "old_files_checked", "missing", "hash_mismatch", "size_mismatch"]}, ensure_ascii=False))
    if not report["PASS"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
