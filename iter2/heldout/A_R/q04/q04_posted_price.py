"""q04_posted_price: commit to one price from the first move and keep the last word.

Reasoning. A side that visibly never moves looks like a committed type, and a counterpart who
believes that should take the posted price whenever it leaves it a gain. The posted price is a
monopoly price against the public prior (a fixed share of the way from the own reservation to the
far end of the range), so it is worth holding even if the bluff is called.

Seller: posts ceil(cost + post_frac * (highest value - cost)) at every ask and accepts any bid at
or above it. Only at its last ask, and only against a buyer who never moved either, it makes one
concession to just above the midpoint. The commitment is a bluff at the very end: at the final
response it accepts every price at or above cost, because rejecting there can no longer pay.

Buyer: posts floor(lowest cost + post_bid * (value - lowest cost)) at every bid and accepts any ask
at or below it. At its last turn it uses the true take-it-or-leave-it move: accept the standing ask
or name the ultimatum that maximises expected surplus under a belief about the seller's floor
(rounded power-curve fit of the asks, point mass on the last ask for a seller who never moved or
stopped, otherwise the truncated public prior)."""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class PostedPrice(Strategy):
    name = "q04_posted_price"

    def __init__(self, post_frac=0.6, post_bid=0.25, wc_ok=0.8, w_tail=0.1, h_flat=0.8, h_stop=0.6, skew=2.0, skew_far=6.0, e_cap=7.0,
                 rho_max=3.5, pred_margin=2, last_frac=0.4):
        self.post_frac = float(post_frac)
        self.post_bid = float(post_bid)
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
        post = np.ceil(self.res + self.post_frac * (self.g_hi - self.res)).astype(np.int64)
        post = np.clip(post, self.pmin, self.pmax)
        if k < ks - 1 or bids.shape[1] < 2:
            return post
        pred, rising, still = self._forecast(bids)
        return np.where(still, self._split_ask(bids[:, -1], post), post)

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
        return np.floor(self.g_lo + self.post_bid * (self.res - self.g_lo)).astype(np.int64)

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

    def _ultimatum(self, obs):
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
