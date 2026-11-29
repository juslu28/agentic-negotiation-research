"""w4 ProbeA (generation 0 submission): probe-and-pounce delegate = ProbeV1 with tuned defaults.

Ideas (records.md): 1 (probe-then-TIOLI), 3 (pre-emptive ask), 8 (accept non-movers),
9-11 (fast close vs human-like opponents, anchoring, lowball probe), 16 (routing).

Per match the delegate is in one of two modes, decided from the opponent's first moves:

* FAST: the opponent makes serious early offers (seller role: the buyer's first bid is at
  least ``serious`` of the price range; buyer role: the seller opened below the price
  ceiling or conceded at least ``fast_concede`` points in its first counter). Close
  quickly: accept when the surplus on the table is at least a turn-dependent threshold,
  otherwise counter a small gap away from the opponent's standing offer.
* HOLD: the opponent sits near its extreme price (Boulware, D, TFT, ...). Hold the own
  extreme (seller) or bid price_min (buyer); invert the opponent's concession path to a
  Faratin curve; buyer: take-it-or-leave-it at T-1 at the inferred reservation (fallback:
  optimal posted price); seller: pre-emptively ask the buyer's predicted last bid at T-2.

An opponent that repeats a serious offer (non-mover) is taken up at once if IR. The final
response accepts any IR offer. Uses only public parameters, its own value and the offer
record; deterministic.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

PSIS = (0.2, 1.0, 5.0)


class ProbeA(Strategy):
    name = "w4_probe_a"

    def __init__(self, serious: float = 0.10,
                 s_acc=(60.0, 25.0, 10.0, 0.0), s_gap=(30.0, 12.0, 6.0, 3.0),
                 b_acc=(25.0, 12.0, 6.0, 0.0), b_gap=(25.0, 10.0, 5.0, 2.0),
                 fast_concede: float = 12.0, preempt: bool = True, stuck_min: int = 3,
                 s_probe: float = 0.5, b_probe2: float = 0.5, stuck_min_b: int = 2,
                 stuck_b_max: float = 0.88, probe_jump: float = 15.0, s_probe_t: int = 6):
        self.serious = float(serious)
        self.s_acc = tuple(float(x) for x in s_acc)
        self.s_gap = tuple(float(x) for x in s_gap)
        self.b_acc = tuple(float(x) for x in b_acc)
        self.b_gap = tuple(float(x) for x in b_gap)
        self.fast_concede = float(fast_concede)
        self.preempt = bool(preempt)
        self.stuck_min = int(stuck_min)
        self.s_probe = float(s_probe)        # seller HOLD: ask this fraction of the range at t = 2 (0: off)
        self.b_probe2 = float(b_probe2)      # buyer: bid this fraction of v at t = 3 if the seller has not moved
        self.stuck_min_b = int(stuck_min_b)  # buyer: repeats of a serious ask that count as a non-mover
        self.stuck_b_max = float(stuck_b_max)  # buyer: ... only for asks below this fraction of the range
        self.probe_jump = float(probe_jump)  # seller: a bid jump after the probe that routes to FAST
        self.s_probe_t = int(s_probe_t)      # seller: probe zero-bidders at this turn (all bids == price_min)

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
        self.probed = np.zeros(self.n, bool)             # seller: zero-bidder probed with a mid-range ask
        self.k = 0                                       # own offer turns so far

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

    def _curve_candidates(self, opp, times):
        """Integer concession targets r consistent with EVERY observed opponent offer under a
        Faratin curve from the opponent's extreme price, for some psi in PSIS.
        Returns (r_min, r_max, found) over all fitting (psi, r)."""
        T = self.config.T
        opp_seller = not self.seller
        a0 = float(self.hi if opp_seller else self.lo)
        n = self.n
        rmin = np.full(n, 10 ** 9, np.int64)
        rmax = np.full(n, -10 ** 9, np.int64)
        found = np.zeros(n, bool)
        cols = [(j, t) for j, t in enumerate(times) if t >= 2]
        if not cols:
            return rmin, rmax, found
        jl, tl = cols[-1]
        xl = opp[:, jl].astype(np.float64)
        for psi in PSIS:
            fl = (tl / (T - 1)) ** (1.0 / psi)
            if opp_seller:   # x = ceil(a0 + (r - a0) f): r <= a0 - (a0 - x)/f
                base = np.floor(a0 - (a0 - xl) / fl + 1e-7).astype(np.int64)
                cands = [base - d for d in range(0, 4)]
            else:            # x = floor(a0 + (r - a0) f): r >= a0 + (x - a0)/f
                base = np.ceil(a0 + (xl - a0) / fl - 1e-7).astype(np.int64)
                cands = [base + d for d in range(0, 4)]
            for r in cands:
                ok = (r >= self.lo) & (r <= self.hi)
                for j, t in cols:
                    f = (t / (T - 1)) ** (1.0 / psi)
                    x = a0 + (r.astype(np.float64) - a0) * f
                    pred = np.ceil(x) if opp_seller else np.floor(x)
                    ok &= pred.astype(np.int64) == opp[:, j]
                rmin = np.where(ok, np.minimum(rmin, r), rmin)
                rmax = np.where(ok, np.maximum(rmax, r), rmax)
                found |= ok
        return rmin, rmax, found

    def _wsls_seller(self, opp, m):
        """Seller offers e, x1, x1, x2, x2, ... (win-stay lose-shift against a non-mover):
        CONCEDE steps of equal size alternating with HOLD repeats."""
        n = self.n
        if m < 3:
            return np.zeros(n, bool)
        e = opp[:, 0]
        step = e - opp[:, 1]
        ok = (e == self.hi) & (step > 0)
        for i in range(1, m):
            if i % 2 == 0:      # HOLD repeat of the previous offer
                ok &= opp[:, i] == opp[:, i - 1]
            else:               # CONCEDE by the same step (+-1 for rounding)
                ok &= np.abs((opp[:, i - 1] - opp[:, i]) - step) <= 1
        return ok

    def _wsls_reservation(self, opp, m):
        """Reservation implied by a WSLS seller path: its offer is r + y (hi - r) with y = 1 - 0.1 j
        after j CONCEDE moves; r = (x - hi*y)/(1 - y), rounded up (safe for acceptance)."""
        ok = self._wsls_seller(opp, m)
        j = (m - 1 + 1) // 2                      # CONCEDE moves made so far (offers at 1, 3, 5, ...)
        y = max(1.0 - 0.1 * j, 0.0)
        x = opp[:, -1].astype(np.float64)
        if y >= 1.0:
            return np.zeros(self.n, bool), np.zeros(self.n, np.int64)
        r = (x - self.hi * y) / (1.0 - y)
        return ok, np.ceil(r - 1e-9).astype(np.int64)

    def _posted_price(self):
        """Buyer's optimal take-it-or-leave-it bid against the public cost prior."""
        cfg = self.config
        prices = np.arange(cfg.price_min, cfg.price_max + 1, dtype=np.float64)
        pts = np.asarray(cfg.cost_grid, np.float64)
        acc = (pts[None, :] <= prices[:, None]).mean(axis=1)            # P(c <= p)
        v = self.value.astype(np.float64)
        obj = (v[:, None] - prices[None, :]) * acc[None, :]
        obj = np.where(prices[None, :] <= np.floor(v)[:, None], obj, -np.inf)
        idx = np.argmax(obj, axis=1)
        return prices[idx].astype(np.int64)

    def _stuck(self, opp, m, serious_mask_fn, need=None):
        need = self.stuck_min if need is None else need
        if m < need:
            return np.zeros(self.n, bool)
        last = opp[:, -1]
        same = np.ones(self.n, bool)
        for d in range(2, need + 1):
            same &= opp[:, -d] == last
        return same & serious_mask_fn(last)

    # ------------------------------------------------------------------ act
    def act(self, obs):
        n, t = self.n, obs.t
        b = obs.standing
        if obs.final_response:
            acc = (b != NO_PRICE) & self._ir(b) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        opp = offers_by(opponent_role(self.role), obs.offers, t)      # [n, m]
        m = opp.shape[1]
        k = self.k
        self.k += 1
        if self.seller:
            offer, acc = self._act_seller(obs, opp, m, k)
        else:
            offer, acc = self._act_buyer(obs, opp, m, k)
        acc = acc & (b != NO_PRICE) & self._ir(b) & ~self.hopeless
        if t == 0:
            acc = np.zeros(n, bool)
        offer = self._clip_ir(offer)
        return make_actions(offer, accept=acc, walk=self.hopeless)

    # ------------------------------------------------------------------ seller
    def _act_seller(self, obs, opp, m, k):
        n, t, T = self.n, obs.t, self.config.T
        hi = np.full(n, self.hi, np.int64)
        if t == 0:
            return hi, np.zeros(n, bool)
        b = obs.standing.astype(np.int64)
        thr = self.lo + self.serious * self.width
        if m == 1:   # first bid seen: route
            self.mode = np.where(b >= thr, 1, 2)
        if self.s_probe > 0 and t == self.s_probe_t + 2 and m >= 2:   # answered the probe (TFT, mirrors)
            jump = (b - opp[:, -2]) >= self.probe_jump * self.unit
            self.mode = np.where(self.probed & (self.mode == 2) & (b >= thr) & jump, 1, self.mode)
        surplus = self._surplus(b)
        j = k - 1                                  # fast-mode step index (0 at t = 2)
        stuck = self._stuck(opp, m, lambda x: x >= thr)
        # FAST
        acc_f = surplus >= self._idx(self.s_acc, j) * self.unit
        ask_f = np.ceil(b + self._idx(self.s_gap, j) * self.unit).astype(np.int64)
        # HOLD (with an optional one-off probe ask at t = 2 that mirror strategies follow)
        ask_h = hi.copy()
        if self.s_probe > 0 and t == self.s_probe_t:
            zero = (opp == self.lo).all(axis=1) & (self.mode == 2)
            self.probed = zero
            ask_h = np.where(zero, int(round(self.lo + self.s_probe * self.width)), ask_h)
        if self.preempt and t == T - 2 and m >= 2:
            rmin, rmax, found = self._curve_candidates(opp, list(range(1, t, 2)))
            exact = found & (rmin == rmax) & (rmin > self.res)
            ask_h = np.where(exact, rmin, hi)
        acc_h = b >= ask_h
        ask = np.where(self.mode == 1, ask_f, ask_h)
        acc = np.where(self.mode == 1, acc_f, acc_h) | stuck | (b >= ask)
        return ask, acc

    # ------------------------------------------------------------------ buyer
    def _act_buyer(self, obs, opp, m, k):
        n, t, T = self.n, obs.t, self.config.T
        lo = np.full(n, self.lo, np.int64)
        a = obs.standing.astype(np.int64)
        if m == 1:   # seller's opening seen (t = 1): lowball probe
            self.mode = np.where(opp[:, 0] < self.hi, 1, 0)
            return lo, np.zeros(n, bool)
        if m == 2:   # first counter seen (t = 3): route
            moved = (opp[:, 0] - opp[:, 1]) >= self.fast_concede * self.unit
            undecided = np.where((self.mode == 1) | moved, 1, 2)
            if self.b_probe2 > 0:      # unmoved sellers may be humans that insisted once: probe seriously
                undecided = np.where(undecided == 2, 3, undecided)
            self.mode = undecided
        elif m == 3:
            moved = (opp[:, 1] - opp[:, 2]) >= self.fast_concede * self.unit
            self.mode = np.where(self.mode == 3, np.where(moved, 1, 2), self.mode)
        surplus = self._surplus(a)
        j = k - 1                                  # 0 at t = 3
        stuck = self._stuck(opp, m, lambda x: x <= self.lo + self.stuck_b_max * self.width,
                            need=self.stuck_min_b)
        wsls = self._wsls_seller(opp, m)
        stuck &= ~wsls
        # FAST
        acc_f = surplus >= self._idx(self.b_acc, j) * self.unit
        bid_f = np.floor(a - self._idx(self.b_gap, j) * self.unit).astype(np.int64)
        # HOLD: bid the floor; TIOLI at T-1
        bid_h = lo.copy()
        if t == T - 1:
            rmin, rmax, found = self._curve_candidates(opp, list(range(0, t, 2)))
            pp = self._posted_price()
            use = found & (rmax <= self.res) & (rmax >= self.lo)
            tioli = np.where(use, rmax, pp)
            w_ok, w_r = self._wsls_reservation(opp, m)
            tioli = np.where(w_ok & (w_r <= self.res) & (w_r >= self.lo), w_r, tioli)
            bid_h = np.minimum(tioli, a)
        acc_h = a <= bid_h
        bid_p = np.floor(self.b_probe2 * self.value).astype(np.int64)
        bid = np.where(self.mode == 1, bid_f, np.where(self.mode == 3, bid_p, bid_h))
        acc = np.where(self.mode == 1, acc_f, acc_h) | stuck | (a <= bid)
        return bid, acc
