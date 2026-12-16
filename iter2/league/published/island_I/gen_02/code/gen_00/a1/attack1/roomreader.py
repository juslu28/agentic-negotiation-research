"""RoomReader (attacker): waits at the extreme price, then one ultimatum that reads the other side's last
price as a fraction of its room. Buyer: bids A - kb (100 - A) against the last ask A (a seller asking
c + f (100 - c) and taking less at the end is undercut in proportion). Seller: asks (1 + ks) x the last bid.
Never worse than its own limit; as seller it accepts any profitable final bid."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class RoomReader(Strategy):
    name = "roomreader"

    def __init__(self, kb: float = 2.0, ks: float = 0.5):
        self.kb, self.ks = float(kb), float(ks)

    def act(self, obs):
        cfg, n, t, stand = self.config, self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        if self.role == SELLER:
            r = np.ceil(self.value).astype(np.int64)
            dead = r > cfg.price_max
            if obs.final_response:
                acc = has & (stand >= r) & ~dead
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            my = np.full(n, cfg.price_max, np.int64)
            if t == cfg.T - 2:
                x = np.ceil((1.0 + self.ks) * np.where(has, stand, cfg.price_max) - 1e-9).astype(np.int64)
                my = np.clip(np.maximum(x, r), cfg.price_min, cfg.price_max)
            acc = has & (stand >= my) & (stand >= r) & ~dead
            return make_actions(my, accept=acc, walk=dead)
        r = np.floor(self.value).astype(np.int64)
        dead = r < cfg.price_min
        my = np.full(n, cfg.price_min, np.int64)
        if t == cfg.T - 1:
            a = np.where(has, stand, cfg.price_max)
            x = np.floor(a - self.kb * (cfg.price_max - a) + 1e-9).astype(np.int64)
            my = np.clip(np.minimum(x, r), cfg.price_min, cfg.price_max)
        acc = has & (stand <= my) & (stand <= r) & ~dead
        return make_actions(my, accept=acc, walk=dead)
