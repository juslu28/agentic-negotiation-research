"""a10_commit: commitment planner.

Same opponent-model mixture and planning as a10_bayes (fit concession curves to
the opponent's offers, infer its reservation price, compare accepting with
screening offers and with the discounted value of waiting), but its own default
stance is commitment: the seller keeps its opening ask and the buyer keeps its
low bid and neither concedes on a clock. A concession ladder starts only once
the opponent has stalled (repeated identical offers), which gives reciprocal
concessions (tit-for-tat types) a way to respond while leaving fixed-concession-
curve opponents to do all the conceding.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class CommitPlanner(Strategy):
    name = "a10_commit"

    def __init__(self, z=0.25, delta0=0.0, sig=1.2, w_const=0.15, w_naive=0.3,
                 shade_frac=0.15, w_shade=0.3, hold=1.0, bhold=0.0, kS=1.0, kB=1.0, kconst=3, topk=5, sstep=0.1, qmult=1.0, eps=0.0, s_open=1.0,
                 psis=(0.2, 0.4, 0.7, 1.0, 2.0, 5.0)):
        self.z = float(z)
        self.delta0 = float(delta0)
        self.sig = float(sig)
        self.w_const = float(w_const)
        self.w_naive = float(w_naive)
        self.shade_frac = float(shade_frac)
        self.w_shade = float(w_shade)
        self.hold = float(hold)
        self.bhold = float(bhold)
        self.kS = float(kS)
        self.kB = float(kB)
        self.kconst = int(kconst)
        self.topk = int(topk)
        self.sstep = float(sstep)
        self.qmult = float(qmult)
        self.eps = float(eps)
        self.s_open = float(s_open)
        self.psis = tuple(float(x) for x in psis)

    # ------------------------------------------------------------------
    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        v = np.asarray(start.value, dtype=np.float64)
        self.val = v
        self.res = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        self.pmin, self.pmax = float(cfg.price_min), float(cfg.price_max)
        self.rng_span = self.pmax - self.pmin
        og = np.asarray(cfg.value_grid if self.seller else cfg.cost_grid, dtype=np.float64)
        self.og_lo, self.og_hi = float(og.min()), float(og.max())

    # ------------------------------------------------------------------
    def act(self, obs):
        n, t, T, q = self.n, obs.t, self.config.T, self.config.q
        res = self.res
        stand = obs.standing
        if obs.final_response:
            acc = (stand >= res) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        default = self._default_price(obs)
        par = 1 if self.seller else 0
        turns = list(range(par, t, 2))
        obs_off = np.asarray(obs.offers[:, par:t:2], dtype=np.float64)
        m = len(turns)
        have = stand != NO_PRICE
        if m < 1 or t < 2:
            return self._finish(obs, default, np.zeros(n, bool))
        idx = np.flatnonzero(obs.active)
        if idx.size == 0:
            return self._finish(obs, default, np.zeros(n, bool))
        price = default.astype(np.float64).copy()
        accept = np.zeros(n, bool)
        pr, ac = self._plan(obs, default[idx], turns, obs_off[idx], idx)
        price[idx] = pr
        accept[idx] = ac
        return self._finish(obs, price, accept, auto=False)

    # ------------------------------------------------------------------
    def _default_price(self, obs):
        n, t, T = self.n, obs.t, self.config.T
        frac = t / (T - 1)
        r = self.res.astype(np.float64)
        if self.seller:
            p = r + (self.pmax - r) * (self.hold + (1.0 - self.hold) * (1.0 - frac) ** self.kS)
            if t == 0:
                p = r + (self.pmax - r) * self.s_open
            p = np.ceil(np.maximum(p, r))
        else:
            p = np.floor(r * self.bhold * frac ** self.kB)
        if self.sstep > 0 and t >= 3:
            par = 1 if self.seller else 0
            seq = np.asarray(obs.offers[:, par:t:2])
            if seq.shape[1] >= 2:
                eq = (seq[:, 1:] == seq[:, :-1]) & (seq[:, 1:] != NO_PRICE)
                ns = eq.sum(axis=1)
                if self.seller:
                    p = np.maximum(p - self.sstep * self.rng_span * ns, r)
                else:
                    p = np.minimum(p + self.sstep * self.rng_span * ns, r)
                p = np.ceil(p) if self.seller else np.floor(p)
        return np.clip(p, self.pmin, self.pmax).astype(np.int64)

    def _finish(self, obs, price, accept, auto=True):
        """Make actions: keep own offer IR; an offer never crosses the standing offer."""
        n = self.n
        res = self.res
        price = np.clip(price, self.pmin, self.pmax).astype(np.int64)
        stand = obs.standing
        have = stand != NO_PRICE
        if self.seller:
            price = np.maximum(price, res)
            if not auto:
                price = np.where(have & ~accept, np.maximum(price, stand + 1), price)
                price = np.minimum(price, int(self.pmax))
            better = have & (stand >= price)
        else:
            price = np.minimum(price, res)
            if not auto:
                price = np.where(have & ~accept, np.minimum(price, stand - 1), price)
                price = np.maximum(price, int(self.pmin))
            better = have & (stand <= price)
        ir = ((stand >= res) if self.seller else (stand <= res))
        acc = (accept | better) & ir & have
        return make_actions(price, accept=acc & ~self.hopeless, walk=self.hopeless)

    # ------------------------------------------------------------------
    def _plan(self, obs, default, turns, obs_off, idx):
        cfg = self.config
        n, t, T, q = idx.size, obs.t, cfg.T, min(0.95, cfg.q * self.qmult)
        val = self.val[idx]
        res = self.res[idx]
        stand = obs.standing[idx]
        have = stand != NO_PRICE
        s = self.s
        sig = self.sig
        span = self.rng_span
        Tm1 = float(T - 1)
        opp_seller = not self.seller            # the opponent is a seller when I am the buyer
        a0 = obs_off[:, 0].copy() if opp_seller else np.full(n, self.pmin)
        psis = np.asarray(self.psis)
        P = len(psis)
        tk = np.asarray(turns, dtype=np.float64)
        f = (tk[None, :] / Tm1) ** (1.0 / psis[:, None])         # [P, m]
        d = obs_off - a0[:, None]                                # [n, m]
        den = (f * f).sum(axis=1)                                # [P]
        num = d @ f.T                                            # [n, P]
        Rm = np.where((den > 1e-9)[None, :], num / np.maximum(den, 1e-12)[None, :], 0.0)
        Rh = a0[:, None] + Rm
        last_o = obs_off[:, -1]
        if opp_seller:
            lo = np.full(n, self.og_lo)
            hi = np.maximum(np.minimum(obs_off.min(axis=1), self.og_hi), lo)
        else:
            hi = np.full(n, self.og_hi)
            lo = np.minimum(np.maximum(obs_off.max(axis=1), self.og_lo), hi)
        Rh = np.clip(Rh, lo[:, None], hi[:, None])
        fit = a0[:, None, None] + (Rh[:, :, None] - a0[:, None, None]) * f[None, :, :]
        sse = ((fit - obs_off[:, None, :]) ** 2).sum(axis=2)     # [n, P]
        flast = f[:, -1]
        jac = np.minimum(1.0, 1.0 / np.maximum(flast * span, 1e-9))
        logw = -sse / (2 * sig * sig) + np.log(jac)[None, :]
        logw = np.where((flast > 1e-6)[None, :], logw, -50.0)
        if self.eps > 0:
            logw = np.logaddexp(logw, np.log(self.eps))
        D = last_o
        kc = min(obs_off.shape[1], self.kconst)
        sse_c = ((obs_off[:, -kc:] - D[:, None]) ** 2).sum(axis=1)
        logw_c = np.log(self.w_const) - sse_c / (2 * sig * sig) + np.log(1.0 / span)
        i1 = int(np.argmin(np.abs(psis - 1.0)))
        logw_n = np.log(self.w_naive) + logw[:, i1]
        shade = self.shade_frac * span
        ws = self.w_shade
        if opp_seller:      # I am the buyer: the seller may shade its curve relative to its true cost
            LW = np.concatenate([logw + np.log(1 - ws), logw + np.log(ws), logw_c[:, None], logw_n[:, None]], axis=1)
            R_curve = np.concatenate([Rh, Rh, D[:, None], Rh[:, i1:i1 + 1]], axis=1)
            psi_m = np.concatenate([psis, psis, [np.inf, 1.0]])
            shade_m = np.concatenate([np.zeros(P), np.full(P, shade), [0.0, 0.0]])
            flast_m = np.concatenate([flast, flast, [1.0, flast[i1]]])
        else:
            LW = np.concatenate([logw, logw_c[:, None], logw_n[:, None]], axis=1)
            R_curve = np.concatenate([Rh, D[:, None], Rh[:, i1:i1 + 1]], axis=1)
            psi_m = np.concatenate([psis, [np.inf, 1.0]])
            shade_m = np.zeros(len(psi_m))
            flast_m = np.concatenate([flast, [1.0, flast[i1]]])
        M = len(psi_m)
        LW = LW - LW.max(axis=1, keepdims=True)
        w = np.exp(LW)
        w /= w.sum(axis=1, keepdims=True)
        kind_const = np.isinf(psi_m)
        kind_naive = np.zeros(M, bool)
        kind_naive[-1] = True
        flast_m = np.maximum(flast_m, 1e-3)
        a0m = a0[:, None]
        # opponent counters for turns t-1 .. T-1 in one shot: [n, nt, M]
        t_lo = max(t - 1, 0)
        taus = np.arange(t_lo, T, dtype=np.float64)
        inv_psi = np.where(kind_const, 1.0, 1.0 / np.where(kind_const, 1.0, psi_m))
        ft = (taus[:, None] / Tm1) ** inv_psi[None, :]                       # [nt, M]
        ft = np.where(kind_const[None, :], 0.0, ft)
        O = a0m[:, None, :] + (R_curve - a0m)[:, None, :] * ft[None, :, :]
        O = np.where(kind_const[None, None, :], D[:, None, None], O)
        O = np.ceil(O) if opp_seller else np.floor(O)
        R_fin = R_curve - shade_m[None, :] if opp_seller else R_curve
        R_fin = np.where(kind_const[None, :], D[:, None], R_fin)
        R_fin = np.where(kind_naive[None, :], R_curve, R_fin)
        R_fin = np.ceil(R_fin) if opp_seller else np.floor(R_fin)
        R_fin = np.where(kind_naive[None, :], np.ceil(R_curve) if opp_seller else np.floor(R_curve), R_fin)

        def Oat(tau):
            return O[:, min(tau, T - 1) - t_lo, :]

        def thr_price(tau_opp):
            """Price I must offer so that the opponent accepts at its turn tau_opp, per model: [n, M]."""
            if tau_opp >= T:
                return R_fin
            return np.where(kind_naive[None, :], R_fin, Oat(tau_opp))

        def uval(p):
            return np.maximum(s * (p - val[:, None]), 0.0)

        last_turn = T - 2 if self.seller else T - 1
        nxt = uval(Oat(T - 1)) if self.seller else np.zeros((n, M))
        tau = last_turn
        while tau >= t + 2:
            acc = uval(Oat(tau - 1))
            off = (1 - q) * uval(thr_price(tau + 1))
            nxt = np.maximum(np.maximum(acc, off), (1 - q) ** 2 * nxt)
            tau -= 2
        Wnext = nxt
        thr_next = thr_price(t + 1)                              # [n, M]
        ft1 = np.where(kind_const, 0.0, (min(t + 1, T - 1) / Tm1) ** inv_psi)
        mg = np.minimum(self.delta0 + self.z * sig * ft1 / flast_m, span / 4.0)[None, :]
        kk = min(self.topk, M)
        top = np.argpartition(-w, kk - 1, axis=1)[:, :kk] if kk < M else np.tile(np.arange(M), (n, 1))
        ar0 = np.arange(n)[:, None]
        thr_top = thr_next[ar0, top]
        mg_top = np.broadcast_to(mg, (n, M))[ar0, top]
        C = np.concatenate([thr_top - mg_top if self.seller else thr_top + mg_top,
                            default.astype(np.float64)[:, None]], axis=1)       # [n, K]
        C = np.clip(np.round(C), self.pmin, self.pmax)
        C = np.maximum(C, res[:, None]) if self.seller else np.minimum(C, res[:, None])
        if (t + 1) >= T:
            accepted = C[:, :, None] >= R_fin[:, None, :]
        elif self.seller:
            accepted = C[:, :, None] <= thr_next[:, None, :]
        else:
            accepted = C[:, :, None] >= thr_next[:, None, :]
        nv = R_fin[:, -1:]
        naive_acc = (C >= nv) if opp_seller else (C <= nv)
        accepted[:, :, -1] = naive_acc
        uC = np.maximum(s * (C - val[:, None]), 0.0)         # [n, K]
        stay = (1 - q) * Wnext                                    # [n, M]
        # EV = (1-q) * sum_m w_m [acc * uC + (1-acc) * stay_m]
        ev_acc = (accepted * w[:, None, :]).sum(axis=2)           # prob accepted
        ev_stay = ((~accepted) * (w * stay)[:, None, :]).sum(axis=2)
        EV = (1 - q) * (ev_acc * uC + ev_stay)
        K = EV.shape[1]
        best = np.argmax(EV + 1e-9 * (np.arange(K) == K - 1)[None, :], axis=1)
        ar = np.arange(n)
        price = C[ar, best]
        evbest = EV[ar, best]
        u_stand = np.where(have, np.maximum(s * (stand - val), 0.0), 0.0)
        accept = have & (u_stand >= evbest) & (u_stand > 0)
        return price, accept
