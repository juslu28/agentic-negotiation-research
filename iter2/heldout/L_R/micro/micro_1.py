"""MiCRO (instance 1): held-out opponent family for game E2, single-issue adaptation per SPECS.md.

Source: de Jonge (2022), MiCRO benchmark strategy, IJCAI-ECAI 2022 / ANAC 2022 (re-implemented from the published description).
Utility ladder 1, 1 - step, ..., 0; concedes one level only when the opponent has made at least as many distinct proposals as itself, otherwise repeats its lowest bid; accepts offers at least as good as its current bid; final response C9.
Plays both roles; deterministic (uses no randomness); reads all game parameters from EnvConfig.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class MiCRO1(Strategy):
    """MiCRO, instance 1: step = 0.1."""

    name = "micro_1"

    def __init__(self, step: float = 0.1):
        self.step = float(step)

    # ---- shared conventions C1-C9 (SPECS.md section 1), vectorized over the batch ----
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = 1 if self.role == SELLER else -1
        v = np.asarray(start.value, dtype=np.float64)
        self.r = (np.ceil(v) if self.s > 0 else np.floor(v)).astype(np.int64)
        self.e = cfg.price_max if self.s > 0 else cfg.price_min
        self.R = self.s * (self.e - self.r)
        self.lo = np.minimum(self.r, self.e)
        self.hi = np.maximum(self.r, self.e)
        self.no_ir = self.R < 0
        self._init_game()

    def _init_game(self) -> None:
        pass

    def _u(self, p) -> np.ndarray:
        """C2: own utility of price p (array aligned with the batch)."""
        p = np.asarray(p, dtype=np.float64)
        g = self.s * (p - self.r)
        Rf = self.R.astype(np.float64)
        pos = Rf > 0
        u = np.where(pos, np.clip(g / np.where(pos, Rf, 1.0), 0.0, 1.0), (g >= 0).astype(np.float64))
        return u

    def _P(self, x) -> np.ndarray:
        """C3: price of own utility level x, rounded toward the own side, clipped to the IR range."""
        x = np.asarray(x, dtype=np.float64)
        raw = self.r + self.s * x * self.R
        near = np.round(raw)
        raw = np.where(np.abs(raw - near) < 1e-9, near, raw)
        p = np.ceil(raw) if self.s > 0 else np.floor(raw)
        p = np.clip(p, self.lo, self.hi)
        p = np.clip(p, self.config.price_min, self.config.price_max)
        return p.astype(np.int64)

    def _clamp(self, p) -> np.ndarray:
        p = np.clip(np.asarray(p, dtype=np.int64), self.lo, self.hi)
        return np.clip(p, self.config.price_min, self.config.price_max).astype(np.int64)

    def _standing_ir(self, obs) -> np.ndarray:
        b = np.asarray(obs.standing, dtype=np.int64)
        return (b != NO_PRICE) & (self.s * (b - self.r) >= 0)

    def _opp_offers(self, obs) -> np.ndarray:
        par = 1 if self.s > 0 else 0
        return np.array(obs.offers[:, par:obs.t:2], dtype=np.int64)

    def _own_offers(self, obs) -> np.ndarray:
        par = 0 if self.s > 0 else 1
        return np.array(obs.offers[:, par:obs.t:2], dtype=np.int64)

    def _best_opp(self, obs):
        """C5: (u_best, price of the opponent's best offer); u_best = 0 and price = NO_PRICE if none."""
        O = self._opp_offers(obs)
        n = self.n
        if O.shape[1] == 0:
            return np.zeros(n), np.full(n, NO_PRICE, np.int64)
        valid = O != NO_PRICE
        U = np.where(valid, self._u_mat(O), -1.0)
        # latest on ties: argmax over the reversed columns
        idx = O.shape[1] - 1 - np.argmax(U[:, ::-1], axis=1)
        ub = U[np.arange(n), idx]
        price = O[np.arange(n), idx]
        none = ~valid.any(axis=1)
        return np.where(none, 0.0, ub), np.where(none, NO_PRICE, price)

    def _u_mat(self, O) -> np.ndarray:
        g = self.s * (O.astype(np.float64) - self.r[:, None])
        Rf = self.R.astype(np.float64)[:, None]
        pos = Rf > 0
        return np.where(pos, np.clip(g / np.where(pos, Rf, 1.0), 0.0, 1.0), (g >= 0).astype(np.float64))

    def _finish(self, obs, price, accept) -> Actions:
        """C6/C1: accept only an IR standing offer at t >= 1; walk if no IR price exists."""
        accept = np.asarray(accept, bool) & self._standing_ir(obs) & (obs.t >= 1)
        price = self._clamp(price)
        n = self.n
        kind = np.full(n, OFFER, np.int64)
        kind[accept] = ACCEPT
        if obs.final_response:
            kind[~accept] = WALK
        kind[self.no_ir] = WALK
        price = np.where(kind == OFFER, price, np.clip(self.r, self.config.price_min, self.config.price_max))
        return Actions(kind, price.astype(np.int64))

    def _init_game(self) -> None:
        self.j = np.full(self.n, -1, np.int64)     # index of the current (lowest) ladder level proposed

    def _level(self, j) -> np.ndarray:
        lv = 1.0 - np.asarray(j, dtype=np.float64) * self.step
        lv = np.where(lv < 1e-9, 0.0, lv)
        return np.clip(lv, 0.0, 1.0)

    @staticmethod
    def _n_distinct(M) -> np.ndarray:
        if M.shape[1] == 0:
            return np.zeros(M.shape[0], np.int64)
        S = np.sort(M, axis=1)
        valid = S != NO_PRICE
        newv = np.ones_like(S, dtype=bool)
        newv[:, 1:] = S[:, 1:] != S[:, :-1]
        return (newv & valid).sum(axis=1).astype(np.int64)

    def act(self, obs) -> Actions:
        n = self.n
        ub = self._u(obs.standing)
        if obs.final_response:
            return self._finish(obs, np.zeros(n, np.int64), np.ones(n, bool))   # C9
        k = self._n_distinct(self._own_offers(obs))
        m_d = self._n_distinct(self._opp_offers(obs))
        last = int(math.ceil(1.0 / self.step - 1e-9))
        j_new = np.where(m_d >= k, np.minimum(self.j + 1, last), np.maximum(self.j, 0))
        price = self._P(self._level(j_new))
        accept = ub >= self._u(price)
        act_mask = np.asarray(obs.active, bool) & ~accept
        self.j = np.where(act_mask, j_new, self.j)
        return self._finish(obs, price, accept)
