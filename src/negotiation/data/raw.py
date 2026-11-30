"""Locations of the raw CraigslistBargain files and their checksum verification.

The raw JSON is never committed (``data/raw/`` is gitignored; the data has no
license). ``scripts/download_craigslist.py`` re-creates it and records the
SHA-256 of each file in the committed ``data/checksums/craigslist.json``;
``read_raw`` refuses a file whose hash differs from that record.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = ROOT / "data" / "raw" / "craigslist"
CHECKSUM_FILE = ROOT / "data" / "checksums" / "craigslist.json"
# original split -> file name (names used by the download script)
RAW_FILES = {"train": "train_parsed.json", "dev": "dev_parsed.json", "test": "test.json"}


def raw_available(raw_dir: Path = RAW_DIR) -> bool:
    return all((Path(raw_dir) / f).exists() for f in RAW_FILES.values())


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify(path: Path) -> None:
    """Raise if ``path`` does not match its entry in the committed checksum record."""
    path = Path(path)
    rec = json.loads(CHECKSUM_FILE.read_text())["files"]
    if path.name not in rec:
        raise FileNotFoundError(f"no recorded checksum for {path.name}")
    sha = _sha256(path)
    if sha != rec[path.name]["sha256"]:
        raise ValueError(f"{path} sha256 {sha} != recorded {rec[path.name]['sha256']}; "
                         "re-run scripts/download_craigslist.py")


@lru_cache(maxsize=8)
def _read(path_str: str, mtime: float) -> list:
    path = Path(path_str)
    verify(path)
    return json.loads(path.read_text())


def read_raw(path: Path) -> list:
    """The checksum-verified raw JSON list of dialogues in ``path`` (cached)."""
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run python scripts/download_craigslist.py")
    return _read(str(path), path.stat().st_mtime)
