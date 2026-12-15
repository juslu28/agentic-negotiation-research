"""a03_curve_fit: regression-based opponent extrapolator.

Fits the opponent's concession path o(s) = lo + (rho - lo) * (s/(T-1))**beta to the offers seen so
far (log-log least squares), extrapolates its final reach rho and the time at which it will reach
any given price, then picks the price that maximises expected profit
(price margin x survival-discounted wait until the opponent's curve reaches it), averaged over a
small fan of scenarios for rho to hedge the extrapolation error. Accepts the standing offer when
it beats that expected value. Works in a seller frame; the buyer role mirrors prices.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, OFFER, WALK, SELLER, Actions, Strategy

SCEN = (0.8, 0.92, 1.0, 1.08)
SW = (0.2, 0.3, 0.3, 0.2)
MIN_NV = 2
RMSE_MAX = 4.0
FB_K = 1.25
FB_E = 0.1
FB_D = 0.07
PRIOR_FRAC = (0.25, 0.45, 0.65, 0.85)


class CurveFit(Strategy):
    name = "a03_curve_fit"

    def reset_match(self, info):
        super().reset_match(info)
        cfg = self.config
        self.T, self.q = cfg.T, cfg.q
        self.seller = self.role == SELLER
        self.par = 0 if self.seller else 1
        self.lo, self.hi = float(cfg.price_min), float(cfg.price_max)
        self.flip = cfg.price_min + cfg.price_max
        self.s_final = cfg.T if self.par == 1 else cfg.T - 1
        step = max(1, int(np.ceil((cfg.price_max - cfg.price_min) / 40.0)))
        self.Pg = np.arange(cfg.price_min, cfg.price_max + 1, step, dtype=np.int64)
        self.Pf = self.Pg.astype(np.float32)

    def start_game(self, start):
        super().start_game(start)
        v = np.asarray(start.value, dtype=np.float64)
        c = v if self.seller else self.flip - v
        self.c32 = c.astype(np.float32)
        self.res = np.ceil(c).astype(np.int64)
        self.hopeless = self.res > self.config.price_max
        self.any_hopeless = bool(self.hopeless.any())

    def _estimate(self, oppm, cols):
        """(rho_hat, beta, nv) per row from the opponent's offers (matrix [m, k] at turns ``cols``)."""
        m = oppm.shape[0]
        T = self.T
        o = oppm.astype(np.float64)
        if not self.seller:
            o = self.flip - o
        y = o - self.lo
        sx = cols.astype(np.float64)
        valid = (y > 1.0) & (sx[None, :] >= 1.0)
        nv = valid.sum(axis=1)
        lx = np.log(np.maximum(sx, 1.0) / (T - 1))[None, :] * np.ones((m, 1))
        ly = np.log(np.maximum(y, 1.0))
        vm = valid.astype(np.float64)
        cnt = np.maximum(nv, 1)
        mx = (lx * vm).sum(axis=1) / cnt
        my = (ly * vm).sum(axis=1) / cnt
        cxy = (((lx - mx[:, None]) * (ly - my[:, None])) * vm).sum(axis=1)
        vxx = (((lx - mx[:, None]) ** 2) * vm).sum(axis=1)
        beta = np.where(vxx > 1e-9, cxy / np.maximum(vxx, 1e-9), 1.0)
        beta = np.clip(beta, 0.15, 6.0)
        beta = np.where(nv >= 2, beta, 1.0)
        # extrapolate from the last valid point
        last = np.where(valid.any(axis=1), (valid.shape[1] - 1 - np.argmax(valid[:, ::-1], axis=1)), 0)
        rows = np.arange(m)
        y_last = ly[rows, last]
        x_last = lx[rows, last]
        rho = self.lo + np.exp(y_last - beta * x_last)
        rho = np.clip(rho, self.lo, self.hi)
        # use the latest offer as a floor on rho
        olast = o[:, -1] if o.shape[1] else np.full(m, self.lo)
        rho = np.maximum(rho, olast)
        # fit quality: rmse in price units over all offers (zero-concession rows fit trivially)
        xs = np.maximum(sx, 1.0)[None, :] / (T - 1)
        pred = self.lo + (rho - self.lo)[:, None] * xs ** beta[:, None]
        err = (pred - o) * (sx[None, :] >= 1.0)
        cnt2 = np.maximum((sx >= 1.0).sum(), 1)
        rmse = np.sqrt((err ** 2).sum(axis=1) / cnt2)
        self.rmse = rmse
        return rho, beta, nv

    def _value(self, rho, beta, t):
        """EV multiplier M[m, P]: survival-discounted indicator that the curve reaches P."""
        T = self.T
        P = self.Pf[None, :].astype(np.float64)
        rr = rho[:, None]
        okp = P <= rr + 1e-9
        x = np.clip((P - self.lo) / np.maximum(rr - self.lo, 1e-6), 0.0, 1.0) ** (1.0 / beta[:, None])
        sp = np.ceil(x * (T - 1) - 1e-9)
        s0 = np.maximum(sp, t + 1)
        s_opp = np.where((s0 % 2) != self.par, s0, s0 + 1)
        s_opp = np.minimum(s_opp, self.s_final)
        e = s_opp - t - (1 if t == 0 else 0)
        M = (1.0 - self.q) ** e
        return np.where(okp, M, 0.0)

    def act(self, obs):
        n, t = self.n, obs.t
        if obs.final_response:
            S = np.where(obs.standing >= 0, obs.standing if self.seller else self.flip - obs.standing, -1)
            acc = (S >= self.res) & ~self.hopeless
            kind = np.where(acc, ACCEPT, WALK)
            return Actions(kind.astype(np.int64), np.zeros(n, np.int64))
        kind = np.full(n, WALK, np.int64)
        price = np.full(n, int(self.lo), np.int64)
        idx = np.flatnonzero(obs.active)
        m = idx.size
        if m == 0:
            return Actions(kind, price)
        c = self.c32[idx]
        res = self.res[idx]
        S = obs.standing[idx]
        if not self.seller:
            S = np.where(S >= 0, self.flip - S, -1)
        cols = np.arange(0 if self.par == 1 else 1, t, 2)
        nP = self.Pg.size
        if cols.size:
            oppm = obs.offers[idx][:, cols]
            key = np.zeros(m, np.uint64)
            for j in range(cols.size):
                key = key * np.uint64(1000003) + (oppm[:, j].astype(np.uint64) + np.uint64(1))
            uk, rep, inv = np.unique(key, return_index=True, return_inverse=True)
            inv = inv.reshape(-1)
            sub = oppm[rep]
            G = rep.size
            rho, beta, nv = self._estimate(sub, cols)
            rmse = self.rmse
            Sg = sub[:, -1].astype(np.float64)
            if not self.seller:
                Sg = self.flip - Sg
            Mg = np.zeros((G, nP))
            for f, w in zip(SCEN, SW):
                r2 = self.lo + (rho - self.lo) * f
                r2 = np.maximum(r2, Sg)
                Mg += w * self._value(r2, beta, t)
            informed = nv >= 1
            if (~informed).any():
                Mp = np.zeros((G, nP))
                for fr in PRIOR_FRAC:
                    r0 = np.full(G, self.lo + (self.hi - self.lo) * fr)
                    Mp += 0.25 * self._value(r0, np.ones(G), t)
                Mg = np.where(informed[:, None], Mg, Mp)
            M = Mg[inv]
            badg = (nv < MIN_NV) | (rmse > RMSE_MAX)
            bad = badg[inv]
        else:
            Mp = np.zeros((1, nP))
            for fr in PRIOR_FRAC:
                r0 = np.full(1, self.lo + (self.hi - self.lo) * fr)
                Mp += 0.25 * self._value(r0, np.ones(1), t)
            M = np.broadcast_to(Mp, (m, nP))
            bad = np.zeros(m, bool)
        EV = (self.Pf[None, :] - c[:, None]) * M
        lb = np.maximum(res, S + 1)
        EV[self.Pg[None, :] < lb[:, None]] = -1.0
        j = EV.argmax(axis=1)
        best = EV[np.arange(m), j]
        P = np.minimum(np.maximum(self.Pg[j], res), int(self.hi))
        if t >= 1:
            accept = (S >= res) & (S - c >= best)
            k = np.where(accept, ACCEPT, OFFER)
        else:
            k = np.full(m, OFFER, np.int64)
        if self.any_hopeless:
            k = np.where(self.hopeless[idx], WALK, k)
        if t >= 1:
            if bad.any():
                xt = min(t / (self.T - 1), 1.0)
                span = np.maximum(self.hi - res, 0.0)
                pc = np.ceil(res + span * (FB_E + (1.0 - FB_E) * (1.0 - xt) ** FB_K) - 1e-9).astype(np.int64)
                pc = np.minimum(np.maximum(pc, res), int(self.hi))
                P = np.where(bad, pc, P)
                thr = np.ceil(pc - FB_D * span)
                k = np.where(bad, np.where((S >= thr) & (S >= res), ACCEPT, OFFER), k)
        kind[idx] = k
        price[idx] = P if self.seller else self.flip - P
        return Actions(kind, price)
