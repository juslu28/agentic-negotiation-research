"""Common-tactics library C and the pocket rule (design sections 2.1 and 4.2(c))."""
import json

import numpy as np
import pytest

from negotiation import firewall as fw
from negotiation import tactics as T
from negotiation.core import (ACCEPT, BUYER, END_WALK_BUYER, END_WALK_SELLER, NO_PRICE, OFFER, SELLER,
                              EnvConfig)
from negotiation.e2 import E2, make_e2, share_pct
from negotiation.engine import play_matches
from negotiation.oracle import X200_DELTAS, ThompsonTIOLI

PLAY = "negotiation.engine:play_matches"
DEFAULTS = [T.tactic_spec(f, f) for f in T.FAMILIES]
DEV = T.dev_variant_specs()
E0 = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0")
CONFIGS = {
    "E2": E2,
    "E0": E0,
    "T2": make_e2(T=2),
    "T4_K2": make_e2(T=4, K=2),
    "S3_double": make_e2(price_max=200, seller_cost_grid=tuple(float(1 + 2 * k) for k in range(100)),
                         buyer_value_grid=tuple(float(1 + 2 * k) for k in range(100))),
    # values outside the price range: some games have no individually rational price at all
    "narrow": EnvConfig(T=10, q=0.1, price_min=10, price_max=60, claims_enabled=True,
                        seller_cost_grid=tuple(np.arange(0.5, 80)), buyer_value_grid=tuple(np.arange(-5.5, 70))),
}


def fixed(v):
    return np.array([[float(v)]])


def one(seller, buyer, c, v, cfg=E2):
    return play_matches(seller, buyer, cfg, 1, 0, record=True, seller_values=fixed(c), buyer_values=fixed(v))


# ---------------------------------------------------------------------------
# Registry and variants
# ---------------------------------------------------------------------------
def test_registry():
    assert len(T.FAMILIES) == 12 and len(set(T.FAMILIES)) == 12
    assert set(T.FAMILIES) == {"holdout", "anchor_split", "split", "steady", "boulware", "conceder", "tft",
                               "nibbler", "hardliner", "fair", "rusher", "pushover"}
    for f in T.FAMILIES:
        cls = T.CLASSES[f]
        assert cls.__doc__ and "As a buyer" in cls.__doc__ or "as a buyer" in cls.__doc__.lower()
        assert "Accepting" in cls.__doc__ and T.PLAIN_NAMES[f]
        assert set(T.PARAM_RANGES[f]) == {p[0] for p in cls.PARAMS}
        spec = getattr(T, f"{f}_spec")()
        assert spec.build().family == f and spec.meta["source"].endswith("families.py")


def test_dev_variants_follow_the_public_rule_and_file():
    for f in T.FAMILIES:
        v = T.variants(f, "dev")
        assert v == T.variants(f, "dev") and len(v) == 2 and v[0][0] == f"{f}_dev1"
        for _, p in v:
            for name, (lo, hi, kind) in T.PARAM_RANGES[f].items():
                if kind == "choice":
                    assert p[name] in lo
                else:
                    assert lo <= p[name] <= hi and (kind != "int" or isinstance(p[name], int))
    doc = json.loads(T.DEV_VARIANTS_PATH.read_text())
    assert {f: [(x["name"], x["params"]) for x in d["variants"]] for f, d in doc["families"].items()} == \
        {f: [(n, p) for n, p in T.variants(f, "dev")] for f in T.FAMILIES}


def test_heldout_draws_need_the_salt():
    with pytest.raises(ValueError):
        T.variants("holdout", "heldout")
    fake = T.variants("split", "heldout", salt="not-the-real-salt")     # code path only
    assert fake != T.variants("split", "dev") and fake[0][0] == "split_heldout1"


# ---------------------------------------------------------------------------
# Validity, IR, walking only when hopeless, determinism
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("cfg", list(CONFIGS.values()), ids=list(CONFIGS))
def test_valid_and_ir_in_every_pairing(cfg):
    pool = DEFAULTS + [T.pocket_spec()]
    for s in pool:
        for b in pool:
            r = play_matches(s, b, cfg, 120, 7)
            assert r.invalid_seller == r.invalid_buyer == 0, (s.name, b.name)
            assert r.ir_violations_seller == r.ir_violations_buyer == 0, (s.name, b.name)


def test_dev_variants_valid_ir_and_never_walk_in_e2():
    """Design A1: a tactic walks only when no IR move exists, which never happens in E2."""
    for s in DEV + [T.pocket_spec()]:
        for b in DEV[::3]:
            r = play_matches(s, b, E2, 200, 3)
            assert r.invalid_seller == r.invalid_buyer == 0 and r.ir_violations_seller == r.ir_violations_buyer == 0
            assert not np.isin(r.end_reason, (END_WALK_SELLER, END_WALK_BUYER)).any(), (s.name, b.name)


def test_walks_only_when_hopeless():
    cfg = CONFIGS["narrow"]
    for s in DEFAULTS + [T.pocket_spec()]:
        r = play_matches(s, DEFAULTS[3], cfg, 400, 5)
        walked = r.end_reason == END_WALK_SELLER
        assert (np.ceil(r.costs[walked]) > cfg.price_max).all(), s.name
        r = play_matches(DEFAULTS[3], s, cfg, 400, 5)
        walked = r.end_reason == END_WALK_BUYER
        assert (np.floor(r.values[walked]) < cfg.price_min).all(), s.name


def test_deterministic():
    for s in DEV[::2]:
        a = play_matches(s, DEV[5], E2, 300, 9, record=True)
        b = play_matches(s, DEV[5], E2, 300, 9, record=True)
        assert np.array_equal(a.seller_log.price, b.seller_log.price)
        assert np.array_equal(a.seller_log.kind, b.seller_log.kind)


@pytest.mark.parametrize("spec", DEFAULTS + [T.pocket_spec()], ids=lambda s: s.name)
def test_firewall_checks(spec):
    """Static scan, opponent-value and seed independence, validity/IR, determinism, clean subprocess
    and speed, on a reduced battery (E2 and E0 against the probes and self-play)."""
    probes = fw.default_opponents(include_baselines=False)
    rep = fw.check_strategy(spec, play=PLAY, configs=[E2, E0], opponents=probes, n=16, production_sizes=(),
                            production_config=E2, speed_opponent=probes[1], speed_n=10_000, speed_limit=1.0,
                            hash_seeds=(0,))
    assert rep.passed, rep.format()


# ---------------------------------------------------------------------------
# Holdout = iteration 1's X_200 arm tactic
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("cfg", [E2, E0], ids=["E2", "E0"])
def test_holdout_plays_like_thompson_fixed_arm(cfg):
    """Move for move in single games. delta > 0: every game. delta = 0: the holdout also accepts an
    IR offer before its last offer (ThompsonTIOLI's arm 0 never does), so games are compared only
    where it did not."""
    opps = DEV[2::3] + [T.pocket_spec()]
    for arm, delta in enumerate(X200_DELTAS):
        for o in opps:
            for role in (SELLER, BUYER):
                mine, ref = T.holdout_spec(delta=delta), ThompsonTIOLI(fixed_arm=arm)
                pair = (lambda x: (x, o)) if role == SELLER else (lambda x: (o, x))
                a = play_matches(*pair(mine), cfg, 400, 21, record=True)
                b = play_matches(*pair(ref), cfg, 400, 21, record=True)
                la, lb = getattr(a, f"{role}_log"), getattr(b, f"{role}_log")
                last = cfg.T - 2 if role == SELLER else cfg.T - 1
                early = (la.kind[:, 0, :last] == ACCEPT).any(axis=1)
                if delta > 0:
                    assert not early.any()
                keep = ~early
                for f in ("moved", "kind", "price"):
                    assert np.array_equal(getattr(la, f)[keep], getattr(lb, f)[keep]), (delta, o.name, role, f)
                assert np.array_equal(a.price[keep], b.price[keep])


def test_holdout_moves():
    r = one(T.holdout_spec(delta=4), T.steady_spec(open_frac=1.0, margin=0), 30.5, 80.5)
    o = r.offers[0, 0]
    assert o[0:8:2].tolist() == [100, 100, 100, 100] and o[7] == 60 and o[8] == 64   # last bid + delta
    r = one(T.steady_spec(open_frac=1.0, margin=6), T.holdout_spec(delta=4), 30.5, 80.5)
    o = r.offers[0, 0]
    assert o[1:9:2].tolist() == [0, 0, 0, 0] and o[8] == 37 and o[9] == 33
    assert r.deal[0, 0] and r.end_turn[0, 0] == 10 and r.price[0, 0] == 33   # any profitable final bid


# ---------------------------------------------------------------------------
# Behaviour
# ---------------------------------------------------------------------------
def role_avg_share(a, b, n=4000, seed=5):
    s = play_matches(a, b, E2, n, seed)
    u = play_matches(b, a, E2, n, seed)
    return float(share_pct(0.5 * (s.seller_payoff.mean() + u.buyer_payoff.mean())))


def test_holdout_extracts_nearly_all_of_the_pie_from_a_steady_conceder():
    steady = T.steady_spec(open_frac=0.8, margin=5)
    for role_seller in (False, True):
        a, b = (T.holdout_spec(delta=2), steady) if role_seller else (steady, T.holdout_spec(delta=2))
        r = play_matches(a, b, E2, 4000, 1)
        hold = r.seller_payoff if role_seller else r.buyer_payoff
        pie = (r.values - r.costs).mean()
        if role_seller:      # the seller's ultimatum is answered by the buyer's last bid: no last word
            assert hold.mean() / pie > 0.4
        else:
            assert hold.mean() / pie > 0.85 and r.deal.all()


def test_hardliner_never_moves():
    r = one(T.hardliner_spec(margin=20), T.steady_spec(), 30.5, 90.5)
    s = r.offers[0, 0, 0::2]
    assert set(s[s != NO_PRICE].tolist()) == {51} and r.price[0, 0] == 51
    r = one(T.steady_spec(), T.hardliner_spec(margin=20), 30.5, 90.5)
    b = r.offers[0, 0, 1::2]
    assert set(b[b != NO_PRICE].tolist()) == {70}


def test_split_converges():
    r = one(T.split_spec(open_frac=0.5, accept_gap=1), T.split_spec(open_frac=0.5, accept_gap=1), 20.5, 80.5)
    o = r.offers[0, 0]
    assert o[:2].tolist() == [61, 40] and r.deal[0, 0] and abs(r.price[0, 0] - 50) <= 5


def test_time_dependent_shapes_and_floor():
    r = one(T.steady_spec(open_frac=1.0, margin=5), T.hardliner_spec(margin=40), 20.5, 60.5)
    assert r.offers[0, 0, 0::2].tolist() == [100, 82, 63, 45, 26]       # equal steps to ceil(c) + 5
    bw = one(T.boulware_spec(psi=0.2, margin=5), T.hardliner_spec(margin=40), 20.5, 60.5).offers[0, 0, 0::2]
    cd = one(T.conceder_spec(psi=5, margin=5), T.hardliner_spec(margin=40), 20.5, 60.5).offers[0, 0, 0::2]
    assert bw[1] > 95 and bw[-1] == 26 and cd[1] < 45 and cd[-1] == 26


def test_pushover_takes_first_profitable_offer():
    r = one(T.hardliner_spec(margin=10), T.pushover_spec(), 20.5, 90.5)
    assert r.deal[0, 0] and r.end_turn[0, 0] == 1 and r.price[0, 0] == 31


def test_tft_mirrors():
    r = one(T.tft_spec(mode="absolute", initial_frac=0.1), T.steady_spec(open_frac=1.0, margin=0), 20.5, 90.5)
    o = r.offers[0, 0]
    assert o[0] == 100 and o[2] == 90         # first counter: 10% of the gap 100 - 0
    assert o[2] - o[4] == o[3] - o[1]         # then mirrors the buyer's last step


def test_nibbler_asks_for_more_when_close():
    r = one(T.split_spec(open_frac=0.5, accept_gap=0), T.nibbler_spec(open_frac=0.5, nibble=3, accept_gap=5),
            20.5, 80.5)
    kinds, o = r.buyer_log.kind[0, 0], r.offers[0, 0]
    assert ACCEPT not in kinds[kinds >= 0].tolist()[:-1]
    nib = [t for t in range(3, 10, 2) if o[t] != NO_PRICE and o[t] == o[t - 1] - 3]
    assert nib, o


def test_fair_opens_at_the_fair_price():
    r = one(T.fair_spec(step=2), T.hardliner_spec(margin=40), 20.5, 60.5)
    # E[v | c = 20.5] = mean(21.5 .. 99.5) = 60.5; fair = (20.5 + 60.5) / 2 = 40.5 -> 41, then -2 per round
    assert r.offers[0, 0, 0::2].tolist() == [41, 39, 37, 35, 33]
    r = one(T.hardliner_spec(margin=40), T.fair_spec(step=0), 10.5, 60.5)
    # E[c | v = 60.5] = mean(0.5 .. 59.5) = 30; fair = 45.25 -> 45
    assert set(r.offers[0, 0, 1::2].tolist()) == {45}


def test_rusher_holds_then_rushes():
    s = one(T.rusher_spec(hold_frac=1.0, final_frac=0.8), T.hardliner_spec(margin=40), 20.5, 60.5).offers[0, 0, 0::2]
    assert s.tolist() == [100, 100, 100, 69, 37]          # ceil(100 - 0.4 * 79), ceil(100 - 0.8 * 79)


# ---------------------------------------------------------------------------
# Pocket rule
# ---------------------------------------------------------------------------
def test_pocket_decode_encode_round_trip():
    rng = np.random.default_rng(0)
    for u in rng.random((200, 3)):
        p = T.decode(u)
        assert T.decode(T.encode(p)) == p
        assert np.abs(T.encode(p) - u).max() <= 0.5 / T.pocket.MARGIN_MAX + 1e-12
    assert T.decode([2, -1, 0.5]) == T.PocketParams(1.0, 0.0, 25)
    with pytest.raises(ValueError):
        T.PocketParams(0.2, 0.3, 51)


def test_pocket_schedule_acceptance_and_description():
    p = T.PocketParams(open_frac=0.3, concede_frac=0.2, margin=5)
    r = one(T.pocket_spec(p), T.hardliner_spec(margin=40), 20.5, 60.5)
    # x0 = 100 - 0.3 * 79 = 76.3; floor 26; x_j = 26 + 50.3 * 0.8**j (ceil)
    assert r.offers[0, 0, 0::2].tolist() == [77, 67, 59, 52, 47]
    assert not r.deal[0, 0]                                       # bid 20 < the next ask 43 at the end
    r = one(T.pocket_spec(p), T.hardliner_spec(margin=40), 20.5, 85.5)
    assert r.deal[0, 0] and r.price[0, 0] == 45 and r.end_turn[0, 0] == 10    # 45 >= x_5 = 42.5 -> 43
    d = T.describe(p, SELLER)
    assert "30%" in d and "20%" in d and "5 points" in d and "top" in d
    assert "bottom" in T.describe(p, BUYER)


def test_pocket_ir_and_accepts_at_least_next_offer():
    for u in np.random.default_rng(1).random((25, 3)):
        spec = T.pocket_spec(u)
        for o in DEV[::4]:
            for s, b, side in ((spec, o, SELLER), (o, spec, BUYER)):
                r = play_matches(s, b, E2, 300, 4, record=True)
                assert getattr(r, f"ir_violations_{side}") == 0 and getattr(r, f"invalid_{side}") == 0
