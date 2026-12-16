"""Pre-freeze selection tool (scripts/coordinator/iter2_selection.py; protocol v2 5.4).

Tiny n, TEST seeds, temporary output directories; the real league and control data are only read."""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "coordinator"))
import iter2_selection as S  # noqa: E402

from negotiation import final2 as FF  # noqa: E402
from negotiation import league  # noqa: E402
from negotiation.baselines import baseline_specs  # noqa: E402

G = 1                                   # league closes 0 and 1 and control generations 0 and 1 exist
TINY = ["--n", "10", "--top", "2", "--odev-n", "10", "--odev-budget", "2000", "--odev-reeval-n", "20",
        "--behaviour-n", "4", "--processes", "3"]
HAVE_DATA = (ROOT / "iter2" / "league" / f"gen_{G:02d}" / "close" / "results.json").exists()


def _seeds(tmp: Path) -> Path:
    p = tmp / "seeds_TEST.json"
    p.write_text(json.dumps({"selection_rescore": 1111, "selection_tiebreak": 2222, "TEST": "test values"}))
    return p


# ---------------------------------------------------------------------------
# Pure rules
# ---------------------------------------------------------------------------
def _arr(mean, n=400, seed=0, sd=1.0):
    return mean + sd * np.random.default_rng(seed).standard_normal(n)


def test_two_step_rule_uses_top5_then_s2_sel():
    names = [f"c{i}" for i in range(7)]
    s2 = {f"c{i}": 60.0 - i for i in range(7)}               # c0 best on A_final ... c6 worst
    # c6 has by far the best S2_sel but is outside the top 5: never chosen. c3 wins step 2.
    sel_v = {"c0": 40.0, "c1": 41.0, "c2": 42.0, "c3": 50.0, "c4": 39.0, "c5": 45.0, "c6": 99.0}
    sel = {k: {"S2_sel": v, "X_dev": 5.0} for k, v in sel_v.items()}
    ties = {k: (_arr(0, seed=i), _arr(0, seed=100 + i)) for i, k in enumerate(names)}
    r = S.two_step(names, s2, sel, ties, top=5)
    assert r["top"] == ["c0", "c1", "c2", "c3", "c4"]
    assert r["winner"] == "c3" and r["top_by_S2_sel"] == "c3" and not r["tie_break_used"]


def test_tie_rule_lower_x_dev_within_two_paired_se():
    names = ["a", "b", "c"]
    s2 = {"a": 50.0, "b": 49.0, "c": 48.0}
    common = _arr(0, n=2000, seed=1, sd=5.0)                 # shared noise: paired SE is small
    ties = {"a": (common + 0.0, common), "b": (common + _arr(0, n=2000, seed=2, sd=1.0), common),
            "c": (common + _arr(0, n=2000, seed=3, sd=1.0), common)}
    se_b = float((0.5 * (ties["a"][0] - ties["b"][0])).std(ddof=1) / np.sqrt(2000))
    sel = {"a": {"S2_sel": 60.0, "X_dev": 9.0},
           "b": {"S2_sel": 60.0 - 1.5 * se_b, "X_dev": 2.0},      # within 2 SE, lower X_dev: wins
           "c": {"S2_sel": 60.0 - 10 * se_b, "X_dev": 0.0}}       # far outside: not tied despite X_dev = 0
    r = S.two_step(names, s2, sel, ties, top=5)
    assert r["top_by_S2_sel"] == "a" and r["tied"] == ["a", "b"]
    assert r["tie_break_used"] and r["tie_break_changed_winner"] and r["winner"] == "b"
    row = {t["name"]: t for t in r["table"]}
    assert row["b"]["paired_se"] == pytest.approx(se_b) and not row["c"]["tied_with_top"]
    # one candidate alone: no tie break
    r1 = S.two_step(["a"], s2, sel, ties, top=5)
    assert r1["winner"] == "a" and not r1["tie_break_used"]


# ---------------------------------------------------------------------------
# Cross-check: score_s2 reproduces a league close's S2 at the close's own n and seed
# ---------------------------------------------------------------------------
TPL = Path(league.__file__).with_name("league_mock_strategy.py")


def test_score_s2_reproduces_a_close(tmp_path):
    warnings.simplefilter("ignore")
    root = tmp_path / "lg"
    league.init_league(root, {"I": ["a1"], "II": ["a2"]})
    for agent, psi in (("a1", 0.5), ("a2", 2.0)):
        league.add_entry(root, 0, agent, "main", TPL, "MockConcession", {"psi": psi, "margin": 3}, "m0")
        league.add_entry(root, 0, agent, "attack", TPL, "MockConcession", {"psi": 0.3, "hold": 4, "margin": 20}, "k0")
    by = {s.name: s for s in baseline_specs()}
    pool = [("C", "boulware", by["boulware"]), ("L", "split", by["split_difference"]), ("H", "tft", by["tft_absolute"])]
    suite = league._fallback_suite()[:3]
    kw = dict(n_pool=150, n_league=50, n_screen=100, n_top=200, n_hof=50, processes=1, odev=False, pool=pool,
              probes=[by["boulware"], by["hardliner"]], suite=suite)
    res = league.close_generation(root, 0, seed=4242, **kw)
    o = S.Opts(root=ROOT, league_root=root, control_root=tmp_path / "ctl", out=tmp_path / "out", processes=1)
    env = S.Env(o, 0, pool=pool, suite=suite, att_entries=res["attacker_entries"])
    cands = [{"name": p["name"], "class": "ai", "author": p["agent"], "entry": S._league_entry(p, root, ROOT)}
             for p in res["candidates"]]
    specs = [league.entry_spec(league._entry_from_public(root, p)) for p in res["candidates"]]
    rows, computed = S.score_s2(cands, specs, env, 4242, n_pool=150, n_screen=100, n_top=200, top_k=league.TOP_K)
    stored = {r["name"]: r for r in res["scores"]}
    assert computed == len(cands) == 2
    for r in rows:
        assert r["S2"] == stored[r["name"]]["S2"] and r["cstar"] == stored[r["name"]]["cstar"]
        assert r["own_attackers_excluded"] == stored[r["name"]]["own_attackers_excluded"] != []
    # final2's spec builder gives the same strategy as the league's loader
    s_f2 = S.build_spec(dict(cands[0], name=cands[0]["name"]), ROOT)
    rows2, _ = S.score_s2(cands[:1], [s_f2], env, 4242, n_pool=150, n_screen=100, n_top=200, top_k=league.TOP_K)
    assert rows2[0]["S2"] == stored[cands[0]["name"]]["S2"]


# ---------------------------------------------------------------------------
# End to end on the real league data (read only), tiny n
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def run(tmp_path_factory):
    if not HAVE_DATA:
        pytest.skip("league close data not present")
    warnings.simplefilter("ignore")
    tmp = tmp_path_factory.mktemp("sel")
    seeds = _seeds(tmp)
    base = ["--out", str(tmp / "out"), "--attackers-file", str(tmp / "attackers.json")] + TINY
    assert S.main(base + ["candidates", "--last-gen", str(G)]) == 0
    assert S.main(base + ["rescore", "--seeds-file", str(seeds)]) == 0
    assert S.main(base + ["select", "--seeds-file", str(seeds)]) == 0
    return {"tmp": tmp, "seeds": seeds, "base": base, "out": tmp / "out"}


def _j(p):
    return json.loads(Path(p).read_text())


def test_candidates_and_attackers_file(run):
    cd = _j(run["out"] / "candidates.json")
    cl = cd["counts"]
    assert cl["theory"] == 4 and cl["published"] == 24 and cl["tactics"] == 24
    assert cl["tactics (holdout variant)"] == 8 and cl["tactics (never-trade)"] == 1 and cl["ai"] >= 12
    assert 1 <= cl.get("control", 0) <= 5
    res = _j(ROOT / "iter2" / "league" / f"gen_{G:02d}" / "close" / "results.json")
    assert {c["name"] for c in cd["candidates"] if c["class"] == "ai"} == {p["name"] for p in res["candidates"]}
    att = _j(run["tmp"] / "attackers.json")
    assert {a["name"] for a in att} == {p["name"] for p in res["attacker_entries"]}
    assert all({"name", "entry", "author"} <= set(a) for a in att)
    # the control's loader reads the same file (generation filter included)
    from negotiation import control2
    specs, info = control2.league_attackers(run["tmp"] / "attackers.json", generation=0)
    assert {i["name"] for i in info} == {a["name"] for a in att if a["generation"] == 0}
    s = json.dumps(cd)
    assert "1111" not in s and "2222" not in s                  # seed values are never written


def test_rescore_own_agent_exclusion(run):
    rs = _j(run["out"] / "rescore.json")
    att = _j(run["tmp"] / "attackers.json")
    by_agent = {}
    for a in att:
        by_agent.setdefault(a["author"], set()).add(a["name"])
    for r in rs["rows"]:
        assert r["S2"] == pytest.approx(0.5 * r["U"] + 0.5 * r["S_adv"])
        if r["class"] == "ai":
            assert set(r["own_attackers_excluded"]) == by_agent.get(r["author"], set())
            used = set(r["cstar_roles"].values()) | set(r["top_attackers"])
            assert not used & by_agent.get(r["author"], set())
        else:
            assert r["own_attackers_excluded"] == []
    assert rs["seed_keys"] == {"rescore": "selection_rescore"} and rs["games"]["total_attributed"] > 0
    assert (run["out"] / "rescore.md").exists()


def test_select_outputs(run):
    sel = _j(run["out"] / "selection.json")
    rs = {r["name"]: r for r in _j(run["out"] / "rescore.json")["rows"]}
    for k, p in sel["pools"].items():
        if not p.get("top"):
            continue
        assert p["winner"] in p["top"] and len(p["top"]) <= 2
        assert p["top"] == sorted(p["top"], key=lambda nm: (-rs[nm]["S2"], nm))
    assert rs[sel["winners"]["A_star"]]["class"] == "ai"
    assert rs[sel["winners"]["C_star"]]["class"] in S.NON_AI
    assert sel["winners"]["A_star"] in (sel["winners"]["island_I"], sel["winners"]["island_II"])
    for rec in sel["records"].values():
        assert rec["S2_sel"] == pytest.approx(0.5 * rec["U"] + 0.5 * rec["S_adv_sel"])
        assert rec["odev"]["budget_games"] == 2000
    assert (run["out"] / "selection.md").exists()


def test_resume_does_no_new_work(run):
    base, seeds = run["base"], str(run["seeds"])
    assert S.main(base + ["rescore", "--seeds-file", seeds]) == 0
    assert S.main(base + ["select", "--seeds-file", seeds]) == 0
    assert _j(run["out"] / "rescore.json")["computed"] == 0
    sel = _j(run["out"] / "selection.json")
    assert sel["computed"] == 0 and sel["games"]["this_run"] == 0
    # another seed file is refused for the same output directory
    other = run["tmp"] / "other.json"
    other.write_text(json.dumps({"selection_rescore": 1, "selection_tiebreak": 2}))
    with pytest.raises(SystemExit):
        S.main(base + ["rescore", "--seeds-file", str(other)])


def test_ranking_set_loads_with_final2(run):
    out, tmp = run["out"], run["tmp"]
    cd = _j(out / "candidates.json")
    sel = _j(out / "selection.json")
    A = sel["winners"]["A_star"]
    entry_A = next(c["entry"] for c in cd["candidates"] if c["name"] == A)
    tiers = {c["name"]: (1 if c["class"] in ("tactics", "theory") else 3) for c in cd["candidates"]}
    tiers.update({"distilled_A": 2, "abl_H1": 3, "abl_H3": 3})
    (tmp / "tiers.json").write_text(json.dumps(tiers))
    derived = {"ablations": {"H1": {"name": "abl_H1", "entry": entry_A},          # identical to A*: dropped
                             "H3": {"name": "abl_H3", "entry": S._fac("negotiation.tactics", "pocket_spec",
                                                                      open_frac=0.8, concede_frac=0.3, margin=5)}},
               "distilled": {"name": "distilled_A", "entry": S._fac("negotiation.tactics", "pocket_spec",
                                                                    open_frac=0.9, concede_frac=0.2, margin=8)}}
    (tmp / "derived.json").write_text(json.dumps(derived))
    fd = tmp / "freeze"
    args = run["base"] + ["ranking-set", "--seeds-file", str(run["seeds"]), "--tiers", str(tmp / "tiers.json"),
                          "--derived", str(tmp / "derived.json"), "--freeze-dir", str(fd)]
    assert S.main(args) == 0
    d = _j(fd / "ranking_set.json")
    rs = FF.parse_ranking_set(d)
    side = FF._side_inputs(rs, ROOT)
    learn = FF.parse_learning(_j(side["learning"]))
    assert {m["generation"] for m in learn} == set(range(G + 1))
    assert Path(side["attackers"]) == tmp / "attackers.json"
    names = set(rs.members)
    assert {"PP_E2", "D_E2", "CSB_E2", "AGD_E2", "never_trade", "distilled_A", A} <= names
    assert "abl_H1" not in names and "H1" not in rs.ablations() and rs.ablations()["H3"] == "abl_H3"
    assert any(x["dropped"] == "abl_H1" for x in d["selection"]["deduplicated"])
    # T*: two-step among tier-1/2 candidates (non-AI, best holdout, distilled A*)
    T = rs.roles["T_star"]
    assert rs.members[T]["tier"] <= 2 and rs.members[T]["class"] != "ai"
    assert set(rs.roles["control_winners"].values()) <= names
    assert rs.roles["class_best"][rs.members[rs.C_star]["class"]] == rs.C_star
    agents = {m["author"] for m in rs.members.values() if m["class"] == "ai"}
    assert agents == {f"a{k}" for k in range(1, 7)}
    for nm, m in rs.members.items():                          # every member builds as final2 builds it
        assert m["tier"] in (1, 2, 3)
        from negotiation import final as F1
        F1.build_spec(nm, m["entry"], m.get("author") or "ranking-set", ROOT)
    # idempotent: a second run with the same result does not fail; nothing new is computed
    assert S.main(args) == 0
