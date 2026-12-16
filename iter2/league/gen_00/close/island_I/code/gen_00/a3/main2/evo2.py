"""Floor-and-descent family with a randomized soft close (a3, evolution lens).

Each role concedes along a power curve from an opening fraction of its own room to a floor fraction and accepts
any standing offer at least as good as its next own offer. At its last decision it accepts down to a softer
fraction, but only in a random share ``*_p`` of games (drawn once per game from the engine's generator), so that
holding out for the soft close does not pay better than taking the floor. Fractions are of the own room:
seller room = price_max - ceil(c), buyer room = floor(v) - price_min.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class Evo2(Strategy):
    name = "evo2"

    def __init__(self, s_open=0.8, s_floor=0.4, s_exp=2.0, s_final=0.4, s_p=0.0,
                 b_open=0.8, b_floor=0.4, b_exp=2.0, b_ult=0.4, b_final=0.4, b_p=0.0):
        self.sp = (float(s_open), float(s_floor), float(s_exp), float(s_final), float(s_p))
        self.bp = (float(b_open), float(b_floor), float(b_exp), float(b_ult), float(b_final), float(b_p))

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        if self.seller:
            self.room = np.maximum(cfg.price_max - self.res, 0).astype(np.float64)
        else:
            self.room = np.maximum(self.res - cfg.price_min, 0).astype(np.float64)
        self.soft = self.rng.random(self.n) < (self.sp[4] if self.seller else self.bp[5])

    def _price(self, frac):
        """Price at fraction ``frac`` of the own room away from the reservation, rounded in the own favour."""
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
            s_open, s_floor, s_exp, s_final, _ = self.sp
            ask = self._price(s_floor + (s_open - s_floor) * (1.0 - x ** s_exp))
            if obs.final_response:
                thr = np.where(self.soft, self._price(min(s_final, s_floor)), self._price(s_floor))
                acc = has & (stand >= thr) & (stand >= self.res)
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            acc = has & (stand >= ask) & (stand >= self.res)
            return make_actions(ask, accept=acc)
        b_open, b_floor, b_exp, b_ult, b_final, _ = self.bp
        if t >= cfg.T - 1:
            bid = self._price(b_ult)
            thr = np.where(self.soft, np.maximum(self._price(b_final), bid), bid)
            acc = has & (stand <= thr) & (stand <= self.res)
        else:
            bid = self._price(b_floor + (b_open - b_floor) * (1.0 - x ** b_exp))
            acc = has & (stand <= bid) & (stand <= self.res)
        return make_actions(bid, accept=acc)
