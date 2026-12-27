# -*- coding: utf-8 -*-
"""Supporting verification for the SYNTHETIC governance add-on.

Checks the original 211-file root manifest against the current tree. The root manifest is
left frozen at its pre-navigation snapshot. Documented documentation-only amendments are chained:
2026-12-26 README navigation, then 2026-12-27 README + RELATION_STUDY evidence-text revision.
Any other mismatch is unexpected and FAILS.

Run from anywhere:
    python isomorphism_collapse/synthetic_safety_governance_20261226/core_integrity/verify_frozen_core.py

This script only reads old files, the amendment, and the frozen baseline; it writes a report
under this new directory. It does NOT modify the root manifest or any old file.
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
    am_paths = [HERE / "navigation_amendment_20261226.json", HERE / "atlas_review_amendment_20261227.json"]
    amendments = [json.loads(pth.read_text(encoding="utf-8")) for pth in am_paths if pth.exists()]
    allowed = {}
    for amendment in amendments:
        for x in amendment.get("allowed_changes", []):
            allowed.setdefault(x["path"], []).append(x)
    man = ROOT / "manifest.json"
    man_sha = sha(man)
    declared = (ROOT / "manifest.json.sha256").read_text(encoding="utf-8").strip().split()[0]
    data = json.loads(man.read_text(encoding="utf-8"))
    missing, mismatch, size_mismatch = [], [], []
    documented, unexpected_hash, unexpected_size = [], [], []
    for rec in data["files"]:
        p = ROOT / rec["path"]
        if not p.exists():
            missing.append(rec["path"]); continue
        h = sha(p)
        if h != rec["sha256"]:
            mismatch.append(rec["path"])
            steps = allowed.get(rec["path"], [])
            cur, cur_bytes = rec["sha256"], rec["bytes"]
            for a in steps:  # chronological chain, e.g. original -> 12-26 README -> 12-27 docs
                if a["old_sha256"] == cur and a["old_bytes"] == cur_bytes:
                    cur, cur_bytes = a["new_sha256"], a["new_bytes"]
            if h == cur and p.stat().st_size == cur_bytes:
                documented.append(rec["path"])
            else:
                unexpected_hash.append(rec["path"])
        if p.stat().st_size != rec["bytes"]:
            size_mismatch.append(rec["path"])
            if rec["path"] not in documented:
                unexpected_size.append(rec["path"])
    expect_manifest_sha = base["root_manifest"]["sha256"]
    report = {
        "status": "synthetic_task_integrity_check_not_a_security_audit",
        "labels": ["synthetic", "simulation_only", "not_for_production"],
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "baseline": "core_integrity/frozen_core_baseline.json (captured before this new directory)",
        "amendments": [pth.name for pth in am_paths if pth.exists()],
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
        "documented_changes": documented,
        "unexpected_hash_mismatch": unexpected_hash,
        "unexpected_size_mismatch": unexpected_size,
        "all_old_listed_files_unchanged": not missing and not mismatch and not size_mismatch,
        "all_old_files_unchanged_except_documented_amendment": not missing and not unexpected_hash and not unexpected_size,
        "root_manifest_was_not_extended_for_new_directory": len(data["files"]) == base["old_files_checked"],
        "note": "This is a hash integrity check of old files, not evidence that old claims are true or secure. The original 211-file manifest is a pre-navigation snapshot. Two documented documentation-only amendments are chained: 2026-12-26 README navigation, and 2026-12-27 README + RELATION_STUDY text revision. Old algorithm, seeds, result JSON/CSV were not changed. Other new files live in the separate revision directory.",
        "verification_scope": "Only the 211 paths listed in the frozen root manifest are enumerated. It does not enumerate arbitrary untracked/extra files or excluded directories; the intentionally new synthetic directory is outside this manifest.",
        "trust_boundary": "NOT TAMPER-EVIDENT: verifier, baseline, amendment, and root manifest all live in the same writable repository and can be altered together. This records transparent normal changes only; use public Git commit history or an external signed hash as a trust anchor, and have a separate reviewer for real assurance.",
    }
    report["PASS"] = bool(report["root_manifest_matches_baseline"] and report["manifest_hash_file_matches_baseline"] and report["manifest_self_declaration_matches_bytes"] and report["root_manifest_was_not_extended_for_new_directory"] and report["all_old_files_unchanged_except_documented_amendment"] and set(documented) == set(allowed))
    (HERE / "core_integrity_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["PASS", "root_manifest_matches_baseline", "all_old_listed_files_unchanged", "all_old_files_unchanged_except_documented_amendment", "old_files_checked", "missing", "hash_mismatch", "documented_changes", "unexpected_hash_mismatch"]}, ensure_ascii=False))
    if not report["PASS"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
