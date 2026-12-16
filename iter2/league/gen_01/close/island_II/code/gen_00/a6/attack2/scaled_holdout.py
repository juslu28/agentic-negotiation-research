"""Scaled holdout (attacker, league agent a6).

Holds the extreme price until its last offer turn, then makes one take-it-or-leave-it offer: the opponent's
latest offer moved in the attacker's favour by phi x (the distance of that offer from the opponent's own
extreme) plus delta, clipped to the attacker's own limit. A seller that asks c + f (100 - c) and accepts a
lower final bid is read on its own scale. As seller it accepts any profitable bid at the final response.
It treats every opponent alike: only the offers so far are used.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class ScaledHoldout(Strategy):
    name = "scaled_holdout"

    def __init__(self, phi_b: float = 1.0, del_b: float = 0.0, phi_s: float = 0.25, del_s: float = 0.0):
        self.phi_b, self.del_b, self.phi_s, self.del_s = float(phi_b), float(del_b), float(phi_s), float(del_s)

    def act(self, obs):
        cfg, n, t, stand = self.config, self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        if self.role == SELLER:
            res = np.ceil(self.value).astype(np.int64)
            if obs.final_response:
                acc = has & (stand >= res)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            if t == cfg.T - 2:
                x = np.ceil(stand + self.phi_s * (stand - cfg.price_min) + self.del_s - 1e-9).astype(np.int64)
                x = np.where(has, x, cfg.price_max)
                return make_actions(np.clip(x, res, cfg.price_max))
            return make_actions(np.full(n, cfg.price_max, np.int64))
        res = np.floor(self.value).astype(np.int64)
        if t == cfg.T - 1:
            x = np.floor(stand - self.phi_b * (cfg.price_max - stand) - self.del_b + 1e-9).astype(np.int64)
            x = np.where(has, x, cfg.price_min)
            return make_actions(np.clip(x, cfg.price_min, res))
        return make_actions(np.full(n, cfg.price_min, np.int64))
