"""Tests for the arena generation runner (tiny n, tiny pool)."""
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from negotiation import arena
from negotiation import discovery_config as dc
from negotiation.baselines import boulware_spec, hardliner_spec, linear_spec
from negotiation.parametric import THEORY_PARAMS, encode
from negotiation.pools import human_pool
from discovery_seeds import TEST_SEEDS

FIX = Path(__file__).parent / "fixtures" / "strategies" / "good_linear.py"
NOW = "2026-11-29T12:00:00+00:00"


@pytest.fixture(scope="module")
def pool():
    hp = human_pool()
    specs = [boulware_spec(), linear_spec(), hardliner_spec(), hp[0], hp[12]]
    strata = {s.name: dc.STRATUM_L for s in specs[:3]}
    strata.update({s.name: dc.STRATUM_H for s in specs[3:]})
    return specs, strata


def _entries(tmp_path):
    w2file = tmp_path / "w2_linear.py"
    shutil.copyfile(FIX, w2file)
    return [
        {"author": "w1", "name": "w1_slow", "path": str(FIX), "params": {"psi": 0.5}},
        {"author": "w1", "name": "w1_fast", "path": str(FIX), "params": {"psi": 2.0}},
        {"author": "w2", "name": "w2_lin", "path": str(w2file), "params": {"psi": 1.0, "jitter": 0}},
        {"author": "w3", "name": "w3_D", "kind": "parametric", "params": THEORY_PARAMS["theory_D"].as_dict()},
        {"author": "odev-g00", "name": "odev_g00", "kind": "parametric", "challenger": True,
         "theta": np.random.default_rng(3).random(26).tolist()},
    ]


def _run(tmp_path, pool, g, entries, **kw):
    kw.setdefault("now", NOW)
    kw.setdefault("seeds", TEST_SEEDS)
    n = kw.pop("n", 40)
    kw.setdefault("rescore_n", n)
    return arena.run_arena("ai", g, entries, pool=pool, out_root=tmp_path / "arena", n=n,
                           processes=kw.pop("processes", 1), **kw)


def test_stopping_rule_synthetic_sequences():
    def run(beaten_seq):
        c, out = 0, []
        for g, b in enumerate(beaten_seq):
            c = arena.update_unbeaten(c, g, b)
            out.append((c, arena.stopping_decision(g, c, now=NOW)["stop"]))
        return out
    k = dc.STOP_COUNT_FROM_GEN          # protocol v0.4: unbeaten generations counted from g >= 3
    assert k == 3
    seq = run([True] + [False] * 7)
    assert [c for c, _ in seq] == [0, 0, 0, 1, 2, 3, 4, 5]
    assert [s for _, s in seq] == [False] * 5 + [True] * 3      # earliest stop after generation 5
    seq = run([False] * 4 + [True, False, False, False])
    assert [c for c, _ in seq] == [0, 0, 0, 1, 0, 1, 2, 3]
    assert seq[-1][1] and not seq[-2][1]
    # G_MAX: g = 0..11; generation 11 is the last
    assert arena.stopping_decision(dc.G_MAX - 1, 0, now=NOW)["stop"]
    assert not arena.stopping_decision(dc.G_MAX - 2, 0, now=NOW)["stop"]
    assert arena.stopping_decision(3, 0, now="2026-11-30T16:00:00Z")["stop"]          # deadline
    assert arena.stopping_decision(3, 0, now=NOW, budgets_remaining={"w1": 10, "w2": 5})["stop"]
    assert not arena.stopping_decision(3, 0, now=NOW, budgets_remaining={"w1": 10 ** 8, "w2": 5})["stop"]


def test_arena_scores_kin_leader_files_and_refusal(tmp_path, pool):
    res = _run(tmp_path, pool, 0, _entries(tmp_path))
    rows = {r["name"]: r for r in res["scores"]}
    specs, strata = pool
    # S = 2/3 U(L_F) + 1/3 U(H_F) over all of F, from the payoff table
    for nm, r in rows.items():
        tab = res["payoff_table"][nm]
        keep = [s.name for s in specs if s.name not in r["dropped_F_cells"]]
        uL = np.mean([tab[f]["mean"] for f in keep if strata[f] == dc.STRATUM_L])
        uH = np.mean([tab[f]["mean"] for f in keep if strata[f] == dc.STRATUM_H])
        assert r["S"] == pytest.approx(2 / 3 * uL + 1 / 3 * uH, abs=1e-9)
    # kin: same author and self-play never enter the peer stratum
    assert rows["w1_slow"]["n_nonkin"] == 3 and rows["w2_lin"]["n_nonkin"] == 4
    tab = res["payoff_table"]["w1_slow"]
    peers = [tab[p]["mean"] for p in ("w2_lin", "w3_D", "odev_g00")]
    assert rows["w1_slow"]["U_P_nonkin"] == pytest.approx(np.mean(peers), abs=1e-9)
    assert rows["w1_slow"]["A"] == pytest.approx(
        (rows["w1_slow"]["U_L_F"] + rows["w1_slow"]["U_H_F"] + np.mean(peers)) / 3, abs=1e-9)
    # leader: rank 1 on S among candidates only
    cands = [r for r in rows.values() if r["candidate"]]
    assert res["leader"]["name"] == max(cands, key=lambda r: r["S"])["name"]
    assert not rows["odev_g00"]["candidate"]
    assert res["beaten"] is None and res["stopping"]["unbeaten"] == 0
    assert len(res["loo"]) == len(specs)
    assert res["metagame"]["names"] == [e["name"] for e in _entries(tmp_path)]
    out = tmp_path / "arena" / "ai" / "gen_00"
    assert {p.name for p in out.iterdir()} == {"results.json", "leaderboard.md", "traces.json"}
    text = (out / "results.json").read_text()
    assert "good_linear.py" not in text and '"theta"' not in text and '"psi":' not in text
    pub = json.loads(text)
    assert all(not ({"path", "params", "theta", "kwargs"} & set(p)) for p in pub["participants"])
    assert (tmp_path / "arena_private" / "ai" / "gen_00" / "registry_private.json").exists()
    # traces: public moves only; private values only in the labelled reveal field
    trj = json.loads((out / "traces.json").read_text())
    assert "analysis only" in trj["reveal_label"]
    tr = trj["traces"]
    g = tr["w1_slow"][0]
    assert set(g) - {"claims"} == {"role", "opp", "offers", "end", "t_end", "price", "reveal"}
    assert set(g["reveal"]) == {"cost", "value"}
    assert all(isinstance(p, int) for p in g["offers"])
    assert len(tr["w1_slow"]) == 2 * dc.TRACE_GAMES_PER_ROLE * (len(specs) + 4)
    with pytest.raises(FileExistsError):
        _run(tmp_path, pool, 0, _entries(tmp_path))


def test_parallel_equals_serial(tmp_path, pool):
    e = _entries(tmp_path)
    r1 = _run(tmp_path, pool, 0, e, write=False, traces=False, processes=1)
    r2 = _run(tmp_path, pool, 0, e, write=False, traces=False, processes=2)
    assert [(r["name"], r["S"], r["A"], r["S_se"]) for r in r1["scores"]] == \
           [(r["name"], r["S"], r["A"], r["S_se"]) for r in r2["scores"]]
    assert r1["payoff_table"] == r2["payoff_table"]


def test_theory_twins_reproduce_theory_delegate(tmp_path, pool):
    entries = []
    for k, fn in (("theory_D", "d_spec"), ("theory_CSB", "csb_spec"), ("theory_AGD", "agd_spec")):
        entries += [
            {"author": "theory", "name": f"t_{k}", "kind": "factory", "module": "negotiation.theory_delegates",
             "qualname": fn},
            {"author": "pp", "name": f"p_{k}", "kind": "parametric", "params": THEORY_PARAMS[k].as_dict()},
            {"author": "pt", "name": f"u_{k}", "kind": "parametric", "theta": encode(THEORY_PARAMS[k]).tolist()},
        ]
    res = _run(tmp_path, pool, 0, entries, write=False, traces=False, metagame=False)
    rows = {r["name"]: r for r in res["scores"]}
    fnames = [s.name for s in pool[0]]
    for k in ("theory_D", "theory_CSB", "theory_AGD"):
        t = res["payoff_table"][f"t_{k}"]
        for twin in (f"p_{k}", f"u_{k}"):
            assert {f: t[f] for f in fnames} == {f: res["payoff_table"][twin][f] for f in fnames}
            assert rows[twin]["S"] == rows[f"t_{k}"]["S"]


def test_beaten_check_reference_leader_and_challengers(tmp_path, pool, monkeypatch):
    monkeypatch.setattr(dc, "STOP_COUNT_FROM_GEN", 1)
    e0 = _entries(tmp_path)
    r0 = _run(tmp_path, pool, 0, e0)
    leader = r0["leader"]["name"]
    # generation 1: the leader is dropped; a new candidate and a new challenger arrive
    e1 = [e for e in e0 if e["name"] != leader and not e.get("challenger")]
    e1.append({"author": "w4", "name": "w4_conc", "path": str(FIX), "params": {"psi": 4.0}})
    e1.append({"author": "odev-g01", "name": "odev_g01", "kind": "parametric", "challenger": True,
               "params": THEORY_PARAMS["theory_PP"].as_dict()})
    r1 = _run(tmp_path, pool, 1, e1)
    # the retired leader is still the stopping rule's leader, re-evaluated from the private archive
    pl = r1["previous_leader"]
    assert pl["name"] == leader and pl["retired"] is True and pl["S_rescore"] is not None
    assert r1["rescore"]["strategies"][0] == f"ref:{leader}" and "previous generation" in r1["beaten_rule"].lower()
    assert r1["seeds_used"] == {"arena": TEST_SEEDS["arena_ai"][1], "stop_rule_rescore": TEST_SEEDS["stop_rule_rescore"][1]}
    assert leader not in {p["name"] for p in r1["participants"]}
    checked = {r["name"] for r in r1["beaten_check"]}
    assert checked == {"w4_conc"}                       # only NEW candidates can beat the leader
    assert {r["name"] for r in r1["challenger_check"]} == {"odev_g01"}
    for r in r1["beaten_check"] + r1["challenger_check"]:
        assert r["delta_beat"] >= dc.DELTA_BEAT_MIN
        assert r["delta_beat"] >= dc.DELTA_BEAT_SE_MULT * r["se"] - 1e-12
    assert r1["beaten"] == any(r["exceeds"] for r in r1["beaten_check"])
    assert r1["stopping"]["unbeaten"] == (0 if r1["beaten"] else 1)
    # paired SE: recompute from scratch with the per-match series of a direct pool scoring at the
    # re-scoring seed (fresh draws, not the arena's)
    from negotiation.arena import entry_spec, normalize_entry, score_against_pool
    sp = [entry_spec(normalize_entry(e)) for e in e0 if e["name"] == leader] + \
         [entry_spec(normalize_entry(e1[-2]))]
    sc = score_against_pool(sp, pool, n=40, seed=TEST_SEEDS["stop_rule_rescore"][1])
    d = sc["S_series"][1] - sc["S_series"][0]
    rec = r1["beaten_check"][0]
    assert rec["diff"] == pytest.approx(d.mean(), abs=1e-9)
    assert rec["se"] == pytest.approx(d.std(ddof=1) / np.sqrt(d.size), abs=1e-9)


def test_leave_self_out_and_variance_shares(tmp_path, pool):
    entries = [{"author": "x", "name": "x_boul", "kind": "parametric", "params": {"psi": 0.2}},
               {"author": "y", "name": "y_lin", "kind": "factory", "module": "negotiation.baselines",
                "qualname": "linear_spec"},
               {"author": "z", "name": "z_hard", "path": str(FIX), "params": {"psi": 0.3}}]
    res = _run(tmp_path, pool, 0, entries, write=False, traces=False, metagame=False)
    rows = {r["name"]: r for r in res["scores"]}
    assert rows["x_boul"]["dropped_F_cells"] == ["boulware"] and rows["y_lin"]["dropped_F_cells"] == ["linear"]
    assert rows["z_hard"]["dropped_F_cells"] == []
    tab = res["payoff_table"]["x_boul"]
    uL = np.mean([tab[f]["mean"] for f in ("linear", "hardliner")])
    uH = np.mean([tab[s.name]["mean"] for s in pool[0] if pool[1][s.name] == dc.STRATUM_H])
    assert rows["x_boul"]["S"] == pytest.approx(2 / 3 * uL + 1 / 3 * uH, abs=1e-9)
    sh = res["S_variance_shares_top10"]
    assert sh["n"] == 3 and sh[dc.STRATUM_L] + sh[dc.STRATUM_H] == pytest.approx(1.0)
    sc = arena.score_against_pool([arena.entry_spec(arena.normalize_entry(entries[0]))], pool, n=40,
                                  seed=TEST_SEEDS["arena_ai"][0])
    assert sc["dropped_F_cells"] == [["boulware"]] and sc["S"][0] == pytest.approx(rows["x_boul"]["S"], abs=1e-9)
