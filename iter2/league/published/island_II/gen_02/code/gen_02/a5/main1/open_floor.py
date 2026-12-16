"""Open floor (a5, island II). Fractions are positions in the own room
(0 = own limit, 1 = the extreme price: 100 for a seller, 0 for a buyer).

Seller: its floor is position ``floor_s`` of its room. It asks the floor plus ``plus`` points at every turn
        (optionally position ``ask0`` for its first ``n0`` asks, if that is higher). It accepts a bid at or
        above its ask at once, and at the final response any bid at or above the floor.
Buyer:  bids position ``bid`` (a quarter of its value) four times, then position ``floor_b`` (60% of its
        value) once. It accepts an ask at or below the bid it is about to make.

Nothing is hidden and nothing is random: the gap between ask and floor is a fixed number of points, so an
opponent that waits and undercuts finds the floor, and nobody trades past it. The worst case is a posted
price at the floor.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class OpenFloor(Strategy):
    name = "open_floor"

    def __init__(self, floor_s: float = 0.37, plus: int = 30, bid: float = 0.75, floor_b: float = 0.4,
                 ask0: float = -1.0, n0: int = 3):
        self.floor_s, self.plus, self.bid, self.floor_b = float(floor_s), int(plus), float(bid), float(floor_b)
        self.ask0, self.n0 = float(ask0), int(n0)

    def _price(self, pos):
        """Whole price at position ``pos`` of the own room, rounded in the own favour (never a loss)."""
        cfg, v = self.config, np.asarray(self.value, np.float64)
        if self.role == SELLER:
            return np.maximum(np.ceil(v + pos * (cfg.price_max - v) - 1e-9), np.ceil(v)).astype(np.int64)
        return np.minimum(np.floor(v - pos * (v - cfg.price_min) + 1e-9), np.floor(v)).astype(np.int64)

    def act(self, obs):
        cfg, stand = self.config, obs.standing
        has = stand != NO_PRICE
        if self.role == SELLER:
            floor = self._price(self.floor_s)
            if obs.final_response:
                acc = has & (stand >= floor)
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            my = np.minimum(floor + self.plus, cfg.price_max)
            if self.ask0 >= 0 and obs.t // 2 < self.n0:
                my = np.maximum(my, self._price(self.ask0))
            return make_actions(my, accept=has & (stand >= my))
        last = obs.t >= cfg.T - 1
        my = self._price(self.floor_b if last else self.bid)
        return make_actions(my, accept=has & (stand <= my))
