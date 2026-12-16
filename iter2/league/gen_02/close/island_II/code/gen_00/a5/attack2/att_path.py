"""Path-reading ultimatum (a5 attacker). Names the extreme price until its last offer turn; then offers the
opponent's last price moved further by ``k`` times the opponent's whole concession so far (first price to
last price), never worse than its own limit. As seller it
takes any profitable bid at the final response."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class PathHoldout(Strategy):
    name = "path_holdout"

    def __init__(self, k: float = 0.5):
        self.k = float(k)

    def act(self, obs):
        cfg, stand, n = self.config, obs.standing, self.n
        seller = self.role == SELLER
        sign = 1 if seller else -1
        v = np.asarray(self.value, np.float64)
        res = (np.ceil(v) if seller else np.floor(v)).astype(np.int64)
        has = stand != NO_PRICE
        if obs.final_response:
            acc = has & (stand >= res)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        H = cfg.price_max if seller else cfg.price_min
        L = cfg.T - 2 if seller else cfg.T - 1
        first = obs.offers[:, 1 if seller else 0]
        ok = has & (first != NO_PRICE)
        conc = np.where(ok, np.maximum(sign * (stand - first), 0), 0)
        tgt = np.where(has, stand, H) + sign * self.k * conc
        tgt = np.clip(tgt, cfg.price_min, cfg.price_max)
        if seller:
            my = np.maximum(np.ceil(tgt - 1e-9).astype(np.int64), res)
        else:
            my = np.minimum(np.floor(tgt + 1e-9).astype(np.int64), res)
        if obs.t < L:
            return make_actions(np.full(n, H, np.int64))
        return make_actions(my)
