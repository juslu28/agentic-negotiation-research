"""Hold-and-floor (a5, island II). Fractions are positions in the own room
(0 = own limit, 1 = the extreme price: 100 for a seller, 0 for a buyer).

Seller: asks the middle of its room plus 20 points (``ask``, ``plus``) at every turn. Accepts a bid at or
        above that ask at once; at the final response accepts any bid at or above position ``floor_s``.
Buyer:  bids a quarter of its value (position ``bid``) four times. At its last turn it accepts an ask at or
        below position ``cap_b`` (70% of its value), otherwise it bids half its value (``floor_b``).

It holds a firm public price and keeps a softer private limit for the very end. No opponent can trade past
the limits (``floor_s``, ``cap_b``); a last-minute ultimatum that undercuts the public price by 20 lands on
the middle of the room, the best posted price.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class HoldFloor(Strategy):
    name = "hold_floor"

    def __init__(self, ask: float = 0.5, floor_s: float = 0.33, bid: float = 0.75, floor_b: float = 0.5,
                 plus: int = 20, cap_b: float = 0.3, minus: int = 0):
        self.ask, self.floor_s, self.bid, self.floor_b = float(ask), float(floor_s), float(bid), float(floor_b)
        self.minus = int(minus)                                      # buyer: whole points taken off the bid
        self.plus = int(plus)                                        # seller: whole points added to the ask
        self.cap_b = self.floor_b if cap_b < 0 else float(cap_b)     # buyer: the last ask it still accepts

    def _price(self, pos):
        """Whole price at position ``pos`` of the own room, rounded in the own favour (never a loss)."""
        cfg, v = self.config, np.asarray(self.value, np.float64)
        if self.role == SELLER:
            return np.maximum(np.ceil(v + pos * (cfg.price_max - v) - 1e-9), np.ceil(v)).astype(np.int64)
        return np.minimum(np.floor(v - pos * (v - cfg.price_min) + 1e-9), np.floor(v)).astype(np.int64)

    def act(self, obs):
        stand = obs.standing
        has = stand != NO_PRICE
        if self.role == SELLER:
            if obs.final_response:
                acc = has & (stand >= self._price(self.floor_s))
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            my = np.minimum(self._price(self.ask) + self.plus, self.config.price_max)
            return make_actions(my, accept=has & (stand >= my))
        last = obs.t >= self.config.T - 1
        my = self._price(self.floor_b) if last else np.maximum(self._price(self.bid) - self.minus, self.config.price_min)
        ok = self._price(self.cap_b) if last else my
        return make_actions(my, accept=has & (stand <= ok))
