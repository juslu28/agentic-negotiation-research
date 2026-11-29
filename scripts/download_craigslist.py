"""Download the CraigslistBargain raw JSON (He et al. 2018) from CodaLab.

Usage::

    python scripts/download_craigslist.py            # download or verify
    python scripts/download_craigslist.py --force    # re-download, then verify

* Files go to ``data/raw/craigslist/`` (gitignored; the data has no license, so
  it is never committed): ``train_parsed.json``, ``dev_parsed.json``, ``test.json``.
* The first successful download records each file's SHA-256 and byte size in
  ``data/checksums/craigslist.json`` (committed). Every later run verifies the
  local files against that record, and a fresh download must match it too.
* Idempotent: files already present and matching the record are not downloaded
  again, so a second run makes no network request.
* Requests carry a generic User-Agent with no personal details.
* Exit status 0 on success; on any mismatch the script stops with an error that
  names the file, the expected and the observed hash, and removes the partial
  download.

Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data" / "raw" / "craigslist"
CHECKSUMS = ROOT / "data" / "checksums" / "craigslist.json"

# The three CodaLab bundles that the (script-only) HuggingFace loader
# ``stanfordnlp/craigslist_bargains`` points to; see research/data_scoping.md.
SOURCES = {
    "train_parsed.json": "https://worksheets.codalab.org/rest/bundles/"
                         "0xd34bbbc5fb3b4fccbd19e10756ca8dd7/contents/blob/parsed.json",
    "dev_parsed.json": "https://worksheets.codalab.org/rest/bundles/"
                       "0x15c4160b43d44ee3a8386cca98da138c/contents/blob/parsed.json",
    "test.json": "https://worksheets.codalab.org/rest/bundles/"
                 "0x54d325bbcfb2463583995725ed8ca42b/contents/blob/",
}
USER_AGENT = "Mozilla/5.0 (compatible; research-data-fetch/1.0)"
CHUNK = 1 << 20


class ChecksumError(RuntimeError):
    pass


def sha256_file(path: Path) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def load_record() -> dict:
    if CHECKSUMS.exists():
        return json.loads(CHECKSUMS.read_text())
    return {"dataset": "CraigslistBargain (He, Chen, Balakrishnan & Liang, EMNLP 2018)",
            "license": "none stated (do not redistribute raw files)",
            "files": {}}


def save_record(rec: dict) -> None:
    CHECKSUMS.parent.mkdir(parents=True, exist_ok=True)
    CHECKSUMS.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n")


def download(url: str, out: Path) -> tuple[str, int]:
    """Stream ``url`` to ``out`` (a .part file); return (sha256, bytes)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    h, n = hashlib.sha256(), 0
    with urllib.request.urlopen(req, timeout=120) as resp, open(out, "wb") as f:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status} for {url}")
        for block in iter(lambda: resp.read(CHUNK), b""):
            f.write(block)
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def check(name: str, sha: str, size: int, expected: dict, where: str) -> None:
    if sha != expected["sha256"] or size != expected["bytes"]:
        raise ChecksumError(
            f"{where} {name} does not match data/checksums/craigslist.json:\n"
            f"  expected sha256={expected['sha256']} bytes={expected['bytes']}\n"
            f"  observed sha256={sha} bytes={size}\n"
            "The upstream file may have changed or the transfer was corrupted. "
            "Do not edit the record to make this pass; investigate first.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--force", action="store_true",
                    help="re-download even if a verified local copy exists")
    args = ap.parse_args(argv)

    DEST.mkdir(parents=True, exist_ok=True)
    rec = load_record()
    changed = False
    for name, url in SOURCES.items():
        path = DEST / name
        expected = rec["files"].get(name)
        if path.exists() and not args.force:
            if expected is None:
                raise ChecksumError(
                    f"{path} exists but has no recorded checksum; delete it and re-run "
                    "so the record is made from a fresh download.")
            sha, size = sha256_file(path)
            check(name, sha, size, expected, "local file")
            print(f"ok (verified, no download)  {name}  {size} bytes  sha256={sha[:16]}...")
            continue
        part = path.with_name(path.name + ".part")
        try:
            sha, size = download(url, part)
            if expected is not None:
                check(name, sha, size, expected, "downloaded")
            os.replace(part, path)
        finally:
            if part.exists():
                part.unlink()
        if expected is None:
            rec["files"][name] = {
                "url": url, "sha256": sha, "bytes": size,
                "first_recorded": _dt.date.today().isoformat()}
            changed = True
            print(f"downloaded and RECORDED  {name}  {size} bytes  sha256={sha}")
        else:
            print(f"downloaded and verified  {name}  {size} bytes  sha256={sha[:16]}...")
    if changed:
        save_record(rec)
        print(f"checksum record written: {CHECKSUMS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ChecksumError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
