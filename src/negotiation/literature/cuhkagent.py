"""CUHKAgent-style strategy (Hao & Leung, ANAC 2012), single-issue adaptation (F2 family ``cuhkagent``).

Ported unchanged from iteration 1's held-out pool (heldout/L_R/cuhkagent/, both files), with the two
instances as constructor parameters: instance 1 lam0 = 0.6, lam1 = 0.9, h = 0.7; instance 2 lam0 = 0.4,
lam1 = 0.8, h = 0.6. Exploits with a high threshold until an adaptive non-exploitation point, then
concedes toward the opponent's best offer. Stateless per turn, deterministic, no randomness.
E2 check: everything runs on the clock tau = t/(T - 1); no change was needed.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy
from negotiation.strategy_utils import offers_by, opponent_role, role_sign


class CUHKAgent(Strategy):
    name = "lit_cuhkagent"

    def __init__(self, lam0: float = 0.6, lam1: float = 0.9, h: float = 0.7):
        if not (0 < lam0 <= lam1 < 1 and 0 <= h <= 1):
            raise ValueError("need 0 < lam0 <= lam1 < 1 and 0 <= h <= 1")
        self.LAM0, self.LAM1, self.H = float(lam0), float(lam1), float(h)

    def _price(self, x, r, s, R, e):
        raw = r + s * x * R
        snap = np.round(raw)
        raw = np.where(np.abs(raw - snap) < 1e-9, snap, raw)
        p = np.ceil(raw) if s > 0 else np.floor(raw)
        lo = np.minimum(r, e)
        hi = np.maximum(r, e)
        return np.clip(p, lo, hi).astype(np.int64)

    def act(self, obs):
        cfg = self.config
        n = self.n
        s = role_sign(self.role)
        val = np.asarray(self.value, dtype=np.float64)
        r = (np.ceil(val) if s > 0 else np.floor(val)).astype(np.int64)
        e = cfg.price_max if s > 0 else cfg.price_min
        R = (s * (e - r)).astype(np.float64)
        t = obs.t
        tau = min(t / (cfg.T - 1), 1.0)

        def util(p):
            p = np.asarray(p, dtype=np.float64)
            sh = (-1,) + (1,) * (p.ndim - 1)
            rr, RR = r.reshape(sh), R.reshape(sh)
            gain = s * (p - rr)
            safe = np.where(RR > 0, RR, 1.0)
            return np.where(RR > 0, np.clip(gain / safe, 0.0, 1.0), (gain >= 0).astype(np.float64))

        opp = offers_by(opponent_role(self.role), obs.offers, t).astype(np.int64)
        m = opp.shape[1]
        if m > 0:
            uk = util(np.where(opp == NO_PRICE, r[:, None], opp))
            u_best = uk.max(axis=1)
            u1 = uk[:, 0]
        else:
            u_best = np.zeros(n)
            u1 = np.zeros(n)
        if m >= 2:
            denom = np.where(u1 < 1.0, 1.0 - u1, 1.0)
            rho = np.where(u1 < 1.0, (u_best - u1) / denom, 0.0)
            rho = np.clip(rho, 0.0, 1.0)
        else:
            rho = np.zeros(n)
        lam = self.LAM0 + (self.LAM1 - self.LAM0) * rho
        h = self.H
        pre = 1.0 - (1.0 - h) * (tau / lam) ** 3
        post = np.where(u_best < h,
                        h - (h - u_best) * (tau - lam) / (1.0 - lam),
                        h)
        l = np.where(tau <= lam, pre, post)
        l = np.clip(l, 0.0, 1.0)

        price = self._price(np.maximum(l, u_best), r, s, R, e)
        b = np.asarray(obs.standing, dtype=np.int64)
        has = b != NO_PRICE
        ir = has & (s * (b - r) >= 0)
        accept = ir & (util(b) >= l - 1e-12)

        kind = np.full(n, OFFER, dtype=np.int64)
        if obs.final_response:
            kind[:] = np.where(accept, ACCEPT, WALK)
        else:
            kind[accept] = ACCEPT
        kind[R < 0] = WALK
        price = np.clip(price, cfg.price_min, cfg.price_max)
        return Actions(kind, price)
