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
        "from negotiation import league_client\n"
        "n_att = len(league_client.attackers())\n"
        "print(json.dumps({'n_att': n_att, 'pkg': negotiation.__file__, 'n': {k: sum(m[0] == k for m in pool) for k in by},\n"
        "  'clusters': {k: len(v) for k, v in by.items()}, 'deal': float(r.deal.mean()), 'wsum': sum(w.values()),\n"
        "  'h_pool': len(harness.resolve_pool('F2_H')), 'e2': harness.named_config('E2').name}))\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.update(PYTHONPATH=str(clone / "src"), PYTHONHASHSEED="0")
    out = subprocess.run([sys.executable, "-c", code], cwd=clone, env=env, capture_output=True, text=True, check=True)
    res = json.loads(out.stdout.strip().splitlines()[-1])
    assert res["pkg"].startswith(str(clone)) and res["n_att"] == 76
    assert res["n"]["C"] == 24 and res["n"]["L"] == 24
    assert res["n"]["H"] == 24 and res["clusters"]["H"] == 12
    assert res["n"]["A"] == 40 and res["clusters"]["A"] == 10
    assert res["deal"] > 0 and abs(res["wsum"] - 1) < 1e-9 and res["h_pool"] == 24 and res["e2"] == "E2"


def test_sync_copies_the_published_island_view_and_refuses_forbidden_strings(built):
    mc, clone, league, hc, *_ = built
    pub = league / "published" / "island_I" / "gen_00"       # as negotiation.league.publish_island writes it
    for rel, text in (("leaderboard.md", "# board\n"), ("code/gen_00/T2/main1/s.py", "x = 1\n"),
                      ("black_box/black_box.json", '{"attackers": []}\n'), ("replays/r.json", "{}\n")):
        (pub / rel).parent.mkdir(parents=True, exist_ok=True)
        (pub / rel).write_text(text)
    out = mc.sync("T1", 0, clone=clone, league_root=league, harness_config=hc)
    assert (clone / "league/gen_00/code/gen_00/T2/main1/s.py").exists()
    assert (clone / "league/gen_00/black_box/black_box.json").exists()
    assert json.loads((clone / ".league/state.json").read_text())["generation"] == 1
    assert out["budget_games"] == mc.BUDGET_PER_GEN
    bad = league / "published" / "island_I" / "gen_01"
    bad.mkdir(parents=True)
    (bad / "leaderboard.md").write_text("a w2_ name\n")
    with pytest.raises(SystemExit):
        mc.sync("T1", 1, clone=clone, league_root=league, harness_config=hc)
    assert not (clone / "league/gen_01").exists()


def test_submit_registers_a_league_entry_outside_the_clone(built):
    _, clone, league, *_ = built
    sys.path.insert(0, str(ROOT / "src"))
    from negotiation import league as lg
    if not (league / "league.json").exists():
        lg.init_league(league, {"I": ["T1", "T2"], "II": ["U1"]})
    src = ROOT / "iter2/pools/A_dev/a01/s01_steady_closer.py"
    (clone / "strategies/mine.py").write_bytes(src.read_bytes())
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    for _ in range(2):                                          # a resubmission replaces the slot
        subprocess.run(["./submit", "attack1", "strategies/mine.py", "--check", "static"], cwd=clone, env=env,
                       check=True, capture_output=True, text=True)
    g = json.loads((clone / ".league/state.json").read_text())["generation"]
    ents = [e for e in lg.read_entries(league, g) if e["agent"] == "T1"]
    assert [(e["entry_id"], e["slot"], e["island"]) for e in ents] == [("attack1", "attack", "I")]
    assert Path(ents[0]["path"]).read_bytes() == src.read_bytes()


def test_client_s_adv_equals_the_close_rule(tmp_path):
    """league_client.s2's S_adv (ledgered harness) equals score2.adversarial_value (the close) exactly when
    both play the same attackers on the same engine seed."""
    sys.path.insert(0, str(ROOT / "src"))
    from negotiation import attackers as at, league_client as lc, pools2, score2
    from negotiation.e2 import E2
    from negotiation.harness import DevHarness
    cand = pools2.load_pool("F2_A")[0][3]
    atts = [at.holdout_spec(d) for d in (0, 4, 10)] + [at.commit_spec(f) for f in (0.3, 0.5, 0.7, 0.9)]
    ref = score2.adversarial_value(cand, atts, E2, n=300, seed=7)
    h = DevHarness("t", tmp_path / "l.jsonl", 10**9, pools2.pool_specs("F2_C"), E2, 300, 0)
    got = lc.s2(cand.meta["source"], h, atts=atts, n_pool=20, n_screen=300, n_top=300, top_k=len(atts),
                seed=score2.attack_seed(7))
    assert got["S_adv"] == pytest.approx(ref["S_adv"], abs=1e-9)
    assert got["cstar_roles"] == ref["cstar_roles"]
