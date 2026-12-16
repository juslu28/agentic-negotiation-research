"""Gate: a committed final price with a concession path that only ever moves in its own favour.

Seller: asks fall from c + f0 (100 - c) to the gate c + f (100 - c) at its last ask; it accepts a bid at
least as good as the ask it is about to make, and at the final response only bids >= c + g (100 - c).
Buyer (it names the last price): bids rise from b0 v to the gate fb v at its last bid; it accepts an ask no
worse than the bid it is about to make. Asks never go below the buyer's best bid; bids never go above the
seller's best ask. Nothing the opponent does moves the gate against it, so no attacker beats "take the gate".
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class Gate(Strategy):
    name = "gate"

    def __init__(self, f: float = 0.5, f0: float = 0.8, es: float = 1.0, g: float = 0.5,
                 fb: float = 0.5, b0: float = 0.0, eb: float = 3.0, kap: float = 1.0, hb: float = 0.0):
        self.f, self.f0, self.es, self.g = float(f), float(f0), float(es), float(g)
        self.fb, self.b0, self.eb, self.kap = float(fb), float(b0), float(eb), float(kap)
        self.hb = float(hb)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.lo, self.hi = cfg.price_min, cfg.price_max
        self.m = cfg.T // 2
        if self.seller:
            self.r = np.ceil(self.value).astype(np.int64)
            self.hopeless = self.r > self.hi
        else:
            self.r = np.floor(self.value).astype(np.int64)
            self.hopeless = self.r < self.lo

    def _ask(self, k):
        x = k / (self.m - 1)
        fr = self.f0 + (self.f - self.f0) * x ** self.es
        p = np.ceil(self.value + fr * (self.hi - self.value) - 1e-9).astype(np.int64)
        return np.clip(np.maximum(p, self.r), self.lo, self.hi)

    def _bid(self, k):
        x = k / (self.m - 1)
        fr = self.b0 + (self.fb - self.b0) * x ** self.eb
        p = np.floor(self.lo + fr * (self.value - self.lo) + 1e-9).astype(np.int64)
        return np.clip(np.minimum(p, self.r), self.lo, self.hi)

    def act(self, obs):
        n, t, stand = self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        k = t // 2
        if self.seller:
            if obs.final_response:
                thr = np.maximum(np.ceil(self.value + self.g * (self.hi - self.value) - 1e-9), self.r)
                acc = has & (stand >= thr) & ~self.hopeless
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            my = self._ask(k)
            bids = obs.offers[:, 1:t:2] if t >= 2 else np.full((n, 1), NO_PRICE, np.int64)
            best = bids.max(axis=1) if bids.shape[1] else np.full(n, NO_PRICE, np.int64)
            my = np.maximum(my, best)                       # never ask less than a bid already made
            acc = has & (stand >= my) & (stand >= self.r) & ~self.hopeless
            return make_actions(my, accept=acc, walk=self.hopeless)
        my = self._bid(k)
        asks = obs.offers[:, 0:t:2]
        low = np.where(asks == NO_PRICE, self.hi + 1, asks).min(axis=1)
        if k == self.m - 1 and self.kap < 1.0:              # last bid: shade below a low last ask
            shade = np.floor(self.kap * low + 1e-9).astype(np.int64)
            my = np.minimum(my, np.maximum(shade, self.lo))
        my = np.clip(np.minimum(my, low), self.lo, None)     # never bid more than an ask already made
        take = my
        if k == self.m - 1 and self.hb > 0.0:               # last turn: the ask it would still take
            take = np.maximum(my, np.floor(self.lo + self.hb * (self.value - self.lo) + 1e-9).astype(np.int64))
        acc = has & (stand <= take) & (stand <= self.r) & ~self.hopeless
        return make_actions(my, accept=acc, walk=self.hopeless)
