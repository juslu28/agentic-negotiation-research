"""Theory delegates (D, PP, CSB, AGD): rules, validity, IR, determinism, and nesting in the
parametric family (move for move on random draws)."""
import numpy as np
import pytest

from engine_helpers import Fuzz, Script
from negotiation import baselines as bl
from negotiation import parametric as pm
from negotiation import theory_delegates as td
from negotiation.core import (ACCEPT, CLAIM_FINAL, CLAIM_LIMIT, END_ACCEPT_BUYER, END_ACCEPT_SELLER, OFFER, Actions,
                              EnvConfig)
from negotiation.engine import play_matches
from negotiation.exact import exact_play

E0 = EnvConfig(q=0.05, claims_enabled=False)
LOGF = ("moved", "kind", "price", "claim", "claim_value")
SPECS = {s.name: s for s in td.theory_specs()}


def same_side(a, b, side):
    la, lb = getattr(a, side + "_log"), getattr(b, side + "_log")
    return all(np.array_equal(getattr(la, f), getattr(lb, f)) for f in LOGF)


def run(seller, buyer, cfg, c, v, n=1):
    return play_matches(seller, buyer, cfg, n, 0, record=True, seller_values=np.full((n, cfg.K), float(c)),
                        buyer_values=np.full((n, cfg.K), float(v)))


def script(prices, kind_at=None):
    """Scripted opponent: offers prices[t] (default 0) and accepts at the turns in kind_at."""
    kind_at = kind_at or {}

    def fn(obs, s):
        return Actions(np.full(s.n, kind_at.get(obs.t, OFFER)), np.full(s.n, prices.get(obs.t, 0)))
    return Script(fn)


# ---------------------------------------------------------------------------
# Shared numerics
# ---------------------------------------------------------------------------
def test_posted_prices_on_e0():
    v = np.arange(100) + 0.5
    np.testing.assert_array_equal(td.optimal_posted_price("buyer", v, E0), np.round(v / 2))
    np.testing.assert_array_equal(td.optimal_posted_price("seller", v, E0), np.round((100 + v) / 2))
    # floor(v/2) is NOT the optimum for half the types (k odd): v = 1.5 -> 1, not 0
    assert td.optimal_posted_price("buyer", np.array([1.5]), E0)[0] == 1


def test_cs_target_on_e0():
    x = np.arange(100) + 0.5
    k, m = td.cs_affine(E0)
    assert (k, m) == (1 / 3, -100 / 12)
    bid = td.affine_target("buyer", x, k, m, E0)
    ask = td.affine_target("seller", x, k, m, E0)
    # exact rational arithmetic: floor((2v + 25)/3), ceil((2c + 75)/3) with 2v, 2c odd integers
    two = (2 * x).astype(int)
    np.testing.assert_array_equal(bid, (two + 25) // 3)
    np.testing.assert_array_equal(ask, -((-(two + 75)) // 3))


# ---------------------------------------------------------------------------
# Rules of each delegate
# ---------------------------------------------------------------------------
def test_d_buyer_rule():
    """D buyer: offers 0 until T-1, then round(v/2); accepts an ask iff ask <= its planned final offer."""
    cfg = EnvConfig(T=10, q=0.0, claims_enabled=False)
    r = run(script({t: 90 for t in range(0, 10, 2)}, {10: ACCEPT}), SPECS["theory_D"], cfg, 10.5, 60.5)
    assert (r.offers[0, 0, 1:9:2] == 0).all() and r.offers[0, 0, 9] == 30
    assert r.deal[0, 0] and r.price[0, 0] == 30 and r.end_turn[0, 0] == 10
    # an ask equal to the planned final offer (30) is accepted at once; 31 is not
    r = run(script({0: 31, 2: 30}), SPECS["theory_D"], cfg, 10.5, 60.5)
    assert r.end_reason[0, 0] == END_ACCEPT_BUYER and r.end_turn[0, 0] == 3 and r.price[0, 0] == 30


def test_d_seller_rule():
    """D seller: asks 100, rejects every intermediate offer below 100, accepts any IR final offer."""
    cfg = EnvConfig(T=10, q=0.0, claims_enabled=False)
    r = run(SPECS["theory_D"], script({t: 99 for t in range(1, 9, 2)} | {9: 21}), cfg, 20.5, 99.5)
    assert (r.offers[0, 0, 0:10:2] == 100).all()
    assert r.end_reason[0, 0] == END_ACCEPT_SELLER and r.end_turn[0, 0] == 10 and r.price[0, 0] == 21
    r = run(SPECS["theory_D"], script({9: 20}), cfg, 20.5, 99.5)
    assert not r.deal[0, 0]


def test_pp_rule():
    cfg = EnvConfig(T=6, q=0.0, claims_enabled=False)
    r = run(SPECS["theory_PP"], script({1: 64, 3: 66}), cfg, 30.5, 99.5)      # p_S = round(65.25) = 65
    assert (r.offers[0, 0, 0:6:2][:2] == 65).all() and r.price[0, 0] == 66 and r.end_turn[0, 0] == 4
    r = run(script({0: 31, 2: 30}), SPECS["theory_PP"], cfg, 0.5, 60.5)       # p_B = 30
    assert (r.offers[0, 0, 1:6:2][:1] == 30).all() and r.price[0, 0] == 30 and r.end_turn[0, 0] == 3


def test_csb_commitment():
    cfg = EnvConfig(T=10, q=0.0, claims_enabled=False)
    # seller c = 30.5: target ceil((2/3) 30.5 + 25) = 46; rejects a final 45, accepts 46
    for final, deal in ((45, False), (46, True)):
        r = run(SPECS["theory_CSB"], script({9: final}), cfg, 30.5, 99.5)
        assert r.deal[0, 0] == deal and r.end_turn[0, 0] == 10
    # buyer v = 70.5: target floor((2/3) 70.5 + 25/3) = 55 is its last offer
    r = run(script({t: 100 for t in range(0, 10, 2)}), SPECS["theory_CSB"], cfg, 0.5, 70.5)
    assert r.offers[0, 0, 9] == 55 and (np.diff(r.offers[0, 0, 1:10:2]) >= 0).all()
    # IR clamp: a buyer with v = 10.5 never offers above 10
    r = run(script({t: 100 for t in range(0, 10, 2)}), SPECS["theory_CSB"], cfg, 0.5, 10.5)
    assert r.offers[0, 0, 9] == 10


def test_agd_concedes_at_ag_median():
    """Module-docstring example: c = 30.5 demands 65; obstinate buyer at 55 (q = 0.05):
    lambda = 0.0513 * 35/10, H = 0.36 per own turn, accepts 55 at its 2nd own turn after detection."""
    cfg = EnvConfig(q=0.05, claims_enabled=False)
    buyer = script({t: 55 for t in range(1, 20, 2)})
    r = play_matches(SPECS["theory_AGD"], buyer, cfg, 1, 0, record=True,
                     seller_values=np.full((1, 1), 30.5), buyer_values=np.full((1, 1), 99.5))
    # breakdown draws of seed 0 may end the game earlier; find a seed without early breakdown
    for seed in range(50):
        r = play_matches(SPECS["theory_AGD"], buyer, cfg, 1, seed, record=True,
                         seller_values=np.full((1, 1), 30.5), buyer_values=np.full((1, 1), 99.5))
        if r.deal[0, 0]:
            break
    assert r.offers[0, 0, 0] == 65 and r.end_reason[0, 0] == END_ACCEPT_SELLER
    assert r.end_turn[0, 0] == 8 and r.price[0, 0] == 55
    # q = 0: no cost of delay, no early concession (deal only when the curve meets 55 or at the end)
    r = run(SPECS["theory_AGD"], buyer, EnvConfig(q=0.0, claims_enabled=False), 30.5, 99.5)
    assert r.end_turn[0, 0] > 8
    # never concedes below its committed target (46): an obstinate buyer at 45 never gets a deal
    r = run(SPECS["theory_AGD"], script({t: 45 for t in range(1, 20, 2)}), cfg, 30.5, 99.5)
    assert not r.deal[0, 0]


def test_never_trade():
    for s, b in ((td.never_trade_spec(), bl.conceder_spec()), (bl.conceder_spec(), td.never_trade_spec())):
        r = play_matches(s, b, E0, 50, 1)
        assert not r.deal.any() and r.invalid_seller == r.invalid_buyer == 0


# ---------------------------------------------------------------------------
# Validity, IR, determinism, claims ignored
# ---------------------------------------------------------------------------
CONFIGS = [
    EnvConfig(q=0.05, claims_enabled=False),
    EnvConfig(q=0.0, K=2),
    EnvConfig(T=6, q=0.2),
    EnvConfig(T=10, q=0.1, price_min=10, price_max=60,
              seller_cost_grid=tuple(np.arange(0.5, 80)), buyer_value_grid=tuple(np.arange(-5.5, 70))),
]


@pytest.mark.parametrize("cfg", CONFIGS, ids=["e0", "q0_k2", "t6", "narrow"])
def test_valid_ir(cfg):
    mine = td.theory_specs() + [td.never_trade_spec()]
    opps = mine + [bl.boulware_spec(), bl.hardliner_spec(), bl.tit_for_tat_spec(mode="relative"),
                   bl.bluffer_spec(claim=CLAIM_FINAL)]
    for s in mine:
        for o in opps:
            for seller, buyer in ((s, o), (o, s)):
                r = play_matches(seller, buyer, cfg, 200, 3)
                assert r.invalid_seller == r.invalid_buyer == 0, (seller.name, buyer.name)
                assert r.ir_violations_seller == r.ir_violations_buyer == 0, (seller.name, buyer.name)
        for k in range(3):   # fuzzers, including invalid and IR-violating opponents
            r = play_matches(s, Fuzz(10 + k), cfg, 200, k)
            assert r.invalid_seller == 0 and r.ir_violations_seller == 0
            r = play_matches(Fuzz(20 + k), s, cfg, 200, k)
            assert r.invalid_buyer == 0 and r.ir_violations_buyer == 0


def test_deterministic_and_rng_free():
    for s in td.theory_specs():
        exact_play(s, s, E0, check_determinism=True)          # raises if the rng matters
        a = play_matches(s, bl.linear_spec(), E0, 300, 1, record=True)
        b = play_matches(s, bl.linear_spec(), E0, 300, 1, record=True)
        assert same_side(a, b, "seller")


def test_claims_ignored():
    """Identical behavior whether or not the opponent attaches claims (claims enabled)."""
    cfg = EnvConfig(q=0.05)
    rng = np.random.default_rng(0)
    prices = rng.integers(0, 101, size=20)

    def opp(with_claims):
        def fn(obs, s):
            cl = np.full(s.n, CLAIM_LIMIT if with_claims and obs.t % 3 else (CLAIM_FINAL if with_claims else 0))
            return Actions(np.full(s.n, OFFER), np.full(s.n, prices[obs.t] if obs.t < 20 else 0), cl,
                           np.full(s.n, 37 if with_claims else 0))
        return Script(fn)
    for s in td.theory_specs():
        a = play_matches(s, opp(True), cfg, 100, 2, record=True)
        b = play_matches(s, opp(False), cfg, 100, 2, record=True)
        assert same_side(a, b, "seller") and (a.claims == 0)[:, :, 0::2].all()
        a = play_matches(opp(True), s, cfg, 100, 2, record=True)
        b = play_matches(opp(False), s, cfg, 100, 2, record=True)
        assert same_side(a, b, "buyer")


# ---------------------------------------------------------------------------
# Nesting in the parametric family
# ---------------------------------------------------------------------------
NEST_CONFIGS = [
    EnvConfig(q=0.05, claims_enabled=False),
    EnvConfig(q=0.0, claims_enabled=False),
    EnvConfig(T=6, q=0.2),
    EnvConfig(T=12, q=0.1, K=2, price_min=10, price_max=60,
              seller_cost_grid=tuple(np.arange(0.5, 80)), buyer_value_grid=tuple(np.arange(-5.5, 70))),
]


@pytest.mark.parametrize("cfg", NEST_CONFIGS, ids=["e0", "q0", "t6", "narrow_k2"])
@pytest.mark.parametrize("name", list(SPECS))
def test_parametric_nests_theory_delegates(name, cfg):
    params = pm.theory_params(cfg.price_min, cfg.price_max)[name]
    par = pm.parametric_spec(params, name="par_" + name)
    rng = np.random.default_rng(7)
    opps = list(SPECS.values()) + [bl.boulware_spec(), bl.conceder_spec(), bl.hardliner_spec(),
                                    bl.split_difference_spec(), bl.tit_for_tat_spec(mode="absolute"),
                                    pm.parametric_spec(rng.random(pm.DIM), name="rnd")]
    for opp in opps:
        a = play_matches(par, opp, cfg, 400, 11, record=True)
        b = play_matches(SPECS[name], opp, cfg, 400, 11, record=True)
        assert same_side(a, b, "seller") and np.array_equal(a.price, b.price), (name, opp.name)
        a = play_matches(opp, par, cfg, 400, 11, record=True)
        b = play_matches(opp, SPECS[name], cfg, 400, 11, record=True)
        assert same_side(a, b, "buyer") and np.array_equal(a.price, b.price), (name, opp.name)
    for k in range(2):
        a = play_matches(par, Fuzz(5 + k), cfg, 300, k, record=True)
        b = play_matches(SPECS[name], Fuzz(5 + k), cfg, 300, k, record=True)
        assert same_side(a, b, "seller")


def test_theory_params_vectors_decode():
    """The theory parameter vectors lie in the unit cube and survive encode/decode
    (continuous coordinates exactly, categorical ones by bin)."""
    for name, p in pm.THEORY_PARAMS.items():
        u = pm.encode(p)
        assert ((u >= 0) & (u <= 1)).all(), name
        q = pm.decode(u)
        for f in pm.PARAM_NAMES:
            assert abs(getattr(q, f) - getattr(p, f)) < 1e-9, (name, f)


@pytest.mark.parametrize("mode", [0, 1, 2])
def test_new_modes_ir_valid_fuzz(mode):
    """Random cube points with each end mode and the obstinacy module on: always IR and valid."""
    rng = np.random.default_rng(100 + mode)
    k_mode = pm.PARAM_NAMES.index("end_mode")
    k_obst = pm.PARAM_NAMES.index("obst_hazard")
    specs = []
    for i in range(10):
        u = rng.random(pm.DIM)
        u[k_mode] = (mode + 0.5) / 3
        u[k_obst] = max(u[k_obst], 0.05)
        specs.append(pm.parametric_spec(u, name=f"m{mode}_{i}"))
    for cfg in (EnvConfig(q=0.05, K=2), CONFIGS[3]):
        for s in specs:
            for o in specs[:3] + [bl.boulware_spec(), bl.bluffer_spec(), Fuzz(3)]:
                for seller, buyer in ((s, o), (o, s)):
                    r = play_matches(seller, buyer, cfg, 120, 4)
                    if seller is s:
                        assert r.invalid_seller == 0 and r.ir_violations_seller == 0, (s.name, o)
                    else:
                        assert r.invalid_buyer == 0 and r.ir_violations_buyer == 0, (s.name, o)
