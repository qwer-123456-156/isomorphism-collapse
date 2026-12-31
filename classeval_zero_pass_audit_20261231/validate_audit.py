# -*- coding: utf-8 -*-
"""Validate audit artifacts and prove the parent experiment files remain unchanged."""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "classeval_fresh_holdout_20261230"
sys.path.insert(0, str(PARENT))
from classeval_common import sha256_file  # noqa: E402


def check(name: str, ok: bool, detail: str = "") -> dict:
    return {"name": name, "pass": bool(ok), "detail": detail}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    checks = []
    evidence = [
        json.loads(line) for line in (HERE / "results" / "failure_evidence.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    task_audit = read_csv(HERE / "results" / "task_audit.csv")
    cand_audit = read_csv(HERE / "results" / "candidate_audit.csv")
    evidence_summary = json.loads((HERE / "results" / "failure_evidence_summary.json").read_text(encoding="utf-8"))
    audit_summary = json.loads((HERE / "results" / "audit_summary.json").read_text(encoding="utf-8"))
    parent_manifest = json.loads((PARENT / "results_manifest.json").read_text(encoding="utf-8"))
    raw_source = {
        t["task_id"]: t
        for t in json.loads((PARENT / "data" / "ClassEval_data.json").read_text(encoding="utf-8"))
    }

    checks.append(check("27_tasks_80_candidates", len(evidence) == 80 and len(task_audit) == 27 and len(cand_audit) == 80))
    checks.append(check("160_test_groups_rerun", evidence_summary["n_test_groups_rerun"] == 160))
    checks.append(check("zero_frozen_label_mismatches", evidence_summary["label_mismatches_vs_frozen"] == []))
    checks.append(check("all_80_private_fail", all(r["sides"]["private"]["status"] == "fail" for r in evidence)))
    checks.append(check("public_21_pass_59_fail",
                        sum(r["sides"]["public"]["status"] == "pass" for r in evidence) == 21))
    def norm_ws(text: str) -> str:
        return re.sub(r"\s+", " ", text or "").strip()
    metadata_extra = []
    for tid in {r["task_id"] for r in evidence}:
        t = raw_source[tid]
        skeleton_norm = norm_ws(t["skeleton"])
        if norm_ws(t.get("class_description") or "") not in skeleton_norm:
            metadata_extra.append((tid, "class_description"))
        for method in t.get("methods_info") or []:
            if norm_ws(method.get("method_description") or "") not in skeleton_norm:
                metadata_extra.append((tid, method.get("method_name")))
    checks.append(check("no_extra_contract_only_in_metadata", not metadata_extra, str(metadata_extra[:5])))

    raw_paths = []
    for r in evidence:
        for side in ("public", "private"):
            raw_paths.append(HERE / r["sides"][side]["raw_path"])
    checks.append(check("160_raw_files_exist", len(raw_paths) == 160 and all(p.is_file() for p in raw_paths)))

    checks.append(check("task_27_spec_test_ambiguity",
                        audit_summary["task_protocol_category_counts"] == {"spec_or_test_ambiguity": 27}))
    checks.append(check("subtypes_11_conflict_16_underspecified",
                        audit_summary["task_subtype_counts"] == {
                            "direct_spec_test_conflict": 11,
                            "underspecified_hidden_requirement": 16,
                        }))
    checks.append(check("candidate_76_3_1",
                        audit_summary["candidate_semantic_class_counts"] == {
                            "spec_or_test_ambiguity": 76,
                            "inconclusive": 3,
                            "candidate_defect": 1,
                        }))
    checks.append(check("23_all_candidates_share_4_strong_only",
                        audit_summary["n_tasks_all_candidates_share_common"] == 23 and
                        audit_summary["n_tasks_only_strong_share_common"] == 4))
    checks.append(check("task_audit_ids_match_evidence",
                        {r["task_id"] for r in task_audit} == {r["task_id"] for r in evidence}))
    checks.append(check("candidate_audit_ids_match_evidence",
                        {(r["task_id"], int(r["candidate_index"])) for r in cand_audit} ==
                        {(r["task_id"], int(r["candidate_index"])) for r in evidence}))
    checks.append(check("conclusion_does_not_claim_human_or_external",
                        "not human review" in " ".join(audit_summary["boundaries"]).lower()))

    # Verify every file that the frozen primary results manifest hashed is unchanged.
    changed = []
    for rel, expected in parent_manifest["files_sha256"].items():
        p = (PARENT / rel).resolve()
        actual = sha256_file(p) if p.exists() else None
        if actual != expected:
            changed.append({"file": rel, "expected": expected, "actual": actual})
    checks.append(check("parent_primary_artifacts_unchanged", not changed, str(changed[:5])))
    checks.append(check("parent_results_manifest_exists",
                        (PARENT / "results_manifest.json").is_file()))

    out = {
        "experiment": "classeval_zero_pass_audit_20261231",
        "n_checks": len(checks),
        "n_passed": sum(c["pass"] for c in checks),
        "n_failed": sum(not c["pass"] for c in checks),
        "checks": checks,
        "parent_results_manifest_sha256": sha256_file(PARENT / "results_manifest.json"),
        "note": "Author-side post hoc audit only; no API calls and no independent human review.",
    }
    (HERE / "results" / "audit_validation.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "n_checks": out["n_checks"],
        "n_passed": out["n_passed"],
        "n_failed": out["n_failed"],
        "failed": [c for c in checks if not c["pass"]],
    }, ensure_ascii=False, indent=2))
    raise SystemExit(0 if out["n_failed"] == 0 else 1)


if __name__ == "__main__":
    main()
