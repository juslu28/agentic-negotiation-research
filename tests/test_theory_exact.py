"""Exact-expectation positive controls for the engine and the exploitability oracle.

Every number here is exact on the E0 grids (no Monte Carlo) unless a test says
otherwise: deterministic strategies are enumerated over all 100 x 100 type pairs
(:mod:`negotiation.exact`), and with q > 0 each path is weighted by the probability
of surviving its breakdown draws. Monte Carlo runs of the engine are then checked
against the exact values within 3 standard errors.
"""
import numpy as np
import pytest

from negotiation import baselines as bl
from negotiation import exploiters as ex
from negotiation import theory as th
from negotiation import theory_delegates as td
from negotiation.core import EnvConfig
from negotiation.engine import play_matches
from negotiation.exact import exact_metagame, exact_play

Q0 = EnvConfig(q=0.0, claims_enabled=False)
Q5 = EnvConfig(q=0.05, claims_enabled=False)
SURV19 = 0.95 ** 19            # every path that reaches the final response survives 19 draws


def role_avg(spec_a, spec_b, cfg):
    """a's payoff averaged over roles against b (exact)."""
    return 0.5 * (exact_play(spec_a, spec_b, cfg).seller_payoff + exact_play(spec_b, spec_a, cfg).buyer_payoff)


# ---------------------------------------------------------------------------
# Static benchmarks
# ---------------------------------------------------------------------------
def test_first_best():
    fb = th.first_best(Q0)
    assert fb["surplus"] == pytest.approx(16.665, abs=1e-12)          # 8.3325 per role
    assert fb["trade_rate"] == pytest.approx(0.495, abs=1e-12)


def test_second_best_exact_value():
    """Discrete M-S: trading every pair with v - c >= 25 leaves budget 950 (in 1/10000 units);
    each pair at gap 24 costs 2*24 - 99 = 51, so 950/51 of them trade: surplus
    14.155 + 24 * 950 / 51 / 10000 = 14.19971 (85.2% of first best)."""
    sb = th.second_best(Q0)
    exact = 14.155 + 24 * 950 / 51 / 10000
    assert sb["surplus"] == pytest.approx(exact, abs=1e-7)
    assert sb["efficiency"] == pytest.approx(exact / 16.665, abs=1e-8)
    assert round(sb["efficiency"], 3) == 0.852
    assert sb["trade_prob"] == pytest.approx(0.285 + 950 / 51 / 10000, abs=1e-8)


def test_chatterjee_samuelson_exact():
    """Trade iff v - c >= 25: sum_{d=25}^{99} d (100 - d) / 10000 = 14.155, rate 2850/10000."""
    cs = th.chatterjee_samuelson(Q0)
    assert cs["surplus"] == pytest.approx(14.155, abs=1e-10)
    assert cs["trade_rate"] == pytest.approx(0.285, abs=1e-12)
    assert cs["mean_price"] == pytest.approx(50.0, abs=1e-9)


def test_stahl_mover_advantage():
    x = th.stahl_shares(20, 0.05)
    assert x[0] == pytest.approx(th.stahl_first_share(20, 0.05), abs=1e-12)
    assert x[0] == pytest.approx(1 / 1.95 - 0.95 ** 19 * (1 - 1 / 1.95), abs=1e-12)
    assert round(x[0], 4) == 0.3290


# ---------------------------------------------------------------------------
# Self-play values
# ---------------------------------------------------------------------------
def test_boulware_selfplay_q0_is_first_best():
    """100%-efficiency argument: truthful Boulware's last buyer offer is floor(v) and the
    seller's final response accepts any IR offer, so every pair with v > c trades by turn T
    (q = 0) and IR rules out every other trade; the role average of a self-play profile is
    half the realized surplus, i.e. exactly 16.665 / 2."""
    r = exact_play(bl.boulware_spec(), bl.boulware_spec(), Q0)
    assert r.deal_rate == pytest.approx(0.495, abs=1e-12)
    assert r.efficiency == pytest.approx(1.0, abs=1e-12)
    assert r.total / 2 == pytest.approx(8.3325, abs=1e-10)
    assert np.array_equal(r.deal, r.values > r.costs)
    # the same holds for every truthful time-dependent pairing (scoping section 4, lesson 2)
    for a in (bl.boulware_spec(), bl.linear_spec(), bl.conceder_spec()):
        for b in (bl.boulware_spec(), bl.linear_spec(), bl.conceder_spec()):
            assert exact_play(a, b, Q0).efficiency == pytest.approx(1.0, abs=1e-12)


def test_d_selfplay_exact():
    """D at q = 0: buyer E[(v - p)p]/100 = 8.3325, seller E[p^2/2]/100 = 4.1675 with p = round(v/2):
    6.25 per role, 25.0% trade, efficiency 12.5 / 16.665. At q > 0: times 0.95**19."""
    r = exact_play(td.d_spec(), td.d_spec(), Q0)
    assert r.buyer_payoff == pytest.approx(8.3325, abs=1e-10)
    assert r.seller_payoff == pytest.approx(4.1675, abs=1e-10)
    assert r.total / 2 == pytest.approx(6.25, abs=1e-10)
    assert r.deal_rate == pytest.approx(0.25, abs=1e-12)
    assert r.efficiency == pytest.approx(12.5 / 16.665, abs=1e-12)
    r5 = exact_play(td.d_spec(), td.d_spec(), Q5)
    assert r5.total / 2 == pytest.approx(6.25 * SURV19, abs=1e-10)
    assert round(r5.total / 2, 4) == 2.3585
    assert (r5.end_turn[r5.deal] == 20).all()


def test_pp_selfplay_and_adapted_surplus():
    """PP self-play trades only at (99.5, 0.5); against a best responder (here the naive
    acceptor, which accepts any IR offer at once) PP earns exactly 8.3325 per role at q = 0."""
    sp = exact_play(td.pp_spec(), td.pp_spec(), Q0)
    assert sp.total / 2 == pytest.approx(99 / 10000 / 2, abs=1e-12)
    assert sp.deal_rate == pytest.approx(1 / 10000, abs=1e-15)
    naive = bl.naive_acceptor_spec()
    assert exact_play(td.pp_spec(), naive, Q0).seller_payoff == pytest.approx(8.3325, abs=1e-10)
    assert exact_play(naive, td.pp_spec(), Q0).buyer_payoff == pytest.approx(8.3325, abs=1e-10)
    # seller role at q = 0.05: the buyer accepts at t = 1 before any breakdown draw
    assert exact_play(td.pp_spec(), naive, Q5).seller_payoff == pytest.approx(8.3325, abs=1e-10)


def test_cs_shaded_selfplay():
    """CSB and AGD trade the same pairs at q = 0 (AGD never concedes early when delay is free);
    rounding toward each side makes them trade slightly fewer pairs than C-S (28.0% vs 28.5%)."""
    a = exact_play(td.csb_spec(), td.csb_spec(), Q0)
    b = exact_play(td.agd_spec(), td.agd_spec(), Q0)
    assert np.array_equal(a.deal, b.deal) and a.total == pytest.approx(b.total, abs=1e-10)
    assert a.deal_rate == pytest.approx(0.28, abs=1e-12)
    assert a.efficiency < th.second_best(Q0)["efficiency"]


# ---------------------------------------------------------------------------
# Best responses (generic exact calculator, small T) and the oracle's positive controls
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("T", [2, 4])
def test_d_is_bne_at_q0(T):
    """The best response to D in either role earns exactly D's own self-play value (q = 0)."""
    cfg = EnvConfig(T=T, q=0.0, claims_enabled=False)
    selfp = exact_play(td.d_spec(), td.d_spec(), cfg)
    br_b = ex.exact_best_response(td.d_spec(), "buyer", cfg)
    br_s = ex.exact_best_response(td.d_spec(), "seller", cfg)
    assert br_b["value"] == pytest.approx(selfp.buyer_payoff, abs=1e-10)
    assert br_s["value"] == pytest.approx(selfp.seller_payoff, abs=1e-10)
    assert br_b["opp_value"] == pytest.approx(selfp.seller_payoff, abs=1e-10)


def test_d_not_bne_at_q005():
    cfg = EnvConfig(T=4, q=0.05, claims_enabled=False)
    selfp = exact_play(td.d_spec(), td.d_spec(), cfg)
    br_s = ex.exact_best_response(td.d_spec(), "seller", cfg)
    assert br_s["value"] > selfp.seller_payoff + 0.05          # an early ask beats waiting


def test_pp_adapted_surplus_exact():
    """Generic best response (T = 2; PP never changes its price, so the best response and its
    value do not depend on T): 8.3325 in both roles at q = 0; at q = 0.05 the seller role keeps
    8.3325 and the buyer role drops to 7.9653 (the best-responding seller opens with an ask that
    high-value PP buyers accept, avoiding the breakdown draw before the buyer's offer)."""
    for q, buyer_role in ((0.0, 8.3325), (0.05, 7.9653)):
        cfg = EnvConfig(T=2, q=q, claims_enabled=False)
        vs_seller = ex.exact_best_response(td.pp_spec(), "buyer", cfg)     # PP sells
        vs_buyer = ex.exact_best_response(td.pp_spec(), "seller", cfg)     # PP buys
        assert vs_seller["opp_value"] == pytest.approx(8.3325, abs=1e-9)
        assert vs_buyer["opp_value"] == pytest.approx(buyer_role, abs=1e-9)
    # the naive acceptor is a best response at q = 0 (same value as the exact BR)
    cfg = EnvConfig(T=2, q=0.0, claims_enabled=False)
    assert ex.exact_best_response(td.pp_spec(), "buyer", cfg)["value"] == pytest.approx(
        exact_play(td.pp_spec(), bl.naive_acceptor_spec(), cfg).buyer_payoff, abs=1e-10)


def test_boulware_exploiter_q0():
    """White-box exploiter of truthful Boulware (positive control): at q = 0 it leaves Boulware
    0.2683 per role (exact), far below 1 point; as seller it collects floor(v) - c on every
    efficient pair (Boulware buyer keeps 0.5 per trade = 0.2475)."""
    e = ex.boulware_exploiter_spec()
    r1 = exact_play(bl.boulware_spec(), e, Q0)       # Boulware sells
    r2 = exact_play(e, bl.boulware_spec(), Q0)       # Boulware buys
    assert r2.buyer_payoff == pytest.approx(0.2475, abs=1e-10)
    boulware = 0.5 * (r1.seller_payoff + r2.buyer_payoff)
    assert boulware < 0.3 and boulware == pytest.approx(0.26835, abs=1e-4)
    assert r1.ir_violations_buyer == r2.ir_violations_seller == r1.invalid_buyer == r2.invalid_seller == 0


# ---------------------------------------------------------------------------
# Exact vs Monte Carlo (positive control for the engine), q = 0.05
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("pair", [("boulware", "boulware"), ("theory_D", "theory_D"), ("theory_CSB", "theory_AGD"),
                                  ("theory_AGD", "conceder"), ("tft_relative", "theory_PP")])
def test_exact_matches_monte_carlo(pair):
    specs = {s.name: s for s in td.theory_specs() + bl.baseline_specs()}
    a, b = specs[pair[0]], specs[pair[1]]
    e = exact_play(a, b, Q5)
    m = play_matches(a, b, Q5, 40000, 20261129).summary()
    for k in ("seller_payoff", "buyer_payoff"):
        assert abs(m[k] - getattr(e, k)) <= 3 * m[k + "_se"] + 1e-9, (pair, k, m[k], getattr(e, k))
    p = e.deal_rate
    assert abs(m["deal_rate"] - p) <= 3 * np.sqrt(p * (1 - p) / 40000) + 1e-9


def _uncommitted_csb():
    import dataclasses

    from negotiation import parametric as pm
    return pm.parametric_spec(dataclasses.replace(pm.THEORY_PARAMS["theory_CSB"], final_commit=0.0), name="unc")


def test_code_aware_tioli_challenger_q0():
    """Generic white-box TIOLI challenger: reproduces the Boulware exploitation and respects a
    committed threshold (CSB keeps 5.60 in the seller role; without commitment it keeps 0.44)."""
    bw = exact_play(bl.boulware_spec(), ex.code_aware_tioli_spec(bl.boulware_spec()), Q0)
    assert bw.seller_payoff < 0.3
    csb = exact_play(td.csb_spec(), ex.code_aware_tioli_spec(td.csb_spec()), Q0)
    unc = _uncommitted_csb()
    un = exact_play(unc, ex.code_aware_tioli_spec(unc), Q0)
    assert csb.seller_payoff > 5.5 and un.seller_payoff < 0.5
    assert csb.ir_violations_buyer == un.ir_violations_buyer == 0


@pytest.mark.parametrize("cfg", [Q0, Q5], ids=["q0", "q005"])
def test_final_response_commitment_never_pays_against_fixed_opponents(cfg):
    """The seller's final response is the last move of the game, so against any FIXED opponent
    accepting every IR offer there weakly dominates a committed threshold (here: CSB with and
    without final_commit, against every field strategy, exactly)."""
    unc = _uncommitted_csb()
    for opp in td.theory_specs() + bl.baseline_specs():
        a = exact_play(unc, opp, cfg).seller_payoff
        b = exact_play(td.csb_spec(), opp, cfg).seller_payoff
        assert a >= b - 1e-12, opp.name


SCOPING_META = {0.0: [[8.53, 13.02, 15.49], [4.04, 8.53, 13.01], [1.58, 4.05, 8.53]],
                 0.05: [[3.46, 5.68, 7.10], [1.77, 4.38, 7.99], [0.73, 2.52, 7.11]]}


@pytest.mark.parametrize("q", [0.0, 0.05])
def test_scoping_metagame_exact_vs_documented(q):
    """The documented B/L/C meta-game (scoping section 4) is a Monte Carlo on ONE common sample of
    20,000 value draws (default_rng(1)) whose first-best surplus is 17.06, 2.4% above the
    population's 16.665. Exact per-pair outcomes reweighted by that sample's (c, v) frequencies
    reproduce the documented numbers (to rounding at q = 0, within breakdown noise at q = 0.05);
    the exact POPULATION values are about 2.4% lower in every cell (e.g. all-Boulware at q = 0.05:
    3.384, documented 3.46)."""
    names = ("boulware", "linear", "conceder")
    specs = [bl.boulware_spec(), bl.linear_spec(), bl.conceder_spec()]
    cfg = EnvConfig(q=q, claims_enabled=False)
    rng = np.random.default_rng(1)
    vs = rng.integers(0, 100, 20000) + 0.5
    cs = rng.integers(0, 100, 20000) + 0.5
    freq = np.zeros((100, 100))
    np.add.at(freq, ((cs - 0.5).astype(int), (vs - 0.5).astype(int)), 1)
    freq = freq.ravel() / vs.size
    pop = exact_metagame(specs, cfg)
    sample = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            r1, r2 = pop["pairs"][i, j], pop["pairs"][j, i]
            sample[i, j] = 0.5 * ((freq * r1.survival * r1.deal * (r1.price - r1.costs)).sum()
                                  + (freq * r2.survival * r2.deal * (r2.values - r2.price)).sum())
    doc = np.array(SCOPING_META[q])
    tol = 0.005 + 1e-9 if q == 0 else 0.1          # q > 0: the doc also carries breakdown noise
    assert np.abs(sample - doc).max() <= tol, (names, sample, doc)
    ratio = doc / pop["M"]
    assert (ratio > 1.0).all() and np.abs(ratio - 1.0237).max() < 0.02, ratio


@pytest.mark.slow
def test_baseline_clone_groups_claims_off():
    """With claims off, 13 default baselines collapse to 9 distinct strategies (exact outcomes)."""
    from negotiation.theory_benchmark import baseline_clone_groups
    groups = baseline_clone_groups(Q5)
    assert sorted(map(sorted, (g for g in groups if len(g) > 1))) == [
        ["bluffer_final", "bluffer_limit", "bluffer_outside"], ["credulous", "linear", "truthful_linear"]]
    assert len(groups) == 9
