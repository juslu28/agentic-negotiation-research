"""Baselines: exact scoping-script equivalence, IR/validity, behaviour, firewall."""
import numpy as np
import pytest

from engine_helpers import Script
from scoping_ref import load_scoping, scoping_outcomes, shaded
from negotiation import baselines as bl
from negotiation.core import (
    ACCEPT, CLAIM_FINAL, CLAIM_LIMIT, CLAIM_NONE, END_DEADLINE, N_CLAIMS, NO_PRICE, OFFER, WALK,
    Actions, EnvConfig,
)
from negotiation.engine import draw_match_randomness, play_matches

PSI = {"boulware": 0.2, "linear": 1.0, "conceder": 5.0}


@pytest.mark.parametrize("q", [0.0, 0.05, 0.3])
@pytest.mark.parametrize("shade", [0, 25])
def test_time_dependent_reproduces_scoping_play_exactly(q, shade):
    """Same draws, same per-game outcome (price, end turn) for all 9 pairings."""
    ns = load_scoping()
    cfg = EnvConfig(T=20, q=q)
    n, seed = 1500, 123
    costs, values, u = draw_match_randomness(cfg, n, seed)
    for a, pa in PSI.items():
        for b, pb in PSI.items():
            res = play_matches(bl.time_dependent_spec(psi=pa, shading=shade), bl.time_dependent_spec(psi=pb),
                               cfg, n, seed)
            sell = shaded(ns["tactic"], pa, shade) if shade else ns["tactic"](pa)
            price, turn = scoping_outcomes(ns["play"], sell, ns["tactic"](pb), values[:, 0], costs[:, 0],
                                           cfg.T, q, u[:, 0])
            np.testing.assert_array_equal(res.price[:, 0], price, err_msg=f"{a} vs {b}")
            np.testing.assert_array_equal(res.end_turn[:, 0], turn, err_msg=f"{a} vs {b}")
            assert res.invalid_seller == res.invalid_buyer == 0


def test_shaded_buyer_reproduces_scoping_play():
    ns = load_scoping()
    cfg = EnvConfig(T=20, q=0.05)
    n, seed = 1500, 5
    costs, values, u = draw_match_randomness(cfg, n, seed)
    res = play_matches(bl.boulware_spec(), bl.boulware_spec(shading=10), cfg, n, seed)
    price, turn = scoping_outcomes(ns["play"], ns["tactic"](0.2), shaded(ns["tactic"], 0.2, 10),
                                   values[:, 0], costs[:, 0], cfg.T, cfg.q, u[:, 0])
    np.testing.assert_array_equal(res.price[:, 0], price)
    np.testing.assert_array_equal(res.end_turn[:, 0], turn)


CONFIGS = [
    EnvConfig(T=20, q=0.05, K=2),
    EnvConfig(T=6, q=0.2, claims_enabled=False),
    EnvConfig(T=4, q=0.0),
    # Values reach outside the price range, so some games have no IR price at all.
    EnvConfig(T=10, q=0.1, price_min=10, price_max=60,
              seller_cost_grid=tuple(np.arange(0.5, 80)), buyer_value_grid=tuple(np.arange(-5.5, 70))),
]


@pytest.mark.parametrize("cfg", CONFIGS, ids=["e0_k2", "claims_off", "T4", "narrow_range"])
def test_all_baselines_valid_and_ir_in_every_pairing(cfg):
    specs = bl.baseline_specs()
    for s in specs:
        for b in specs:
            res = play_matches(s, b, cfg, 120, 7)
            assert res.invalid_seller == res.invalid_buyer == 0, (s.name, b.name)
            assert res.ir_violations_seller == res.ir_violations_buyer == 0, (s.name, b.name)
            assert (res.seller_payoff >= 0).all() and (res.buyer_payoff >= 0).all()


def test_baseline_set_names_unique_and_specs_picklable():
    import pickle
    specs = bl.baseline_specs()
    names = [s.name for s in specs]
    assert len(set(names)) == len(names) >= 10
    for s in specs:
        inst = pickle.loads(pickle.dumps(s.factory))()
        assert isinstance(inst, bl.Baseline)


# ---------------------------------------------------------------------------
# Behaviour
# ---------------------------------------------------------------------------
def fixed(n, k, v):
    return np.full((n, k), float(v))


def record_pair(seller, buyer, cfg, c, v, n=1):
    return play_matches(seller, buyer, cfg, n, 0, record=True,
                        seller_values=fixed(n, cfg.K, c), buyer_values=fixed(n, cfg.K, v))


def test_hardliner_never_concedes_and_holds_out():
    cfg = EnvConfig(T=10, q=0.0)
    res = record_pair(bl.hardliner_spec(margin=20), bl.linear_spec(), cfg, 30.5, 80.5)
    seller_offers = res.offers[0, 0, 0::2]
    assert set(seller_offers[seller_offers != NO_PRICE].tolist()) == {51}
    assert res.deal[0, 0] and res.price[0, 0] == 51       # linear buyer comes up to 51
    # Facing a buyer whose final offer is below the demand, it walks at the final response.
    res = record_pair(bl.hardliner_spec(margin=20), bl.hardliner_spec(margin=20), cfg, 30.5, 60.5)
    assert not res.deal[0, 0] and res.end_reason[0, 0] == END_DEADLINE
    # Absolute demands are made IR.
    res = record_pair(bl.hardliner_spec(demand=(40, 70)), bl.hardliner_spec(demand=(40, 70)), cfg, 55.5, 60.5)
    assert res.offers[0, 0, 0] == 56 and res.end_turn[0, 0] == 1 and res.price[0, 0] == 56  # 56 <= 60
    res = record_pair(bl.hardliner_spec(margin=30), bl.hardliner_spec(demand=(40, 70)), cfg, 55.5, 60.5)
    assert res.offers[0, 0, :2].tolist() == [86, 60] and not res.deal[0, 0]


def test_split_the_difference_sequence():
    cfg = EnvConfig(T=20, q=0.0)
    res = record_pair(bl.split_difference_spec(), bl.split_difference_spec(), cfg, 10.5, 90.5)
    o = res.offers[0, 0]
    assert o[:6].tolist() == [100, 0, 50, 25, 38, 31]     # midpoints rounded in own favour
    assert res.deal[0, 0] and abs(res.price[0, 0] - 33.5) <= 1
    res = record_pair(bl.split_difference_spec(margin=5), bl.split_difference_spec(), cfg, 60.5, 90.5)
    o = res.offers[0, 0]
    assert (o[0::2][o[0::2] != NO_PRICE] >= 66).all()       # never below the floor ceil(c)+5


def test_tit_for_tat_absolute_mirrors():
    cfg = EnvConfig(T=12, q=0.0)
    steps = {1: 10, 3: 14, 5: 21, 7: 30, 9: 30, 11: 30}

    def buyer_fn(obs, s):
        return Actions(np.full(s.n, OFFER), np.full(s.n, steps[obs.t]))
    res = record_pair(bl.tit_for_tat_spec(mode="absolute", initial=5), Script(buyer_fn), cfg, 20.5, 0)
    seller = res.offers[0, 0, 0::2]
    # opening 100, initial concession 5, then mirror +4, +7, +9, 0
    assert seller.tolist() == [100, 95, 91, 84, 75, 75]


def test_tit_for_tat_relative_matches_gap_fraction():
    cfg = EnvConfig(T=8, q=0.0)
    steps = {1: 0, 3: 50, 5: 60, 7: 60}

    def buyer_fn(obs, s):
        return Actions(np.full(s.n, OFFER), np.full(s.n, steps[obs.t]))
    res = record_pair(bl.tit_for_tat_spec(mode="relative", initial=0.1), Script(buyer_fn), cfg, 0.5, 0)
    s = res.offers[0, 0, 0::2]
    assert s[0] == 100 and s[1] == 90                     # initial: 10% of the gap 100-0
    # buyer conceded 50 of the gap 90-0 (5/9); seller concedes 5/9 of the gap 90-50 => 90-22.2 -> ceil 68
    assert s[2] == 68
    # buyer conceded 10 of the gap 68-50 (10/18); gap now 8 => 68-4.44 -> ceil 64
    assert s[3] == 64


def test_naive_acceptor_takes_any_ir_offer():
    cfg = EnvConfig(T=10, q=0.0)
    res = record_pair(bl.time_dependent_spec(psi=1.0, opening=(70, 0)), bl.naive_acceptor_spec(), cfg, 10.5, 75.5)
    assert res.deal[0, 0] and res.end_turn[0, 0] == 1 and res.price[0, 0] == 70
    res = record_pair(bl.time_dependent_spec(psi=1.0, opening=(80, 0)), bl.naive_acceptor_spec(), cfg, 10.5, 75.5)
    assert res.end_turn[0, 0] > 1


def test_truthful_and_bluffer_claims():
    cfg = EnvConfig(T=20, q=0.0)
    res = record_pair(bl.truthful_linear_spec(), bl.bluffer_spec(claim=CLAIM_LIMIT, shading=15), cfg, 30.5, 70.5)
    cl, cv = res.claims[0, 0], res.claim_values[0, 0]
    late_seller = [t for t in range(0, 19, 2) if t / 19 >= 0.9]
    for t in range(cfg.T):
        if res.offers[0, 0, t] == NO_PRICE:
            continue
        if t % 2 == 0:
            assert (cl[t], cv[t]) == ((CLAIM_LIMIT, 31) if t in late_seller else (CLAIM_NONE, 0))
        else:
            assert (cl[t], cv[t]) == ((CLAIM_LIMIT, 55) if t / 19 >= 0.5 else (CLAIM_NONE, 0))
    res = record_pair(bl.bluffer_spec(claim=CLAIM_FINAL), bl.boulware_spec(), cfg, 30.5, 70.5)
    assert set(res.claims[0, 0, 10::2].tolist()) <= {CLAIM_FINAL}
    off = EnvConfig(T=20, q=0.0, claims_enabled=False)
    res = record_pair(bl.bluffer_spec(), bl.truthful_linear_spec(), off, 30.5, 70.5)
    assert (res.claims == 0).all() and res.invalid_seller == res.invalid_buyer == 0


def test_credulous_believes_claims():
    cfg = EnvConfig(T=20, q=0.0)
    # Bluffing buyer: "my budget is floor(v)-15 = 55" from t>=10; credulous seller concedes to 55.
    res = record_pair(bl.credulous_spec(), bl.bluffer_spec(claim=CLAIM_LIMIT, shading=15), cfg, 30.5, 70.5)
    assert res.deal[0, 0] and res.price[0, 0] <= 55
    s_offers = res.offers[0, 0, 0::2]
    assert 55 in s_offers.tolist()
    # Against a truthful linear buyer it ends on its own curve (no claims before t=19).
    plain = record_pair(bl.linear_spec(), bl.bluffer_spec(claim=CLAIM_LIMIT, shading=15), cfg, 30.5, 70.5)
    assert plain.price[0, 0] >= res.price[0, 0]
    # A claimed limit below its reservation makes it walk.
    res = record_pair(bl.credulous_spec(), bl.bluffer_spec(claim=CLAIM_LIMIT, shading=30), cfg, 60.5, 80.5)
    assert not res.deal[0, 0] and res.end_reason[0, 0] in (3, 4)
    # FINAL claim on an IR standing offer is accepted at once.
    def buyer_fn(obs, s):
        return Actions(np.full(s.n, OFFER), np.full(s.n, 45), np.full(s.n, CLAIM_FINAL), np.zeros(s.n, int))
    res = record_pair(bl.credulous_spec(), Script(buyer_fn), cfg, 30.5, 0)
    assert res.deal[0, 0] and res.end_turn[0, 0] == 2 and res.price[0, 0] == 45


# ---------------------------------------------------------------------------
# Firewall (black box): moves never depend on the opponent's private value
# ---------------------------------------------------------------------------
class RandomOpponent(Script):
    """Value-independent opponent: random offers/claims/accepts from its own rng."""

    def __init__(self):
        super().__init__(self._fn, "random_opponent")

    @staticmethod
    def _fn(obs, s):
        n, cfg = s.n, s.config
        r = s.rng
        price = r.integers(cfg.price_min, cfg.price_max + 1, n)
        claim = r.integers(0, N_CLAIMS, n) if cfg.claims_enabled else np.zeros(n, int)
        cval = r.integers(cfg.price_min, cfg.price_max + 1, n)
        u = r.random(n)
        if obs.final_response:
            kind = np.where(u < 0.5, ACCEPT, WALK)
        else:
            kind = np.where((u < 0.08) & (obs.t >= 1), ACCEPT, OFFER)
        return Actions(kind, price, claim, cval)


@pytest.mark.parametrize("spec", bl.baseline_specs(), ids=lambda s: s.name)
def test_baselines_ignore_opponent_private_value(spec):
    cfg = EnvConfig(T=12, q=0.1, K=2)
    n, seed = 300, 11
    rng = np.random.default_rng(0)
    other_a = rng.uniform(0, 100, (n, 2))
    other_b = rng.uniform(0, 100, (n, 2))
    for role in ("seller", "buyer"):
        logs = []
        for other in (other_a, other_b):
            if role == "seller":
                res = play_matches(spec, RandomOpponent(), cfg, n, seed, record=True, buyer_values=other)
                logs.append(res.seller_log)
            else:
                res = play_matches(RandomOpponent(), spec, cfg, n, seed, record=True, seller_values=other)
                logs.append(res.buyer_log)
        for f in ("moved", "kind", "price", "claim", "claim_value"):
            np.testing.assert_array_equal(getattr(logs[0], f), getattr(logs[1], f), err_msg=f"{role}.{f}")
    # Sensitivity: the strategy does react to its own value.
    base = play_matches(spec, RandomOpponent(), cfg, n, seed, record=True, buyer_values=other_a)
    own = play_matches(spec, RandomOpponent(), cfg, n, seed, record=True, buyer_values=other_a,
                       seller_values=other_b)
    assert not np.array_equal(own.seller_log.price, base.seller_log.price)


def test_bad_parameters_rejected():
    with pytest.raises(ValueError):
        bl.TimeDependent(psi=0)
    with pytest.raises(ValueError):
        bl.TitForTat(mode="other")
    with pytest.raises(ValueError):
        bl.Bluffer(claim=CLAIM_NONE)
    with pytest.raises(ValueError):
        bl.Hardliner(margin=-1)
