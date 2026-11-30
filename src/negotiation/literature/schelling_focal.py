"""Schelling focal point (Schelling 1960; commitment after Schelling 1956).

Development-half literature family; spec in ``research/literature_library.md``.
The delegate opens at its extreme price. The focal price F is the multiple of G
nearest to the midpoint of the two opening offers (the seller's at t = 0, the
buyer's at t = 1; exact halves round up for both roles). If F is not IR, it
becomes the IR multiple of G closest to the midpoint (seller: the smallest
multiple >= r; buyer: the largest <= r), or r if none is in the price range.
The buyer at t = 1 computes F with its own opening at the extreme, accepts the
seller's opening iff it is at least as good as F, and otherwise opens at the
extreme. From its second own turn on the delegate offers F and accepts iff the
standing offer is at least as good as F, also at the final response.
Instance 1: G = 10; instance 2: G = 5.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class SchellingFocalPoint(Strategy):
    name = "lit_schelling_focal"

    def __init__(self, G: int = 10):
        if int(G) != G or G < 1:
            raise ValueError("G must be a positive integer")
        self.G = int(G)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = 1 if self.role == SELLER else -1
        self.r = reservation_price(self.role, self.value)
        self.e = cfg.price_max if self.s > 0 else cfg.price_min
        self.hopeless = self.s * (self.e - self.r) < 0
        self.lo = np.clip(np.minimum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.hi = np.clip(np.maximum(self.r, self.e), cfg.price_min, cfg.price_max)

    def reply(self, obs, offer, accept):
        b = obs.standing
        acc = np.asarray(accept, bool) & (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if obs.t == 0:
            acc = np.zeros(self.n, bool)
        return make_actions(np.clip(offer, self.lo, self.hi), accept=acc, walk=self.hopeless)

    def focal(self, seller_open, buyer_open):
        cfg, G = self.config, self.G
        mid = (np.asarray(seller_open, np.float64) + np.asarray(buyer_open, np.float64)) / 2.0
        F = G * np.floor(_snap(mid / G + 0.5))
        F = np.clip(F, cfg.price_min, cfg.price_max)
        r = self.r.astype(np.float64)
        if self.s > 0:
            alt = G * np.ceil(_snap(r / G))
            alt = np.where(alt > cfg.price_max, r, alt)
            F = np.where(F < r, alt, F)
        else:
            alt = G * np.floor(_snap(r / G))
            alt = np.where(alt < cfg.price_min, r, alt)
            F = np.where(F > r, alt, F)
        return F.astype(np.int64)

    def act(self, obs):
        t, b, off = obs.t, obs.standing, obs.offers
        extreme = np.full(self.n, self.e, np.int64)
        if t == 0:
            return self.reply(obs, extreme, np.zeros(self.n, bool))
        if self.s < 0 and t == 1:
            F = self.focal(off[:, 0], extreme)
            return self.reply(obs, extreme, self.s * (b - F) >= 0)
        F = self.focal(off[:, 0], off[:, 1])
        return self.reply(obs, F, self.s * (b - F) >= 0)
