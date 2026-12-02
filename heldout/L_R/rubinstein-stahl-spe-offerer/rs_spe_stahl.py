"""Rubinstein-Stahl SPE offerer, instance 1: finite-horizon (Stahl) proposer shares.

sig_(T-1) = 1; sig_t = 1 - (1 - q) * sig_(t+1). Offer round_own(r + s*sig_t*S_hat);
accept iff g(b) >= (1 - q)*sig_t*S_hat. S_hat from the public prior and
IR-consistency of the opponent's offers so far.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class RSSpeStahl(Strategy):
    name = "rs_spe_stahl"

    def share(self, t):
        T, q = self.config.T, self.config.q
        sig = 1.0
        for _ in range(T - 1 - min(t, T - 1)):
            sig = 1.0 - (1.0 - q) * sig
        return sig

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        v = np.asarray(self.value, dtype=np.float64)
        self.r = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)
        self.e = cfg.price_max if self.seller else cfg.price_min
        self.hopeless = (self.r > cfg.price_max) if self.seller else (self.r < cfg.price_min)
        # own IR price range intersected with the valid price range
        if self.seller:
            self.lo = np.clip(self.r, cfg.price_min, cfg.price_max)
            self.hi = np.full(self.n, cfg.price_max, dtype=np.int64)
        else:
            self.lo = np.full(self.n, cfg.price_min, dtype=np.int64)
            self.hi = np.clip(self.r, cfg.price_min, cfg.price_max)
        grid = np.sort(cfg.value_grid if self.seller else cfg.cost_grid)
        self.grid = grid
        self.cum = np.concatenate([[0.0], np.cumsum(grid)])

    def _estimate(self, obs):
        """r_hat' per match (C7)."""
        n = self.n
        t = obs.t
        par = 1 if self.seller else 0  # opponent's offer columns
        seq = obs.offers[:, par:t:2].astype(np.int64)
        N = len(self.grid)
        if seq.shape[1]:
            miss = seq == NO_PRICE
            if self.seller:
                best = np.where(miss, np.iinfo(np.int64).min, seq).max(axis=1)
                bound = np.where(miss.all(axis=1), self.r, np.maximum(self.r, best))
            else:
                best = np.where(miss, np.iinfo(np.int64).max, seq).min(axis=1)
                bound = np.where(miss.all(axis=1), self.r, np.minimum(self.r, best))
        else:
            bound = self.r
        bound = bound.astype(np.float64)
        if self.seller:
            idx = np.searchsorted(self.grid, bound, side="left")
            cnt = N - idx
            mean = (self.cum[N] - self.cum[idx]) / np.maximum(cnt, 1)
        else:
            idx = np.searchsorted(self.grid, bound, side="right")
            cnt = idx
            mean = self.cum[idx] / np.maximum(cnt, 1)
        return np.where(cnt > 0, mean, bound)

    def act(self, obs):
        n = self.n
        cfg = self.config
        s, q = self.s, cfg.q
        standing = np.asarray(obs.standing, dtype=np.int64)
        has = standing != NO_PRICE
        gain = s * (standing - self.r)
        ir = has & (gain >= 0)
        if obs.final_response:
            kind = np.where(ir & ~self.hopeless, ACCEPT, WALK).astype(np.int64)
            return Actions(kind, np.zeros(n, dtype=np.int64))
        sig = self.share(obs.t)
        r_hat = self._estimate(obs)
        S_hat = np.maximum(s * (r_hat - self.r), 0.0)
        x = self.r + s * sig * S_hat
        x = np.where(np.abs(x - np.round(x)) < 1e-9, np.round(x), x)
        price = (np.ceil(x) if self.seller else np.floor(x)).astype(np.int64)
        price = np.clip(price, self.lo, self.hi)
        thr = (1.0 - q) * sig * S_hat
        acc = ir & (gain >= thr - 1e-9) & (obs.t >= 1)
        kind = np.full(n, OFFER, dtype=np.int64)
        kind[acc] = ACCEPT
        kind[self.hopeless] = WALK
        return Actions(kind, price)
