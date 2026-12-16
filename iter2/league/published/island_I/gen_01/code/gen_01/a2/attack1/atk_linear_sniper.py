"""Linear sniper (attacker, a2). Many delegates hold a flat ask that is a fixed linear function of their
cost (for example c + 0.9 (100 - c), or 70 + c / 2) and hide a softer floor that is also linear in the
cost. Then the hidden floor is a linear function of the last ask. As buyer the sniper holds the lowest
price and, at its last turn, bids ``alpha * ask - beta`` (never above its own value, never above the ask).
As seller it holds the highest price and accepts any profitable final bid. Every opponent is treated alike."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class LinearSniper(Strategy):
    name = "linear_sniper"

    def __init__(self, alpha=5.8, beta=480.0):
        self.alpha, self.beta = float(alpha), float(beta)

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(self.value, np.float64)
        self.seller = self.role == SELLER
        self.lim = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)

    def act(self, obs):
        n, t, cfg = self.n, obs.t, self.config
        lo, hi = cfg.price_min, cfg.price_max
        st = np.asarray(obs.standing, np.int64)
        has = st != NO_PRICE
        if obs.final_response:
            acc = has & (st >= self.lim)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if self.seller:
            return make_actions(np.full(n, hi, np.int64))
        if t < cfg.T - 1:
            return make_actions(np.full(n, lo, np.int64))
        ask = np.where(has, st, hi)
        my = np.ceil(self.alpha * ask - self.beta - 1e-9)
        my = np.clip(np.minimum(my, ask), lo, self.lim).astype(np.int64)
        return make_actions(my, accept=has & (st <= my))
