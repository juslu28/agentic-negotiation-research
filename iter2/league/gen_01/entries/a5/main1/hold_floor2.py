"""Hold-and-floor 2 (a5, island II). Fractions are positions in the own room
(0 = own limit, 1 = the extreme price: 100 for a seller, 0 for a buyer).

Seller: asks the middle of its room plus 20 points at every turn. Accepts a bid at or above that ask at once;
        at the final response accepts any bid at or above position ``floor_s`` (a third of its room).
Buyer:  bids a quarter of its value four times. At its last turn it accepts an ask at or below 70% of its
        value (``cap_b``) unless that ask is a sudden drop of more than ``jump`` points (an ultimatum);
        otherwise it bids 55% of its value (``floor_b``).
Wobble: the public ask and the early bids are moved by one random whole number in -w..w per game, so the
        private limits cannot be read off the public price exactly.

A firm public price, a softer private limit for the very end. No opponent can trade past the limits.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class HoldFloor2(Strategy):
    name = "hold_floor2"

    def __init__(self, ask: float = 0.5, floor_s: float = 0.33, bid: float = 0.75, floor_b: float = 0.45,
                 plus: int = 20, cap_b: float = 0.3, minus: int = 0, w: int = 5, jump: int = 20, ask0: float = -1.0, n0: int = 4):
        self.ask0, self.n0 = float(ask0), int(n0)                    # seller: optional higher ask for its first n0 asks
        self.jump = int(jump)                                        # buyer: a last ask that drops more than this is an ultimatum
        self.w = int(w)                                              # wobble: the public price moves by up to w points
        self.ask, self.floor_s, self.bid, self.floor_b = float(ask), float(floor_s), float(bid), float(floor_b)
        self.minus = int(minus)                                      # buyer: whole points taken off the bid
        self.plus = int(plus)                                        # seller: whole points added to the ask
        self.cap_b = self.floor_b if cap_b < 0 else float(cap_b)     # buyer: the last ask it still accepts

    def start_game(self, start) -> None:
        super().start_game(start)
        self.eps = self.rng.integers(-self.w, self.w + 1, self.n)    # one draw per game, the same at every turn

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
            my = np.clip(self._price(self.ask) + self.plus + self.eps, self._price(self.floor_s), self.config.price_max)
            if self.ask0 >= 0 and obs.t // 2 < self.n0:
                my = np.maximum(my, np.minimum(self._price(self.ask0) + self.eps, self.config.price_max))
            return make_actions(my, accept=has & (stand >= my))
        last = obs.t >= self.config.T - 1
        my = self._price(self.floor_b) if last else np.clip(self._price(self.bid) - self.minus + self.eps, self.config.price_min, self._price(self.floor_b))
        ok = my
        if last:
            prev = obs.offers[:, obs.t - 3]
            sudden = (prev != NO_PRICE) & (prev - stand > self.jump)
            ok = np.where(sudden, my, self._price(self.cap_b))
        return make_actions(my, accept=has & (stand <= ok))
