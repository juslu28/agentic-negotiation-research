"""a03_bayes_hold: Bayesian opponent-model trader.

Maintains a posterior over a family of opponent models (time-dependent curves with several
concession exponents, fixed-demand, accept-anything) and their reservation levels, updated from
every observed offer and from every rejection of our own offers. It then offers the price that
maximises expected profit (price margin times the survival-discounted probability and timing of
acceptance), and accepts the standing offer when it beats that expected value.
Works in a seller frame; the buyer role is the mirror image (reflected prices).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, OFFER, WALK, SELLER, Actions, Strategy

PSIS = (0.2, 0.5, 1.0, 2.0, 5.0)
LEVELS = 24
SIGMA = 2.6
MIS0 = 4.0
MIS1 = 4.0
FB_K = 1.25
FB_E = 0.1
FB_D = 0.07


class BayesHold(Strategy):
    name = "a03_bayes_hold"

    def reset_match(self, info):
        super().reset_match(info)
        cfg = self.config
        T, q = cfg.T, cfg.q
        self.T = T
        self.q = q
        self.seller = self.role == SELLER
        self.par = 0 if self.seller else 1
        lo, hi = cfg.price_min, cfg.price_max
        self.lo, self.hi = lo, hi
        self.flip = lo + hi
        R = np.unique(np.round(np.linspace(lo, hi, LEVELS)).astype(np.int64)).astype(np.float64)
        L = len(R)
        opp_turns = [s for s in range(T + 1) if s % 2 != self.par]
        O = []  # offers table [H, T+1]; -1e9 where no offer
        A = []  # acceptance threshold table [H, T+1]; -1e9 where never accepts
        prior = []
        for psi in PSIS:
            for rho in R:
                o = np.full(T + 1, -1e9)
                a = np.full(T + 1, -1e9)
                for s in opp_turns:
                    if s < T:
                        x = np.floor(lo + (rho - lo) * (s / (T - 1)) ** (1.0 / psi) + 1e-9)
                        o[s] = x
                        a[s] = x
                    else:
                        a[s] = rho
                O.append(o); A.append(a); prior.append(1.0)
        for d in R:  # hardliner
            o = np.full(T + 1, -1e9); a = np.full(T + 1, -1e9)
            for s in opp_turns:
                if s < T:
                    o[s] = d
                a[s] = d
            O.append(o); A.append(a); prior.append(1.0 * len(PSIS) / 2)
        for rho in R:  # naive acceptor
            o = np.full(T + 1, -1e9); a = np.full(T + 1, -1e9)
            for s in opp_turns:
                if s < T:
                    o[s] = np.floor(lo + (rho - lo) * (s / (T - 1)) + 1e-9)
                a[s] = rho
            O.append(o); A.append(a); prior.append(1.0 * len(PSIS) / 2)
        self.O = np.array(O); self.A = np.array(A)
        self.logprior = np.log(np.array(prior))
        self.logprior -= np.log(np.exp(self.logprior).sum())
        self.H = len(self.O)
        self.s_final = T if self.par == 1 else T - 1
        self.O32 = self.O.astype(np.float32)
        self.A32 = self.A.astype(np.float32)
        self.w0 = np.exp(self.logprior)[None, :].astype(np.float32)
        # candidate prices (frame)
        step = max(1, int(np.ceil((hi - lo) / 34.0)))
        self.Pg = np.arange(lo, hi + 1, step, dtype=np.int64)
        self.Pf = self.Pg.astype(np.float32)
        # discount tables D[t] [H, P]
        self.D = {}
        for t in range(self.par, T, 2):
            D = np.zeros((self.H, len(self.Pg)), np.float32)
            done = np.zeros((self.H, len(self.Pg)), bool)
            for s in opp_turns:
                if s <= t:
                    continue
                e = s - t - (1 if t == 0 else 0)
                ok = (self.A[:, s][:, None] >= self.Pg[None, :]) & ~done
                D[ok] = (1.0 - q) ** e
                done |= ok
            self.D[t] = D
        self.M0 = (self.w0 @ self.D[self.par])[0][None, :] if self.par == 0 else None

    def start_game(self, start):
        super().start_game(start)
        v = np.asarray(start.value, dtype=np.float64)
        # frame cost: seller cost, or reflected buyer value
        self.c = v if self.seller else self.flip - v
        self.res = np.ceil(self.c).astype(np.int64)
        self.hopeless = self.res > self.hi
        self.LW = self.logprior.astype(np.float32)[None, :]
        self.MIS = np.zeros(1, np.float32)
        self.gprev = np.zeros(self.n, np.int64)
        self.key = np.zeros(self.n, np.uint64)
        self.c32 = self.c.astype(np.float32)
        self.any_hopeless = bool(self.hopeless.any())

    def _fr(self, x):
        x = np.asarray(x, dtype=np.int64)
        return x if self.seller else self.flip - x

    def _step(self, hist, t, parent_lw):
        """Add the evidence of the opponent's offer at turn t-1 (and the rejection of my offer at t-2)."""
        s = t - 1
        o = self._fr(hist[:, s]).astype(np.float32)
        ll = (o[:, None] - self.O32[:, s][None, :]) / np.float32(SIGMA)
        ll = ll * ll
        if s >= 1:
            pv = self._fr(hist[:, s - 1]).astype(np.float32)
            viol = np.maximum(np.float32(0.0), self.A32[:, s][None, :] - pv[:, None] + np.float32(1.0)) / np.float32(SIGMA)
            ll = ll + viol * viol
        return parent_lw - np.float32(0.5) * ll

    def act(self, obs):
        n, t = self.n, obs.t
        if obs.final_response:
            S = np.where(obs.standing >= 0, self._fr(obs.standing), -1)
            acc = (S >= self.res) & ~self.hopeless
            kind = np.where(acc, ACCEPT, WALK)
            return Actions(kind.astype(np.int64), np.zeros(n, np.int64))
        kind = np.full(n, WALK, np.int64)
        price = np.full(n, self.lo, np.int64)
        idx = np.flatnonzero(obs.active)
        m = idx.size
        if m == 0:
            return Actions(kind, price)
        if t == 0:
            M = self.M0
            inv = np.zeros(m, np.int64)
        else:
            raw = obs.offers[idx, :t]
            key = self.key[idx] * np.uint64(1000003) + (raw[:, t - 1].astype(np.uint64) + np.uint64(1))
            if t >= 2:
                key = key * np.uint64(1000033) + (raw[:, t - 2].astype(np.uint64) + np.uint64(1))
            uk, rep, inv = np.unique(key, return_index=True, return_inverse=True)
            inv = inv.reshape(-1)
            self.key[idx] = key
            lw = self._step(raw[rep], t, self.LW[self.gprev[idx[rep]]])
            mx = lw.max(axis=1, keepdims=True)
            mis = self.MIS[self.gprev[idx[rep]]] - mx[:, 0]
            lw -= mx
            self.LW = lw
            self.MIS = mis
            self.gprev[idx] = inv
            w = np.exp(lw)
            w /= w.sum(axis=1, keepdims=True)
            M = w @ self.D[t]                                 # [G, P]
            om = np.clip((mis - MIS0) / MIS1, 0.0, 1.0).astype(np.float32)
            if False:
                olast = self._fr(raw[rep, t - 1]).astype(np.float32)
                span = np.maximum(self.hi - olast, 1.0)
                pr = np.clip((self.hi - self.Pf[None, :]) / span[:, None], 0.0, 1.0)
                disc_f = np.float32((1.0 - self.q) ** (self.s_final - t))
                disc_n = np.float32((1.0 - self.q) ** (1 if t >= 1 else 0))
                Mfb = np.where(self.Pf[None, :] <= olast[:, None], disc_n, disc_f * pr)
                M = (1.0 - om)[:, None] * M + om[:, None] * Mfb
        c = self.c32[idx]
        fb = np.zeros(m, bool) if t == 0 else (self.MIS[inv] > MIS0 + 0.5 * MIS1)
        res = self.res[idx]
        S = obs.standing[idx]
        if not self.seller:
            S = np.where(S >= 0, self.flip - S, -1)
        EV = (self.Pf[None, :] - c[:, None]) * M[inv]
        lb = np.maximum(res, S + 1)
        EV[self.Pg[None, :] < lb[:, None]] = -1.0
        j = EV.argmax(axis=1)
        P = np.minimum(np.maximum(self.Pg[j], res), self.hi)
        if t >= 1:
            best = EV[np.arange(m), j]
            accept = (S >= res) & (S - c >= best)
            k = np.where(accept, ACCEPT, OFFER)
        else:
            k = np.full(m, OFFER, np.int64)
        if fb.any():
            xt = min(t / (self.T - 1), 1.0)
            span = np.maximum(self.hi - res, 0.0)
            pc = np.ceil(res + span * (FB_E + (1.0 - FB_E) * (1.0 - xt) ** FB_K) - 1e-9).astype(np.int64)
            pc = np.minimum(np.maximum(pc, res), self.hi)
            thr = np.ceil(pc - FB_D * span)
            P = np.where(fb, pc, P)
            k = np.where(fb, np.where((S >= thr) & (S >= res), ACCEPT, OFFER), k)
        if self.any_hopeless:
            k = np.where(self.hopeless[idx], WALK, k)
        kind[idx] = k
        price[idx] = P if self.seller else self.flip - P
        return Actions(kind, price)
