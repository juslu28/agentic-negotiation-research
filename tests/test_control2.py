"""Tests of the iteration-2 non-AI search arms (negotiation.control2) with a stub pool, stub attackers and the
proxy score, plus the checks of the 26-parameter family in E2 (validity, inert parameters, T = 10 thresholds)."""
import dataclasses
import json
import types
from pathlib import Path

import numpy as np
import pytest

from negotiation import control2 as c2
from negotiation import parametric as pm
from negotiation.baselines import boulware_spec, conceder_spec, hardliner_spec, linear_spec
from negotiation.e2 import E2, make_e2
from negotiation.engine import play_matches
from negotiation.firewall import action_log_hash
from negotiation.harness import BudgetExceeded, read_ledger
from negotiation.theory_delegates import d_spec, optimal_posted_price, pp_spec

SEEDS = {"c1": 11, "c2": 12, "nested": {"p": [5, 6]}}
GOOD = Path(__file__).parent / "fixtures" / "strategies" / "good_linear.py"


def stub_pool():
    return [("C", "boulware", boulware_spec()), ("C", "conceder", conceder_spec()),
            ("L", "hard", hardliner_spec()), ("H", "linear", linear_spec())]


def stub_fixed():
    return [d_spec(), pp_spec()]


@pytest.fixture()
def fast(monkeypatch):
    monkeypatch.setattr(c2, "behavior_hash", lambda spec, config=E2: action_log_hash(
        play_matches(spec, hardliner_spec(), config, 8, 3, record=True), "seller"))


def league_file(tmp_path, gens=(0, 1)):
    p = tmp_path / "attackers.json"
    p.write_text(json.dumps({"attackers": [{"name": f"la{g}", "path": str(GOOD), "generation": g} for g in gens]}))
    return p


def sched(*budgets):
    return [{"per_agent": {"a": b, "b": b // 2}, "max_single": b, "total": b + b // 2} for b in budgets]


# ---------------------------------------------------------------------------
# Seeds, schedule, A3 budgets
# ---------------------------------------------------------------------------
def test_seed_keys_and_schedule_formats(tmp_path):
    assert c2.seed_base(SEEDS, "c1") == 11 and c2.seed_base(SEEDS, "nested.p.1") == 6
    with pytest.raises(KeyError):
        c2.seed_base(SEEDS, "c9")
    rows = [{"generation": 0, "per_agent": {"a": 100, "b": 300}}, {"max_single": 50, "total": 1000}]
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"generations": rows}))
    s = c2.read_schedule(p)
    assert s == [{"max_single": 300, "total": 400, "close_games": 0}, {"max_single": 50, "total": 1000, "close_games": 0}]
    assert c2.lineage_budgets(s) == [300, 250]                    # max(max_single, ceil(total / 4))
    assert c2.lineage_budgets(c2.read_schedule({"schedule": [7]})) == [7]
    assert c2.lineage_budgets([{"max_single": 1, "total": 9}]) == [3]   # ceil: 4 lineages cover the total
    assert c2.lineage_budgets([{"max_single": 10, "total": 9, "close_games": 5}]) == [12]   # + ceil(close / 4)
    assert c2.read_schedule([{"max_single": 1, "total": 2, "close_games": 3}])[0]["close_games"] == 3


# ---------------------------------------------------------------------------
# The 26-parameter family in E2
# ---------------------------------------------------------------------------
def test_parametric_family_plays_validly_in_e2():
    rng = np.random.default_rng(1)
    pts = [rng.random(pm.DIM) for _ in range(40)] + [np.zeros(pm.DIM), np.ones(pm.DIM)]
    specs = [pm.parametric_spec(pm.decode(u), name="x") for u in pts]
    specs += [pm.parametric_spec(p, name=k) for k, p in pm.THEORY_PARAMS.items()]
    opps = [hardliner_spec(), linear_spec(), d_spec(), pp_spec(), conceder_spec()]
    for s in specs:
        for o in opps:
            for r, own in ((play_matches(s, o, E2, 40, 2), "seller"), (play_matches(o, s, E2, 40, 2), "buyer")):
                assert getattr(r, f"invalid_{own}") == 0 and getattr(r, f"ir_violations_{own}") == 0
                assert (r.end_turn <= E2.T).all()
                d = r.deal
                assert ((r.price[d] >= r.costs[d]) & (r.price[d] <= r.values[d])).all()


def _logs(params, opps, cfg=E2, n=60):
    s = pm.parametric_spec(params, name="x")
    return [action_log_hash(play_matches(s, o, cfg, n, 4, record=True), "seller") +
            action_log_hash(play_matches(o, s, cfg, n, 4, record=True), "buyer") for o in opps]


INERT_E2 = {"claim_kind": 3, "claim_time": 0.0, "claim_shade": 40.0, "claim_credence": 1.0, "adapt_up": 10.0,
            "adapt_down": 10.0}


def test_inert_parameters_in_e2():
    opps = [hardliner_spec(), linear_spec(), boulware_spec()]
    rng = np.random.default_rng(5)
    bases = [pm.decode(rng.random(pm.DIM)) for _ in range(6)] + [pm.THEORY_PARAMS["theory_AGD"]]
    for b in bases:
        ref = _logs(b, opps)
        for k, v in INERT_E2.items():
            assert _logs(dataclasses.replace(b, **{k: v}), opps) == ref, k


def test_e2_obstinacy_module_is_live_and_yields_to_a_stubborn_opponent():
    hard = hardliner_spec()
    base = pm.ParametricParams(psi=0.2, shade=20.0, final_margin=20.0, obst_window=4, obst_threshold=1.0)   # shaded: misses deals
    deals = {}
    for y in (0.0, 3.0, 10.0):
        p = dataclasses.replace(base, obst_hazard=y)
        s = pm.parametric_spec(p, name="x")
        rs, rb = play_matches(s, hard, E2, 400, 8), play_matches(hard, s, E2, 400, 8)
        assert rs.invalid_seller == rs.ir_violations_seller == rb.invalid_buyer == rb.ir_violations_buyer == 0
        deals[y] = (rs.deal.mean(), rb.deal.mean())
    assert deals[10.0][0] > deals[0.0][0] and deals[10.0][1] > deals[0.0][1]
    assert _logs(dataclasses.replace(base, obst_hazard=3.0), [hard]) != _logs(base, [hard])


E0_S1_GOLDEN = "798569a0c5b0166452a923b5f65d8ca4df8b3e2d3ebfeda71763c0dbde6fc633"


def test_obstinacy_change_leaves_e0_and_s1_byte_identical():
    """Pinned with the pre-change parametric.py (both loaded side by side): the E2 path never fires in
    iteration 1's E0 or its q = 0 sensitivity environment S1 (independent values)."""
    import hashlib
    from negotiation import discovery_config as dc
    cfgs = [dc.e0_config(), dc.sensitivity_configs()["S1"]]
    opps = [hardliner_spec(), linear_spec(), boulware_spec(), d_spec()]
    rng = np.random.default_rng(2026)
    pts = [rng.random(26) for _ in range(12)]
    h = hashlib.sha256()
    for u in pts:
        u[25] = 0.3 + 0.7 * u[25]
        s = pm.parametric_spec(pm.decode(u), name="x")
        for cfg in cfgs:
            for o in opps:
                h.update((action_log_hash(play_matches(s, o, cfg, 50, 7, record=True), "seller")
                          + action_log_hash(play_matches(o, s, cfg, 50, 7, record=True), "buyer")).encode())
    assert h.hexdigest() == E0_S1_GOLDEN


def test_time_thresholds_are_steps_at_k_over_9():
    opps = [linear_spec(), boulware_spec()]
    tioli = dict(end_mode=1, opening=0.0)
    # seller: (8/9, 1] never commits; the seller's last own offer is at clock 8/9
    assert _logs(pm.ParametricParams(**tioli, tioli_time=0.9), opps) == \
        _logs(pm.ParametricParams(**tioli, tioli_time=1.0), opps)
    assert _logs(pm.ParametricParams(**tioli, tioli_time=0.85), opps) != \
        _logs(pm.ParametricParams(**tioli, tioli_time=0.9), opps)
    # within a class (4/9, 5/9] -> identical play
    assert _logs(pm.ParametricParams(**tioli, tioli_time=0.45), opps) == \
        _logs(pm.ParametricParams(**tioli, tioli_time=0.55), opps)
    walk = dict(walk_gap=0.0, opening=0.0, psi=0.05)
    assert _logs(pm.ParametricParams(**walk, walk_time=0.23), opps) == \
        _logs(pm.ParametricParams(**walk, walk_time=0.32), opps)


def test_posted_price_is_optimal_under_the_ordered_prior():
    g = E2.cost_grid
    prices = np.arange(0, 101)
    for c in g[:-1]:
        above = g[g > c]
        obj = [(p - c) * (above >= p).mean() if p >= c else -1 for p in prices]
        assert optimal_posted_price("seller", np.array([c]), E2)[0] == prices[int(np.argmax(obj))]
    for v in g[1:]:
        below = g[g < v]
        obj = [(v - p) * (below <= p).mean() if p <= v else -1 for p in prices]
        best = np.flatnonzero(np.isclose(obj, max(obj)))[-1]
        assert optimal_posted_price("buyer", np.array([v]), E2)[0] == prices[best]


# ---------------------------------------------------------------------------
# Ledger and budget accounting
# ---------------------------------------------------------------------------
def test_s2_harness_cost_repeats_and_refusals(tmp_path):
    pool, att = stub_pool(), stub_fixed()
    cost = c2.s2_cost(4, 2, 30)
    h = c2.S2Harness("t", tmp_path / "l.jsonl", 2 * cost, pool, att, E2, 30, 9, family=c2.parametric_family(),
                     score_fn=c2.proxy_selection_score)
    assert h.cost == cost == 2 * 30 * 6
    u = np.full(pm.DIM, 0.4)
    r1 = h.evaluate_s2(u)
    r2 = h.evaluate_s2(u)
    assert not r1.cached and r2.cached and r2.games_charged == 0 and r1.results == r2.results
    assert r1.results["S2"] == pytest.approx(0.5 * (r1.results["U"] + r1.results["S_adv"]))
    h.evaluate_s2(np.full(pm.DIM, 0.6))
    with pytest.raises(BudgetExceeded):
        h.evaluate_s2(np.full(pm.DIM, 0.7))
    assert sum(e["games_charged"] for e in read_ledger(tmp_path / "l.jsonl")[0]) == 2 * cost

    def wrong(*a):
        return {**c2.proxy_selection_score(*a), "games": 1}
    h2 = c2.S2Harness("t", tmp_path / "m.jsonl", 10 * cost, pool, att, E2, 30, 9, family=c2.parametric_family(),
                      score_fn=wrong)
    with pytest.raises(RuntimeError, match="budget accounting"):
        h2.evaluate_s2(u)
    assert not (tmp_path / "m.jsonl").exists() or not read_ledger(tmp_path / "m.jsonl")[0]


# ---------------------------------------------------------------------------
# The control: tiny end-to-end run (200k games), determinism, resume, guards
# ---------------------------------------------------------------------------
def test_control_tiny_end_to_end_200k(tmp_path, fast):
    lf = league_file(tmp_path)
    # A3: budget per lineage = max(25,000, ceil(30,000 / 4)) = 25,000; 4 lineages x 2 generations = 200k games
    sc = sched(25_000, 25_000)
    kw = dict(root=tmp_path / "a", pool=stub_pool(), fixed=stub_fixed(), league_file=lf, seeds=SEEDS,
              score_fn=c2.proxy_selection_score, n=50)
    out = c2.run(["c1"], 1, sc, processes=1, **kw)
    assert [s["generation"] for s in out] == [0, 1]
    assert [len(s["attackers"]["league"]) for s in out] == [0, 1]       # as of league close g - 1
    total = 0
    for g, s in enumerate(out):
        cost = c2.s2_cost(4, 2 + g, 50)
        assert s["cost_per_eval"] == cost
        for lid in c2.LINEAGES:
            rec = json.loads((tmp_path / "a" / "matched" / "c1" / f"gen_{g:02d}" / f"{lid}.json").read_text())
            assert rec["n_evals"] == 25_000 // cost == len(rec["evaluations"])
            assert rec["games_charged"] == rec["n_evals"] * cost <= 25_000
            total += rec["games_charged"]
            if g == 1:
                prev = json.loads((tmp_path / "a" / "matched" / "c1" / "gen_00" / f"{lid}.json").read_text())
                assert [e["theta"] for e in rec["evaluations"][:len(prev["submissions"])]] == \
                    [x["theta"] for x in prev["submissions"]]
    led = sum(e["games_charged"] for lid in c2.LINEAGES
              for e in read_ledger(tmp_path / "a" / "matched" / "c1" / lid / "ledger.jsonl")[0])
    assert led == total <= 200_000
    # determinism across process counts, and crash resume served free from the ledger
    s0 = c2.run_generation("c1", 0, sc, processes=2, **{**kw, "root": tmp_path / "b"})
    assert s0["leader"] == out[0]["leader"]
    gd = tmp_path / "b" / "matched" / "c1" / "gen_00"
    (gd / "s3.json").unlink()
    (gd / "summary.json").unlink()
    again = c2.run_generation("c1", 0, sc, processes=1, **{**kw, "root": tmp_path / "b"})
    rec = json.loads((gd / "s3.json").read_text())
    assert again["leader"] == out[0]["leader"] and rec["games_charged"] == 0 and rec["cached_evals"] == rec["n_evals"]
    # guards
    with pytest.raises(ValueError):
        c2.run_generation("c1", 2, sc, processes=1, **kw)                       # beyond the schedule
    with pytest.raises(ValueError):
        c2.run_generation("c1", 2, sched(1, 2, 3), processes=1, **kw)           # schedule conflict
    with pytest.raises(RuntimeError, match="seed file differs"):
        c2.run_generation("c1", 2, sched(25_000, 25_000, 25_000), processes=1, **{**kw, "seeds": {"c1": 99}})
    lf.write_text(json.dumps({"attackers": []}))
    with pytest.raises(RuntimeError, match="removed"):
        c2.run_generation("c1", 2, sched(25_000, 25_000, 25_000), processes=1, **kw)
    assert c2.status("c1", tmp_path / "a")["completed_generations"] == [0, 1]
    cands = c2.final_generation_candidates("c1", 1, tmp_path / "a")
    assert {c["lineage"] for c in cands} == set(c2.LINEAGES)


def test_cli_run_uses_schedule_file(tmp_path, fast, monkeypatch):
    monkeypatch.setattr(c2, "load_pool", lambda pool_id="F2": stub_pool())
    monkeypatch.setattr(c2, "fixed_attackers", lambda config=E2: stub_fixed())
    monkeypatch.setattr(c2, "default_score_fn", lambda: c2.proxy_selection_score)
    (tmp_path / "seeds.json").write_text(json.dumps(SEEDS))
    (tmp_path / "schedule.json").write_text(json.dumps({"generations": sched(4_000)}))
    rc = c2.main(["run", "--seed-key", "c2", "--gen", "0", "--seeds", str(tmp_path / "seeds.json"),
                  "--root", str(tmp_path / "r"), "--schedule-file", str(tmp_path / "schedule.json"),
                  "--league-attackers", str(tmp_path / "none.json"), "--processes", "1", "--nice", "0"])
    assert rc == 0 and (tmp_path / "r" / "matched" / "c2" / "gen_00" / "summary.json").exists()
    assert json.loads((tmp_path / "r" / "matched" / "c2" / "budgets.json").read_text())["budgets"] == [4_000]


# ---------------------------------------------------------------------------
# The pocket search (stub 3-parameter family)
# ---------------------------------------------------------------------------
def _stub_pocket_module():
    def decode(u):
        u = np.clip(np.asarray(u, float), 0, 1)
        return pm.ParametricParams(opening=float(u[0]), psi=float(np.exp(np.log(0.05) + u[1] * np.log(400))),
                                   final_margin=50.0 * float(u[2]))

    def pocket_spec(p, name=None):
        return pm.parametric_spec(p, name=name)
    return types.SimpleNamespace(__name__="stub_pocket", __file__=__file__, DIM=3, decode=decode,
                                 pocket_spec=pocket_spec)


def test_pocket_search_stub_family(tmp_path):
    fam = c2.family_from_module(_stub_pocket_module(), "pocket", dim=3)
    kw = dict(pool=stub_pool(), fixed=stub_fixed(), league_file=None, seeds=SEEDS, family=fam,
              score_fn=c2.proxy_selection_score, n=40, budget_games=30 * c2.s2_cost(4, 2, 40), phases=2, reserve=4)
    a = c2.pocket_search("nested.p.0", root=tmp_path / "a", **kw)
    b = c2.pocket_search("nested.p.0", root=tmp_path / "b", **kw)
    assert a["entry"] == b["entry"] and a["finals"] == b["finals"]
    assert a["evaluations"] <= 30 and a["games_used"] <= kw["budget_games"]
    assert a["entry"]["kind"] == "pocket" and set(a["entry"]["params"]) >= {"opening", "psi", "final_margin"}
    # resume: drop the result and one phase state; the re-run is served from the ledger at no extra cost
    d = tmp_path / "b" / "pocket" / "nested.p.0"
    (d / "best.json").unlink()
    (d / "state_phase_01.json").unlink()
    c = c2.pocket_search("nested.p.0", root=tmp_path / "b", **kw)
    assert c["entry"] == a["entry"] and c["games_used"] == b["games_used"]
