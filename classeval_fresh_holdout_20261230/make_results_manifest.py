# -*- coding: utf-8 -*-
"""Hash all final experiment artifacts (excluding transient work directories)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from classeval_common import HERE, sha256_file

OUT = HERE / "results_manifest.json"
BJ = ZoneInfo("Asia/Shanghai")


def main() -> None:
    files = {}
    for p in sorted(HERE.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(HERE).as_posix()
        if rel.startswith("workdirs/") or rel == "results_manifest.json":
            continue
        if "__pycache__/" in rel:
            continue
        files[rel] = sha256_file(p)
    payload = {
        "experiment": "classeval_fresh_holdout_20261230",
        "status": "DONE",
        "generated_at_beijing": datetime.now(BJ).isoformat(timespec="seconds"),
        "n_files_hashed": len(files),
        "excluded": ["workdirs/ (transient test working directories)", "results_manifest.json"],
        "preregistration_manifest_sha256": sha256_file(HERE / "preregistration_manifest.json"),
        "files_sha256": files,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "n_files_hashed": len(files),
        "results_manifest_sha256": sha256_file(OUT),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
