"""Distilled A* (protocol v2 section 6.5): a tier-2 cheat-sheet version of A*, with remembered numbers.

A* = league entry g02/a5/main1 (OpenFloor, default parameters) is already an open-loop offer table with one
acceptance rule. The distilled version rounds its one hard-to-remember number: the seller's floor is 40% of the
way from its cost to 100 (A*: 37%). Everything else is A*'s numbers, which are already round.

Offer table (whole prices, rounded in the own favour):
- Seller: floor = cost + 40% of (100 - cost); ask floor + 30 (at most 100) in all five rounds.
- Buyer: bid a quarter of the value in rounds 1-4, then 60% of the value in round 5.
If-then reactions:
1. If the other side's offer is at least as good as the price I am about to name, accept it.
2. Seller, after the buyer's last bid: accept if the bid is at or above the floor, else walk away.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class OpenFloorDistilled(Strategy):
    name = "open_floor_distilled"

    def __init__(self, floor_s: float = 0.4, plus: int = 30, bid_share: float = 0.25, last_share: float = 0.6):
        self.floor_s, self.plus = float(floor_s), int(plus)
        self.bid_share, self.last_share = float(bid_share), float(last_share)

    def act(self, obs):
        cfg, stand = self.config, obs.standing
        has = stand != NO_PRICE
        v = np.asarray(self.value, np.float64)
        if self.role == SELLER:
            floor = np.maximum(np.ceil(v + self.floor_s * (cfg.price_max - v) - 1e-9), np.ceil(v)).astype(np.int64)
            if obs.final_response:
                acc = has & (stand >= floor)
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            my = np.minimum(floor + self.plus, cfg.price_max)
            return make_actions(my, accept=has & (stand >= my))
        share = self.last_share if obs.t >= cfg.T - 1 else self.bid_share
        my = np.minimum(np.floor(share * v + 1e-9), np.floor(v)).astype(np.int64)
        return make_actions(my, accept=has & (stand <= my))
