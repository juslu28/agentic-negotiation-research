"""Deep ultimatum (a5 attacker). Names the extreme price and accepts nothing until its last offer turn; then
offers the opponent's last price moved ``delta`` points in its own favour (never worse than its own limit).
As seller it takes any profitable bid at the final response. The fixed suite stops at delta = 20."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class DeepUltimatum(Strategy):
    name = "deep_ultimatum"

    def __init__(self, delta: int = 30):
        self.delta = int(delta)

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
        if obs.t < (cfg.T - 2 if seller else cfg.T - 1):
            return make_actions(np.full(n, H, np.int64))
        ctx = np.where(has, stand, H)
        if seller:
            my = np.clip(ctx + self.delta, res, cfg.price_max)
        else:
            my = np.clip(ctx - self.delta, cfg.price_min, res)
        return make_actions(my.astype(np.int64))
