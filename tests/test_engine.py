"""Engine tests: differential test against a plain-loop reference, and edge cases."""
import numpy as np
import pytest

from engine_helpers import Fuzz, Script, const_actions, reference_play
from negotiation.core import (
    ACCEPT, CLAIM_FINAL, CLAIM_LIMIT, CLAIM_NONE, END_ACCEPT_BUYER, END_ACCEPT_SELLER, END_BREAKDOWN,
    END_DEADLINE, END_INVALID, END_WALK_BUYER, END_WALK_SELLER, NO_PRICE, OFFER, WALK, Actions,
    EnvConfig, StrategySpec,
)
from negotiation.engine import NOT_MOVED, draw_match_randomness, play_matches
from negotiation.strategy_utils import FunctionStrategy, accept, offer, walk


# ---------------------------------------------------------------------------
# Differential test: vectorized engine == plain-loop reference, field by field
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("cfg_kw,n,seed", [
    (dict(T=4, K=3, q=0.3), 60, 1),
    (dict(T=6, K=2, q=0.0, claims_enabled=False), 50, 2),
    (dict(T=2, K=1, q=0.5), 80, 3),
    (dict(T=20, K=2, q=0.05), 40, 4),
    (dict(T=8, K=4, q=0.1, price_min=10, price_max=60), 40, 5),
])
def test_engine_matches_reference(cfg_kw, n, seed):
    cfg = EnvConfig(**cfg_kw)
    res = play_matches(Fuzz(11), Fuzz(22), cfg, n, seed, record=True)
    ref = reference_play(Fuzz(11), Fuzz(22), cfg, n, seed)
    for f in ("deal", "price", "end_turn", "end_reason", "seller_payoff", "buyer_payoff",
              "offers", "claims", "claim_values"):
        np.testing.assert_array_equal(getattr(res, f), ref[f], err_msg=f)
    for f in ("invalid_seller", "invalid_buyer", "ir_violations_seller", "ir_violations_buyer"):
        assert getattr(res, f) == ref[f], f
    for side, log in (("seller", res.seller_log), ("buyer", res.buyer_log)):
        for f in ("moved", "kind", "price", "claim", "claim_value"):
            np.testing.assert_array_equal(getattr(log, f), ref["logs"][side][f], err_msg=f"{side}.{f}")
    # The fuzzers exercise every ending and both counters.
    reasons = set(np.unique(res.end_reason).tolist())
    assert END_INVALID in reasons and END_ACCEPT_BUYER in reasons
    if cfg.q > 0:
        assert END_BREAKDOWN in reasons
    else:
        assert END_BREAKDOWN not in reasons
    assert res.invalid_seller + res.invalid_buyer > 0
    assert res.ir_violations_seller + res.ir_violations_buyer > 0


def test_record_flag_does_not_change_outcomes():
    cfg = EnvConfig(T=6, K=2, q=0.2)
    a = play_matches(Fuzz(1), Fuzz(2), cfg, 50, 9, record=False)
    b = play_matches(Fuzz(1), Fuzz(2), cfg, 50, 9, record=True)
    for f in ("deal", "price", "end_turn", "end_reason"):
        np.testing.assert_array_equal(getattr(a, f), getattr(b, f))
    assert a.offers is None and a.seller_log is None


# ---------------------------------------------------------------------------
# Edge cases with scripted strategies
# ---------------------------------------------------------------------------
CFG = EnvConfig(T=4, K=1, q=0.0)


def opener(price):
    return Script(lambda obs, s: const_actions(s.n, OFFER, price))


def test_accept_at_t1():
    res = play_matches(opener(60), Script(lambda o, s: const_actions(s.n, ACCEPT)), CFG, 5, 0)
    assert res.deal.all() and (res.price == 60).all()
    assert (res.end_reason == END_ACCEPT_BUYER).all() and (res.end_turn == 1).all()
    np.testing.assert_allclose(res.seller_payoff, 60 - res.costs)
    np.testing.assert_allclose(res.buyer_payoff, res.values - 60)


def test_walk_at_t0_and_buyer_never_called():
    buyer = Script(lambda o, s: const_actions(s.n, ACCEPT))
    res = play_matches(Script(lambda o, s: const_actions(s.n, WALK)), buyer, CFG, 4, 0)
    assert (res.end_reason == END_WALK_SELLER).all() and (res.end_turn == 0).all()
    assert not res.deal.any() and (res.price == NO_PRICE).all()
    assert (res.seller_payoff == 0).all() and (res.buyer_payoff == 0).all()
    assert buyer.calls == [] and len(buyer.ends) == 1


def test_buyer_walk():
    res = play_matches(opener(70), Script(lambda o, s: const_actions(s.n, WALK)), CFG, 3, 0)
    assert (res.end_reason == END_WALK_BUYER).all() and (res.end_turn == 1).all()


def _final_response_seller(kind):
    def fn(obs, s):
        return const_actions(s.n, kind) if obs.final_response else const_actions(s.n, OFFER, 90)
    return Script(fn)


@pytest.mark.parametrize("kind,reason,deal", [(ACCEPT, END_ACCEPT_SELLER, True), (WALK, END_DEADLINE, False)])
def test_final_response(kind, reason, deal):
    seller = _final_response_seller(kind)
    buyer = Script(lambda o, s: const_actions(s.n, OFFER, 10 * o.t))
    res = play_matches(seller, buyer, CFG, 3, 0, record=True)
    assert (res.end_turn == CFG.T).all() and (res.end_reason == reason).all()
    assert (res.deal == deal).all()
    if deal:
        assert (res.price == 10 * (CFG.T - 1)).all()
    assert seller.calls == [0, 2, 4] and buyer.calls == [1, 3]
    np.testing.assert_array_equal(res.offers[0, 0], [90, 10, 90, 30])
    assert res.seller_log.moved[0, 0].tolist() == [True, False, True, False, True]
    assert res.buyer_log.kind[0, 0].tolist() == [NOT_MOVED, OFFER, NOT_MOVED, OFFER, NOT_MOVED]


def test_breakdown_follows_uniforms_and_offer_not_delivered():
    cfg = EnvConfig(T=6, K=2, q=0.3)
    stubborn = lambda: Script(lambda o, s: const_actions(s.n, WALK) if o.final_response
                              else const_actions(s.n, OFFER, 50 + o.t))
    n, seed = 400, 7
    res = play_matches(stubborn(), stubborn(), cfg, n, seed, record=True)
    _, _, u = draw_match_randomness(cfg, n, seed)
    hit = u[:, :, 1:cfg.T] < cfg.q                       # rejections happen at t = 1..T-1
    first = np.where(hit.any(axis=2), hit.argmax(axis=2) + 1, -1)
    exp_reason = np.where(first > 0, END_BREAKDOWN, END_DEADLINE)
    exp_turn = np.where(first > 0, first, cfg.T)
    np.testing.assert_array_equal(res.end_reason, exp_reason)
    np.testing.assert_array_equal(res.end_turn, exp_turn)
    assert 0 < (res.end_reason == END_BREAKDOWN).mean() < 1
    i, k = np.argwhere(res.end_reason == END_BREAKDOWN)[0]
    tb = res.end_turn[i, k]
    assert res.offers[i, k, tb] == NO_PRICE              # lost offer is not public ...
    log = res.seller_log if tb % 2 == 0 else res.buyer_log
    assert log.kind[i, k, tb] == OFFER and log.price[i, k, tb] == 50 + tb   # ... but is logged
    assert (res.offers[i, k, :tb] == 50 + np.arange(tb)).all()


def test_no_breakdown_at_q0():
    stubborn = lambda: Script(lambda o, s: const_actions(s.n, WALK) if o.final_response
                              else const_actions(s.n, OFFER, 50))
    res = play_matches(stubborn(), stubborn(), EnvConfig(T=20, q=0.0), 500, 1)
    assert (res.end_reason == END_DEADLINE).all() and (res.end_turn == 20).all()


def test_k_games_memory_and_fresh_reset():
    """Opening price = 60 + number of deals so far in the match; buyer accepts iff game index is even."""
    cfg = EnvConfig(T=4, K=4, q=0.0)

    class Learner(Script):
        def reset_match(self, info):
            super().reset_match(info)
            self.deals = np.zeros(info.n, int)
            self.starts = []

        def start_game(self, start):
            super().start_game(start)
            self.starts.append(start.game_index)

        def end_game(self, end):
            super().end_game(end)
            self.deals += end.deal

    seller = Learner(lambda o, s: const_actions(s.n, WALK) if o.final_response
                     else const_actions(s.n, OFFER, 60 + s.deals.max()))
    buyer = Script(lambda o, s: const_actions(s.n, ACCEPT if o.game_index % 2 == 0 else WALK))
    res = play_matches(seller, buyer, cfg, 3, 0)
    assert seller.starts == [0, 1, 2, 3]
    np.testing.assert_array_equal(res.deal[0], [True, False, True, False])
    np.testing.assert_array_equal(res.price[0], [60, NO_PRICE, 61, NO_PRICE])
    assert [e.game_index for e in seller.ends] == [0, 1, 2, 3]
    # A second batch with the same instance starts from fresh match state.
    res2 = play_matches(seller, buyer, cfg, 3, 0)
    np.testing.assert_array_equal(res2.price, res.price)


def test_inactive_entries_are_ignored():
    """Half the games end at t=1; garbage returned for them later must not matter."""
    cfg = EnvConfig(T=4, q=0.0)

    def seller_fn(obs, s):
        a = const_actions(s.n, WALK if obs.final_response else OFFER, 80)
        a.kind[~obs.active] = 99          # garbage on inactive entries
        a.price[~obs.active] = -50
        assert (obs.standing[~obs.active] == NO_PRICE).all()
        return a

    def buyer_fn(obs, s):
        a = const_actions(s.n, OFFER, 20)
        a.kind[np.arange(s.n) % 2 == 0] = ACCEPT
        return a

    res = play_matches(Script(seller_fn), Script(buyer_fn), cfg, 10, 0)
    assert res.invalid_seller == 0 and res.invalid_buyer == 0
    assert res.deal[::2].all() and (res.end_reason[1::2] == END_DEADLINE).all()


@pytest.mark.parametrize("t_bad,move", [
    (0, (ACCEPT, 0, 0, 0)),                       # accept with no standing offer
    (4, (OFFER, 50, 0, 0)),                       # offer at the final response
    (0, (OFFER, 101, 0, 0)), (1, (OFFER, -1, 0, 0)), (2, (OFFER, 50.5, 0, 0)),
    (1, (5, 50, 0, 0)), (2, (-1, 50, 0, 0)), (1, (2.5, 50, 0, 0)),
    (0, (OFFER, 50, 4, 0)), (1, (OFFER, 50, -1, 0)),
    (2, (OFFER, 50, CLAIM_LIMIT, 101)), (1, (OFFER, 50, CLAIM_LIMIT, -1)),
])
def test_invalid_actions(t_bad, move):
    cfg = EnvConfig(T=4, q=0.0)

    def fn(obs, mem):
        if obs.t == t_bad:
            return move
        return walk() if obs.final_response else offer(50)

    res = play_matches(FunctionStrategy(fn), FunctionStrategy(fn), cfg, 3, 0)
    assert (res.end_reason == END_INVALID).all() and (res.end_turn == t_bad).all()
    assert not res.deal.any() and (res.seller_payoff == 0).all()
    who = "invalid_seller" if t_bad % 2 == 0 else "invalid_buyer"
    other = "invalid_buyer" if who == "invalid_seller" else "invalid_seller"
    assert getattr(res, who) == 3 and getattr(res, other) == 0


def test_claims_disabled_and_claim_value_handling():
    def fn_claim(code, value):
        return lambda obs, mem: (walk() if obs.final_response else offer(50, code, value))

    off = EnvConfig(T=4, q=0.0, claims_enabled=False)
    res = play_matches(FunctionStrategy(fn_claim(CLAIM_FINAL, 0)), FunctionStrategy(fn_claim(0, 0)), off, 2, 0)
    assert (res.end_reason == END_INVALID).all() and res.invalid_seller == 2
    # claim_value of a NONE claim is ignored even when claims are disabled
    res = play_matches(FunctionStrategy(fn_claim(CLAIM_NONE, 77)), FunctionStrategy(fn_claim(0, 0)), off, 2, 0)
    assert (res.end_reason == END_DEADLINE).all()
    on = EnvConfig(T=4, q=0.0)
    res = play_matches(FunctionStrategy(fn_claim(CLAIM_FINAL, 77)), FunctionStrategy(fn_claim(CLAIM_LIMIT, 33)),
                       on, 2, 0, record=True)
    assert res.claims[0, 0].tolist() == [CLAIM_FINAL, CLAIM_LIMIT, CLAIM_FINAL, CLAIM_LIMIT]
    assert res.claim_values[0, 0].tolist() == [0, 33, 0, 33]       # FINAL's value is zeroed
    assert res.seller_log.claim_value[0, 0, 0] == 77                # but logged raw


def test_ir_violations_counted_but_allowed():
    cfg = EnvConfig(T=4, q=0.0)
    cost = np.full((4, 1), 70.5)
    value = np.full((4, 1), 30.5)

    def buyer_fn(obs, s):                       # offers 40 > v = 30.5 at t=1 (IR violation)
        return const_actions(s.n, OFFER, 40)

    def seller_fn(obs, s):                      # opens at 60 < c (violation), accepts 40 < c (violation)
        return const_actions(s.n, OFFER, 60) if obs.t == 0 else const_actions(s.n, ACCEPT)

    res = play_matches(Script(seller_fn), Script(buyer_fn), cfg, 4, 0, seller_values=cost, buyer_values=value)
    assert res.deal.all() and (res.price == 40).all()
    assert res.ir_violations_seller == 8 and res.ir_violations_buyer == 4
    np.testing.assert_allclose(res.seller_payoff, 40 - 70.5)
    np.testing.assert_allclose(res.buyer_payoff, 30.5 - 40)


def test_strategies_cannot_mutate_engine_state():
    cfg = EnvConfig(T=6, K=2, q=0.2)

    class Vandal(Fuzz):
        def act(self, obs):
            a = super().act(obs)
            for arr in (obs.offers, obs.claims, obs.claim_values, obs.standing, obs.own_last):
                arr[...] = 7
            obs.active[...] = False
            return a

        def start_game(self, start):
            received = start.value
            start.value = received.copy()   # keep a private copy for own decisions ...
            super().start_game(start)
            received[...] = -1.0            # ... and vandalize the array the engine handed over

        def end_game(self, end):
            super().end_game(end)
            for arr in (end.deal, end.price, end.offers):
                arr[...] = 1

    ref = play_matches(Fuzz(3), Fuzz(4), cfg, 40, 5, record=True)
    van = play_matches(Vandal(3), Vandal(4), cfg, 40, 5, record=True)
    for f in ("deal", "price", "end_turn", "end_reason", "offers", "claims", "claim_values", "costs", "values"):
        np.testing.assert_array_equal(getattr(van, f), getattr(ref, f), err_msg=f)


def test_common_random_numbers():
    cfg = EnvConfig(K=3, q=0.05)
    c1, v1, u1 = draw_match_randomness(cfg, 100, 42)
    a = play_matches(Fuzz(1), Fuzz(2), cfg, 100, 42)
    b = play_matches(opener(50), Fuzz(9), cfg, 100, 42)
    for r in (a, b):
        np.testing.assert_array_equal(r.costs, c1)
        np.testing.assert_array_equal(r.values, v1)
    # Game k's draws do not depend on K.
    c_k1, v_k1, u_k1 = draw_match_randomness(EnvConfig(K=1), 100, 42)
    np.testing.assert_array_equal(c_k1[:, 0], c1[:, 0])
    np.testing.assert_array_equal(u_k1[:, 0], u1[:, 0])
    # Draws are on the grids, roughly uniform, and differ across seeds.
    assert np.isin(c1, cfg.cost_grid).all() and np.isin(v1, cfg.value_grid).all()
    c2, _, _ = draw_match_randomness(cfg, 100, 43)
    assert not np.array_equal(c1, c2)
    # Strategy rng streams.
    seen = {}

    class RngProbe(Script):
        def reset_match(self, info):
            super().reset_match(info)
            seen[info.role] = info.rng.random()

    play_matches(RngProbe(lambda o, s: const_actions(s.n, WALK)), RngProbe(lambda o, s: None), cfg, 3, 42)
    assert seen["seller"] == np.random.default_rng(np.random.SeedSequence([42, 1])).random()
    assert seen["buyer"] == np.random.default_rng(np.random.SeedSequence([42, 2])).random()


def test_value_override_keeps_breakdown_draws():
    cfg = EnvConfig(T=8, q=0.3)
    stubborn = lambda: Script(lambda o, s: const_actions(s.n, WALK) if o.final_response
                              else const_actions(s.n, OFFER, 50))
    n = 200
    a = play_matches(stubborn(), stubborn(), cfg, n, 3)
    b = play_matches(stubborn(), stubborn(), cfg, n, 3, buyer_values=np.full((n, 1), 12.5),
                     seller_values=np.full((n, 1), 3.0))
    np.testing.assert_array_equal(a.end_turn, b.end_turn)
    assert (b.values == 12.5).all() and (b.costs == 3.0).all()
    with pytest.raises(ValueError):
        play_matches(stubborn(), stubborn(), cfg, n, 3, buyer_values=np.zeros((n, 2)))


def test_bad_shapes_and_arguments_raise():
    cfg = EnvConfig(T=4)
    with pytest.raises(ValueError):
        play_matches(Script(lambda o, s: Actions(np.zeros(s.n + 1, int), np.zeros(s.n + 1, int))),
                     opener(1), cfg, 3, 0)
    with pytest.raises(ValueError):
        play_matches(opener(1), opener(1), cfg, 0, 0)
    with pytest.raises(ValueError):
        play_matches(opener(1), opener(1), cfg, 2, -1)
    with pytest.raises(TypeError):
        play_matches(object(), opener(1), cfg, 2, 0)


def test_spec_and_same_instance():
    spec = StrategySpec("fz", lambda: Fuzz(5))
    cfg = EnvConfig(T=6, K=2, q=0.1)
    a = play_matches(spec, spec, cfg, 30, 1)
    s = Fuzz(5)
    b = play_matches(s, s, cfg, 30, 1)
    np.testing.assert_array_equal(a.price, b.price)
    assert a.seller_name == "fz"


def test_trace_and_summary():
    cfg = EnvConfig(T=4, q=0.0)
    res = play_matches(opener(60), Script(lambda o, s: const_actions(s.n, ACCEPT)), cfg, 3, 0, record=True)
    tr = res.trace(1)
    assert tr[0] == dict(t=0, role="seller", action="offer", price=60)
    assert tr[1] == dict(t=1, role="buyer", action="accept")
    assert tr[-1]["end"] == "buyer_accepted" and tr[-1]["price"] == 60
    s = res.summary()
    assert s["deal_rate"] == 1.0 and s["mean_price"] == 60 and s["late_deal_share"] == 0.0
    assert abs(s["seller_payoff"] + s["buyer_payoff"] - (res.values - res.costs).mean()) < 1e-12
    with pytest.raises(ValueError):
        play_matches(opener(60), opener(1), cfg, 2, 0).trace(0)


def test_negative_price_min_rejected():
    with pytest.raises(ValueError):
        play_matches(opener(1), opener(1), EnvConfig(T=4, price_min=-5, price_max=5), 2, 0)
