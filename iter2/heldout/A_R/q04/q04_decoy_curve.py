"""q04_decoy_curve: concede along a curve that points at a false floor.

Reasoning. A counterpart who plans its last move by extrapolating my concessions will aim its final
price at the floor my path points to. So the path is planned backwards from that inference: a
smooth, slow concession curve whose apparent floor is far from the true reservation, kept
consistent enough to be fitted, with the true reservation used only at the final node.

Seller: asks follow top - (top - decoy) * clock ** decoy_exp with decoy = cost + decoy_frac *
(highest value - cost). The last ask is never below a forecast of a climbing buyer's final bid. A
buyer whose steps copy my own concessions is recognised as a mirror and gets a last ask just above
the midpoint. At the final response it accepts every price at or above cost.

Buyer: bids follow the mirror-image curve towards a false budget, lowest cost + decoy_bid * (value
- lowest cost), and never rise above a running estimate of the seller's floor (so a bid is never
accepted at more than the ultimatum would have cost). The last turn is the ultimatum decision:
accept the standing ask or name the price that maximises expected surplus under a belief about the
seller's floor."""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class DecoyCurve(Strategy):
    name = "q04_decoy_curve"

    def __init__(self, decoy_frac=0.6, decoy_exp=3.0, decoy_bid=0.5, wc_ok=0.8, w_tail=0.1, h_flat=0.8, h_stop=0.6, skew=2.0, skew_far=6.0, e_cap=7.0,
                 rho_max=3.5, pred_margin=2, last_frac=0.2):
        self.decoy_frac = float(decoy_frac)
        self.decoy_exp = float(decoy_exp)
        self.decoy_bid = float(decoy_bid)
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

    def start_game(self, start):
        super().start_game(start)
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > self.pmax) if self.seller else (self.res < self.pmin)
        self.at_floor = np.zeros(self.n, bool)      # endgame: the seller's last ask is its floor
        self.no_curve = np.zeros(self.n, bool)      # endgame: the seller's path is no time curve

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
        t, T = obs.t, self.T
        decoy = self.res + self.decoy_frac * (self.g_hi - self.res)
        frac = (t / (T - 1)) ** self.decoy_exp
        ask = np.ceil(self.pmax + (decoy - self.pmax) * frac).astype(np.int64)
        if k < ks - 1 or bids.shape[1] < 2:
            return ask
        pred, rising, still = self._forecast(bids)
        ask = np.where(rising, np.maximum(ask, np.minimum(pred, self.pmax)), ask)
        own = obs.offers[:, 0:t:2].astype(np.float64)
        if own.shape[1] >= 3 and bids.shape[1] >= 3:
            # Does every step of the buyer copy my previous concession (in points or as a share)?
            m = min(own.shape[1], bids.shape[1])
            my_step = own[:, 0:m - 1] - own[:, 1:m]
            their_step = (bids[:, 1:m] - bids[:, 0:m - 1]).astype(np.float64)
            gap_before = np.maximum(own[:, 0:m - 1] - bids[:, 0:m - 1], 1.0)
            share = my_step / gap_before * (own[:, 1:m] - bids[:, 0:m - 1])
            same = np.all(np.abs(their_step - my_step) < 0.5, axis=1)
            prop = np.all(np.abs(their_step - share) <= 1.0, axis=1)
            mirror = (same | prop) & (my_step.sum(axis=1) >= 3.0) & (their_step.sum(axis=1) >= 2.0)
            last_own = own[:, -1].astype(np.int64)
            mid = np.floor((bids[:, -1] + last_own) / 2.0).astype(np.int64) + 1
            ask = np.where(mirror, np.minimum(mid, last_own), ask)
        return ask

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
        t, T = obs.t, self.T
        budget = self.g_lo + self.decoy_bid * (self.res - self.g_lo)
        frac = (t / (T - 1)) ** self.decoy_exp
        bid = np.floor(self.g_lo + (budget - self.g_lo) * frac).astype(np.int64)
        if asks.shape[1] >= 3:
            r_lo, r_hi, consistent = self._floor_fit(asks)
            cap = np.maximum(np.ceil(r_hi).astype(np.int64) - 1, base)
            bid = np.where(consistent, np.minimum(bid, cap), bid)
        return bid

    def _ultimatum(self, obs):
        t = obs.t
        asks = obs.offers[:, 0:t:2].astype(np.float64)
        bids = obs.offers[:, 1:t:2].astype(np.float64)
        if asks.shape[1] >= 4 and bids.shape[1] >= 3:
            # A seller whose steps copy my own raises follows me, not the clock: no curve to fit.
            m = min(asks.shape[1] - 1, bids.shape[1])
            my_step = bids[:, 1:m] - bids[:, 0:m - 1]
            their_step = asks[:, 1:m] - asks[:, 2:m + 1]
            gap_before = np.maximum(asks[:, 1:m] - bids[:, 0:m - 1], 1.0)
            share = my_step / gap_before * (asks[:, 1:m] - bids[:, 1:m])
            same = np.all(np.abs(their_step - my_step) < 0.5, axis=1)
            prop = np.all(np.abs(their_step - share) <= 1.0, axis=1)
            self.no_curve = (same | prop) & (my_step.sum(axis=1) >= 3.0)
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
