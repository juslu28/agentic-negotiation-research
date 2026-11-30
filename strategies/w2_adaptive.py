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

    def __init__(self, kappa_fast: float = 0.15, h1: float = 0.03, h2: float = 0.45, h3: float = 0.28,
                 margin: float = 1.0, margin_rms: float = 3.0, first_frac: float = 0.67,
                 probe: bool = True, probe_rms: float = 1.0, recip_kmax: float = 0.12, recip_tol: float = 2.0,
                 probe_max: int = 2, probe_shade: float = 2.0, rho_cap: float = 0.0, ppo: bool = True,
                 erratic: bool = False, recip_ratio: float = 0.25,
                 probe_rel: float = 0.07, probe_m: int = 3, kappa_fast2: float = 0.15, h2b=None,
                 pump_on: bool = True, pump_delta: float = 0.1, counter_frac: float = 0.0,
                 recip_frac_rel: float = 0.5, probe2: bool = True, probe2_shade: float = 0.0,
                 probe2_seller_only: bool = False, pump_any: bool = True, pump_trust: bool = False,
                 pump_min_step: float = 3.0, ask2_delta: float = 30.0, ask2_min: float = 15.0):
        self.kappa_fast = float(kappa_fast)
        self.h1, self.h2, self.h3 = float(h1), float(h2), float(h3)
        self.margin = float(margin)
        self.margin_rms = float(margin_rms)
        self.first_frac = float(first_frac)
        self.probe = bool(probe)
        self.probe_rms = float(probe_rms)
        self.recip_kmax = float(recip_kmax)
        self.recip_tol = float(recip_tol)
        self.probe_max = int(probe_max)
        self.probe_shade = float(probe_shade)
        self.rho_cap = float(rho_cap)
        self.ppo = bool(ppo)
        self.erratic = bool(erratic)
        self.recip_ratio = float(recip_ratio)
        self.probe_rel = float(probe_rel)
        self.probe_m = int(probe_m)
        self.kappa_fast2 = float(kappa_fast2)
        self.h2b = None if h2b is None else float(h2b)
        self.pump_on = bool(pump_on)
        self.pump_delta = float(pump_delta)
        self.counter_frac = float(counter_frac)
        self.recip_frac_rel = float(recip_frac_rel)
        self.probe2 = bool(probe2)
        self.probe2_shade = float(probe2_shade)
        self.probe2_seller_only = bool(probe2_seller_only)
        self.pump_any = bool(pump_any)
        self.pump_trust = bool(pump_trust)
        self.pump_min_step = float(pump_min_step)
        self.ask2_delta = float(ask2_delta)
        self.ask2_min = float(ask2_min)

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
        self.rstage = np.zeros(self.n, np.int64)      # reciprocity: 0 none, 1 probing, 2 on, 3 hold, -1 off
        self.nprobe = np.zeros(self.n, np.int64)      # probes at the fitted limit made so far
        self.probe_px = np.full(self.n, self.ext, np.int64)
        self.probe_t = np.full(self.n, 10 ** 6, np.int64)
        self.L_probe = np.zeros(self.n)
        self.A_probe = np.zeros(self.n)
        self.beta_probe = np.ones(self.n)
        self.rms_probe = np.zeros(self.n)
        self.retracted = np.zeros(self.n, bool)
        self.pstage = np.zeros(self.n, np.int64)      # posted-price-opener mode: 0 off, 1 on
        self.err = np.zeros(self.n, bool)             # erratic (randomized) opponent detected
        self.pump = np.zeros(self.n, bool)            # WSLS concession pump on
        self.pump_px = np.full(self.n, float(self.ext))
        self.pump_r = np.full(self.n, float(self.ext))
        self.pump_k = np.zeros(self.n)
        self.countered = np.zeros(self.n, np.int64)   # one counter-offer made to a human-like opponent
        self.rrel = np.zeros(self.n, bool)            # reciprocator mirrors only part of my concession
        self.counter_ref = np.zeros(self.n)
        self.counter_px = np.full(self.n, float(self.ext))
        self.ptarget = np.full(self.n, self.ext, dtype=np.float64)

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
        # X'y by elementwise accumulation (a matmul would start BLAS threads: process time)
        r1 = np.zeros((n, G.shape[0]))
        r2 = np.zeros((n, G.shape[0]))
        for j in range(m):
            oj = opp[:, j:j + 1]
            r1 += oj * U[None, :, j]
            r2 += oj * G[None, :, j]
        ok = np.abs(det) > 1e-12
        sdet = np.where(ok, det, 1.0)
        A = (a22[None, :] * r1 - a12[None, :] * r2) / sdet[None, :]
        L = (a11[None, :] * r2 - a12[None, :] * r1) / sdet[None, :]
        # least-squares residual in closed form: y'y - theta' X'y  (O(n B), no [n, B, m] arrays)
        yy = (opp * opp).sum(axis=1)
        rss = np.maximum(yy[:, None] - (A * r1 + L * r2), 0.0)
        rss = np.where(ok[None, :], rss, np.inf)
        b = np.argmin(rss, axis=1)
        idx = np.arange(n)
        return A[idx, b], L[idx, b], self.betas[b], np.sqrt(rss[idx, b] / m)

    def predict(self, A, L, beta, tau):
        x = tau / float(self.T - 1)
        g = x ** beta
        return A + (L - A) * g

    def hazard(self, m):
        h2 = self.h2 if self.seller else (self.h2 if self.h2b is None else self.h2b)
        return self.h1 if m <= 1 else (h2 if m == 2 else self.h3)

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
            if self.seller and self.ask2_delta > 0:
                # a substantial first bid (human-like buyers bid a fraction of their value):
                # ask a price within reach instead of repeating the extreme
                sub = has & (stand >= self.ask2_min * self.pt)
                a2 = np.minimum(self.hi, stand + self.ask2_delta * self.pt)
                a2 = np.maximum(a2, self.res)
                offer = np.where(sub & ~accept, a2, offer).astype(np.int64)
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
            # human-like conceders make their big move at once; a big SECOND move after a
            # standstill (a probe phase, e.g. Gahboninho) needs more evidence
            k2 = kap[:, 1] if kap.shape[1] >= 2 else np.zeros(n)
            first2 = np.maximum(kap[:, 0], np.where(k2 >= self.kappa_fast2, k2, 0.0))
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
            if self.seller and self.rho_cap > 0:
                # human-like buyers open at a fraction of their limit: cap the forecast there
                o_next = np.minimum(o_next, np.maximum(opp[:, 0] / self.rho_cap, opp[:, -1]))
            h = np.where(moved_split, 0.0, self.hazard(m))
            v_geo = (1.0 - h) * (1.0 - q) ** 2 * self.gain(o_next)

            # --- schedule forecast from the shape fit --------------------------------------
            A, L, beta, rms = self.fit(opp, taus)
            # an opponent that retracts after my probe reacts to concessions (aspiration-like):
            # its later path is distorted, so keep forecasting with the fit made before the probe
            d_now = s * (opp[:, -1] - opp[:, -2])
            self.retracted |= (self.nprobe > 0) & (self.probe_t < t - 1) & (d_now < 0)
            pre = self.retracted
            A = np.where(pre, self.A_probe, A)
            L = np.where(pre, self.L_probe, L)
            beta = np.where(pre, self.beta_probe, beta)
            rms = np.where(pre, self.rms_probe, rms)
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

            # --- human-like opponents: counter just inside their offer instead of accepting ---
            # (their acceptance probability is high when the gap is small relative to the
            # opening; if they counter instead, their next offer is at least as good)
            if self.counter_frac > 0:
                post = (self.countered == 1)
                acc_post = post & ir & (s * (stand - self.counter_ref) >= 0)
                p_c = stand + s * self.counter_frac * (self.hi - self.lo)
                p_c = np.maximum(p_c, self.res) if self.seller else np.minimum(p_c, self.res)
                use_c = fast & accept & (self.countered == 0) & has & (s * (p_c - stand) > 0) & (t < T - 2)
                accept = (accept & ~use_c) | acc_post
                self.counter_ref = np.where(use_c, stand, self.counter_ref)
                self.counter_px = np.where(use_c, np.round(p_c), self.counter_px)
                self.countered = np.where(use_c, 1, self.countered)
                offer = np.where(use_c | (post & ~acc_post), self.counter_px, offer).astype(np.int64)

            # --- probe ask/bid at the fitted limit against linear-path opponents ------------
            # (an acceptor of any IR offer takes it; AC_next tacticians ignore it)
            opp_ext = self.lo if self.seller else self.hi
            early = self.probe2 and (self.seller or not self.probe2_seller_only)
            first_m = 2 if early else self.probe_m
            if m >= min(first_m, self.probe_m) and self.probe:
                lin = (rms <= self.probe_rms) & (beta >= 0.7) & (beta <= 1.4) & \
                      (np.abs(A - opp_ext) <= 2.0 * self.pt) & ~fast & ~moved_split
                total = s * (opp[:, -1] - opp[:, 0])
                ahead = s * (L - best_opp)
                moving = (total >= 3.0 * self.pt) & (ahead >= 2.0 * self.pt)
                room_opp = np.abs(L - opp_ext)                          # the opponent's room
                shade = np.maximum(self.probe_shade * self.pt, self.probe_rel * room_opp)
                if early and m < self.probe_m:
                    # an early, unshaded probe at the exact linear extrapolation: a pure acceptor
                    # takes it at once; a threshold acceptor (optimal stopping) gets the shaded one
                    shade = np.full(n, self.probe2_shade * self.pt)
                p_probe = np.round(L - s * shade)                        # shaded toward the opponent
                p_probe = np.maximum(p_probe, self.res) if self.seller else np.minimum(p_probe, self.res)
                better = s * (p_probe - np.where(has, stand, self.ext)) > 0
                use = lin & moving & better & (s * (p_probe - self.res) >= 0) & (self.nprobe < self.probe_max) \
                    & (self.rstage <= 0)
                self.probe_t = np.where(use & (self.nprobe == 0), t, self.probe_t)
                self.nprobe = self.nprobe + use
                self.probe_px = np.where(use, p_probe, self.probe_px).astype(np.int64)
                self.L_probe = np.where(use, L, self.L_probe)
                self.A_probe = np.where(use, A, self.A_probe)
                self.beta_probe = np.where(use, beta, self.beta_probe)
                self.rms_probe = np.where(use, rms, self.rms_probe)
            # a probe, once made, is held (sticky): a constant offer is not a new concession
            held = (self.nprobe > 0) & (self.rstage <= 0)
            offer = np.where(held, self.probe_px, offer).astype(np.int64)

            # --- reciprocity (tit-for-tat-like opponents) -----------------------------------
            if m >= 3:
                d_all = s * np.diff(opp, axis=1)                       # [n, m-1] moves toward me
                tft_sig = (d_all[:, 0] > 0) & (kap[:, 0] <= self.recip_kmax) & \
                          (d_all[:, 1:] == 0).all(axis=1) & ~fast & ~moved_split
                flat_ext = (opp == opp_ext).all(axis=1) & (m == 3)          # one-shot reciprocity test
                start = (self.rstage == 0) & (tft_sig | flat_ext) & (t < T - 2)
                d_last = d_all[:, -1]
                # reciprocity = its last move matches a good part of my last concession
                # (absolute TFT mirrors it fully, relative TFT about half; WSLS-like or slow
                # conceders move a few points whatever I do)
                my_conc = s * (mine[:, -2] - mine[:, -1]) if mine.shape[1] >= 2 else np.zeros(n)
                recip_ok = (d_last > 0) & (d_last >= self.recip_ratio * np.maximum(my_conc, 1.0))
                old = self.rstage
                new = np.where(start, 1, old)
                new = np.where((old == 1) & recip_ok, 2, np.where((old == 1) & ~recip_ok, -1, new))
                self.rstage = new
                active = (self.rstage == 1) | (self.rstage == 2)
                my_last = mine[:, -1]
                # absolute mirrors return my whole concession; relative ones the same fraction of
                # a smaller gap: against those, concede a smaller fraction per round
                rr = d_last / np.maximum(my_conc, 1.0)
                self.rrel = np.where((old == 1) & recip_ok, rr < 0.8, self.rrel)
                frac = np.where(self.rrel & (self.rstage == 2), self.recip_frac_rel, 0.5)
                mid = my_last + frac * (np.where(has, stand, my_last) - my_last)
                mid = np.ceil(mid) if self.seller else np.floor(mid)
                mid = np.maximum(mid, self.res) if self.seller else np.minimum(mid, self.res)
                close = has & (s * (my_last - stand) <= self.recip_tol * self.pt)
                acc_r = ir & ((s * (stand - mid) >= 0) | close) & (self.rstage == 2)
                accept = np.where(active, acc_r, accept)
                offer = np.where(active, mid, offer).astype(np.int64)
                hold3 = self.rstage == 3
                accept = accept | (hold3 & ir & (s * (stand - my_last) >= 0))
                offer = np.where(hold3, my_last, offer).astype(np.int64)
                reverted = self.rstage == -1
                offer = np.where(reverted & (t < T - 2), self.ext, offer).astype(np.int64)

                # --- concession pump for win-stay-lose-shift opponents ---------------------
                # WSLS repeats its last move after a "win" (my offer improved by >= eps of its
                # room, which needs my offer inside its range) and switches after a loss, so
                # against a holder it alternates. Its equal steps (delta * room) bound its range:
                # start just inside it and improve by a point only after each of its concessions.
                if self.pump_on and m >= 4:
                    mv = s * np.diff(opp, axis=1)
                    d1 = mv[:, 0]
                    eq = ((mv == 0) | (np.abs(mv - d1[:, None]) <= 1.5 * self.pt)).all(axis=1) & \
                        (mv >= 0).all(axis=1)
                    nconc = (mv > 0).sum(axis=1)
                    room_hat = d1 / self.pump_delta
                    if self.seller:      # buyer opponent: r in [lo + d1/delta, lo + (d1 + 1)/delta)
                        start_px = self.lo + room_hat - self.pt
                    else:                # seller opponent: r in (hi - (d1 + 1)/delta, hi - d1/delta]
                        start_px = self.hi - room_hat + self.pt
                    nconc = (mv > 0).sum(axis=1)
                    # after a failed reciprocity test, or (pump_any) whenever the opponent shows the
                    # WSLS alternation: >= 2 equal concessions with stalls in between
                    route = (self.rstage == -1) | (self.pump_any & (self.rstage <= 0) & (nconc >= 2)
                                                   & ~fast & ~moved_split & (self.pstage == 0))
                    trig = route & ~self.pump & eq & (d1 >= self.pump_min_step * self.pt) \
                        & ((mv == 0).sum(axis=1) >= 1) \
                        & (s * (start_px - self.res) >= 0) & (t < T - 2)
                    # on the direct route, never retract: start no worse for it than my current offer
                    cur = mine[:, -1]
                    capped = np.minimum(start_px, cur) if self.seller else np.maximum(start_px, cur)
                    start_px = np.where(self.rstage == -1, start_px, capped)
                    step = np.where(room_hat >= 66.0 * self.pt, 2.0, 1.0) * self.pt
                    adv = self.pump & (mv[:, -1] > 0)
                    self.pump_px = np.where(trig, start_px, np.where(adv, self.pump_px - s * step, self.pump_px))
                    self.pump_r = np.where(trig, start_px + s * self.pt, self.pump_r)   # bound on its limit
                    self.pump = self.pump | trig
                    cap = stand + s * 2.0 * self.pt                     # never cross its offer
                    px = np.maximum(self.pump_px, cap) if self.seller else np.minimum(self.pump_px, cap)
                    px = np.maximum(px, self.res) if self.seller else np.minimum(px, self.res)
                    self.pump_px = np.where(self.pump, px, self.pump_px)
                    self.pump_k = np.where(self.pump, nconc, self.pump_k)
                    pon = self.pump
                    # trust the pump: its alternating path looks like a slow conceder to the shape
                    # fit, so the forecast rule would take an intermediate offer; accept only a cross
                    cross = pon & ir & (s * (stand - self.pump_px) >= 0)
                    accept = np.where(pon, cross if self.pump_trust else (accept | cross), accept)
                    offer = np.where(pon, np.round(self.pump_px), offer).astype(np.int64)
                    active = active | pon
            else:
                active = np.zeros(n, bool)

            # --- posted-price openers: the opening leaks the value (Riley-Zeckhauser) --------
            # An opening in the posted-price range followed by a 1-2 point step (belief-based
            # traders lower their posted price one tick at a time) -> offer the Chatterjee-
            # Samuelson target of the decoded value and hold it.
            if self.ppo:
                midp = (self.lo + self.hi) / 2.0
                a0 = opp[:, 0]
                d1 = s * (opp[:, 1] - opp[:, 0])
                if self.seller:          # buyer opponent: posted bid ~ (v + lo) / 2
                    in_range = (a0 >= self.lo + self.pt) & (a0 <= midp)
                    v_hat = 2.0 * a0 - self.lo
                    tgt = np.floor(v_hat * 2.0 / 3.0 + self.lo / 3.0 + (self.hi - self.lo) / 12.0)
                    tgt = np.minimum(tgt, np.floor(v_hat))
                else:                    # seller opponent: posted ask ~ (hi + c) / 2
                    in_range = (a0 >= midp) & (a0 <= self.hi - self.pt)
                    c_hat = 2.0 * a0 - self.hi
                    tgt = np.ceil(c_hat * 2.0 / 3.0 + self.lo / 3.0 + (self.hi - self.lo) / 4.0)
                    tgt = np.maximum(tgt, np.ceil(c_hat))
                start = (self.pstage == 0) & (m == 2) & in_range & (d1 >= self.pt) & (d1 <= 2.0 * self.pt) \
                    & ~fast & ~moved_split
                self.ptarget = np.where(start, tgt, self.ptarget)
                self.pstage = np.where(start, 1, self.pstage)
                on = (self.pstage == 1) & (s * (self.ptarget - self.res) >= 0) & (self.rstage <= 0)
                accept = accept | (on & ir & (s * (stand - self.ptarget) >= 0))
                offer = np.where(on, self.ptarget, offer).astype(np.int64)

            # --- erratic opponents (randomized bidders that accept when their threshold dips) ---
            # Monotone agents never retract; one that retracts twice draws its offers at random.
            # Offer its best offer so far (it accepted that level once) and take a new best.
            if self.erratic and m >= 3:
                retr = (s * np.diff(opp, axis=1) < 0).sum(axis=1)
                err = (retr >= 2) & (self.rstage <= 0) & (self.pstage == 0)
                tgt = np.maximum(best_opp, self.res) if self.seller else np.minimum(best_opp, self.res)
                ok = s * (tgt - self.res) >= 0
                err &= ok
                accept = np.where(err, ir & ((s * (stand - best_opp) >= 0) | (g_now >= v_cont)), accept)
                offer = np.where(err, tgt, offer).astype(np.int64)
                self.err = self.err | err
        if m < 3:
            active = np.zeros(n, bool)

        # --- deadline offers -------------------------------------------------------------
        if not self.seller and t == T - 1:
            if m >= 2:
                p_t = self.tioli_price(L, rms, best_opp)
            else:
                p_t = self.prior_tioli(best_opp)
            ok_t = s * (p_t - self.res) >= 0
            p_t = np.where(ok_t, p_t, self.prior_tioli(best_opp))
            ok_t = s * (p_t - self.res) >= 0
            offer = np.where(active, offer, np.where(ok_t, p_t, self.ext)).astype(np.int64)
            # accept the standing ask if it beats the TIOLI (which is decided one turn later)
            acc_t = ir & (g_now >= (1.0 - q) * np.where(ok_t, self.gain(p_t), 0.0))
            accept = accept | (acc_t & ~active)
            if self.pump_on and m >= 2:
                # pumped WSLS seller: its offers are r + y (hi - r), y = 1 - delta * concessions
                y = 1.0 - self.pump_delta * self.pump_k
                ok_y = (y < 0.85) & (y > 0.0)
                r_hat = (opp[:, -1] - y * self.hi) / np.where(ok_y, 1.0 - y, 1.0)
                pp = np.where(ok_y, np.minimum(np.ceil(r_hat + 1.5 * self.pt), self.pump_r + self.pt),
                              self.pump_r + self.pt)
                pp = np.minimum(pp, best_opp - 1)
                ok_p = self.pump & (pp <= self.res)
                offer = np.where(ok_p, pp, offer).astype(np.int64)
                accept = np.where(self.pump, ir & (g_now >= (1.0 - q) * np.where(ok_p, self.gain(pp), 0.0)),
                                  accept)
        elif self.seller and t == T - 2 and m >= 2:
            pred = self.predict(A, L, beta, float(T - 1))
            moving = pred - best_opp >= 1.0 * self.pt                 # flat paths: keep holding
            ask = np.ceil(np.maximum(pred, best_opp) + 0.5 * self.margin * self.pt)
            ask = np.maximum(ask, self.res)
            ask = np.where(moving, ask, self.ext)
            offer = np.where(active, offer, self.clip(ask)).astype(np.int64)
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
