"""Offline tests of the checksum logic in scripts/download_craigslist.py."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "download_craigslist", ROOT / "scripts" / "download_craigslist.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_committed_record_covers_three_files():
    rec = json.loads((ROOT / "data" / "checksums" / "craigslist.json").read_text())
    assert set(rec["files"]) == {"train_parsed.json", "dev_parsed.json", "test.json"}
    for entry in rec["files"].values():
        assert len(entry["sha256"]) == 64 and entry["bytes"] > 1_000_000


def _setup(tmp_path, monkeypatch, content: bytes, recorded_sha: str):
    mod = _load_script()
    dest, ck = tmp_path / "raw", tmp_path / "checksums.json"
    dest.mkdir()
    monkeypatch.setattr(mod, "DEST", dest)
    monkeypatch.setattr(mod, "CHECKSUMS", ck)
    monkeypatch.setattr(mod, "SOURCES", {"x.json": "https://invalid.example/x.json"})
    (dest / "x.json").write_bytes(content)
    ck.write_text(json.dumps({"files": {"x.json": {
        "sha256": recorded_sha, "bytes": len(content), "url": "u"}}}))

    def no_network(*a, **k):  # a verified local copy must never trigger a download
        raise AssertionError("network used")
    monkeypatch.setattr(mod, "download", no_network)
    return mod


def test_verified_local_file_makes_no_request(tmp_path, monkeypatch):
    content = b"[]"
    mod = _setup(tmp_path, monkeypatch, content, hashlib.sha256(content).hexdigest())
    assert mod.main([]) == 0


def test_mismatch_raises_clear_error(tmp_path, monkeypatch):
    mod = _setup(tmp_path, monkeypatch, b"[]", "0" * 64)
    with pytest.raises(mod.ChecksumError, match="does not match"):
        mod.main([])
