"""Ask inverter (a5 attacker). It assumes a seller that asks position ``s`` of its room and accepts a last bid
at position ``f`` of its room (a hold-and-floor seller). It reads the cost range from the first ask, then
makes one last bid: the floor price that maximises (value - bid) x (chance the bid clears the floor).
Until then it bids the bottom price. As seller it names the top price and takes any profitable final bid.
Every opponent is treated alike; only the public asks are read."""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class AskInverter(Strategy):
    name = "ask_inverter"

    def __init__(self, s: float = 0.9, f: float = 0.4, plus: int = 0, w: int = 0):
        self.s, self.f, self.plus, self.w = float(s), float(f), int(plus), int(w)

    def act(self, obs):
        cfg, stand, n = self.config, obs.standing, self.n
        v = np.asarray(self.value, np.float64)
        has = stand != NO_PRICE
        if self.role == SELLER:
            if obs.final_response:
                acc = has & (stand >= np.ceil(v))
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            return make_actions(np.full(n, cfg.price_max, np.int64))
        res = np.floor(v).astype(np.int64)
        if obs.t < cfg.T - 1:
            return make_actions(np.full(n, cfg.price_min, np.int64))
        grid = np.asarray(cfg.cost_grid, np.float64)
        room = cfg.price_max - grid
        ask_c = np.minimum(np.ceil(grid + self.s * room - 1e-9) + self.plus, cfg.price_max)
        floor_c = np.ceil(grid + self.f * room - 1e-9)
        first = obs.offers[:, 0]
        ok = (np.abs(ask_c[None, :] - first[:, None]) <= self.w) & (grid[None, :] < v[:, None])
        ok |= ~ok.any(axis=1)[:, None] & (grid[None, :] < v[:, None])        # unknown path: the prior
        gain = (v[:, None] - floor_c[None, :]) * np.cumsum(ok, axis=1) * ok
        bid = floor_c[np.argmax(gain, axis=1)].astype(np.int64)
        bid = np.minimum(bid, res)
        return make_actions(bid, accept=has & (stand <= bid))
