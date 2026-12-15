"""Tests of iteration 2's scoring (score2), fixed attacker suite (attackers) and final oracle (oracle_lite).
Fast versions with small budgets; the full positive controls are scripts/iter2/validate_oracle_lite.py
(results in iter2/validation/oracle_lite_validation.md)."""
import json
import time

import numpy as np
import pytest

from negotiation import baselines as bl
from negotiation import oracle as o
from negotiation import theory_delegates as td
from negotiation.attackers import (ADIM, ATTACKER_FAMILY, HOLDOUT_DELTAS, commit_spec, fixed_suite, holdout_spec,
                                   mimic_holdout_spec, yielder_spec)
from negotiation.core import BUYER, SELLER
from negotiation.e2 import E2, expected_pie, share_pct
from negotiation.engine import play_matches
from negotiation.oracle_lite import exact_final_offer_br, exact_ordered_play, oracle_lite, run_many
from negotiation.score2 import adversarial_value, pool_value, selection_score

PROBES = [bl.linear_spec(), bl.boulware_spec(), bl.hardliner_spec()]


def _valid(a, d, n=300):
    r1 = play_matches(a, d, E2, n, 3)
    r2 = play_matches(d, a, E2, n, 3)
    return (r1.invalid_seller, r1.ir_violations_seller, r2.invalid_buyer, r2.ir_violations_buyer) == (0, 0, 0, 0)


def test_suite_composition_valid_and_ir():
    suite = fixed_suite(PROBES)
    names = [s.name for s in suite]
    assert len(names) == len(set(names)) == 8 + 4 + 8 + 2 * len(PROBES) + 2
    assert {f"holdout({d})" for d in HOLDOUT_DELTAS} <= set(names)
    assert {"commit(0.3)", "commit(0.5)", "commit(0.7)", "commit(0.9)"} <= set(names)
    for a in suite:
        for d in (bl.linear_spec(), bl.conceder_spec(), yielder_spec()):
            assert _valid(a, d), a.name


def test_holdout_equals_iteration1_x200_arm():
    for i, delta in enumerate(HOLDOUT_DELTAS):
        for d in (bl.linear_spec(), bl.boulware_spec()):
            a = play_matches(holdout_spec(delta), d, E2, 300, 5, record=True)
            b = play_matches(o.ThompsonTIOLI(fixed_arm=i), d, E2, 300, 5, record=True)
            c = play_matches(d, holdout_spec(delta), E2, 300, 5, record=True)
            e = play_matches(d, o.ThompsonTIOLI(fixed_arm=i), E2, 300, 5, record=True)
            assert np.array_equal(a.offers, b.offers) and np.array_equal(a.price, b.price)
            assert np.array_equal(c.offers, e.offers) and np.array_equal(c.price, e.price)


def test_commit_prices_and_acceptance():
    r = play_matches(commit_spec(0.5), bl.hardliner_spec(margin=0), E2, 400, 2, record=True)
    c, v = r.costs[:, 0], r.values[:, 0]
    ask = np.ceil(c + 0.5 * (100 - c))
    assert np.array_equal(r.offers[:, 0, 0], ask.astype(int))
    assert np.array_equal(r.deal[:, 0], np.floor(v) >= ask)     # the margin-0 hardliner bids floor(v)
    r = play_matches(bl.hardliner_spec(margin=0), commit_spec(0.3), E2, 400, 2, record=True)
    v, bid = r.values[:, 0], r.offers[:, 0, 1]
    made = bid != -1                                                # otherwise it accepted the ask at once
    assert made.any() and np.array_equal(bid[made], np.floor(v - 0.3 * v).astype(int)[made])
    assert (np.ceil(r.costs[:, 0]) <= np.floor(v - 0.3 * v))[~made].all()


def test_mimic_plays_like_x_then_holds_out():
    x = bl.linear_spec()
    a = play_matches(mimic_holdout_spec(x, 2), bl.hardliner_spec(), E2, 200, 4, record=True)
    b = play_matches(x, bl.hardliner_spec(), E2, 200, 4, record=True)
    assert np.array_equal(a.offers[:, 0, [0, 2]], b.offers[:, 0, [0, 2]])
    alive = a.end_turn[:, 0] > 6
    assert (a.offers[alive, 0, 4] == 100).all() and (a.offers[alive, 0, 6] == 100).all()


def test_attacker_family_valid_and_keys():
    rng = np.random.default_rng(1)
    for _ in range(12):
        assert _valid(ATTACKER_FAMILY.spec(rng.random(ADIM)), bl.linear_spec(), 200)
    p = ATTACKER_FAMILY.point(mode="switch", k=0, delta=8)
    q = p.copy()
    q[:26] = rng.random(26)                          # a pure holdout ignores the member's coordinates
    assert ATTACKER_FAMILY.key(p) == ATTACKER_FAMILY.key(q)
    h = play_matches(ATTACKER_FAMILY.spec(p), bl.linear_spec(), E2, 200, 1, record=True)
    g = play_matches(holdout_spec(8), bl.linear_spec(), E2, 200, 1, record=True)
    assert np.array_equal(h.offers, g.offers)


def test_family_search_with_attacker_family_and_deadline():
    r = o.family_search(bl.linear_spec(), BUYER, E2, n=200, evals=40, seed=3, family=ATTACKER_FAMILY)
    assert r.evals == 40 and not r.stopped and r.trace["theta"].shape[1] == ADIM
    s = o.family_search(bl.linear_spec(), BUYER, E2, n=200, evals=400, seed=3, family=ATTACKER_FAMILY,
                        deadline=time.perf_counter() - 1)
    assert s.stopped and s.evals < 400


def test_ordered_prior_rows():
    g = np.arange(5) + 0.5
    w = o.ordered_prior_rows(g, np.full(5, 0.2), g, SELLER)
    assert np.allclose(w[1], [0, 0, 1 / 3, 1 / 3, 1 / 3]) and np.allclose(w[4], 0.2)
    w = o.ordered_prior_rows(g, np.full(5, 0.2), g, BUYER)
    assert np.allclose(w[2], [0.5, 0.5, 0, 0, 0])


def _pool():
    return [("C", "td", bl.linear_spec()), ("C", "td", bl.boulware_spec()), ("C", "hard", bl.hardliner_spec()),
            ("L", "pp", td.pp_spec())]


def test_pool_value_weights_crn_and_units():
    spec = bl.conceder_spec()
    pv = pool_value(spec, _pool(), E2, 400, 7)
    m = {r["name"]: r for r in pv["per_member"]}
    c_td = 0.5 * (m["linear"]["U"] + m["boulware"]["U"])
    assert pv["per_cluster"]["C/td"] == pytest.approx(c_td)
    assert pv["per_stratum"]["C"] == pytest.approx(0.5 * (c_td + m["hardliner"]["U"]))
    assert pv["U"] == pytest.approx(0.5 * (pv["per_stratum"]["C"] + pv["per_stratum"]["L"]))
    assert pv["U"] == pytest.approx(float(share_pct(pv["U_points"])))
    assert set(pv) >= {"U", "U_points", "per_stratum", "per_cluster", "per_member", "deal_rate", "efficiency",
                       "mean_round"}
    assert 1 <= pv["mean_round"] <= 5 and 0 < pv["efficiency"] <= 1
    assert pv["consistency"] == min(pv["per_stratum"].values())
    pv2 = pool_value(spec, _pool()[::-1][:2], E2, 400, 7)          # CRN: independent of pool order and size
    pp = td.pp_spec().name
    assert {r["name"]: r["U"] for r in pv2["per_member"]}[pp] == pytest.approx(m[pp]["U"])
    assert abs(pool_value(bl.linear_spec(), [("C", "x", bl.linear_spec())], E2, 4000, 1)["U"] - 50) < 2


def test_adversarial_value_tie_band_no_tie_and_exclude():
    atts = [holdout_spec(0), holdout_spec(20), commit_spec(0.9), o.clone_spec(bl.linear_spec())]
    av = adversarial_value(bl.linear_spec(), atts, E2, 1000, 3)
    rows = {r["name"]: r for r in av["per_attacker"]}
    best = max(rows.values(), key=lambda r: r["attacker"])
    assert av["cstar_no_tie"] == best["name"] and av["S_adv_no_tie"] == best["d"]
    tied = [r for r in rows.values() if r["tied"]]
    assert all(r["gap_to_best"] <= 0.5 + 1e-9 for r in tied)
    assert all(r["gap_to_best"] > 0.5 for r in rows.values() if not r["tied"])
    assert av["S_adv"] == min(r["d"] for r in tied) <= av["S_adv_no_tie"]
    assert av["cstar"] == "holdout(0)" and av["S_adv"] < 40          # it out-earns the clone (about 50/50)
    ex = adversarial_value(bl.linear_spec(), atts, E2, 1000, 3, exclude={best["name"]})
    assert best["name"] not in {r["name"] for r in ex["per_attacker"]} and ex["excluded"] == [best["name"]]
    with pytest.raises(ValueError):
        adversarial_value(bl.linear_spec(), atts[:1], E2, 100, 3, exclude={atts[0].name})


def test_selection_score():
    s = selection_score(bl.linear_spec(), _pool(), [holdout_spec(4), commit_spec(0.7)], E2, 300, 2)
    assert s["S2"] == pytest.approx(0.5 * s["U"] + 0.5 * s["S_adv"])
    assert "per_attacker" in s and "per_member" in s and "S_adv_no_tie" in s


def test_exact_final_offer_br_against_closed_forms():
    g = np.unique(E2.cost_grid)
    i, j = np.triu_indices(100, 1)
    c, v = g[i], g[j]
    d = np.minimum(np.ceil(c) + 25, 100)                            # hardliner demand: pay it iff profitable
    want = float(share_pct(np.where(v >= d, v - d, 0).mean()))
    assert exact_final_offer_br(bl.hardliner_spec(margin=25), BUYER, E2)["attacker_share"] == pytest.approx(want)
    lin = exact_final_offer_br(bl.linear_spec(), SELLER, E2)        # hold out, take floor(v) at the final response
    assert lin["d"] == pytest.approx(0.5) and lin["attacker"] == pytest.approx(expected_pie(E2) - 0.5)


def test_exact_ordered_play_matches_monte_carlo():
    ex = exact_ordered_play(bl.linear_spec(), bl.boulware_spec())
    r = play_matches(bl.linear_spec(), bl.boulware_spec(), E2, 20000, 5)
    se = r.seller_payoff.std() / np.sqrt(20000)
    assert abs(r.seller_payoff.mean() - ex["seller"]) < 4 * se and ex["pairs"] == 4950


def test_whitebox_ordered_prior_positive_control_fast():
    d = bl.linear_spec()
    wb = o.whitebox_spec(d, root_specs=[o.clone_spec(d), holdout_spec(4)], seed=3)
    for role in (SELLER, BUYER):
        ex = exact_final_offer_br(d, role, E2)
        rs = o.role_stats(wb, d, role, E2, 3000, 11)
        assert ex["attacker_share"] - float(share_pct(rs.u_c)) < 1.5 + 2 * float(share_pct(rs.se_c))
        assert rs.invalid_c == 0 and rs.ir_violations_c == 0


def test_oracle_lite_groups_and_checkpoint(tmp_path):
    kw = dict(suite=fixed_suite([bl.linear_spec()])[:10], league_attackers=[commit_spec(0.6)], runs=1, evals=20,
              n_search=200, n_screen=300, n_sel=600, n_final=800, top_screen=3)
    r = oracle_lite(td.pp_spec(), E2, **kw)
    s = json.loads(json.dumps(r.summary(), default=float))
    assert set(s["cstar"]) == {SELLER, BUYER} and np.isfinite(s["S_adv"]) and not s["cap"]["hit"]
    assert abs(s["S_adv"] - 50) < 6                    # PP's best response pays the posted price iff profitable
    for g in ("all", "common", "whitebox", "league"):
        assert s["groups"][g] is not None and s["groups"][g]["S_adv"] <= s["groups"][g]["S_adv_no_tie"] + 3
    assert s["groups"]["league"]["cstar"] == "league:commit(0.6)|league:commit(0.6)"
    assert "whitebox" not in s["groups"]["common"]["cstar"]
    path = tmp_path / "ck.jsonl"
    kw.update(whitebox=False)
    done = run_many([td.pp_spec()], path, **kw)
    assert run_many([td.pp_spec()], path, **kw) == done and len(path.read_text().splitlines()) == 2
    with pytest.raises(RuntimeError):
        run_many([td.pp_spec()], path, **dict(kw, n_final=900))


def test_oracle_lite_cap_records_hit():
    r = oracle_lite(bl.linear_spec(), E2, suite=[holdout_spec(4)], runs=1, evals=200, n_search=200, n_screen=200,
                    n_sel=300, n_final=300, whitebox=False, cap_seconds=0.5, reserve_seconds=0.5)
    assert r.cap["hit"] and r.summary()["groups"]["whitebox"] is None
