"""Sniper (attacker, a1): waits at the extreme price and makes one last bid aimed at a hidden floor.

Buyer, last bid:
* ``mode="value"``: (v + m) / 2, the best reply to a seller that hides its cost and accepts a final bid iff
  it is at least c + g (100 - c), with m = 100 g;
* ``mode="shift"``: reads a seller whose last ask A sits ``d`` points above a posted fraction q of its room
  (A - d = c + q (100 - c)) while its true floor is a lower fraction g: bids
  (A - d) - (q - g) / (1 - q) x (100 - (A - d)).
Never above its own value. Seller: asks 100 and accepts the buyer's last bid iff it is profitable (it takes
whatever a committed buyer finally offers)."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class Sniper(Strategy):
    name = "sniper"

    def __init__(self, mode="value", m=40.0, d=20.0, q=0.5, g=0.35):
        self.mode, self.m, self.d, self.q, self.g = str(mode), float(m), float(d), float(q), float(g)

    def act(self, obs):
        cfg, n, t = self.config, self.n, obs.t
        st = np.asarray(obs.standing, np.int64)
        has = st != NO_PRICE
        if self.role == SELLER:
            r = np.ceil(self.value).astype(np.int64)
            dead = r > cfg.price_max
            if obs.final_response:
                acc = has & (st >= r) & ~dead
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            return make_actions(np.full(n, cfg.price_max, np.int64), walk=dead)
        r = np.floor(self.value).astype(np.int64)
        dead = r < cfg.price_min
        my = np.full(n, cfg.price_min, np.int64)
        if t == cfg.T - 1:
            if self.mode == "value":
                x = (self.value + self.m) / 2.0
            else:
                a = np.where(has, st, cfg.price_max) - self.d
                x = a - (self.q - self.g) / (1.0 - self.q) * (cfg.price_max - a)
            my = np.clip(np.minimum(np.ceil(x - 1e-9).astype(np.int64), r), cfg.price_min, cfg.price_max)
        acc = has & (st <= my) & (st <= r) & ~dead
        return make_actions(my, accept=acc, walk=dead)
