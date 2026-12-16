"""Value-based ultimatum (attacker, a2). It never reads the opponent's concessions: it holds the extreme
price, then names one price set by its OWN value: a share g of its room (seller: c + g (100 - c) at its
last ask; buyer: v - g v at the last bid). It accepts any earlier offer at least that good, and as seller
it accepts any profitable final bid. Aimed at delegates that give in at the deadline or hide a low floor."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class ValueUltimatum(Strategy):
    name = "value_ultimatum"

    def __init__(self, g=0.5):
        self.g = float(g)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        v = np.asarray(self.value, np.float64)
        self.seller = self.role == SELLER
        if self.seller:
            self.lim = np.ceil(v).astype(np.int64)
            tgt = np.ceil(v + self.g * (cfg.price_max - v) - 1e-9).astype(np.int64)
            self.tgt = np.clip(np.maximum(tgt, self.lim), cfg.price_min, cfg.price_max)
        else:
            self.lim = np.floor(v).astype(np.int64)
            tgt = np.floor(v - self.g * (v - cfg.price_min) + 1e-9).astype(np.int64)
            self.tgt = np.clip(np.minimum(tgt, self.lim), cfg.price_min, cfg.price_max)

    def act(self, obs):
        n, t, cfg = self.n, obs.t, self.config
        st = np.asarray(obs.standing, np.int64)
        has = st != NO_PRICE
        if obs.final_response:
            acc = has & (st >= self.lim)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        good = has & ((st >= self.tgt) if self.seller else (st <= self.tgt))
        last = t >= cfg.T - 2
        ext = cfg.price_max if self.seller else cfg.price_min
        my = self.tgt if last else np.full(n, ext, np.int64)
        return make_actions(my, accept=good)
