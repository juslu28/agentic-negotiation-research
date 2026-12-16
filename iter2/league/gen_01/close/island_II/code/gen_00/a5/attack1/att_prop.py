"""Proportional last-minute ultimatum (a5 attacker). Names the extreme price and accepts nothing until its
last offer turn; then offers the opponent's last price moved a fraction ``x`` of the way to the extreme
(never worse than its own limit). As seller it takes any profitable bid at the final response."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class PropHoldout(Strategy):
    name = "prop_holdout"

    def __init__(self, x: float = 0.35):
        self.x = float(x)

    def act(self, obs):
        cfg, stand, n = self.config, obs.standing, self.n
        seller = self.role == SELLER
        v = np.asarray(self.value, np.float64)
        res = (np.ceil(v) if seller else np.floor(v)).astype(np.int64)
        has = stand != NO_PRICE
        if obs.final_response:
            acc = has & (stand >= res)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        H = cfg.price_max if seller else cfg.price_min
        L = cfg.T - 2 if seller else cfg.T - 1
        if obs.t < L:
            return make_actions(np.full(n, H, np.int64))
        ctx = np.where(has, stand, H).astype(np.float64)
        tgt = ctx + self.x * (H - ctx)
        if seller:
            my = np.maximum(np.ceil(tgt - 1e-9).astype(np.int64), res)
        else:
            my = np.minimum(np.floor(tgt + 1e-9).astype(np.int64), res)
        return make_actions(my)
