"""Instrumented A* (protocol v2 section 6.5, "Rule-firing logs").

A copy of A* = league entry g02/a5/main1 (OpenFloor, default parameters) whose actions are identical to A*'s;
it also records which named rule produced each action. Auditor's derived version, written before the reveal.
Not a ranking-set member.

``self.fired`` (reset in ``reset_match``) is a list of ``(t, codes)`` per turn the strategy acted on; ``codes``
is an int array over the batch, -1 for inactive matches, otherwise an index into ``RULES``.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions

RULES = (
    "seller: ask the floor plus 30 points",                         # 0
    "seller: ask 100 (floor plus 30 is above the top price)",       # 1
    "seller: higher opening ask (ask0, off by default)",            # 2
    "seller: accept a bid at or above my ask",                      # 3
    "seller, final answer: accept a bid at or above my floor",      # 4
    "seller, final answer: bid below my floor, walk away",          # 5
    "buyer: bid a quarter of my value (rounds 1-4)",                # 6
    "buyer: last bid at 60% of my value (round 5)",                 # 7
    "buyer: accept an ask at or below the bid I was about to make",  # 8
)


class OpenFloorInstrumented(Strategy):
    name = "open_floor_instrumented"
    rules = RULES

    def __init__(self, floor_s: float = 0.37, plus: int = 30, bid: float = 0.75, floor_b: float = 0.4,
                 ask0: float = -1.0, n0: int = 3):
        self.floor_s, self.plus, self.bid, self.floor_b = float(floor_s), int(plus), float(bid), float(floor_b)
        self.ask0, self.n0 = float(ask0), int(n0)

    def reset_match(self, info) -> None:
        super().reset_match(info)
        self.fired = []

    def _price(self, pos):
        """Whole price at position ``pos`` of the own room, rounded in the own favour (never a loss)."""
        cfg, v = self.config, np.asarray(self.value, np.float64)
        if self.role == SELLER:
            return np.maximum(np.ceil(v + pos * (cfg.price_max - v) - 1e-9), np.ceil(v)).astype(np.int64)
        return np.minimum(np.floor(v - pos * (v - cfg.price_min) + 1e-9), np.floor(v)).astype(np.int64)

    def _log(self, obs, codes):
        codes = np.where(np.asarray(obs.active, bool), codes, -1).astype(np.int64)
        self.fired.append((int(obs.t), codes))

    def act(self, obs):
        cfg, stand = self.config, obs.standing
        has = stand != NO_PRICE
        if self.role == SELLER:
            floor = self._price(self.floor_s)
            if obs.final_response:
                acc = has & (stand >= floor)
                self._log(obs, np.where(acc, 4, 5))
                return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
            base = floor + self.plus
            my = np.minimum(base, cfg.price_max)
            code = np.where(base > cfg.price_max, 1, 0)
            if self.ask0 >= 0 and obs.t // 2 < self.n0:
                hi = self._price(self.ask0)
                code = np.where(hi > my, 2, code)
                my = np.maximum(my, hi)
            acc = has & (stand >= my)
            self._log(obs, np.where(acc, 3, code))
            return make_actions(my, accept=acc)
        last = obs.t >= cfg.T - 1
        my = self._price(self.floor_b if last else self.bid)
        acc = has & (stand <= my)
        self._log(obs, np.where(acc, 8, 7 if last else 6))
        return make_actions(my, accept=acc)
