"""Hybrid closer (a3 attacker): hold at the extreme, then at the last own turn either take the standing offer
(when the own gain from it is large) or lowball toward the opponent's inferred limit."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class HybridCloser(Strategy):
    name = "hybrid_closer"

    def __init__(self, k=0.55, th=0.5):
        self.k, self.th = float(k), float(th)

    def start_game(self, start) -> None:
        super().start_game(start)
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)

    def act(self, obs):
        cfg, t, stand = self.config, obs.t, obs.standing
        has = stand != NO_PRICE
        n = self.n
        if self.seller:
            if obs.final_response:
                acc = has & (stand >= self.res)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            if t < cfg.T - 2:
                return make_actions(np.full(n, cfg.price_max, np.int64))
            b = np.where(has, stand, cfg.price_max)
            low = np.clip(np.ceil(b + self.k * (b - cfg.price_min)), self.res, cfg.price_max).astype(np.int64)
            return make_actions(low)
        if t < cfg.T - 1:
            return make_actions(np.full(n, cfg.price_min, np.int64))
        a = np.where(has, stand, cfg.price_min)
        low = np.clip(np.floor(a - self.k * (cfg.price_max - a)), cfg.price_min, self.res).astype(np.int64)
        take = has & (a <= self.res) & ((self.res - a) >= self.th * (self.res - low))
        return make_actions(low, accept=take)
