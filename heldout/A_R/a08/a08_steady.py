"""a08 strategy a08_steady: firm opening, gradual concession, accepts offers worth half the max surplus at once"""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Actions, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class Steady(Strategy):
    name = "a08_steady"
    A0 = 0.9        # opening aspiration: fraction of own max surplus demanded at t=0
    A1 = 0.15        # aspiration fraction at the last offer turn
    G = 0.7          # concession curve exponent (<1 concedes early)
    ACC0 = 0.5    # fraction of max surplus accepted immediately at t>=1
    ACC1 = 0.15    # fraction of max surplus accepted at the last offer turn
    MIRROR = 0.0  # share of the gap to the standing offer closed per turn (0 = off)

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.res = reservation_price(self.role, self.value)
        ext = cfg.price_max if self.seller else cfg.price_min
        self.maxs = np.maximum(self.sign * (ext - self.value), 0.0)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)

    def _price_for(self, frac_surplus):
        """Integer price giving about frac_surplus of max surplus, rounded to own favour, IR, in range."""
        cfg = self.config
        x = self.value + self.sign * frac_surplus * self.maxs
        p = np.ceil(x) if self.seller else np.floor(x)
        p = np.clip(p, cfg.price_min, cfg.price_max).astype(np.int64)
        # IR: never worse than reservation
        p = np.maximum(p, self.res) if self.seller else np.minimum(p, self.res)
        return np.clip(p, cfg.price_min, cfg.price_max).astype(np.int64)

    def _ir(self, price):
        return self.sign * (price - self.value) >= 0

    def act(self, obs):
        n = self.n
        T = self.config.T
        if obs.final_response:
            acc = self._ir(obs.standing) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        f = obs.t / (T - 1)
        asp = self.A0 + (self.A1 - self.A0) * (f ** self.G)
        my = self._price_for(asp)
        if self.MIRROR > 0 and obs.t >= 2:
            own = obs.own_last.astype(np.float64)
            stand = obs.standing.astype(np.float64)
            step = self.MIRROR * np.maximum(self.sign * (own - stand), 0.0)
            m = own - self.sign * step
            m = np.ceil(m) if self.seller else np.floor(m)
            m = np.clip(m, self.config.price_min, self.config.price_max).astype(np.int64)
            # never worse (for me) than the aspiration floor, never better than the curve allows
            floor_p = self._price_for(self.A1)
            m = np.maximum(m, floor_p) if self.seller else np.minimum(m, floor_p)
            # follow the curve if it is already more conceding than the mirror step
            m = np.minimum(m, my) if self.seller else np.maximum(m, my)
            my = m
            my = np.where(self._ir(my), my, self.res)
        if obs.t >= 1:
            thr_frac = self.ACC0 + (self.ACC1 - self.ACC0) * f
            thr = self._price_for(thr_frac)
            good = self.sign * (obs.standing - thr) >= 0
            nxt = self.sign * (obs.standing - my) >= 0
            acc = (good | nxt) & self._ir(obs.standing) & (obs.standing >= 0)
        else:
            acc = np.zeros(n, bool)
        return make_actions(my, accept=acc, walk=self.hopeless)
