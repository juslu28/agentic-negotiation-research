"""PonPokoAgent (ANAC 2017 winner; Aydogan et al. 2021), single-issue version.

Development-half literature family; spec in ``research/literature_library.md``.
At the start of each game the delegate draws one of five patterns uniformly from
its own random stream. With w = min(tau, 1) and coefficient scale c (1 as
published):
(1) H = 1 - 0.1cw, L = 1 - 0.1cw - |sin(40w)|;  (2) H = 1 - 0.1cw, L = 1 - 0.22cw;
(3) H = 1 - 0.1cw, L = 1 - 0.15cw - |sin(20w)|;
(4) H = 1 - 0.05cw, L = 1 - 0.1cw (w <= 0.99) or 1 - 0.3cw (w > 0.99);
(5) H = 1 - 0.15cw|sin(20w)|, L = 1 - 0.21cw|sin(20w)|; L and H clipped to [0, 1].
It offers an integer price drawn uniformly between P(L) and P(H) and accepts iff
the standing offer's own utility exceeds L (strictly), also at the final response.
Instance 1: c = 1; instance 2: c = 2 (every time coefficient doubled).
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class PonPokoAgent(Strategy):
    name = "lit_ponpoko"

    def __init__(self, scale: float = 1.0):
        if scale <= 0:
            raise ValueError("scale must be > 0")
        self.scale = float(scale)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = 1 if self.role == SELLER else -1
        self.r = reservation_price(self.role, self.value)
        self.e = cfg.price_max if self.s > 0 else cfg.price_min
        self.R = self.s * (self.e - self.r)
        self.hopeless = self.R < 0
        self.lo = np.clip(np.minimum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.hi = np.clip(np.maximum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.pattern = self.rng.integers(0, 5, size=self.n)

    def util(self, p):
        p = np.asarray(p, dtype=np.float64)
        num = self.s * (p - self.r)
        room = self.R.astype(np.float64)
        x = np.where(room > 0, num / np.where(room > 0, room, 1.0), (num >= 0) * 1.0)
        return np.clip(x, 0.0, 1.0)

    def price(self, x):
        raw = _snap(self.r + self.s * np.asarray(x, dtype=np.float64) * np.maximum(self.R, 0))
        p = np.ceil(raw) if self.s > 0 else np.floor(raw)
        return np.clip(p, self.lo, self.hi).astype(np.int64)

    def bounds(self, w):
        c = self.scale
        s40, s20 = abs(math.sin(40.0 * w)), abs(math.sin(20.0 * w))
        high = np.array([1 - 0.1 * c * w, 1 - 0.1 * c * w, 1 - 0.1 * c * w, 1 - 0.05 * c * w,
                         1 - 0.15 * c * w * s20])
        low = np.array([1 - 0.1 * c * w - s40, 1 - 0.22 * c * w, 1 - 0.15 * c * w - s20,
                        1 - 0.1 * c * w if w <= 0.99 else 1 - 0.3 * c * w, 1 - 0.21 * c * w * s20])
        h = np.clip(high[self.pattern], 0.0, 1.0)
        return np.minimum(np.clip(low[self.pattern], 0.0, 1.0), h), h

    def act(self, obs):
        b = obs.standing
        w = 1.0 if obs.final_response else min(obs.t / (self.config.T - 1), 1.0)
        low, high = self.bounds(w)
        acc = (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless & (self.util(b) > low)
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        p_low, p_high = self.price(low), self.price(high)
        offer = self.rng.integers(np.minimum(p_low, p_high), np.maximum(p_low, p_high), endpoint=True)
        if obs.t == 0:
            acc = np.zeros(self.n, bool)
        return make_actions(np.clip(offer, self.lo, self.hi), accept=acc, walk=self.hopeless)
