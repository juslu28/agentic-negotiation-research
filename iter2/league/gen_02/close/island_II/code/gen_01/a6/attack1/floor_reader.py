"""Floor reader (attacker, league agent a6).

Aimed at sellers that hold a public ask c + s (100 - c) + plus and privately accept a last bid at or above
c + f (100 - c): as buyer it waits, inverts the last ask to the highest cost consistent with it, and bids
that seller's floor at its last turn (it accepts the ask instead when the ask is no higher). As seller it
asks the top price, then at its last ask ``r`` x the buyer's last bid (r = 0: the top price again), and takes
any profitable bid at the final response. Every opponent with the same offers is treated alike.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class FloorReader(Strategy):
    name = "floor_reader"

    def __init__(self, s: float = 0.9, plus: float = 0.0, f: float = 0.4, r: float = 0.0, pad: float = 0.0):
        self.s, self.plus, self.f, self.r, self.pad = float(s), float(plus), float(f), float(r), float(pad)

    def act(self, obs):
        cfg, n, t, stand = self.config, self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        v = np.asarray(self.value, np.float64)
        if self.role == SELLER:
            res = np.ceil(v).astype(np.int64)
            if obs.final_response:
                acc = has & (stand >= res)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            my = np.full(n, cfg.price_max, np.int64)
            if t == cfg.T - 2 and self.r > 0:
                x = np.floor(self.r * stand + self.pad + 1e-9).astype(np.int64)
                my = np.where(has, np.clip(x, res, cfg.price_max), my)
            return make_actions(my)
        res = np.floor(v).astype(np.int64)
        if t < cfg.T - 1:
            return make_actions(np.full(n, cfg.price_min, np.int64))
        a = np.where(has, stand, cfg.price_max).astype(np.float64)
        c_hi = (a - self.plus - cfg.price_max * self.s) / max(1.0 - self.s, 1e-9)
        c_hi = np.clip(np.minimum(c_hi, v - 1.0), 0.0, None)
        bid = np.ceil(c_hi + self.f * (cfg.price_max - c_hi) + self.pad - 1e-9).astype(np.int64)
        bid = np.clip(bid, cfg.price_min, res)
        acc = has & (stand <= bid)
        return make_actions(bid, accept=acc)
