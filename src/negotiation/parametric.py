"""A rich parameterized delegate family for automated strategy search.

``ParametricDelegate(params)`` is a BOA-style agent (Baarslag et al.: Bidding
strategy, Opponent model / response, Acceptance strategy) with 26 parameters.
``decode(u)`` maps a point ``u`` of the unit cube [0, 1]^26 to parameters, so
random search, CMA-ES or a GA can search the family; ``encode(params)`` is the
inverse. The family nests (tested move for move on random draws):

* the Faratin time-dependent tactics: with the defaults below and any ``psi`` /
  ``shade`` it plays exactly like ``baselines.TimeDependent(psi, shading=shade)``;
* the four theory delegates of :mod:`negotiation.theory_delegates`
  (:data:`THEORY_PARAMS`): D (``end_mode=tioli``), PP (``end_mode=posted``),
  CSB (affine C-S shading plus ``final_commit``) and AGD (CSB plus
  ``open_pp`` and the obstinacy module).

It is individually rational and valid for every parameter vector. Parameters
0-15 are the original family (unchanged meaning, defaults and unit-cube
coordinates); 16-25 were added for the theory benchmark, and their defaults
switch them off, so every earlier parameter vector behaves exactly as before.

Notation: ``r`` = integer reservation (ceil(c) seller, floor(v) buyer);
"better" means better for this delegate; ``clock = t / (T - 1)``; the extreme
price is ``price_max`` for a seller and ``price_min`` for a buyer.

Parameters (name: range [scale] -- meaning; default)
------------------------------------------------------
Point-valued ranges are E0 units (price range 100); the delegate multiplies them by
``point_scale(config) = (price_max - price_min) / 100`` at run time (``POINT_PARAMS``), so the
same vector is scale-invariant (sensitivity environment S3 doubles the scale). Do not pre-scale.
Exception: ``obst_threshold`` counts integer price ticks and is not rescaled.

Bidding
 0 ``opening``: [0, 1] -- opening aspiration a0 = extreme + opening * (target - extreme); 0
 1 ``psi``: [0.05, 20] [log] -- concession exponent: bid = a0 + (target - a0) * clock**(1/psi)
   (Boulware 0.2, Linear 1, Conceder 5); 1
 2 ``shade``: [0, 50] points -- target = r shaded by this much in the own favour; 0
Opponent response
 3 ``reciprocity``: [0, 2] -- concede this many points per point of the opponent's total
   concession so far in this game; 0
 4 ``split_pull``: [0, 1] -- move this fraction of the way to the midpoint of the own bid and
   the standing offer; 0
Acceptance (always only IR offers)
 5 ``accept_tol``: [0, 20] points -- AC_next with tolerance: accept if the standing offer is
   within this many points of the own counter-offer (or better); 0
 6 ``accept_lookahead``: [0, 1] -- time-dependent threshold: also accept if the standing offer
   is at least as good as the base bid at clock + lookahead; 0
 7 ``final_margin``: [0, 50] points -- last-chance rule at the seller's final response:
   accept iff the offer gives at least this much surplus; 0 (= accept any IR offer)
Walk-away
 8 ``walk_time``: [0, 1] -- after this clock (strictly), walk if ...; 1 (= never)
 9 ``walk_gap``: [0, 100] points -- ... the standing offer is worse than r by more than this; 100
Claims made (only when the config enables claims)
10 ``claim_kind``: {none, final, limit, outside} [categorical, quarters of [0, 1]]; none
11 ``claim_time``: [0, 1] -- attach the claim to offers made after this clock (strictly); 1
12 ``claim_shade``: [0, 50] points -- LIMIT/OUTSIDE value = r shaded by this much, but never
   beyond the own current offer (a seller never says "I can't go below X" with X above its ask); 0
Claims read
13 ``claim_credence``: [0, 1] -- weight on the opponent's claims: move the bid this fraction of
   the way to an affordable claimed LIMIT/OUTSIDE value (down to r, below the shaded target),
   and accept an IR offer marked FINAL if it is within credence * (bid - r) of the bid; 0
Cross-game adaptation (within a K-game match)
14 ``adapt_up``: [0, 10] points -- extra shading after a game that ended in a deal; 0
15 ``adapt_down``: [0, 10] points -- less shading after a game without a deal (breakdown,
   walk, deadline); 0. Effective shade = clip(shade + adjustment, 0, 50).
Affine value-dependent shading (theory: Chatterjee-Samuelson)
16 ``shade_slope``: [0, 1] -- k; 0
17 ``shade_offset``: [-100, 50] points -- m; 0. Affine target
   ``value + sign * (k * room + m)`` rounded toward the own side, where room is the distance
   from the own value to the own extreme price (i.e. reservation ``a + b * value`` with
   ``b = 1 - k``). The concession target is the better (for the delegate) of this and the
   constant-shade target ``r +/- shade``; k = 0, m = 0 leaves the constant shade in charge.
   C-S linear equilibrium on [lo, hi]: k = 1/3, m = -(hi - lo)/12 (E0: -25/3); k = 1 gives
   absolute targets (seller hi + m, buyer lo - m).
18 ``final_commit``: [0, 1] -- final-response threshold = the better of ``r + final_margin``
   and ``r + final_commit * (target - r)``; 1 commits to the target; 0
Opening
19 ``open_pp``: [0, 1] -- opening aspiration blended toward the optimal posted price:
   a0 = (1 - open_pp) * a0_old + open_pp * p_post (p_post: argmax of own surplus times the
   prior probability that the opponent accepts, as in PP); 0
End-game mode (theory: Stahl last-offer power; Riley-Zeckhauser posted prices)
20 ``end_mode``: {none, tioli, posted} [categorical, thirds of [0, 1]]; none.
   tioli: hold the opening aspiration a0 at every own offer turn with clock < tioli_time,
   then offer the TIOLI price from the first own offer turn with clock >= tioli_time on.
   posted: offer the TIOLI price from the first turn (= tioli with tioli_time = 0).
   If the delegate makes at least one TIOLI offer in the game (posted, or its last own offer
   turn has clock >= tioli_time) it is committed: it accepts only offers at least as good as
   the TIOLI price, also at the final response. Otherwise it accepts (AC_next) only offers at
   least as good as its held a0, and its final response uses parameters 7 and 18. In these
   modes parameters 3-6, 13 and 21-25's obstinacy module are inactive (walk-away, claims and
   cross-game adaptation still apply).
21 ``tioli_time``: [0, 1] -- clock of the switch; 1 (= only the buyer's last offer turn T-1)
22 ``tioli_price``: [0, 1] -- TIOLI price = target + tioli_price * (p_post - target), rounded
   toward the own side; 1 (= the optimal posted price)
Obstinacy detection (theory: Abreu & Gul 2000; normal mode only)
23 ``obst_window``: {2, ..., 6} [integer, equal bins] -- number of the opponent's latest offers
   examined; 3
24 ``obst_threshold``: [0, 10] points -- the opponent is obstinate if its concession over the
   window is at most this while the demands are incompatible; 1
25 ``obst_hazard``: [0, 10] -- scale of the Abreu-Gul concession hazard (0 = module off); 0.
   While the opponent is obstinate the cumulative hazard grows by
   ``2 * obst_hazard * (-ln(1-q)) * |extreme - own offer| / gap`` per own turn (reset to 0
   otherwise); once it reaches ln 2 (the median AG concession time) the delegate accepts the
   standing offer if it is IR and at least as good as the target (see theory_delegates).

E2 reading of the Abreu-Gul module (parameters 23-25; active only when ``config.q == 0`` and
``config.value_mode == "ordered"``, i.e. in E2; normal mode only; every other config, iteration 1's E0 and
its q = 0 sensitivity environment S1 included, plays exactly as above). With q = 0 the AG rate -ln(1 - q) is 0,
so the hazard module above would be inert; E2 is a commitment (chicken) game, so the family instead gets a
direct reply to a stubborn opponent:
 * window W = 1 + round_half_up(3 (obst_window - 2) / 4), i.e. 1-4 of the opponent's latest offer changes
   (2->1, 3->2, 4->3, 5->3, 6->4); with fewer offers, all of its changes so far (at least one is needed);
 * the opponent is obstinate if its total movement sum |change| over the window is at most
   ``obst_threshold`` (integer ticks) while the demands are incompatible;
 * ``y = obst_hazard / 10`` in [0, 1] is a yield fraction (0 = module off). Against an obstinate opponent, at
   its own last offer turn (seller T - 2, buyer T - 1) the delegate offers its planned offer moved a fraction
   y of the way to the opponent's standing offer, never beyond its reservation (rounded toward its own side);
   at its last accept-or-reject decision (buyer T - 1, seller the final response T) it also accepts the
   standing offer if it is IR and y >= 0.5.
"""
from __future__ import annotations

import dataclasses
import functools
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

from .core import CLAIM_FINAL, CLAIM_LIMIT, CLAIM_NONE, CLAIM_OUTSIDE, NO_PRICE, SELLER, Strategy, StrategySpec
from .strategy_utils import (
    at_least_as_good,
    latest_claim,
    latest_valued_claim,
    make_actions,
    offers_by,
    opponent_role,
    reservation_price,
    round_toward_self,
    total_opponent_concession,
)
from .theory_delegates import LN2, affine_target, ag_hazard_increment, ag_rate, optimal_posted_price, round_own

__all__ = ["ParamSpec", "PARAM_SPECS", "PARAM_NAMES", "DIM", "CLAIM_KINDS", "END_MODES", "ParametricParams",
           "decode", "encode", "random_params", "ParametricDelegate", "parametric_spec", "THEORY_PARAMS",
           "theory_params", "POINT_PARAMS", "point_scale", "scaled_point_params"]

CLAIM_KINDS = (CLAIM_NONE, CLAIM_FINAL, CLAIM_LIMIT, CLAIM_OUTSIDE)
END_MODES = ("none", "tioli", "posted")
END_NONE, END_TIOLI, END_POSTED = 0, 1, 2


@dataclass(frozen=True)
class ParamSpec:
    name: str
    lo: float
    hi: float
    scale: str = "linear"    # "linear", "log" or "categorical" (equal bins of the integers lo..hi)
    default: float = 0.0


PARAM_SPECS = (
    ParamSpec("opening", 0.0, 1.0, default=0.0),
    ParamSpec("psi", 0.05, 20.0, "log", default=1.0),
    ParamSpec("shade", 0.0, 50.0, default=0.0),
    ParamSpec("reciprocity", 0.0, 2.0, default=0.0),
    ParamSpec("split_pull", 0.0, 1.0, default=0.0),
    ParamSpec("accept_tol", 0.0, 20.0, default=0.0),
    ParamSpec("accept_lookahead", 0.0, 1.0, default=0.0),
    ParamSpec("final_margin", 0.0, 50.0, default=0.0),
    ParamSpec("walk_time", 0.0, 1.0, default=1.0),
    ParamSpec("walk_gap", 0.0, 100.0, default=100.0),
    ParamSpec("claim_kind", 0, len(CLAIM_KINDS) - 1, "categorical", default=0),
    ParamSpec("claim_time", 0.0, 1.0, default=1.0),
    ParamSpec("claim_shade", 0.0, 50.0, default=0.0),
    ParamSpec("claim_credence", 0.0, 1.0, default=0.0),
    ParamSpec("adapt_up", 0.0, 10.0, default=0.0),
    ParamSpec("adapt_down", 0.0, 10.0, default=0.0),
    # -- added for the theory benchmark (defaults switch them off) --
    ParamSpec("shade_slope", 0.0, 1.0, default=0.0),
    ParamSpec("shade_offset", -100.0, 50.0, default=0.0),
    ParamSpec("final_commit", 0.0, 1.0, default=0.0),
    ParamSpec("open_pp", 0.0, 1.0, default=0.0),
    ParamSpec("end_mode", 0, len(END_MODES) - 1, "categorical", default=0),
    ParamSpec("tioli_time", 0.0, 1.0, default=1.0),
    ParamSpec("tioli_price", 0.0, 1.0, default=1.0),
    ParamSpec("obst_window", 2, 6, "categorical", default=3),
    ParamSpec("obst_threshold", 0.0, 10.0, default=1.0),
    ParamSpec("obst_hazard", 0.0, 10.0, default=0.0),
)
PARAM_NAMES = tuple(p.name for p in PARAM_SPECS)
DIM = len(PARAM_SPECS)
_SPEC = {p.name: p for p in PARAM_SPECS}


@dataclass(frozen=True)
class ParametricParams:
    """Natural-unit parameters; the defaults give the Linear time-dependent tactic."""

    opening: float = 0.0
    psi: float = 1.0
    shade: float = 0.0
    reciprocity: float = 0.0
    split_pull: float = 0.0
    accept_tol: float = 0.0
    accept_lookahead: float = 0.0
    final_margin: float = 0.0
    walk_time: float = 1.0
    walk_gap: float = 100.0
    claim_kind: int = 0          # index into CLAIM_KINDS: none, final, limit, outside
    claim_time: float = 1.0
    claim_shade: float = 0.0
    claim_credence: float = 0.0
    adapt_up: float = 0.0
    adapt_down: float = 0.0
    shade_slope: float = 0.0
    shade_offset: float = 0.0
    final_commit: float = 0.0
    open_pp: float = 0.0
    end_mode: int = 0            # index into END_MODES: none, tioli, posted
    tioli_time: float = 1.0
    tioli_price: float = 1.0
    obst_window: int = 3
    obst_threshold: float = 1.0
    obst_hazard: float = 0.0

    def __post_init__(self):
        for p in PARAM_SPECS:
            x = getattr(self, p.name)
            if not (p.lo <= x <= p.hi):
                raise ValueError(f"{p.name}={x} outside [{p.lo}, {p.hi}]")
            if p.scale == "categorical" and int(x) != x:
                raise ValueError(f"{p.name} must be an integer")

    def to_vector(self) -> np.ndarray:
        return encode(self)

    def as_dict(self) -> dict:
        return dataclasses.asdict(self)


def decode(u) -> ParametricParams:
    """Map u in [0, 1]^DIM (values outside are clipped) to parameters."""
    u = np.clip(np.asarray(u, dtype=np.float64), 0.0, 1.0)
    if u.shape != (DIM,):
        raise ValueError(f"expected a vector of length {DIM}")
    kw = {}
    for p, x in zip(PARAM_SPECS, u):
        if p.scale == "log":
            kw[p.name] = float(np.exp(np.log(p.lo) + x * (np.log(p.hi) - np.log(p.lo))))
        elif p.scale == "categorical":
            m = int(p.hi) - int(p.lo)
            kw[p.name] = int(p.lo) + int(min(m, int(np.floor(x * (m + 1)))))
        else:
            kw[p.name] = float(p.lo + x * (p.hi - p.lo))
    kw["psi"] = float(np.clip(kw["psi"], _SPEC["psi"].lo, _SPEC["psi"].hi))
    return ParametricParams(**kw)


def encode(params: ParametricParams) -> np.ndarray:
    """Inverse of :func:`decode` (categorical values map to the centre of their bin)."""
    out = np.empty(DIM)
    for k, p in enumerate(PARAM_SPECS):
        x = getattr(params, p.name)
        if p.scale == "log":
            out[k] = (np.log(x) - np.log(p.lo)) / (np.log(p.hi) - np.log(p.lo))
        elif p.scale == "categorical":
            out[k] = (int(x) - int(p.lo) + 0.5) / (int(p.hi) - int(p.lo) + 1)
        else:
            out[k] = (x - p.lo) / (p.hi - p.lo)
    return out


def random_params(rng: np.random.Generator) -> ParametricParams:
    return decode(rng.random(DIM))


# Point-valued parameters are stated in E0 units (price range 100). The delegate rescales them by
# point_scale(config) = (price_max - price_min) / 100 at run time, so a parameter vector means the
# same thing at any price scale (S3 doubles it). Callers must NOT pre-scale parameters.
# obst_threshold is NOT rescaled: it counts integer price ticks ("no concession beyond one tick"), as in
# theory_delegates.AbreuGulDetector, which the family nests move for move at every price range.
POINT_PARAMS = ("shade", "accept_tol", "final_margin", "walk_gap", "claim_shade", "adapt_up", "adapt_down",
                "shade_offset")
SHADE_CAP = 50.0             # cap on the constant shade (and the cross-game adjustment), E0 points


def point_scale(config) -> float:
    """(price_max - price_min) / 100: 1 in E0, 2 at doubled scale."""
    return (config.price_max - config.price_min) / 100.0


def scaled_point_params(params: ParametricParams, config) -> dict:
    """The point-valued parameters in the units of ``config`` (what the delegate uses)."""
    sc = point_scale(config)
    return {k: getattr(params, k) * sc for k in POINT_PARAMS}


class ParametricDelegate(Strategy):
    """BOA-style parameterized delegate (see the module docstring)."""

    name = "parametric"

    def __init__(self, params: ParametricParams | None = None, **kw):
        if params is None:
            params = ParametricParams(**kw)
        elif kw:
            params = dataclasses.replace(params, **kw)
        self.p = params

    @classmethod
    def from_vector(cls, u) -> "ParametricDelegate":
        return cls(decode(u))

    # -- lifecycle -----------------------------------------------------------
    def reset_match(self, info) -> None:
        super().reset_match(info)
        self.adjust = np.zeros(info.n)          # cross-game shading adjustment per match (config units)
        self.sc = point_scale(info.config)
        self.q = SimpleNamespace(**scaled_point_params(self.p, info.config))

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg, p, q = self.config, self.p, self.q
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        self.res_in = np.clip(self.res, cfg.price_min, cfg.price_max).astype(np.float64)
        shade = np.clip(q.shade + self.adjust, 0.0, SHADE_CAP * self.sc)
        target = self.res + self.sign * shade
        if p.shade_slope or p.shade_offset:
            aff = affine_target(self.role, self.value, p.shade_slope, q.shade_offset, cfg)
            target = np.maximum(target, aff) if self.seller else np.minimum(target, aff)
        self.target = np.clip(target, cfg.price_min, cfg.price_max).astype(np.float64)
        extreme = float(cfg.price_max if self.seller else cfg.price_min)
        a0 = extreme + p.opening * (self.target - extreme)
        mode = int(p.end_mode)
        need_post = p.open_pp > 0 or mode != END_NONE
        self.post = optimal_posted_price(self.role, self.value, cfg) if need_post else None
        if p.open_pp:
            a0 = (1.0 - p.open_pp) * a0 + p.open_pp * self.post
        self.a0 = a0
        self.final_thr = self._better_of(self.res + self.sign * q.final_margin,
                                         self.res + p.final_commit * (self.target - self.res))
        self.mode = mode
        if mode != END_NONE:
            tp = self.target + p.tioli_price * (self.post - self.target)
            self.tioli = np.clip(round_own(self.role, tp), cfg.price_min, cfg.price_max)
            last_turn = cfg.T - 2 if self.seller else cfg.T - 1
            # committed: at least one TIOLI offer will be made in this game
            self.committed = mode == END_POSTED or last_turn / (cfg.T - 1) >= p.tioli_time
            if self.committed:
                self.final_thr = self.tioli
        self.cumhaz = np.zeros(self.n)
        self.rate = ag_rate(cfg.q) if p.obst_hazard else 0.0
        # E2 reading of the obstinacy module (see the module docstring); never active outside E2-like configs
        self.e2_obst = bool(p.obst_hazard) and cfg.q == 0 and getattr(cfg, "value_mode", "independent") == "ordered"

    def end_game(self, end) -> None:
        p, q = self.p, self.q
        if p.adapt_up or p.adapt_down:
            cap = SHADE_CAP * self.sc
            self.adjust = np.clip(self.adjust + np.where(end.deal, q.adapt_up, -q.adapt_down), -cap, cap)

    # -- helpers ---------------------------------------------------------------
    def _better(self, a, b):
        return at_least_as_good(self.role, a, b)

    def _better_of(self, a, b):
        return np.maximum(a, b) if self.seller else np.minimum(a, b)

    def _base(self, clock: float) -> np.ndarray:
        frac = clock ** (1.0 / self.p.psi)
        return self.a0 + (self.target - self.a0) * frac

    def _no_worse_than(self, x, floor):
        return np.maximum(x, floor) if self.seller else np.minimum(x, floor)

    def _claims(self, obs, my, clock):
        p, cfg, s = self.p, self.config, self.sign
        kind = CLAIM_KINDS[int(p.claim_kind)]
        if kind == CLAIM_NONE or not cfg.claims_enabled or not clock > p.claim_time:
            return None, None
        claim = np.full(self.n, kind, np.int64)
        if kind == CLAIM_FINAL:
            return claim, np.zeros(self.n, np.int64)
        stated = np.clip(self.res + s * self.q.claim_shade, cfg.price_min, cfg.price_max)
        stated = round_toward_self(self.role, stated)
        # never claim a limit beyond the own current offer
        return claim, (np.minimum(stated, my) if self.seller else np.maximum(stated, my))

    def _walk(self, obs, acc, clock):
        p, s = self.p, self.sign
        has_standing = obs.standing != NO_PRICE
        walk = (~acc & has_standing & (clock > p.walk_time) & (s * (self.res - obs.standing) > self.q.walk_gap))
        return walk | self.hopeless

    # -- policy ------------------------------------------------------------------
    def act(self, obs):
        p, cfg, s = self.p, self.config, self.sign
        n, t = self.n, obs.t
        if obs.final_response:
            acc = self._better(obs.standing, self.final_thr) & ~self.hopeless
            if self.e2_obst and self.mode == END_NONE:
                acc |= self._e2_yield_accept(obs, self.final_thr) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if self.mode != END_NONE:
            return self._act_end_mode(obs)

        T1 = cfg.T - 1
        clock = t / T1
        x = self._base(clock)
        opp = opponent_role(self.role)
        if p.reciprocity:
            x = x - s * p.reciprocity * total_opponent_concession(self.role, obs.offers, t)
        has_standing = obs.standing != NO_PRICE
        if p.split_pull and t >= 1:
            gap = s * (x - obs.standing)
            x = np.where(has_standing & (gap > 0), x - s * p.split_pull * gap / 2.0, x)
        x = self._no_worse_than(x, self.target)
        if p.claim_credence and t >= 1:
            claimed = latest_valued_claim(opp, obs.claims, obs.claim_values, t)
            usable = (claimed != NO_PRICE) & self._better(claimed, self.res) & (s * (x - claimed) > 0)
            x = np.where(usable, x - p.claim_credence * (x - claimed), x)
        x = np.clip(x, cfg.price_min, cfg.price_max)
        my = round_toward_self(self.role, x)
        e2_last = self.e2_obst and t >= 1 and t == (cfg.T - 2 if self.seller else cfg.T - 1)
        if e2_last:
            obst = self._e2_obstinate(obs, my)
            y = p.obst_hazard / 10.0
            moved = self._no_worse_than(my + y * (obs.standing - my), self.res_in)
            moved = round_toward_self(self.role, np.clip(moved, cfg.price_min, cfg.price_max))
            my = np.where(obst, moved, my)

        if t >= 1:
            stand = obs.standing
            ir = self._better(stand, self.res)
            acc = self._better(stand + s * self.q.accept_tol, my)
            if p.accept_lookahead:
                xl = self._base(min(1.0, clock + p.accept_lookahead))
                if p.reciprocity:
                    xl = xl - s * p.reciprocity * total_opponent_concession(self.role, obs.offers, t)
                xl = round_toward_self(self.role, np.clip(self._no_worse_than(xl, self.target),
                                                          cfg.price_min, cfg.price_max))
                acc |= self._better(stand, xl)
            if p.claim_credence:
                code, _ = latest_claim(opp, obs.claims, obs.claim_values, t)
                thr = my - p.claim_credence * (my - self.res_in)
                acc |= (code == CLAIM_FINAL) & self._better(stand, thr)
            if p.obst_hazard and not self.e2_obst:
                acc |= self._obstinacy(obs, my)
            if e2_last and not self.seller:
                acc |= self._e2_yield_accept(obs, my)
            acc &= ir & has_standing
        else:
            acc = np.zeros(n, bool)
        walk = self._walk(obs, acc, clock) if t >= 1 else self.hopeless.copy()
        claim, claim_value = self._claims(obs, my, clock)
        return make_actions(my, accept=acc, walk=walk, claim=claim, claim_value=claim_value)

    def _obstinacy(self, obs, my):
        """Abreu-Gul concession (same rule as theory_delegates.AbreuGulDetector)."""
        p, t = self.p, obs.t
        W = int(p.obst_window)
        opp = offers_by(opponent_role(self.role), obs.offers, t)
        if opp.shape[1] < W:
            self.cumhaz = np.zeros(self.n)
            return np.zeros(self.n, bool)
        conc = self.sign * (opp[:, -1] - opp[:, -W])
        inc, gap = ag_hazard_increment(self.role, my, obs.standing, self.rate, p.obst_hazard, self.config)
        obstinate = (obs.standing != NO_PRICE) & (conc <= p.obst_threshold) & (gap > 0)
        self.cumhaz = np.where(obstinate, self.cumhaz + inc, 0.0)
        return obstinate & (self.cumhaz >= LN2) & self._better(obs.standing, self.target)

    def _e2_obstinate(self, obs, mine):
        """E2: the opponent moved at most obst_threshold over its last W offer changes while the standing
        offer is worse for this delegate than ``mine``."""
        p, t = self.p, obs.t
        opp = offers_by(opponent_role(self.role), obs.offers, t)
        if opp.shape[1] < 2:
            return np.zeros(self.n, bool)
        W = 1 + int(np.floor(3.0 * (int(p.obst_window) - 2) / 4.0 + 0.5))
        m = min(W, opp.shape[1] - 1)
        movement = np.abs(np.diff(opp[:, -(m + 1):], axis=1)).sum(axis=1)
        gap = self.sign * (np.asarray(mine, np.float64) - obs.standing)
        return (obs.standing != NO_PRICE) & (movement <= p.obst_threshold) & (gap > 0)

    def _e2_yield_accept(self, obs, mine):
        """E2: at the last accept-or-reject decision, accept an IR standing offer of an obstinate opponent
        if the yield fraction is at least 1/2."""
        if self.p.obst_hazard / 10.0 < 0.5:
            return np.zeros(self.n, bool)
        return self._e2_obstinate(obs, mine) & self._better(obs.standing, self.res)

    def _act_end_mode(self, obs):
        """TIOLI / posted-price modes (see parameters 20-22)."""
        cfg, t = self.config, obs.t
        clock = t / (cfg.T - 1)
        if self.mode == END_POSTED or clock >= self.p.tioli_time:
            my = self.tioli
        else:
            my = round_toward_self(self.role, np.clip(self.a0, cfg.price_min, cfg.price_max))
        if t >= 1:
            stand = obs.standing
            thr = self.tioli if self.committed else my
            acc = (stand != NO_PRICE) & self._better(stand, thr) & self._better(stand, self.res)
            walk = self._walk(obs, acc, clock)
        else:
            acc = np.zeros(self.n, bool)
            walk = self.hopeless.copy()
        claim, claim_value = self._claims(obs, my, clock)
        return make_actions(my, accept=acc, walk=walk, claim=claim, claim_value=claim_value)


def parametric_spec(params=None, name: str | None = None, family: str = "parametric", **kw) -> StrategySpec:
    """StrategySpec for a ParametricDelegate from params, a unit-cube vector, or keywords."""
    if params is not None and not isinstance(params, ParametricParams):
        params = decode(params)
    if params is None:
        params = ParametricParams(**kw)
    elif kw:
        params = dataclasses.replace(params, **kw)
    nm = name or "parametric(" + ",".join(
        f"{k}={v:g}" for k, v in params.as_dict().items() if v != _SPEC[k].default) + ")"
    return StrategySpec(name=nm, factory=functools.partial(ParametricDelegate, params), family=family,
                        meta={"params": params.as_dict(), "vector": encode(params).tolist()})


def theory_params(price_min: int = 0, price_max: int = 100) -> dict:
    """ParametricParams that reproduce D, PP, CSB and AGD move for move at ANY price range.

    Parameters are in E0 units (the C-S offset -100/12); the delegate rescales point-valued
    parameters by ``point_scale(config)``, giving -(price_max - price_min)/12 at run time. The
    arguments are kept for backward compatibility and do not change the result."""
    cs = dict(psi=0.2, shade_slope=1.0 / 3.0, shade_offset=-100.0 / 12.0, final_commit=1.0)
    return {
        "theory_D": ParametricParams(end_mode=1, tioli_time=1.0, tioli_price=1.0),
        "theory_PP": ParametricParams(end_mode=2, tioli_price=1.0),
        "theory_CSB": ParametricParams(**cs),
        "theory_AGD": ParametricParams(**cs, open_pp=1.0, obst_window=3, obst_threshold=1.0, obst_hazard=1.0),
    }


THEORY_PARAMS = theory_params()
