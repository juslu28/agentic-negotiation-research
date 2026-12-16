"""q05 curve reader. Buyer: silent lowball bids, then a last-turn ultimatum at the end point of the seller's
fitted concession curve (trusting the fit); affordable plateaus are accepted unless they leave little.
Seller: opens at the top, holds while the buyer concedes, falls back to the monopoly plateau when the buyer
is stuck, keeps its last ask above the buyer's predicted last bid and takes any final bid above cost."""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price

# Exponents e of the time-dependent concession curves  opening - A * clock**e  that the buyer tests.
E_GRID = (0.1, 0.2, 0.3, 0.5, 0.7, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0)


class CurveReader(Strategy):
    """State: (role, turn, own value, opponent offer path summarised as: stuck or conceding, plateau,
    fitted concession curve and its end point). All constants were tuned by simulation."""

    name = "q05_curve_reader"

    def __init__(self, alpha=0.5, mid=0.5, phi=1.0, hold=2, kappa_s=1.3, omega=0.5, omega_p=0.4, rho_fit=0.9, delta=0, kappa_b=1.0, beta=0.0, margin=0.0, e_cap=8.0, rlo=0.5, rhi=1.5):
        self.alpha = float(alpha)        # seller: fallback ask = cost + alpha * (price_max - cost)
        self.mid = float(mid)            # seller: never ask below this fraction of the price range
        self.phi = float(phi)            # seller: share of the way to the fallback ask per concession
        self.hold = int(hold)            # seller: number of opening asks before any concession
        self.kappa_s = float(kappa_s)    # seller: inflation of the predicted last bid
        self.omega = float(omega)        # buyer: trust in a lowball against an irregular conceder
        self.omega_p = float(omega_p)    # buyer: trust in a lowball against an affordable plateau
        self.rho_fit = float(rho_fit)    # buyer: trust in the end point of a fitted concession curve
        self.delta = int(delta)          # buyer: points added to the fitted end point
        self.kappa_b = float(kappa_b)    # buyer: how far below the last ask the cost may lie (in last steps)
        self.beta = float(beta)          # buyer: early bids = beta * own value
        self.margin = float(margin)      # buyer: surplus the seller is assumed to insist on
        self.e_cap = float(e_cap)
        self.rlo = float(rlo)            # rounding slack of the fitted curve (below / above)
        self.rhi = float(rhi)

    # ------------------------------------------------------------------
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.pmin = int(cfg.price_min)
        self.pmax = int(cfg.price_max)
        self.T = int(cfg.T)
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > self.pmax) if self.seller else (self.res < self.pmin)
        self.base = np.full(self.n, self.pmax, np.int64)

    def act(self, obs):
        if obs.final_response:
            # No later move exists: every price that covers the cost beats no deal.
            acc = (obs.standing >= self.res) & ~self.hopeless
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if self.seller:
            return self._seller(obs)
        return self._buyer(obs)

    # ------------------------------------------------------------------
    # Seller: open at the top, hold while the buyer is conceding, fall back to a plateau only when
    # the buyer is stuck, never undercut the buyer's best bid, and on the last ask stay above the
    # bid the buyer is predicted to make on its own last turn.
    # ------------------------------------------------------------------
    def _seller(self, obs):
        t, T, n = obs.t, self.T, self.n
        res, pmin, pmax = self.res, self.pmin, self.pmax
        span = np.maximum(pmax - res, 0)
        goal = np.maximum(res + np.ceil(self.alpha * span), np.ceil(pmin + self.mid * (pmax - pmin)))
        goal = np.clip(goal, res, np.maximum(pmax, res)).astype(np.int64)
        k = t // 2
        if k == 0:
            x = np.clip(np.maximum(res, pmax), pmin, pmax).astype(np.int64)
            self.base = x
            return make_actions(x, walk=self.hopeless)
        bids = obs.offers[:, 1:t:2].astype(np.int64)
        own = obs.own_last.astype(np.int64)
        standing = obs.standing.astype(np.int64)
        best = bids.max(axis=1)
        if k >= 2:
            conceded = bids[:, -1] > bids[:, -2]
        else:
            conceded = np.zeros(n, bool)
        base = np.minimum(own, self.base)
        if k < self.hold:
            plan = base
        else:
            step = np.ceil(self.phi * np.maximum(base - goal, 0)).astype(np.int64)
            plan = np.where(conceded, base, np.maximum(base - step, goal))
        self.base = plan
        x = plan
        if t == T - 2 and k >= 2:
            pred = self._predict_bid(bids, t)
            last = bids[:, -1]
            x = np.maximum(x, np.ceil(last + self.kappa_s * (pred - last)).astype(np.int64) + 1)
        acc = (standing >= plan) & (standing >= res) & ~conceded & (k >= 2)
        x = np.maximum(x, best + 1)
        x = np.clip(np.maximum(x, res), pmin, pmax)
        acc = acc | ((standing >= x) & (standing >= res))
        return make_actions(x, accept=acc, walk=self.hopeless)

    def _predict_bid(self, bids, t):
        """Power-law extrapolation of the buyer's bids to its last offer turn (clock 1)."""
        T, pmin = self.T, self.pmin
        y1 = (bids[:, -1] - pmin).astype(np.float64)
        y0 = (bids[:, -2] - pmin).astype(np.float64)
        tau1 = (t - 1) / (T - 1)
        tau0 = (t - 3) / (T - 1)
        rising = y1 > y0
        ratio = np.where(rising, (y1 + 0.5) / np.maximum(y0 + 0.5, 0.5), 1.0)
        e = np.clip(np.log(ratio) / np.log(tau1 / tau0), 0.0, self.e_cap)
        pred = pmin + (y1 + 1.0) / tau1 ** e
        pred = np.where(rising, pred, bids[:, -1])
        return np.minimum(pred, self.pmax)

    # ------------------------------------------------------------------
    # Buyer: keep the bids low and still (so every move of the seller is its own), then use the last
    # word: accept the standing ask or name one take-it-or-leave-it price, whichever is worth more
    # under the belief about the seller's cost that its ask path supports.
    # ------------------------------------------------------------------
    def _buyer(self, obs):
        t, T, n = obs.t, self.T, self.n
        res, pmin = self.res, self.pmin
        standing = obs.standing.astype(np.int64)
        if t < T - 1:
            b = pmin + np.floor(self.beta * np.maximum(res - pmin, 0)).astype(np.int64)
            b = np.minimum(b, res)
            acc = (standing <= b) & (standing <= res)
            return make_actions(b, accept=acc, walk=self.hopeless)
        asks = obs.offers[:, 0:t:2].astype(np.int64)
        k = asks.shape[1]
        v = self.value
        x_min = asks.min(axis=1)
        if k >= 2:
            d1 = asks[:, -2] - asks[:, -1]
        else:
            d1 = np.zeros(n, np.int64)
        can = standing <= res
        # ---- no curve: cost uniform between lo and up -----------------------------
        lo = standing - self.kappa_b * np.maximum(d1, 0)
        lo = np.where(standing > x_min, x_min, lo)          # a retracted ask was once acceptable
        cant = x_min > res
        up = np.where(cant, res, x_min).astype(np.float64)
        lo = np.where(cant & (lo >= res - 1), pmin, lo)     # nothing affordable in sight: the prior
        lo = np.clip(lo, pmin, up)
        p = np.ceil((v + lo + self.margin) / 2.0)
        p = np.clip(p, np.ceil(lo), up)
        width = up - lo
        pi = np.where(width > 0, np.clip((p - self.margin - lo) / np.maximum(width, 1e-9), 0.0, 1.0), 1.0)
        ult_val = self.omega * pi * (v - p)
        # ---- an affordable plateau may be a bluff: weigh the prior-optimal lowball ------
        if self.omega_p > 0 and k >= 2:
            flat = (d1 == 0) & ~cant
            pc = np.clip(np.ceil((v + pmin + self.margin) / 2.0), pmin, up)
            pic = np.clip((pc - self.margin - pmin) / np.maximum(up - pmin, 1e-9), 0.0, 1.0)
            p = np.where(flat, pc, p)
            ult_val = np.where(flat, self.omega_p * pic * (v - pc), ult_val)
        # ---- a time-dependent concession curve: bid its end point -------------------
        if k >= 3:
            ok, r_up = self._fit_asks(asks)
            ok = ok & (d1 > 0)
            pf = np.minimum(np.minimum(r_up + self.delta, standing), res)
            p = np.where(ok, pf, p)
            ult_val = np.where(ok, self.rho_fit * (v - pf), ult_val)
        acc_val = np.where(can, v - standing, -1.0)
        p = np.clip(p, pmin, res).astype(np.int64)
        acc = can & ((acc_val >= ult_val) | (p >= standing))
        return make_actions(p, accept=acc, walk=self.hopeless)

    def _fit_asks(self, asks):
        """Is the ask path a curve  opening - A * clock**e  (clock = t / (T - 1)), up to rounding?
        Returns (consistent, highest end point at clock 1 that is consistent with the path)."""
        T = self.T
        n, k = asks.shape
        x0 = asks[:, 0].astype(np.float64)
        y = x0[:, None] - asks[:, 1:].astype(np.float64)
        mono = (y >= 0).all(axis=1) & (y[:, -1] > 0)
        tau = (2.0 * np.arange(1, k)) / (T - 1)
        ok_any = np.zeros(n, bool)
        r_best = np.full(n, -np.inf)
        for e in E_GRID:
            f = tau ** e
            a_lo = ((y - self.rlo) / f).max(axis=1)
            a_hi = ((y + self.rhi) / f).min(axis=1)
            ok = mono & (a_lo < a_hi)
            r = np.floor(x0 - a_lo)
            r_best = np.where(ok, np.maximum(r_best, r), r_best)
            ok_any |= ok
        r_best = np.where(ok_any, r_best, 0.0)
        return ok_any, r_best
