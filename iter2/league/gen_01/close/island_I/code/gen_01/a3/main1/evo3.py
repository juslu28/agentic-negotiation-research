"""Hidden-threshold family (a3, evolution lens; generation 1).

Offers follow a power curve between two fractions of the own room (possibly flat and extreme, so that they say
little about the own limit); acceptance uses separate, unannounced thresholds: one before the last decision,
one at the last decision, and (seller only) a softer one used in a random share of games.
Fractions are of the own room: seller room = price_max - ceil(c), buyer room = floor(v) - price_min.
Borrowed: the "flat extreme offers, hidden acceptance" idea is read off the generation-0 replays of island II's
leaders (a4, a5); the code is my own.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class Evo3(Strategy):
    name = "evo3"

    def __init__(self, s_open=0.9, s_floor=0.9, s_exp=1.0, s_early=0.6, s_acc=0.4, s_soft=0.1, s_p=0.0,
                 b_open=0.9, b_floor=0.9, b_exp=1.0, b_early=0.6, b_ult=0.45):
        self.sp = tuple(float(x) for x in (s_open, s_floor, s_exp, s_early, s_acc, s_soft, s_p))
        self.bp = tuple(float(x) for x in (b_open, b_floor, b_exp, b_early, b_ult))

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        if self.seller:
            self.room = np.maximum(cfg.price_max - self.res, 0).astype(np.float64)
        else:
            self.room = np.maximum(self.res - cfg.price_min, 0).astype(np.float64)
        self.soft = self.rng.random(self.n) < (self.sp[6] if self.seller else 0.0)

    def _price(self, frac):
        cfg = self.config
        if self.seller:
            x = np.ceil(self.res + frac * self.room - 1e-9)
            return np.clip(x, self.res, cfg.price_max).astype(np.int64)
        x = np.floor(self.res - frac * self.room + 1e-9)
        return np.clip(x, cfg.price_min, self.res).astype(np.int64)

    def act(self, obs):
        cfg, t, stand = self.config, obs.t, obs.standing
        has = stand != NO_PRICE
        n_own = cfg.T // 2
        x = min(t // 2, n_own - 1) / (n_own - 1)
        if self.seller:
            s_open, s_floor, s_exp, s_early, s_acc, s_soft, _ = self.sp
            if obs.final_response:
                thr = np.where(self.soft, self._price(min(s_soft, s_acc)), self._price(s_acc))
                acc = has & (stand >= thr) & (stand >= self.res)
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            frac = s_floor + (s_open - s_floor) * (1.0 - x ** s_exp)
            ask = self._price(frac)
            acc = has & (stand >= self._price(min(frac, max(s_early, s_acc)))) & (stand >= self.res)
            return make_actions(ask, accept=acc)
        b_open, b_floor, b_exp, b_early, b_ult = self.bp
        if t >= cfg.T - 1:
            bid = self._price(b_ult)
            acc = has & (stand <= bid) & (stand <= self.res)
            return make_actions(bid, accept=acc)
        frac = b_floor + (b_open - b_floor) * (1.0 - x ** b_exp)
        bid = self._price(max(frac, b_ult))
        acc = has & (stand <= self._price(min(max(frac, b_ult), max(b_early, b_ult)))) & (stand <= self.res)
        return make_actions(bid, accept=acc)
