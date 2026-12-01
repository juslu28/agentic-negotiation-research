"""IAMhaggler2011, instance 2 (Cross-style constant concession rate: sf=0, sn=0.10, linear-trend forecast).

Williams, Robu, Gerding & Jennings (2011), IJCAI-11, "Using Gaussian processes to
optimise concession in complex negotiations against unknown opponents", adapted
to the single-issue price game as specified in spec.md (written from the
published description; no third-party code used).

A least-squares line plus a GP correction forecasts the opponent's future offers
(in own-utility terms).  The delegate picks the (future opponent turn, utility
level) maximising expected discounted utility and concedes toward that level
by 1/n_rem of the gap per own turn, never raising its aspiration.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, WALK, Actions, Strategy


class IAMhaggler2011Cross(Strategy):
    name = "iamhaggler2011_cross"
    ELL = 0.25  # unused: sf = 0
    SF = 0.0
    SN = 0.10

    # ------------------------------------------------------------------ setup
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = -1.0 if self.role == BUYER else 1.0
        v = np.asarray(self.value, dtype=np.float64)
        self.r = (np.floor(v) if self.role == BUYER else np.ceil(v)).astype(np.int64)
        self.e = cfg.price_min if self.role == BUYER else cfg.price_max
        self.room = self.s * (self.e - self.r)            # R, integer valued
        self.hopeless = self.room < 0

    # ---------------------------------------------------------------- helpers
    def _util(self, p):
        """C2 utility of price(s) p; p broadcast against [n] arrays on axis 0."""
        p = np.asarray(p, dtype=np.float64)
        r = self.r.astype(np.float64)
        room = self.room.astype(np.float64)
        if p.ndim == 2:
            r, room = r[:, None], room[:, None]
        gain = self.s * (p - r)
        pos = room > 0
        u = np.clip(gain / np.where(pos, room, 1.0), 0.0, 1.0)
        return np.where(pos, u, (gain >= 0).astype(np.float64))

    def _price(self, x):
        """C3 price of utility level x, rounded toward own side, clipped to own IR range."""
        raw = self.r + self.s * np.asarray(x, dtype=np.float64) * self.room
        near = np.rint(raw)
        raw = np.where(np.abs(raw - near) < 1e-9, near, raw)
        p = np.floor(raw) if self.role == BUYER else np.ceil(raw)
        lo = np.minimum(self.r, self.e)
        hi = np.maximum(self.r, self.e)
        return np.clip(p, lo, hi).astype(np.int64)

    @staticmethod
    def _tail(z):
        """1 - Phi(z) via Abramowitz-Stegun 7.1.26 (abs error < 1.5e-7), vectorised."""
        a = np.abs(z)
        t = 1.0 / (1.0 + 0.23164190 * a)          # 0.3275911 / sqrt(2)
        poly = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
        w = 0.5 * poly * np.exp(-0.5 * a * a)
        return np.where(z < 0, 1.0 - w, w)

    def _plan(self, t, U, idx):
        """Target utility for matches idx given opponent utilities U [k, m] (m >= 2)."""
        cfg = self.config
        T = cfg.T
        m = U.shape[1]
        opp_par = 1 - (t % 2)
        # opponent offers so far at turns opp_par, opp_par+2, ... < t
        xs = (opp_par + 2 * np.arange(m)) / (T - 1)
        tj = np.arange(t + 1, T, 1)
        tj = tj[tj % 2 == opp_par]                       # opponent turns t < t_j <= T - 1
        xj = tj / (T - 1)
        ell2 = self.ELL ** 2
        sf2, sn2 = self.SF ** 2, self.SN ** 2
        # least-squares line
        xbar = xs.mean()
        ubar = U.mean(axis=1)
        sxx = float(((xs - xbar) ** 2).sum())
        slope = ((xs - xbar)[None, :] * (U - ubar[:, None])).sum(axis=1) / sxx
        fit = ubar[:, None] + slope[:, None] * (xs - xbar)[None, :]
        resid = U - fit
        # GP on residuals
        K = sf2 * np.exp(-(xs[:, None] - xs[None, :]) ** 2 / (2 * ell2)) + sn2 * np.eye(m)
        kx = sf2 * np.exp(-(xj[:, None] - xs[None, :]) ** 2 / (2 * ell2))       # [J, m]
        Kinv_kxT = np.linalg.solve(K, kx.T)                                      # [m, J]
        mean = (ubar[:, None] + slope[:, None] * (xj - xbar)[None, :]) + resid @ Kinv_kxT   # [k, J]
        var = sf2 - (kx * Kinv_kxT.T).sum(axis=1) + sn2
        sd = np.sqrt(np.maximum(var, 1e-12))                                     # [J]
        disc = (1.0 - cfg.q) ** (tj - t)                                         # [J]
        # EU(nu, j) = nu * (1 - Phi((nu - mean_j)/sd_j)) * disc_j is unimodal in nu (a product of
        # log-concave factors), so the argmax over the grid nu = 0, 0.01, ..., 1 is found exactly by
        # a three-level search (step 10, then 3, then 1) instead of scanning all 101 levels.
        k, J = mean.shape
        inv_sd = (1.0 / sd)[None, :, None].astype(np.float32)
        mean32 = mean[:, :, None].astype(np.float32)

        def best(cand):                                   # cand [k, J, P] ascending integer levels
            nu = (cand / 100.0).astype(np.float32)
            z = (nu - mean32) * inv_sd
            val = nu * self._tail(z)
            rev = val[:, :, ::-1]
            pick = val.shape[2] - 1 - rev.argmax(axis=2)  # last maximiser = highest nu on ties
            return np.take_along_axis(cand, pick[:, :, None], axis=2)[:, :, 0]

        c = best(np.broadcast_to(np.arange(0, 101, 10, dtype=np.float64), (k, J, 11)))
        c = best(np.clip(c[:, :, None] + np.arange(-9, 10, 3), 0, 100))
        c = best(np.clip(c[:, :, None] + np.arange(-2, 3), 0, 100))
        nu_j = c / 100.0                                                         # [k, J]
        z = (nu_j - mean) / sd[None, :]
        eu = nu_j * self._tail(z) * disc[None, :]         # [k, J]
        jstar = eu.argmax(axis=1)                                                # earliest j on ties
        nu_star = nu_j[np.arange(k), jstar]
        t_star = tj[jstar]
        n_rem = (t_star - t + 1) // 2                                            # own turns t <= s < t_star
        n_rem = np.maximum(n_rem, 1)
        return nu_star, n_rem

    # -------------------------------------------------------------------- act
    def act(self, obs) -> Actions:
        cfg = self.config
        n, t, T = self.n, obs.t, cfg.T
        kind = np.full(n, OFFER, dtype=np.int64)
        price = np.full(n, cfg.price_min, dtype=np.int64)
        standing = np.asarray(obs.standing)
        has = standing != NO_PRICE
        ub = np.where(has, self._util(np.where(has, standing, 0)), 0.0)
        ir_b = has & (self.s * (standing - self.r) >= 0)

        if obs.final_response:                           # C9
            acc = ir_b & ~self.hopeless
            kind[:] = np.where(acc, ACCEPT, WALK)
            return Actions(kind, price)

        own_last = np.asarray(obs.own_last)
        y_prev = np.where(own_last != NO_PRICE, self._util(np.where(own_last != NO_PRICE, own_last, 0)), 1.0)
        target = y_prev.copy()

        opp_par = 1 - (t % 2)
        m = len(range(opp_par, t, 2))
        if m >= 2 and t + 1 <= T - 1:
            tj_exists = any(j % 2 == opp_par for j in range(t + 1, T))
            if tj_exists:
                idx = np.flatnonzero(obs.active & ~self.hopeless)
                if idx.size:
                    U = self._util_rows(obs.offers[idx, opp_par:t:2], idx)
                    nu_star, n_rem = self._plan(t, U, idx)
                    yp = y_prev[idx]
                    target[idx] = np.minimum(yp, yp + (nu_star - yp) / n_rem)
        target = np.clip(target, 0.0, 1.0)

        price = self._price(target)
        acc = has & ir_b & (ub >= target - 1e-9) & (t >= 1)
        kind = np.where(acc, ACCEPT, OFFER)
        kind = np.where(self.hopeless, WALK, kind)
        price = np.clip(price, cfg.price_min, cfg.price_max)
        return Actions(kind.astype(np.int64), price.astype(np.int64))

    def _util_rows(self, P, idx):
        r = self.r[idx].astype(np.float64)[:, None]
        room = self.room[idx].astype(np.float64)[:, None]
        gain = self.s * (P.astype(np.float64) - r)
        pos = room > 0
        u = np.clip(gain / np.where(pos, room, 1.0), 0.0, 1.0)
        return np.where(pos, u, (gain >= 0).astype(np.float64))
