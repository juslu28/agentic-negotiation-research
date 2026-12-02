"""w4 ProbeE (generation 4 submission): ProbeD + buyer-role exploits of a creeping posted-price (belief)
seller (gd_bid 2) and a 100 -> 95 mirror seller (tft_bid 0.48).

ProbeA (generation 0) plus:
* splitter detection (both roles): an opponent whose offers are the midpoint of its previous
  offer and my standing offer is held at the extreme until its path stops following the
  midpoint (it hit its reservation), whose offer is then accepted (idea 7);
* lenient-acceptor probe: when the opponent's offers fit a linear concession curve exactly,
  offer its inferred reservation (naive acceptors and optimal-stopping acceptors take it,
  AC_next tactics ignore it) (ideas 2-3);
* generic curve inversion: the opponent's offers r + f(t) (extreme - r) for known shapes f
  (Faratin psi in {0.2, 1, 5}, Gahboninho's (1 - z)^2 compromise curve, aspiration steps,
  win-stay-lose-shift steps) give its reservation r; the buyer's last-offer TIOLI and the
  seller's pre-emptive ask use it (ideas 1, 13).

ABLATION H3: every opponent-conditioned component is frozen at its average setting over the
development pool F (measured with play_matches, E0 config, 300 matches per opponent and role).
Averages: the mode (FAST/HOLD/PROBE) ends FAST in 74% (buyer) / 55% (seller) of games, so it is
frozen at FAST in both roles; every detector override (non-mover 'stuck' acceptance 0.34-0.46,
Faratin planner 0.15-0.17, splitter 0.01, WSLS bait 0.01, retract 0.02, b_clip 0.13, GD/TFT
exploits <0.07, lenient probes, final-turn curve inversion and the HOLD/PROBE branches) is active in
under half of F-games, so it is frozen OFF. What remains is the FAST schedule (s_acc/s_gap,
b_acc/b_gap, fast_min, clip_pad) and the buyer's opening acceptance; the final response is unchanged.

Uses only public parameters, its own value and the offer record. Deterministic.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

PSIS = (0.2, 1.0, 5.0)


class ProbeE(Strategy):
    name = "w4_probe_e"

    def __init__(self, serious: float = 0.10,
                 s_acc=(60.0, 25.0, 10.0, 0.0), s_gap=(40.0, 12.0, 6.0, 3.0),
                 b_acc=(25.0, 12.0, 6.0, 0.0), b_gap=(50.0, 10.0, 5.0, 2.0),
                 fast_concede: float = 12.0, preempt: bool = True, stuck_min: int = 3,
                 s_probe: float = 0.5, b_probe2: float = 0.35, stuck_min_b: int = 2,
                 stuck_b_max: float = 0.88, probe_jump: float = 15.0, s_probe_t: int = 6,
                 split: bool = True, lin_s_t: int = 4, lin_b_t: int = 5, lin_width: float = 8.0,
                 lin_os: float = 0.10, curves: bool = True, probe2_flat: bool = True,
                 stuck_serious2: bool = True, planner: bool = True,
                 b_clip: float = 0.78, b_open_acc: float = 40.0, wsls_bait: bool = True,
                 asp_success: bool = True, gd_ask: float = 0.75, gd_t: int = 4, retract: bool = True,
                 nm_min: float = 0.0, fast_min: float = 12.0, clip_pad: float = 10.0,
                 gd_bid: float = 2.0, tft_bid: float = 0.48):
        # H3: frozen non-adaptive configuration (overrides the arguments)
        serious = 0.10
        preempt = False; split = False; lin_s_t = 0; lin_b_t = 0; curves = False
        planner = False; wsls_bait = False; gd_ask = 0.0; retract = False
        b_clip = 0.0; gd_bid = 0.0; tft_bid = 0.0; s_probe = 0.0; b_probe2 = 0.0
        stuck_serious2 = False
        self.serious = float(serious)
        self.s_acc = tuple(float(x) for x in s_acc)
        self.s_gap = tuple(float(x) for x in s_gap)
        self.b_acc = tuple(float(x) for x in b_acc)
        self.b_gap = tuple(float(x) for x in b_gap)
        self.fast_concede = float(fast_concede)
        self.preempt = bool(preempt)
        self.stuck_min = int(stuck_min)
        self.s_probe = float(s_probe)
        self.b_probe2 = float(b_probe2)
        self.stuck_min_b = int(stuck_min_b)
        self.stuck_b_max = float(stuck_b_max)
        self.probe_jump = float(probe_jump)
        self.s_probe_t = int(s_probe_t)
        self.split = bool(split)
        self.lin_s_t = int(lin_s_t)          # seller: ask a linear bidder's reservation at this turn (0: off)
        self.lin_b_t = int(lin_b_t)          # buyer: bid a linear asker's reservation at this turn (0: off)
        self.lin_width = float(lin_width)    # ... only if the consistent reservations span at most this
        self.lin_os = float(lin_os)          # ... second probe this fraction of the room deeper (OS acceptors)
        self.curves = bool(curves)
        self.probe2_flat = bool(probe2_flat)  # probe2 also when the seller has not moved at all
        self.stuck_serious2 = bool(stuck_serious2)   # seller: 2 equal bids suffice if the first bid was serious
        self.planner = bool(planner)        # breakdown-aware stopping against exact Faratin curves
        self.b_clip = float(b_clip)          # buyer: accept the first counter if <= this share of a sub-ceiling opening
        self.b_open_acc = float(b_open_acc)  # buyer: accept a sub-ceiling opening at once if the surplus is >= this
        self.wsls_bait = bool(wsls_bait)     # seller: micro-concession bait against win-stay-lose-shift buyers
        self.asp_success = bool(asp_success)  # curve families: aspiration with one 'success' after my probe2 bid
        self.gd_ask = float(gd_ask)          # seller: ask gd_ask * (2 * first bid) to a creeping belief bidder (0: off)
        self.gd_t = int(gd_t)
        self.retract = bool(retract)         # an opponent that retracts (random offers): offer its best offer so far
        self.nm_min = float(nm_min)          # hardening: non-mover acceptance needs this much own surplus (points)
        self.fast_min = float(fast_min)      # hardening: FAST-mode acceptance needs this much own surplus (points)
        self.clip_pad = float(clip_pad)      # hardening: FAST-mode offers stay this far from the own reservation
        self.gd_bid = float(gd_bid)          # buyer vs a creeping posted-price seller (GD): extra points above its threshold (0: off)
        self.tft_bid = float(tft_bid)        # buyer vs a 100 -> 95 mirror seller (TFT-abs): bid this share of the range (0: off)

    # ------------------------------------------------------------------ setup
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.lo, self.hi = int(cfg.price_min), int(cfg.price_max)
        self.width = float(self.hi - self.lo)
        self.unit = self.width / 100.0
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > self.hi) if self.seller else (self.res < self.lo)
        self.res_c = np.clip(self.res, self.lo, self.hi)
        self.mode = np.zeros(self.n, np.int64)          # 0 undecided, 1 fast, 2 hold, 3 probing (buyer)
        self.probed = np.zeros(self.n, bool)
        self.lin_asked = np.zeros(self.n, bool)
        self.lin_val = np.zeros(self.n, np.int64)
        self.k = 0
        self.bait = np.zeros(self.n, bool)
        self.bait_ask = np.zeros(self.n, np.int64)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _idx(seq, k):
        return seq[min(max(k, 0), len(seq) - 1)]

    def _ir(self, p):
        return (p >= self.res) if self.seller else (p <= self.res)

    def _surplus(self, p):
        return self.s * (np.asarray(p, np.float64) - self.value)

    def _clip_ir(self, p):
        p = np.clip(np.asarray(p, np.int64), self.lo, self.hi)
        return np.maximum(p, self.res_c) if self.seller else np.minimum(p, self.res_c)

    def _families(self, opp_seller):
        """Shapes f(t): fraction of the room between the opponent's reservation and its extreme
        price that its offer at turn t still claims (1 at the extreme)."""
        T = self.config.T
        fams = []
        for psi in PSIS:
            fams.append(lambda t, psi=psi: 1.0 - (t / (T - 1)) ** (1.0 / psi))

        def gah(t):
            tau = min(t / (T - 1), 1.0)
            if tau < 0.2:
                return 1.0
            z = min(max((tau - 0.2) / 0.8, 0.0), 1.0)
            return (1.0 - z) ** 2
        fams.append(gah)
        off = 0 if opp_seller else 1
        for down in (0.10, 0.05):               # aspiration adaptation against a non-conceder
            fams.append(lambda t, d=down, o=off: max(1.0 - d * (t + o) / 2.0, 0.0))
        if self.asp_success and opp_seller:
            # one 'success' at t = 4 (my probe2 bid at t = 3): A = 1, 1-d, 1-d+up, then -d per turn
            for down, up in ((0.10, 0.02), (0.05, 0.0)):
                def asp(t, d=down, u=up):
                    k = t // 2
                    if k <= 1:
                        return max(1.0 - d * k, 0.0)
                    return max(min(1.0, 1.0 - d + u) - d * (k - 2), 0.0)
                fams.append(asp)
        for delta in (0.10, 0.20):              # win-stay-lose-shift against a non-conceder
            fams.append(lambda t, d=delta, o=off: max(1.0 - d * math.ceil(((t - o) // 2) / 2.0), 0.0))
        return fams

    def _fit(self, opp, times, fams):
        """Integer reservations r with round_own(E f(t) + r (1 - f(t))) == offer at every observed
        turn, for some shape f. Returns (rmin, rmax, found)."""
        n = self.n
        opp_seller = not self.seller
        E = float(self.hi if opp_seller else self.lo)
        rmin = np.full(n, 10 ** 9, np.int64)
        rmax = np.full(n, -10 ** 9, np.int64)
        found = np.zeros(n, bool)
        cols = list(enumerate(times))
        for f in fams:
            fv = [f(t) for _, t in cols]
            inf = [i for i, v in enumerate(fv) if v < 1.0 - 1e-12]
            if not inf:
                continue
            il = inf[-1]
            g = 1.0 - fv[il]
            x = opp[:, cols[il][0]].astype(np.float64)
            if opp_seller:
                base = np.floor((x - E * fv[il]) / g + 1e-7).astype(np.int64)
                cands = [base - d for d in range(6)]
            else:
                base = np.ceil((x - E * fv[il]) / g - 1e-7).astype(np.int64)
                cands = [base + d for d in range(6)]
            for r in cands:
                ok = (r >= self.lo) & (r <= self.hi)
                rf = r.astype(np.float64)
                for (j, _), v in zip(cols, fv):
                    if not ok.any():
                        break
                    xx = E * v + rf * (1.0 - v)
                    sn = np.where(np.abs(xx - np.round(xx)) < 1e-9, np.round(xx), xx)
                    if opp_seller:
                        pa, pb = np.ceil(xx), np.ceil(sn)
                    else:
                        pa, pb = np.floor(xx), np.floor(sn)
                    o = opp[:, j]
                    ok &= (pa.astype(np.int64) == o) | (pb.astype(np.int64) == o)
                rmin = np.where(ok, np.minimum(rmin, r), rmin)
                rmax = np.where(ok, np.maximum(rmax, r), rmax)
                found |= ok
        return rmin, rmax, found

    def _faratin_plan(self, opp, times, t):
        """Against an opponent whose offers fit ONE Faratin curve exactly (unique psi, reservations
        within 2 points): survival-discounted value of accepting its standing offer now versus
        offering its predicted counter at a later turn (AC_next accepts it). Returns (active,
        accept_now, offer_now_price, offer_now) where offer_now means 'offer the predicted
        counter of the next opponent turn now'."""
        n, T = self.n, self.config.T
        q = float(self.config.q)
        opp_seller = not self.seller
        E = float(self.hi if opp_seller else self.lo)
        fits = []
        for psi in PSIS:
            fam = [lambda tt, p=psi: 1.0 - (tt / (T - 1)) ** (1.0 / p)]
            rmin, rmax, found = self._fit(opp, times, fam)
            fits.append((psi, rmin, rmax, found & ((rmax - rmin) <= 2)))
        nfit = sum(f[3].astype(np.int64) for f in fits)
        active = nfit == 1
        best_val = np.full(n, -np.inf)
        best_tau = np.full(n, -1, np.int64)
        best_price = np.zeros(n, np.int64)
        for psi, rmin, rmax, ok in fits:
            r = (rmax if opp_seller else rmin).astype(np.float64)
            use = active & ok
            for tau in range(t + 1, T, 2):
                frac = (tau / (T - 1)) ** (1.0 / psi)
                x = E + (r - E) * frac
                pred = (np.ceil(x) if opp_seller else np.floor(x)).astype(np.int64)
                val = (1.0 - q) ** (tau - t) * self._surplus(pred)
                if opp_seller and tau == T - 1:
                    pass
                better = use & self._ir(pred) & (val > best_val)
                best_val = np.where(better, val, best_val)
                best_tau = np.where(better, tau, best_tau)
                best_price = np.where(better, pred, best_price)
            if opp_seller:   # buyer: last-offer TIOLI at its target, accepted at the final response
                val = (1.0 - q) ** (T - t) * self._surplus(r)
                rr = r.astype(np.int64)
                better = use & self._ir(rr) & (val > best_val)
                best_val = np.where(better, val, best_val)
                best_tau = np.where(better, T, best_tau)
                best_price = np.where(better, rr, best_price)
        return active, best_val, best_tau, best_price

    def _steps_fit(self, opp):
        """Seller offers r + y (hi - r) with y = 1 - k delta, k a non-decreasing integer path that
        grows by 0 or 1 per offer (win-stay lose-shift with any CONCEDE/HOLD order), delta in
        {0.1, 0.2}. Returns (rmax, found) over all consistent (delta, integer r)."""
        n, m = opp.shape
        hi = float(self.hi)
        rmax = np.full(n, -10 ** 9, np.int64)
        found = np.zeros(n, bool)
        if m < 3:
            return rmax, found
        x = opp.astype(np.float64)
        start = opp[:, 0] == self.hi
        moved = opp[:, 1:] < opp[:, :-1]
        has = moved.any(axis=1)
        i1 = np.argmax(moved, axis=1) + 1                   # first concession: k = 1 there
        a1 = x[np.arange(n), i1]
        for delta in (0.10, 0.20):
            r_hi = np.floor(hi - (hi - a1) / delta + 1e-7)     # R >= (hi - a1)/delta
            for d in range(0, int(round(1.0 / delta)) + 2):
                r = r_hi - d
                R = hi - r
                ok = start & has & (r >= self.lo) & (R > 0)
                kprev = np.zeros(n)
                for i in range(1, m):
                    if not ok.any():
                        break
                    kk = np.round((hi - x[:, i]) / np.maximum(delta * R, 1e-9))
                    y = 1.0 - kk * delta
                    pv = r + y * R
                    pv = np.where(np.abs(pv - np.round(pv)) < 1e-9, np.round(pv), pv)
                    ok &= (np.ceil(pv) == x[:, i]) & (kk >= kprev) & (kk <= kprev + 1) & (y >= -1e-9)
                    kprev = kk
                ri = r.astype(np.int64)
                rmax = np.where(ok, np.maximum(rmax, ri), rmax)
                found |= ok
        return rmax, found

    def _posted_price(self):
        """Buyer's optimal take-it-or-leave-it bid against the public cost prior."""
        cfg = self.config
        prices = np.arange(cfg.price_min, cfg.price_max + 1, dtype=np.float64)
        pts = np.asarray(cfg.cost_grid, np.float64)
        acc = (pts[None, :] <= prices[:, None]).mean(axis=1)
        v = self.value.astype(np.float64)
        obj = (v[:, None] - prices[None, :]) * acc[None, :]
        obj = np.where(prices[None, :] <= np.floor(v)[:, None], obj, -np.inf)
        return prices[np.argmax(obj, axis=1)].astype(np.int64)

    def _stuck(self, opp, m, mask_fn, need):
        if m < need:
            return np.zeros(self.n, bool)
        last = opp[:, -1]
        same = np.ones(self.n, bool)
        for d in range(2, need + 1):
            same &= opp[:, -d] == last
        return same & mask_fn(last)

    def _wsls_seller(self, opp, m):
        n = self.n
        if m < 3:
            return np.zeros(n, bool)
        e = opp[:, 0]
        step = e - opp[:, 1]
        ok = (e == self.hi) & (step > 0)
        for i in range(1, m):
            if i % 2 == 0:
                ok &= opp[:, i] == opp[:, i - 1]
            else:
                ok &= np.abs((opp[:, i - 1] - opp[:, i]) - step) <= 1
        return ok

    def _splitter(self, opp, own, m):
        """Opponent offers = round_own(midpoint of its previous offer and my standing offer),
        from its extreme price, until it sticks at its reservation. Returns (consistent so far
        and following, consistent so far and capped at the last offer)."""
        n = self.n
        if m < 2:
            return np.zeros(n, bool), np.zeros(n, bool)
        opp_seller = not self.seller
        ok = opp[:, 0] == (self.hi if opp_seller else self.lo)
        follow = np.zeros(n, bool)
        capped = np.zeros(n, bool)
        for j in range(1, m):
            mine = own[:, j - 1] if opp_seller else own[:, j]   # my offer the opponent answered
            mid2 = opp[:, j - 1] + mine
            mid = (mid2 + 1) // 2 if opp_seller else mid2 // 2
            x = opp[:, j]
            if j < m - 1:
                ok &= x == mid
            else:
                follow = ok & (x == mid)
                if m >= 3:   # at least one confirmed midpoint step before the last offer
                    prev = opp[:, j - 1]
                    if opp_seller:
                        capped = ok & (x > mid) & (x <= prev)
                    else:
                        capped = ok & (x < mid) & (x >= prev)
        return follow, capped

    # ------------------------------------------------------------------ act
    def act(self, obs):
        n, t = self.n, obs.t
        b = obs.standing
        if obs.final_response:
            acc = (b != NO_PRICE) & self._ir(b) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        opp = offers_by(opponent_role(self.role), obs.offers, t)
        own = offers_by(self.role, obs.offers, t)
        m = opp.shape[1]
        k = self.k
        self.k += 1
        if self.seller:
            offer, acc = self._act_seller(obs, opp, own, m, k)
        else:
            offer, acc = self._act_buyer(obs, opp, own, m, k)
        acc = acc & (b != NO_PRICE) & self._ir(b) & ~self.hopeless
        if t == 0:
            acc = np.zeros(n, bool)
        offer = self._clip_ir(offer)
        return make_actions(offer, accept=acc, walk=self.hopeless)

    # ------------------------------------------------------------------ seller
    def _act_seller(self, obs, opp, own, m, k):
        n, t, T = self.n, obs.t, self.config.T
        hi = np.full(n, self.hi, np.int64)
        if t == 0:
            return hi, np.zeros(n, bool)
        b = obs.standing.astype(np.int64)
        thr = self.lo + self.serious * self.width
        if m == 1:
            self.mode = np.where(b >= thr, 1, 2)
        if self.s_probe > 0 and t == self.s_probe_t + 2 and m >= 2:
            jump = (b - opp[:, -2]) >= self.probe_jump * self.unit
            self.mode = np.where(self.probed & (self.mode == 2) & (b >= thr) & jump, 1, self.mode)
        surplus = self._surplus(b)
        j = k - 1
        self.mode = np.ones(n, np.int64)        # H3: frozen at FAST
        stuck = np.zeros(n, bool)               # H3: no opponent-conditioned non-mover acceptance
        # FAST
        acc_f = surplus >= max(self._idx(self.s_acc, j), self.fast_min) * self.unit
        ask_f = np.ceil(b + self._idx(self.s_gap, j) * self.unit).astype(np.int64)
        if self.clip_pad > 0:
            ask_f = np.maximum(ask_f, self.res + int(round(self.clip_pad * self.unit)))
        # HOLD
        ask_h = hi.copy()
        if self.s_probe > 0 and t == self.s_probe_t:
            zero = (opp == self.lo).all(axis=1) & (self.mode == 2)
            self.probed = zero
            ask_h = np.where(zero, int(round(self.lo + self.s_probe * self.width)), ask_h)
        times = list(range(1, t, 2))
        if self.lin_s_t > 0 and t in (self.lin_s_t, self.lin_s_t + 2) and m >= 2:
            lin = [lambda tt: 1.0 - tt / (T - 1)]
            rmin, rmax, found = self._fit(opp, times, lin)
            good = found & (self.mode == 2) & ((rmax - rmin) <= self.lin_width * self.unit) & (rmin > self.res)
            if t == self.lin_s_t:
                self.lin_asked = good
                self.lin_val = np.where(good, rmin, 0)
                ask_h = np.where(good, rmin, ask_h)
            else:   # second, deeper probe for optimal-stopping acceptors
                deeper = np.floor(rmin - self.lin_os * (rmin - self.lo)).astype(np.int64)
                go = good & self.lin_asked & (deeper > self.res)
                ask_h = np.where(go, deeper, ask_h)
        if self.preempt and t == T - 2 and m >= 2:
            fams = self._families(False) if self.curves else \
                [lambda tt, p=p: 1.0 - (tt / (T - 1)) ** (1.0 / p) for p in PSIS]
            rmin, rmax, found = self._fit(opp, times, fams)
            exact = found & (rmin == rmax) & (rmin > self.res) & (self.mode == 2)
            ask_h = np.where(exact, rmin, ask_h)
        acc_h = b >= ask_h
        ask = np.where(self.mode == 1, ask_f, ask_h)
        acc = np.where(self.mode == 1, acc_f, acc_h) | stuck | (b >= ask)
        if self.planner and m >= 2:
            active, bval, btau, bprice = self._faratin_plan(opp, times, t)
            # keep the lenient-acceptor probes of the linear branch (naive, OS)
            keep = (t in (self.lin_s_t, self.lin_s_t + 2)) & (ask_h < self.hi) & (self.mode == 2)
            active &= ~keep
            now = self._surplus(b)
            acc_p = active & (now >= bval)
            ask_p = np.where(btau == t + 1, bprice, hi)
            ask = np.where(active, ask_p, ask)
            acc = np.where(active, acc_p, acc)
        if self.split and m >= 2:
            follow, capped = self._splitter(opp, own, m)
            ask = np.where(follow, hi, ask)
            acc = np.where(follow, False, acc) | capped
        if self.wsls_bait and m >= 2:
            ask, acc = self._wsls_bait(opp, b, t, ask, acc)
        if self.gd_ask > 0 and t == self.gd_t and m >= 2:
            # belief-based bidder (Gjerstad-Dickhaut): first bid ~ r/2, then creeps up by 1-2 points
            b1 = opp[:, 0]
            creep = (opp[:, 1] - b1 >= 1) & (opp[:, 1] - b1 <= 2) & (b1 >= self.lo + 0.1 * self.width)
            target = np.floor(self.lo + self.gd_ask * 2.0 * (b1 - self.lo)).astype(np.int64)
            go = creep & (target > self.res) & (target > b)
            ask = np.where(go, target, ask)
            acc = np.where(go, False, acc)
        if self.retract and m >= 2:
            retr = (np.diff(opp, axis=1) <= -5.0 * self.unit).any(axis=1)
            mb = opp.max(axis=1)
            go = retr & (mb > self.res)
            ask = np.where(go, mb, ask)
            acc = np.where(go, b >= mb, acc)
        return ask, acc

    def _wsls_bait(self, opp, b, t, ask, acc):
        """Win-stay lose-shift buyer (delta 0.1): bids lo, then floor(0.1 j r) after its j-th
        CONCEDE. Every ask inside its range that is at least 1 point below my previous ask is a
        'win' for it, so it repeats CONCEDE each turn. Plan the turn to ask its predicted bid."""
        n, T = self.n, self.config.T
        q = float(self.config.q)
        m = opp.shape[1]
        lo = float(self.lo)
        if m == 2:
            b3 = opp[:, 1].astype(np.float64)
            start = (opp[:, 0] == self.lo) & (opp[:, 1] > self.lo) & (opp[:, 1] <= self.lo + 0.1 * self.width) \
                & (self.mode == 2)
            r_lo = np.ceil(lo + (b3 - lo) / 0.1 - 1e-9)
            first = np.floor(r_lo - 1).astype(np.int64)
            start &= first > self.res
            self.bait = start
            self.bait_ask = np.where(start, first, 0)
            return np.where(start, first, ask), np.where(start, False, acc)
        # consistency: bid j (j = 1 .. m-1) == lo + floor(0.1 j (r - lo)) under continued CONCEDE
        r_lo = np.full(n, -np.inf)
        r_hi = np.full(n, np.inf)
        for j in range(1, m):
            bj = opp[:, j].astype(np.float64) - lo
            r_lo = np.maximum(r_lo, lo + bj / (0.1 * j))
            r_hi = np.minimum(r_hi, lo + (bj + 1.0) / (0.1 * j))
        rl = np.ceil(r_lo - 1e-9)
        ok = self.bait & (rl < r_hi - 1e-9) & (opp[:, 0] == self.lo)
        self.bait = ok
        if not ok.any():
            return ask, acc
        best_val = np.full(n, -np.inf)
        best_tau = np.full(n, -1, np.int64)
        best_p = np.zeros(n, np.int64)
        for tau in range(t + 1, T, 2):
            jj = (tau - 1) // 2
            pred = (lo + np.floor(0.1 * jj * (rl - lo) + 1e-9)).astype(np.int64)
            val = (1.0 - q) ** (tau - t) * self._surplus(pred)
            better = ok & (pred >= self.res) & (val > best_val)
            best_val = np.where(better, val, best_val)
            best_tau = np.where(better, tau, best_tau)
            best_p = np.where(better, pred, best_p)
        now = self._surplus(b)
        acc_w = ok & (now >= best_val)
        nxt = (lo + np.floor(0.1 * ((t + 1) // 2) * (rl - lo) + 1e-9)).astype(np.int64)
        bait = np.maximum(self.bait_ask - 1, nxt + 1)
        ask_w = np.where(best_tau == t + 1, best_p, bait)
        self.bait_ask = np.where(ok, ask_w, self.bait_ask)
        ask = np.where(ok, ask_w, ask)
        acc = np.where(ok, acc_w, acc)
        return ask, acc

    # ------------------------------------------------------------------ buyer
    def _act_buyer(self, obs, opp, own, m, k):
        n, t, T = self.n, obs.t, self.config.T
        lo = np.full(n, self.lo, np.int64)
        a = obs.standing.astype(np.int64)
        if m == 1:
            self.mode = np.where(opp[:, 0] < self.hi, 1, 0)
            acc0 = (opp[:, 0] < self.hi) & (self._surplus(a) >= self.b_open_acc * self.unit)
            return lo, acc0
        if m == 2:
            moved = (opp[:, 0] - opp[:, 1]) >= self.fast_concede * self.unit
            undecided = np.where((self.mode == 1) | moved, 1, 2)
            if self.b_probe2 > 0:
                p2 = undecided == 2
                if not self.probe2_flat:
                    p2 &= opp[:, 1] != opp[:, 0]
                undecided = np.where(p2, 3, undecided)
            self.mode = undecided
        elif m == 3:
            moved = (opp[:, 1] - opp[:, 2]) >= self.fast_concede * self.unit
            self.mode = np.where(self.mode == 3, np.where(moved, 1, 2), self.mode)
        surplus = self._surplus(a)
        j = k - 1
        self.mode = np.ones(n, np.int64)        # H3: frozen at FAST
        stuck = np.zeros(n, bool)               # H3: no opponent-conditioned non-mover acceptance
        # FAST
        acc_f = surplus >= max(self._idx(self.b_acc, j), self.fast_min) * self.unit
        bid_f = np.floor(a - self._idx(self.b_gap, j) * self.unit).astype(np.int64)
        if self.clip_pad > 0:
            bid_f = np.minimum(bid_f, self.res - int(round(self.clip_pad * self.unit)))
        # HOLD
        bid_h = lo.copy()
        times = list(range(0, t, 2))
        if self.lin_b_t > 0 and t in (self.lin_b_t, self.lin_b_t + 2) and m >= 2:
            lin = [lambda tt: 1.0 - tt / (T - 1)]
            rmin, rmax, found = self._fit(opp, times, lin)
            good = found & (self.mode == 2) & ((rmax - rmin) <= self.lin_width * self.unit) \
                & (rmax < self.res) & (opp[:, -1] < opp[:, 0])
            if t == self.lin_b_t:
                self.lin_asked = good
                bid_h = np.where(good, rmax, bid_h)
            else:
                deeper = np.ceil(rmax + self.lin_os * (self.hi - rmax)).astype(np.int64)
                go = good & self.lin_asked & (deeper < self.res)
                bid_h = np.where(go, deeper, bid_h)
        if t == T - 1:
            pp = self._posted_price()
            fams = self._families(True) if self.curves else \
                [lambda tt, p=p: 1.0 - (tt / (T - 1)) ** (1.0 / p) for p in PSIS]
            rmin, rmax, found = self._fit(opp, times, fams)
            if self.curves:
                srmax, sfound = self._steps_fit(opp)
                rmax = np.where(sfound & ~found, srmax, np.where(sfound, np.maximum(rmax, srmax), rmax))
                found |= sfound
            use = found & (rmax <= self.res) & (rmax >= self.lo)
            tioli = np.where(use, rmax, pp)
            bid_h = np.minimum(tioli, a)
        acc_h = a <= bid_h
        bid_p = np.floor(self.b_probe2 * self.value).astype(np.int64)
        bid = np.where(self.mode == 1, bid_f, np.where(self.mode == 3, bid_p, bid_h))
        acc = np.where(self.mode == 1, acc_f, acc_h) | stuck | (a <= bid)
        if self.planner and m >= 3:
            active, bval, btau, bprice = self._faratin_plan(opp, times, t)
            active &= opp[:, -1] < opp[:, 0]          # only sellers that have started to concede
            keep = (t in (self.lin_b_t, self.lin_b_t + 2)) & (bid_h > self.lo) & (self.mode == 2)
            active &= ~keep
            now = self._surplus(a)
            acc_p = active & (now >= bval)
            bid_p2 = np.where((btau == t + 1) | ((btau == T) & (t == T - 1)), bprice, lo)
            bid = np.where(active, bid_p2, bid)
            acc = np.where(active, acc_p, acc)
        if self.split and m >= 2:
            follow, capped = self._splitter(opp, own, m)
            bid = np.where(follow, lo, bid)
            acc = np.where(follow, False, acc) | capped
        if self.b_clip > 0 and m == 2:   # sub-ceiling opening, big first concession: likely at its cost floor
            clip = (opp[:, 0] < self.hi) & (opp[:, 1] <= self.b_clip * opp[:, 0])
            acc = acc | clip
        if self.retract and m >= 2:
            retr = (np.diff(opp, axis=1) >= 5.0 * self.unit).any(axis=1)
            ma = opp.min(axis=1)
            go = retr & (ma < self.res)
            bid = np.where(go, ma, bid)
            acc = np.where(go, a <= ma, acc)
        if m == 2 and (self.gd_bid > 0 or self.tft_bid > 0):
            a0, a2 = opp[:, 0].astype(np.float64), opp[:, 1].astype(np.float64)
            W, L0 = self.width, float(self.lo)
            if self.gd_bid > 0:
                # posted-price opening a0 = (hi + r)/2, creeping down 1-2 points after a rejection; it accepts
                # a bid whose gain is >= 0.95 x its maximal expected gain ~ (hi - a0)^2 / W
                creep = (opp[:, 0] < self.hi) & (a0 - a2 >= 1) & (a0 - a2 <= 2 * self.unit + 1e-9)
                r_hat = 2.0 * a0 - self.hi
                thr = r_hat + 0.95 * (self.hi - a0) ** 2 / W + self.gd_bid * self.unit
                gb = np.ceil(thr).astype(np.int64)
                go = creep & (gb < opp[:, 1]) & (gb < self.res) & (gb >= self.lo)
                bid = np.where(go, gb, bid)
                acc = np.where(go, False, acc)
            if self.tft_bid > 0:
                tft = (opp[:, 0] == self.hi) & (opp[:, 1] == self.hi - int(round(5 * self.unit)))
                tb = np.full(self.n, int(round(L0 + self.tft_bid * W)), np.int64)
                go = tft & (tb < self.res)
                bid = np.where(go, tb, bid)
                acc = np.where(go, False, acc)
        return bid, acc
