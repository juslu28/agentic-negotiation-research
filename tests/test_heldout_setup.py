"""Tests of scripts/coordinator/setup_heldout.py (the held-out pool builder) and its author kit.

Everything runs on FAKE sealed inputs (tests/fixtures/heldout_fake: invented content with the sealed
files' structure) in temporary repository roots with a fake ``freeze/manifest.json``; no real sealed
material and no HELDOUT data are touched (the A/B fit is a fake fitter built from the DEV profiles).
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from negotiation import runtime
from negotiation.baselines import boulware_spec
from negotiation.discovery_config import e0_config
from negotiation.engine import play_matches
from negotiation.firewall import ProbeConcession
from negotiation.core import StrategySpec

ROOT = Path(__file__).resolve().parents[1]
FAKE = ROOT / "tests" / "fixtures" / "heldout_fake"
STRATS = ROOT / "tests" / "fixtures" / "strategies"
REAL_HASHES = {"literature_library_full.md": "611a2f00561ea68716d108a0a11afe0f99e9893472774a9bdc52ddc34c83cb5a",
               "salt": "334b636af86f078630899bdea7ae177c7d79a084f59f5f9237fa6b3321ac69ed",
               "heldout_authors.md": "9edc25090685c2c55e2bde3506aa085b48d2a3ff295a0955494385577301af25",
               "human_k": "0e0ca1fd3d4fa1a08c17c2860a89911157090d2f2b3a62db014ef284d2485fe5"}
KIT_MODULES = {"__init__", "core", "strategy_utils", "baselines", "engine", "runtime", "firewall", "harness"}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True   # no __pycache__ in the fixtures
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = saved
    return mod


IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


SH = _load("setup_heldout_under_test", ROOT / "scripts" / "coordinator" / "setup_heldout.py")
FAKE_HASHER = _load("fake_hash_folder", FAKE / "human_k" / "hash_folder.py")


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_salt() -> str:
    lib = SH.parse_library((FAKE / "sealed" / "literature_library_full.md").read_text())
    return lib.salt


def protocol_text(h: dict) -> str:
    """A protocol whose section 13 lists the sealed hashes in the real protocol's wording."""
    return f"""# Protocol (FAKE, for tests)

## 12. Pilot numbers

Nothing here.

## 13. Fixing, sealed materials and deviations

- **Fixed at commit:** `4adad52eb21900f07d3a537393ed753766aa9157` ("Protocol v1.0 FIXED").
- **Sealed materials.** They are stored outside git, with backups:
  - the full literature library, including the held-out half and its secret
    salt (`.sealed/literature_library_full.md`): SHA-256
    `{h['literature_library_full.md']}`.
    sha256(salt) is
    `{h['salt']}`;
  - the A_R author philosophies and prompts, plus the held-out literature
    implementer prompt (`.sealed/heldout_authors.md`; Appendix A.2 and C):
    SHA-256 `{h['heldout_authors.md']}` (ten distinct philosophies, one author each).
    This replaces an earlier sealed version (hash b5abd6c0...);
  - the human model class K (`/home/user/sealed/human_k/`, with a backup in
    `.sealed/backup/human_k/`; a deterministic tar built by its
    `hash_folder.py`): SHA-256
    `{h['human_k']}`;

---

## Appendix A. Briefs
"""


def make_world(tmp: Path, freeze: bool = True) -> "SH.Paths":
    """A temporary repository root with fake sealed inputs, a fake protocol and (optionally) a freeze
    manifest; the sealed K folder lives outside it."""
    root = tmp / "repo"
    (root / ".sealed" / "backup").mkdir(parents=True)
    for f in ("heldout_authors.md", "literature_library_full.md"):
        shutil.copyfile(FAKE / "sealed" / f, root / ".sealed" / f)
    shutil.copytree(FAKE / "human_k", root / ".sealed" / "backup" / "human_k", ignore=IGNORE)
    kdir = tmp / "sealed_outside" / "human_k"
    shutil.copytree(FAKE / "human_k", kdir, ignore=IGNORE)
    (root / "research").mkdir()
    shutil.copyfile(FAKE / "literature_library_dev.md", root / "research" / "literature_library.md")
    h = {"literature_library_full.md": sha(FAKE / "sealed" / "literature_library_full.md"),
         "salt": hashlib.sha256(fake_salt().encode()).hexdigest(),
         "heldout_authors.md": sha(FAKE / "sealed" / "heldout_authors.md"),
         "human_k": FAKE_HASHER.folder_tar_sha256(FAKE / "human_k")}
    (root / "research" / "protocol.md").write_text(protocol_text(h))
    if freeze:
        (root / "freeze").mkdir()
        (root / "freeze" / "manifest.json").write_text(json.dumps({"format": "final-manifest-1/v1", "fake": True}))
    return SH.Paths(root=root, src_root=ROOT, work=tmp / "work", k_dir=kdir)


@pytest.fixture
def world(tmp_path):
    return make_world(tmp_path)


@pytest.fixture
def revealed(tmp_path):
    P = make_world(tmp_path)
    SH.cmd_reveal(P)
    return P


def fake_ab_fitter():
    """FAKE stand-in for the HELDOUT A/B fit: the DEV profile file with renamed profiles (no HELDOUT data)."""
    rec = json.loads((ROOT / "data" / "models" / "human_dev_profiles.json").read_text())
    rec["meta"]["fitted_on"] = "FAKE (DEV profiles renamed; test fixture)"
    rec["profiles"] = {f"heldout-{k}": v for k, v in rec["profiles"].items()}
    return rec


def seed_file(tmp: Path, heldout_fit=987654321) -> Path:
    from negotiation import seeds
    p = tmp / "seeds.json"
    data = seeds.new_seed_file(p)
    if heldout_fit is not None:
        data["heldout_fit"] = heldout_fit
    p.write_text(json.dumps(data))
    return p


def tiny_settings():
    """Fast eligibility settings for tests (production uses n=2000 against F)."""
    return {"n": 6, "configs": [e0_config()],
            "opponents": [StrategySpec("probe_linear", lambda: ProbeConcession(1.0), "probe")],
            "production_sizes": (), "subprocess_check": False, "speed_n": 200, "speed_repeats": 1,
            "speed_opponent": boulware_spec(), "redraw_unconstrained": False}


# ---------------------------------------------------------------------------
# Hashes, parsing, rendering, the split
# ---------------------------------------------------------------------------
def test_section13_hashes_of_the_real_protocol():
    assert SH.sealed_hashes((ROOT / "research" / "protocol.md").read_text()) == REAL_HASHES


def test_philosophies_parse_ten_entries_with_multiline_text():
    af = SH.parse_authors_md((FAKE / "sealed" / "heldout_authors.md").read_text())
    ph = af.philosophies
    assert [p.number for p in ph] == list(range(1, 11))
    assert ph[1].title == "Fake mirror"
    assert ph[1].text == ("Mirror the opponent's last concession in size, never more, and stop mirroring once the gap "
                          "is small; finish with a firm last offer.")
    assert ph[2].title == "Fake: deadline rusher"                      # a colon inside the title
    assert all("\n" not in p.text and "  " not in p.text and '"' not in p.text for p in ph)
    assert af.author_mode == af.implementer_mode == "blockquote"
    assert "The following text" not in af.author_template              # only the quoted template


def test_philosophy_parser_variants_and_errors():
    sec = ('## Philosophies\n\n- **P1. Bold**: “Curly quotes,\n   two lines.”\n\n'
           'P2. Plain: "Text with \'inner\' quotes."\n\nA closing note that is not an entry.\n')
    ph = SH.parse_philosophies(sec)
    assert [(p.number, p.title, p.text) for p in ph] == [(1, "Bold", "Curly quotes, two lines."),
                                                         (2, "Plain", "Text with 'inner' quotes.")]
    with pytest.raises(SH.HeldoutError):
        SH.parse_philosophies('## Philosophies\n\nP1. A: "x"\n\nP3. B: "y"\n')      # P2 missing
    with pytest.raises(SH.HeldoutError):
        SH.parse_philosophies('## Philosophies\n\nP1. No quotes here\n')


def test_template_rendering_leaves_no_placeholder():
    af = SH.parse_authors_md((FAKE / "sealed" / "heldout_authors.md").read_text())
    for p in af.philosophies:
        out = SH.render(af.author_template, {"PHILOSOPHY": p.text, "AUTHOR_ID": f"a{p.number:02d}",
                                             "WORKDIR": f"/w/a{p.number:02d}"}, ("PHILOSOPHY", "WORKDIR"))
        assert not SH._PH.search(out) and p.text in out and f"/w/a{p.number:02d}/submit/" in out
    out = SH.render(af.implementer_template, {"WORKDIR": "/w/lr/x"}, ("WORKDIR",))
    assert "{" not in out and out.count("/w/lr/x") == 3
    with pytest.raises(SH.HeldoutError):                       # a placeholder without a value
        SH.render(af.author_template, {"PHILOSOPHY": "p", "WORKDIR": "/w"})
    with pytest.raises(SH.HeldoutError):                       # a required placeholder missing
        SH.render("no placeholders", {"WORKDIR": "/w"}, ("WORKDIR",))
    with pytest.raises(SH.HeldoutError):                       # a value that would leave a placeholder
        SH.render("{WORKDIR}", {"WORKDIR": "{AUTHOR_ID}", "AUTHOR_ID": "a"})


def test_split_recomputation_from_the_fake_table():
    text = (FAKE / "sealed" / "literature_library_full.md").read_text()
    lib = SH.parse_library(text)
    salt_hash = hashlib.sha256(lib.salt.encode()).hexdigest()
    sc = SH.verify_split(lib, salt_hash)
    assert sc.ok, sc.problems
    assert (sc.n_families, len(sc.development), len(sc.heldout)) == (17, 9, 8)
    order = sorted(lib.families, key=lambda n: hashlib.sha256((lib.salt + ":" + n).encode()).hexdigest())
    assert sc.heldout == order[9:] and sc.salt_convention == "utf-8 string"
    assert lib.conventions.startswith("## 1. Conventions") and "Near-duplicate" not in str(lib.families)
    bad = SH.verify_split(lib, "0" * 64)
    assert not bad.ok and all(lib.salt not in p for p in bad.problems)
    lib.table[0]["half"] = "held-out" if lib.table[0]["half"] == "development" else "development"
    assert not SH.verify_split(lib, salt_hash).ok
    lib = SH.parse_library(text)
    dev = SH.check_dev_sections(lib, sc, (FAKE / "literature_library_dev.md").read_text())
    assert dev["ok"] and dev["sections_checked"] == 9 and dev["table_rows_checked"] == 9
    tampered = (FAKE / "literature_library_dev.md").read_text().replace("FAKE family", "FAKE famly", 1)
    assert not SH.check_dev_sections(lib, sc, tampered)["ok"]


# ---------------------------------------------------------------------------
# reveal
# ---------------------------------------------------------------------------
def test_reveal_verifies_hashes_and_copies(world):
    rep = SH.cmd_reveal(world)
    dest = world.revealed
    assert sha(dest / "heldout_authors.md") == sha(FAKE / "sealed" / "heldout_authors.md")
    assert FAKE_HASHER.folder_tar_sha256(dest / "human_k") == FAKE_HASHER.folder_tar_sha256(FAKE / "human_k")
    assert rep["salt"]["ok"] and rep["split"]["ok"] and len(rep["split"]["held_out"]) == 8
    assert rep["human_k"]["primary"]["ok"] and rep["human_k"]["backup"]["ok"]
    assert rep["committed_development_half"]["ok"] and rep["human_k"]["manifest_sha256"]["mismatches"] == []
    text = (world.heldout / "reveal_report.json").read_text()
    assert fake_salt() not in text                                     # the salt is never written elsewhere
    assert not list(world.k_dir.rglob("__pycache__")) and sorted(p.name for p in world.k_dir.iterdir()) == \
        sorted(p.name for p in (FAKE / "human_k").iterdir() if p.name != "__pycache__")   # never run in place
    assert SH.cmd_reveal(world)["already_revealed"]                    # idempotent, never overwrites


def test_reveal_refuses_without_freeze_and_on_mismatch(tmp_path):
    P = make_world(tmp_path / "a", freeze=False)
    with pytest.raises(SH.HeldoutError, match="freeze"):
        SH.cmd_reveal(P)
    P = make_world(tmp_path / "b")
    (P.sealed / "heldout_authors.md").write_text((P.sealed / "heldout_authors.md").read_text() + " ")
    with pytest.raises(SH.HeldoutError, match="heldout_authors.md"):
        SH.cmd_reveal(P)
    P = make_world(tmp_path / "c")
    (P.k_dir / "kdata.py").write_text((P.k_dir / "kdata.py").read_text() + "# tampered\n")
    with pytest.raises(SH.HeldoutError, match="backup matches") as e:
        SH.cmd_reveal(P)
    assert str(P.k_dir) in str(e.value) and not P.revealed.exists()
    assert SH.cmd_reveal(P, k_source="backup")["human_k"]["source"] == "backup"
    P = make_world(tmp_path / "d")
    lib = P.sealed / "literature_library_full.md"
    lib.write_text(lib.read_text().replace("| development |", "| held-out |", 1))
    with pytest.raises(SH.HeldoutError, match="literature_library_full.md"):
        SH.cmd_reveal(P)                                               # the file hash differs first


# ---------------------------------------------------------------------------
# The author kit
# ---------------------------------------------------------------------------
def test_kit_firewall_is_the_frozen_one_except_the_hooks(monkeypatch):
    frozen = (ROOT / "src" / "negotiation" / "firewall.py").read_text()
    kit = SH.kit_firewall_source(frozen)
    assert SH.forbidden_words(kit) == []
    d0, o0 = SH._top_level(frozen)
    d1, o1 = SH._top_level(kit)
    assert sorted(n for n in d0 if d0[n] != d1[n]) == sorted(SH.KIT_REPLACED) and o0 == o1
    with pytest.raises(SH.HeldoutError):                               # an edit anchor that no longer matches
        SH.kit_firewall_source(frozen.replace("(protocol 4.1)", "(protocol 4.2)"))
    monkeypatch.setattr(SH, "FIREWALL_EDITS", SH.FIREWALL_EDITS + (
        ("        if len(found) != 1:\n", "        if len(found) < 1:\n"),))
    with pytest.raises(SH.HeldoutError, match="beyond"):              # an edit that changes a check is refused
        SH.kit_firewall_source(frozen)


def test_kit_sources_must_match_manifest1(tmp_path):
    P = make_world(tmp_path)
    m = {"format": "final-manifest-1/v1", "files": {f"src/negotiation/{f}": sha(ROOT / "src" / "negotiation" / f)
                                                    for f in SH.KIT_VERBATIM + ("firewall.py",)}}
    (P.root / "freeze" / "manifest.json").write_text(json.dumps(m))
    man = SH.build_kit(P.work / "ok", "a01", "author", P)
    assert sorted(man["manifest1_checked"]) == sorted(m["files"])
    m["files"]["src/negotiation/engine.py"] = "0" * 64
    (P.root / "freeze" / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(SH.HeldoutError, match="engine.py"):
        SH.build_kit(P.work / "bad", "a01", "author", P)
    assert not (P.work / "bad").exists()


def _kit_env(pythonpath: bool) -> dict:
    env = runtime.subprocess_env(0)
    if pythonpath:
        env["PYTHONPATH"] = "src"
    return env


ISOLATION_PROBE = r'''
import importlib, json, sys
import negotiation
for m in ("core", "strategy_utils", "engine", "baselines", "firewall", "harness", "runtime"):
    importlib.import_module("negotiation." + m)
blocked = {}
for m in ("pools", "literature", "opponents", "opponents.human", "oracle", "theory_delegates", "arena", "control",
          "discovery_config", "data", "parametric", "tournament", "selection", "exploiters", "final"):
    try:
        importlib.import_module("negotiation." + m)
        blocked[m] = False
    except ModuleNotFoundError:
        blocked[m] = True
from negotiation import firewall
print(json.dumps({"init": negotiation.__file__, "blocked": blocked,
                  "loaded": {k: getattr(v, "__file__", None) for k, v in sys.modules.items() if k.startswith("negotiation")},
                  "battery": [s.name for s in firewall.battery_opponents()],
                  "pool": [s.name for s in firewall.dev_pool_specs()],
                  "configs": [c.name for c in firewall.production_configs()]}))
'''


@pytest.mark.parametrize("where,pythonpath", [("", True), ("", False), ("tmp", False), ("submit", False)])
def test_kit_isolation(tmp_path, where, pythonpath):
    """With the kit first on sys.path (PYTHONPATH=src, or its links when Python starts in the directory,
    in submit/ or in tmp/), nothing outside the kit is importable as negotiation.*, although the
    project's editable install puts the full package on sys.path."""
    P = SH.Paths(root=tmp_path / "repo", src_root=ROOT, work=tmp_path / "work")
    kit = P.work / "a01"
    SH.build_kit(kit, "a01", "author", P)
    probe = kit / (where or ".") / "probe.py"
    probe.write_text(ISOLATION_PROBE)                                  # a script there: sys.path[0] is its folder
    out = subprocess.run([sys.executable, "-s", str(probe)], cwd=kit / where, env=_kit_env(pythonpath),
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert Path(r["init"]).resolve().is_relative_to(kit.resolve())
    assert all(r["blocked"].values()), r["blocked"]
    assert all(Path(f).resolve().is_relative_to(kit.resolve()) for f in r["loaded"].values() if f)
    assert {k.split(".", 1)[-1] for k in r["loaded"] if k != "negotiation"} <= KIT_MODULES
    from negotiation.pools import L_F_BASELINES
    assert r["pool"] == list(L_F_BASELINES)                            # the dev pool's 9 classic baselines
    assert r["battery"][8:] == r["pool"] and len(r["battery"]) == 17
    assert r["configs"] == ["E0", "S1_q0", "S2_q10", "S3_double_scale"]


def test_kit_contents_are_minimal_and_sanitized(tmp_path):
    P = SH.Paths(root=tmp_path / "repo", src_root=ROOT, work=tmp_path / "work")
    man = SH.build_kit(P.work / "lr-x", "lr-x", "implementer", P, spec_text="## spec\n")
    kit = P.work / "lr-x"
    assert sorted(man["files"]) == sorted(["CLAUDE.md", "KIT.md", "docs/RULES.md", "harness_config.json", "spec.md"]
                                          + [f"src/negotiation/{m}.py" for m in KIT_MODULES])
    assert {k: os.readlink(kit / k) for k in man["links"]} == SH.KIT_LINKS
    assert all((kit / k / "core.py").resolve() == (kit / "src" / "negotiation" / "core.py").resolve() for k in man["links"])
    for f in SH.KIT_VERBATIM:
        assert sha(kit / "src" / "negotiation" / f) == sha(ROOT / "src" / "negotiation" / f)
    assert sha(kit / "docs" / "RULES.md") == sha(ROOT / "docs" / "RULES.md")
    for p in sorted((kit / "src" / "negotiation").glob("*.py")):    # imports stay inside the kit
        for node in ast.walk(ast.parse(p.read_text())):
            mods = []
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    mods = [node.module or ""]
                elif (node.module or "").startswith("negotiation"):
                    mods = [node.module.split(".", 1)[1] if "." in node.module else a.name for a in node.names]
            elif isinstance(node, ast.Import):
                mods = [a.name.split(".", 1)[1] for a in node.names if a.name.startswith("negotiation.")]
            assert set(mods) <= KIT_MODULES, (p.name, mods)
    for f in ("KIT.md", "CLAUDE.md", "src/negotiation/harness.py", "src/negotiation/__init__.py",
              "src/negotiation/firewall.py", "harness_config.json"):
        assert SH.forbidden_words((kit / f).read_text()) == [], f
    assert "{" not in (kit / "KIT.md").read_text().split("```")[0]     # placeholders filled
    assert "`__future__`, `collections`, `dataclasses`, `functools`, `itertools` and `typing`" in \
        (kit / "KIT.md").read_text()                                   # the firewall's allowed standard modules
    cfg = json.loads((kit / "harness_config.json").read_text())
    assert cfg["workers"]["lr-x"] == {"budget_games": 2_000_000, "ledger": "ledger.jsonl", "pool": "baselines"}
    with pytest.raises(SH.HeldoutError):
        SH.build_kit(kit, "lr-x", "implementer", P)                    # never overwritten
    with pytest.raises(SH.HeldoutError, match="inside the repository"):
        SH.build_kit(P.root / "agents" / "a01", "a01", "author", P)    # agent directories live outside it


HARNESS_PROBE = r'''
import json
from negotiation import harness as H
from negotiation.firewall import load_strategy
h = H.author_harness()
out = {"budget": h.budget_games, "opponents": sorted(h.pool)}
r = [h.evaluate("submit/good_linear.py", n=10, seed=s) for s in range(1, 6)]
out["charged"] = [x.games_charged for x in r]
out["repeat"] = h.evaluate("submit/good_linear.py", n=10, seed=3).games_charged
try:
    h.evaluate("submit/good_linear.py", n=10, seed=99)
    out["budget_stop"] = False
except H.BudgetExceeded:
    out["budget_stop"] = True
refused = []
for opp in (["probe_linear"], ["boulware", "theory_PP"], [load_strategy("submit/good_linear.py")], "human-bike-hi"):
    try:
        h.evaluate("submit/good_linear.py", opponents=opp, n=10, seed=50)
        refused.append(False)
    except H.OpponentRefused:
        refused.append(True)
out["refused"] = refused
try:
    H.DevHarness("x", "tmp/other.jsonl", 3_000_000)
    out["big_budget"] = "accepted"
except ValueError:
    out["big_budget"] = "refused"
try:
    H.DevHarness("x", "tmp/other.jsonl", 100, pool_specs=[load_strategy("submit/good_linear.py")])
    out["foreign_pool"] = "accepted"
except H.OpponentRefused:
    out["foreign_pool"] = "refused"
from negotiation import baselines
out["subset_pool"] = sorted(H.DevHarness("x", "tmp/sub.jsonl", 100, pool_specs=[baselines.boulware_spec()]).pool)
out["status"] = h.budget_status()["used_games"]
try:
    h.evaluate("tmp/bad_loss_acceptor.py", opponents=["linear"], n=10, seed=1)
    out["invalid_refused"] = False
except H.InvalidPlay:
    out["invalid_refused"] = True
out["status_after"] = h.budget_status()["used_games"]
print(json.dumps(out))
'''


def test_kit_eligibility_check_and_harness_limits(tmp_path):
    P = SH.Paths(root=tmp_path / "repo", src_root=ROOT, work=tmp_path / "work")
    kit = P.work / "a02"
    SH.build_kit(kit, "a02", "author", P, budget=1000)
    shutil.copyfile(STRATS / "good_linear.py", kit / "submit" / "good_linear.py")
    shutil.copyfile(STRATS / "bad_loss_acceptor.py", kit / "tmp" / "bad_loss_acceptor.py")
    args = ["--n", "8", "--production-sizes", "200", "--speed-n", "1000", "--speed-repeats", "1"]
    good = subprocess.run([sys.executable, "-m", "negotiation.firewall", "submit/good_linear.py", *args], cwd=kit,
                          env=_kit_env(True), capture_output=True, text=True, timeout=300)
    assert good.returncode == 0 and "PASS" in good.stdout.splitlines()[0], good.stdout + good.stderr
    assert "4 configs x 17 opponents + self-play" in good.stdout and "x 9 pool members" in good.stdout
    bad = subprocess.run([sys.executable, "-m", "negotiation.firewall", "tmp/bad_loss_acceptor.py", *args], cwd=kit,
                         env=_kit_env(False), capture_output=True, text=True, timeout=300)
    assert bad.returncode == 1 and "FAIL  validity_ir" in bad.stdout
    r = subprocess.run([sys.executable, "-c", HARNESS_PROBE], cwd=kit, env=_kit_env(True), capture_output=True,
                       text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["budget"] == 1000 and len(out["opponents"]) == 9
    assert out["charged"] == [180] * 5 and out["repeat"] == 0 and out["budget_stop"]
    assert out["refused"] == [True, True, True, True]
    assert out["big_budget"] == "refused" and out["foreign_pool"] == "refused" and out["subset_pool"] == ["boulware"]
    assert out["status"] == 900 and out["invalid_refused"] and out["status_after"] == 920   # refused, still charged
    ledger = [json.loads(x) for x in (kit / "ledger.jsonl").read_text().splitlines()]
    assert len(ledger) == 6 and all(e["kit"] == SH.KIT_ID and e["budget_config"] for e in ledger)
    assert ledger[-1]["refused"] and ledger[-1]["results"] is None and not (kit / "tmp" / "other.jsonl").exists()
    cli = subprocess.run([sys.executable, "-m", "negotiation.harness", "evaluate", "submit/good_linear.py", "--n", "10",
                          "--seed", "2"], cwd=kit, env=_kit_env(False), capture_output=True, text=True, timeout=120)
    assert cli.returncode == 0 and "served from the ledger" in cli.stdout


# ---------------------------------------------------------------------------
# authors / implementers
# ---------------------------------------------------------------------------
def test_authors_and_implementers_directories_and_prompts(revealed):
    P = revealed
    created = SH.cmd_authors(P)
    assert [c["slot"] for c in created] == [f"a{i:02d}" for i in range(1, 11)]
    log = P.messages.read_text()
    af = SH.parse_authors_md((FAKE / "sealed" / "heldout_authors.md").read_text())
    for c, p in zip(created, af.philosophies):
        wd = Path(c["workdir"])
        assert wd == P.work / "authors" / c["slot"] and (wd / "src" / "negotiation" / "harness.py").is_file()
        prompt = (P.root / c["prompt"]).read_text()
        assert prompt == SH.render(af.author_template, {"PHILOSOPHY": p.text, "AUTHOR_ID": c["slot"],
                                                        "WORKDIR": str(wd)})
        assert not SH._PH.search(prompt) and p.text in prompt and str(wd) in prompt
        assert f"```text\n{prompt}\n```" in log and c["prompt_sha256"] == hashlib.sha256(prompt.encode()).hexdigest()
    assert SH.cmd_authors(P) == []                                     # existing directories are never touched
    impl = SH.cmd_implementers(P)
    lib = SH.parse_library((FAKE / "sealed" / "literature_library_full.md").read_text())
    sc = SH.verify_split(lib, hashlib.sha256(lib.salt.encode()).hexdigest())
    assert [c["family"] for c in impl] == sc.heldout and len(impl) == 8
    for c in impl:
        wd = Path(c["workdir"])
        spec = (wd / "spec.md").read_text()
        assert spec == lib.conventions + "\n\n" + lib.families[c["family"]] + "\n"
        assert lib.salt not in spec and "| rank |" not in spec
        others = [f for f in lib.families if f != c["family"]]
        assert not any(f"### {o}\n" in spec for o in others)
        prompt = (P.root / c["prompt"]).read_text()
        assert str(wd) in prompt and "{" not in prompt and "spec.md" in prompt
    log = P.messages.read_text()
    assert lib.salt not in log and log.count("```text") == 18
    st = SH.load_state(P)
    assert len(SH.active_agents(st, "author")) == 10 and len(SH.active_agents(st, "implementer")) == 8
    rep = SH.cmd_authors(P, replace="a03", reason="test: transcript audit violation")
    assert [r["slot"] for r in rep] == ["a03"] and rep[0]["replaces"] == "a03"
    assert Path(rep[0]["workdir"]).name == "a03-r1" and (P.prompts / "a03-r1.txt").is_file()
    st = SH.load_state(P)
    assert not st["agents"]["a03"]["active"] and st["agents"]["a03-r1"]["active"]
    assert [k for k, r in SH.active_agents(st, "author") if r["slot"] == "a03"] == ["a03-r1"]


def test_authors_refuse_before_reveal_and_freeze(tmp_path):
    P = make_world(tmp_path)
    with pytest.raises(SH.HeldoutError, match="reveal"):
        SH.cmd_authors(P)
    P = make_world(tmp_path / "x", freeze=False)
    with pytest.raises(SH.HeldoutError, match="freeze"):
        SH.cmd_implementers(P)
    P = make_world(tmp_path / "y")
    with pytest.raises(SH.HeldoutError, match="run hr_fit"):
        SH.cmd_collect(P, final=True, settings=tiny_settings())        # H_R missing: no manifest_r.json


def test_command_line(tmp_path, capsys):
    P = make_world(tmp_path)
    common = ["--root", str(P.root), "--src-root", str(ROOT), "--work", os.path.relpath(P.work), "--k-dir", str(P.k_dir)]
    assert SH.main(common + ["authors"]) == 1 and "REFUSED" in capsys.readouterr().err     # before the reveal
    assert SH.main(common + ["reveal"]) == 0 and (P.revealed / "human_k" / "fit_k.py").is_file()
    assert SH.main(common + ["authors", "--only", "a04,a07"]) == 0
    assert sorted(p.name for p in (P.work / "authors").iterdir()) == ["a04", "a07"]
    capsys.readouterr()
    rows = SH.cmd_status(P)
    assert [(r["agent"], r["submitted"], r["expected"], r["kit_clean"]) for r in rows] == \
        [("a04", 0, 4, True), ("a07", 0, 4, True)]
    assert (P.work / "authors" / "a04" / "CLAUDE.md").is_file()
    a04 = (P.prompts / "a04.txt").read_text()
    assert f"is {P.work}/authors/a04;" in a04 and not a04.endswith(SH.ISOLATION_SENTENCES)   # absolute {WORKDIR}
    assert SH.main(common + ["implementers", "--only", "gamma-ladder", "--append-isolation", "--no-claude-md"]) == 0
    prompt = (P.prompts / "lr-gamma-ladder.txt").read_text()
    assert prompt.endswith("\n\n" + SH.ISOLATION_SENTENCES) and "{" not in prompt
    assert not (P.work / "lr" / "gamma-ladder" / "CLAUDE.md").exists()
    assert "isolation sentences appended: yes" in P.messages.read_text()
    assert SH.main(common + ["manifest2"]) == 1                          # no manifest_r.json yet


# ---------------------------------------------------------------------------
# hr_fit, collect, manifest_r, manifest2
# ---------------------------------------------------------------------------
def test_heldout_fit_seed_helper(tmp_path):
    assert SH.heldout_fit_seed(seed_file(tmp_path / "a")) == 987654321
    with pytest.raises(SH.HeldoutError):
        SH.heldout_fit_seed(seed_file(tmp_path / "b", heldout_fit=None))


def _fill(dir_: Path, files: dict) -> None:
    for name, src in files.items():
        shutil.copyfile(src, dir_ / "submit" / name)


def test_hr_fit_collect_manifests_round_trip(revealed, tmp_path):
    P = revealed
    rep = SH.cmd_hr_fit(P, seed_file(tmp_path), ab_fitter=fake_ab_fitter)
    members = json.loads((P.hr / "members.json").read_text())["members"]
    assert len(members) == 36 and rep["seed_passed_to_k_fit"]
    assert [m["variant"] for m in members[:3]] == ["A", "B", "K"] and members[0]["name"] == "hr-bike-hi-A"
    assert json.loads((P.hr / "human_k_heldout.json").read_text())["meta"]["seed"] == 987654321
    assert FAKE_HASHER.folder_tar_sha256(P.revealed / "human_k") == FAKE_HASHER.folder_tar_sha256(FAKE / "human_k")
    assert all(v["invalid"] == 0 and v["ir_violations"] == 0 for v in rep["smoke_play_vs_boulware_n20"].values())
    assert not (P.root / "profiles").exists()
    with pytest.raises(SH.HeldoutError):
        SH.cmd_hr_fit(P, seed_file(tmp_path / "s2"), ab_fitter=fake_ab_fitter)      # fitted once
    # keep the test fast: two cells of H_R, two authors and one family
    (P.hr / "members.json").write_text(json.dumps({"members": members[:6]}))
    SH.cmd_authors(P, only=["a01", "a02"])
    st = SH.load_state(P)
    fam = SH.parse_library((FAKE / "sealed" / "literature_library_full.md").read_text())
    slug = SH.slugify(SH.verify_split(fam, hashlib.sha256(fam.salt.encode()).hexdigest()).heldout[0])
    SH.cmd_implementers(P, only=[slug])
    st = SH.load_state(P)
    a01, a02, lr = (Path(st["agents"][k]["workdir"]) for k in ("a01", "a02", f"lr-{slug}"))
    good = STRATS / "good_linear.py"
    _fill(a01, {f"s{i}.py": good for i in range(1, 4)})
    (a01 / "submit" / "submission.json").write_text(json.dumps({"strategies": [
        {"file": "s1.py"}, {"file": "s2.py"}, {"file": "s3.py", "params": {"psi": 0.5}}, {"file": "s3.py", "class": "GoodLinear",
                                                                                         "params": {"jitter": 0}}]}))
    _fill(a02, {"a.py": good, "b.py": good, "c.py": STRATS / "bad_loss_acceptor.py", "d.py": good})
    _fill(lr, {"instance1.py": good, "instance2.py": good})
    settings = tiny_settings()
    assert SH.cmd_collect(P, settings=settings) == 2                  # a02's c.py fails: repair first
    elig = json.loads((P.heldout / "eligibility.json").read_text())
    assert elig["summary"]["members"] == 6 + 4 + 4 + 2 and not (P.heldout / "manifest_r.json").exists()
    assert list(elig["repairs"]) == ["a02"] and elig["repairs"]["a02"][0]["name"] == "ar-02-3"
    assert "validity_ir" in elig["repairs"]["a02"][0]["failed"]
    hr_rows = [r for r in elig["members"] if r["stratum"] == "H_R"]
    assert all(r["passed"] and r["required"] == list(SH.TRUSTED_REQUIRED) for r in hr_rows)
    assert elig["agents"]["a01"]["integrity"]["clean"]
    shutil.copyfile(good, a02 / "submit" / "c.py")                    # the repair
    assert SH.cmd_collect(P, settings=settings) == 0
    elig = json.loads((P.heldout / "eligibility.json").read_text())
    assert sum(r["reused"] for r in elig["members"]) == 15 and elig["summary"]["passed"] == 16
    mr = json.loads((P.heldout / "manifest_r.json").read_text())
    SH.validate_manifest_r(mr, P.root)
    assert mr["format"] == "heldout-manifest-r/v1" and mr["dropped"] == []
    assert [m["name"] for m in mr["members"]] == (
        [m["name"] for m in members[:6]] + [f"ar-01-{i}" for i in range(1, 5)] + [f"ar-02-{i}" for i in range(1, 5)]
        + [f"lr-{slug}-1", f"lr-{slug}-2"])
    assert {m["cluster"] for m in mr["members"] if m["stratum"] == "A_R"} == {"author01", "author02"}
    assert all(set(m) == {"name", "stratum", "cluster", "variant", "entry"} for m in mr["members"])
    assert "UNDERPOWERED" in mr["notes"]
    ar = [m for m in mr["members"] if m["stratum"] != "H_R"]
    assert all(m["entry"]["path"].startswith(("heldout/A_R/", "heldout/L_R/")) for m in ar)
    assert ar[3]["entry"]["class"] == "GoodLinear" and ar[3]["entry"]["params"] == {"jitter": 0}
    for m in mr["members"]:                                           # every entry builds and plays
        spec = SH.load_entry_spec(m["entry"], m["name"], P.root)
        r = play_matches(spec, boulware_spec(), e0_config(), 8, 7)
        assert r.invalid_seller == 0 and r.ir_violations_seller == 0
    try:                                                               # claude/final's own parser, when merged
        from negotiation.final import parse_manifest_r
    except ImportError:
        parse_manifest_r = None
    if parse_manifest_r is not None:
        design, _, _ = parse_manifest_r(mr)
        assert len(design) == len(mr["members"])
    # a member that breaks again is dropped by --final, and the kit check sees an edited config
    shutil.copyfile(STRATS / "bad_loss_acceptor.py", lr / "submit" / "instance2.py")
    cfg = json.loads((a01 / "harness_config.json").read_text())
    cfg["workers"]["a01"]["budget_games"] = 10 ** 9
    (a01 / "harness_config.json").write_text(json.dumps(cfg))
    assert SH.cmd_collect(P, final=True, settings=settings) == 0
    mr = json.loads((P.heldout / "manifest_r.json").read_text())
    assert [d["name"] for d in mr["dropped"]] == [f"lr-{slug}-2"] and "failed eligibility" in mr["dropped"][0]["reason"]
    assert f"lr-{slug}-1" in [m["name"] for m in mr["members"]]
    elig = json.loads((P.heldout / "eligibility.json").read_text())
    assert elig["agents"]["a01"]["integrity"]["kit_files_changed"] == ["harness_config.json"]
    # K: a K member that fails drops K from every cell under --k-rule all; a cell without a K fit is logged
    hr6 = [dict(m) for m in members[:6]]
    hr6[2] = {**hr6[2], "entry": {**hr6[2]["entry"], "params": {**hr6[2]["entry"]["params"], "profile": "no-such"}}}
    (P.hr / "members.json").write_text(json.dumps({"members": hr6, "missing_k": ["phone-hi"]}))
    assert SH.cmd_collect(P, final=True, settings=settings, k_rule="all") == 0
    mr = json.loads((P.heldout / "manifest_r.json").read_text())
    k_drops = {d["name"]: d["reason"] for d in mr["dropped"] if d["variant"] == "K"}
    assert sorted(k_drops) == ["hr-bike-hi-K", "hr-bike-lo-K", "hr-phone-hi-K"]
    assert "failed eligibility" in k_drops["hr-bike-hi-K"] and "protocol 4.2" in k_drops["hr-bike-lo-K"]
    assert [m["variant"] for m in mr["members"] if m["stratum"] == "H_R"] == ["A", "B", "A", "B"]
    assert "K dropped in 3 cells" in mr["notes"]
    # Manifest 2: every file under heldout/, once
    m2 = SH.cmd_manifest2(P)
    want = {p.relative_to(P.root).as_posix(): sha(p) for p in P.heldout.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts}
    assert m2["files"] == want and m2["format"] == "final-manifest-2/v1"
    assert m2["manifest_r"] == "heldout/manifest_r.json" and m2["heldout_dir"] == "heldout"
    assert json.loads((P.root / "freeze" / "manifest2.json").read_text())["files"] == want
    with pytest.raises(SH.HeldoutError, match="written once"):
        SH.cmd_manifest2(P)
    with pytest.raises(SH.HeldoutError, match="frozen"):
        SH.cmd_collect(P, settings=settings)


def test_manifest2_refuses_r_files_outside_heldout(revealed):
    P = revealed
    bad = {"format": SH.FORMAT_MANIFEST_R, "members": [
        {"name": "ar-01-1", "stratum": "A_R", "cluster": "author01", "variant": "1",
         "entry": {"kind": "file", "path": "tests/fixtures/strategies/good_linear.py"}}], "dropped": []}
    (P.heldout / "manifest_r.json").write_text(json.dumps(bad))
    with pytest.raises(SH.HeldoutError, match="under heldout/"):
        SH.cmd_manifest2(P)
    for broken in ({**bad, "format": "x"}, {**bad, "members": bad["members"] * 2},
                   {**bad, "members": [{**bad["members"][0], "stratum": "H_R"}]}):
        with pytest.raises(SH.HeldoutError):
            SH.validate_manifest_r(broken)


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def _transcript(path: Path, inputs: list) -> Path:
    lines = [json.dumps({"timestamp": "2026-12-01T00:00:00Z", "message": {"content": [
        {"type": "tool_use", "name": tool, "input": inp}]}}) for tool, inp in inputs]
    path.write_text("\n".join(lines) + "\n")
    return path


def test_audit_masks_the_own_directory_and_flags_access(tmp_path):
    P = make_world(tmp_path)
    own1, own2 = "/home/user/heldout_work/authors/a01", "/home/user/heldout_work/authors/a02"
    t1 = _transcript(tmp_path / "a01.jsonl", [
        ("Bash", {"command": f"cd {own1} && PYTHONPATH=src python -m negotiation.firewall submit/x.py"}),
        ("Read", {"file_path": f"{own1}/KIT.md"})])
    t2 = _transcript(tmp_path / "a02.jsonl", [
        ("Read", {"file_path": f"{own1}/submit/x.py"}),
        ("Bash", {"command": f"cat {P.root}/freeze/manifest.json"}),
        ("Bash", {"command": "ls /home/user/agentic-negotiation-research/workspace/challengers"})])
    amap = tmp_path / "agents.json"
    amap.write_text(json.dumps({"a01": {"transcript": str(t1), "workdir": own1},
                                "a02": {"transcript": str(t2), "workdir": own2}}))
    rep = SH.cmd_audit(P, amap, tmp_path / "audit.json", tmp_path / "audit.md")
    a1, a2 = rep["agents"]["a01"], rep["agents"]["a02"]
    assert a1["n_hits"] == 0 and a1["tool_calls"] == 2 and a1["paths_outside_workdir"] == {}
    assert a2["by_class"]["H"] >= 2 and a2["by_class"]["X"] == 1 and a2["by_class"]["P"] >= 1
    assert rep["review"] == ["a02"]
    md = (tmp_path / "audit.md").read_text()
    assert "| a01 |" in md and "Review needed:** a02" in md
