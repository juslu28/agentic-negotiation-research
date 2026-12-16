"""SignalFloor (a4): hold high, keep a committed floor, and make the floor readable from the last two offers.

Fractions are positions in the own room (0 = own limit, 1 = the extreme price).

Seller: asks position ``hold`` until turn 4. Its floor F is position ``sfin``. Its last two asks are
F + 4 D and F + 3 D (D = a quarter of the gap between the hold and F, a whole number), so the floor is the
last ask minus ``k`` = 3 times the last step. It accepts bids at or above positions ``sa`` on the way and any
bid at or above F at the final response.
Buyer: mirror. Its cap C is position ``gcap``; it bids C - 4 D, C - 4 D, C - 4 D, C - 3 D and then C as a
take-it-or-leave-it price; it accepts asks at or below positions ``ga`` on the way and at or below C at its
last turn.

With ``sig`` set, the seller's last two asks point to position ``sig`` (the middle of the room) instead of F:
the readable price is the best posted price, and F stays private for opponents that bid without reading.

With ``gacc`` set, the buyer still accepts a last ask up to position ``gacc`` (above its last bid C).

Nobody trades past F or the buyer's last acceptable ask. An opponent that reads the pattern gets exactly the posted-price outcome, which
leaves this side 2 f (1 - f) of the pie; guessing lower gets nothing.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class SignalFloor(Strategy):
    name = "signal_floor"

    def __init__(self, hold=0.9, sfin=0.4, sa=(0.9, 0.9, 0.9, 0.5, 0.4), gcap=0.45, ga=(0.5, 0.5, 0.5, 0.5),
                 lo=0.9, k=3, sig=-1.0, gacc=-1.0):
        self.gacc = float(gacc)                    # buyer: the last ask it still accepts (default: the cap C)
        self.sig = float(sig)                      # seller: the position its last two asks point to (default: the floor)
        self.hold, self.sfin, self.gcap, self.lo, self.k = float(hold), float(sfin), float(gcap), float(lo), int(k)
        self.sa = tuple(float(x) for x in sa)
        self.ga = tuple(float(x) for x in ga)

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
        k = self.k
        if self.seller:
            F, hi = self._lvl(self.sfin), self._lvl(self.hold)
            S = np.maximum(self._lvl(self.sig), F) if self.sig >= 0 else F
            D = np.maximum(hi - S, 0) // (k + 1)
            self.lim = F
            self.path = [hi, hi, hi, S + (k + 1) * D, S + k * D]
            self.thr = [np.maximum(self._lvl(f), F) for f in self.sa]
        else:
            C, lo = self._lvl(self.gcap), self._lvl(self.lo)
            D = np.maximum(C - lo, 0) // (k + 1)
            A = np.maximum(self._lvl(self.gacc), C) if self.gacc >= 0 else C
            self.lim = A
            self.path = [C - (k + 1) * D, C - (k + 1) * D, C - (k + 1) * D, C - k * D, C]
            self.thr = [np.minimum(self._lvl(f), C) for f in self.ga] + [A]

    def act(self, obs):
        n, t, stand = self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        j = min(t // 2, 4)
        if self.seller:
            if obs.final_response:
                acc = has & (stand >= self.lim)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            acc = has & (stand >= self.thr[j]) & (t >= 1)
            return make_actions(self.path[j], accept=acc)
        acc = has & (stand <= self.thr[j])
        return make_actions(self.path[j], accept=acc)
