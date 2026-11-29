"""Helpers for strategy authors.

This module may import only ``numpy``, ``math`` and ``negotiation.core`` (it is
part of what strategies are allowed to use under the information firewall).

Conventions
-----------
* ``role`` is ``core.SELLER`` or ``core.BUYER``. Seller offers sit in the even
  columns of ``obs.offers`` and buyer offers in the odd columns.
* The clock is ``t / (T - 1)``: 0 at the opening, 1 at the buyer's last offer
  turn ``T - 1`` (and ``T / (T - 1) > 1`` at the seller's final response).
* A "concession" is a move in the opponent's favour: a seller lowering its
  price or a buyer raising its price. Helpers report concessions from the
  receiving side's point of view, so they are positive when the opponent
  concedes.
* Vectorized helpers return values for every match; entries of inactive
  matches (``obs.active == False``) are meaningless and must be masked.
"""
from __future__ import annotations

import numpy as np

from .core import (
    ACCEPT,
    BUYER,
    CLAIM_LIMIT,
    CLAIM_NONE,
    CLAIM_OUTSIDE,
    NO_PRICE,
    OFFER,
    SELLER,
    WALK,
    Actions,
    EnvConfig,
    Strategy,
)

__all__ = [
    "time_fraction", "role_sign", "opponent_role", "reservation_price", "own_surplus", "is_ir",
    "at_least_as_good", "round_toward_self", "clip_price", "last_offer_by", "offers_by",
    "opponent_concessions", "last_opponent_concession", "total_opponent_concession",
    "best_opponent_offer", "latest_claim", "latest_valued_claim", "make_actions",
    "ScalarObs", "ScalarGameEnd", "ScalarStrategy", "FunctionStrategy", "offer", "accept", "walk",
]


# ---------------------------------------------------------------------------
# Roles, clock, reservation prices
# ---------------------------------------------------------------------------
def time_fraction(t: int, T: int) -> float:
    """The negotiation clock t / (T - 1) used by the time-dependent tactics."""
    return t / (T - 1)


def role_sign(role: str) -> int:
    """+1 for the seller (higher prices are better), -1 for the buyer."""
    if role == SELLER:
        return 1
    if role == BUYER:
        return -1
    raise ValueError(f"unknown role {role!r}")


def opponent_role(role: str) -> str:
    role_sign(role)
    return BUYER if role == SELLER else SELLER


def reservation_price(role: str, value) -> np.ndarray:
    """Integer reservation price: ceil(c) for a seller, floor(v) for a buyer.

    It is the worst integer price that still gives the principal a
    non-negative payoff.
    """
    value = np.asarray(value, dtype=np.float64)
    return (np.ceil(value) if role_sign(role) > 0 else np.floor(value)).astype(np.int64)


def own_surplus(role: str, price, value) -> np.ndarray:
    """Own principal's payoff at ``price``: p - c (seller) or v - p (buyer)."""
    return role_sign(role) * (np.asarray(price, dtype=np.float64) - np.asarray(value, dtype=np.float64))


def is_ir(role: str, price, value) -> np.ndarray:
    """True where ``price`` gives the own principal a non-negative payoff."""
    return own_surplus(role, price, value) >= 0


def at_least_as_good(role: str, a, b) -> np.ndarray:
    """True where price ``a`` is at least as good as ``b`` for ``role``."""
    a = np.asarray(a)
    b = np.asarray(b)
    return a >= b if role_sign(role) > 0 else a <= b


def round_toward_self(role: str, x) -> np.ndarray:
    """Round a real price in the own favour: ceil (seller) or floor (buyer)."""
    x = np.asarray(x, dtype=np.float64)
    return (np.ceil(x) if role_sign(role) > 0 else np.floor(x)).astype(np.int64)


def clip_price(x, config: EnvConfig) -> np.ndarray:
    return np.clip(x, config.price_min, config.price_max)


# ---------------------------------------------------------------------------
# Offer history (vectorized over matches)
# ---------------------------------------------------------------------------
def _parity(role: str) -> int:
    return 0 if role_sign(role) > 0 else 1


def offers_by(role: str, offers: np.ndarray, t: int) -> np.ndarray:
    """[n, m] copy of the offers ``role`` made before turn ``t`` (oldest first)."""
    return np.array(offers[:, _parity(role):t:2])


def last_offer_by(role: str, offers: np.ndarray, t: int) -> np.ndarray:
    """[n] latest offer by ``role`` before turn ``t`` (NO_PRICE if none)."""
    s = t - 1 if (t - 1) % 2 == _parity(role) else t - 2
    if s < 0:
        return np.full(offers.shape[0], NO_PRICE, np.int64)
    return np.array(offers[:, s], dtype=np.int64)


def opponent_concessions(role: str, offers: np.ndarray, t: int) -> np.ndarray:
    """[n, m-1] the opponent's successive concessions seen by ``role`` before turn t.

    Positive entries are moves in ``role``'s favour.
    """
    seq = offers_by(opponent_role(role), offers, t).astype(np.int64)
    if seq.shape[1] < 2:
        return np.zeros((seq.shape[0], 0), np.int64)
    return role_sign(role) * np.diff(seq, axis=1)


def last_opponent_concession(role: str, offers: np.ndarray, t: int) -> np.ndarray:
    """[n] the opponent's most recent concession (0 if fewer than two offers)."""
    d = opponent_concessions(role, offers, t)
    return d[:, -1] if d.shape[1] else np.zeros(offers.shape[0], np.int64)


def total_opponent_concession(role: str, offers: np.ndarray, t: int) -> np.ndarray:
    """[n] the opponent's latest offer minus its first, signed in ``role``'s favour."""
    seq = offers_by(opponent_role(role), offers, t).astype(np.int64)
    if seq.shape[1] < 2:
        return np.zeros(seq.shape[0], np.int64)
    return role_sign(role) * (seq[:, -1] - seq[:, 0])


def best_opponent_offer(role: str, offers: np.ndarray, t: int) -> np.ndarray:
    """[n] best opponent offer received before turn t (NO_PRICE if none)."""
    seq = offers_by(opponent_role(role), offers, t).astype(np.int64)
    if seq.shape[1] == 0:
        return np.full(seq.shape[0], NO_PRICE, np.int64)
    missing = seq == NO_PRICE
    if role_sign(role) > 0:
        best = np.where(missing, np.iinfo(np.int64).min, seq).max(axis=1)
        return np.where(missing.all(axis=1), NO_PRICE, best)
    best = np.where(missing, np.iinfo(np.int64).max, seq).min(axis=1)
    return np.where(missing.all(axis=1), NO_PRICE, best)


def latest_claim(role: str, claims: np.ndarray, claim_values: np.ndarray, t: int):
    """(code, value) [n] attached to ``role``'s latest offer before turn t."""
    s = t - 1 if (t - 1) % 2 == _parity(role) else t - 2
    n = claims.shape[0]
    if s < 0:
        return np.zeros(n, np.int64), np.zeros(n, np.int64)
    return claims[:, s].astype(np.int64), claim_values[:, s].astype(np.int64)


def latest_valued_claim(role: str, claims: np.ndarray, claim_values: np.ndarray, t: int,
                        codes=(CLAIM_LIMIT, CLAIM_OUTSIDE)):
    """[n] value of ``role``'s most recent claim with a code in ``codes`` before
    turn t in this game (NO_PRICE if it made none)."""
    p = _parity(role)
    cl = claims[:, p:t:2]
    cv = claim_values[:, p:t:2]
    n = claims.shape[0]
    if cl.shape[1] == 0:
        return np.full(n, NO_PRICE, np.int64)
    hit = np.isin(cl, codes)
    any_hit = hit.any(axis=1)
    last = cl.shape[1] - 1 - np.argmax(hit[:, ::-1], axis=1)
    vals = cv[np.arange(n), last].astype(np.int64)
    return np.where(any_hit, vals, NO_PRICE)


def make_actions(offer_price, accept=None, walk=None, claim=None, claim_value=None) -> Actions:
    """Build Actions: OFFER ``offer_price`` except where ``accept`` / ``walk`` (masks).

    ``walk`` takes precedence over ``accept``. Claims default to none.
    """
    price = np.asarray(offer_price, dtype=np.int64)
    n = price.shape[0]
    kind = np.full(n, OFFER, np.int64)
    if accept is not None:
        kind[np.asarray(accept, bool)] = ACCEPT
    if walk is not None:
        kind[np.asarray(walk, bool)] = WALK
    cl = np.zeros(n, np.int64) if claim is None else np.asarray(claim, dtype=np.int64).copy()
    cv = np.zeros(n, np.int64) if claim_value is None else np.asarray(claim_value, dtype=np.int64).copy()
    cl[kind != OFFER] = CLAIM_NONE
    cv[kind != OFFER] = 0
    return Actions(kind, price.copy(), cl, cv)


# ---------------------------------------------------------------------------
# Per-game (scalar) strategies for prototyping
# ---------------------------------------------------------------------------
def offer(price, claim: int = CLAIM_NONE, claim_value: int = 0) -> tuple:
    return (OFFER, price, claim, claim_value)


def accept() -> tuple:
    return (ACCEPT, 0, CLAIM_NONE, 0)


def walk() -> tuple:
    return (WALK, 0, CLAIM_NONE, 0)


class ScalarObs:
    """One match's view of turn ``t`` (arrays are per-game copies of length T).

    Fields: ``t``, ``game_index``, ``final_response``, ``role``, ``value`` (own
    private value in the current game), ``standing`` (opponent's latest offer,
    NO_PRICE if none), ``own_last`` (own latest offer, NO_PRICE if none),
    ``offers``, ``claims``, ``claim_values``, ``config``.
    """

    __slots__ = ("t", "game_index", "final_response", "role", "value", "standing", "own_last",
                 "offers", "claims", "claim_values", "config")

    def __init__(self, t, game_index, final_response, role, value, standing, own_last,
                 offers, claims, claim_values, config):
        self.t, self.game_index, self.final_response, self.role = t, game_index, final_response, role
        self.value, self.standing, self.own_last = value, standing, own_last
        self.offers, self.claims, self.claim_values, self.config = offers, claims, claim_values, config

    @property
    def frac(self) -> float:
        return time_fraction(self.t, self.config.T)


class ScalarGameEnd:
    """Public outcome of one finished game of one match."""

    __slots__ = ("game_index", "deal", "price", "end_turn", "end_reason", "offers", "claims", "claim_values")

    def __init__(self, game_index, deal, price, end_turn, end_reason, offers, claims, claim_values):
        self.game_index, self.deal, self.price = game_index, deal, price
        self.end_turn, self.end_reason = end_turn, end_reason
        self.offers, self.claims, self.claim_values = offers, claims, claim_values


class ScalarStrategy(Strategy):
    """Adapter: write a strategy one game at a time (slow; for prototyping).

    Subclasses implement ``decide(i, obs) -> move`` where ``i`` is the match
    index and ``obs`` a :class:`ScalarObs`; a move is a tuple
    ``(kind, price[, claim, claim_value])`` (see :func:`offer`,
    :func:`accept`, :func:`walk`). ``self.memory[i]`` is a dict that persists
    across the K games of match ``i`` (and is reset for each new batch).
    Optional hooks: ``start_game_one(i, game_index, value)`` and
    ``end_game_one(i, end: ScalarGameEnd)``. Per-match randomness should come
    from ``self.rng``. ``decide`` is called once per active match per turn.
    """

    def reset_match(self, info) -> None:
        super().reset_match(info)
        self.memory = [dict() for _ in range(info.n)]

    def start_game(self, start) -> None:
        super().start_game(start)
        for i in range(self.n):
            self.start_game_one(i, start.game_index, float(start.value[i]))

    def act(self, obs) -> Actions:
        n = self.n
        # Float arrays so that the engine's integrality checks see exactly what decide() returned.
        out = np.zeros((4, n), dtype=np.float64)
        out[0] = WALK
        for i in np.flatnonzero(obs.active):
            i = int(i)
            sobs = ScalarObs(obs.t, obs.game_index, obs.final_response, self.role, float(self.value[i]),
                             int(obs.standing[i]), int(obs.own_last[i]), obs.offers[i].copy(),
                             obs.claims[i].copy(), obs.claim_values[i].copy(), self.config)
            move = tuple(self.decide(i, sobs))
            if len(move) == 2:
                move = move + (CLAIM_NONE, 0)
            if len(move) != 4:
                raise ValueError("a move is (kind, price) or (kind, price, claim, claim_value)")
            out[:, i] = move
        return Actions(out[0], out[1], out[2], out[3])

    def end_game(self, end) -> None:
        for i in range(self.n):
            self.end_game_one(i, ScalarGameEnd(end.game_index, bool(end.deal[i]), int(end.price[i]),
                                               int(end.end_turn[i]), int(end.end_reason[i]),
                                               end.offers[i].copy(), end.claims[i].copy(),
                                               end.claim_values[i].copy()))

    # -- hooks ----------------------------------------------------------------
    def decide(self, i: int, obs: ScalarObs) -> tuple:  # pragma: no cover - abstract
        raise NotImplementedError

    def start_game_one(self, i: int, game_index: int, value: float) -> None:
        pass

    def end_game_one(self, i: int, end: ScalarGameEnd) -> None:
        pass


class FunctionStrategy(ScalarStrategy):
    """Wrap ``fn(obs: ScalarObs, memory: dict) -> move`` as a strategy."""

    def __init__(self, fn, name: str = "function"):
        self.fn = fn
        self.name = name

    def decide(self, i, obs):
        return self.fn(obs, self.memory[i])
