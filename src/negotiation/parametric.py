"""A rich parameterized delegate family for automated strategy search.

``ParametricDelegate(params)`` is a BOA-style agent (Baarslag et al.: Bidding
strategy, Opponent model / response, Acceptance strategy) with 16 parameters.
``decode(u)`` maps a point ``u`` of the unit cube [0, 1]^16 to parameters, so
random search, CMA-ES or a GA can search the family; ``encode(params)`` is the
inverse. The family nests the Faratin time-dependent tactics: with the
defaults below and any ``psi`` / ``shade`` it plays exactly like
``baselines.TimeDependent(psi, shading=shade)`` (tested move for move). It is
individually rational and valid for every parameter vector.

Notation: ``r`` = integer reservation (ceil(c) seller, floor(v) buyer);
"better" means better for this delegate; ``clock = t / (T - 1)``; the extreme
price is ``price_max`` for a seller and ``price_min`` for a buyer.

Parameters (name: range [scale] -- meaning; default)
------------------------------------------------------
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
"""
from __future__ import annotations

import dataclasses
import functools
from dataclasses import dataclass

import numpy as np

from .core import CLAIM_FINAL, CLAIM_LIMIT, CLAIM_NONE, CLAIM_OUTSIDE, NO_PRICE, SELLER, Strategy, StrategySpec
from .strategy_utils import (
    at_least_as_good,
    latest_claim,
    latest_valued_claim,
    make_actions,
    opponent_role,
    reservation_price,
    round_toward_self,
    total_opponent_concession,
)

__all__ = ["ParamSpec", "PARAM_SPECS", "PARAM_NAMES", "DIM", "CLAIM_KINDS", "ParametricParams",
           "decode", "encode", "random_params", "ParametricDelegate", "parametric_spec"]

CLAIM_KINDS = (CLAIM_NONE, CLAIM_FINAL, CLAIM_LIMIT, CLAIM_OUTSIDE)


@dataclass(frozen=True)
class ParamSpec:
    name: str
    lo: float
    hi: float
    scale: str = "linear"    # "linear", "log" or "categorical" (index into CLAIM_KINDS)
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

    def __post_init__(self):
        for p in PARAM_SPECS:
            x = getattr(self, p.name)
            if not (p.lo <= x <= p.hi):
                raise ValueError(f"{p.name}={x} outside [{p.lo}, {p.hi}]")
        if int(self.claim_kind) != self.claim_kind:
            raise ValueError("claim_kind must be an integer index")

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
            kw[p.name] = int(min(int(p.hi), int(np.floor(x * (p.hi + 1)))))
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
            out[k] = (int(x) + 0.5) / (p.hi + 1)
        else:
            out[k] = (x - p.lo) / (p.hi - p.lo)
    return out


def random_params(rng: np.random.Generator) -> ParametricParams:
    return decode(rng.random(DIM))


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
        self.adjust = np.zeros(info.n)          # cross-game shading adjustment per match

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg, p = self.config, self.p
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        self.res_in = np.clip(self.res, cfg.price_min, cfg.price_max).astype(np.float64)
        shade = np.clip(p.shade + self.adjust, 0.0, 50.0)
        self.target = np.clip(self.res + self.sign * shade, cfg.price_min, cfg.price_max).astype(np.float64)
        extreme = float(cfg.price_max if self.seller else cfg.price_min)
        self.a0 = extreme + p.opening * (self.target - extreme)

    def end_game(self, end) -> None:
        p = self.p
        if p.adapt_up or p.adapt_down:
            self.adjust = np.clip(self.adjust + np.where(end.deal, p.adapt_up, -p.adapt_down), -50.0, 50.0)

    # -- helpers ---------------------------------------------------------------
    def _better(self, a, b):
        return at_least_as_good(self.role, a, b)

    def _base(self, clock: float) -> np.ndarray:
        frac = clock ** (1.0 / self.p.psi)
        return self.a0 + (self.target - self.a0) * frac

    def _no_worse_than(self, x, floor):
        return np.maximum(x, floor) if self.seller else np.minimum(x, floor)

    # -- policy ------------------------------------------------------------------
    def act(self, obs):
        p, cfg, s = self.p, self.config, self.sign
        n, t = self.n, obs.t
        if obs.final_response:
            acc = self._better(obs.standing, self.res + s * p.final_margin) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)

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

        if t >= 1:
            stand = obs.standing
            ir = self._better(stand, self.res)
            acc = self._better(stand + s * p.accept_tol, my)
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
            acc &= ir & has_standing
            walk = (~acc & has_standing & (clock > p.walk_time)
                    & (s * (self.res - stand) > p.walk_gap))
        else:
            acc = np.zeros(n, bool)
            walk = np.zeros(n, bool)
        walk |= self.hopeless

        claim = claim_value = None
        kind = CLAIM_KINDS[int(p.claim_kind)]
        if kind != CLAIM_NONE and cfg.claims_enabled and clock > p.claim_time:
            claim = np.full(n, kind, np.int64)
            if kind == CLAIM_FINAL:
                claim_value = np.zeros(n, np.int64)
            else:
                stated = np.clip(self.res + s * p.claim_shade, cfg.price_min, cfg.price_max)
                stated = round_toward_self(self.role, stated)
                # never claim a limit beyond the own current offer
                claim_value = np.minimum(stated, my) if self.seller else np.maximum(stated, my)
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
