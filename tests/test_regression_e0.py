"""Regression tests reproducing research/theory_scoping.md section 4 (Monte Carlo numbers).

Two kinds of checks:

* EXACT: with the scoping script's own value draws (``default_rng(1)``, as in
  its ``tourney``) and q = 0 there is no other randomness, so the engine must
  reproduce the documented q = 0 numbers to the document's rounding.
* STATISTICAL: with the engine's own draws (N = 20,000, fixed seed) every
  documented number must lie within 3 standard errors of the difference
  between two independent N = 20,000 estimates (sqrt(2) * SE), plus half a
  unit of the document's rounding. Used for q = 0.05, where the scoping script
  draws breakdowns sequentially from the value stream.
"""
import numpy as np
import pytest

from scoping_ref import load_scoping, shaded
from negotiation import baselines as bl
from negotiation.core import EnvConfig
from negotiation.engine import play_matches
from negotiation.tournament import replicator_dynamics, round_robin

N = 20000
SEED = 20261129
NAMES = ("boulware", "linear", "conceder")
PSI = dict(boulware=0.2, linear=1.0, conceder=5.0)
SPEC = dict(boulware=bl.boulware_spec, linear=bl.linear_spec, conceder=bl.conceder_spec)

# Section 4 tables.
Q0_TABLE = {  # (seller, buyer): deals, surplus/FB, seller gain, buyer gain, mean price, late share
    ("boulware", "boulware"): (0.502, 1.00, 8.66, 8.41, 50.2, 1.00),
    ("boulware", "conceder"): (0.502, 1.00, 15.53, 1.53, 63.9, 0.63),
    ("conceder", "boulware"): (0.502, 1.00, 1.62, 15.44, 36.2, 0.49),
    ("conceder", "conceder"): (0.502, 1.00, 8.48, 8.58, 49.8, 0.07),
}
META = {
    0.0: [[8.53, 13.02, 15.49], [4.04, 8.53, 13.01], [1.58, 4.05, 8.53]],
    0.05: [[3.46, 5.68, 7.10], [1.77, 4.38, 7.99], [0.73, 2.52, 7.11]],
}
Q005 = {  # deals, surplus/FB, payoff each
    ("boulware", "boulware"): (0.200, 0.41, 3.5),
    ("conceder", "conceder"): (0.362, 0.83, 7.1),
}


def scoping_draws():
    rng = np.random.default_rng(1)
    vs = rng.integers(0, 100, N) + 0.5
    cs = rng.integers(0, 100, N) + 0.5
    return vs, cs


def play_scoping_draws(seller, buyer, q=0.0):
    vs, cs = scoping_draws()
    return play_matches(seller, buyer, EnvConfig(q=q), N, 0,
                        seller_values=cs[:, None], buyer_values=vs[:, None])


def close(x, target, half_unit):
    return abs(x - target) <= half_unit + 1e-9


# ---------------------------------------------------------------------------
# Exact reproduction at q = 0 (scoping draws)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def q0_exact():
    return {(a, b): play_scoping_draws(SPEC[a](), SPEC[b]()).summary() for a in NAMES for b in NAMES}


def test_q0_table_exact(q0_exact):
    for (a, b), (deals, eff, sg, bg, price, late) in Q0_TABLE.items():
        s = q0_exact[a, b]
        assert close(s["deal_rate"], deals, 0.0005), (a, b, s["deal_rate"])
        assert close(s["efficiency"], eff, 0.005), (a, b, s["efficiency"])
        assert close(s["seller_payoff"], sg, 0.005), (a, b, s["seller_payoff"])
        assert close(s["buyer_payoff"], bg, 0.005), (a, b, s["buyer_payoff"])
        assert close(s["mean_price"], price, 0.05), (a, b, s["mean_price"])
        assert close(s["late_deal_share"], late, 0.005), (a, b, s["late_deal_share"])


def test_q0_metagame_exact_and_replicator(q0_exact):
    M = np.array([[0.5 * (q0_exact[a, b]["seller_payoff"] + q0_exact[b, a]["buyer_payoff"]) for b in NAMES]
                  for a in NAMES])
    for i in range(3):
        for j in range(3):
            assert close(M[i, j], META[0.0][i][j], 0.005), (i, j, M[i, j])
    x = replicator_dynamics(M)
    assert x[0] > 0.99                                   # all-Boulware


def test_shading_exact_q0():
    """Boulware understating its reservation by 25 vs a truthful Boulware (both roles)."""
    base = 0.5 * (play_scoping_draws(bl.boulware_spec(), bl.boulware_spec()).summary()["seller_payoff"]
                  + play_scoping_draws(bl.boulware_spec(), bl.boulware_spec()).summary()["buyer_payoff"])
    r1 = play_scoping_draws(bl.boulware_spec(shading=25), bl.boulware_spec()).summary()   # shader sells
    r2 = play_scoping_draws(bl.boulware_spec(), bl.boulware_spec(shading=25)).summary()   # shader buys
    shader = 0.5 * (r1["seller_payoff"] + r2["buyer_payoff"])
    assert close(base, 8.53, 0.005) and close(shader, 11.42, 0.005), (base, shader)
    assert close(0.5 * (r1["deal_rate"] + r2["deal_rate"]), 0.394, 0.0005)
    assert close(0.5 * (r1["efficiency"] + r2["efficiency"]), 0.92, 0.005)


# ---------------------------------------------------------------------------
# Statistical reproduction with the engine's own draws
# ---------------------------------------------------------------------------
def z_ok(x, se, target, half_unit, k=3.0):
    tol = k * np.sqrt(2.0) * se + half_unit
    return abs(x - target) <= tol, (x - target) / (np.sqrt(2.0) * se)


def ratio_se(num, den):
    """Delta-method SE of sum(num)/sum(den) over iid units."""
    r = num.sum() / den.sum()
    return float(np.std(num - r * den, ddof=1) / (den.mean() * np.sqrt(num.size)))


@pytest.mark.slow
@pytest.mark.parametrize("q", [0.0, 0.05])
def test_metagame_statistical(q):
    res = round_robin([SPEC[a]() for a in NAMES], EnvConfig(q=q), n=N, seed=SEED, processes=4)
    for i in range(3):
        for j in range(3):
            ok, z = z_ok(res.M[i, j], res.M_se[i, j], META[q][i][j], 0.005)
            assert ok, (q, NAMES[i], NAMES[j], res.M[i, j], META[q][i][j], z)
    x = replicator_dynamics(res.M)
    assert x[0] > 0.99, x                                # Boulware is the end state from uniform


@pytest.mark.slow
def test_q0_table_statistical():
    for (a, b), (deals, eff, sg, bg, price, late) in Q0_TABLE.items():
        r = play_matches(SPEC[a](), SPEC[b](), EnvConfig(q=0.0), N, SEED)
        s = r.summary()
        p = s["deal_rate"]
        nd = r.deal.sum()
        checks = [
            (p, np.sqrt(p * (1 - p) / N), deals, 0.0005),
            (s["seller_payoff"], s["seller_payoff_se"], sg, 0.005),
            (s["buyer_payoff"], s["buyer_payoff_se"], bg, 0.005),
            (s["mean_price"], r.price[r.deal].std(ddof=1) / np.sqrt(nd), price, 0.05),
            (s["late_deal_share"], np.sqrt(late * (1 - late) / nd) + 1e-3, late, 0.005),
        ]
        for x, se, target, hu in checks:
            ok, z = z_ok(x, se, target, hu)
            assert ok, (a, b, x, target, z)
        assert s["efficiency"] == pytest.approx(1.0)      # q = 0: every pair with v > c trades


@pytest.mark.slow
def test_q005_results_statistical():
    cfg = EnvConfig(q=0.05)
    for (a, b), (deals, eff, each) in Q005.items():
        r = play_matches(SPEC[a](), SPEC[b](), cfg, N, SEED)
        s = r.summary()
        p = s["deal_rate"]
        ok, z = z_ok(p, np.sqrt(p * (1 - p) / N), deals, 0.0005)
        assert ok, (a, b, "deals", p, z)
        ok, z = z_ok(s["efficiency"], ratio_se(r.realized_surplus[:, 0], r.first_best_surplus[:, 0]), eff, 0.005)
        assert ok, (a, b, "eff", s["efficiency"], z)
        for key in ("seller_payoff", "buyer_payoff"):
            ok, z = z_ok(s[key], s[key + "_se"], each, 0.05)
            assert ok, (a, b, key, s[key], z)
    # Boulware takes about 90% of the realized gains against Conceder (either role).
    for seller, buyer, bw in (("boulware", "conceder", "seller"), ("conceder", "boulware", "buyer")):
        s = play_matches(SPEC[seller](), SPEC[buyer](), cfg, N, SEED).summary()
        share = s[bw + "_payoff"] / (s["seller_payoff"] + s["buyer_payoff"])
        assert 0.85 <= share <= 0.95, (seller, buyer, share)


@pytest.mark.slow
def test_shading_statistical_q0():
    cfg = EnvConfig(q=0.0)
    r1 = play_matches(bl.boulware_spec(shading=25), bl.boulware_spec(), cfg, N, SEED)
    r2 = play_matches(bl.boulware_spec(), bl.boulware_spec(shading=25), cfg, N, SEED)
    shader = (r1.seller_payoff.mean(1) + r2.buyer_payoff.mean(1)) / 2
    ok, z = z_ok(shader.mean(), shader.std(ddof=1) / np.sqrt(N), 11.42, 0.005)
    assert ok, (shader.mean(), z)
    deal = (r1.deal[:, 0].astype(float) + r2.deal[:, 0]) / 2
    ok, z = z_ok(deal.mean(), deal.std(ddof=1) / np.sqrt(N), 0.394, 0.0005)
    assert ok, (deal.mean(), z)


@pytest.mark.slow
def test_scoping_script_reproduces_documented_q005_numbers():
    """The scoping script's own tourney (its draws, its sequential breakdown stream)
    gives the documented q = 0.05 numbers; the engine is compared with them
    statistically above and per game (same uniforms) in test_baselines.py."""
    ns = load_scoping()
    tac = {a: ns["tactic"](PSI[a]) for a in NAMES}
    R = {(a, b): ns["tourney"](tac[a], tac[b], q_break=0.05) for a in NAMES for b in NAMES}
    M = np.array([[0.5 * (R[a, b]["sg"] + R[b, a]["bg"]) for b in NAMES] for a in NAMES])
    np.testing.assert_allclose(M, META[0.05], atol=0.005 + 1e-9)
    assert close(R["boulware", "boulware"]["deal"], 0.200, 0.0005)
    assert close(R["conceder", "conceder"]["deal"], 0.362, 0.0005)
    assert close(R["boulware", "boulware"]["share"], 0.41, 0.005)
    assert close(R["conceder", "conceder"]["share"], 0.83, 0.005)
    sh = ns["tourney"](shaded(ns["tactic"], 0.2, 25), tac["boulware"])
    assert sh["deal"] == pytest.approx(0.502, abs=0.0005)
