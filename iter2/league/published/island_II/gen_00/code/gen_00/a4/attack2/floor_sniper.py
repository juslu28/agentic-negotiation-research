"""FloorSniper (a4 attacker): waits, then prices the opponent's committed floor.

Seller: asks the top price at every turn and takes any profitable final bid (so it collects whatever a
buyer's last take-it-or-leave-it bid is). Buyer: bids the bottom price until its last turn; then it accepts
a profitable last ask of a seller that has come down (a posted floor); otherwise it accepts or bids against an assumed hidden floor c + f0 * (100 - c) with c uniform below
min(v, ask): p = min((v + 100 f0) / 2, 100 f0 + (1 - f0) * m). It takes whichever has the larger expected
gain. Treats every opponent alike.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class FloorSniper(Strategy):
    name = "floor_sniper"

    def __init__(self, f0=0.35):
        self.f0 = float(f0)

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(self.value, np.float64)
        self.seller = self.role == SELLER
        self.res = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)

    def act(self, obs):
        cfg, n, t, stand = self.config, self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        if self.seller:
            if obs.final_response:
                acc = has & (stand >= self.res)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            return make_actions(np.full(n, cfg.price_max, np.int64))
        if t < cfg.T - 1:
            return make_actions(np.full(n, cfg.price_min, np.int64))
        v = np.asarray(self.value, np.float64)
        top = float(cfg.price_max)
        ask = np.where(has, stand, cfg.price_max).astype(np.float64)
        m = np.maximum(np.minimum(v, ask), 1.0)
        lo = top * self.f0
        p = np.minimum((v + lo) / 2.0, lo + (1.0 - self.f0) * m)
        p = np.clip(np.ceil(p - 1e-9), cfg.price_min, self.res).astype(np.int64)
        p = np.minimum(p, np.where(has, stand, cfg.price_max))
        prob = np.clip((p - lo) / np.maximum((1.0 - self.f0) * m, 1e-9), 0.0, 1.0)
        gain_bid = (v - p) * prob
        gain_acc = np.where(has & (stand <= self.res), v - ask, -1.0)
        first = obs.offers[:, 0]
        posted = has & (first != NO_PRICE) & (stand < first)      # a descending seller: its last ask is its floor
        acc = has & (stand <= self.res) & ((gain_acc >= gain_bid) | posted)
        return make_actions(p, accept=acc)
