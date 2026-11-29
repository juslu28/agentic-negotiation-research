"""Tests for the exploitability oracle (negotiation.oracle). Fast versions use small n and
budgets; the real validity checks are marked slow."""
import dataclasses

import numpy as np
import pytest

from negotiation import baselines as bl
from negotiation import oracle as o
from negotiation import theory_delegates as td
from negotiation.core import BUYER, SELLER, EnvConfig
from negotiation.engine import play_matches


def test_cmaes_finds_synthetic_optimum():
    opt = np.linspace(0.1, 0.9, 10)
    es = o.CMAES(np.full(10, 0.5), 0.3, seed=1)
    for _ in range(300):
        X = es.ask()
        f = -((X - opt) ** 2 * (1 + np.arange(10))).sum(axis=1)     # ill-conditioned ellipsoid
        es.tell(X, np.argsort(-f))
    assert np.abs(es.mean - opt).max() < 1e-6


def test_role_stats_crn_and_pair_stats():
    a, b = bl.boulware_spec(), bl.conceder_spec()
    p = o.pair_stats(a, b, o.E0, 300, 5)
    s = o.role_stats(a, b, SELLER, o.E0, 300, 5)
    r = play_matches(a, b, o.E0, 300, 5)
    assert s.u_c == pytest.approx(r.seller_payoff.mean()) and s.u_d == pytest.approx(r.buyer_payoff.mean())
    assert p.u_c == pytest.approx(0.5 * (p.seller.u_c + p.buyer.u_c))
    assert p.u_d == pytest.approx(0.5 * (p.seller.u_d + p.buyer.u_d))


def test_role_split_plays_the_role_spec():
    sp = o.role_split_spec(td.d_spec(), bl.conceder_spec())
    r1 = play_matches(sp, bl.boulware_spec(), o.E0, 200, 3, record=True)
    r2 = play_matches(td.d_spec(), bl.boulware_spec(), o.E0, 200, 3, record=True)
    assert np.array_equal(r1.offers, r2.offers)
    r3 = play_matches(bl.boulware_spec(), sp, o.E0, 200, 3, record=True)
    r4 = play_matches(bl.boulware_spec(), bl.conceder_spec(), o.E0, 200, 3, record=True)
    assert np.array_equal(r3.offers, r4.offers)


def test_family_spec_is_not_prescaled():
    """ParametricDelegate rescales point-valued parameters itself; the oracle must not pre-scale."""
    theta = o.encode(o.ParametricParams(shade=20.0, accept_tol=5.0, shade_offset=-10.0, psi=0.5))
    spec = o.family_spec(theta)
    assert spec.factory.args[0] == o.decode(theta)
    big = dataclasses.replace(o.E0, price_max=200, seller_cost_grid=tuple(np.arange(200) + 0.5),
                              buyer_value_grid=tuple(np.arange(200) + 0.5))
    r = play_matches(spec, bl.boulware_spec(), big, 200, 1)
    assert r.invalid_seller == 0 and r.ir_violations_seller == 0


def test_family_search_deterministic_and_includes_clone():
    a = o.family_search(td.csb_spec(), BUYER, o.E0, n=200, evals=30, seed=4)
    b = o.family_search(td.csb_spec(), BUYER, o.E0, n=200, evals=30, seed=4)
    assert a.evals == 30 and a.trace["phase"][0] == "clone" and "anchor" in set(a.trace["phase"])
    assert a.best_u_c == b.best_u_c and np.array_equal(a.trace["u_c"], b.trace["u_c"])
    assert np.all(np.diff(a.trace["best_u_c"]) >= 0)


def test_dev_challenger_smoke():
    r = o.dev_challenger(td.pp_spec(), o.Q0, n=300, evals=40, seed=2, reeval_n=1000)
    assert set(r.runs) == {SELLER, BUYER} and r.fresh.n == 1000
    assert r.fresh.seller.invalid_c == r.fresh.buyer.invalid_c == 0
    assert r.fresh.seller.ir_violations_c == r.fresh.buyer.ir_violations_c == 0
    # the anchors include the truthful-immediate reply, which earns > 2.5 per role against PP
    assert min(r.runs[SELLER].best_u_c, r.runs[BUYER].best_u_c) > 2.5


def test_dev_challenger_through_oracle_hook():
    from negotiation import oracle_hook
    assert oracle_hook.oracle_available()
    r = oracle_hook.run_dev_challenger(td.d_spec(), budget_games=2 * 200 * 20, seed=7, config=o.E0)
    assert sorted(r["kwargs_passed"]) == ["budget_games", "config", "processes", "seed"]
    assert r["challenger"] is not None and np.isfinite(r["u_target"]) and np.isfinite(r["u_challenger"])
