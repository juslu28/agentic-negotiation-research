"""Common haggling tactics (iteration 2, design section 2.1): twelve families, as code.

This file is a single-file strategy module: it imports only numpy and ``negotiation.core`` /
``negotiation.strategy_utils`` and passes the static scan of ``negotiation.firewall``. Each class
docstring is the plain-language description used on the website; the technical conventions are
here.

Conventions (shared by every family)
------------------------------------
* **Limit** ``r``: the worst whole price that still gives a non-negative payoff, ``ceil(c)`` for a
  seller and ``floor(v)`` for a buyer. **Extreme** ``E``: ``price_max`` for a seller, ``price_min``
  for a buyer.
* **Own range**: the prices between the limit and the extreme. A *fraction* parameter is a position
  in the own range: ``pos(f) = r + f * (E - r)``, so 0 is the limit and 1 the extreme. Fractions
  therefore mean the same thing on any price scale and are always individually rational.
* **Points** parameters (margins, delta, gaps, steps) are whole price points of the config.
* **Round clock**: each side makes ``m = T // 2`` offers (5 in E2). The ``k``-th own offer
  (``k = t // 2``) has clock ``tau = k / (m - 1)``, 0 at the first offer and 1 at the last (``tau = 1``
  if ``m = 1``). Both roles thus reach their schedule's end at their own last offer.
* Prices are rounded in the own favour (ceil for a seller, floor for a buyer), clipped to
  ``[price_min, price_max]``, and never worse than the limit: every tactic is individually
  rational and valid on any ``EnvConfig``.
* **Walking** (design amendment A1): a tactic walks only when it cannot make an individually rational
  move, i.e. when no whole price in range is at least as good as its limit. Otherwise it never walks.
* **Acceptance**: unless a family says otherwise, a tactic accepts a standing offer that is at least
  as good as the offer it would make now (AC_next). At the seller's final response (turn ``T``) the
  alternative is no deal, so the conceding families accept any offer that makes a profit (at least
  as good as the limit); margins bound their *offers* only. The two firm families hold to their
  price at the end too: the Hardliner (its demand) and the Straight Shooter (the ask it would make
  next). This matches iteration 1's baselines and makes the conceders open to a last-offer ultimatum,
  as real conceders are.
* Deterministic: no tactic draws random numbers. Claims are never made and are ignored.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import (
    last_opponent_concession,
    make_actions,
    offers_by,
    opponent_role,
    reservation_price,
)

__all__ = ["Tactic", "Holdout", "AnchorSplit", "Split", "Steady", "Boulware", "Conceder", "TitForTat",
           "Nibbler", "Hardliner", "Fair", "Rusher", "Pushover", "FAMILY_CLASSES"]


def _snap(x):
    """Remove floating-point dust so that rounding in the own favour is exact on whole numbers."""
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class Tactic(Strategy):
    """Shared machinery. Subclasses set ``family``, ``plain_name`` and ``PARAMS`` and implement
    ``next_offer``; they may override ``accepts`` and ``final_threshold``.

    ``PARAMS``: the public parameter ranges, a tuple of ``(name, lo, hi, kind)`` with kind ``int``
    (whole numbers lo..hi), ``float`` (uniform), ``log`` (log-uniform) or ``choice`` (``lo`` is the
    tuple of options, ``hi`` is None).
    """

    family = "tactic"
    plain_name = "Tactic"
    PARAMS = ()

    # -- lifecycle ---------------------------------------------------------
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.r = reservation_price(self.role, self.value)
        self.E = cfg.price_max if self.seller else cfg.price_min
        self.m = cfg.T // 2
        # No whole price in range is individually rational: the only valid IR move is to walk.
        self.hopeless = (self.r > cfg.price_max) if self.seller else (self.r < cfg.price_min)
        self.floor = self.r.copy()
        self.setup()

    def setup(self) -> None:
        """Per-game precomputation (after ``r``, ``E``, ``m`` are set)."""

    # -- helpers -----------------------------------------------------------
    def better(self, a, b):
        """True where price a is at least as good as b for this side."""
        return self.s * (np.asarray(a) - np.asarray(b)) >= 0

    def better_of(self, a, b):
        return np.maximum(a, b) if self.seller else np.minimum(a, b)

    def pos(self, f):
        """Position f of the own range (0 = limit, 1 = extreme), as a float."""
        return self.r + np.asarray(f, dtype=np.float64) * (self.E - self.r)

    def tau(self, k: int) -> float:
        return 1.0 if self.m <= 1 else min(1.0, k / (self.m - 1))

    def price(self, x):
        """Round in the own favour, never worse than the limit, clipped to the price range."""
        x = _snap(x)
        p = (np.ceil(x) if self.seller else np.floor(x)).astype(np.int64)
        p = self.better_of(p, self.r)
        return np.clip(p, self.config.price_min, self.config.price_max).astype(np.int64)

    def ir(self, p):
        return (np.asarray(p) != NO_PRICE) & self.better(p, self.r)

    # -- policy hooks --------------------------------------------------------
    def next_offer(self, obs):  # pragma: no cover - abstract
        raise NotImplementedError

    def accepts(self, obs, my):
        """AC_next: the standing offer is at least as good as the counter-offer ``my``."""
        return self.better(obs.standing, my)

    def final_threshold(self, obs):
        """Seller's final response: accept offers at least as good as this (default: the limit)."""
        return self.r

    # -- the move ------------------------------------------------------------
    def act(self, obs):
        n = self.n
        has = obs.standing != NO_PRICE
        if obs.final_response:
            acc = has & self.ir(obs.standing) & self.better(obs.standing, self.final_threshold(obs)) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        my = self.next_offer(obs)
        acc = has & self.ir(obs.standing) & self.accepts(obs, my) & ~self.hopeless
        return make_actions(my, accept=acc, walk=self.hopeless)


# ---------------------------------------------------------------------------
# 1. holdout
# ---------------------------------------------------------------------------
class Holdout(Tactic):
    """Last-Minute Ultimatum: give nothing away until the last offer, then make one take-it-or-leave-it offer.

    As a buyer, it offers the lowest possible price in every round but the last. With its last offer
    it bids the seller's latest asking price minus a few points (delta), or its own limit if that is
    lower.

    As a seller, it asks the highest possible price in every round but the last. With its last offer
    it asks the buyer's latest bid plus delta, or its own limit if that is higher.

    Accepting: before its last offer it takes an offer only if the offer is at least as good as the
    ultimatum it would make in reply (with delta above zero, practically never). As a seller, at the
    very end it accepts any final bid that makes it a profit.

    Settings: delta, how many points the ultimatum asks beyond the other side's last price (0 to 20).
    """

    family = "holdout"
    plain_name = "Last-Minute Ultimatum"
    PARAMS = (("delta", 0, 20, "int"),)

    def __init__(self, delta: int = 6):
        if int(delta) != delta or delta < 0:
            raise ValueError("delta must be a non-negative integer")
        self.delta = int(delta)

    def tioli(self, standing):
        """The ultimatum against the opponent's latest price (the extreme if it has made none)."""
        cfg = self.config
        x = np.clip(self.better_of(standing + self.s * self.delta, self.r), cfg.price_min, cfg.price_max)
        return np.where(standing != NO_PRICE, x, self.E).astype(np.int64)

    def act(self, obs):
        if obs.final_response:
            return super().act(obs)
        n = self.n
        last = self.config.T - 2 if self.seller else self.config.T - 1
        tio = self.tioli(obs.standing)
        if obs.t == last:
            return make_actions(tio, walk=self.hopeless)
        has = obs.standing != NO_PRICE
        acc = has & self.ir(obs.standing) & self.better(obs.standing, tio) & ~self.hopeless
        return make_actions(np.full(n, self.E, np.int64), accept=acc, walk=self.hopeless)


# ---------------------------------------------------------------------------
# 2-3. anchor_split, split (and the nibbler's base)
# ---------------------------------------------------------------------------
class _Splitter(Tactic):
    """Opens at ``pos(opening)``, then offers the midpoint of its own last offer and the standing
    offer (rounded in its favour). Accepts an offer within ``accept_gap`` points of its counter.
    Floor: the limit (final response: any IR offer)."""

    def __init__(self, accept_gap: int = 1):
        if int(accept_gap) != accept_gap or accept_gap < 0:
            raise ValueError("accept_gap must be a non-negative integer")
        self.accept_gap = int(accept_gap)

    def opening(self):  # pragma: no cover - abstract
        raise NotImplementedError

    def next_offer(self, obs):
        if obs.t // 2 == 0:                       # own opening offer
            return self.price(self.pos(self.opening()))
        own = np.where(obs.own_last != NO_PRICE, obs.own_last, self.E).astype(np.float64)
        stand = np.where(obs.standing != NO_PRICE, obs.standing, own).astype(np.float64)
        return self.price((own + stand) / 2.0)

    def accepts(self, obs, my):
        return self.better(obs.standing + self.s * self.accept_gap, my)


class AnchorSplit(_Splitter):
    """Lowballer / Highballer: open with an extreme price, then meet halfway.

    As a buyer, it opens with a very low bid, close to the bottom of the price range. As a seller, it
    opens with a very high ask, close to the top. After that, each new offer is the midpoint between
    its own last offer and the other side's latest offer.

    Accepting: it takes an offer that is within a few points (the accept gap) of the midpoint it would
    offer next. As a seller, at the very end it accepts any final bid that makes it a profit.

    Settings: anchor, how far from the extreme it opens, as a share of the distance between the
    extreme and its own limit (0 to 0.3); accept gap (0 to 5 points).
    """

    family = "anchor_split"
    plain_name = "Lowballer / Highballer"
    PARAMS = (("anchor", 0.0, 0.3, "float"), ("accept_gap", 0, 5, "int"))

    def __init__(self, anchor: float = 0.1, accept_gap: int = 1):
        super().__init__(accept_gap)
        if not 0.0 <= anchor <= 1.0:
            raise ValueError("anchor must be in [0, 1]")
        self.anchor = float(anchor)

    def opening(self):
        return 1.0 - self.anchor


class Split(_Splitter):
    """Split the Difference: open moderately, then always offer the midpoint.

    As a buyer, it opens with a moderate bid, part of the way between the bottom of the price range
    and its own limit. As a seller, it opens with a moderate ask, part of the way between its limit and
    the top of the range. After that, each new offer is the midpoint between its own last offer and
    the other side's latest offer.

    Accepting: it takes an offer that is within a few points (the accept gap) of the midpoint it would
    offer next. As a seller, at the very end it accepts any final bid that makes it a profit.

    Settings: opening position, where it opens between its limit (0) and the extreme price (1)
    (0.3 to 0.7); accept gap (0 to 5 points).
    """

    family = "split"
    plain_name = "Split the Difference"
    PARAMS = (("open_frac", 0.3, 0.7, "float"), ("accept_gap", 0, 5, "int"))

    def __init__(self, open_frac: float = 0.5, accept_gap: int = 1):
        super().__init__(accept_gap)
        if not 0.0 <= open_frac <= 1.0:
            raise ValueError("open_frac must be in [0, 1]")
        self.open_frac = float(open_frac)

    def opening(self):
        return self.open_frac


# ---------------------------------------------------------------------------
# 4-6, 12. time-dependent concession: steady, boulware, conceder, pushover
# ---------------------------------------------------------------------------
class _Concession(Tactic):
    """Offer at own offer k: ``A + (F - A) * tau_k ** (1 / psi)``, where the opening ``A = pos(open_frac)``
    and the floor ``F`` = limit + margin (clipped to the range; ``A`` is never worse than ``F``)."""

    def _init(self, open_frac: float, psi: float, margin: int):
        if not 0.0 <= open_frac <= 1.0:
            raise ValueError("open_frac must be in [0, 1]")
        if psi <= 0:
            raise ValueError("psi must be > 0")
        if int(margin) != margin or margin < 0:
            raise ValueError("margin must be a non-negative integer")
        self.open_frac, self.psi, self.margin = float(open_frac), float(psi), int(margin)

    def setup(self):
        cfg = self.config
        self.F = np.clip(self.r + self.s * self.margin, cfg.price_min, cfg.price_max).astype(np.float64)
        self.A = self.better_of(self.pos(self.open_frac), self.F)
        self.floor = self.price(self.F)

    def schedule(self, k: int):
        return self.price(self.A + (self.F - self.A) * self.tau(k) ** (1.0 / self.psi))

    def next_offer(self, obs):
        return self.schedule(obs.t // 2)


class Steady(_Concession):
    """Steady Conceder: give up the same amount every round, reaching a little above the limit at the end.

    As a seller, it opens high and lowers its ask by equal steps each round, so that its last ask is
    its own limit plus a small margin. As a buyer, it opens low and raises its bid by equal steps up
    to its limit minus the margin.

    Accepting: it takes any offer at least as good as the offer it would make now. As a seller, at the
    very end it accepts any final bid that makes it a profit.

    Settings: opening position between its limit (0) and the extreme price (1) (0.6 to 1); margin,
    the points it keeps above its limit (0 to 15).
    """

    family = "steady"
    plain_name = "Steady Conceder"
    PARAMS = (("open_frac", 0.6, 1.0, "float"), ("margin", 0, 15, "int"))

    def __init__(self, open_frac: float = 0.8, margin: int = 5):
        self._init(open_frac, 1.0, margin)


class Boulware(_Concession):
    """Slow Conceder: hold firm near the opening and give ground only near the deadline.

    As a seller, it opens at the highest possible price and barely lowers its ask in the early
    rounds, then drops quickly in the last rounds to its limit plus a margin. As a buyer, it opens at
    the lowest possible price and raises its bid the same way.

    Accepting: it takes any offer at least as good as the offer it would make now. As a seller, at the
    very end it accepts any final bid that makes it a profit.

    Settings: psi, how stubborn it is early on (0.1 to 0.5; smaller is more stubborn); margin, the
    points it keeps above its limit (0 to 15).
    """

    family = "boulware"
    plain_name = "Slow Conceder"
    PARAMS = (("psi", 0.1, 0.5, "log"), ("margin", 0, 15, "int"))

    def __init__(self, psi: float = 0.25, margin: int = 5):
        self._init(1.0, psi, margin)


class Conceder(_Concession):
    """Quick Conceder: give most of the ground in the first rounds.

    As a seller, it opens at the highest possible price, then lowers its ask fast in the early rounds
    and slowly afterwards, ending at its limit plus a margin. As a buyer, it opens at the lowest
    possible price and raises its bid the same way.

    Accepting: it takes any offer at least as good as the offer it would make now. As a seller, at the
    very end it accepts any final bid that makes it a profit.

    Settings: psi, how fast it gives ground (2 to 8; larger is faster); margin, the points it keeps
    above its limit (0 to 15).
    """

    family = "conceder"
    plain_name = "Quick Conceder"
    PARAMS = (("psi", 2.0, 8.0, "log"), ("margin", 0, 15, "int"))

    def __init__(self, psi: float = 4.0, margin: int = 5):
        self._init(1.0, psi, margin)


class Pushover(_Concession):
    """Pushover: take the first offer that makes any profit; otherwise give ground fast.

    As a seller, it opens at the highest possible price and lowers its ask quickly toward its limit.
    As a buyer, it opens at the lowest possible price and raises its bid quickly toward its limit.

    Accepting: it takes any offer that does not lose it money, at once.

    Settings: psi, how fast it gives ground (3 to 10; larger is faster).
    """

    family = "pushover"
    plain_name = "Pushover"
    PARAMS = (("psi", 3.0, 10.0, "log"),)

    def __init__(self, psi: float = 5.0):
        self._init(1.0, psi, 0)

    def accepts(self, obs, my):
        return self.ir(obs.standing)


# ---------------------------------------------------------------------------
# 7. tft
# ---------------------------------------------------------------------------
class TitForTat(Tactic):
    """Tit-for-Tat: give ground exactly as fast as the other side does.

    It opens at the extreme price: the highest as a seller, the lowest as a buyer. Its first
    counter-offer gives up a small share of the gap between the two offers, as a goodwill gesture.
    After that it copies the other side's last move: in "absolute" mode it gives up as many points as
    the other side just gave up; in "relative" mode it gives up the same share of the remaining gap.
    If the other side backs off, it backs off too. It never goes beyond its own limit.

    Accepting: it takes any offer at least as good as the offer it would make now. As a seller, at the
    very end it accepts any final bid that makes it a profit.

    Settings: mode (absolute or relative); initial share, the goodwill share of the gap in its first
    counter-offer (0.05 to 0.3).
    """

    family = "tft"
    plain_name = "Tit-for-Tat"
    PARAMS = (("mode", ("absolute", "relative"), None, "choice"), ("initial_frac", 0.05, 0.3, "float"))

    def __init__(self, mode: str = "absolute", initial_frac: float = 0.1):
        if mode not in ("absolute", "relative"):
            raise ValueError("mode must be 'absolute' or 'relative'")
        if not 0.0 <= initial_frac <= 1.0:
            raise ValueError("initial_frac must be in [0, 1]")
        self.mode, self.initial_frac = mode, float(initial_frac)

    def next_offer(self, obs):
        t, s = obs.t, self.s
        if t // 2 == 0:
            return self.price(np.full(self.n, float(self.E)))
        own = np.where(obs.own_last != NO_PRICE, obs.own_last, self.E).astype(np.float64)
        stand = np.where(obs.standing != NO_PRICE, obs.standing, own).astype(np.float64)
        gap_now = s * (own - stand)
        opp = offers_by(opponent_role(self.role), obs.offers, t)
        if opp.shape[1] < 2:
            step = self.initial_frac * np.maximum(gap_now, 0.0)
        elif self.mode == "absolute":
            step = last_opponent_concession(self.role, obs.offers, t).astype(np.float64)
        else:
            prev = opp[:, -2].astype(np.float64)
            gap_before = np.maximum(s * (own - prev), 1.0)
            step = np.clip(s * (stand - prev) / gap_before, -1.0, 1.0) * gap_now
        lo, hi = np.minimum(self.r, self.E), np.maximum(self.r, self.E)
        return self.price(np.clip(own - s * step, lo, hi))


# ---------------------------------------------------------------------------
# 8. nibbler
# ---------------------------------------------------------------------------
class Nibbler(Split):
    """Nibbler: make reasonable offers, but when a deal is close, always ask for a little more.

    It opens moderately and then offers the midpoint between its own last offer and the other side's
    latest offer, like Split the Difference. But whenever the other side's offer comes within a few
    points (the near gap) of what it would offer, or beats it, it does not accept: it replies with the
    other side's price plus a small nibble (as a seller) or minus a small nibble (as a buyer).

    Accepting: it takes an offer only when the other side meets its own last price in full. As a
    seller, at the very end it accepts any final bid that makes it a profit.

    Settings: opening position between its limit (0) and the extreme price (1) (0.3 to 0.7); nibble,
    the extra points it asks for (1 to 5); near gap, how close counts as nearly agreed (0 to 5 points).
    """

    family = "nibbler"
    plain_name = "Nibbler"
    PARAMS = (("open_frac", 0.3, 0.7, "float"), ("nibble", 1, 5, "int"), ("accept_gap", 0, 5, "int"))

    def __init__(self, open_frac: float = 0.5, nibble: int = 2, accept_gap: int = 2):
        super().__init__(open_frac, accept_gap)
        if int(nibble) != nibble or nibble < 1:
            raise ValueError("nibble must be a positive integer")
        self.nibble = int(nibble)

    def next_offer(self, obs):
        q = super().next_offer(obs)
        has = obs.standing != NO_PRICE
        near = has & self.better(obs.standing + self.s * self.accept_gap, q)
        return np.where(near, self.price(obs.standing + self.s * self.nibble), q).astype(np.int64)

    def accepts(self, obs, my):
        return (obs.own_last != NO_PRICE) & self.better(obs.standing, obs.own_last)


# ---------------------------------------------------------------------------
# 9. hardliner
# ---------------------------------------------------------------------------
class Hardliner(Tactic):
    """Hardliner: name one price and never move.

    As a seller, it asks its limit plus a fixed margin in every round. As a buyer, it bids its limit
    minus the margin in every round.

    Accepting: it takes only offers at least as good as its own price, also at the very end.

    Settings: margin, the points it demands beyond its limit (10 to 40).
    """

    family = "hardliner"
    plain_name = "Hardliner"
    PARAMS = (("margin", 10, 40, "int"),)

    def __init__(self, margin: int = 25):
        if int(margin) != margin or margin < 0:
            raise ValueError("margin must be a non-negative integer")
        self.margin = int(margin)

    def setup(self):
        self.floor = self.price(self.r + self.s * self.margin)

    def final_threshold(self, obs):
        return self.floor

    def next_offer(self, obs):
        return self.floor


# ---------------------------------------------------------------------------
# 10. fair
# ---------------------------------------------------------------------------
class Fair(Tactic):
    """Straight Shooter: name a fair price and barely move from it.

    Its fair price is halfway between its own value and the value it expects the other side to have.
    As a seller, it asks that price and lowers its ask by a step of a few points (or none) each round.
    As a buyer, it bids that price and raises its bid by the step each round. It never goes past its
    own limit.

    Accepting: it takes any offer at least as good as the offer it would make now. As a seller, at the
    very end it accepts any final bid at least as good as the ask it would make next.

    Settings: step, the points it gives up per round (0 to 3).
    """

    family = "fair"
    plain_name = "Straight Shooter"
    PARAMS = (("step", 0, 3, "int"),)

    def __init__(self, step: int = 1):
        if int(step) != step or step < 0:
            raise ValueError("step must be a non-negative integer")
        self.step = int(step)

    def expected_other(self):
        """The prior mean of the other side's value given the own value (public prior)."""
        cfg = self.config
        x = np.asarray(self.value, dtype=np.float64)
        if cfg.value_mode == "ordered":
            g = np.sort(cfg.cost_grid)
            csum = np.concatenate([[0.0], np.cumsum(g)])
            if self.seller:     # the buyer holds the higher of the two points
                i = np.searchsorted(g, x, side="right")
                cnt = g.size - i
                tot = csum[-1] - csum[i]
            else:
                i = np.searchsorted(g, x, side="left")
                cnt = i
                tot = csum[i]
            return np.where(cnt > 0, tot / np.maximum(cnt, 1), x)
        other = cfg.value_grid if self.seller else cfg.cost_grid
        return np.full(x.shape, float(np.mean(other)))

    def setup(self):
        self.fair = (np.asarray(self.value, np.float64) + self.expected_other()) / 2.0
        self.floor = self.schedule(self.m)

    def schedule(self, k: int):
        return self.price(self.fair - self.s * self.step * k)

    def final_threshold(self, obs):
        return self.floor

    def next_offer(self, obs):
        return self.schedule(obs.t // 2)


# ---------------------------------------------------------------------------
# 11. rusher
# ---------------------------------------------------------------------------
class Rusher(Tactic):
    """Deadline Rusher: hold firm, then give most of the ground in the last two rounds.

    As a seller, it asks a high price round after round; in the second-to-last round it gives up half
    of its planned concession, and in the last round all of it, ending most of the way down to its
    limit. As a buyer it does the same from a low bid upward.

    Accepting: it takes any offer at least as good as the offer it would make now. As a seller, at the
    very end it accepts any final bid that makes it a profit.

    Settings: hold position between its limit (0) and the extreme price (1) (0.7 to 1); final share,
    how much of the distance from the holding price to its limit it gives up by the end (0.6 to 0.9).
    """

    family = "rusher"
    plain_name = "Deadline Rusher"
    PARAMS = (("hold_frac", 0.7, 1.0, "float"), ("final_frac", 0.6, 0.9, "float"))

    def __init__(self, hold_frac: float = 0.9, final_frac: float = 0.75):
        if not (0.0 <= hold_frac <= 1.0 and 0.0 <= final_frac <= 1.0):
            raise ValueError("hold_frac and final_frac must be in [0, 1]")
        self.hold_frac, self.final_frac = float(hold_frac), float(final_frac)

    def setup(self):
        self.H = self.pos(self.hold_frac)
        self.floor = self.schedule(self.m)

    def schedule(self, k: int):
        share = self.final_frac if k >= self.m - 1 else (self.final_frac / 2.0 if k == self.m - 2 else 0.0)
        return self.price(self.H + share * (self.r - self.H))

    def next_offer(self, obs):
        return self.schedule(obs.t // 2)


FAMILY_CLASSES = (Holdout, AnchorSplit, Split, Steady, Boulware, Conceder, TitForTat, Nibbler, Hardliner,
                  Fair, Rusher, Pushover)
