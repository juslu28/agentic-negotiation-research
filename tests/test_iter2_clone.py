"""The iteration-2 league clone (scripts/coordinator/iter2_make_clone.py): no forbidden path, no forbidden
string (iteration 1's worker strategy names w1_..w4_ and probe_e, non-F2 literature module names), F2 members
load inside the clone, non-F2 literature modules are absent, and sync and submit work."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _builder():
    spec = importlib.util.spec_from_file_location("iter2_make_clone", ROOT / "scripts/coordinator/iter2_make_clone.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    mc = _builder()
    tmp = tmp_path_factory.mktemp("league")
    repo = tmp / "base.git"
    subprocess.run(["git", "init", "-q", "--bare", str(repo)], check=True)
    commit = mc.make_base(repo=repo)
    league = tmp / "iter2_league"
    hc = tmp / "harness.json"
    clone = mc.make_clone("T1", "I", "simplicity", dest=tmp / "T1", repo=repo, league_root=league, harness_config=hc)
    return mc, clone, league, hc, commit, repo


def test_clone_has_no_forbidden_path_or_string_and_no_history(built):
    mc, clone, *_ = built
    assert mc.verify(clone) == []
    assert subprocess.run(["git", "remote"], cwd=clone, capture_output=True, text=True, check=True).stdout == ""
    assert subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=clone, capture_output=True, text=True,
                          check=True).stdout.strip() == "2"          # the orphan base + the launch commit
    rels = {p.relative_to(clone).as_posix() for p in clone.rglob("*") if ".git" not in p.relative_to(clone).parts}
    for bad in ("heldout", "freeze", "final", "final2", "selection", "report", "app", "research", ".sealed",
                "workspace", "scripts"):
        assert not any(r == bad or r.startswith(bad + "/") for r in rels), bad
    assert "src/negotiation/pools.py" not in rels and "src/negotiation/final.py" not in rels
    assert (clone / "docs/RULES_E2.md").exists() and (clone / "docs/BRIEF.md").exists()


def test_no_file_in_clone_contains_forbidden_strings(built):
    """Coordinator's rule: no file copied into a clone contains w1_, w2_, w3_, w4_, probe_e or the name of any
    non-F2 literature module (any case; _, - or space between words)."""
    mc, clone, *_ = built
    rx = mc.forbidden_string_regex()
    for s in ("w1_", "w2_", "w3_", "w4_", "probe_e", "Zeuthen", "optimal stopping", "Win-stay lose-shift",
              "gjerstad_dickhaut"):
        assert rx.search(s), s                                   # the check catches each form
    files = [p for p in clone.rglob("*") if p.is_file() and ".git" not in p.relative_to(clone).parts]
    assert len(files) > 60
    assert mc.content_hits(files, rx, clone) == []
    planted = clone / "strategies" / "planted.py"                # negative control
    planted.write_text("x = 'w3_g4a'\n")
    try:
        assert any("w3_" in p for p in mc.check_tree(clone))
    finally:
        planted.unlink()


def test_non_f2_literature_modules_absent(built):
    mc, clone, *_ = built
    non_f2 = mc.non_f2_literature_modules()
    pub = json.loads((ROOT / "iter2/pools/L_split_public.json").read_text())["F2"]
    assert {"zeuthen", "optimal_stopping", "gjerstad_dickhaut", "win_stay_lose_shift"} <= set(non_f2)
    assert not set(non_f2) & {f.replace("-", "_") for f in pub}
    lit = clone / "src/negotiation/literature"
    present = {p.stem for p in lit.glob("*.py")}
    assert not present & set(non_f2)
    assert {"aspiration_adaptation", "gahboninho", "nash_seeker", "ponpoko", "schelling_focal"} <= present


def test_f2_members_load_and_play_inside_the_clone(built):
    _, clone, *_ = built
    code = (
        "import warnings, json; warnings.simplefilter('ignore')\n"
        "import negotiation\n"
        "from negotiation import pools2, harness\n"
        "from negotiation.e2 import E2\n"
        "from negotiation.engine import play_matches\n"
        "pool = pools2.load_pool('F2')\n"
        "by = {}\n"
        "for st, cl, nm, sp in pool: by.setdefault(st, set()).add(cl)\n"
        "a = [m for m in pool if m[0] == 'A'][0][3]; h = [m for m in pool if m[0] == 'H'][0][3]\n"
        "r = play_matches(a.build(), h.build(), E2, 200, 1)\n"
        "w = pools2.member_weights(pool)\n"
        "print(json.dumps({'pkg': negotiation.__file__, 'n': {k: sum(m[0] == k for m in pool) for k in by},\n"
        "  'clusters': {k: len(v) for k, v in by.items()}, 'deal': float(r.deal.mean()), 'wsum': sum(w.values()),\n"
        "  'h_pool': len(harness.resolve_pool('F2_H')), 'e2': harness.named_config('E2').name}))\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.update(PYTHONPATH=str(clone / "src"), PYTHONHASHSEED="0")
    out = subprocess.run([sys.executable, "-c", code], cwd=clone, env=env, capture_output=True, text=True, check=True)
    res = json.loads(out.stdout.strip().splitlines()[-1])
    assert res["pkg"].startswith(str(clone))
    assert res["n"]["H"] == 24 and res["clusters"]["H"] == 12
    assert 36 <= res["n"]["A"] <= 40 and res["clusters"]["A"] == 10
    assert res["deal"] > 0 and abs(res["wsum"] - 1) < 1e-9 and res["h_pool"] == 24 and res["e2"] == "E2"


def test_sync_copies_own_island_code_and_public_results_only(built):
    mc, clone, league, hc, *_ = built
    close = league / "gen_00" / "close"
    for d, name, text in (("island_I/code", "T2_main1.py", "x = 1\n"), ("island_II/code", "U1_main1.py", "y = 2\n"),
                          ("public", "leaderboard.json", "{}\n")):
        (close / d).mkdir(parents=True, exist_ok=True)
        (close / d / name).write_text(text)
    out = mc.sync("T1", 0, clone=clone, league_root=league, harness_config=hc)
    assert (clone / "league/island_code/gen_00/T2_main1.py").exists()
    assert (clone / "league/results/gen_00/leaderboard.json").exists()
    assert not list(clone.rglob("U1_main1.py"))
    assert json.loads((clone / ".league/state.json").read_text())["generation"] == 1
    assert out["budget_games"] == mc.BUDGET_PER_GEN
    (close.parent.parent / "gen_01/close/public").mkdir(parents=True)
    (close.parent.parent / "gen_01/close/public/replay.txt").write_text("a w2_ name\n")
    with pytest.raises(SystemExit):
        mc.sync("T1", 1, clone=clone, league_root=league, harness_config=hc)
    assert not (clone / "league/results/gen_01").exists()


def test_submit_writes_entry_outside_the_clone(built):
    _, clone, league, *_ = built
    src = ROOT / "iter2/pools/A_dev/a01/s01_steady_closer.py"
    (clone / "strategies/mine.py").write_bytes(src.read_bytes())
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    subprocess.run(["./submit", "main1", "strategies/mine.py", "--check", "static"], cwd=clone, env=env, check=True,
                   capture_output=True, text=True)
    state = json.loads((clone / ".league/state.json").read_text())["generation"]
    edir = league / f"gen_{state:02d}" / "entries" / "T1"
    meta = json.loads((edir / "main1.json").read_text())
    assert (edir / "main1.py").read_bytes() == src.read_bytes() and meta["slot"] == "main1" and meta["island"] == "I"
