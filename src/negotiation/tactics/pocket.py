"""The tier-1 "pocket rule" family (design sections 3 and 4.2(c)): three numbers a person can carry.

A pocket rule is an open-loop offer schedule plus one acceptance rule:

* **Opening fraction** ``o`` in [0, 1]: open ``o`` of the way from the own extreme price (the top
  of the range for a seller, the bottom for a buyer) toward the own limit ``r`` (``ceil(c)`` for a
  seller, ``floor(v)`` for a buyer): ``x_0 = E + o * (r - E)``, never worse than the floor.
* **Per-round concession fraction** ``k`` in [0, 1]: each round give up ``k`` of the remaining gap
  between the current offer and the floor: ``x_j = F + (x_0 - F) * (1 - k) ** j`` for the j-th own
  offer (j = 0 .. T/2 - 1).
* **Final margin** ``margin`` in whole points (0 to 50): the floor is ``F = r + margin`` for a seller
  and ``r - margin`` for a buyer (clipped to the price range): it never goes within ``margin`` points
  of its limit.

Offers are rounded in the own favour and clipped to the price range. **Acceptance**: it accepts
any offer at least as good as the offer it would make next (at the seller's final response, the
next scheduled offer ``x_{T/2}``). Every offer and acceptance is at least as good as the floor, so
the rule is individually rational; it walks only when no whole price in range is (design A1).

``decode(u)`` maps the unit cube [0, 1]^3 to parameters, rounded to what a person would write down
(whole percent for the two fractions, whole points for the margin), so the plain-language
description from :func:`describe` is exactly the rule that is played. ``encode`` is the inverse.

This file is a single-file strategy module (it passes the firewall's static scan); the
StrategySpec factory ``pocket_spec`` is in ``negotiation.tactics``.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from negotiation.core import NO_PRICE, SELLER, BUYER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price

__all__ = ["PocketParams", "PocketRule", "decode", "encode", "describe", "DIM", "PARAM_NAMES", "MARGIN_MAX"]

DIM = 3
PARAM_NAMES = ("open_frac", "concede_frac", "margin")
MARGIN_MAX = 50


@dataclass(frozen=True)
class PocketParams:
    open_frac: float = 0.2      # 0 = open at the extreme price, 1 = open at the floor
    concede_frac: float = 0.3   # share of the remaining gap to the floor given up per round
    margin: int = 5             # whole points kept beyond the limit

    def __post_init__(self):
        if not (0.0 <= self.open_frac <= 1.0 and 0.0 <= self.concede_frac <= 1.0):
            raise ValueError("open_frac and concede_frac must be in [0, 1]")
        if int(self.margin) != self.margin or not 0 <= self.margin <= MARGIN_MAX:
            raise ValueError(f"margin must be a whole number in [0, {MARGIN_MAX}]")

    def as_dict(self) -> dict:
        return {"open_frac": self.open_frac, "concede_frac": self.concede_frac, "margin": int(self.margin)}


def decode(u) -> PocketParams:
    """Map u in [0, 1]^3 (values outside are clipped) to parameters (whole percent, whole points)."""
    u = np.clip(np.asarray(u, dtype=np.float64), 0.0, 1.0)
    if u.shape != (DIM,):
        raise ValueError(f"expected a vector of length {DIM}")
    return PocketParams(round(float(u[0]), 2), round(float(u[1]), 2), int(round(float(u[2]) * MARGIN_MAX)))


def encode(params: PocketParams) -> np.ndarray:
    """Inverse of :func:`decode`: ``decode(encode(p)) == p`` for every valid ``p``."""
    return np.array([params.open_frac, params.concede_frac, params.margin / MARGIN_MAX], dtype=np.float64)


def _pct(x: float) -> str:
    return f"{round(100 * x):d}%"


def describe(params: PocketParams, role=None) -> str:
    """Plain-language statement of the rule; ``role`` SELLER, BUYER or None (both)."""
    o, k, m = params.open_frac, params.concede_frac, int(params.margin)
    end = {SELLER: "the top of the price range", BUYER: "the bottom of the price range",
           None: "your end of the price range (the top if you sell, the bottom if you buy)"}[role]
    if o <= 0:
        opening = f"Open at {end}"
    elif o >= 1:
        opening = "Open at your floor"
    else:
        opening = f"Open {_pct(o)} of the way from {end} toward your limit"
    if k <= 0:
        move = "never move from that price"
    elif k >= 1:
        move = "then go straight to your floor"
    else:
        move = f"give up {_pct(k)} of the remaining gap to your floor each round"
    floor = ("your floor is your limit itself" if m == 0 else
             f"never go within {m} point{'s' if m != 1 else ''} of your limit (that is your floor)")
    return (f"{opening}, {move}, and {floor}. Accept any offer at least as good as the offer you "
            "would make next.")


class PocketRule(Strategy):
    """Pocket rule: open part of the way toward your limit, give up a fixed share of the remaining gap each
    round, and keep a fixed margin from your limit.

    As a seller, it opens below the top of the price range and lowers its ask each round by a fixed
    share of the distance to its floor (its limit plus a margin). As a buyer, it opens above the
    bottom of the range and raises its bid the same way toward its limit minus the margin. Its offers
    do not depend on what the other side does.

    Accepting: it takes any offer at least as good as the offer it would make next, also at the very
    end.
    """

    family = "pocket"
    plain_name = "Pocket Rule"
    name = "pocket"

    def __init__(self, open_frac: float = 0.2, concede_frac: float = 0.3, margin: int = 5):
        self.p = PocketParams(float(open_frac), float(concede_frac), int(margin))

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.r = reservation_price(self.role, self.value)
        E = cfg.price_max if self.seller else cfg.price_min
        self.hopeless = (self.r > cfg.price_max) if self.seller else (self.r < cfg.price_min)
        self.F = np.clip(self.r + self.s * self.p.margin, cfg.price_min, cfg.price_max).astype(np.float64)
        x0 = E + self.p.open_frac * (self.r - E)
        self.x0 = np.maximum(x0, self.F) if self.seller else np.minimum(x0, self.F)

    def schedule(self, j: int) -> np.ndarray:
        """The j-th own offer (j = T/2 is the 'next offer' at the seller's final response)."""
        x = self.F + (self.x0 - self.F) * (1.0 - self.p.concede_frac) ** j
        rx = np.round(x)
        x = np.where(np.abs(x - rx) < 1e-9, rx, x)
        p = (np.ceil(x) if self.seller else np.floor(x)).astype(np.int64)
        return np.clip(p, self.config.price_min, self.config.price_max).astype(np.int64)

    def act(self, obs):
        my = self.schedule(obs.t // 2)
        st = obs.standing
        acc = (st != NO_PRICE) & (self.s * (st - my) >= 0) & (self.s * (st - self.r) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        return make_actions(my, accept=acc, walk=self.hopeless)
