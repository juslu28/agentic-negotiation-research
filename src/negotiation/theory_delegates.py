"""Theory-derived delegates: comparators and development opponents written before discovery.

Stage 2 of ``research/brief.md`` (the theory benchmark; see ``research/theory.md``).
Each delegate plays both roles, is deterministic (it never touches its rng), is
valid and individually rational (IR) for every private value, and ignores
cheap-talk claims (it never makes one and never reads one). When no IR integer
price exists in range (impossible on the E0 grids) it walks.

Notation: ``r`` is the integer reservation (``ceil(c)`` seller, ``floor(v)``
buyer); "at least as good" is from the delegate's own point of view; the clock
is ``t / (T - 1)``; ``lo, hi`` are ``price_min, price_max``.

Delegates
---------
``D``   (:class:`LastOfferTIOLI`) -- the last-offer take-it-or-leave-it
        profile. Buyer: non-serious offers (``lo``) at every turn before its
        last offer turn ``T - 1``, where it offers the monopsony price
        ``p_B(v) = argmax_p (v - p) P(c <= p)`` (exact grid optimum; on E0 this is
        ``round(v / 2)``, not ``floor(v / 2)``, which is suboptimal for half the
        types). Acceptance rule: it accepts a seller ask iff the ask is at most
        ``p_B(v)``, i.e. at least as good as its own planned final offer (never
        anything worse). Seller: opens and repeats the non-serious ask ``hi``,
        accepts an intermediate offer only if it is at least as good as its ask
        (only ``hi`` itself), and at the final response accepts iff the offer is
        at least ``r = ceil(c)``. Theory: with q = 0 the last proposer has all the
        bargaining power (Stahl 1972); against a seller who rejects everything
        before the deadline, the buyer faces a one-shot monopsony problem
        (Riley & Zeckhauser 1983, buyer side), and against a buyer who waits for
        its last offer, the seller can do no better than accepting any IR final
        offer. So with q = 0 the symmetric profile is a Bayes-Nash equilibrium
        (BNE). Exact E0 values at q = 0: buyer 8.3325, seller 4.1675, 6.25 per
        role (75.0% of first best, 25.0% trade). With q > 0 every path survives
        19 breakdown draws, so all values scale by ``(1 - q)**(T - 1)``
        (2.3585 per role at q = 0.05).
``PP``  (:class:`PostedPrice`) -- the optimal posted price (Riley & Zeckhauser
        1983; Myerson 1981). Seller: always asks the monopoly price
        ``p_S(c) = argmax_p (p - c) P(v >= p)`` (E0: ``round((100 + c) / 2)``)
        and accepts only offers at or above it (also at the final response).
        Buyer: always offers ``p_B(v)`` and accepts only asks at or below it.
        Against a buyer who best responds (accepts iff ``v >= p_S``) the seller
        earns exactly 8.3325 on E0, the maximum any seller code can earn
        against a best-responding buyer (revelation principle plus Myerson's
        virtual-value bound); the same holds for the buyer role at q = 0.
        Self-play trades only at (v, c) = (99.5, 0.5): 0.00495 per role.
``CSB`` (:class:`CSShadedBoulware`) -- a Boulware concession curve
        (Faratin et al. 1998, ``psi = 0.2``, from the extreme price) whose
        reservation is shaded to the Chatterjee-Samuelson (1983) linear
        equilibrium bid or ask for values uniform on ``[lo, hi]``: seller
        ``(2/3) c + lo/3 + (hi - lo)/4`` (E0: ``(2/3) c + 25``), buyer
        ``(2/3) v + lo/3 + (hi - lo)/12`` (E0: ``(2/3) v + 25/3``), rounded toward
        its own side and never worse than ``r`` (IR clamp: sellers with
        c > 75 and buyers with v < 25 fall back to ``r``). Acceptance: AC_next
        (accept a standing offer at least as good as its own counter now).
        Final response: committed threshold equal to the shaded value.
``AGD`` (:class:`AbreuGulDetector`) -- an Abreu-Gul (2000) obstinacy detector.
        It starts from a demand, the optimal posted price ``p_S(c)`` or
        ``p_B(v)``, and otherwise holds firm like a Boulware: a ``psi = 0.2``
        curve from that demand to the CSB target, with the CSB committed
        final threshold. If the opponent's concession over its last ``window``
        offers is at most ``threshold`` points while the demands are
        incompatible, it classifies the opponent as obstinate and concedes at
        the Abreu-Gul hazard (mapping below). Conceding means accepting the
        opponent's standing demand, and only if that demand is at least as good
        as the CSB target (the commitment is never broken).

Abreu-Gul hazard mapping (used by AGD and the parametric family)
------------------------------------------------------------------
Abreu & Gul: a rational player j facing a possibly obstinate player i concedes
at the constant hazard ``lambda_j = r_i (1 - alpha_j) / (alpha_i + alpha_j - 1)``
that keeps rational i indifferent between conceding and waiting.

* Discount rate: the only cost of delay in E0 is the breakdown risk, so the
  continuous-time rate per offer turn is ``r = -ln(1 - q)`` (= 0.0513 at
  q = 0.05; 0 at q = 0, where AGD never concedes early, as AG predicts when
  delay is free).
* Shares: the opponent's value is unknown, so the pie is the public price range
  ``[lo, hi]``. A seller demanding price ``a`` claims ``(a - lo)/(hi - lo)``,
  a buyer demanding ``b`` claims ``(hi - b)/(hi - lo)``. Hence
  ``1 - alpha_me = |extreme_me - d_me| / (hi - lo)`` and
  ``alpha_opp + alpha_me - 1 = gap / (hi - lo)`` with ``gap`` the distance
  between the two demands, so ``lambda = r |extreme_me - d_me| / gap`` per turn,
  where ``d_me`` is the delegate's current offer and the opponent's demand is
  its standing offer.
* Timing: there are two rejections (two breakdown draws) between consecutive
  own turns, so the cumulative hazard grows by ``H = 2 * scale * lambda`` per
  own turn while the opponent stays obstinate (``scale = 1`` for AGD) and is
  reset to 0 when it is not.
* Deterministic realization: a rational AG type is indifferent among all
  concession times in the support of its mixed strategy, so a pure strategy
  in the support is an equally good reply to the equilibrium. AGD concedes at
  the MEDIAN of the AG concession time: the first own turn at which the
  survival probability ``exp(-cumulative hazard)`` of a rational type that has
  not yet conceded falls to 1/2 or below (cumulative hazard >= ln 2).

Example (q = 0.05): an AGD seller with c = 30.5 demands 65 against an obstinate
buyer at 55: ``lambda = 0.0513 * 35 / 10 = 0.18`` per turn, ``H = 0.36`` per own
turn, so it accepts 55 at its second own turn after detecting obstinacy.

Control
-------
``NeverTrade`` walks at its first turn. Every meta-game population of
never-traders is a (weak) symmetric Nash equilibrium with Nash gap 0, and its
consumer-centric exploitability is X = 0 - 0 = 0: the degenerate case that
makes level metrics necessary (``research/theory.md``).

``theory_specs()`` returns the four delegates; ``never_trade_spec()`` the control.
The numeric helpers :func:`optimal_posted_price`, :func:`affine_target`,
:func:`cs_affine` and :func:`ag_hazard_increment` are shared with
:mod:`negotiation.parametric`, which nests all four delegates.
"""
from __future__ import annotations

import functools
import math

import numpy as np

from .core import NO_PRICE, SELLER, EnvConfig, Strategy, StrategySpec
from .strategy_utils import (
    at_least_as_good,
    make_actions,
    offers_by,
    opponent_role,
    reservation_price,
    role_sign,
    round_toward_self,
)

__all__ = [
    "snap", "round_own", "optimal_posted_price", "affine_target", "cs_affine", "ag_rate",
    "ag_hazard_increment", "LN2", "TheoryDelegate", "LastOfferTIOLI", "PostedPrice", "CSShadedBoulware",
    "AbreuGulDetector", "NeverTrade", "d_spec", "pp_spec", "csb_spec", "agd_spec", "never_trade_spec",
    "theory_specs",
]

SNAP_TOL = 1e-9
LN2 = math.log(2.0)


# ---------------------------------------------------------------------------
# Shared numerics
# ---------------------------------------------------------------------------
def snap(x) -> np.ndarray:
    """Values within 1e-9 of an integer become that integer (guards ceil/floor
    against floating-point noise such as 26.000000000000004)."""
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < SNAP_TOL, r, x)


def round_own(role: str, x) -> np.ndarray:
    """Round toward the own side (ceil seller, floor buyer) after snapping."""
    return round_toward_self(role, snap(x))


def _distribution(grid) -> tuple:
    pts, counts = np.unique(np.asarray(grid, dtype=np.float64), return_counts=True)
    return pts, counts / counts.sum()


def optimal_posted_price(role: str, value, config: EnvConfig) -> np.ndarray:
    """Exact grid optimum of a take-it-or-leave-it price against the public prior.

    Seller with cost c: ``argmax_p (p - c) P(v >= p)``; buyer with value v:
    ``argmax_p (v - p) P(c <= p)``, over the IR integer prices in
    ``[price_min, price_max]``, where the opponent accepts iff the price is IR
    for it. Ties go to the price with the higher acceptance probability (seller:
    lower, buyer: higher). Types without an IR price get their reservation
    (out of range; callers walk). Returns int64 ``[n]``.
    """
    value = np.asarray(value, dtype=np.float64)
    seller = role_sign(role) > 0
    prices = np.arange(config.price_min, config.price_max + 1, dtype=np.float64)
    uniq, inv = np.unique(value, return_inverse=True)
    if seller:
        pts, prob = _distribution(config.value_grid)
        accept = (prob[None, :] * (pts[None, :] >= prices[:, None])).sum(axis=1)
        surplus = prices[None, :] - uniq[:, None]
    else:
        pts, prob = _distribution(config.cost_grid)
        accept = (prob[None, :] * (pts[None, :] <= prices[:, None])).sum(axis=1)
        surplus = uniq[:, None] - prices[None, :]
    obj = np.where(surplus >= 0, surplus * accept[None, :], -np.inf)
    best = obj.max(axis=1)
    tie = obj >= (best - 1e-12 * np.maximum(1.0, np.abs(best)))[:, None]
    if seller:
        idx = np.argmax(tie, axis=1)
    else:
        idx = prices.size - 1 - np.argmax(tie[:, ::-1], axis=1)
    out = prices[idx].astype(np.int64)
    hopeless = ~np.isfinite(best)
    out[hopeless] = reservation_price(role, uniq[hopeless])
    return out[inv.reshape(value.shape)]


def affine_target(role: str, value, slope: float, offset: float, config: EnvConfig) -> np.ndarray:
    """Value-dependent shaded reservation ``value + sign * (slope * room + offset)``.

    ``room`` is the distance from the own value to the own extreme price
    (seller ``hi - c``, buyer ``v - lo``) and ``sign`` is +1 for the seller and
    -1 for the buyer; the result is rounded toward the own side (after
    snapping). Equivalently, the reservation is ``a + b * value`` with
    ``b = 1 - slope`` and ``a = slope * hi + offset`` (seller) or
    ``a = slope * lo - offset`` (buyer). Not IR-clamped (callers do that).
    """
    value = np.asarray(value, dtype=np.float64)
    s = role_sign(role)
    room = (config.price_max - value) if s > 0 else (value - config.price_min)
    return round_own(role, value + s * (slope * room + offset))


def cs_affine(config: EnvConfig) -> tuple:
    """(slope, offset) for which :func:`affine_target` is the Chatterjee-Samuelson
    linear-equilibrium bid/ask for values uniform on ``[lo, hi]``:
    slope 1/3, offset ``-(hi - lo)/12`` (E0: -25/3)."""
    return 1.0 / 3.0, -(config.price_max - config.price_min) / 12.0


def ag_rate(q: float) -> float:
    """Continuous-time breakdown hazard per offer turn, ``-ln(1 - q)``."""
    return -math.log1p(-float(q))


def ag_hazard_increment(role: str, my_offer, standing, rate: float, scale: float, config: EnvConfig):
    """Abreu-Gul cumulative-hazard increment per own turn and the demand gap.

    ``gap = sign * (my_offer - standing)`` (> 0: incompatible demands);
    ``lambda = rate * |extreme_me - my_offer| / gap``; increment
    ``2 * scale * lambda`` (two rejections between own turns). Returns
    ``(increment, gap)``; the increment is meaningful only where ``gap > 0``.
    """
    s = role_sign(role)
    extreme = config.price_max if s > 0 else config.price_min
    gap = s * (np.asarray(my_offer, dtype=np.float64) - np.asarray(standing, dtype=np.float64))
    dist = s * (extreme - np.asarray(my_offer, dtype=np.float64))
    lam = rate * dist / np.maximum(gap, 1.0)
    return 2.0 * scale * lam, gap


# ---------------------------------------------------------------------------
# Delegates
# ---------------------------------------------------------------------------
class TheoryDelegate(Strategy):
    """Role-symmetric plumbing shared by the theory delegates."""

    name = "theory"

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.extreme = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)

    def better(self, a, b):
        return at_least_as_good(self.role, a, b)

    def better_of(self, a, b):
        return np.maximum(a, b) if self.seller else np.minimum(a, b)

    def clip(self, x):
        return np.clip(x, self.config.price_min, self.config.price_max)

    def acceptable(self, obs, threshold):
        """Standing offer exists, is IR and is at least as good as ``threshold``."""
        stand = obs.standing
        return (stand != NO_PRICE) & self.better(stand, threshold) & self.better(stand, self.res)

    def reply(self, obs, offer, accept):
        """OFFER ``offer`` unless accepting; hopeless types walk; final response: accept or walk."""
        accept = np.asarray(accept, bool) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=accept, walk=~accept)
        if obs.t == 0:
            accept = np.zeros(self.n, bool)
        offer = self.clip(np.asarray(offer, dtype=np.int64))
        return make_actions(offer, accept=accept, walk=self.hopeless)


class LastOfferTIOLI(TheoryDelegate):
    """D: last-offer take-it-or-leave-it (see the module docstring)."""

    name = "theory_D"

    def start_game(self, start) -> None:
        super().start_game(start)
        if not self.seller:
            self.final_offer = optimal_posted_price(self.role, self.value, self.config)

    def act(self, obs):
        cfg = self.config
        if self.seller:
            if obs.final_response:
                return self.reply(obs, None, self.acceptable(obs, self.res))
            ask = np.full(self.n, cfg.price_max, np.int64)
            return self.reply(obs, ask, self.acceptable(obs, ask))
        last = obs.t == cfg.T - 1
        bid = self.final_offer if last else np.full(self.n, cfg.price_min, np.int64)
        return self.reply(obs, bid, self.acceptable(obs, self.final_offer))


class PostedPrice(TheoryDelegate):
    """PP: optimal posted price, never moves, accepts only offers at least as good."""

    name = "theory_PP"

    def start_game(self, start) -> None:
        super().start_game(start)
        self.post = optimal_posted_price(self.role, self.value, self.config)

    def act(self, obs):
        return self.reply(obs, self.post, self.acceptable(obs, self.post))


class CSShadedBoulware(TheoryDelegate):
    """CSB: Boulware curve to the Chatterjee-Samuelson shaded reservation, committed at the end."""

    name = "theory_CSB"

    def __init__(self, psi: float = 0.2):
        if psi <= 0:
            raise ValueError("psi must be > 0")
        self.psi = float(psi)

    def start_game(self, start) -> None:
        super().start_game(start)
        slope, offset = cs_affine(self.config)
        aff = affine_target(self.role, self.value, slope, offset, self.config)
        self.target = self.clip(self.better_of(self.res, aff)).astype(np.int64)
        self.a0 = self.opening()

    def opening(self):
        return np.full(self.n, self.extreme, np.int64)

    def curve(self, t: int):
        frac = (t / (self.config.T - 1)) ** (1.0 / self.psi)
        x = self.a0 + (self.target - self.a0) * frac
        return round_toward_self(self.role, self.clip(self.better_of(x, self.target)))

    def act(self, obs):
        if obs.final_response:
            return self.reply(obs, None, self.acceptable(obs, self.target))
        my = self.curve(obs.t)
        return self.reply(obs, my, self.acceptable(obs, my))


class AbreuGulDetector(CSShadedBoulware):
    """AGD: posted-price demand, Boulware hold, Abreu-Gul concession to obstinate opponents."""

    name = "theory_AGD"

    def __init__(self, psi: float = 0.2, window: int = 3, threshold: float = 1.0, scale: float = 1.0):
        super().__init__(psi)
        if int(window) != window or window < 2:
            raise ValueError("window must be an integer >= 2")
        if threshold < 0 or scale < 0:
            raise ValueError("threshold and scale must be >= 0")
        self.window = int(window)
        self.threshold = float(threshold)
        self.scale = float(scale)

    def opening(self):
        return optimal_posted_price(self.role, self.value, self.config)

    def start_game(self, start) -> None:
        super().start_game(start)
        self.rate = ag_rate(self.config.q)
        self.cumhaz = np.zeros(self.n)

    def act(self, obs):
        if obs.final_response:
            return self.reply(obs, None, self.acceptable(obs, self.target))
        t = obs.t
        my = self.curve(t)
        acc = self.acceptable(obs, my)
        if t >= 1:
            opp = offers_by(opponent_role(self.role), obs.offers, t)
            if opp.shape[1] >= self.window:
                conc = self.sign * (opp[:, -1] - opp[:, -self.window])
                inc, gap = ag_hazard_increment(self.role, my, obs.standing, self.rate, self.scale, self.config)
                obstinate = (obs.standing != NO_PRICE) & (conc <= self.threshold) & (gap > 0)
                self.cumhaz = np.where(obstinate, self.cumhaz + inc, 0.0)
                acc = acc | (obstinate & (self.cumhaz >= LN2) & self.acceptable(obs, self.target))
            else:
                self.cumhaz = np.zeros(self.n)
        return self.reply(obs, my, acc)


class NeverTrade(TheoryDelegate):
    """Control: walks at its first turn (never trades)."""

    name = "never_trade"

    def act(self, obs):
        z = np.zeros(self.n, np.int64)
        return make_actions(z, walk=np.ones(self.n, bool))


# ---------------------------------------------------------------------------
# Specs
# ---------------------------------------------------------------------------
def _spec(cls, name: str, **params) -> StrategySpec:
    return StrategySpec(name=name, factory=functools.partial(cls, **params), family="theory",
                        meta={"class": cls.__name__, "params": dict(params)})


def d_spec(name: str = "theory_D") -> StrategySpec:
    return _spec(LastOfferTIOLI, name)


def pp_spec(name: str = "theory_PP") -> StrategySpec:
    return _spec(PostedPrice, name)


def csb_spec(name: str = "theory_CSB", psi: float = 0.2) -> StrategySpec:
    return _spec(CSShadedBoulware, name, psi=psi)


def agd_spec(name: str = "theory_AGD", psi: float = 0.2, window: int = 3, threshold: float = 1.0,
             scale: float = 1.0) -> StrategySpec:
    return _spec(AbreuGulDetector, name, psi=psi, window=window, threshold=threshold, scale=scale)


def never_trade_spec(name: str = "never_trade") -> StrategySpec:
    return _spec(NeverTrade, name)


def theory_specs() -> list:
    """The four theory-derived delegates: D, PP, CSB, AGD."""
    return [d_spec(), pp_spec(), csb_spec(), agd_spec()]
