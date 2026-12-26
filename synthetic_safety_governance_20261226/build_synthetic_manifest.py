# -*- coding: utf-8 -*-
"""Create the manifest for the NEW synthetic directory only (never the frozen root manifest)."""
from pathlib import Path
import hashlib, json
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
SKIP = {"SYNTHETIC_MANIFEST.json", "SYNTHETIC_MANIFEST.sha256"}


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    files = sorted(p for p in HERE.rglob("*") if p.is_file() and p.name not in SKIP and "__pycache__" not in p.parts)
    man = {
        "project": "Isomorphism-Collapse synthetic safety governance addendum",
        "status": "SYNTHETIC / SIMULATION ONLY / NOT FOR PRODUCTION",
        "not_replacing_frozen_root_manifest": True,
        "root_manifest_not_extended": True,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "algorithm": "sha256",
        "file_count": len(files),
        "files": [{"path": p.relative_to(HERE).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)} for p in files],
        "excluded": ["SYNTHETIC_MANIFEST.json", "SYNTHETIC_MANIFEST.sha256", "__pycache__"],
    }
    (HERE / "SYNTHETIC_MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "SYNTHETIC_MANIFEST.sha256").write_text(sha(HERE / "SYNTHETIC_MANIFEST.json") + "  SYNTHETIC_MANIFEST.json\n", encoding="utf-8")
    print("wrote synthetic manifest:", len(files), "files; root manifest NOT modified")


if __name__ == "__main__":
    main()
