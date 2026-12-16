"""Optimal-stopping acceptor (Baarslag & Hindriks 2013), single-issue version.

Development-half literature family; spec in ``research/literature_library.md``.
Future opponent offers (in own utility, grid {0, 0.01, ..., 1}) are treated as
i.i.d. draws from F. With k opponent offers still to come after the standing one
(seller at turn t: (T - t)/2; buyer: (T - 1 - t)/2) the threshold is a_k, where
a_0 = 0 and a_j = (1 - q)^2 E_F[max(X, a_(j-1))]. Accept iff u(b) >= a_k; offer
P(max(a_k, 1 - tau)) (a linear concession floored by the threshold); the seller
opens at its extreme price; final response: any IR offer (k = 0). Instance 1:
F normal with the mean and SD max(sd_min, population SD) of the opponent's offers
so far (SD sd1 after one offer), discretized on the grid; sd_min = 0.05,
sd1 = 0.2. Instance 2: F uniform on the grid.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class OptimalStoppingAcceptor(Strategy):
    name = "lit_optimal_stopping"

    def __init__(self, dist: str = "normal", sd_min: float = 0.05, sd1: float = 0.2):
        if dist not in ("normal", "uniform") or sd_min <= 0 or sd1 <= 0:
            raise ValueError("dist must be 'normal' or 'uniform'; sd_min, sd1 > 0")
        self.dist = dist
        self.sd_min = float(sd_min)
        self.sd1 = float(sd1)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = 1 if self.role == SELLER else -1
        self.r = reservation_price(self.role, self.value)
        self.e = cfg.price_max if self.s > 0 else cfg.price_min
        self.R = self.s * (self.e - self.r)
        self.hopeless = self.R < 0
        self.lo = np.clip(np.minimum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.hi = np.clip(np.maximum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.grid = np.linspace(0.0, 1.0, 101)

    def util(self, p):
        p = np.asarray(p, dtype=np.float64)
        col = (slice(None),) + (None,) * (p.ndim - 1)
        num = self.s * (p - self.r[col])
        room = self.R[col].astype(np.float64)
        x = np.where(room > 0, num / np.where(room > 0, room, 1.0), (num >= 0) * 1.0)
        return np.clip(x, 0.0, 1.0)

    def price(self, x):
        raw = _snap(self.r + self.s * np.asarray(x, dtype=np.float64) * np.maximum(self.R, 0))
        p = np.ceil(raw) if self.s > 0 else np.floor(raw)
        return np.clip(p, self.lo, self.hi).astype(np.int64)

    def reply(self, obs, offer, accept):
        b = obs.standing
        acc = np.asarray(accept, bool) & (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if obs.t == 0:
            acc = np.zeros(self.n, bool)
        return make_actions(np.clip(offer, self.lo, self.hi), accept=acc, walk=self.hopeless)

    def weights(self, u):
        """[n, 101] distribution F of the next opponent offer's own utility."""
        x = self.grid[None, :]
        if self.dist == "uniform":
            return np.full((self.n, x.size), 1.0 / x.size)
        mu = u.mean(axis=1)
        sd = np.full(self.n, self.sd1) if u.shape[1] < 2 else np.maximum(self.sd_min, u.std(axis=1))
        w = np.exp(-0.5 * ((x - mu[:, None]) / sd[:, None]) ** 2)
        return w / w.sum(axis=1, keepdims=True)

    def act(self, obs):
        if obs.final_response:
            return self.reply(obs, None, np.ones(self.n, bool))
        cfg, t = self.config, obs.t
        u = self.util(offers_by(opponent_role(self.role), obs.offers, t))
        if u.shape[1] == 0:          # the seller's opening
            return self.reply(obs, self.price(np.ones(self.n)), np.zeros(self.n, bool))
        k = (cfg.T - t) // 2 if self.s > 0 else (cfg.T - 1 - t) // 2
        w = self.weights(u)
        a = np.zeros(self.n)
        disc = (1.0 - cfg.q) ** 2
        for _ in range(k):
            a = disc * (w * np.maximum(self.grid[None, :], a[:, None])).sum(axis=1)
        offer = self.price(np.maximum(a, 1.0 - t / (cfg.T - 1)))
        return self.reply(obs, offer, self.util(obs.standing) >= a)
