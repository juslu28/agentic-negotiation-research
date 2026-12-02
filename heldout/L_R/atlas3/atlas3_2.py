"""Atlas3 (Mori & Ito 2017), single-issue adaptation, instance 2: gamma = 1.5, tau_f = 0.8.

Concedes along Target(tau) = L + (1 - L)(1 - tau^gamma), where the lower limit L is the
mixed-ESS value of a symmetric insist/concede game, L = 2*y_prev*u_best/(y_prev + u_best).
In the final phase (tau >= tau_f) it re-offers the opponent's best offer and accepts
anything at least L. Written from the published abstract and the project spec only.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import Actions, Strategy, SELLER, NO_PRICE, OFFER, ACCEPT, WALK


class Atlas3Instance2(Strategy):
    name = "atlas3_2"
    GAMMA = 1.5
    TAU_F = 0.8

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.sell = self.role == SELLER
        self.s = 1.0 if self.sell else -1.0
        v = np.asarray(self.value, dtype=np.float64)
        vr = np.round(v)
        v = np.where(np.abs(v - vr) < 1e-9, vr, v)
        self.r = (np.ceil(v) if self.sell else np.floor(v)).astype(np.int64)
        self.e = int(cfg.price_max if self.sell else cfg.price_min)
        self.R = self.s * (self.e - self.r.astype(np.float64))
        self.hopeless = self.R < 0
        self.Rsafe = np.where(self.R > 0, self.R, 1.0)

    # -- helpers ---------------------------------------------------------
    def util(self, p):
        """Own utility u(p) in [0, 1] (C2)."""
        p = np.asarray(p, dtype=np.float64)
        sh = (-1,) + (1,) * (p.ndim - 1)
        r, R, Rs = self.r.reshape(sh), self.R.reshape(sh), self.Rsafe.reshape(sh)
        gain = self.s * (p - r)
        return np.where(R > 0, np.clip(gain / Rs, 0.0, 1.0), (gain >= 0).astype(np.float64))

    def price_of(self, x):
        """P(x): price of utility level x, rounded toward the own side, clipped to own IR range (C3)."""
        val = self.r + self.s * np.asarray(x, dtype=np.float64) * self.R
        rv = np.round(val)
        val = np.where(np.abs(val - rv) < 1e-9, rv, val)
        p = np.ceil(val) if self.sell else np.floor(val)
        return self.clamp(p)

    def clamp(self, p):
        """Clamp into the own IR range and the global price range."""
        p = np.asarray(p, dtype=np.float64)
        lo = np.minimum(self.r, self.e)
        hi = np.maximum(self.r, self.e)
        p = np.minimum(np.maximum(p, lo), hi)
        cfg = self.config
        p = np.minimum(np.maximum(p, cfg.price_min), cfg.price_max)
        return p.astype(np.int64)

    def act(self, obs) -> Actions:
        n = self.n
        t = obs.t
        T = self.config.T
        tau = min(t / (T - 1), 1.0)
        standing = np.asarray(obs.standing)
        has = standing != NO_PRICE
        ir = has & (self.s * (standing - self.r) >= 0)
        u_b = np.where(has, self.util(standing), 0.0)

        # Opponent's offers so far (columns of the opponent's parity before t).
        par = 1 if self.sell else 0
        opp = np.asarray(obs.offers)[:, par:t:2]
        m = opp.shape[1]
        if m > 0:
            valid = opp != NO_PRICE
            uo = np.where(valid, self.util(opp), -1.0)
            rev = uo[:, ::-1]
            idx = m - 1 - np.argmax(rev, axis=1)  # latest index attaining the max
            u_best = np.maximum(uo[np.arange(n), idx], 0.0)
            best_price = opp[np.arange(n), idx]
            best_price = np.where(best_price == NO_PRICE, self.r, best_price)
        else:
            u_best = np.zeros(n)
            best_price = self.r.copy()

        own_last = np.asarray(obs.own_last)
        y_prev = np.where(own_last == NO_PRICE, 1.0, self.util(own_last))
        den = y_prev + u_best
        L = np.where(den > 0, 2.0 * y_prev * u_best / np.where(den > 0, den, 1.0), 0.0)

        eps = 1e-12
        if obs.final_response:
            acc = ir & (u_b >= L - eps)
            return Actions(np.where(acc, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))

        target = L + (1.0 - L) * (1.0 - tau ** self.GAMMA)
        final_phase = tau >= self.TAU_F - 1e-12
        price = self.price_of(target)
        if final_phase:
            reoffer = u_best >= L - eps
            price = np.where(reoffer, self.clamp(best_price), price)
        acc = ir & ((u_b >= target - eps) | (final_phase & (u_b >= L - eps)))
        if t == 0:
            acc = np.zeros(n, bool)
        kind = np.where(acc, ACCEPT, OFFER).astype(np.int64)
        kind = np.where(self.hopeless, WALK, kind)
        return Actions(kind, price.astype(np.int64))
