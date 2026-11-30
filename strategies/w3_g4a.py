"""W3G4A: model-based adaptive delegate (w3, generation 4; W3Adapt v18 with tuned defaults).

Mechanisms (records.md ideas 1, 2, 3, 8, 14, 16):
* Opens at the own extreme (anchoring; the seller's opening is free).
* Fits a family of Faratin curves ``o(tau) = E + (R - E) * tau**(1/psi)`` (E = the
  opponent's extreme price, psi on a fixed grid, R by least squares) to the opponent's
  offers, with Bayesian weights over psi. This gives the opponent's reservation R and
  its predicted future offers.
* Planner: compares accepting now with matching the opponent's predicted offer at
  each future turn (an AC_next opponent accepts an offer equal to its own next
  counter), discounted by the breakdown survival (1 - q) per rejection, and with the
  buyer's final take-it-or-leave-it offer at the inferred reservation.
* Threshold acceptance (fraction of the own room, falling with the clock), a stall
  rule (accept, or meet halfway, when the opponent stops moving), and a probe offer
  at the inferred reservation (acceptor-type opponents take it).
* Buyer's last offer: inferred seller reservation (+ margin), or the prior-optimal
  take-it-or-leave-it price when the seller revealed nothing.
Uses only public parameters, its own value and the offers of the current game.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions

PSIS = (0.1, 0.15, 0.2, 0.3, 0.45, 0.7, 1.0, 1.5, 2.2, 3.3, 5.0, 8.0)
STEPS = (0.05, 0.1, 0.2)
QUAD_TP = (0.2, 0.3)

DEFAULTS = (
    ("b_open", 0.0),        # buyer's first bid as a fraction of its own reservation
    ("thr_hi", 0.697480706290646),        # accept if own surplus >= thr(t) * room, thr from thr_hi to thr_lo
    ("thr_lo", 0.11094486708582782),
    ("thr_pow", 0.6159901125591123),
    ("plan_w", 0.8),        # accept if own surplus >= plan_w * best planned future value
    ("sigma", 2.3613660046350513),         # fit noise in points (E0 units)
    ("min_move", 4.38177831888692),      # opponent must have left its extreme by this many points to trust the fit
    ("fit_tol", 5.0),       # max RMS residual (points) of the best psi to trust the fit
    ("stall_eps", 0.5),     # stalled: the opponent moved <= stall_eps over its last 2 offers
    ("stall_acc", 0.058009395756051144),    # accept a stalled opponent's offer if surplus >= stall_acc * room
    ("stall_step", 0.5092577705381435),    # stalled and not accepting: move this fraction of the gap
    ("probe", 2.0),         # 1: offer at the inferred reservation when the fit is trusted
    ("probe_margin", 1.3351809776917187),
    ("tioli_margin", 1.7988521098682202),  # buyer's final bid = inferred seller reservation + margin
    ("ask_margin", 0.0),    # seller's last ask = inferred buyer reservation - margin
    ("commit", 0.0),        # seller's final response: accept iff surplus >= commit * room
    ("open_acc", 0.47747834050717874),     # buyer at t = 1: accept a non-extreme opening if surplus >= open_acc * room
    ("thr_trust", 0.0),     # 1: the threshold rule also applies when the curve fit is trusted
    ("rp_turn", 6.0),       # reciprocity probe: earliest turn, if the opponent sat at its extreme
    ("rp_frac", 0.22928828717640104),       # probe concession as a fraction of the gap
    ("rp_mirror", 0.5),     # mirror detected if the opponent answers with >= this share of my concession
    ("w_fit", 0.8559093491403987),         # buyer's final bid: weight of the curve-fit belief vs the truncated prior
    ("s_first", 0.6142237980214428),       # seller at t = 2: accept the first bid if surplus >= s_first * room
    ("g_hi", 1.0),          # relative position of my offer between the opponent's offer (0) and my
    ("g_lo", 1.0),          #   extreme (1) when the fit is not trusted: g(t) from g_hi to g_lo
    ("g_pow", 1.0),
    ("retract", 1.0),       # 1: retract a rejected reservation probe at the next turn
    ("match_off", 1.0),     # 1: stop matching after a rejected matching offer
    ("match_retract", 1.0), # 1: also retract a rejected matching offer
    ("plan_w_exact", 1.0),  # plan_w used when the fit is exact (RMS residual <= rmse_exact): deterministic opponents
    ("rmse_exact", 0.8580254373140197),    # points; 0 disables the exact-fit branch
    ("gd_buy", 0.0),        # 1: buyer's first bid at the expected-value acceptance threshold implied by the opening
    ("gd_sell", 1.0),       # 1: seller's second ask at the expected-value acceptance threshold implied by the first bid
    ("gd_margin", 0.5308701926942337),     # points added in the opponent's favour
    ("gd_lo", 52.2689884701768),        # seller: apply only if the first bid is at most gd_lo (E0 points; r/2 signature)
    ("gd_lo_min", 14.767949962925888),    # ... and at least gd_lo_min (time-dependent buyers start near 0)
    ("exact_inf", 3.0),     # exact-fit branch needs at least this many off-extreme opponent offers
    ("int_tol", 0.21442931635958049),      # interval estimate: rounding tolerance (points)
    ("int_w", 9.943834606403373),         # interval estimate counts as exact if narrower than this (points)
    ("x_final", 1.0),       # 1: buyer's last bid = upper end of the exact interval
    ("x_probe", 1.0),       # 1: probe at the safe end of the exact interval (Faratin shapes only)
    ("x_match", 1.0),       # 1: match only with an exact fit, at the safe predicted offer, if best overall
    ("x_ask", 1.0),         # 1: seller's last ask only for exact Faratin fits, at the safe end
    ("xp_margin", 3.9947134059944407),     # exact probe: points beyond the safe end in the opponent's favour
    ("match_w", 2.0),       # match at the safe price only if the interval is narrower than this (else mid)
    ("int_union", 1.0),     # 1: final bid / last ask use the union of all consistent shapes' intervals
    ("ev_final", 1.0),      # 1: buyer's last bid maximizes expected surplus over the consistent shapes
    ("stair_w", 0.25),      # prior weight of staircases with step sizes other than 0.1 (others weight 1)
    ("probe_agree", 0.0),   # 1: probe only if every consistent shape implies about the same reservation
    ("agree_w", 8.0),       # ... i.e. the union interval is narrower than this (points)
    ("probe_psi_max", 99.0),  # probe only if the best Faratin shape has psi <= this
    ("feed", 1.0),          # 1: seller feeds "wins" to every-other-turn staircase buyers (WSLS-type)
    ("feed_off", 0.8801287327588367),      # first fed ask this many points below the inferred reservation
    ("feed_step", 1.0),     # lower the ask by this many points each turn
    ("feed_tol", 0.0),      # fed game: accept its bid once it is within this of my ask
    ("quad_nomatch", 1.0),  # 1: never match an opponent whose best shape is the quadratic (best-tracking) one
    ("probe_psi_s", 1.2),  # seller: probe only if the best Faratin shape has psi <= this
    ("probe_psi_b", 99.0),  # buyer: same
    ("floor_ratio", 0.85),   # buyer at t = 3: accept a counter <= floor_ratio * (non-extreme) opening
    ("floor_acc", 0.0),     # ... if it leaves at least this share of my room
    ("floor_t5", 1.0),      # 1: apply the same rule at t = 5
    ("range_cons", 1.0),    # 1: a shape is inconsistent if its implied reservation is outside the value grid
    ("prior_tb", 2.0),      # best-shape score = SSE + prior_tb * (1 - shape prior)
    ("early_probe", 1.0),   # 1: probe a linear concession hypothesis after the first informative offer
    ("early_margin", 0.0),  # points in the opponent's favour for that probe
    ("vfin_map", 0.0),      # 1: value the final offer (for planning) with the best shape's interval, not the union
    ("early_buyer", 1.0),   # 1: the early probe also as buyer (else seller only)
    ("gd_min_gain", 0.1),  # the expected-value-acceptor ask must leave at least this share of my room
    ("h_g2", 1.0),          # seller at t = 2, first bid >= h_lo outside the GD window: ask bid + h_g2 (max - bid)
    ("h_lo", 10.0),
    ("gd_t4", 0.0),         # 1: make the GD ask at t = 4 only for the GD signature (second bid = first + 1..2)
)


class W3G4A(Strategy):
    name = "w3_g4a"

    def __init__(self, **kw):
        p = dict(DEFAULTS)
        for k, v in kw.items():
            if k not in p:
                raise ValueError(f"unknown parameter {k}")
            p[k] = float(v)
        self.p = p

    # -- lifecycle -------------------------------------------------------------
    def reset_match(self, info) -> None:
        super().reset_match(info)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.pmin, self.pmax = int(cfg.price_min), int(cfg.price_max)
        self.sc = (cfg.price_max - cfg.price_min) / 100.0
        self.T = int(cfg.T)
        self.surv = 1.0 - float(cfg.q)
        self.e = self.pmax if self.seller else self.pmin        # own extreme
        self.eo = self.pmin if self.seller else self.pmax       # opponent's extreme
        par = 1 if self.seller else 0                           # opponent's offer parity
        self.opp_turns = np.arange(par, self.T, 2)
        clocks = self.opp_turns / (self.T - 1.0)
        psis = np.asarray(PSIS, dtype=np.float64)
        F_td = clocks[None, :] ** (1.0 / psis[:, None])         # Faratin curves [K, J]
        j = np.arange(self.opp_turns.size, dtype=np.float64)
        rows = [F_td]
        for d in STEPS:   # staircases: a fixed share of the room per own turn (from 0 or from d), or per two turns
            rows.append(np.minimum(1.0, d * j)[None, :])
            rows.append(np.minimum(1.0, d * (j + 1.0))[None, :])
            rows.append(np.minimum(1.0, d * np.ceil(j / 2.0))[None, :])
        for tp in QUAD_TP:   # hold the extreme until clock tp, then concede quadratically (1 - (1 - z)^2)
            z = np.clip((clocks - tp) / (1.0 - tp), 0.0, 1.0)
            rows.append((1.0 - (1.0 - z) ** 2)[None, :])
        self.F = np.vstack(rows)                                # [K, J]
        self.is_td = np.arange(self.F.shape[0]) < len(PSIS)     # Faratin rows (others: staircases)
        step = np.concatenate([np.zeros(len(PSIS))] + [np.full(3, d) for d in STEPS] + [np.zeros(len(QUAD_TP))])
        kk = np.arange(self.F.shape[0])
        n_st = 3 * len(STEPS)
        self.is_eot = (kk >= len(PSIS)) & (kk < len(PSIS) + n_st) & ((kk - len(PSIS)) % 3 == 2)   # every-other-turn
        self.eot01 = len(PSIS) + 3 * list(STEPS).index(0.1) + 2              # the 0.1-step one
        self.shape_psi = np.concatenate([np.asarray(PSIS, dtype=np.float64), np.full(3 * len(STEPS) + len(QUAD_TP), np.inf)])
        is_quad = np.arange(self.F.shape[0]) >= len(PSIS) + 3 * len(STEPS)
        self.is_quad = is_quad
        self.shape_prior = np.where(self.is_td | is_quad | (np.abs(step - 0.1) < 1e-9), 1.0, self.p["stair_w"])
        if self.seller:   # buyer reservations floor(v)
            r_opp = np.floor(np.asarray(cfg.value_grid, dtype=np.float64) + 1e-9)
        else:             # seller reservations ceil(c)
            r_opp = np.ceil(np.asarray(cfg.cost_grid, dtype=np.float64) - 1e-9)
        self.prices = np.arange(self.pmin, self.pmax + 1)
        self.ropp_min, self.ropp_max = float(r_opp.min()), float(r_opp.max())
        if self.seller:   # P(r_opp >= price)
            self.cdf = (r_opp[None, :] >= self.prices[:, None]).mean(axis=1)
        else:             # P(r_opp <= price)
            self.cdf = (r_opp[None, :] <= self.prices[:, None]).mean(axis=1)
            # pri_val[i, b] = max_{p <= b} (v_i - p) P(r_s <= p | r_s <= b) for own grid values v_i
            self.gv = np.unique(np.asarray(cfg.value_grid, dtype=np.float64))
            npr = self.prices.size
            self.pri_val = np.zeros((self.gv.size, npr))
            P = self.prices.astype(np.float64)
            for b in range(npr):
                if self.cdf[b] <= 0:
                    continue
                ratio = self.cdf[: b + 1] / self.cdf[b]
                gain = self.gv[:, None] - P[None, : b + 1]
                obj = np.where(gain >= 0, gain * ratio[None, :], 0.0)
                self.pri_val[:, b] = obj.max(axis=1)

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(self.value, dtype=np.float64)
        self.v = v
        self.r = (np.ceil(v - 1e-9) if self.seller else np.floor(v + 1e-9)).astype(np.int64)
        self.hopeless = (self.r > self.pmax) if self.seller else (self.r < self.pmin)
        self.room = np.maximum(self.s * (self.e - v), 1e-9)
        if not self.seller:
            self.vi = np.clip(np.searchsorted(self.gv, v - 1e-9), 0, self.gv.size - 1)
        self.last_my = np.full(self.n, self.e, np.int64)
        self.rp = np.zeros(self.n, np.int64)          # 0 none, 1 probing, 2 mirror, 3 no mirror
        self.probed = np.zeros(self.n, bool)
        self.fed = np.zeros(self.n, bool)
        self.feed_ask = np.full(self.n, float(self.e))
        self.probe_pending = np.zeros(self.n, bool)
        self.match_pending = np.zeros(self.n, bool)
        self.no_match = np.zeros(self.n, bool)
        K = self.F.shape[0]                           # incremental fit state over the opponent's offers
        self.m_done = 0
        self.num = np.zeros((self.n, K))
        self.sumd2 = np.zeros(self.n)
        self.lo = np.full((self.n, K), -np.inf)
        self.hi = np.full((self.n, K), np.inf)
        self.cons = np.ones((self.n, K), bool)
        self.pre_probe = np.full(self.n, self.e, np.int64)
        self.rp_conc = np.zeros(self.n)
        self.rp_opp = np.zeros(self.n)
        self.rp_hold = np.full(self.n, self.e, np.int64)

    # -- helpers -----------------------------------------------------------------
    def u(self, price):
        price = np.asarray(price, dtype=np.float64)
        v = self.v[:, None] if price.ndim == 2 else self.v
        return self.s * (price - v)

    def own_round(self, x):
        x = np.asarray(x, dtype=np.float64)
        return (np.ceil(x - 1e-9) if self.seller else np.floor(x + 1e-9)).astype(np.int64)

    def opp_round(self, x):
        """Round in the opponent's favour (so an AC_next opponent accepts)."""
        x = np.asarray(x, dtype=np.float64)
        return (np.floor(x + 1e-9) if self.seller else np.ceil(x - 1e-9)).astype(np.int64)

    def ir_clip(self, price):
        price = np.clip(price, self.pmin, self.pmax)
        return np.maximum(price, self.r) if self.seller else np.minimum(price, self.r)

    def reply(self, offer, accept):
        offer = self.ir_clip(np.asarray(offer, dtype=np.int64)).astype(np.int64)
        accept = np.asarray(accept, bool) & ~self.hopeless
        self.last_my = np.where(accept, self.last_my, offer)
        return make_actions(offer, accept=accept, walk=self.hopeless)

    def prior_tioli(self, bound):
        """Buyer: argmax_p (v - p) P(r_s <= p | r_s <= bound). Seller: argmax (p - c) P(r_b >= p | r_b >= bound)."""
        P = self.prices.astype(np.float64)[None, :]
        cdf = self.cdf[None, :]
        bi = np.clip(np.asarray(bound, dtype=np.int64) - self.pmin, 0, self.prices.size - 1)
        norm = np.maximum(self.cdf[bi], 1e-12)[:, None]
        gain = self.s * (P - self.v[:, None])
        if self.seller:
            feas = P >= np.asarray(bound)[:, None]
        else:
            feas = P <= np.asarray(bound)[:, None]
        obj = np.where((gain >= 0) & feas, gain * cdf / norm, -1.0)
        idx = obj.argmax(axis=1)
        return self.prices[idx], obj.max(axis=1)

    def final_bid(self, bound, fit_thr, wf):
        """Buyer's last bid: argmax_p (v - p) * [wf * 1(p >= fit_thr) + (1 - wf) * P(r_s <= p | r_s <= bound)]."""
        P = self.prices.astype(np.float64)[None, :]
        bi = np.clip(np.asarray(bound, dtype=np.int64) - self.pmin, 0, self.prices.size - 1)
        norm = np.maximum(self.cdf[bi], 1e-12)[:, None]
        pri = np.minimum(self.cdf[None, :] / norm, 1.0)
        acc = wf[:, None] * (P >= fit_thr[:, None]) + (1.0 - wf[:, None]) * pri
        gain = self.v[:, None] - P
        obj = np.where((gain >= 0) & (P <= np.asarray(bound)[:, None]), gain * acc, -1.0)
        idx = obj.argmax(axis=1)
        return self.prices[idx], np.maximum(obj.max(axis=1), 0.0)

    # -- policy ------------------------------------------------------------------
    def act(self, obs):
        p, s, n, t, T = self.p, self.s, self.n, obs.t, self.T
        stand = obs.standing
        has = stand != NO_PRICE
        u_st = self.u(stand)
        ir_st = has & (u_st >= 0) & ~self.hopeless
        if obs.final_response:
            acc = ir_st & (u_st >= p["commit"] * self.room)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if t == 0:
            return self.reply(np.full(n, self.e, np.int64), np.zeros(n, bool))

        par = 1 if self.seller else 0
        O = obs.offers[:, par:t:2].astype(np.float64)          # opponent offers so far [n, m]
        m = O.shape[1]
        if m == 0:   # cannot happen for t >= 1
            return self.reply(np.full(n, self.e, np.int64), np.zeros(n, bool))
        if t == 1:   # buyer's first bid
            first = self.own_round(self.pmin + p["b_open"] * (self.r - self.pmin))
            off_ext = np.abs(stand - self.eo) > 0.5
            if p["gd_buy"] > 0:   # opening a0 ~ (hi + r)/2  =>  bid r + (1 - q) * max EV of the ask (+ margin)
                span = float(self.pmax - self.pmin)
                r_hi = np.clip(2.0 * stand - self.pmax + 1.0 * self.sc, self.pmin, self.pmax)
                ev = (self.pmax - r_hi) ** 2 / (4.0 * span)
                gb = self.opp_round(r_hi + self.surv * ev + p["gd_margin"] * self.sc)
                first = np.where(off_ext & (stand > self.pmin + 0.5 * span), np.minimum(gb, self.r), first)
            acc = ir_st & ((u_st >= self._thr(t) * self.room) | (off_ext & (u_st >= p["open_acc"] * self.room)))
            return self.reply(first, acc)

        # ---- fit the Faratin family to the opponent's offers --------------------
        F = self.F[:, :m]
        D = O - self.eo
        den = (F * F).sum(axis=1)
        okk = den > 1e-12
        dsafe = np.where(okk, den, 1.0)
        E = float(self.eo)
        tol = p["int_tol"] * self.sc
        for jj in range(self.m_done, m):     # incorporate the opponent's new offers (one per turn)
            dj = D[:, jj:jj + 1]
            self.num += dj * self.F[None, :, jj]
            self.sumd2 += dj[:, 0] * dj[:, 0]
            f = self.F[:, jj]
            pos = f > 1e-12
            fs = np.where(pos, f, 1.0)[None, :]
            o = O[:, jj:jj + 1]
            if self.seller:     # buyer opponent rounds down: o <= E + (R - E) f < o + 1
                lj = E + (o - E - tol) / fs
                hj = E + (o + 1.0 - E + tol) / fs
            else:               # seller opponent rounds up: o - 1 < E + (R - E) f <= o
                lj = E + (o - 1.0 - E - tol) / fs
                hj = E + (o - E + tol) / fs
            if pos.all():
                np.maximum(self.lo, lj, out=self.lo)
                np.minimum(self.hi, hj, out=self.hi)
            else:
                self.lo = np.where(pos[None, :], np.maximum(self.lo, lj), self.lo)
                self.hi = np.where(pos[None, :], np.minimum(self.hi, hj), self.hi)
                self.cons &= pos[None, :] | (np.abs(o - E) <= 0.5)
        self.m_done = m
        num = self.num
        A = np.where(okk[None, :], num / dsafe[None, :], 0.0)
        sse = self.sumd2[:, None] - np.where(okk[None, :], num * num / dsafe[None, :], 0.0)
        sse = np.where(okk[None, :], np.maximum(sse, 0.0), np.inf)
        best = sse.min(axis=1)
        sig = p["sigma"] * self.sc
        finite = np.isfinite(best)
        ll = np.where(finite[:, None], -(sse - np.where(finite, best, 0.0)[:, None]) / (2.0 * sig * sig), 0.0)
        w = np.exp(np.where(np.isfinite(ll), ll, -1e9))
        w /= w.sum(axis=1, keepdims=True)
        R = self.eo + A
        if self.seller:      # opponent buys: its reservation is at least its best bid
            R = np.clip(R, O.max(axis=1)[:, None], self.pmax)
        else:
            R = np.clip(R, self.pmin, O.min(axis=1)[:, None])
        Ac = R - self.eo
        R_hat = (w * R).sum(axis=1)
        wA = w * Ac
        pred = np.empty((n, self.F.shape[1]))                    # [n, J] predicted opponent offers (no BLAS)
        for jj in range(self.F.shape[1]):
            pred[:, jj] = self.eo + (wA * self.F[None, :, jj]).sum(axis=1)
        dev = s * (O[:, -1] - self.eo)                          # how far the opponent left its extreme
        rmse = np.sqrt(np.where(finite, best, 1e9) / m)
        n_inf = (np.abs(O - self.eo) > 0.5).sum(axis=1)
        not_extreme = np.abs(O[:, -1] - self.eo) > 0.5
        eps = p["stall_eps"] * self.sc
        stall1 = not_extreme & (np.abs(O[:, -1] - O[:, -2]) <= eps) if m >= 2 else np.zeros(n, bool)
        stall2 = not_extreme & (np.abs(O[:, -1] - O[:, -3]) <= eps) if m >= 3 else np.zeros(n, bool)
        trust = (finite & (dev >= p["min_move"] * self.sc) & (rmse <= p["fit_tol"] * self.sc)
                 & (n_inf >= 2) & ~stall1)

        # ---- exact interval for the best consistent shape (deterministic opponents) --------
        lo, hi = self.lo, self.hi
        cons = self.cons & (lo <= hi)
        if p["range_cons"] > 0:   # the implied reservation must be a feasible one (public value grid)
            cons &= (lo <= self.ropp_max + tol) & (hi >= self.ropp_min - tol)

        sse_c = np.where(cons, sse, np.inf)
        kmap = (sse_c + p["prior_tb"] * (1.0 - self.shape_prior)[None, :]).argmin(axis=1)   # ties: prior
        idx = np.arange(n)
        R_lo = np.clip(lo[idx, kmap], self.pmin, self.pmax)
        R_hi = np.clip(hi[idx, kmap], self.pmin, self.pmax)
        # union over every consistent shape: bounds that hold whichever shape is right (final bid / ask)
        U_lo = np.clip(np.where(cons, lo, np.inf).min(axis=1), self.pmin, self.pmax)
        U_hi = np.clip(np.where(cons, hi, -np.inf).max(axis=1), self.pmin, self.pmax)
        if p["int_union"] <= 0:
            U_lo, U_hi = R_lo, R_hi
        exact = np.isfinite(sse_c.min(axis=1)) & (n_inf >= 2) & (R_hi - R_lo <= p["int_w"] * self.sc) & ~stall1
        td_map = self.is_td[kmap]
        Fm = self.F[kmap]                                        # [n, J] best shape
        lm, hm = lo[idx, kmap], hi[idx, kmap]
        R_mid = np.where(np.isfinite(lm) & np.isfinite(hm),
                         np.clip(0.5 * (np.clip(lm, self.pmin, self.pmax) + np.clip(hm, self.pmin, self.pmax)),
                                 self.pmin, self.pmax), E)
        pred = np.where(exact[:, None], E + (R_mid - E)[:, None] * Fm, pred)
        if self.seller:     # the lowest bid the opponent can make next (safe ask for AC_next)
            safe_pred = np.floor(E + (R_lo - E)[:, None] * Fm + 1e-9)
        else:               # the highest ask it can make next (safe bid)
            safe_pred = np.ceil(E + (R_hi - E)[:, None] * Fm - 1e-9)

        # ---- planner values -----------------------------------------------------
        fut = self.opp_turns > t
        steps = (self.opp_turns - t).astype(np.float64)
        vals = (self.surv ** steps)[None, :] * self.u(pred)          # matching value per future opp turn
        vals = np.where(fut[None, :], vals, -np.inf)
        V_fut = vals.max(axis=1)
        j_best = vals.argmax(axis=1)
        nxt = int(np.searchsorted(self.opp_turns, t + 1)) if (t + 1) <= self.opp_turns[-1] else -1

        # buyer's final take-it-or-leave-it
        if not self.seller:
            bound = np.clip(O.min(axis=1).astype(np.int64), self.pmin, self.pmax)
            fit_thr = np.clip(self.opp_round(R_hat + p["tioli_margin"] * self.sc), self.pmin, self.pmax)
            wf = np.where(trust, p["w_fit"], 0.0)
            if t == T - 1:
                bid_fin, val_fin = self.final_bid(bound, fit_thr, wf)
                if p["x_final"] > 0:
                    if p["ev_final"] > 0:   # expected value over the consistent shapes (active exact games only)
                        xb = np.zeros(n, np.int64)
                        xv = np.zeros(n)
                        sel = np.flatnonzero(exact & obs.active)
                        if sel.size:
                            cS = cons[sel]
                            wk = np.where(cS, self.shape_prior[None, :], 0.0)                  # [s, K]
                            wk = wk / np.maximum(wk.sum(axis=1, keepdims=True), 1e-12)
                            loc = np.clip(np.where(cS, lo[sel], 0.0), self.pmin, self.pmax)
                            hic = np.clip(np.where(cS, hi[sel], 0.0), self.pmin, self.pmax)
                            cand = np.minimum(np.floor(hic + 1e-9), self.r[sel][:, None])      # candidate bids
                            # integer reservations r in (lo_k, hi_k]; P(accept a) = sum_k w_k #{r <= a} / #{r}
                            flo = np.floor(loc + 1e-9)
                            fhi = np.floor(hic + 1e-9)
                            ntot = np.maximum(fhi - flo, 1.0)
                            nle = np.minimum(cand[:, :, None], fhi[:, None, :]) - flo[:, None, :]
                            pacc = (wk[:, None, :] * np.clip(nle / ntot[:, None, :], 0.0, 1.0)).sum(axis=2)
                            ev = np.where(cS, (self.v[sel][:, None] - cand) * pacc, -1.0)
                            ka = ev.argmax(axis=1)
                            ar = np.arange(sel.size)
                            xb[sel] = cand[ar, ka].astype(np.int64)
                            xv[sel] = np.maximum(ev[ar, ka], 0.0)
                    else:
                        xb = np.minimum(np.floor(U_hi + 1e-9).astype(np.int64), self.r)
                        xv = np.maximum(self.u(xb), 0.0)
                    bid_fin = np.where(exact, xb, bid_fin)
                    val_fin = np.where(exact, xv, val_fin)
            else:          # cheap value estimate from the precomputed prior table
                bi = bound - self.pmin
                pri_thr = np.minimum(self.cdf[fit_thr - self.pmin] / np.maximum(self.cdf[bi], 1e-12), 1.0)
                g_thr = self.v - fit_thr
                v1 = np.where((g_thr >= 0) & (fit_thr <= bound), g_thr * (wf + (1.0 - wf) * pri_thr), 0.0)
                val_fin = np.maximum(v1, (1.0 - wf) * self.pri_val[self.vi, bi])
                if p["x_final"] > 0:
                    vhi = R_hi if p["vfin_map"] > 0 else U_hi     # planning value: best-shape interval
                    val_fin = np.where(exact, np.maximum(self.u(np.floor(vhi + 1e-9)), 0.0), val_fin)
                bid_fin = None
            V_fin = val_fin * self.surv ** (T - t)
            V_fut = np.maximum(V_fut, V_fin)
        else:
            bid_fin = None

        # ---- acceptance -----------------------------------------------------------
        thr_ok = u_st >= self._thr(t) * self.room
        pw = np.where((rmse <= p["rmse_exact"] * self.sc) & (n_inf >= p["exact_inf"]), p["plan_w_exact"], p["plan_w"])
        plan_ok = u_st >= pw * V_fut
        acc = np.where(trust, plan_ok | (thr_ok & (p["thr_trust"] > 0)), thr_ok)
        acc |= stall1 & (u_st >= p["stall_acc"] * self.room)

        # ---- offers ----------------------------------------------------------------
        offer = self.last_my.copy()                             # hold: never retract by default
        if p["match_off"] > 0:      # a matching offer was rejected: this opponent is not AC_next
            self.no_match |= self.match_pending
        self.match_pending[:] = False
        if p["retract"] > 0:
            offer = np.where(self.probe_pending, self.pre_probe, offer)
        self.probe_pending[:] = False
        g = p["g_hi"] + (p["g_lo"] - p["g_hi"]) * (min(max(t / (T - 1.0), 0.0), 1.0) ** p["g_pow"])
        rel = self.own_round(stand + s * g * np.abs(self.e - stand))
        rel = np.minimum(rel, offer) if self.seller else np.maximum(rel, offer)   # concessions only
        offer = np.where(~trust & (n_inf >= 1) & has, rel, offer)
        if self.seller and t == T - 2:                          # my last ask
            if p["x_ask"] > 0:
                ask = np.ceil(U_lo - 1e-9).astype(np.int64)
                offer = np.where(exact & td_map, ask, offer)
            else:
                ask = self.opp_round(R_hat - p["ask_margin"] * self.sc)
                offer = np.where(trust, ask, offer)
        elif (not self.seller) and t == T - 1:                  # my last bid
            offer = bid_fin
            acc |= u_st >= V_fin
        else:
            if nxt >= 0:
                if p["x_match"] > 0:
                    narrow = (R_hi - R_lo) <= p["match_w"] * self.sc
                    match = np.where(narrow, safe_pred[:, nxt], self.opp_round(pred[:, nxt])).astype(np.int64)
                    use_match = exact & (vals[:, nxt] >= V_fut - 1e-9) & (vals[:, nxt] > 0) & ~self.no_match
                    if p["quad_nomatch"] > 0:   # best-tracking opponents (quadratic shape) punish matching offers
                        use_match &= ~self.is_quad[kmap]
                else:
                    match = self.opp_round(pred[:, nxt])
                    use_match = trust & (j_best == nxt) & ~self.no_match
                if p["match_off"] > 0:
                    self.pre_probe = np.where(use_match, offer, self.pre_probe)
                    self.probe_pending |= use_match & (p["match_retract"] > 0)
                self.match_pending |= use_match
                offer = np.where(use_match, match, offer)
            else:
                use_match = np.zeros(n, bool)
            if p["probe"] > 0:      # an offer at the inferred reservation (acceptors take it)
                if p["x_probe"] > 0:
                    pr = (np.ceil(R_lo - p["xp_margin"] * self.sc - 1e-9) if self.seller
                          else np.floor(R_hi + p["xp_margin"] * self.sc + 1e-9)).astype(np.int64)
                    do_pr = exact & td_map & ~use_match
                    do_pr &= self.shape_psi[kmap] <= (p["probe_psi_s"] if self.seller else p["probe_psi_b"])
                    if p["probe_agree"] >= 2:  # no staircase (reinforcement-type) shape is consistent
                        do_pr &= ~(cons & ~self.is_td[None, :]).any(axis=1)
                    elif p["probe_agree"] > 0:  # every consistent shape implies about the same reservation
                        do_pr &= (U_hi - U_lo) <= p["agree_w"] * self.sc
                else:
                    pr = self.opp_round(R_hat - s * p["probe_margin"] * self.sc)
                    do_pr = trust & ~use_match
                if p["probe"] >= 2:     # once per game (repeated concessions reset aspiration-type opponents)
                    do_pr &= ~self.probed
                self.probed |= do_pr
                self.pre_probe = np.where(do_pr, offer, self.pre_probe)
                self.probe_pending |= do_pr
                offer = np.where(do_pr, pr, offer)
            meet = self.own_round(self.last_my + p["stall_step"] * (stand - self.last_my))
            offer = np.where(stall2 & ~trust & has, meet, offer)
        # ---- early linear-hypothesis probe (one opponent offer pins a linear concession curve) ----
        if (p["early_probe"] > 0 and m == 1 + (0 if self.seller else 1) and ~self.probed.all()
                and (self.seller or p["early_buyer"] > 0)):
            T1 = float(T - 1)
            if self.seller:     # first bid b1 = floor(r / (T - 1))  =>  r >= b1 (T - 1)
                b1 = O[:, 0]
                ep = np.ceil((b1 - self.pmin) * T1 + self.pmin - p["early_margin"] * self.sc - 1e-9)
                use = has & (b1 >= self.pmin + 1) & (ep < self.pmax) & (ep > self.r)
            else:               # asks 100 then a2 = ceil(100 - (100 - r) 2/(T - 1))  =>  r <= 100 - (100 - a2) (T - 1)/2
                a0, a2 = O[:, 0], O[:, 1]
                ep = np.floor(self.pmax - (self.pmax - a2) * T1 / 2.0 + p["early_margin"] * self.sc + 1e-9)
                use = has & (np.abs(a0 - self.pmax) < 0.5) & (a2 <= self.pmax - 1) & (ep > self.pmin) & (ep < self.r)
            use &= ~self.probed & ~acc
            ep = ep.astype(np.int64)
            self.pre_probe = np.where(use, offer, self.pre_probe)
            self.probe_pending |= use
            self.probed |= use & (p["early_probe"] >= 2)
            offer = np.where(use, ep, offer)
        # ---- win-stay feeding (seller vs a buyer whose path is an every-other-turn staircase) ----
        if self.seller and p["feed"] > 0 and t <= T - 2:
            eot = exact & self.is_eot[kmap] & ~self.fed
            c01 = cons[:, self.eot01]
            rlo = np.where(c01, lo[:, self.eot01], R_lo)                 # its reservation, 0.1-step reading
            base = np.ceil(rlo - 1e-9) - p["feed_off"] * self.sc          # just below its reservation
            self.feed_ask = np.where(eot, np.minimum(base, self.last_my), self.feed_ask)
            self.fed |= eot & has
            fa = np.where(eot, self.feed_ask, self.feed_ask - p["feed_step"] * self.sc)   # improve every turn
            self.feed_ask = np.where(self.fed, fa, self.feed_ask)
            fa = np.maximum(np.floor(fa + 1e-9), self.r).astype(np.int64)
            offer = np.where(self.fed & has, fa, offer)
            acc = np.where(self.fed, ir_st & (stand >= fa - p["feed_tol"] * self.sc), acc)
        # ---- reciprocity probe (opponent sat at its extreme) -----------------------
        if t < T - 2:
            toward = s * (O[:, -1] - self.rp_opp)                # opponent's move toward me since the probe
            judged = self.rp == 1
            mirror = judged & (toward >= p["rp_mirror"] * self.rp_conc)
            self.rp = np.where(judged, np.where(mirror, 2, 3), self.rp)
            back = judged & ~mirror
            offer = np.where(back, self.rp_hold, offer)          # no mirror: retract (free vs non-reactive types)
            stuck = (n_inf == 0) & (m >= 2)
            do = (self.rp == 0) & stuck & (t >= p["rp_turn"]) & has
            pr_off = self.own_round(self.last_my + p["rp_frac"] * (stand - self.last_my))
            self.rp_hold = np.where(do, self.last_my, self.rp_hold)
            self.rp_conc = np.where(do, np.abs(pr_off - self.last_my), self.rp_conc)
            self.rp_opp = np.where(do, O[:, -1], self.rp_opp)
            self.rp = np.where(do, 1, self.rp)
            offer = np.where(do, pr_off, offer)
            mm = self.rp == 2                                    # mirror mode: meet halfway, close small gaps
            meet2 = self.own_round(self.last_my + 0.5 * (stand - self.last_my))
            offer = np.where(mm & has, meet2, offer)
            acc |= mm & (np.abs(stand - self.last_my) <= 2.0 * self.sc) & (u_st >= 0)
        if (not self.seller) and (t == 3 or (t == 5 and p["floor_t5"] > 0)) and p["floor_ratio"] > 0:
            # a seller that opened below the top of the range and then fell to <= floor_ratio of its
            # opening is probably at its floor (cost-anchored opening): take it before the walk-prone turns
            a0 = O[:, 0]
            near_floor = (a0 < self.pmax - 0.5) & (O[:, -1] <= p["floor_ratio"] * a0) & (O[:, -1] < a0)
            acc |= near_floor & (u_st >= p["floor_acc"] * self.room)
        if self.seller and t == 4 and p["gd_sell"] > 0 and p["gd_t4"] > 0:
            # expected-value acceptor (GD-type) signature: its second bid is its first plus 1-2 points
            b1, b3 = O[:, 0], O[:, 1]
            d13 = b3 - b1
            span = float(self.pmax - self.pmin)
            r_lo = np.clip(2.0 * (b1 - self.pmin) + self.pmin, self.pmin, self.pmax)
            ev = (r_lo - self.pmin) ** 2 / (4.0 * span)
            ga = self.opp_round(r_lo - self.surv * ev - p["gd_margin"] * self.sc)
            use = (has & (d13 >= 1) & (d13 <= 2.0 * self.sc) & ~acc
                   & (b1 >= self.pmin + p["gd_lo_min"] * self.sc) & (b1 <= self.pmin + p["gd_lo"] * self.sc)
                   & (self.u(ga) >= p["gd_min_gain"] * self.room))
            offer = np.where(use, np.maximum(ga, self.r), offer)
        if self.seller and t == 2:
            acc |= u_st >= p["s_first"] * self.room
            if p["gd_sell"] > 0 and p["gd_t4"] <= 0:  # first bid b1 ~ r/2  =>  ask r - (1 - q) * max EV of the bid (- margin)
                span = float(self.pmax - self.pmin)
                r_lo = np.clip(2.0 * (stand - self.pmin) + self.pmin, self.pmin, self.pmax)
                ev = (r_lo - self.pmin) ** 2 / (4.0 * span)
                ga = self.opp_round(r_lo - self.surv * ev - p["gd_margin"] * self.sc)
                use = (has & (stand >= self.pmin + p["gd_lo_min"] * self.sc)
                       & (stand <= self.pmin + p["gd_lo"] * self.sc) & ~acc)
                use &= self.u(ga) >= p["gd_min_gain"] * self.room     # never a (near) zero-surplus ask
                if p["h_g2"] < 1.0:   # mid-range first bid outside the GD window: relative ask (human-like buyers)
                    ha = self.own_round(stand + p["h_g2"] * (self.pmax - stand))
                    huse = (has & ~use & ~acc & (stand >= self.pmin + p["h_lo"] * self.sc)
                            & (self.u(ha) >= p["gd_min_gain"] * self.room))
                    offer = np.where(huse, np.maximum(ha, self.r), offer)
                offer = np.where(use, np.maximum(ga, self.r), offer)
        # never offer something worse for me than the standing offer I could accept
        acc |= has & (s * (stand - offer) >= 0)
        acc &= ir_st
        return self.reply(offer, acc)

    def _thr(self, t):
        p = self.p
        x = min(max(t / (self.T - 1.0), 0.0), 1.0) ** p["thr_pow"]
        return p["thr_hi"] + (p["thr_lo"] - p["thr_hi"]) * x
