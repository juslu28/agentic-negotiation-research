"""Exact theory for E2 (negotiation.theory_e2) and the E2 theory strategies (negotiation.theory_delegates_e2).

Closed forms are exact Fractions on the 4,950 equally likely ordered pairs; each is checked against engine
Monte Carlo (n = 200,000, within 3 SE) and against exact enumeration through the engine."""
from fractions import Fraction

import numpy as np
import pytest

from engine_helpers import Fuzz
from negotiation import baselines as bl
from negotiation import firewall as fw
from negotiation import theory as th
from negotiation import theory_e2 as t
from negotiation import theory_delegates_e2 as tde
from negotiation.core import EnvConfig
from negotiation.e2 import E2, expected_pie, make_e2
from negotiation.engine import play_matches
from negotiation.exact import exact_play

PIE = Fraction(101, 3)
N_MC = 200_000


def mc_agrees(seller, buyer, seller_exact, buyer_exact, seed):
    r = play_matches(seller, buyer, E2, N_MC, seed)
    s = r.summary()
    assert r.invalid_seller == r.invalid_buyer == r.ir_violations_seller == r.ir_violations_buyer == 0
    assert abs(s["seller_payoff"] - float(seller_exact)) < 3 * s["seller_payoff_se"], (s["seller_payoff"], seller_exact)
    assert abs(s["buyer_payoff"] - float(buyer_exact)) < 3 * s["buyer_payoff_se"], (s["buyer_payoff"], buyer_exact)
    ex = exact_play(seller, buyer, E2, check_determinism=False)       # exact enumeration through the engine
    assert ex.seller_payoff == pytest.approx(float(seller_exact), abs=1e-9)
    assert ex.buyer_payoff == pytest.approx(float(buyer_exact), abs=1e-9)
    return r


# ---------------------------------------------------------------------------
# Closed forms
# ---------------------------------------------------------------------------
def test_pie_first_best_and_ordered_enumeration():
    assert t.first_best()["pie"] == PIE and expected_pie(E2) == pytest.approx(101 / 3)
    from negotiation.exact import grid_pairs
    c, v, w = grid_pairs(E2)
    assert c.size == 4950 and (v > c).all() and w.sum() == pytest.approx(1.0)
    assert (w * (v - c)).sum() == pytest.approx(101 / 3)
    c0, _, w0 = grid_pairs(EnvConfig())                 # E0 enumeration unchanged
    assert c0.size == 10_000 and np.allclose(w0, 1e-4)


def test_posted_prices_and_benchmarks():
    _, _, c, v = t.ordered_pairs()
    np.testing.assert_array_equal(t.posted_price("seller", c), np.round((100 + c) / 2))
    np.testing.assert_array_equal(t.posted_price("buyer", v), np.round(v / 2))
    pp = t.posted_price_benchmarks()
    # the poster takes exactly half the pie, the responder 25.0%; 75% efficiency; symmetric roles
    assert pp["seller_posts"]["seller"] == Fraction(101, 6) == pp["buyer_posts"]["buyer"]
    assert pp["seller_posts"]["buyer"] == Fraction(1667, 198) == pp["buyer_posts"]["seller"]
    assert pp["seller_posts"]["poster_share"] == pytest.approx(50.0)
    assert pp["seller_posts"]["deal_rate"] == pytest.approx(2500 / 4950)


def test_last_offer_benchmarks():
    lo = t.last_offer_benchmarks()
    assert lo["buyer_tioli"]["buyer"] == Fraction(101, 6)            # = the buyer posting
    assert lo["m_star"] == 20
    sc = lo["seller_commit"]
    assert (sc["seller"], sc["buyer"]) == (Fraction(1778, 165), Fraction(474, 55))
    curve = t.margin_curve(E2, range(0, 41))
    assert max(o["seller"] for o in curve) == sc["seller"]


def test_stahl_and_ceiling():
    st = t.stahl_reference()
    assert (st["seller"], st["buyer"]) == (Fraction(1, 2), PIE - Fraction(1, 2))
    assert list(th.stahl_shares(10, 0.0)) == [0, 1] * 5           # the last proposer (buyer) takes all
    ce = t.mechanism_ceiling()
    assert ce["seller"] == pytest.approx(ce["buyer"]) and 50.0 < ce["seller_share"] < 51.0
    assert ce["integer_seller_share"] == pytest.approx(50.0)


def test_second_best_lp_validated_on_small_grids():
    for N in (6, 9):
        g = tuple((np.arange(N) + 0.5) * 100 / N)
        cfg = make_e2(seller_cost_grid=g, buyer_value_grid=g)
        for mode in t.PRICE_MODES:
            a = t.second_best_lp(cfg, mode)["efficiency"]
            b = t.second_best_dense(np.triu(np.ones((N, N)), 1), g, g, mode)["efficiency"]
            assert a == pytest.approx(b, abs=1e-7), (N, mode)
    g = tuple(np.arange(8) * 12.5 + 6.25)            # independent values: the M-S second best
    cfg = EnvConfig(seller_cost_grid=g, buyer_value_grid=g)
    G = np.array(g)
    assert t.second_best_dense(np.ones((8, 8)), G, G)["surplus"] == pytest.approx(th.second_best(cfg)["surplus"],
                                                                                   abs=1e-7)
    g = tuple((np.arange(20) + 0.5) * 5)
    assert t.second_best_lp(make_e2(seller_cost_grid=g, buyer_value_grid=g))["efficiency"] < 0.95


def test_ex_ante_budget_balance_allows_first_best():
    m = t.ex_ante_efficient_mechanism()
    viol = t.mechanism_ic_violation(m["Q"], m["PB"], m["PS"], m["grid"])
    assert viol["ic"] <= 1e-9 and viol["ir"] <= 1e-9


# ---------------------------------------------------------------------------
# Engine Monte Carlo agreement (n = 200,000, 3 SE)
# ---------------------------------------------------------------------------
def test_mc_posted_price():
    pp = t.posted_price_benchmarks()
    naive = bl.naive_acceptor_spec()          # accepts any profitable offer at once: the best responder
    mc_agrees(tde.pp_e2_spec(), naive, pp["seller_posts"]["seller"], pp["seller_posts"]["buyer"], 1)
    mc_agrees(naive, tde.pp_e2_spec(), pp["buyer_posts"]["seller"], pp["buyer_posts"]["buyer"], 2)


def test_mc_last_offer():
    lo = t.last_offer_benchmarks()
    truthful = tde.d_e2_spec("seller_m0", seller_hold="max", margin=0)
    mc_agrees(truthful, tde.d_e2_spec(), lo["buyer_tioli"]["seller"], lo["buyer_tioli"]["buyer"], 3)
    committed = tde.d_e2_spec("seller_m20", seller_hold="max")
    br = tde.d_e2_spec("buyer_br20", buyer_margin=20)
    mc_agrees(committed, br, lo["seller_commit"]["seller"], lo["seller_commit"]["buyer"], 4)


def test_mc_commitment_game():
    cg = t.commitment_game()
    M = cg["matrix"]
    assert M[("commit", "yield")] > M[("yield", "yield")] > M[("yield", "commit")] > M[("commit", "commit")]
    assert M[("commit", "commit")] < 0.1 and M[("yield", "yield")] == pytest.approx(50.0, abs=0.1)
    assert cg["pp_seller_vs_d_buyer_deal_rate"] == pytest.approx(1 / 4950)    # only (0.5, 99.5) trades
    commit, lin = tde.commit_e2_spec(), bl.linear_spec()
    pie = float(PIE)
    for s, b, seed in ((commit, lin, 5), (lin, commit, 6)):
        ex = exact_play(s, b, E2, check_determinism=False)
        mc_agrees(s, b, ex.seller_payoff, ex.buyer_payoff, seed)
    assert cg["roles"][("commit", "yield")]["seller_share"] == pytest.approx(50.0)
    assert 100 * exact_play(lin, commit, E2).buyer_payoff / pie == pytest.approx(
        cg["roles"][("yield", "commit")]["buyer_share"])


# ---------------------------------------------------------------------------
# Strategies: rules, validity, IR, determinism (firewall single-strategy checks)
# ---------------------------------------------------------------------------
def run(seller, buyer, c, v):
    return play_matches(seller, buyer, E2, 1, 0, record=True, seller_values=np.full((1, 1), c),
                        buyer_values=np.full((1, 1), v))


def test_d_e2_rules():
    r = run(bl.hardliner_spec(demand=(90, 0)), tde.d_e2_spec(), 10.5, 60.5)   # buyer: 0, then round(v/2) at 9
    assert (r.offers[0, 0, 1:9:2] == 0).all() and r.offers[0, 0, 9] == 30
    r = run(tde.d_e2_spec(), bl.hardliner_spec(margin=40), 30.5, 90.5)                   # seller: holds at p*(c) = 65
    assert (r.offers[0, 0, 0:10:2] == 65).all()
    for final, deal in ((50, False), (51, True)):                # accepts the final offer iff >= c + 20
        r = run(tde.d_e2_spec(), bl.hardliner_spec(demand=(0, final)), 30.5, 99.5)
        assert r.deal[0, 0] == deal and r.end_turn[0, 0] == 10
    r = run(tde.commit_e2_spec(), bl.hardliner_spec(demand=(0, 64)), 30.5, 99.5)
    assert not r.deal[0, 0]                                      # COMMIT seller: nothing below 65


def test_agd_e2_concedes_before_the_deadline():
    obstinate = bl.hardliner_spec(demand=(0, 55))                # buyer stuck at 55
    r = run(tde.agd_e2_spec(), obstinate, 30.5, 99.5)            # CSB target 46 <= 55
    assert r.deal[0, 0] and r.price[0, 0] == 55 and r.end_turn[0, 0] < 10
    r = run(tde.csb_e2_spec(), obstinate, 30.5, 99.5)
    assert r.price[0, 0] == 55
    r = run(tde.agd_e2_spec(), bl.hardliner_spec(demand=(0, 45)), 30.5, 99.5)
    assert not r.deal[0, 0]                                      # never below its target


SPECS = tde.theory_e2_specs() + [tde.commit_e2_spec(), tde.d_e2_spec("D_E2_max", seller_hold="max")]


@pytest.mark.parametrize("cfg", [E2, make_e2(T=4), make_e2(K=2)], ids=["e2", "t4", "k2"])
def test_valid_ir_fuzz(cfg):
    for s in SPECS:
        for k in range(2):
            r = play_matches(s, Fuzz(10 + k), cfg, 300, k)
            assert r.invalid_seller == 0 and r.ir_violations_seller == 0, s.name
            r = play_matches(Fuzz(20 + k), s, cfg, 300, k)
            assert r.invalid_buyer == 0 and r.ir_violations_buyer == 0, s.name


@pytest.mark.parametrize("spec", SPECS[:4], ids=lambda s: s.name)
def test_firewall_single_strategy_checks(spec):
    opps = [bl.boulware_spec(), bl.linear_spec(), bl.hardliner_spec(), bl.tit_for_tat_spec(),
            bl.naive_acceptor_spec()] + SPECS
    rep = fw.check_strategy(spec, configs=[E2, make_e2(T=4)], opponents=opps, n=64, production_sizes=(2000,),
                            production_opponents=opps[:3], production_config=E2, subprocess_check=False,
                            speed_n=10_000, speed_repeats=1, speed_opponent=bl.linear_spec())
    for name in ("opponent_value_independence", "seed_independence", "validity_ir", "determinism", "speed"):
        c = rep.check(name)
        assert c.passed and not c.skipped, c.details[:5]
    exact_play(spec, spec, E2, check_determinism=True)          # rng-free
