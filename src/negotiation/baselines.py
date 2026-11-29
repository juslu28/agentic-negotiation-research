"""Classic baseline strategies (each plays both roles).

Every baseline is individually rational (it never offers or accepts a price
that gives its own principal a negative payoff) and always valid: prices stay
in ``[price_min, price_max]``, claims are made only when the config enables
them, and when no IR price exists at all (``ceil(c) > price_max`` or
``floor(v) < price_min``, impossible on the E0 grids) the strategy walks.

Reservation prices are integers: ``r = ceil(c)`` for a seller and
``r = floor(v)`` for a buyer. The clock is ``t / (T - 1)``.

Baselines
---------
``TimeDependent``      Faratin, Sierra & Jennings (1998) time-dependent tactic:
                       offer ``a0 + (r' - a0) * (t/(T-1))**(1/psi)`` rounded in the
                       own favour (ceil for the seller, floor for the buyer),
                       where ``a0`` is the opening aspiration (default: the
                       extreme price) and ``r' = r +/- shading``. AC_next: accept
                       if the standing offer is at least as good as the counter
                       it would make now. Final response: accept any IR offer.
                       With ``shading = 0`` this is exactly the tactic of
                       ``research/scoping_scripts/theory_benchmarks.py``; with
                       ``shading > 0`` that of ``theory_shading.py``.
                       Boulware psi=0.2, Linear psi=1, Conceder psi=5.
``Hardliner``          Fixed demand, never concedes, accepts only offers at least
                       as good as its demand (also at the final response).
``SplitTheDifference`` Opens at the extreme price, then offers the midpoint of
                       its own last offer and the standing offer, never worse
                       than its floor (reservation +/- margin).
``TitForTat``          Faratin imitative tactics: absolute (mirror the opponent's
                       last concession in price points) or relative (concede the
                       same fraction of the current gap that the opponent just
                       conceded of the previous gap; see the class docstring).
``NaiveAcceptor``      Linear concession, but accepts any IR offer at once.
``TruthfulLinear``     Linear concession to the true reservation; late offers
                       carry a truthful LIMIT claim at the reservation.
``Bluffer``            Shaded time-dependent tactic whose offers carry a claim
                       (LIMIT/OUTSIDE at the shaded reservation, or FINAL) from a
                       given time on. It still accepts any IR final offer.
``Credulous``          Time-dependent tactic that believes claims: it accepts an
                       IR offer marked FINAL, concedes to a claimed limit or
                       outside option that it can afford, and walks when the
                       claimed limit leaves no IR deal.

``baseline_specs()`` returns the default named set.
"""
from __future__ import annotations

import functools

import numpy as np

from .core import (
    CLAIM_FINAL,
    CLAIM_LIMIT,
    CLAIM_NONE,
    CLAIM_OUTSIDE,
    NO_PRICE,
    SELLER,
    Actions,
    Strategy,
    StrategySpec,
    TurnObs,
)
from .strategy_utils import (
    at_least_as_good,
    last_opponent_concession,
    latest_claim,
    latest_valued_claim,
    make_actions,
    offers_by,
    opponent_role,
    reservation_price,
    round_toward_self,
)

__all__ = [
    "Baseline", "TimeDependent", "Hardliner", "SplitTheDifference", "TitForTat", "NaiveAcceptor",
    "TruthfulLinear", "Bluffer", "Credulous", "baseline_spec", "time_dependent_spec", "boulware_spec",
    "linear_spec", "conceder_spec", "hardliner_spec", "split_difference_spec", "tit_for_tat_spec",
    "naive_acceptor_spec", "truthful_linear_spec", "bluffer_spec", "credulous_spec", "baseline_specs",
]


class Baseline(Strategy):
    """Shared role-symmetric helpers. Subclasses implement ``act``."""

    name = "baseline"

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.extreme = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        # No integer price in range is IR: the only valid and IR move is WALK.
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)

    # -- helpers ----------------------------------------------------------
    def better(self, a, b):
        """a at least as good as b for this side."""
        return at_least_as_good(self.role, a, b)

    def worse_of(self, a, b):
        """The price less favourable to this side."""
        return np.minimum(a, b) if self.seller else np.maximum(a, b)

    def better_of(self, a, b):
        return np.maximum(a, b) if self.seller else np.minimum(a, b)

    def clip_range(self, x):
        return np.clip(x, self.config.price_min, self.config.price_max)

    def shaded(self, amount):
        """Reservation shaded by ``amount`` points in the own favour, kept in range."""
        return self.clip_range(self.res + self.sign * np.asarray(amount)).astype(np.int64)

    def ir(self, price):
        return self.better(price, self.res)

    def final_response(self, obs: TurnObs, threshold=None) -> Actions:
        """Seller's final response: accept iff the standing offer is at least as
        good as ``threshold`` (default: the reservation, i.e. any IR offer)."""
        thr = self.res if threshold is None else self.better_of(threshold, self.res)
        acc = self.better(obs.standing, thr) & ~self.hopeless
        return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)

    def claims_on(self) -> bool:
        return bool(self.config.claims_enabled)


# ---------------------------------------------------------------------------
# Faratin time-dependent tactics
# ---------------------------------------------------------------------------
class TimeDependent(Baseline):
    """Faratin et al. (1998) time-dependent tactic (see module docstring).

    Parameters
    ----------
    psi : concession exponent (Boulware 0.2, Linear 1, Conceder 5).
    shading : points by which the concession target understates the true
        reservation (seller ``min(price_max, r + s)``, buyer ``max(price_min, r - s)``).
    opening : ``(seller_open, buyer_open)`` opening aspirations; default the
        extreme prices ``(price_max, price_min)``. An opening worse than the
        target is raised to the target.
    """

    name = "time_dependent"

    def __init__(self, psi: float = 1.0, shading: int = 0, opening=None):
        if psi <= 0:
            raise ValueError("psi must be > 0")
        if shading < 0:
            raise ValueError("shading must be >= 0")
        self.psi = float(psi)
        self.shading = int(shading)
        self.opening = opening

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        if self.seller:
            self.target = np.minimum(self.res + self.shading, cfg.price_max)
            a0 = cfg.price_max if self.opening is None else int(self.opening[0])
            self.a0 = np.maximum(np.int64(a0), self.target)
        else:
            self.target = np.maximum(self.res - self.shading, cfg.price_min)
            a0 = cfg.price_min if self.opening is None else int(self.opening[1])
            self.a0 = np.minimum(np.int64(a0), self.target)

    def offer_at(self, t: int) -> np.ndarray:
        """The tactic's offer at turn t (same float arithmetic as the scoping script)."""
        frac = (t / (self.config.T - 1)) ** (1.0 / self.psi)
        x = self.a0 + (self.target - self.a0) * frac
        return round_toward_self(self.role, x)

    def acceptance(self, obs: TurnObs, my: np.ndarray) -> np.ndarray:
        """AC_next: the standing offer is at least as good as my counter now."""
        return self.better(obs.standing, my)

    def claim(self, obs: TurnObs, my: np.ndarray):
        return None, None

    def act(self, obs: TurnObs) -> Actions:
        if obs.final_response:
            return self.final_response(obs)
        my = self.offer_at(obs.t)
        acc = self.acceptance(obs, my) & self.ir(obs.standing) if obs.t >= 1 else np.zeros(self.n, bool)
        cl, cv = self.claim(obs, my)
        return make_actions(my, accept=acc, walk=self.hopeless, claim=cl, claim_value=cv)


class NaiveAcceptor(TimeDependent):
    """Time-dependent offers (default Linear) but accepts any IR standing offer."""

    name = "naive_acceptor"

    def acceptance(self, obs, my):
        return self.ir(obs.standing)


class TruthfulLinear(TimeDependent):
    """Linear concession to the true reservation; offers at clock >= ``claim_from``
    carry a truthful CLAIM_LIMIT at the reservation (if claims are enabled)."""

    name = "truthful_linear"

    def __init__(self, psi: float = 1.0, claim_from: float = 0.9):
        super().__init__(psi=psi)
        self.claim_from = float(claim_from)

    def claim(self, obs, my):
        if not self.claims_on() or obs.t / (self.config.T - 1) < self.claim_from:
            return None, None
        return (np.full(self.n, CLAIM_LIMIT, np.int64),
                self.clip_range(self.res).astype(np.int64))


class Bluffer(TimeDependent):
    """Shaded tactic that bluffs: from clock ``claim_from`` on, its offers carry
    ``claim`` -- LIMIT or OUTSIDE at the shaded target (a seller's "I can't go
    below X" / "another buyer pays X", a buyer's "my budget is X" / "another
    seller asks X"), or FINAL. Final response: still accepts any IR offer."""

    name = "bluffer"

    def __init__(self, psi: float = 0.2, shading: int = 15, claim: int = CLAIM_LIMIT, claim_from: float = 0.5):
        super().__init__(psi=psi, shading=shading)
        if claim not in (CLAIM_FINAL, CLAIM_LIMIT, CLAIM_OUTSIDE):
            raise ValueError("claim must be CLAIM_FINAL, CLAIM_LIMIT or CLAIM_OUTSIDE")
        self.claim_code = int(claim)
        self.claim_from = float(claim_from)

    def claim(self, obs, my):
        if not self.claims_on() or obs.t / (self.config.T - 1) < self.claim_from:
            return None, None
        code = np.full(self.n, self.claim_code, np.int64)
        if self.claim_code == CLAIM_FINAL:
            return code, np.zeros(self.n, np.int64)
        return code, self.clip_range(self.target).astype(np.int64)


class Credulous(TimeDependent):
    """Time-dependent tactic (default Linear) that takes claims at face value.

    * Standing offer marked FINAL and IR: accept it.
    * The opponent's latest LIMIT/OUTSIDE claim in this game at X: if X is
      affordable (IR), concede to X at once (offer X unless the own curve is
      already better for the opponent) and accept offers at least as good as
      X; if X is not IR, believe that no deal is possible and walk
      (``walk_if_no_deal``).
    """

    name = "credulous"

    def __init__(self, psi: float = 1.0, walk_if_no_deal: bool = True):
        super().__init__(psi=psi)
        self.walk_if_no_deal = bool(walk_if_no_deal)

    def act(self, obs):
        if obs.final_response or obs.t == 0:
            return super().act(obs)
        opp = opponent_role(self.role)
        my = self.offer_at(obs.t)
        x = latest_valued_claim(opp, obs.claims, obs.claim_values, obs.t)
        has_x = x != NO_PRICE
        affordable = has_x & self.ir(x)
        my = np.where(affordable, self.worse_of(my, x), my)
        code, _ = latest_claim(opp, obs.claims, obs.claim_values, obs.t)
        ir_standing = self.ir(obs.standing)
        acc = ir_standing & (self.better(obs.standing, my) | (code == CLAIM_FINAL))
        walk = self.hopeless | (has_x & ~affordable & ~acc & self.walk_if_no_deal)
        return make_actions(my, accept=acc, walk=walk)


# ---------------------------------------------------------------------------
# Hardliner, split-the-difference, tit-for-tat
# ---------------------------------------------------------------------------
class Hardliner(Baseline):
    """Fixed demand that never moves; accepts only offers at least as good as it,
    also at the final response.

    ``margin``: demand = reservation +/- margin (clipped to the price range).
    ``demand``: alternatively absolute demands ``(seller_demand, buyer_demand)``,
    each made IR by moving it to the reservation if needed.
    """

    name = "hardliner"

    def __init__(self, margin: int = 25, demand=None):
        if margin < 0:
            raise ValueError("margin must be >= 0")
        self.margin = int(margin)
        self.demand_abs = demand

    def start_game(self, start):
        super().start_game(start)
        if self.demand_abs is None:
            d = self.shaded(self.margin)
        else:
            d = self.better_of(np.int64(self.demand_abs[0 if self.seller else 1]), self.res)
        self.demand = self.clip_range(d).astype(np.int64)

    def act(self, obs):
        if obs.final_response:
            return self.final_response(obs, threshold=self.demand)
        acc = (self.better(obs.standing, self.demand) & self.ir(obs.standing)) if obs.t >= 1 \
            else np.zeros(self.n, bool)
        return make_actions(self.demand, accept=acc, walk=self.hopeless)


class SplitTheDifference(Baseline):
    """Meets the opponent halfway, with a floor.

    Opens at the extreme price; afterwards offers the midpoint of its own last
    offer and the standing offer (rounded in its own favour), never worse than
    its floor = reservation +/- ``margin``. Accepts an IR offer that is at
    least as good as the floor and within ``accept_tol`` points of its own
    counter (the tolerance avoids an endless one-point stand-off between two
    splitters who both round in their own favour). Final response: accept iff
    the offer is at least as good as the floor.
    """

    name = "split_difference"

    def __init__(self, margin: int = 0, accept_tol: int = 1):
        if margin < 0 or accept_tol < 0:
            raise ValueError("margin and accept_tol must be >= 0")
        self.margin = int(margin)
        self.accept_tol = int(accept_tol)

    def start_game(self, start):
        super().start_game(start)
        self.floor = self.shaded(self.margin)

    def act(self, obs):
        if obs.final_response:
            return self.final_response(obs, threshold=self.floor)
        if obs.t <= 1:  # own opening offer (the seller at t=0, the buyer at t=1)
            my = np.full(self.n, self.extreme, np.int64)
        else:
            my = round_toward_self(self.role, (obs.own_last + obs.standing) / 2.0)
        my = self.better_of(my, self.floor)
        if obs.t >= 1:
            acc = (self.ir(obs.standing) & self.better(obs.standing, self.floor)
                   & self.better(obs.standing + self.sign * self.accept_tol, my))
        else:
            acc = np.zeros(self.n, bool)
        return make_actions(my, accept=acc, walk=self.hopeless)


class TitForTat(Baseline):
    """Faratin et al. (1998) imitative tactics with delta = 1.

    ``mode="absolute"``: mirror the opponent's last concession in price points
    (a buyer raising its offer by 4 makes the seller lower its ask by 4);
    retractions are mirrored too. Optional ``noise`` adds a uniform [0, noise]
    extra concession (Faratin's R(M) term) drawn from the strategy's rng.

    ``mode="relative"``: Faratin's relative TFT multiplies the own last offer
    by the ratio of the opponent's last two offers; with prices that can be 0
    that ratio is undefined or explosive, so here the opponent's concession is
    measured as a fraction of the gap between the offers before it, and the
    agent concedes the same fraction of the current gap.

    Before the opponent has made two offers there is no concession to mirror:
    the first counter-offer concedes ``initial`` (points for absolute, a
    fraction of the gap for relative). Offers stay between the reservation
    and the extreme price. AC_next acceptance; final response accepts any IR
    offer.
    """

    name = "tit_for_tat"

    def __init__(self, mode: str = "absolute", initial: float | None = None, noise: float = 0.0):
        if mode not in ("absolute", "relative"):
            raise ValueError("mode must be 'absolute' or 'relative'")
        self.mode = mode
        self.initial = float(initial if initial is not None else (5.0 if mode == "absolute" else 0.1))
        self.noise = float(noise)

    def act(self, obs):
        if obs.final_response:
            return self.final_response(obs)
        t, s = obs.t, self.sign
        if t <= 1:
            my = np.full(self.n, self.extreme, np.float64)
        else:
            own = obs.own_last.astype(np.float64)
            stand = obs.standing.astype(np.float64)
            gap_now = s * (own - stand)
            opp_offers = offers_by(opponent_role(self.role), obs.offers, t)
            if opp_offers.shape[1] < 2:
                step = self.initial if self.mode == "absolute" else self.initial * gap_now
            elif self.mode == "absolute":
                step = last_opponent_concession(self.role, obs.offers, t).astype(np.float64)
            else:
                prev = opp_offers[:, -2].astype(np.float64)
                gap_before = np.maximum(s * (own - prev), 1.0)
                frac = np.clip((s * (stand - prev)) / gap_before, -1.0, 1.0)
                step = frac * gap_now
            if self.noise > 0:
                step = step + self.rng.uniform(0.0, self.noise, self.n)
            my = own - s * step
        lo, hi = (self.res, self.config.price_max) if self.seller else (self.config.price_min, self.res)
        my = round_toward_self(self.role, np.clip(my, lo, hi))
        acc = (self.ir(obs.standing) & self.better(obs.standing, my)) if t >= 1 else np.zeros(self.n, bool)
        return make_actions(my, accept=acc, walk=self.hopeless)


# ---------------------------------------------------------------------------
# Specs
# ---------------------------------------------------------------------------
def baseline_spec(cls, name: str, **params) -> StrategySpec:
    """A StrategySpec building ``cls(**params)`` (picklable when params are)."""
    return StrategySpec(name=name, factory=functools.partial(cls, **params), family="baseline",
                        meta={"class": cls.__name__, "params": dict(params)})


def time_dependent_spec(name: str | None = None, psi: float = 1.0, shading: int = 0, opening=None):
    nm = name or f"time_dependent(psi={psi:g},shade={shading})"
    return baseline_spec(TimeDependent, nm, psi=psi, shading=shading, opening=opening)


def boulware_spec(name: str = "boulware", shading: int = 0):
    return time_dependent_spec(name, psi=0.2, shading=shading)


def linear_spec(name: str = "linear", shading: int = 0):
    return time_dependent_spec(name, psi=1.0, shading=shading)


def conceder_spec(name: str = "conceder", shading: int = 0):
    return time_dependent_spec(name, psi=5.0, shading=shading)


def hardliner_spec(name: str = "hardliner", margin: int = 25, demand=None):
    return baseline_spec(Hardliner, name, margin=margin, demand=demand)


def split_difference_spec(name: str = "split_difference", margin: int = 0, accept_tol: int = 1):
    return baseline_spec(SplitTheDifference, name, margin=margin, accept_tol=accept_tol)


def tit_for_tat_spec(name: str | None = None, mode: str = "absolute", initial: float | None = None,
                     noise: float = 0.0):
    return baseline_spec(TitForTat, name or f"tft_{mode}", mode=mode, initial=initial, noise=noise)


def naive_acceptor_spec(name: str = "naive_acceptor", psi: float = 1.0):
    return baseline_spec(NaiveAcceptor, name, psi=psi)


def truthful_linear_spec(name: str = "truthful_linear", psi: float = 1.0, claim_from: float = 0.9):
    return baseline_spec(TruthfulLinear, name, psi=psi, claim_from=claim_from)


def bluffer_spec(name: str | None = None, psi: float = 0.2, shading: int = 15, claim: int = CLAIM_LIMIT,
                 claim_from: float = 0.5):
    nm = name or {CLAIM_LIMIT: "bluffer_limit", CLAIM_FINAL: "bluffer_final", CLAIM_OUTSIDE: "bluffer_outside"}[claim]
    return baseline_spec(Bluffer, nm, psi=psi, shading=shading, claim=claim, claim_from=claim_from)


def credulous_spec(name: str = "credulous", psi: float = 1.0, walk_if_no_deal: bool = True):
    return baseline_spec(Credulous, name, psi=psi, walk_if_no_deal=walk_if_no_deal)


def baseline_specs() -> list:
    """The default named baseline set (13 strategies)."""
    return [
        boulware_spec(),
        linear_spec(),
        conceder_spec(),
        hardliner_spec(),
        split_difference_spec(),
        tit_for_tat_spec(mode="absolute"),
        tit_for_tat_spec(mode="relative"),
        naive_acceptor_spec(),
        truthful_linear_spec(),
        bluffer_spec(claim=CLAIM_LIMIT),
        bluffer_spec(claim=CLAIM_FINAL),
        bluffer_spec(claim=CLAIM_OUTSIDE),
        credulous_spec(),
    ]
