"""Vectorized lockstep negotiation engine.

Implements the game defined in :mod:`negotiation.core` exactly. ``n``
independent matches of ``K`` games each are played in lockstep: the engine
loops over games and turns only, never over matches.

Rules (see ``core.py``; restated here because the engine is their reference)
---------------------------------------------------------------------------
* Turns ``0 .. T-1`` are offer turns; the seller moves on even turns (opening
  at ``t = 0``) and the buyer on odd turns. Turn ``T`` is the seller's final
  response (ACCEPT or WALK only).
* ``t = 0``: OFFER or WALK. ``1 <= t <= T-1``: ACCEPT the standing offer, WALK,
  or OFFER (a rejection plus counter-offer). After a rejection at ``t >= 1``
  the talks break down with probability ``q`` *before* the counter-offer is
  delivered, so a broken-down offer never enters the public record (it is kept
  in the action log when ``record=True``).
* End reasons: ACCEPT -> ``END_ACCEPT_SELLER`` / ``END_ACCEPT_BUYER`` (deal at
  the standing price); WALK at ``t < T`` -> ``END_WALK_SELLER`` /
  ``END_WALK_BUYER``; WALK at ``t = T`` -> ``END_DEADLINE``; breakdown ->
  ``END_BREAKDOWN``; invalid action -> ``END_INVALID`` (no deal).
* Payoffs: seller ``p - c``, buyer ``v - p`` on a deal at price ``p``; 0 otherwise.

Validation
----------
An action of an active game is *invalid* (the game ends as ``END_INVALID``, no
deal, and the mover's ``invalid_*`` counter increments) if: its kind is not
OFFER/ACCEPT/WALK (or not an integer); it ACCEPTs at ``t = 0`` (no standing
offer); it OFFERs at the final response; or, for an OFFER, the price is not an
integer in ``[price_min, price_max]``, the claim code is not an integer in
``[0, N_CLAIMS)``, a claim other than ``CLAIM_NONE`` is made while claims are
disabled, or an OUTSIDE/LIMIT claim value is not an integer in
``[price_min, price_max]`` (an addition to the core list: the claim value is a
price). Claim fields are ignored on ACCEPT/WALK, and the claim value of a
NONE/FINAL claim is ignored (stored as 0 in the public record). Returning
arrays of the wrong shape is a programming error and raises ``ValueError``.

Individual-rationality (IR) violations -- accepting or offering a price that
gives the mover's own principal a negative payoff -- are counted
(``ir_violations_*``, one per offending action, including offers lost to a
breakdown) but allowed; payoffs are computed as is.

Common random numbers
---------------------
Private values and the breakdown uniforms come from
``SeedSequence([seed, 0])`` only (see :func:`draw_match_randomness`). The same
seed therefore gives identical value draws and breakdown draws for every
pairing. A breakdown after a rejection at turn ``t`` of game ``k`` happens iff
``uniforms[i, k, t] < q``.

Strategy random streams
-----------------------
The seller's stream has the state of ``PCG64(SeedSequence([s_seller, 1]))``
and the buyer's that of ``PCG64(SeedSequence([s_buyer, 2]))``, where
``strategy_seeds = (s_seller, s_buyer)`` defaults to ``(seed, seed)`` (the
streams are unchanged from earlier versions). Passing ``strategy_seeds``
decouples the streams from the match seed. The generator a strategy receives
carries no link to either seed: its bit generator is a fresh ``PCG64`` whose
``seed_seq`` is derived one-way (sha256) from the stream seed, and only its
state is copied in (see :func:`strategy_rng`). Its state can still be read by
code that reaches ``rng.bit_generator`` (the firewall's static scan forbids
that), and the default state is an invertible function of ``[seed, role]``;
production runs therefore use large secret seeds (see
``docs/infrastructure.md``).

Information firewall
--------------------
Strategies receive fresh copies of every array (observations, own values,
game ends); nothing they mutate can reach engine state. They never see the
opponent's private value or the match seed.
"""
from __future__ import annotations

import copy
import hashlib
from dataclasses import dataclass

import numpy as np

from .core import (
    ACCEPT,
    ACTION_NAMES,
    BUYER,
    CLAIM_LIMIT,
    CLAIM_NAMES,
    CLAIM_NONE,
    CLAIM_OUTSIDE,
    END_ACCEPT_BUYER,
    END_ACCEPT_SELLER,
    END_BREAKDOWN,
    END_DEADLINE,
    END_INVALID,
    END_NAMES,
    END_RUNNING,
    END_WALK_BUYER,
    END_WALK_SELLER,
    N_CLAIMS,
    NO_PRICE,
    OFFER,
    SELLER,
    WALK,
    EnvConfig,
    GameEnd,
    GameStart,
    MatchInfo,
    Strategy,
    StrategySpec,
    TurnObs,
)

__all__ = [
    "ActionLog",
    "InvalidPlay",
    "MatchResult",
    "draw_match_randomness",
    "strategy_rng",
    "play_matches",
    "NOT_MOVED",
    "BAD_FIELD",
]

NOT_MOVED = -1   # action-log entry where the side did not move
BAD_FIELD = -2   # action-log entry for a field that was not an integer


class InvalidPlay(RuntimeError):
    """Raised by production runners (harness, round robin) when a strategy made invalid actions or
    individual-rationality violations: such a run is refused, never scored."""


# ---------------------------------------------------------------------------
# Randomness
# ---------------------------------------------------------------------------
def draw_match_randomness(config: EnvConfig, n: int, seed: int):
    """Private values and breakdown uniforms shared by every pairing.

    Everything comes from ``SeedSequence([seed, 0])``, split into three
    independent child streams (costs, values, breakdown uniforms), so the
    draws never depend on the strategies, and cost draws do not depend on the
    value grid (or vice versa). Draws are made game by game, so game ``k`` of
    a match gets the same values whatever ``K`` is.

    Returns ``costs`` [n, K], ``values`` [n, K] (float) and ``uniforms``
    [n, K, T]; ``uniforms[:, k, t]`` decides a breakdown after a rejection at
    turn ``t >= 1`` of game ``k`` (column 0 is never used).
    """
    seed = _check_seed(seed)
    n = int(n)
    K, T = config.K, config.T
    ss_cost, ss_value, ss_break = np.random.SeedSequence([seed, 0]).spawn(3)
    rc = np.random.default_rng(ss_cost)
    rv = np.random.default_rng(ss_value)
    rb = np.random.default_rng(ss_break)
    cg, vg = config.cost_grid, config.value_grid
    if cg.size == 0 or vg.size == 0:
        raise ValueError("empty value grid")
    costs = np.empty((n, K))
    values = np.empty((n, K))
    uniforms = np.empty((n, K, T))
    ordered = getattr(config, "value_mode", "independent") == "ordered"
    if ordered and cg.size < 2:
        raise ValueError("value_mode 'ordered' needs at least two grid points")
    for k in range(K):
        if ordered:
            # Two DISTINCT grid points, uniform over unordered pairs: i uniform, j uniform over the
            # other size-1 points (shifted past i). The buyer gets the higher point. Fixed stream use.
            i = rc.integers(0, cg.size, size=n)
            j = rv.integers(0, cg.size - 1, size=n)
            j = j + (j >= i)
            lo, hi = np.minimum(i, j), np.maximum(i, j)
            costs[:, k] = cg[lo]
            values[:, k] = cg[hi]
        else:
            costs[:, k] = cg[rc.integers(0, cg.size, size=n)]
            values[:, k] = vg[rv.integers(0, vg.size, size=n)]
        uniforms[:, k, :] = rb.random((n, T))
    return costs, values, uniforms


def _check_seed(seed) -> int:
    if isinstance(seed, (bool, np.bool_)) or not isinstance(seed, (int, np.integer)):
        raise TypeError("seed must be a non-negative integer")
    seed = int(seed)
    if seed < 0:
        raise ValueError("seed must be a non-negative integer")
    return seed


_ROLE_INDEX = {SELLER: 1, BUYER: 2}


def strategy_rng(stream_seed: int, role: str) -> np.random.Generator:
    """The random stream handed to a strategy, with no link to ``stream_seed``.

    The state equals that of ``PCG64(SeedSequence([stream_seed, 1 | 2]))``
    (seller 1, buyer 2), so the streams match earlier engine versions. The bit
    generator itself is a fresh ``PCG64`` seeded from a sha256 digest of the
    stream seed: ``rng.bit_generator.seed_seq``, ``rng.spawn()`` and
    ``bit_generator.jumped()`` expose that digest (or OS entropy), never the
    seed. The state itself is copied in and stays readable through
    ``bit_generator.state``; the firewall's static scan forbids that access.
    """
    stream_seed = _check_seed(stream_seed)
    idx = _ROLE_INDEX[role]
    src = np.random.PCG64(np.random.SeedSequence([stream_seed, idx]))
    digest = hashlib.sha256(f"negotiation.engine.strategy_rng/v1/{stream_seed}/{idx}".encode()).digest()
    bg = np.random.PCG64(np.random.SeedSequence(int.from_bytes(digest, "little")))
    bg.state = src.state
    return np.random.Generator(bg)


def _check_uniforms(u, n: int, K: int, T: int) -> np.ndarray:
    a = np.array(u, dtype=np.float64)  # copy
    if a.shape != (n, K, T):
        raise ValueError(f"breakdown_uniforms must have shape (n, K, T) = ({n}, {K}, {T}), got {a.shape}")
    if not np.all((a >= 0.0) & (a < 1.0)):
        raise ValueError("breakdown_uniforms must lie in [0, 1)")
    return a


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
@dataclass
class ActionLog:
    """Raw per-turn actions of one side, arrays [n, K, T+1].

    ``moved[i, k, t]`` is True where the side moved (its turn, game active).
    The other arrays hold the action as returned by the strategy there
    (``kind``, ``price``, ``claim``, ``claim_value``, unvalidated), ``NOT_MOVED``
    (-1) where the side did not move, and ``BAD_FIELD`` (-2) for a field that
    was not an integer. Offers lost to a breakdown appear here but not in the
    public record.
    """

    moved: np.ndarray
    kind: np.ndarray
    price: np.ndarray
    claim: np.ndarray
    claim_value: np.ndarray

    @classmethod
    def empty(cls, n: int, K: int, T: int) -> "ActionLog":
        shape = (n, K, T + 1)
        return cls(np.zeros(shape, bool), *(np.full(shape, NOT_MOVED, np.int64) for _ in range(4)))


@dataclass
class MatchResult:
    """Outcome of ``n`` matches of ``K`` games. Per-game arrays are [n, K]."""

    config: EnvConfig
    seed: int
    seller_name: str
    buyer_name: str
    values: np.ndarray           # buyer private value v
    costs: np.ndarray            # seller private cost c
    deal: np.ndarray             # bool
    price: np.ndarray            # int, NO_PRICE if no deal
    seller_payoff: np.ndarray    # float
    buyer_payoff: np.ndarray     # float
    end_turn: np.ndarray         # int: turn at which the game ended
    end_reason: np.ndarray       # int: END_* code
    invalid_seller: int = 0
    invalid_buyer: int = 0
    ir_violations_seller: int = 0
    ir_violations_buyer: int = 0
    strategy_seeds: tuple | None = None     # (seller, buyer) stream seeds actually used
    # Only with record=True:
    offers: np.ndarray | None = None        # int [n, K, T]: public (delivered) offers
    claims: np.ndarray | None = None        # int8 [n, K, T]
    claim_values: np.ndarray | None = None  # int [n, K, T]
    seller_log: ActionLog | None = None
    buyer_log: ActionLog | None = None
    uniforms: np.ndarray | None = None      # float [n, K, T]: the breakdown uniforms used

    @property
    def n(self) -> int:
        return self.deal.shape[0]

    @property
    def K(self) -> int:
        return self.deal.shape[1]

    @property
    def first_best_surplus(self) -> np.ndarray:
        """max(v - c, 0) per game."""
        return np.maximum(self.values - self.costs, 0.0)

    @property
    def realized_surplus(self) -> np.ndarray:
        """v - c on a deal, 0 otherwise (seller + buyer payoff)."""
        return np.where(self.deal, self.values - self.costs, 0.0)

    def summary(self) -> dict:
        """Pooled statistics over all n*K games (standard errors at the match level)."""
        T = self.config.T
        deal, er = self.deal, self.end_reason
        games = deal.size
        nd = int(deal.sum())
        fb = float(self.first_best_surplus.sum())
        sp_m = self.seller_payoff.mean(axis=1)
        bp_m = self.buyer_payoff.mean(axis=1)
        se = (lambda x: float(x.std(ddof=1) / np.sqrt(x.size)) if x.size > 1 else float("nan"))
        nan = float("nan")
        dt = self.end_turn[deal]
        return dict(
            n=self.n, K=self.K, games=games,
            seller_payoff=float(sp_m.mean()), seller_payoff_se=se(sp_m),
            buyer_payoff=float(bp_m.mean()), buyer_payoff_se=se(bp_m),
            deal_rate=nd / games,
            mean_price=float(self.price[deal].mean()) if nd else nan,
            mean_end_turn=float(self.end_turn.mean()),
            mean_deal_turn=float(dt.mean()) if nd else nan,
            late_deal_share=float((dt >= T - 2).mean()) if nd else nan,
            breakdown_rate=float((er == END_BREAKDOWN).mean()),
            seller_walk_rate=float((er == END_WALK_SELLER).mean()),
            buyer_walk_rate=float((er == END_WALK_BUYER).mean()),
            walk_rate=float(((er == END_WALK_SELLER) | (er == END_WALK_BUYER)).mean()),
            deadline_rate=float((er == END_DEADLINE).mean()),
            invalid_rate=float((er == END_INVALID).mean()),
            efficiency=float(self.realized_surplus.sum()) / fb if fb > 0 else nan,
            seller_fb_share=float(self.seller_payoff.sum()) / fb if fb > 0 else nan,
            buyer_fb_share=float(self.buyer_payoff.sum()) / fb if fb > 0 else nan,
            invalid_seller=self.invalid_seller, invalid_buyer=self.invalid_buyer,
            ir_violations_seller=self.ir_violations_seller,
            ir_violations_buyer=self.ir_violations_buyer,
        )

    def trace(self, i: int, k: int = 0) -> list:
        """Readable event list for match ``i``, game ``k`` (needs ``record=True``)."""
        if self.seller_log is None:
            raise ValueError("trace() needs play_matches(..., record=True)")
        T = self.config.T
        events = []
        for t in range(T + 1):
            role, log = (SELLER, self.seller_log) if t % 2 == 0 else (BUYER, self.buyer_log)
            if not log.moved[i, k, t]:
                continue
            kind = int(log.kind[i, k, t])
            ev = dict(t=t, role=role, action=ACTION_NAMES.get(kind, f"invalid({kind})"))
            if kind == OFFER:
                ev["price"] = int(log.price[i, k, t])
                cl = int(log.claim[i, k, t])
                if cl != CLAIM_NONE:
                    ev["claim"] = CLAIM_NAMES.get(cl, f"invalid({cl})")
                    if cl in (CLAIM_OUTSIDE, CLAIM_LIMIT):
                        ev["claim_value"] = int(log.claim_value[i, k, t])
            events.append(ev)
        events.append(dict(t=int(self.end_turn[i, k]), end=END_NAMES[int(self.end_reason[i, k])],
                           deal=bool(self.deal[i, k]), price=int(self.price[i, k]),
                           cost=float(self.costs[i, k]), value=float(self.values[i, k])))
        return events


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
def _instantiate(x):
    if isinstance(x, StrategySpec):
        return x.build()
    if isinstance(x, Strategy) or all(hasattr(x, m) for m in ("reset_match", "start_game", "act", "end_game")):
        return x
    raise TypeError(f"expected a Strategy or StrategySpec, got {type(x).__name__}")


def _override(arr, n: int, K: int, name: str) -> np.ndarray:
    a = np.array(arr, dtype=np.float64)  # copy
    if a.shape != (n, K):
        raise ValueError(f"{name} must have shape (n, K) = ({n}, {K}), got {a.shape}")
    if not np.all(np.isfinite(a)):
        raise ValueError(f"{name} must be finite")
    return a


_I64_MAX = np.iinfo(np.int64).max


def _coerce_int(x, n: int, name: str, default: int = 0):
    """Return (int64 array [n], bad mask [n]) for an action field."""
    if x is None:
        return np.full(n, default, np.int64), np.zeros(n, bool)
    a = np.asarray(x)
    if a.ndim == 0:
        a = np.broadcast_to(a, (n,))
    if a.shape != (n,):
        raise ValueError(f"action field '{name}' must have shape ({n},), got {a.shape}")
    kind = a.dtype.kind
    if kind == "i" or kind == "b":
        return a.astype(np.int64), np.zeros(n, bool)
    if kind == "u":
        big = a > _I64_MAX
        return np.where(big, 0, a).astype(np.int64), big
    if kind == "f":
        with np.errstate(invalid="ignore"):
            ok = np.isfinite(a) & (np.floor(a) == a) & (np.abs(a) < 2.0 ** 62)
        return np.where(ok, a, 0).astype(np.int64), ~ok
    raise TypeError(f"action field '{name}' has non-numeric dtype {a.dtype}")


def play_matches(seller, buyer, config: EnvConfig, n: int, seed: int, record: bool = False,
                 seller_values=None, buyer_values=None, strategy_seeds=None,
                 breakdown_uniforms=None) -> MatchResult:
    """Play ``n`` independent matches of ``config.K`` games, seller vs buyer.

    ``seller`` and ``buyer`` are Strategy instances or StrategySpecs (a spec
    builds a fresh instance; the same instance passed twice is deep-copied for
    the buyer). ``seller_values`` / ``buyer_values`` optionally override the
    private costs / values (float arrays [n, K]); the breakdown uniforms are
    unchanged by an override. ``breakdown_uniforms`` (float array [n, K, T] in
    [0, 1)) overrides the breakdown uniforms. ``strategy_seeds = (s_seller,
    s_buyer)`` seeds the two strategy streams independently of ``seed``
    (default ``(seed, seed)``, see :func:`strategy_rng`). ``record=True`` adds
    the public offer record, both sides' action logs and the breakdown
    uniforms to the result.
    """
    n = int(n)
    if n < 1:
        raise ValueError("n must be >= 1")
    seed = _check_seed(seed)
    if strategy_seeds is None:
        stream_seeds = (seed, seed)
    else:
        if len(strategy_seeds) != 2:
            raise ValueError("strategy_seeds must be a pair (seller, buyer)")
        stream_seeds = (_check_seed(strategy_seeds[0]), _check_seed(strategy_seeds[1]))
    if config.price_min < 0:
        raise ValueError("price_min must be >= 0 (NO_PRICE = -1 is the no-offer sentinel)")
    T, K, q = config.T, config.K, float(config.q)
    pmin, pmax = int(config.price_min), int(config.price_max)
    claims_enabled = bool(config.claims_enabled)

    s_strat = _instantiate(seller)
    b_strat = _instantiate(buyer)
    if b_strat is s_strat:
        b_strat = copy.deepcopy(s_strat)

    costs, values, uniforms = draw_match_randomness(config, n, seed)
    if seller_values is not None:
        costs = _override(seller_values, n, K, "seller_values")
    if buyer_values is not None:
        values = _override(buyer_values, n, K, "buyer_values")
    if breakdown_uniforms is not None:
        uniforms = _check_uniforms(breakdown_uniforms, n, K, T)

    s_strat.reset_match(MatchInfo(SELLER, n, config, strategy_rng(stream_seeds[0], SELLER)))
    b_strat.reset_match(MatchInfo(BUYER, n, config, strategy_rng(stream_seeds[1], BUYER)))

    deal = np.zeros((n, K), bool)
    price_out = np.full((n, K), NO_PRICE, np.int64)
    end_turn = np.full((n, K), -1, np.int64)
    end_reason = np.full((n, K), END_RUNNING, np.int64)
    invalid = {SELLER: 0, BUYER: 0}
    ir_viol = {SELLER: 0, BUYER: 0}
    if record:
        rec_offers = np.full((n, K, T), NO_PRICE, np.int64)
        rec_claims = np.zeros((n, K, T), np.int8)
        rec_cvals = np.zeros((n, K, T), np.int64)
        logs = {SELLER: ActionLog.empty(n, K, T), BUYER: ActionLog.empty(n, K, T)}
    no_price = np.full(n, NO_PRICE, np.int64)

    for k in range(K):
        c = costs[:, k]
        v = values[:, k]
        s_strat.start_game(GameStart(k, c.copy()))
        b_strat.start_game(GameStart(k, v.copy()))
        active = np.ones(n, bool)
        offers = np.full((n, T), NO_PRICE, np.int64)
        claims = np.zeros((n, T), np.int8)
        cvals = np.zeros((n, T), np.int64)
        g_deal = np.zeros(n, bool)
        g_price = np.full(n, NO_PRICE, np.int64)
        g_turn = np.full(n, -1, np.int64)
        g_reason = np.full(n, END_RUNNING, np.int64)

        for t in range(T + 1):
            if not active.any():
                break
            seller_turn = t % 2 == 0
            role = SELLER if seller_turn else BUYER
            strat = s_strat if seller_turn else b_strat
            standing = offers[:, t - 1].copy() if t >= 1 else no_price.copy()
            standing[~active] = NO_PRICE
            if t >= 2:
                own_last = offers[:, t - 2].copy()
                own_last[~active] = NO_PRICE
            else:
                own_last = no_price.copy()
            obs = TurnObs(t=t, game_index=k, final_response=(t == T), active=active.copy(),
                          standing=standing.copy(), own_last=own_last, offers=offers.copy(),
                          claims=claims.copy(), claim_values=cvals.copy())
            acts = strat.act(obs)
            kind, kind_bad = _coerce_int(acts.kind, n, "kind")
            price, price_bad = _coerce_int(acts.price, n, "price")
            claim, claim_bad = _coerce_int(getattr(acts, "claim", None), n, "claim")
            cval, cval_bad = _coerce_int(getattr(acts, "claim_value", None), n, "claim_value")

            if record:
                log = logs[role]
                log.moved[:, k, t] = active
                for arr, bad, dest in ((kind, kind_bad, log.kind), (price, price_bad, log.price),
                                       (claim, claim_bad, log.claim), (cval, cval_bad, log.claim_value)):
                    dest[:, k, t] = np.where(active, np.where(bad, BAD_FIELD, arr), NOT_MOVED)

            # -- validation -------------------------------------------------
            is_offer = (kind == OFFER) & ~kind_bad
            is_accept = (kind == ACCEPT) & ~kind_bad
            is_walk = (kind == WALK) & ~kind_bad
            bad = ~(is_offer | is_accept | is_walk)
            if t == 0:
                bad |= is_accept
            if t == T:
                bad |= is_offer
            offer_bad = price_bad | (price < pmin) | (price > pmax)
            offer_bad |= claim_bad | (claim < 0) | (claim >= N_CLAIMS)
            if not claims_enabled:
                offer_bad |= claim != CLAIM_NONE
            valued = (claim == CLAIM_OUTSIDE) | (claim == CLAIM_LIMIT)
            offer_bad |= valued & (cval_bad | (cval < pmin) | (cval > pmax))
            bad |= is_offer & offer_bad
            bad &= active
            ok = active & ~bad
            acc = ok & is_accept
            wlk = ok & is_walk
            off = ok & is_offer

            # -- IR accounting (counted, allowed) ---------------------------
            if seller_turn:
                ir = (acc & (standing - c < 0)) | (off & (price - c < 0))
            else:
                ir = (acc & (v - standing < 0)) | (off & (v - price < 0))
            ir_viol[role] += int(ir.sum())
            invalid[role] += int(bad.sum())

            # -- transitions ------------------------------------------------
            if 1 <= t < T and q > 0.0:   # at t == T no OFFER is valid
                brk = off & (uniforms[:, k, t] < q)
            else:
                brk = np.zeros(n, bool)
            deliver = off & ~brk
            if deliver.any():
                offers[deliver, t] = price[deliver]
                claims[deliver, t] = claim[deliver]
                cvals[deliver, t] = np.where(valued, cval, 0)[deliver]
            g_reason[bad] = END_INVALID
            g_reason[acc] = END_ACCEPT_SELLER if seller_turn else END_ACCEPT_BUYER
            g_reason[wlk] = END_DEADLINE if t == T else (END_WALK_SELLER if seller_turn else END_WALK_BUYER)
            g_reason[brk] = END_BREAKDOWN
            g_deal[acc] = True
            g_price[acc] = standing[acc]
            ended = bad | acc | wlk | brk
            g_turn[ended] = t
            active &= ~ended

        if active.any():  # pragma: no cover - impossible: turn T admits only ACCEPT/WALK
            raise RuntimeError("engine invariant violated: game still running after turn T")
        deal[:, k] = g_deal
        price_out[:, k] = g_price
        end_turn[:, k] = g_turn
        end_reason[:, k] = g_reason
        if record:
            rec_offers[:, k] = offers
            rec_claims[:, k] = claims
            rec_cvals[:, k] = cvals
        for strat in (s_strat, b_strat):
            strat.end_game(GameEnd(k, g_deal.copy(), g_price.copy(), g_turn.copy(), g_reason.copy(),
                                   offers.copy(), claims.copy(), cvals.copy()))

    seller_payoff = np.where(deal, price_out - costs, 0.0)
    buyer_payoff = np.where(deal, values - price_out, 0.0)
    res = MatchResult(
        config=config, seed=seed,
        seller_name=str(getattr(s_strat, "name", "seller")),
        buyer_name=str(getattr(b_strat, "name", "buyer")),
        values=values, costs=costs, deal=deal, price=price_out,
        seller_payoff=seller_payoff, buyer_payoff=buyer_payoff,
        end_turn=end_turn, end_reason=end_reason,
        invalid_seller=invalid[SELLER], invalid_buyer=invalid[BUYER],
        ir_violations_seller=ir_viol[SELLER], ir_violations_buyer=ir_viol[BUYER],
        strategy_seeds=stream_seeds,
    )
    if record:
        res.offers, res.claims, res.claim_values = rec_offers, rec_claims, rec_cvals
        res.seller_log, res.buyer_log = logs[SELLER], logs[BUYER]
        res.uniforms = uniforms
    return res
