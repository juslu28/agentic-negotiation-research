"""A* theory check (protocol v2 section 6.5; v1 section 10.4): final response -> accept any IR offer.

A* = league entry g02/a5/main1 (OpenFloor, default parameters). Auditor's derived version, written before the
reveal. The only change: at the seller's final response it accepts any bid at or above its reservation
(c, rounded up), instead of only bids at or above its shaded floor c + .37 (100 - c). Every other action,
and the whole buyer side, is A*'s.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class OpenFloorHtheory(Strategy):
    name = "open_floor_htheory"

    def __init__(self, floor_s: float = 0.37, plus: int = 30, bid: float = 0.75, floor_b: float = 0.4):
        self.floor_s, self.plus, self.bid, self.floor_b = float(floor_s), int(plus), float(bid), float(floor_b)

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
            if obs.final_response:
                acc = has & (stand >= self._price(0.0))
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            my = np.minimum(self._price(self.floor_s) + self.plus, cfg.price_max)
            return make_actions(my, accept=has & (stand >= my))
        last = obs.t >= cfg.T - 1
        my = self._price(self.floor_b if last else self.bid)
        return make_actions(my, accept=has & (stand <= my))
