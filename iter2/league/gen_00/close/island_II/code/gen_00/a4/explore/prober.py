"""Prober (a4): hold-and-screen with a committed floor.

Seller: asks c + s_j * (100 - c) at its j-th offer; before the end it accepts a bid at or above
c + sa_j * (100 - c); at the final response it accepts a bid at or above c + sfin * (100 - c).
Buyer: bids v * (1 - g_j) at its j-th offer and accepts an ask at or below v * (1 - ga_j); its last bid is
the take-it-or-leave-it price v * (1 - g_4). The floors (sfin, min sa, min g, min ga) are commitments: no
opponent, whatever it does, gets a better price.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class Prober(Strategy):
    name = "prober"

    def __init__(self, s=(0.9, 0.9, 0.9, 0.9, 0.9), sa=None, sfin=0.4,
                 g=(0.9, 0.8, 0.7, 0.6, 0.5), ga=None):
        self.s = tuple(float(x) for x in s)
        self.sa = self.s if sa is None else tuple(float(x) for x in sa)
        self.sfin = float(sfin)
        self.g = tuple(float(x) for x in g)
        self.ga = self.g if ga is None else tuple(float(x) for x in ga)

    def _lvl(self, f):
        cfg, v = self.config, np.asarray(self.value, np.float64)
        if self.seller:
            return np.clip(np.ceil(v + f * (cfg.price_max - v) - 1e-9).astype(np.int64), self.res, cfg.price_max)
        return np.clip(np.floor(v - f * (v - cfg.price_min) + 1e-9).astype(np.int64), cfg.price_min, self.res)

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(self.value, np.float64)
        self.seller = self.role == SELLER
        self.res = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)
        fr, fa = (self.s, self.sa) if self.seller else (self.g, self.ga)
        self.ask = [self._lvl(f) for f in fr]
        self.thr = [self._lvl(f) for f in fa]
        self.fin = self._lvl(self.sfin) if self.seller else None

    def act(self, obs):
        n, t, stand = self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        j = min(t // 2, 4)
        if self.seller:
            if obs.final_response:
                acc = has & (stand >= self.fin) & (stand >= self.res)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            acc = has & (stand >= self.thr[j]) & (t >= 1)
            return make_actions(self.ask[j], accept=acc)
        acc = has & (stand <= self.thr[j])
        return make_actions(self.ask[j], accept=acc)
