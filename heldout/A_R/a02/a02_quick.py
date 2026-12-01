"""Quick-concession haggler: moves early toward a fair deal, never past its safe floor.

Plan (same for both roles): open at the extreme price, concede along a time curve
(exponent psi) toward a target that keeps a share of the own surplus potential
(never the full reservation). Accept the standing offer when it is at least as good
as the counter I would make now AND at least as good as my accept threshold; the
seller's last response accepts only offers at least as good as the final threshold.
Every price offered or accepted is individually rational. Deterministic, no rng.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price, round_toward_self

PSI = 1.5          # concession exponent: <1 firm early, >1 concedes early
END_SHARE = 0.2    # fraction of (extreme - reservation) kept at the last offer turn
ACC_SHARE = 0.0    # share of that gap required to accept before the last turn
FIN_SHARE = 0.0    # share of that gap required to accept at the final response


class Quick(Strategy):
    name = "a02_quick"

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.ext = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        gap = self.ext - self.res
        self.target = self.res + END_SHARE * gap
        self.acc_thr = self.res + ACC_SHARE * gap
        self.fin_thr = self.res + FIN_SHARE * gap

    def good(self, a, b):
        return a >= b if self.seller else a <= b

    def act(self, obs):
        n = self.n
        cfg = self.config
        if obs.final_response:
            acc = self.good(obs.standing, self.fin_thr) & self.good(obs.standing, self.res) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        frac = (obs.t / (cfg.T - 1)) ** (1.0 / PSI)
        x = self.ext + (self.target - self.ext) * frac
        x = round_toward_self(self.role, x)
        x = np.clip(x, cfg.price_min, cfg.price_max)
        x = np.maximum(x, self.res) if self.seller else np.minimum(x, self.res)
        x = x.astype(np.int64)
        if obs.t >= 1:
            acc = (self.good(obs.standing, x) & self.good(obs.standing, self.acc_thr)
                   & self.good(obs.standing, self.res) & ~self.hopeless)
        else:
            acc = np.zeros(n, bool)
        return make_actions(x, accept=acc, walk=self.hopeless)
