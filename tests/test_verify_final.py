"""Tests of scripts/verify_final.py: Manifest 1 with the amendment chain applied, the seed digest checked
or reported as not checked, Manifest 2, and the stage files against the hashes in results.json."""
import importlib.util
import json
import shutil
import uuid
from pathlib import Path

import numpy as np
import pytest

from negotiation import final as F
from negotiation.seeds import FINAL_KEYS, KEYS, Seeds

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("verify_final", ROOT / "scripts" / "verify_final.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)


def _seed_dict(base: int) -> dict:
    rng = np.random.default_rng(base)

    def draw(n):
        return int(rng.integers(1, 2 ** 31)) if n is None else [int(x) for x in rng.integers(1, 2 ** 31, size=n)]
    d = {k: draw(n) for k, n in KEYS.items()}
    d.update({k: draw(n) for k, n in FINAL_KEYS.items()})
    return d


@pytest.fixture
def mock():
    """Mock inputs inside the repository (manifest paths are repository-relative), a seed file and an output
    folder."""
    work = ROOT / "tmp" / f"pytest_verify_{uuid.uuid4().hex[:10]}"
    work.mkdir(parents=True)
    seed_file = work / "seeds.json"
    seed_file.write_text(json.dumps(_seed_dict(7)))
    paths = F.write_mock_inputs(ROOT, work / "inputs", Seeds(_seed_dict(7)), "tiny", seed_file=seed_file)
    (work / "out").mkdir()
    yield {**paths, "out": str(work / "out")}, seed_file, work
    shutil.rmtree(work, ignore_errors=True)
    try:
        (ROOT / "tmp").rmdir()          # only if empty
    except OSError:
        pass


def _hash_into_manifest1(paths, f: Path) -> str:
    m1 = json.loads(Path(paths["manifest1"]).read_text())
    rel = F._rel(f, ROOT)
    m1["files"][rel] = F.sha256_file(f)
    Path(paths["manifest1"]).write_text(json.dumps(m1, indent=1))
    return rel


def test_an_amended_file_passes_only_with_its_amendment(mock):
    paths, seed_file, work = mock
    hashed = work / "hashed_code.txt"
    hashed.write_text("v1")
    rel = _hash_into_manifest1(paths, hashed)
    old = F.sha256_file(hashed)
    assert V.verify(ROOT, paths, seed_file)["amended"] == {}
    hashed.write_text("v2 (the fix)")
    with pytest.raises(F.ManifestError, match="hashed_code.txt does not match"):
        V.verify(ROOT, paths, seed_file)
    am = Path(paths["out"]) / F.AMENDMENTS
    am.write_text(json.dumps([{"file": rel, "old_sha256": old, "new_sha256": F.sha256_file(hashed),
                               "deviation": "Deviation 98 (test)", "utc": "2026-12-02T00:00:00Z"}]))
    rep = V.verify(ROOT, paths, seed_file)
    assert rep["amended"] == {rel: F.sha256_file(hashed)} and rep["seeds"] == "checked"
    # the amendment covers exactly that file: another changed file still fails
    other = work / "other.txt"
    other.write_text("a")
    _hash_into_manifest1(paths, other)
    other.write_text("b")
    with pytest.raises(F.ManifestError, match="other.txt does not match"):
        V.verify(ROOT, paths, seed_file)
    other.write_text("a")
    # a broken chain is refused
    am.write_text(json.dumps([{"file": rel, "old_sha256": "9" * 64, "new_sha256": F.sha256_file(hashed),
                               "deviation": "x", "utc": "2026-12-02T00:00:00Z"}]))
    with pytest.raises(F.ManifestError, match="chain"):
        V.verify(ROOT, paths, seed_file)


def test_the_seed_digest_is_checked_or_reported_as_not_checked(mock):
    paths, seed_file, work = mock
    assert V.verify(ROOT, paths, seed_file)["seeds"] == "checked"
    wrong = work / "wrong_seeds.json"
    wrong.write_text(json.dumps(_seed_dict(8)))
    with pytest.raises(F.ManifestError, match="seed"):
        V.verify(ROOT, paths, wrong)
    original = F.seeds_digest
    rep = V.verify(ROOT, paths, None)
    assert rep["seeds"].startswith("not checked") and rep["manifest1_files"] > 40 and rep["manifest2_files"] == 1
    assert F.seeds_digest is original                   # the frozen function is restored
    # without the seed file every other check still runs
    hashed = work / "hashed_code.txt"
    hashed.write_text("v1")
    _hash_into_manifest1(paths, hashed)
    hashed.write_text("v2")
    with pytest.raises(F.ManifestError, match="hashed_code.txt does not match"):
        V.verify(ROOT, paths, None)
    assert F.seeds_digest is original


def test_stage_files_are_checked_against_results_json(mock):
    paths, seed_file, _ = mock
    out = Path(paths["out"])
    assert V.verify(ROOT, paths, seed_file)["stage_files"] == {}          # no results.json yet
    rec = {}
    for s in F.STAGES:
        (out / F.STAGE_FILES[s]).write_text(json.dumps({"stage": s}))
        rec[s] = {"file": F.STAGE_FILES[s], "sha256": F.sha256_file(out / F.STAGE_FILES[s])}
    (out / F.RESULTS).write_text(json.dumps({"stage_files": rec}))
    assert V.verify(ROOT, paths, seed_file)["stage_files"] == {s: F.STAGE_FILES[s] for s in F.STAGES}
    (out / F.STAGE_FILES["oracle"]).write_text(json.dumps({"stage": "oracle", "edited": True}))
    with pytest.raises(F.ManifestError, match=F.STAGE_FILES["oracle"]):
        V.verify(ROOT, paths, seed_file)
    (out / F.RESULTS).write_text(json.dumps({"stage_files": {s: rec[s] for s in F.STAGES[:-1]}}))
    with pytest.raises(F.ManifestError, match="not every stage"):
        V.verify(ROOT, paths, seed_file)


def test_cli_exit_status(monkeypatch, capsys):
    monkeypatch.setattr(V, "verify", lambda *a: {"amended": {"src/x.py": "ab" * 32}, "seeds": "checked",
                                                  "manifest1_files": 65, "manifest2_files": 77, "stage_files": {}})
    assert V.main(["--seeds", "s.json"]) == 0
    assert "src/x.py (abababababab)" in capsys.readouterr().out

    def bad(*a):
        raise F.ManifestError("Manifest 1: a.py does not match its hash")
    monkeypatch.setattr(V, "verify", bad)
    assert V.main([]) == 1
    assert "MISMATCH: Manifest 1: a.py" in capsys.readouterr().out
