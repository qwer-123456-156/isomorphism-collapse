#!/usr/bin/env python3
"""Rebuild (or verify) the TNEWS 2,000-text sample from the public CLUE zip.

This script redistributes no text. It downloads the public archive on request,
applies the frozen cleaning/sampling rule, writes the sample to a local path,
and checks its SHA-256 against the value recorded in DATA_ACCESS.md.

Run from this directory (stdlib only):
  python recreate_tnews_sample.py --download
  python recreate_tnews_sample.py --zip C:/path/tnews_public.zip --out C:/path/tnews_zh_2000.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import random
import re
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://storage.googleapis.com/cluebenchmark/tasks/tnews_public.zip"
EXPECTED_ZIP_SHA = "77c476e70cfe0b014a81b84c6e1db2142a8a2f52f4ae0a8216aa75e673933462"
EXPECTED_SAMPLE_SHA = "80972a99c0a767179bce10a94313089edfd47804e87ae3c7dbff2d614a5906d2"
TOPIC_DESC = ["news_world", "news_sports", "news_finance", "news_tech"]
TOPICS = ["World", "Sports", "Business", "Sci/Tech"]
SAMPLE_SEED = 20261226
PER_CLASS = 500


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default=str(HERE / "data" / "tnews_public.zip"))
    ap.add_argument("--out", default=str(HERE / "data" / "tnews_zh_2000.csv"))
    ap.add_argument("--download", action="store_true", help="download the official zip if missing")
    args = ap.parse_args()
    zpath = Path(args.zip)
    outp = Path(args.out)

    if args.download or not zpath.exists():
        zpath.parent.mkdir(parents=True, exist_ok=True)
        print("downloading", URL, "->", zpath)
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=90) as r:
            zpath.write_bytes(r.read())
    zsha = sha256(zpath)
    print("zip sha256:", zsha)
    if zsha != EXPECTED_ZIP_SHA:
        print("WARNING: zip hash differs from the 2026-12-26 frozen value; the sample will not match.")
        return 2

    import json
    raw = [json.loads(line) for line in zipfile.ZipFile(zpath).read("train.json").decode("utf-8-sig").splitlines() if line.strip()]
    for i, r in enumerate(raw):
        r["source_row"] = i
        r["norm"] = re.sub(r"\s+", " ", r["sentence"]).strip()
    counts = Counter(r["norm"] for r in raw)
    unique = [r for r in raw if counts[r["norm"]] == 1 and r["label_desc"] in TOPIC_DESC]
    rng = random.Random(SAMPLE_SEED)
    picks = []
    for desc in TOPIC_DESC:
        cands = [r for r in unique if r["label_desc"] == desc]
        picks.extend(rng.sample(cands, PER_CLASS))
    picks.sort(key=lambda r: r["source_row"])
    assert len(picks) == 2000 and len({r["norm"] for r in picks}) == 2000
    assert Counter(r["label_desc"] for r in picks) == {d: PER_CLASS for d in TOPIC_DESC}
    outp.parent.mkdir(parents=True, exist_ok=True)
    with outp.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "sentence", "topic_id", "topic", "source_row"])
        for i, r in enumerate(picks):
            tid = TOPIC_DESC.index(r["label_desc"])
            w.writerow([i, r["sentence"], tid, TOPICS[tid], r["source_row"]])
    got = sha256(outp)
    print("wrote", outp, "sha256:", got)
    ok = got == EXPECTED_SAMPLE_SHA
    print("expected:", EXPECTED_SAMPLE_SHA, "->", "MATCH" if ok else "MISMATCH")
    print("rows", len(picks), "per_class", dict(Counter(r["label_desc"] for r in picks)),
          "normalized_duplicate_groups", sum(v > 1 for v in counts.values()))
    return 0 if ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
