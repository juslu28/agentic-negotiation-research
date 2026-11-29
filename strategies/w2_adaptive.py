"""w2 adaptive opponent-modeling delegate (v1, generation 0).

Plays both roles. Uses only the public config, its own role and value, and the
offers made so far in the current game.

Idea: hold at the own extreme price and let the opponent reveal itself. Its
offer path is modeled online:

* shape fit: offers o(x) = A + (L - A) * x**beta on the clock x = t / (T - 1),
  least squares in (A, L) for each beta of a grid (a time-dependent tactic is
  an exact member: L is its concession target, i.e. its limit);
* relative concessions kappa_j = (move toward me) / (gap to my standing offer);
* classes: "split" (every move is the exact midpoint of its last offer and
  mine), "fast" (one of its first two moves concedes >= kappa_fast of the gap:
  human-like fraction-of-gap conceders, which walk away with a hazard that
  grows with their own offer count), otherwise "schedule".

Each own turn it accepts the standing offer iff its surplus beats the forecast
continuation value (breakdown-discounted; walk hazard for the fast class).
Deadline: as buyer, a take-it-or-leave-it offer at T-1 at the fitted limit
plus a margin (or, if that is not individually rational, the prior-optimal
price); as seller, at T-2 ask the predicted last bid; at T accept any IR offer.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price

BETAS = (1.0, 0.15, 0.2, 0.25, 0.33, 0.5, 0.7, 1.4, 2.0, 3.0, 5.0, 7.0)


class W2Adaptive(Strategy):
    name = "w2_adaptive"

    def __init__(self, kappa_fast: float = 0.15, h1: float = 0.03, h2: float = 0.14, h3: float = 0.28,
                 margin: float = 1.0, margin_rms: float = 1.5, first_frac: float = 0.95):
        self.kappa_fast = float(kappa_fast)
        self.h1, self.h2, self.h3 = float(h1), float(h2), float(h3)
        self.margin = float(margin)
        self.margin_rms = float(margin_rms)
        self.first_frac = float(first_frac)

    # ------------------------------------------------------------------ setup
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1.0 if self.seller else -1.0
        self.lo, self.hi = int(cfg.price_min), int(cfg.price_max)
        self.ext = self.hi if self.seller else self.lo
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > self.hi) if self.seller else (self.res < self.lo)
        self.T = int(cfg.T)
        self.q = float(cfg.q)
        self.pt = (self.hi - self.lo) / 100.0
        self.opp_par = 1 if self.seller else 0
        self.my_par = 0 if self.seller else 1
        self.betas = np.asarray(BETAS, dtype=np.float64)

    def gain(self, p):
        return self.s * (np.asarray(p, dtype=np.float64) - self.value)

    def clip(self, p):
        return np.clip(p, self.lo, self.hi)

    # ---------------------------------------------------------------- helpers
    def fit(self, opp, taus):
        """Least-squares fit of o = A + (L - A) x**beta for each beta; returns the best
        (A, L, beta, rms) per match. ``opp`` [n, m] float, ``taus`` [m] turns."""
        n, m = opp.shape
        x = taus / float(self.T - 1)
        if m == 2:
            # Two points: linear in the clock through both (beta = 1).
            g = x
            dg = g[1] - g[0]
            slope = (opp[:, 1] - opp[:, 0]) / dg
            A = opp[:, 0] - slope * g[0]
            L = A + slope
            return A, L, np.ones(n), np.zeros(n)
        G = x[None, :] ** self.betas[:, None]            # [B, m]
        U = 1.0 - G
        a11 = (U * U).sum(1)
        a12 = (U * G).sum(1)
        a22 = (G * G).sum(1)
        det = a11 * a22 - a12 * a12                      # [B]
        r1 = opp @ U.T                                   # [n, B]
        r2 = opp @ G.T
        ok = np.abs(det) > 1e-12
        sdet = np.where(ok, det, 1.0)
        A = (a22[None, :] * r1 - a12[None, :] * r2) / sdet[None, :]
        L = (a11[None, :] * r2 - a12[None, :] * r1) / sdet[None, :]
        pred = A[:, :, None] * U[None, :, :] + L[:, :, None] * G[None, :, :]   # [n, B, m]
        rss = ((opp[:, None, :] - pred) ** 2).sum(-1)
        rss = np.where(ok[None, :], rss, np.inf)
        b = np.argmin(rss, axis=1)
        idx = np.arange(n)
        return A[idx, b], L[idx, b], self.betas[b], np.sqrt(rss[idx, b] / m)

    def predict(self, A, L, beta, tau):
        x = tau / float(self.T - 1)
        g = x ** beta
        return A + (L - A) * g

    def hazard(self, m):
        return self.h1 if m <= 1 else (self.h2 if m == 2 else self.h3)

    # ------------------------------------------------------------------- act
    def act(self, obs):
        n, t, T, q, s = self.n, obs.t, self.T, self.q, self.s
        stand = np.asarray(obs.standing, dtype=np.int64)
        has = stand != NO_PRICE
        ir = has & (s * (stand - self.res) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(n, np.int64), accept=ir, walk=~ir)

        offer = np.full(n, self.ext, dtype=np.int64)
        accept = np.zeros(n, bool)
        if t == 0:
            return make_actions(offer, walk=self.hopeless)

        g_now = np.where(has, self.gain(np.where(has, stand, 0)), -np.inf)
        opp = np.asarray(obs.offers[:, self.opp_par:t:2], dtype=np.float64)     # [n, m]
        mine = np.asarray(obs.offers[:, self.my_par:t:2], dtype=np.float64)     # my earlier offers
        m = opp.shape[1]
        taus = np.arange(self.opp_par, t, 2, dtype=np.float64)
        best_opp = opp.max(axis=1) if self.seller else opp.min(axis=1)

        if m == 1:
            top = self.s * (self.ext - self.value)
            accept = ir & (g_now >= self.first_frac * top)
            v_cont = np.full(n, np.inf)
            A = L = beta = rms = None
        else:
            # --- relative concessions of the opponent's moves -------------------------
            kap = []
            split_ok = np.ones(n, bool)
            any_exact = np.zeros(n, bool)
            at_floor = np.zeros(n, bool)
            for j in range(1, m):
                my_then = mine[:, j] if self.seller else mine[:, j - 1]
                gap = s * (my_then - opp[:, j - 1])
                d = s * (opp[:, j] - opp[:, j - 1])
                kap.append(d / np.maximum(gap, 1.0))
                mid = (opp[:, j - 1] + my_then) / 2.0
                mid = np.floor(mid) if self.seller else np.ceil(mid)    # opponent rounds in its favour
                exact = (opp[:, j] == mid) & (d > 0)
                clamp = (d > 0) & (s * (opp[:, j] - mid) < 0)            # stopped short: its floor
                stall = d == 0
                split_ok &= exact | ((clamp | stall) & any_exact)
                at_floor = np.where(exact, False, at_floor | clamp | stall)
                any_exact |= exact
            kap = np.stack(kap, axis=1)                                  # [n, m-1]
            first2 = kap[:, :2].max(axis=1)
            moved_split = split_ok & any_exact
            fast = (first2 >= self.kappa_fast) & ~moved_split
            last_k = kap[:, -1]
            mean_k = kap.mean(axis=1)
            stalled = (s * (opp[:, -1] - opp[:, -2]) <= 0) | (moved_split & at_floor)

            # --- geometric (fast / split) forecast: one step ahead -------------------------
            gap_next = s * (self.ext - opp[:, -1])                      # I keep holding at my extreme
            k_hat = np.where(moved_split, 0.5, np.clip(np.minimum(mean_k, last_k), 0.0, 1.0))
            k_hat = np.where(stalled, 0.0, k_hat)
            o_next = opp[:, -1] + s * k_hat * np.maximum(gap_next, 0.0)
            h = np.where(moved_split, 0.0, self.hazard(m))
            v_geo = (1.0 - h) * (1.0 - q) ** 2 * self.gain(o_next)

            # --- schedule forecast from the shape fit --------------------------------------
            A, L, beta, rms = self.fit(opp, taus)
            # the opponent's limit lies beyond its best offer so far, inside the price range
            if self.seller:
                L = np.clip(L, best_opp, self.hi)
            else:
                L = np.clip(L, self.lo, best_opp)
            v_fit = np.full(n, -np.inf)
            for tau in range(t + 1, T, 2):                               # opponent's future offer turns
                o_tau = self.clip(self.predict(A, L, beta, float(tau)))
                v_fit = np.maximum(v_fit, self.gain(o_tau) * (1.0 - q) ** (tau + 1 - t))
            if not self.seller:
                p_t = self.tioli_price(L, rms, best_opp)
                ok_t = s * (p_t - self.res) >= 0
                v_fit = np.maximum(v_fit, np.where(ok_t, self.gain(p_t) * (1.0 - q) ** (T - t), -np.inf))
            v_cont = np.where(fast | moved_split, v_geo, v_fit)
            accept = ir & (g_now >= v_cont)

        # --- deadline offers -------------------------------------------------------------
        if not self.seller and t == T - 1:
            if m >= 2:
                p_t = self.tioli_price(L, rms, best_opp)
            else:
                p_t = self.prior_tioli(best_opp)
            ok_t = s * (p_t - self.res) >= 0
            p_t = np.where(ok_t, p_t, self.prior_tioli(best_opp))
            ok_t = s * (p_t - self.res) >= 0
            offer = np.where(ok_t, p_t, self.ext).astype(np.int64)
            # accept the standing ask if it beats the TIOLI (which is decided one turn later)
            accept = accept | (ir & (g_now >= (1.0 - q) * np.where(ok_t, self.gain(p_t), 0.0)))
        elif self.seller and t == T - 2 and m >= 2:
            pred = self.predict(A, L, beta, float(T - 1))
            ask = np.ceil(np.maximum(pred, best_opp) + 0.5 * self.margin * self.pt)
            ask = np.maximum(ask, self.res)
            offer = self.clip(ask).astype(np.int64)
        offer = self.clip(offer).astype(np.int64)
        accept &= ~self.hopeless
        return make_actions(offer, accept=accept, walk=self.hopeless)

    # --------------------------------------------------------------- deadline
    def tioli_price(self, L, rms, best_opp):
        """Buyer's last offer: the fitted limit plus a safety margin, never above the best ask."""
        p = np.ceil(L + self.margin * self.pt + self.margin_rms * rms)
        p = np.minimum(p, best_opp - 1)
        return self.clip(p).astype(np.int64)

    def prior_tioli(self, best_opp):
        """argmax (v - p) P(r_s <= p) with r_s uniform on [lo, best ask]: p = (v + lo) / 2."""
        p = np.floor((self.value + self.lo) / 2.0)
        p = np.minimum(p, best_opp - 1)
        return self.clip(p).astype(np.int64)
