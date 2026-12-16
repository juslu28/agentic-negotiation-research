"""Ratchet: a committed floor with a skimming path (league agent a6).

Seller: asks fall from an opening to a floor F = c + f (100 - c) (the posted price for f = 0.5) by its last
ask; it accepts a bid at or above the ask it is about to make, and at the final response a bid >= c + ft (100 - c).
Buyer: bids rise toward a cap B = v (1 - f); it accepts an ask at or below the bid it is about to make; its
last bid is an ultimatum min(B, seller's last ask - k x its last concession step - d): it reads a conceding
seller's path downward but never pays more than B, so naming high asks earns nothing.
Uses only the own value, the public parameters and the offers so far.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class Ratchet(Strategy):
    name = "ratchet"

    def __init__(self, fs: float = 0.5, fb: float = 0.5, open_s: float = 0.85, open_b: float = 0.9,
                 es: float = 1.0, eb: float = 1.0, k: float = 0.5, d: float = 1.0, ft: float = 0.5,
                 gap: float = 0.0, fa: float = -1.0, sa8: float = -1.0):
        self.fs, self.fb, self.open_s, self.open_b = float(fs), float(fb), float(open_s), float(open_b)
        self.es, self.eb, self.k, self.d, self.ft, self.gap = float(es), float(eb), float(k), float(d), float(ft), float(gap)
        self.fa = self.fb if fa < 0 else float(fa)          # buyer: the last ask it still accepts (fraction kept)
        self.sa8 = float(sa8)                               # seller: bid accepted at its last ask turn (-1: the ask)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg, v = self.config, self.value
        self.seller = self.role == SELLER
        if self.seller:
            self.res = np.ceil(v).astype(np.int64)
            self.floor = np.maximum(np.ceil(v + self.fs * (cfg.price_max - v)), self.res).astype(np.int64)
            self.open = np.maximum(np.ceil(v + self.open_s * (cfg.price_max - v)), self.floor).astype(np.int64)
            self.thr = np.maximum(np.ceil(v + self.ft * (cfg.price_max - v)), self.res).astype(np.int64)
        else:
            self.res = np.floor(v).astype(np.int64)
            self.floor = np.minimum(np.floor(v - self.fb * (v - cfg.price_min)), self.res).astype(np.int64)
            self.open = np.minimum(np.floor(v - self.open_b * (v - cfg.price_min)), self.floor).astype(np.int64)
            self.cap = np.minimum(np.floor(v - self.fa * (v - cfg.price_min)), self.res).astype(np.int64)

    def _path(self, j: int, last: int, e: float):
        g = (1.0 - j / last) ** e if j < last else 0.0
        x = self.floor + (self.open - self.floor) * g
        return (np.ceil(x - 1e-9) if self.seller else np.floor(x + 1e-9)).astype(np.int64)

    def act(self, obs):
        n, t, stand = self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        if self.seller:
            if obs.final_response:
                acc = has & (stand >= self.thr)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            my = self._path(t // 2, 4, self.es)
            lim = my
            if t == 8 and self.sa8 >= 0:
                lim = np.maximum(np.ceil(self.value + self.sa8 * (self.config.price_max - self.value)), self.res).astype(np.int64)
            acc = has & (stand >= lim) & (t >= 1)
            return make_actions(my, accept=acc)
        j = t // 2
        if j < 4:
            my = self._path(j, 4, self.eb)
            return make_actions(my, accept=has & (stand <= my))
        prev = obs.offers[:, t - 3]
        step = np.where(has & (prev != NO_PRICE), np.maximum(prev - stand, 0), 0)
        read = np.floor(stand - self.k * step - self.d + 1e-9).astype(np.int64)
        my = np.where(has, np.minimum(self.floor, read), self.floor)
        my = np.maximum(my, self.config.price_min)
        take = has & (stand <= self.cap)
        return make_actions(my, accept=take)
