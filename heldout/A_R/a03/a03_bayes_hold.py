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
LEVELS = 50
SIGMA = 1.6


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
        # candidate prices (frame)
        step = max(1, int(np.ceil((hi - lo) / 100.0)))
        self.Pg = np.arange(lo, hi + 1, step, dtype=np.int64)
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

    def start_game(self, start):
        super().start_game(start)
        v = np.asarray(start.value, dtype=np.float64)
        # frame cost: seller cost, or reflected buyer value
        self.c = v if self.seller else self.flip - v
        self.res = np.ceil(self.c).astype(np.int64)
        self.hopeless = self.res > self.hi
        self.logw = np.tile(self.logprior, (self.n, 1))
        self.prev_offer = np.full(self.n, -1, np.int64)  # frame price of my previous offer

    def _fr(self, x):
        x = np.asarray(x, dtype=np.int64)
        return x if self.seller else self.flip - x

    def _update(self, obs, t):
        # opponent's latest offer at turn t-1 (if any) and rejection of my previous offer
        s = t - 1
        if s < 0:
            return
        raw = obs.offers[:, s]
        has = raw >= 0
        o = self._fr(raw).astype(np.float64)
        pred = self.O[:, s][None, :]
        ll = -0.5 * ((o[:, None] - pred) / SIGMA) ** 2
        # censoring: my previous offer was not accepted at s (they countered)
        pv = self.prev_offer.astype(np.float64)
        acc = self.A[:, s][None, :]
        viol = np.maximum(0.0, acc - pv[:, None] + 1.0)
        ll = ll - 0.5 * (viol / SIGMA) ** 2 * (self.prev_offer >= 0)[:, None]
        ll = np.where(has[:, None], ll, 0.0)
        lw = self.logw + ll
        lw -= lw.max(axis=1, keepdims=True)
        self.logw = lw

    def act(self, obs):
        n, t = self.n, obs.t
        act = obs.active
        S = np.where(obs.standing >= 0, self._fr(obs.standing), -1)
        if t >= 1:
            self._update(obs, t)
        if obs.final_response:
            acc = (S >= self.res) & ~self.hopeless
            kind = np.where(acc, ACCEPT, WALK)
            return Actions(kind.astype(np.int64), np.zeros(n, np.int64))
        w = np.exp(self.logw)
        w /= w.sum(axis=1, keepdims=True)
        M = w.astype(np.float32) @ self.D[t]          # [n, P]
        EV = (self.Pg[None, :] - self.c[:, None]) * M
        EV = np.where(self.Pg[None, :] >= self.res[:, None], EV, -1.0)
        EV = np.where(self.Pg[None, :] > S[:, None], EV, -1.0)
        j = EV.argmax(axis=1)
        best = EV[np.arange(n), j]
        P = self.Pg[j]
        # when nothing positive, offer the max price (nothing to lose, still IR)
        P = np.maximum(P, self.res)
        P = np.clip(P, self.lo, self.hi)
        accept = (t >= 1) & (S >= self.res) & (S - self.c >= best) & ~self.hopeless
        self.prev_offer = np.where(accept, self.prev_offer, P)
        kind = np.where(accept, ACCEPT, OFFER)
        kind = np.where(self.hopeless, WALK, kind)
        price = self._fr(P)
        return Actions(kind.astype(np.int64), price.astype(np.int64))

    def end_game(self, end):
        pass
