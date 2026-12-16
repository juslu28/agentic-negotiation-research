"""HardHeaded (instance 1): held-out opponent family for game E2, single-issue adaptation per SPECS.md.

Source: van Krimpen, Looije & Hajizadeh (2013), HardHeaded, ANAC 2011 winner (re-implemented from the published description; no code ported).
Boulware target y(tau) = 1 - (1 - floor) tau^(1/e) with a hard utility floor; AC_next acceptance; on its last offer turn it offers the opponent's best offer if that reaches y(1); final response only at or above the floor.
Plays both roles; deterministic (uses no randomness); reads all game parameters from EnvConfig.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class HardHeaded1(Strategy):
    """HardHeaded, instance 1: e_exp = 0.02, floor = 0.58."""

    name = "hardheaded_1"

    def __init__(self, e_exp: float = 0.02, floor: float = 0.58):
        self.e_exp = float(e_exp)
        self.floor = float(floor)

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

    def _y(self, tau):
        tau = np.clip(np.asarray(tau, dtype=np.float64), 0.0, 1.0)
        return 1.0 - (1.0 - self.floor) * tau ** (1.0 / self.e_exp)

    def act(self, obs) -> Actions:
        T = self.config.T
        t = obs.t
        n = self.n
        ub = self._u(obs.standing)
        if obs.final_response:
            # Final response: accept iff u(b) >= floor (never below the floor, even at the end).
            return self._finish(obs, np.zeros(n, np.int64), ub >= self.floor)
        last_offer_turn = (t + 2 > T - 1)          # seller t = T-2, buyer t = T-1
        tau_next = min((t + 2) / (T - 1), 1.0)
        thr = self._y(tau_next)                     # AC_next
        if last_offer_turn:
            y1 = float(self._y(1.0))
            price = self._P(np.full(n, y1))
            u_best, best_price = self._best_opp(obs)
            use_best = (u_best >= y1) & (best_price != NO_PRICE)
            price = np.where(use_best, best_price, price)
        else:
            price = self._P(np.full(n, float(self._y(t / (T - 1)))))
        return self._finish(obs, price, ub >= thr)
