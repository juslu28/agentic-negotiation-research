"""a05 haggling strategy (both roles): aspiration curve + Bayesian opponent-curve model.

Own offers follow a time-dependent aspiration curve from an opening point towards the
reservation price (concession exponent scaled by the breakdown risk q*T). During a game
the opponent's offers are fitted by a family of time-dependent curves (posterior mixture over
concession exponents); the fit gives expected future offers and an estimate of the opponent's
reservation. A standing offer is accepted if it is individually rational and either meets
the planned counter or beats the discounted expected value of waiting. The buyer's last
offer (turn T-1) maximises (value - x) * P(seller accepts x) under the fitted reservation
model blended with a broad prior. The seller's final response accepts any rational offer.
Everything is read from the EnvConfig and the game history; no randomness is used.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import SELLER, Actions, Strategy, TurnObs
from negotiation.strategy_utils import (
    at_least_as_good, make_actions, opponent_role, reservation_price, round_toward_self,
)

PSI_GRID = (0.1, 0.2, 0.35, 0.5, 0.7, 1.0, 1.5, 2.5, 4.0, 6.0, 10.0)


class A05Strategy(Strategy):
    name = "a05"

    def __init__(self, psi_s=0.35, psi_b=0.35, open_s=1.0, open_b=1.0,
                 end_margin=0.06, slack=0.0, lam_min=0.02, lam_mult=2.0,
                 margin=1.0, min_obs=2, qk=0.75, pen=1.0, use_sched=1.0,
                 sig_fit=2.0, w_exp=0.3, fin_s=0.02, jf=0.0):
        self.psi_s, self.psi_b = float(psi_s), float(psi_b)
        self.open_s, self.open_b = float(open_s), float(open_b)
        self.end_margin, self.slack = float(end_margin), float(slack)
        self.lam_min, self.lam_mult = float(lam_min), float(lam_mult)
        self.margin, self.min_obs, self.qk = float(margin), int(min_obs), float(qk)
        self.pen, self.use_sched = float(pen), float(use_sched)
        self.sig_fit, self.w_exp, self.fin_s = float(sig_fit), float(w_exp), float(fin_s)
        self.jf = float(jf)

    # ------------------------------------------------------------------
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.R = float(cfg.price_max - cfg.price_min)
        self.extreme = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        self.res = np.clip(self.res, cfg.price_min, cfg.price_max).astype(np.int64)
        val = np.asarray(self.value, dtype=np.float64)
        op = self.open_s if self.seller else self.open_b
        a0 = np.clip(val + op * (self.extreme - val), cfg.price_min, cfg.price_max)
        tgt = np.clip(self.res + self.s * self.end_margin * self.R, cfg.price_min, cfg.price_max)
        self.target = self._better_of(tgt, self.res)
        self.a0 = self._better_of(a0, self.target)

    def _better_of(self, a, b):
        return np.maximum(a, b) if self.seller else np.minimum(a, b)

    def _better(self, a, b):
        return at_least_as_good(self.role, a, b)

    def _ir(self, price):
        return self._better(price, self.res)

    def _plan(self, t):
        psi = (self.psi_s if self.seller else self.psi_b) * math.exp(self.qk * self.config.q * self.config.T)
        frac = min(1.0, t / (self.config.T - 1)) ** (1.0 / psi)
        if t >= 2:
            frac = max(frac, self.jf)
        x = self.a0 + (self.target - self.a0) * frac
        p = round_toward_self(self.role, np.clip(x, self.config.price_min, self.config.price_max))
        return np.where(self._ir(p), p, self.res).astype(np.int64)

    # ------------------------------------------------------------------
    def act(self, obs: TurnObs) -> Actions:
        n, t, T = self.n, obs.t, self.config.T
        zero = np.zeros(n, np.int64)
        if obs.final_response:
            acc = self._ir(obs.standing) & ~self.hopeless
            return make_actions(zero, accept=acc, walk=~acc)
        my = self._plan(t)
        if t == 0:
            return make_actions(my, walk=self.hopeless)
        standing = obs.standing
        ir_st = self._ir(standing)
        fit = self._fit(obs)
        vwait, xfin = self._continuation(obs, fit)
        sur_now = self.s * (standing - np.asarray(self.value, dtype=np.float64))
        nobs = len(range(1 if self.seller else 0, t, 2))
        acc_cont = ir_st & (sur_now >= self.margin * vwait) & (nobs >= self.min_obs)
        if (not self.seller) and t == T - 1:
            fin = np.where(xfin >= 0, xfin, my)
            my = np.where(nobs >= self.min_obs, fin, my)
            my = np.minimum(my, np.maximum(self.res, 0))
            my = np.where(self._ir(my), my, self.res).astype(np.int64)
            acc = (ir_st & self._better(standing, my)) if self.use_sched else acc_cont
            acc = acc | acc_cont
        else:
            slack = np.round(self.slack * self.R).astype(np.int64)
            acc_s = ir_st & self._better(standing + self.s * slack, my)
            acc = acc_cont | (acc_s if self.use_sched else False)
        return make_actions(my, accept=acc, walk=self.hopeless)

    # ------------------------------------------------------------------
    def _fit(self, obs):
        """Posterior over curves o(u) = a0 + b * (u/(T-1))**(1/psi) for the opponent's offers."""
        cfg, T, t = self.config, self.config.T, obs.t
        par = 1 if self.seller else 0
        off = obs.offers[:, par:t:2].astype(np.float64)
        m = off.shape[1]
        n = self.n
        a0 = off[:, 0] if m else np.zeros(n)
        us = np.arange(par, t, 2, dtype=np.float64)[:m] / (T - 1)
        y = off - a0[:, None]
        ips = 1.0 / np.array(PSI_GRID)
        g = us[None, :] ** ips[:, None]                       # [G, m]
        den = (g * g).sum(axis=1) + 1e-12                     # [G]
        B = (y @ g.T).T / den[:, None]                        # [G, n]
        if self.s > 0:      # opponent is the buyer: its offers rise
            B = np.clip(B, 0.0, (cfg.price_max - a0)[None, :])
        else:
            B = np.clip(B, (cfg.price_min - a0)[None, :], 0.0)
        yg = (y @ g.T).T                                       # [G, n]
        sse = np.maximum((y * y).sum(axis=1)[None, :] - 2.0 * B * yg + B * B * den[:, None], 0.0)
        pri = self.pen * np.abs(np.log(np.array(PSI_GRID)))[:, None]
        L = -sse / (2.0 * self.sig_fit ** 2) - pri
        L -= L.max(axis=0, keepdims=True)
        W = np.exp(L)
        W /= W.sum(axis=0, keepdims=True)
        step = np.abs(off[:, -1] - off[:, -2]) if m >= 2 else np.zeros(n)
        return a0, B, W, step

    def _pred(self, fit, u):
        a0, B, W, _ = fit
        f = min(max(u / (self.config.T - 1), 0.0), 1.0)
        ip = 1.0 / np.array(PSI_GRID)
        return a0 + (f ** ip) @ (W * B)

    def _continuation(self, obs, fit):
        """(best discounted surplus from waiting, optimal last-offer price or -1)."""
        cfg, T, t, q = self.config, self.config.T, obs.t, self.config.q
        val = np.asarray(self.value, dtype=np.float64)
        n = self.n
        best = np.zeros(n)
        j = 1
        last_turn = T if self.seller else T - 1
        while t + 2 * j <= last_turn:
            u = t + 2 * j - 1
            p = np.clip(self._pred(fit, u), cfg.price_min, cfg.price_max)
            p = np.floor(p) if self.seller else np.ceil(p)
            sur = np.maximum(self.s * (p - val), 0.0) * (1.0 - q) ** (2 * j)
            best = np.maximum(best, sur)
            j += 1
        xbest = np.full(n, -1.0)
        if not self.seller:
            a0, B, W, step = fit
            return self._final_block(obs, fit, best, val)
        return best, np.full(n, -1.0)

    def _final_block(self, obs, fit, best, val):
        cfg, T, t, q = self.config, self.config.T, obs.t, self.config.q
        n = self.n
        xbest = np.full(n, -1.0)
        rows = obs.active if t == T - 1 else (obs.active & self._ir(obs.standing))
        idx = np.flatnonzero(rows)
        if idx.size == 0:
            return best, xbest
        a0, B, W, step = fit
        a0, B, W, step, v = a0[idx], B[:, idx], W[:, idx], step[idx], val[idx]
        m = idx.size
        ask_now = obs.standing[idx].astype(np.float64)
        pe = self._pred((a0, B, W, step), T - 2)
        ask_end = np.minimum(np.clip(pe, cfg.price_min, cfg.price_max), ask_now)
        own = np.maximum(obs.own_last[idx].astype(np.float64), cfg.price_min)
        hi = np.minimum(np.floor(v), ask_now)
        lo = np.minimum(own, hi)
        xs = lo[None, :] + (hi - lo)[None, :] * np.linspace(0.0, 1.0, 17 if t == T - 1 else 5)[:, None]
        xs = np.floor(xs)
        # fitted-reservation component: seller reservation r_k = a0 + b_k per curve, logistic noise
        sc = max(self.fin_s * self.R, 1e-6)
        r_k = np.clip(a0[None, :] + B, cfg.price_min, cfg.price_max)
        z = np.clip((xs[None, :, :] - r_k[:, None, :]) / sc, -30, 30)       # [G, X, m]
        F_fit = (W[:, None, :] / (1.0 + np.exp(-z))).sum(axis=0)
        # broad prior: reservation = ask_end - Exp(lam)
        lam = np.maximum(self.lam_min * self.R, self.lam_mult * step)
        F_exp = np.where(xs >= ask_end[None, :], 1.0,
                         np.exp(-(ask_end[None, :] - xs) / np.maximum(lam, 1e-9)[None, :]))
        F = (1.0 - self.w_exp) * F_fit + self.w_exp * F_exp
        F = np.where(xs >= ask_now[None, :], 1.0, F)
        ev = np.maximum(v[None, :] - xs, 0.0) * F * (1.0 - q) ** (T - t)
        i = np.argmax(ev, axis=0)
        ar = np.arange(m)
        xbest[idx] = xs[i, ar]
        best = best.copy()
        best[idx] = np.maximum(best[idx], ev[i, ar])
        return best, xbest
