"""Floor conceder v2 (a5). Positions are fractions of the own room (0 = own limit, 1 = extreme price).

Seller: asks fall from gs to fs + d over its five asks; accepts a bid at least as good as its next ask; at the
final response accepts iff the bid is at or above position fs (its floor).
Buyer: bids rise from gb to fb; the fifth bid is the floor position fb (or the standing ask minus ``nib``
when that ask is already under the floor price). It never pays more than position fb.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class Floor2(Strategy):
    name = "floor2"

    def __init__(self, fs: float = 0.4, fb: float = 0.4, d: float = 0.0, gs: float = 0.9, gb: float = 0.9,
                 e: float = 1.0, eb: float = -1.0, nib: int = 0, early: float = 1.0):
        self.fs, self.fb, self.d, self.gs, self.gb = float(fs), float(fb), float(d), float(gs), float(gb)
        self.e, self.nib = float(e), int(nib)
        self.eb = self.e if eb < 0 else float(eb)
        self.early = float(early)      # buyer: before its last turn, accept asks at position >= early only

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        v = np.asarray(self.value, np.float64)
        self.room = (cfg.price_max - v) if self.seller else (v - cfg.price_min)
        self.res = np.ceil(v) if self.seller else np.floor(v)

    def _price(self, pos):
        v = np.asarray(self.value, np.float64)
        if self.seller:
            return np.maximum(np.ceil(v + pos * self.room - 1e-9), self.res).astype(np.int64)
        return np.minimum(np.floor(v - pos * self.room + 1e-9), self.res).astype(np.int64)

    def act(self, obs):
        cfg, stand = self.config, obs.standing
        has = stand != NO_PRICE
        if obs.final_response:
            acc = has & (stand >= self._price(self.fs))
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        m = cfg.T // 2
        k = obs.t // 2
        tau = k / (m - 1) if m > 1 else 1.0
        if self.seller:
            lo = self.fs + self.d
            my = self._price(self.gs - (self.gs - lo) * tau ** self.e)
            return make_actions(my, accept=has & (stand >= my))
        my = self._price(self.gb - (self.gb - self.fb) * tau ** self.eb)
        if k == m - 1:
            acc = has & (stand <= my)
            if self.nib > 0:
                my = np.where(acc, np.maximum(stand - self.nib, cfg.price_min), my)
                acc = np.zeros(self.n, bool)
            return make_actions(my, accept=acc)
        acc = has & (stand <= np.minimum(my, self._price(self.early)))
        return make_actions(my, accept=acc)
