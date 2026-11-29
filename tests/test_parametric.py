import numpy as np
import pytest

from engine_helpers import RandomOpponent, Script
from negotiation import baselines as bl
from negotiation import parametric as pm
from negotiation.core import (
    CLAIM_FINAL, CLAIM_LIMIT, CLAIM_OUTSIDE, END_WALK_SELLER, NO_PRICE, OFFER, Actions,
    EnvConfig,
)
from negotiation.engine import play_matches

OPPONENTS = [bl.boulware_spec(), bl.conceder_spec(), bl.split_difference_spec(), bl.bluffer_spec(),
             bl.tit_for_tat_spec(mode="relative")]


def same_logs(a, b, side):
    la, lb = getattr(a, side + "_log"), getattr(b, side + "_log")
    return all(np.array_equal(getattr(la, f), getattr(lb, f)) for f in ("moved", "kind", "price", "claim",
                                                                         "claim_value"))


@pytest.mark.parametrize("psi,shade", [(0.2, 0), (1.0, 0), (5.0, 0), (0.2, 25), (2.5, 7)])
@pytest.mark.parametrize("cfg", [EnvConfig(q=0.05, K=2), EnvConfig(T=6, q=0.0, claims_enabled=False)],
                         ids=["e0", "t6"])
def test_nests_time_dependent_move_for_move(psi, shade, cfg):
    par = pm.parametric_spec(psi=psi, shade=float(shade))
    td = bl.time_dependent_spec(psi=psi, shading=shade)
    for opp in OPPONENTS:
        a = play_matches(par, opp, cfg, 200, 4, record=True)
        b = play_matches(td, opp, cfg, 200, 4, record=True)
        assert same_logs(a, b, "seller") and np.array_equal(a.price, b.price), opp.name
        a = play_matches(opp, par, cfg, 200, 4, record=True)
        b = play_matches(opp, td, cfg, 200, 4, record=True)
        assert same_logs(a, b, "buyer") and np.array_equal(a.price, b.price), opp.name


@pytest.mark.parametrize("cfg", [
    EnvConfig(q=0.05, K=3),
    EnvConfig(T=8, q=0.2, claims_enabled=False, K=2),
    EnvConfig(T=10, q=0.1, price_min=10, price_max=60,
              seller_cost_grid=tuple(np.arange(0.5, 80)), buyer_value_grid=tuple(np.arange(-5.5, 70))),
], ids=["e0_k3", "claims_off", "narrow"])
def test_random_parameters_are_ir_and_valid(cfg):
    rng = np.random.default_rng(1)
    specs = [pm.parametric_spec(rng.random(pm.DIM), name=f"p{i}") for i in range(12)]
    specs += [pm.parametric_spec(np.zeros(pm.DIM), name="zeros"), pm.parametric_spec(np.ones(pm.DIM), name="ones")]
    opps = specs[:4] + OPPONENTS
    for s in specs:
        for o in opps:
            for seller, buyer in ((s, o), (o, s)):
                r = play_matches(seller, buyer, cfg, 80, 3)
                assert r.invalid_seller == r.invalid_buyer == 0, (seller.name, buyer.name)
                assert r.ir_violations_seller == r.ir_violations_buyer == 0, (seller.name, buyer.name)


def test_decode_encode():
    rng = np.random.default_rng(0)
    for _ in range(50):
        u = rng.random(pm.DIM)
        p = pm.decode(u)
        back = pm.encode(p)
        cont = [k for k, s in enumerate(pm.PARAM_SPECS) if s.scale != "categorical"]
        np.testing.assert_allclose(back[cont], u[cont], atol=1e-12)
        assert pm.decode(back) == p or abs(pm.decode(back).psi - p.psi) < 1e-9
    lo, hi = pm.decode(np.zeros(pm.DIM)), pm.decode(np.ones(pm.DIM))
    assert lo.psi == pytest.approx(0.05) and hi.psi == pytest.approx(20) and hi.walk_gap == 100
    assert [pm.decode(np.full(pm.DIM, x)).claim_kind for x in (0.0, 0.3, 0.6, 0.99, 1.0)] == [0, 1, 2, 3, 3]
    # 26 (was 16): the theory benchmark appended parameters 16-25 (affine shading, final
    # commitment, posted-price opening, TIOLI/posted end modes, obstinacy detection); 0-15 keep
    # their meaning, defaults and unit-cube coordinates, and the new defaults switch the additions off.
    assert pm.DIM == len(pm.PARAM_NAMES) == 26
    assert pm.PARAM_NAMES[:16] == ("opening", "psi", "shade", "reciprocity", "split_pull", "accept_tol",
                                   "accept_lookahead", "final_margin", "walk_time", "walk_gap", "claim_kind",
                                   "claim_time", "claim_shade", "claim_credence", "adapt_up", "adapt_down")
    assert abs(pm.decode(pm.encode(pm.ParametricParams())).psi - 1.0) < 1e-9
    with pytest.raises(ValueError):
        pm.ParametricParams(psi=100)
    with pytest.raises(ValueError):
        pm.decode(np.zeros(3))


def fixed(n, k, v):
    return np.full((n, k), float(v))


def run(seller, buyer, cfg, c, v, n=1):
    return play_matches(seller, buyer, cfg, n, 0, record=True,
                        seller_values=fixed(n, cfg.K, c), buyer_values=fixed(n, cfg.K, v))


def buyer_script(prices, claim=0, cval=0):
    def fn(obs, s):
        return Actions(np.full(s.n, OFFER), np.full(s.n, prices.get(obs.t, 0)),
                       np.full(s.n, claim), np.full(s.n, cval))
    return Script(fn)


def test_components():
    cfg = EnvConfig(T=10, q=0.0)
    lin = {t: 5 * t for t in range(1, 10, 2)}
    base = run(pm.parametric_spec(), buyer_script(lin), cfg, 20.5, 0).offers[0, 0, 0::2]
    # opening: start halfway between 100 and the target 21
    op = run(pm.parametric_spec(opening=0.5), buyer_script(lin), cfg, 20.5, 0).offers[0, 0, 0::2]
    assert op[0] == 61 and (op <= base).all()
    # reciprocity concedes more when the opponent concedes
    rc = run(pm.parametric_spec(reciprocity=1.0), buyer_script(lin), cfg, 20.5, 0).offers[0, 0, 0::2]
    assert rc[0] == base[0] and (rc[2:4] < base[2:4]).all()
    # split pull moves toward the standing offer
    sp = run(pm.parametric_spec(split_pull=1.0), buyer_script(lin), cfg, 20.5, 0).offers[0, 0, 0::2]
    assert sp[1] == int(np.ceil((base[1] + 5) / 2))
    # accept tolerance: accepts 40 when its counter is within 20
    r = run(pm.parametric_spec(accept_tol=20), buyer_script({1: 40, 3: 40, 5: 40, 7: 40, 9: 40}), cfg, 20.5, 0)
    assert r.deal[0, 0] and r.price[0, 0] == 40
    # lookahead: accepting what it would offer at the deadline accepts at once
    r = run(pm.parametric_spec(accept_lookahead=1.0), buyer_script({1: 22}), cfg, 20.5, 0)
    assert r.deal[0, 0] and r.end_turn[0, 0] == 2
    # final margin: rejects an IR final offer below r + 10
    r = run(pm.parametric_spec(final_margin=10), buyer_script({t: 25 for t in range(1, 10, 2)}), cfg, 20.5, 0)
    assert not r.deal[0, 0] and r.end_turn[0, 0] == cfg.T
    # walk-away: hopeless standing offers make it walk after the walk time
    r = run(pm.parametric_spec(walk_time=0.3, walk_gap=10), buyer_script({t: 2 for t in range(1, 10, 2)}),
            cfg, 20.5, 0)
    assert r.end_reason[0, 0] == END_WALK_SELLER and r.end_turn[0, 0] == 4


def test_claims_made_and_read():
    cfg = EnvConfig(T=10, q=0.0)
    p = pm.parametric_spec(claim_kind=2, claim_time=0.5, claim_shade=15)      # LIMIT
    r = run(p, buyer_script({t: 5 for t in range(1, 10, 2)}), cfg, 30.5, 0)
    for t in range(0, 10, 2):
        cl, cv = r.claims[0, 0, t], r.claim_values[0, 0, t]
        if t / 9 > 0.5:
            assert cl == CLAIM_LIMIT and cv == min(46, r.offers[0, 0, t])
        else:
            assert cl == 0
    assert run(pm.parametric_spec(claim_kind=1, claim_time=0.0), buyer_script({1: 5}), cfg, 30.5, 0).claims[0, 0, 2] \
        == CLAIM_FINAL
    off = EnvConfig(T=10, q=0.0, claims_enabled=False)
    assert (run(p, buyer_script({1: 5}), off, 30.5, 0).claims == 0).all()
    # credence: a claimed buyer budget of 50 pulls the seller's bid toward 50
    plain = run(pm.parametric_spec(psi=0.2), buyer_script({t: 10 for t in range(1, 10, 2)}, CLAIM_OUTSIDE, 50),
                cfg, 30.5, 0).offers[0, 0, 0::2]
    cred = run(pm.parametric_spec(psi=0.2, claim_credence=1.0),
               buyer_script({t: 10 for t in range(1, 10, 2)}, CLAIM_OUTSIDE, 50), cfg, 30.5, 0).offers[0, 0, 0::2]
    assert plain[1] > 50 and cred[1] == 50 and cred[0] == plain[0]
    # credence and FINAL: accept an IR final offer at once
    r = run(pm.parametric_spec(psi=0.2, claim_credence=1.0), buyer_script({1: 35}, CLAIM_FINAL, 0), cfg, 30.5, 0)
    assert r.deal[0, 0] and r.end_turn[0, 0] == 2 and r.price[0, 0] == 35


def test_cross_game_adaptation():
    cfg = EnvConfig(T=6, q=0.0, K=4)
    # The buyer accepts any ask <= 70 at t=1; after each deal the seller shades 10 more.
    def buyer_fn(obs, s):
        kind = np.where(obs.standing <= 70, 1, OFFER)
        return Actions(kind, np.full(s.n, 0))
    p = pm.parametric_spec(opening=1.0, shade=0, adapt_up=10, adapt_down=5)
    r = run(p, Script(buyer_fn), cfg, 40.5, 0)
    np.testing.assert_array_equal(r.price[0], [41, 51, 61, NO_PRICE])
    assert r.offers[0, 3, 0] == 71
    # without adaptation every game opens at r = 41
    r = run(pm.parametric_spec(opening=1.0), Script(buyer_fn), cfg, 40.5, 0)
    assert (r.price[0] == 41).all()


@pytest.mark.parametrize("k", range(4))
def test_parametric_ignores_opponent_private_value(k):
    spec = pm.parametric_spec(np.random.default_rng(100 + k).random(pm.DIM), name=f"p{k}")
    cfg = EnvConfig(T=12, q=0.1, K=3)
    n, seed = 200, 5
    rng = np.random.default_rng(k)
    other = [rng.uniform(0, 100, (n, 3)) for _ in range(2)]
    a, b = (play_matches(spec, RandomOpponent(), cfg, n, seed, record=True, buyer_values=o) for o in other)
    assert same_logs(a, b, "seller")
    a, b = (play_matches(RandomOpponent(), spec, cfg, n, seed, record=True, seller_values=o) for o in other)
    assert same_logs(a, b, "buyer")
