#!/usr/bin/env python3
"""Create a deterministic SHA-256 manifest of public project files.

Usage:
    python scripts/make_manifest.py
    python scripts/make_manifest.py --root . --output manifest.json

The manifest excludes caches, release zips, duplicate release directories,
and raw AG News/embedding files that may have separate redistribution terms.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT = "Isomorphism-Collapse"
ALGORITHM = "sha256"

EXCLUDED_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".hf",
    ".mplconfig",
    ".vendor",
    ".deps",
    "archive",
    "node_modules",
    "isomorphism_collapse_v0.3.1_public",
    "isomorphism_collapse_v0.3.1_sanitized_patch",
}

EXCLUDED_SUFFIXES = {
    ".zip",
    ".npy",
    ".pyc",
    ".pyo",
    ".log",
    ".tmp",
    ".part",
    ".crdownload",
}

EXCLUDED_FILE_NAMES = {
    "manifest.json",
    "manifest.json.sha256",
    "agnews_2000.csv",
    "agnews_anchors_100.csv",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_files(root: Path, output: Path) -> list[Path]:
    output = output.resolve()
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name for name in dirnames if name not in EXCLUDED_DIR_NAMES
        )
        for filename in sorted(filenames):
            path = (Path(dirpath) / filename).resolve()
            if path == output:
                continue
            if filename in EXCLUDED_FILE_NAMES:
                continue
            if path.suffix.lower() in EXCLUDED_SUFFIXES:
                continue
            if not path.is_file():
                continue
            files.append(path)
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def build_manifest(root: Path, output: Path) -> dict[str, Any]:
    root = root.resolve()
    files = []
    for path in iter_files(root, output):
        rel = path.relative_to(root).as_posix()
        files.append(
            {
                "path": rel,
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )
    return {
        "project": PROJECT,
        "algorithm": ALGORITHM,
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "root": ".",
        "file_count": len(files),
        "files": files,
        "excluded": {
            "directories": sorted(EXCLUDED_DIR_NAMES),
            "suffixes": sorted(EXCLUDED_SUFFIXES),
            "filenames": sorted(EXCLUDED_FILE_NAMES),
            "note": "Raw AG News/embedding files and local backups are excluded.",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="repository root (default: parent of scripts/)",
    )
    parser.add_argument(
        "--output",
        default="manifest.json",
        help="manifest path relative to the repository root",
    )
    args = parser.parse_args()

    root = Path(args.root).resolve()
    output = (root / args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    manifest = build_manifest(root, output)
    payload = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    # Write and hash the exact bytes. Text-mode write_text() on Windows
    # translates LF to CRLF, so hashing the in-memory LF string produced a
    # .sha256 that did not match the bytes on disk.
    payload_bytes = payload.encode("utf-8")
    output.write_bytes(payload_bytes)

    digest = hashlib.sha256(payload_bytes).hexdigest()
    sha_path = output.with_name(output.name + ".sha256")
    sha_path.write_bytes(f"{digest}  {output.name}\n".encode("utf-8"))

    print(f"wrote {output} ({manifest['file_count']} files)")
    print(f"sha256 {digest}  {output.name}")


if __name__ == "__main__":
    main()
