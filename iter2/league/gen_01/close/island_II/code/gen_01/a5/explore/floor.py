"""Floor conceder (a5). One rule for both roles, in fractions of the own room (0 = own limit, 1 = extreme).

Offer k (k = 0..4) sits at position g - (g - f) * (k / 4) ** e of the own room: it opens at g and ends at the
floor f. It accepts a standing offer that is at least as good as the offer it would make now. It never offers
or accepts anything worse than the floor (seller's final response: accept iff the bid is at least
position ``fr`` of its room). The floor is the whole defence: no opponent can get a price past it.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class FloorConceder(Strategy):
    name = "floor_conceder"

    def __init__(self, f: float = 0.45, g: float = 0.9, e: float = 1.0, fr: float = -1.0, fb: float = -1.0):
        self.f, self.g, self.e = float(f), float(g), float(e)
        self.fr = self.f if fr < 0 else float(fr)       # seller's final-response floor
        self.fb = self.f if fb < 0 else float(fb)       # buyer's last-offer position

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        v = np.asarray(self.value, np.float64)
        self.room = (cfg.price_max - v) if self.seller else (v - cfg.price_min)
        self.res = np.ceil(v) if self.seller else np.floor(v)

    def _price(self, pos):
        """Price at position ``pos`` of the own room, rounded in the own favour, never worse than the limit."""
        v = np.asarray(self.value, np.float64)
        if self.seller:
            return np.maximum(np.ceil(v + pos * self.room - 1e-9), self.res).astype(np.int64)
        return np.minimum(np.floor(v - pos * self.room + 1e-9), self.res).astype(np.int64)

    def act(self, obs):
        cfg, stand = self.config, obs.standing
        has = stand != NO_PRICE
        if obs.final_response:
            acc = has & (stand >= self._price(self.fr))
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        m = cfg.T // 2
        k = obs.t // 2
        tau = k / (m - 1) if m > 1 else 1.0
        pos = self.g - (self.g - self.f) * tau ** self.e
        if not self.seller and k == m - 1:
            pos = self.fb
        my = self._price(pos)
        acc = has & ((stand >= my) if self.seller else (stand <= my))
        return make_actions(my, accept=acc)
