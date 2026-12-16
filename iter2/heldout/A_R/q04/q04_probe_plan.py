"""q04_probe_plan: spend the early rounds on a probe, then plan the last rounds backwards.

Reasoning. Early moves cost nothing by themselves, so they are used to learn which endgame is
being played. One small concession followed by one hold separates a counterpart who answers my
moves (it moves after my concession and stops when I stop) from one who follows the clock or does
not move at all.

Seller: top price, then one probe concession held for two asks. Against a mirroring buyer the last
two asks are planned from the deadline back: concede in two steps to just above the midpoint, so
that the buyer's matching steps bring its final bid to just below it (half the gap for a
point-for-point mirror, one third then one half for a proportional mirror). Against everyone else
it returns to the top price and makes its last ask just above a forecast of the buyer's final bid
(one concession to above the midpoint if the buyer never moved). At the final response it accepts
every price at or above cost.

Buyer: lowest price, then one probe raise held for two bids. If the seller mirrors and the
midpoint leaves a large enough gain, the fourth bid goes to just below the midpoint; a seller that
then concedes less than its rule implies has hit its floor, and the standing ask is accepted.
Otherwise it holds. The last turn is the ultimatum decision: accept the standing ask or name the
price that maximises expected surplus under a belief about the seller's floor."""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class ProbePlan(Strategy):
    name = "q04_probe_plan"

    def __init__(self, probe=0.06, raise_share=0.7, wc_ok=0.8, w_tail=0.1, h_flat=0.8, h_stop=0.6, skew=2.0, skew_far=6.0, e_cap=7.0,
                 rho_max=3.5, pred_margin=2, last_frac=0.2):
        self.probe = float(probe)
        self.raise_share = float(raise_share)
        self.wc_ok = float(wc_ok)          # weight of the fitted concession curve in the endgame belief
        self.w_tail = float(w_tail)        # weight of "the floor lies between the fit and the last ask"
        self.h_flat = float(h_flat)        # chance that a seller who never moved will not move at all
        self.h_stop = float(h_stop)        # chance that a seller who stopped conceding is at its floor
        self.skew = float(skew)            # how strongly a conceding seller's floor leans to its last ask
        self.skew_far = float(skew_far)    # the same when the fitted floor is above my value
        self.e_cap = float(e_cap)          # largest concession exponent taken seriously
        self.rho_max = float(rho_max)      # cap on the growth of the buyer's steps in the bid forecast
        self.pred_margin = int(pred_margin)
        self.last_frac = float(last_frac)  # smallest share of the remaining range kept in the last ask

    # ------------------------------------------------------------------ set-up
    def reset_match(self, info):
        super().reset_match(info)
        cfg = info.config
        self.T = int(cfg.T)
        self.pmin = int(cfg.price_min)
        self.pmax = int(cfg.price_max)
        g_lo = float(math.floor(min(cfg.seller_cost_grid)))
        g_hi = float(math.ceil(max(cfg.buyer_value_grid)))
        self.g_lo = float(min(max(g_lo, self.pmin), self.pmax))    # lowest possible cost
        self.g_hi = float(min(max(g_hi, self.pmin), self.pmax))    # highest possible value
        self.delta = max(1, int(round(self.probe * (self.pmax - self.pmin))))

    def start_game(self, start):
        super().start_game(start)
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > self.pmax) if self.seller else (self.res < self.pmin)
        self.at_floor = np.zeros(self.n, bool)      # endgame: the seller's last ask is its floor
        self.no_curve = np.zeros(self.n, bool)      # endgame: the seller's path is no time curve
        self.mirror = np.zeros(self.n, bool)
        self.mirror_abs = np.zeros(self.n, bool)
        self.gap0 = np.zeros(self.n, np.int64)
        self.went = np.zeros(self.n, bool)

    def act(self, obs):
        if self.seller:
            return self._seller(obs)
        return self._buyer(obs)

    # ------------------------------------------------------------------ seller
    def _seller(self, obs):
        n, t, T = self.n, obs.t, self.T
        res = self.res
        if obs.final_response:
            # Last node of the game: any price at or above cost beats no deal.
            acc = (obs.standing >= res) & (obs.standing != NO_PRICE) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        ks = T // 2                                  # number of asks in the game
        k = t // 2                                   # index of this ask
        bids = obs.offers[:, 1:t:2].astype(np.int64)
        ask = self._ask(obs, k, ks, bids)
        ask = np.clip(np.maximum(ask, res), self.pmin, self.pmax).astype(np.int64)
        acc = np.zeros(n, bool)
        if t >= 1:
            acc = (obs.standing >= ask) & (obs.standing >= res) & (obs.standing != NO_PRICE)
        return make_actions(ask, accept=acc, walk=self.hopeless)

    def _forecast(self, bids):
        """Forecast of the buyer's final bid from its last steps: (forecast + margin, rising, still)."""
        b_last = bids[:, -1]
        b_prev = bids[:, -2]
        still = b_last == b_prev
        rising = b_last > b_prev
        inc = (b_last - b_prev).astype(np.float64)
        if bids.shape[1] >= 3:
            inc_prev = (b_prev - bids[:, -3]).astype(np.float64)
            rho = np.where(inc_prev > 0, inc / np.maximum(inc_prev, 1.0), self.rho_max)
        else:
            rho = np.ones(self.n)
        rho = np.clip(rho, 0.0, self.rho_max)
        pred = np.ceil(b_last + rho * inc).astype(np.int64) + self.pred_margin
        return np.maximum(pred, b_last + 1), rising, still

    def _split_ask(self, b_last, ceiling):
        """Last ask against a buyer who stands still: just above the midpoint, never near cost."""
        mid = np.floor((b_last + ceiling) / 2.0).astype(np.int64) + 1
        keep = np.ceil(self.res + self.last_frac * (self.g_hi - self.res)).astype(np.int64)
        return np.minimum(ceiling, np.maximum(mid, keep))

    def _ask(self, obs, k, ks, bids):
        top = np.full(self.n, self.pmax, np.int64)
        if ks < 5:                                   # too short to probe: stonewall
            if k < ks - 1 or bids.shape[1] < 2:
                return top
            pred, rising, still = self._forecast(bids)
            ask = np.where(rising, np.minimum(top, pred), top)
            return np.where(still, self._split_ask(bids[:, -1], top), ask)
        probe_ask = np.maximum(top - self.delta, self.res)
        if k == 0:
            return top
        if k <= 2:
            return probe_ask
        if k == 3:
            b0, b1, b2 = bids[:, 0], bids[:, 1], bids[:, 2]
            d_eff = top - probe_ask
            self.mirror = (b1 > b0) & (b2 == b1) & (d_eff > 0) & (b2 < probe_ask)
            self.mirror_abs = self.mirror & ((b1 - b0) >= d_eff)
        own = obs.own_last.astype(np.int64)
        b_last = bids[:, -1]
        gap = np.maximum(own - b_last, 0)
        if k < ks - 2:                               # longer games: hold in the middle
            return np.where(self.mirror, own, top)
        if k == ks - 2:
            self.gap0 = gap
            total = np.maximum(np.ceil(gap / 2.0).astype(np.int64) - 1, 0)
            step = np.where(self.mirror_abs, total // 2, np.floor(gap / 3.0).astype(np.int64))
            return np.where(self.mirror, own - step, top)
        total = np.maximum(np.ceil(self.gap0 / 2.0).astype(np.int64) - 1, 0)
        step = np.where(self.mirror_abs, total - total // 2, np.floor(gap / 2.0).astype(np.int64))
        plan = np.maximum(own - step, b_last + 1)
        pred, rising, still = self._forecast(bids)
        other = np.where(rising, np.minimum(top, pred), top)
        other = np.where(still, self._split_ask(b_last, top), other)
        return np.where(self.mirror, plan, other)

    # ------------------------------------------------------------------ buyer
    def _buyer(self, obs):
        t, T = obs.t, self.T
        res = self.res
        if t >= T - 1:
            return self._ultimatum(obs)
        kb = T // 2                                  # number of bids; the last one is the ultimatum
        k = (t - 1) // 2
        asks = obs.offers[:, 0:t + 1:2].astype(np.float64)
        base = np.full(self.n, int(self.g_lo), np.int64)
        bid = self._bid(obs, k, kb, asks, base)
        bid = np.clip(np.minimum(bid, res), self.pmin, self.pmax).astype(np.int64)
        acc = (obs.standing <= bid) & (obs.standing != NO_PRICE) & (obs.standing <= res)
        return make_actions(bid, accept=acc, walk=self.hopeless)

    def _bid(self, obs, k, kb, asks, base):
        if kb < 5:
            return base
        probe_bid = np.minimum(base + self.delta, self.res)
        if k == 0:
            return base
        if k <= 2:
            return probe_bid
        if k == 3:
            a1, a2, a3 = asks[:, 1], asks[:, 2], asks[:, 3]
            self.mirror = (a2 < a1) & (a3 == a2) & (probe_bid > base) & (a3 > probe_bid)
            self.mirror_abs = self.mirror & ((a1 - a2) >= (probe_bid - base))
        own = obs.own_last.astype(np.int64)
        if k < kb - 2:
            return own
        s_last = asks[:, -1]
        m = np.ceil((own + s_last) / 2.0).astype(np.int64) - 1
        self.went = self.mirror & ((m + 2) <= self.raise_share * self.value) & (m > own)
        self.gap0 = (s_last - own).astype(np.int64)
        return np.where(self.went, m, own)

    def _ultimatum(self, obs):
        t = obs.t
        asks = obs.offers[:, 0:t:2].astype(np.float64)
        bids = obs.offers[:, 1:t:2].astype(np.float64)
        if asks.shape[1] >= 2 and bids.shape[1] >= 2:
            # A mirroring seller that concedes less than its rule implies has hit its floor.
            mine = bids[:, -1] - bids[:, -2]
            theirs = asks[:, -2] - asks[:, -1]
            gap_before = np.maximum(self.gap0.astype(np.float64), 1.0)
            due = np.where(self.mirror_abs, mine, mine / gap_before * (asks[:, -2] - bids[:, -1]))
            short = np.where(self.mirror_abs, theirs <= due - 1.0, theirs < due - 1.0)
            self.at_floor = self.went & short
            self.no_curve = self.went & ~self.at_floor
        return self._endgame(obs)

    def _floor_fit(self, asks):
        """Fit ask(t) = first - R * (t / (T - 1)) ** e to the asks, allowing for integer rounding.

        Returns (r_lo, r_hi, consistent): an interval for the floor first - R, and whether one
        exponent explains every ask of a monotone path that is still conceding."""
        n, k = asks.shape
        T = self.T
        s0 = asks[:, 0]
        d = s0[:, None] - asks
        mono = np.all(np.diff(asks, axis=1) <= 0, axis=1)
        conceding = asks[:, -1] < asks[:, -2]
        moving = (d[:, 1:k - 1] >= 1.0).sum(axis=1)
        dl = np.maximum(d[:, -1], 1.0)
        tau_last = (2.0 * (k - 1)) / (T - 1)
        e_lo = np.zeros(n)
        e_hi = np.full(n, self.e_cap)
        lo_p = e_lo
        for j in range(1, k - 1):
            lr = math.log((2.0 * j) / (T - 1) / tau_last)
            dj = d[:, j]
            lo_j = np.log(np.clip((dj + 1.0) / dl, 1e-9, 1.0)) / lr
            hi_j = np.where(dj >= 1.0,
                            np.log(np.clip(np.maximum(dj, 1e-9) / (dl + 1.0), 1e-9, 1.0)) / lr, self.e_cap)
            e_lo = np.maximum(e_lo, lo_j)
            e_hi = np.minimum(e_hi, hi_j)
            lo_p = lo_j
        consistent = mono & conceding & (moving >= 1) & (e_lo <= e_hi)
        e_lo = np.minimum(np.where(consistent, e_lo, lo_p), self.e_cap)
        e_hi = np.maximum(np.where(consistent, e_hi, self.e_cap), e_lo)
        r_hi = s0 - dl * tau_last ** (-e_lo)
        r_lo = s0 - (dl + 1.0) * tau_last ** (-e_hi)
        return r_lo, r_hi, consistent

    def _endgame(self, obs):
        """The buyer's last move: accept the standing ask or name the take-it-or-leave-it price that
        maximises expected surplus under a belief about the lowest price the seller will take."""
        n, t = self.n, obs.t
        v = self.value
        res = self.res
        asks = obs.offers[:, 0:t:2].astype(np.float64)
        k = asks.shape[1]
        s_last = asks[:, -1]
        s_low = asks.min(axis=1)
        P = np.arange(self.pmin, self.pmax + 1, dtype=np.float64)[None, :]
        # Prior part: the cost is uniform below both my value and the seller's lowest ask.
        U = np.maximum(np.minimum(res, s_low) - self.g_lo, 1.0)
        FU = np.clip((P - self.g_lo) / U[:, None], 0.0, 1.0)
        flat = asks.max(axis=1) == s_low
        conceding = np.zeros(n, bool)
        consistent = np.zeros(n, bool)
        FC = np.zeros_like(FU)
        if k >= 3:
            conceding = s_last < asks[:, -2]
            r_lo, r_hi, consistent = self._floor_fit(asks)
            consistent = consistent & ~self.no_curve & ~self.at_floor
            width = np.maximum(r_hi - r_lo, 0.0) + 1.0
            ramp = np.clip((P - r_lo[:, None] + 1.0) / width[:, None], 0.0, 1.0)
            tail = np.clip((P - r_hi[:, None]) / np.maximum(s_last - r_hi, 1.0)[:, None], 0.0, 1.0)
            FC = self.wc_ok * ramp + self.w_tail * tail
        elif k == 2:
            conceding = s_last < asks[:, 0]
        stopped = ~flat & ~conceding
        w_hard = np.where(flat, self.h_flat, np.where(stopped, self.h_stop, 0.0))
        w_hard = np.where(self.at_floor, 1.0, np.where(self.no_curve, 0.0, w_hard))
        lean = conceding & ~consistent & ~self.no_curve & ~self.at_floor
        FU = np.where(lean[:, None], FU ** self.skew, FU)
        if k >= 3:
            # The path points to a floor above my value: if a deal exists, the cost is just below it.
            FU = np.where((consistent & (r_lo > res))[:, None], FU ** self.skew_far, FU)
        w_unif = np.where(consistent, 1.0 - self.wc_ok - self.w_tail, 1.0 - w_hard)
        F = w_unif[:, None] * FU + np.where(consistent[:, None], FC, 0.0)
        feasible = (P <= res[:, None]) & (P < s_last[:, None])
        EU = np.where(feasible, (v[:, None] - P) * F, -1.0)
        j = np.argmax(EU, axis=1)
        eu = EU[np.arange(n), j]
        best = (self.pmin + j).astype(np.int64)
        can_acc = (s_last <= res) & (obs.standing != NO_PRICE)
        acc = can_acc & ((v - s_last) >= eu)
        best = np.clip(np.minimum(best, res), self.pmin, self.pmax)
        return make_actions(best, accept=acc, walk=self.hopeless)
