"""Flat-ask sniper (a3 attacker, generation 1). Aimed at hardliners that hold a flat extreme offer at a fixed
fraction ``h`` of their room and secretly accept down to a lower fraction: a flat offer reveals the limit, so the
sniper inverts it and offers the inferred limit plus fraction ``f`` of the room at its last turn. Against anyone
else (offers not flat) it is a plain last-minute ultimatum 20 points inside the standing offer."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class FlatSniper(Strategy):
    name = "flat_sniper"

    def __init__(self, f=0.45, h=0.9, slack=3.0):
        self.f, self.h, self.slack = float(f), float(h), float(slack)

    def start_game(self, start) -> None:
        super().start_game(start)
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)

    def act(self, obs):
        cfg, t, stand, n = self.config, obs.t, obs.standing, self.n
        has = stand != NO_PRICE
        lo, hi = cfg.price_min, cfg.price_max
        if self.seller:
            if obs.final_response:
                acc = has & (stand >= self.res)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            return make_actions(np.full(n, hi, np.int64))
        if t < cfg.T - 1:
            return make_actions(np.full(n, lo, np.int64))
        a = np.where(has, stand, hi).astype(np.float64)
        first = obs.offers[:, 0]
        flat = has & (first == stand) & (stand < hi)
        c = np.clip((a - self.h * hi) / (1.0 - self.h) - self.slack, lo, hi)      # inferred cost (upper end)
        snipe = np.ceil(c + self.f * (hi - c))
        plain = a - 20
        bid = np.clip(np.where(flat, np.minimum(snipe, a), plain), lo, self.res).astype(np.int64)
        take = has & (stand <= self.res) & (stand <= bid)
        return make_actions(bid, accept=take)
