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


# ---------------------------------------------------------------------------
# White-box menu attacker, controls, final oracle, X_200
# ---------------------------------------------------------------------------
from negotiation.exact import exact_play  # noqa: E402


def test_is_deterministic():
    assert o.is_deterministic(bl.boulware_spec(), SELLER, o.E0)
    assert o.is_deterministic(td.agd_spec(), BUYER, o.E0)
    assert not o.is_deterministic(o.jittered_boulware_spec(), SELLER, o.E0)


def test_whitebox_positive_control_boulware_q0_fast():
    """Truthful Boulware at q = 0 is cut to about 0.27 (protocol: at most 1.0)."""
    wb = o.whitebox_spec(bl.boulware_spec(), root_specs=[])
    p = o.pair_stats(wb, bl.boulware_spec(), o.Q0, 300, 11)
    assert p.u_d < 1.0 and p.u_c > p.u_d + 10.0
    assert p.seller.invalid_c == p.buyer.invalid_c == p.seller.ir_violations_c == p.buyer.ir_violations_c == 0


def test_whitebox_deterministic_given_seed():
    wb = o.whitebox_spec(td.csb_spec(), root_specs=[bl.conceder_spec()])
    a = play_matches(wb, td.csb_spec(), o.E0, 200, 5, record=True)
    b = play_matches(wb, td.csb_spec(), o.E0, 200, 5, record=True)
    assert np.array_equal(a.offers, b.offers) and np.array_equal(a.deal, b.deal)


def test_whitebox_passes_firewall_runtime_checks():
    """Valid, IR, deterministic given its stream, and independent of the opponent's private value
    (also against opponents that are not its target, with K > 1 and claims on)."""
    from negotiation import firewall as fw
    wb = o.whitebox_spec(td.csb_spec(), root_specs=[bl.linear_spec()])
    cfgs = [EnvConfig(K=1, q=0.05, claims_enabled=False, name="k1"), EnvConfig(T=6, K=2, q=0.1, name="t6k2")]
    opps = [o.StrategySpec("probe_boulware", lambda: fw.ProbeConcession(0.2)),
            o.StrategySpec("probe_randomized", fw.ProbeRandomized), td.csb_spec()]
    rep = fw.check_strategy(wb, configs=cfgs, opponents=opps, n=16, subprocess_check=False, speed_n=50)
    for name in ("opponent_value_independence", "validity_ir", "determinism"):
        assert rep.check(name).passed, rep.format()


def test_agd_named_exploit_exact_values():
    for cfg, ch, agd in ((o.E0, 5.5008, 3.1328), (o.Q0, 10.1406, 5.7119)):
        a = exact_play(td.agd_spec(), o.agd_exploit_spec(), cfg)
        b = exact_play(o.agd_exploit_spec(), td.agd_spec(), cfg)
        assert 0.5 * (a.buyer_payoff + b.seller_payoff) == pytest.approx(ch, abs=1e-4)
        assert 0.5 * (a.seller_payoff + b.buyer_payoff) == pytest.approx(agd, abs=1e-4)


def test_jittered_boulware_valid_ir_and_stochastic():
    for role in (SELLER, BUYER):
        rs = o.role_stats(o.jittered_boulware_spec(), bl.linear_spec(), role, o.E0, 500, 2)
        assert rs.invalid_c == 0 and rs.ir_violations_c == 0


def test_final_oracle_smoke_and_checks():
    res = o.final_oracle(bl.conceder_spec(), o.Q0, n=200, evals=20, runs=1, n_sel=400, n_final=400, root_specs=[])
    s = res.summary()
    assert set(s["attackers"]) == {"family_run0", "whitebox", "best"}
    assert s["attackers"]["best"]["U_c"] >= max(s["attackers"]["family_run0"]["U_c"], 0) - 1.0
    assert o.ceiling_check(res, True)["passed"]
    ms = o.ms_check(bl.conceder_spec(), res.cstar_spec, o.Q0, n=1000)
    assert ms["applies"] and ms["invadable"]


def test_x200_smoke():
    r = o.x200(td.d_spec(), n=100, K=20)
    s = r["summary"]
    assert np.isfinite(s["d_all"]) and r["history"][SELLER].shape == (100, 20)
    assert (r["history"][BUYER] >= -1).all()


# ---------------------------------------------------------------------------
# Slow: the real validity checks (spec section 7)
# ---------------------------------------------------------------------------
@pytest.mark.slow
def test_positive_control_boulware_q0():
    res = o.final_oracle(bl.boulware_spec(), o.Q0)
    assert res.attackers["best"].s_adv() <= 1.0


@pytest.mark.slow
def test_positive_control_pp_q005_and_ceiling():
    res = o.final_oracle(td.pp_spec(), o.E0)
    b = res.attackers["best"].roles
    assert abs(b[BUYER].u_d - 8.3325) <= 2 * b[BUYER].se_d        # PP sells
    assert abs(b[SELLER].u_d - 7.9653) <= 2 * b[SELLER].se_d      # PP buys
    assert o.ceiling_check(res, True)["passed"]


@pytest.mark.slow
@pytest.mark.parametrize("spec", [bl.boulware_spec(), bl.linear_spec(), bl.conceder_spec()],
                         ids=["boulware", "linear", "conceder"])
def test_myerson_satterthwaite_truthful_q0(spec):
    res = o.final_oracle(spec, o.Q0, n=2000, evals=400, runs=1, n_sel=5000, n_final=20000)
    assert o.ms_check(spec, res.cstar_spec, o.Q0, n=20000)["passed"]


def test_whitebox_seller_attacker_against_never_trade_does_not_crash():
    """Deviation 5 regression: a seller-role white-box attacker against a target that never trades
    (no root path alive at the attacker's last offer turn) used to raise KeyError('comp_kind')."""
    target = td.never_trade_spec()
    roots = [bl.boulware_spec("truthful_boulware"), bl.hardliner_spec()]
    att = o.whitebox_spec(target, root_specs=roots)
    cfg = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)
    r_s = play_matches(att, target, cfg, 64, 11)      # attacker sells
    r_b = play_matches(target, att, cfg, 64, 11)      # attacker buys
    assert float(np.abs(r_s.seller_payoff).max()) == 0.0
    assert float(np.abs(r_b.buyer_payoff).max()) == 0.0
