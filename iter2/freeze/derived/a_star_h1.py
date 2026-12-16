"""A* ablation H1 (protocol v2 section 6.5): truthful reservation on the offer path.

A* = league entry g02/a5/main1 (OpenFloor, default parameters). Auditor's derived version, written before the
reveal. Changes against A*:
- Seller: A* asks its shaded floor (c + .37 (100 - c), rounded up) plus 30 points. H1 asks its true reservation
  (c, rounded up) plus 30 points, capped at 100, and accepts in-game a bid at or above that ask. The
  final-response commitment (accept a bid at or above the shaded floor) is NOT part of H1 and is kept.
- Buyer: A*'s last bid is its shaded limit (.60 v). H1's last bid is its true reservation (v, rounded down),
  and it accepts an ask at or below the bid it is about to make, as A* does. Its first four bids (.25 v) are
  anchors, not a limit, and are kept.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class OpenFloorH1(Strategy):
    name = "open_floor_h1"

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
            floor = self._price(self.floor_s)
            if obs.final_response:
                acc = has & (stand >= floor)
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            my = np.minimum(self._price(0.0) + self.plus, cfg.price_max)
            return make_actions(my, accept=has & (stand >= my))
        last = obs.t >= cfg.T - 1
        my = self._price(0.0 if last else self.bid)
        return make_actions(my, accept=has & (stand <= my))
