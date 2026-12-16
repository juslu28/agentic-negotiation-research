"""A* ablation H2 (protocol v2 section 6.5): the baseline end-game in the last round.

A* = league entry g02/a5/main1 (OpenFloor, default parameters). Auditor's derived version, written before the
reveal. Rounds 1-4 are exactly A*'s. In the last round (seller turn 8, buyer turn 9, the seller's final
response at turn 10) the baseline end-game replaces A*'s:
- Seller: its last ask (turn 8) is its reservation (c, rounded up); it accepts a bid at or above its own next
  offer; at the final response it accepts any bid at or above its reservation (individually rational) instead of
  A*'s shaded floor c + .37 (100 - c).
- Buyer: its last bid (turn 9) is its reservation (v, rounded down) instead of .60 v; it accepts an ask at or
  below that bid (its own next offer).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class OpenFloorH2(Strategy):
    name = "open_floor_h2"

    def __init__(self, floor_s: float = 0.37, plus: int = 30, bid: float = 0.75):
        self.floor_s, self.plus, self.bid = float(floor_s), int(plus), float(bid)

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
            if obs.t >= cfg.T - 2:
                my = self._price(0.0)
            else:
                my = np.minimum(self._price(self.floor_s) + self.plus, cfg.price_max)
            return make_actions(my, accept=has & (stand >= my))
        last = obs.t >= cfg.T - 1
        my = self._price(0.0 if last else self.bid)
        return make_actions(my, accept=has & (stand <= my))
