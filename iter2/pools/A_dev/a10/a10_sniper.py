"""a10_sniper: deadline sniper with reservation inference.

Buyer: probes with low offers that rise slowly, accepts a seller ask only when it
beats the discounted value of waiting, and uses its final offer (turn T-1) as an
ultimatum priced against an inferred seller cost.
Seller: holds a high (monopoly-style) ask, accepts a buyer bid only when it beats the
discounted value of the bid it expects at the deadline, and always accepts any IR final.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import (ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy)
from negotiation.strategy_utils import make_actions


class Sniper(Strategy):
    name = "a10_sniper"

    def __init__(self, gamma=1.0, rho=0.75, hold=0.55, tail=0.6, sigma=6.0, kappa=0.5,
                 bopen=0.0, bhold=0.6):
        self.gamma = float(gamma)    # trend extrapolation weight
        self.rho = float(rho)        # assumed share of true value the opponent's final offer reaches
        self.hold = float(hold)      # seller: hold level between reservation and max
        self.tail = float(tail)
        self.sigma = float(sigma)    # buyer: logistic spread of seller acceptance threshold
        self.kappa = float(kappa)
        self.bopen = float(bopen)
        self.bhold = float(bhold)

    # ------------------------------------------------------------------
    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        v = np.asarray(start.value, dtype=np.float64)
        self.res = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        self.pmin, self.pmax = cfg.price_min, cfg.price_max
        og = cfg.value_grid if self.seller else cfg.cost_grid
        self.og = np.sort(np.asarray(og, dtype=np.float64))

    # ------------------------------------------------------------------
    def _opp(self, obs):
        """Opponent offers so far: (last, prev, best, count)."""
        t = obs.t
        par = 1 if self.seller else 0
        seq = np.array(obs.offers[:, par:t:2], dtype=np.int64)
        m = seq.shape[1]
        n = self.n
        if m == 0:
            none = np.full(n, NO_PRICE, np.int64)
            return none, none, none, 0
        last = seq[:, -1]
        prev = seq[:, -2] if m >= 2 else last
        best = seq.max(axis=1) if self.seller else seq.min(axis=1)
        return last, prev, best, m

    def _cond_mean(self, bound, above):
        """Mean of grid values >= bound (above) or <= bound (not above); falls back to bound."""
        g = self.og
        out = np.empty(len(bound))
        b = np.asarray(bound, dtype=np.float64)
        if above:
            idx = np.searchsorted(g, b, side="left")
            cs = np.concatenate([np.cumsum(g[::-1])[::-1], [0.0]])
            cnt = len(g) - idx
            out = np.where(cnt > 0, cs[np.minimum(idx, len(g))] / np.maximum(cnt, 1), b)
        else:
            idx = np.searchsorted(g, b, side="right")
            cs = np.concatenate([[0.0], np.cumsum(g)])
            out = np.where(idx > 0, cs[idx] / np.maximum(idx, 1), b)
        return out

    # ------------------------------------------------------------------
    def act(self, obs):
        return self._seller(obs) if self.seller else self._buyer(obs)

    # ------------------------------------------------------------------
    def _seller(self, obs):
        cfg, n, t, T, q = self.config, self.n, obs.t, self.config.T, self.config.q
        res = self.res
        stand = obs.standing
        if obs.final_response:
            acc = (stand >= res) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        pmax = self.pmax
        last, prev, best, m = self._opp(obs)
        has = last != NO_PRICE
        S = (1.0 - q) ** (T - t) if t >= 1 else 1.0
        bl = np.where(has, last, 0).astype(np.float64)
        # projected buyer final offer
        rem = max((T - t) // 2, 0)
        trend = np.where(has, (last - prev) * rem * self.gamma, 0.0) if m >= 2 else np.zeros(n)
        bb = np.where(has, best, 0).astype(np.float64)
        prior = self.rho * self._cond_mean(np.maximum(bb, 0), True)
        F = np.minimum(np.maximum(bl + trend, prior), pmax)
        F = np.maximum(F, bl)
        r = res.astype(np.float64)
        acc = has & (last >= res) & ((bl - r) >= S * (F - r))
        # my offer: hold schedule from pmax down toward a hold level, then toward F near the end
        frac = t / (T - 1)
        h_lvl = r + self.hold * (pmax - r)
        hold_p = pmax - (pmax - h_lvl) * np.minimum(1.0, frac / 0.25)
        late = np.clip((frac - self.tail) / max(1e-9, 1.0 - self.tail), 0.0, 1.0)
        tgt = np.maximum(F + self.kappa * (pmax - F) * 0.0, r)
        p = hold_p * (1 - late) + np.maximum(tgt, r) * late if m >= 1 else hold_p
        p = np.ceil(np.clip(np.maximum(p, r), self.pmin, pmax)).astype(np.int64)
        p = np.maximum(p, np.where(has, last + 1, p)).clip(self.pmin, pmax)
        p = np.maximum(p, res)
        acc = acc | (has & (last >= p))
        return make_actions(p, accept=acc & ~self.hopeless, walk=self.hopeless)

    # ------------------------------------------------------------------
    def _buyer(self, obs):
        cfg, n, t, T, q = self.config, self.n, obs.t, self.config.T, self.config.q
        res = self.res
        r = res.astype(np.float64)
        pmin = self.pmin
        stand = obs.standing
        last, prev, best, m = self._opp(obs)
        has = last != NO_PRICE
        sl = np.where(has, last, self.pmax).astype(np.float64)
        frac = t / (T - 1)
        if t == T - 1:
            # ultimatum: choose p maximizing (v-p)*P(accept); compare with accepting the ask
            cands = np.arange(pmin, self.pmax + 1, dtype=np.float64)[None, :]
            # estimated seller cost: last ask minus part of the last concession
            conc = np.where(has & (m >= 2), np.maximum(prev - last, 0), 0).astype(np.float64)
            chat = sl - 0.55 * conc
            z = (cands - (chat[:, None] - 1.0)) / self.sigma
            pa = 1.0 / (1.0 + np.exp(-z))
            pa = np.where(cands >= sl[:, None], 1.0, pa)
            util = (r[:, None] - cands) * pa
            util = np.where(cands <= r[:, None], util, -1.0)
            bi = np.argmax(util, axis=1)
            p = cands[0, bi].astype(np.int64)
            ev = util[np.arange(n), bi]
            acc = has & (stand <= res) & ((r - sl) >= ev)
            p = np.minimum(p, res)
            return make_actions(p, accept=acc & ~self.hopeless, walk=self.hopeless)
        S = (1.0 - q) ** (T - t)
        # projected seller final ask (cost proxy)
        rem = max((T - t) // 2, 0)
        conc = np.where(has & (m >= 2), np.maximum(prev - last, 0), 0).astype(np.float64)
        sb = np.where(has, best, self.pmax).astype(np.float64)
        prior = self._cond_mean(np.minimum(sb, self.pmax), False) / max(self.rho, 1e-9) * 0 + \
            self._cond_mean(np.minimum(sb, self.pmax), False)
        F = np.maximum(np.minimum(sl - conc * rem * self.gamma, prior * 1.0 + 0.0), 0)
        F = np.minimum(F, sl)
        F = np.maximum(F, self.pmin)
        # value of waiting: surplus if I end up paying about F plus a margin
        wait = np.maximum(r - (F + 3.0), 0.0) * S
        acc = has & (stand <= res) & ((r - sl) >= wait) & (r - sl >= 0)
        # my offer: slowly rising from low
        lvl = self.bopen + (self.bhold) * np.clip(frac, 0, 1)
        p = np.floor(np.minimum(r * lvl, r)).astype(np.int64)
        p = np.clip(p, pmin, res)
        p = np.minimum(p, np.where(has, stand - 1, p)).clip(pmin, None)
        p = np.minimum(p, res)
        acc = acc | (has & (stand <= p))
        return make_actions(p, accept=acc & ~self.hopeless, walk=self.hopeless)
