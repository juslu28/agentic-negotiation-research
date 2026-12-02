"""Adaptive: speeds up its concessions when the opponent concedes too slowly.

Role-symmetric haggling strategy for a reseller delegate. Prices are placed as a share
of the own surplus range (between the own reservation price and the extreme price);
the share falls from ``open_share`` to ``end_share`` along a concession curve with
exponent ``psi``. The standing offer is accepted when it is individually rational and
at least as good as the next planned offer (minus a small slack), or when the opponent
has stalled (its last offers moved by at most ``tol`` of the price range), because
waiting only risks breakdown. The seller's final response accepts any rational offer.
Only public parameters, the own value and the offers so far are used.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price, round_toward_self


class AdaptiveHurry(Strategy):
    name = "a01_adaptive_hurry"
    OPEN_SHARE = 1.0
    END_SHARE = 0.3
    PSI = 1.0
    SLACK = 0.03
    TOL = 0.02
    PLATEAU = 2
    HURRY = 0.7

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.ext = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)

    def _share(self, t):
        f = min(1.0, t / (self.config.T - 1))
        return self.END_SHARE + (self.OPEN_SHARE - self.END_SHARE) * (1.0 - f ** (1.0 / self.PSI))

    def _price(self, sh):
        span = np.abs(self.ext - self.res).astype(np.float64)
        p = round_toward_self(self.role, self.res + self.sign * span * sh)
        return np.clip(p, self.config.price_min, self.config.price_max).astype(np.int64)

    def act(self, obs):
        n, s, cfg = self.n, self.sign, self.config
        if obs.final_response:
            acc = (s * (obs.standing - self.res) >= 0) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        t = obs.t
        span = np.maximum(np.abs(self.ext - self.res), 1)
        sh = np.full(n, self._share(t))
        opp_par = 1 if self.seller else 0
        opp = obs.offers[:, opp_par:t:2].astype(np.int64) if t > 0 else np.zeros((n, 0), np.int64)
        if self.HURRY > 0 and opp.shape[1] >= 2:
            f = t / (cfg.T - 1)
            conc = s * (opp[:, -1] - opp[:, 0])
            deficit = np.clip((0.5 * f * span - conc) / span, 0.0, 1.0)
            sh = np.maximum(sh - self.HURRY * deficit * f, 0.0)
        my = self._price(sh)
        acc = np.zeros(n, bool)
        if t >= 1:
            nxt = self._price(np.full(n, self._share(min(t + 2, cfg.T - 1))))
            ref = np.minimum(my, nxt) if self.seller else np.maximum(my, nxt)
            ir = s * (obs.standing - self.res) >= 0
            acc = ir & (s * (obs.standing - ref) >= -self.SLACK * span)
            if opp.shape[1] >= self.PLATEAU:
                w = opp[:, -self.PLATEAU:]
                stalled = (w.max(axis=1) - w.min(axis=1)) <= self.TOL * (cfg.price_max - cfg.price_min)
                acc = acc | (ir & stalled)
        return make_actions(my, accept=acc & ~self.hopeless, walk=self.hopeless)
