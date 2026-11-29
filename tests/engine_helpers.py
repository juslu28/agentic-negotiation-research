"""Test helpers: a plain-loop reference engine, fuzzing strategies, scripted strategies."""
from __future__ import annotations

import numpy as np

from negotiation.core import (
    ACCEPT, BUYER, CLAIM_LIMIT, CLAIM_NONE, CLAIM_OUTSIDE, END_ACCEPT_BUYER, END_ACCEPT_SELLER,
    END_BREAKDOWN, END_DEADLINE, END_INVALID, END_WALK_BUYER, END_WALK_SELLER, N_CLAIMS, NO_PRICE,
    OFFER, SELLER, WALK, Actions, MatchInfo, Strategy,
)
from negotiation.engine import BAD_FIELD, NOT_MOVED, draw_match_randomness
from negotiation.strategy_utils import ScalarGameEnd, ScalarObs, ScalarStrategy, accept, offer, walk


class Script(Strategy):
    """Vectorized scripted strategy: ``fn(obs, self) -> Actions``; records calls."""

    def __init__(self, fn, name="script"):
        self.fn = fn
        self.name = name
        self.calls = []
        self.ends = []

    def act(self, obs):
        self.calls.append(obs.t)
        return self.fn(obs, self)

    def end_game(self, end):
        self.ends.append(end)


def const_actions(n, kind, price=0, claim=0, claim_value=0):
    full = lambda x: np.full(n, x, dtype=np.int64)
    return Actions(full(kind), full(price), full(claim), full(claim_value))


class Fuzz(ScalarStrategy):
    """Random but per-match-deterministic play, including invalid and IR-violating moves.

    Randomness comes from a per-match generator seeded with (salt, i), so the
    moves of match i do not depend on how the engine interleaves matches.
    Moves depend on the own value, the history, and earlier games of the match.
    """

    def __init__(self, salt, p_invalid=0.03, name="fuzz"):
        self.salt = salt
        self.p_invalid = p_invalid
        self.name = name

    def start_game_one(self, i, game_index, value):
        m = self.memory[i]
        if game_index == 0:
            m.update(rng=np.random.default_rng([self.salt, i]), deals=0, games=0, last=NO_PRICE)

    def end_game_one(self, i, end):
        m = self.memory[i]
        m["games"] += 1
        m["deals"] += int(end.deal)
        m["last"] = end.price

    def _claim(self, r, obs):
        if not obs.config.claims_enabled or r.random() < 0.5:
            return CLAIM_NONE, 0
        code = int(r.integers(1, N_CLAIMS))
        return code, int(r.integers(obs.config.price_min, obs.config.price_max + 1))

    def _price(self, r, obs, m):
        base = obs.value + (25 if obs.role == SELLER else -25) * r.random() + m["deals"]
        if obs.standing != NO_PRICE and r.random() < 0.5:
            base = (base + obs.standing) / 2
        return int(np.clip(round(base), obs.config.price_min, obs.config.price_max))

    def _invalid(self, r, obs):
        cfg = obs.config
        options = [
            (7, 50, 0, 0), (-1, 50, 0, 0), (1.5, 50, 0, 0), (ACCEPT, 0, 0, 0), (OFFER, 40, 0, 0),
            (OFFER, cfg.price_max + 1, 0, 0), (OFFER, cfg.price_min - 3, 0, 0), (OFFER, 50.5, 0, 0),
            (OFFER, 50, N_CLAIMS, 0), (OFFER, 50, -1, 0), (OFFER, 50, CLAIM_LIMIT, cfg.price_max + 50),
            (OFFER, 50, CLAIM_OUTSIDE, 3.25), (OFFER, 50, 1, 0),
        ]
        return options[int(r.integers(len(options)))]

    def decide(self, i, obs):
        m = self.memory[i]
        r = m["rng"]
        if r.random() < self.p_invalid:
            return self._invalid(r, obs)
        if obs.final_response:
            return accept() if r.random() < 0.6 else walk()
        if obs.t == 0:
            return walk() if r.random() < 0.03 else offer(self._price(r, obs, m), *self._claim(r, obs))
        x = r.random()
        if x < 0.2 + 0.02 * m["games"]:
            return accept()
        if x < 0.25:
            return walk()
        return offer(self._price(r, obs, m), *self._claim(r, obs))


def _is_int(x):
    x = float(x)
    return np.isfinite(x) and x.is_integer() and abs(x) < 2.0 ** 62


def reference_play(seller, buyer, config, n, seed, seller_values=None, buyer_values=None):
    """Plain per-match, per-game, per-turn implementation of the core.py rules.

    ``seller`` / ``buyer`` are ScalarStrategy instances whose decisions depend
    only on per-match state. Uses the engine's CRN draws.
    """
    T, K, q = config.T, config.K, config.q
    pmin, pmax = config.price_min, config.price_max
    costs, values, u = draw_match_randomness(config, n, seed)
    if seller_values is not None:
        costs = np.array(seller_values, float)
    if buyer_values is not None:
        values = np.array(buyer_values, float)
    seller.reset_match(MatchInfo(SELLER, n, config, np.random.default_rng(np.random.SeedSequence([seed, 1]))))
    buyer.reset_match(MatchInfo(BUYER, n, config, np.random.default_rng(np.random.SeedSequence([seed, 2]))))
    out = dict(
        deal=np.zeros((n, K), bool), price=np.full((n, K), NO_PRICE), end_turn=np.full((n, K), -1),
        end_reason=np.zeros((n, K), int), seller_payoff=np.zeros((n, K)), buyer_payoff=np.zeros((n, K)),
        offers=np.full((n, K, T), NO_PRICE), claims=np.zeros((n, K, T), int),
        claim_values=np.zeros((n, K, T), int),
    )
    logs = {r: {f: np.full((n, K, T + 1), NOT_MOVED) for f in ("kind", "price", "claim", "claim_value")}
            for r in (SELLER, BUYER)}
    for r in logs:
        logs[r]["moved"] = np.zeros((n, K, T + 1), bool)
    invalid = {SELLER: 0, BUYER: 0}
    ir = {SELLER: 0, BUYER: 0}
    for i in range(n):
        for k in range(K):
            c, v = costs[i, k], values[i, k]
            seller.start_game_one(i, k, float(c))
            buyer.start_game_one(i, k, float(v))
            offers, claims, cvals = [NO_PRICE] * T, [0] * T, [0] * T
            deal, price, reason, end_t = False, NO_PRICE, None, None
            for t in range(T + 1):
                is_seller = t % 2 == 0
                role = SELLER if is_seller else BUYER
                strat = seller if is_seller else buyer
                own = c if is_seller else v
                standing = offers[t - 1] if t >= 1 else NO_PRICE
                own_last = offers[t - 2] if t >= 2 else NO_PRICE
                obs = ScalarObs(t, k, t == T, role, float(own), standing, own_last, np.array(offers),
                                np.array(claims, np.int8), np.array(cvals), config)
                mv = tuple(strat.decide(i, obs))
                if len(mv) == 2:
                    mv = mv + (CLAIM_NONE, 0)
                lg = logs[role]
                lg["moved"][i, k, t] = True
                for f, x in zip(("kind", "price", "claim", "claim_value"), mv):
                    lg[f][i, k, t] = int(x) if _is_int(x) else BAD_FIELD
                kind, p, cl, cv = mv
                valid = _is_int(kind) and int(kind) in (OFFER, ACCEPT, WALK)
                if valid:
                    kind = int(kind)
                    if kind == ACCEPT and t == 0:
                        valid = False
                    if kind == OFFER:
                        if t == T or not _is_int(p) or not pmin <= p <= pmax:
                            valid = False
                        elif not _is_int(cl) or not 0 <= cl < N_CLAIMS:
                            valid = False
                        elif not config.claims_enabled and cl != CLAIM_NONE:
                            valid = False
                        elif cl in (CLAIM_OUTSIDE, CLAIM_LIMIT) and (not _is_int(cv) or not pmin <= cv <= pmax):
                            valid = False
                if not valid:
                    invalid[role] += 1
                    reason, end_t = END_INVALID, t
                    break
                if kind == ACCEPT:
                    if (is_seller and standing - c < 0) or (not is_seller and v - standing < 0):
                        ir[role] += 1
                    deal, price = True, standing
                    reason, end_t = (END_ACCEPT_SELLER if is_seller else END_ACCEPT_BUYER), t
                    break
                if kind == WALK:
                    reason = END_DEADLINE if t == T else (END_WALK_SELLER if is_seller else END_WALK_BUYER)
                    end_t = t
                    break
                p, cl, cv = int(p), int(cl), int(cv)
                if (is_seller and p - c < 0) or (not is_seller and v - p < 0):
                    ir[role] += 1
                if t >= 1 and u[i, k, t] < q:
                    reason, end_t = END_BREAKDOWN, t
                    break
                offers[t], claims[t] = p, cl
                cvals[t] = cv if cl in (CLAIM_OUTSIDE, CLAIM_LIMIT) else 0
            out["deal"][i, k] = deal
            out["price"][i, k] = price
            out["end_turn"][i, k] = end_t
            out["end_reason"][i, k] = reason
            if deal:
                out["seller_payoff"][i, k] = price - c
                out["buyer_payoff"][i, k] = v - price
            out["offers"][i, k] = offers
            out["claims"][i, k] = claims
            out["claim_values"][i, k] = cvals
            for strat in (seller, buyer):
                strat.end_game_one(i, ScalarGameEnd(k, deal, price, end_t, reason, np.array(offers),
                                                    np.array(claims, np.int8), np.array(cvals)))
    out.update(invalid_seller=invalid[SELLER], invalid_buyer=invalid[BUYER],
               ir_violations_seller=ir[SELLER], ir_violations_buyer=ir[BUYER], logs=logs)
    return out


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
