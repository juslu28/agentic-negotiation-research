"""AgentK-style strategy (Kawaguchi, Fujita & Ito 2012), single-issue adaptation. Instance 2: kappa = 1."""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class AgentK2(Strategy):
    name = "agentk_2"
    KAPPA = 1.0

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        v = np.asarray(start.value, dtype=np.float64)
        self.s = 1 if self.role == SELLER else -1
        if self.s > 0:
            self.r = np.ceil(v).astype(np.int64)
            self.e = int(cfg.price_max)
        else:
            self.r = np.floor(v).astype(np.int64)
            self.e = int(cfg.price_min)
        self.R = self.s * (self.e - self.r)

    # own utility of integer prices (array any shape; r, R broadcast)
    def _u(self, p, r, R):
        gain = self.s * (p - r).astype(np.float64)
        safe = np.where(R > 0, R, 1).astype(np.float64)
        u = np.clip(gain / safe, 0.0, 1.0)
        return np.where(R > 0, u, (gain >= 0).astype(np.float64))

    def _price(self, x):
        """P(x): price of utility level x, rounded toward own side, clipped to own IR range."""
        raw = self.r + self.s * x * self.R
        near = np.abs(raw - np.round(raw)) < 1e-9
        raw = np.where(near, np.round(raw), raw)
        p = (np.ceil(raw) if self.s > 0 else np.floor(raw)).astype(np.int64)
        lo = np.where(self.s > 0, self.r, self.e)
        hi = np.where(self.s > 0, self.e, self.r)
        return np.clip(p, lo, hi)

    @staticmethod
    def _target(tau, alpha, d, emax):
        t0 = 1.0 - np.minimum(d + 0.1, 2.0 * tau ** alpha * (1.0 - emax))
        M = 400.0 - 300.0 * tau ** 3
        delta = t0 - emax
        pos = delta > 0
        sd = np.where(pos, delta, 1.0)
        pulled = np.where(delta < 1.0 / np.sqrt(M), emax, t0 - 1.0 / (sd * M))
        return np.where(pos, pulled, emax)

    def act(self, obs):
        cfg = self.config
        n = self.n
        t = obs.t
        T = cfg.T
        k = self.KAPPA
        s = self.s
        # fresh draws every own turn, independent of the opponent
        u1 = self.rng.random(n)
        u2 = self.rng.random(n)
        tau = min(t / (T - 1), 1.0)

        walk_all = self.R < 0
        par = 1 if s > 0 else 0  # opponent's offers: buyer odd cols for seller
        X = np.array(obs.offers[:, par:t:2], dtype=np.int64)
        m = X.shape[1]
        standing = np.asarray(obs.standing, dtype=np.int64)
        has = standing != NO_PRICE

        if m > 0:
            r = self.r[:, None]
            R = self.R[:, None]
            U = self._u(X, r, R)
            U = np.where(X == NO_PRICE, 0.0, U)
            mu = U.mean(axis=1)
            sigma = U.std(axis=1)
            ubest = U.max(axis=1)
            # latest offer attaining u_best
            idx = m - 1 - np.argmax((U >= ubest[:, None])[:, ::-1], axis=1)
            best_price = X[np.arange(n), idx]
        else:
            mu = np.zeros(n)
            sigma = np.zeros(n)
            ubest = np.zeros(n)
            best_price = np.full(n, NO_PRICE, dtype=np.int64)

        d = np.minimum(1.0, math.sqrt(12.0) * sigma)
        emax = np.minimum(1.0, mu + (1.0 - mu) * d)
        alpha = 1.0 + k + 10.0 * mu - 2.0 * k * mu
        beta = alpha + k * (u1 - 0.5)
        target = self._target(tau, alpha, d, emax)
        bid_target = self._target(tau, beta, d, emax)

        # acceptance
        ub = self._u(np.where(has, standing, self.r), self.r, self.R)
        ir = has & (self.s * (standing - self.r) >= 0)
        p = tau ** alpha / 5.0 + (ub - emax) + (ub - target)
        p = np.where(p < 0.1, 0.0, p)
        accept = ir & (u2 < p) & (t > 0)

        if obs.final_response:
            kind = np.where(accept, ACCEPT, WALK).astype(np.int64)
            kind = np.where(walk_all, WALK, kind)
            return Actions(kind, np.zeros(n, dtype=np.int64))

        # offer
        lo = np.where(s > 0, self.r, self.e)
        hi = np.where(s > 0, self.e, self.r)
        mine = self._price(bid_target)
        reoffer = (m > 0) & (ubest >= bid_target) & (best_price != NO_PRICE)
        price = np.where(reoffer, np.clip(np.where(best_price == NO_PRICE, 0, best_price), lo, hi), mine)
        if m == 0:
            price = np.full(n, self.e, dtype=np.int64)
        price = np.clip(price, cfg.price_min, cfg.price_max).astype(np.int64)
        kind = np.where(accept, ACCEPT, OFFER).astype(np.int64)
        kind = np.where(walk_all, WALK, kind)
        return Actions(kind, price)
