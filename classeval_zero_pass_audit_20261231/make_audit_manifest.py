# -*- coding: utf-8 -*-
"""Hash all final audit artifacts, excluding transient test working directories."""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "classeval_fresh_holdout_20261230"))
from classeval_common import sha256_file  # noqa: E402

OUT = HERE / "audit_manifest.json"
BJ = ZoneInfo("Asia/Shanghai")


def main() -> None:
    files = {}
    for p in sorted(HERE.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(HERE).as_posix()
        if rel.startswith("workdirs/") or rel == "audit_manifest.json" or "__pycache__/" in rel:
            continue
        files[rel] = sha256_file(p)
    payload = {
        "experiment": "classeval_zero_pass_audit_20261231",
        "status": "AUTHOR_SIDE_POST_HOC_AUDIT_COMPLETE",
        "generated_at_beijing": datetime.now(BJ).isoformat(timespec="seconds"),
        "n_files_hashed": len(files),
        "excluded": ["workdirs/ (transient test working directories)", "audit_manifest.json"],
        "files_sha256": files,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT), "n_files_hashed": len(files)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
