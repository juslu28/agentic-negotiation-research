"""Slow tide: the patient collector whose price drifts, slowly and on its own clock.

Persona: a patient collector with a clear walk-away point (the user's own cost or value), no hurry, happy
to wait for the other side to move, and never chasing a deal.

Seller. Opens at the top of the price range and then lets the ask drift down by a few points a turn, never
below 80% of the room between its cost and the top. The drift does not depend on the cost and it is not an
answer to the buyer: it is a steady line that tells a buyer who extrapolates it that the price ends high.
A buyer who answers the first two steps point for point is a matcher and is met in the middle (a third of
the gap, then half). A buyer who has barely moved gets one serious last ask halfway up the room. It sells
early only to a bid in the top 15% of its room, and at the final response takes any price above cost.

Buyer. Starts at the bottom, makes a small test raise, then lets the bid drift up one point a turn. It has
the last word: a time-driven ask curve is projected to the deadline and offered one point above the
projected floor; a seller who stopped moving has shown its floor and the standing ask is taken; a matcher
is drawn down by one large raise; otherwise the last bid is 55% of the buyer's value (a little above the
blind optimum, as a hedge against sellers who want a margin), unless the standing ask is a better sure
thing. It never bids or accepts above its value.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class SlowTide(Strategy):
    name = "q08_slow_tide"

    def __init__(self, probe1=0.05, probe2=0.10, open_ask=1.0, s_creep=0.03, last_ask=0.5, serious=1,
                 flat=0.1, theta=0.85, open_bid=0.0, creep=0.01, cap=0.45, pull_cap=0.7, early=0.12,
                 beta=0.55, eta=0.8, hard=0.8, stop_w=0.0, conf=0.95, margin=1, keep=0.8, inside=0.08):
        self.probe1 = float(probe1)      # first test concession (share of the price range)
        self.probe2 = float(probe2)      # second test concession, made only if the first was matched
        self.open_ask = float(open_ask)  # opening ask: share of the room between my cost and the top
        self.s_creep = float(s_creep)    # per-turn drift of the ask while waiting
        self.last_ask = float(last_ask)  # serious ask to a silent buyer (share of the room)
        self.serious = int(serious)      # how many of my last asks may be serious (0: never)
        self.flat = float(flat)          # a buyer is silent if it moved at most this share of the range
        self.theta = float(theta)        # sell early to a bid this high in my room
        self.open_bid = float(open_bid)  # opening bid (share of my value)
        self.creep = float(creep)        # per-turn drift of the bid while waiting
        self.cap = float(cap)            # bids before the last stay below this share of my value
        self.pull_cap = float(pull_cap)  # ... except when drawing a matcher down
        self.early = float(early)        # buy early at an ask this low (share of my value)
        self.beta = float(beta)          # blind last bid (share of my value)
        self.eta = float(eta)            # weight of a blind gamble against a sure deal
        self.hard = float(hard)          # belief that a seller who never moved will not take less
        self.stop_w = float(stop_w)      # weight of the gamble against a seller who stopped moving
        self.conf = float(conf)          # trust in a projected time curve
        self.margin = int(margin)        # points added to a projected floor
        self.keep = float(keep)          # the drifting ask never falls below this share of my room
        self.inside = float(inside)      # last bid this far inside my value when a curve ends above it

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.lo = int(cfg.price_min)
        self.hi = int(cfg.price_max)
        self.span = self.hi - self.lo
        # the highest price a buyer could pay and the lowest a seller could take (public grids)
        self.top = int(min(self.hi, np.ceil(cfg.value_grid.max())))
        self.bot = int(max(self.lo, np.floor(cfg.cost_grid.min())))
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > self.hi) if self.seller else (self.res < self.lo)
        self.d1 = max(1, int(round(self.probe1 * self.span)))
        self.d2 = max(2, int(round(self.probe2 * self.span)))
        self.flat_tol = max(1, int(round(self.flat * self.span)))

    @staticmethod
    def _matched(mine, theirs):
        """Their move answered mine almost point for point."""
        mine = mine.astype(np.float64)
        theirs = theirs.astype(np.float64)
        return (mine > 0) & (np.abs(theirs - mine) <= np.maximum(1.0, 0.35 * mine))

    def act(self, obs):
        if self.seller:
            return self._sell(obs)
        return self._buy(obs)

    # ------------------------------------------------------------------ seller
    def _sell(self, obs):
        n, T, t = self.n, self.config.T, obs.t
        res, hi = self.res, self.hi
        if obs.final_response:
            # the walk-away point is my cost: anything above it beats no deal
            acc = (obs.standing >= res) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        room = np.maximum(self.top - res, 0).astype(np.float64)
        floor_ask = np.minimum(res + 1, hi)
        K = T // 2
        j = t // 2
        drift = int(round(self.s_creep * self.span))
        asks = obs.offers[:, 0:t:2].astype(np.int64)        # my asks 0 .. j-1
        bids = obs.offers[:, 1:t:2].astype(np.int64)        # their bids 0 .. j-1
        if j == 0:
            ask = np.ceil(res + self.open_ask * (hi - res)).astype(np.int64)
        elif j == 1:
            ask = asks[:, 0] - self.d1
        else:
            prev = asks[:, -1]
            line = np.ceil(res + self.keep * room).astype(np.int64)
            wait = np.minimum(prev, np.maximum(prev - drift, line))
            m1 = self._matched(asks[:, 0] - asks[:, 1], bids[:, 1] - bids[:, 0])
            if j == 2:
                ask = np.where(m1, prev - self.d2, wait)
            else:
                m2 = self._matched(asks[:, 1] - asks[:, 2], bids[:, 2] - bids[:, 1])
                matcher = m1 & m2
                left = K - 1 - j                                   # asks still to come after this one
                gap = (prev - bids[:, -1]).astype(np.float64)
                meet = np.ceil(prev - gap / (left + 2.0)).astype(np.int64)
                ask = wait
                if left < self.serious:
                    silent = (bids.max(axis=1) - bids[:, 0] <= self.flat_tol) & (bids[:, -1] - bids[:, 0] >= 0)
                    firm = np.ceil(res + self.last_ask * room).astype(np.int64)
                    ask = np.where(silent, np.minimum(prev, firm), ask)
                ask = np.where(matcher, np.minimum(meet, prev), ask)
        ask = np.clip(np.maximum(ask, floor_ask), self.lo, hi)
        if t >= 1:
            st = obs.standing
            acc = (st >= res) & ((st >= ask) | (st >= res + self.theta * room))
        else:
            acc = np.zeros(n, bool)
        return make_actions(ask, accept=acc, walk=self.hopeless)

    # ------------------------------------------------------------------ buyer
    def _buy(self, obs):
        n, T, t = self.n, self.config.T, obs.t
        R, lo, bot = self.res, self.lo, self.bot
        v = self.value
        K = T // 2
        j = (t - 1) // 2
        asks = obs.offers[:, 0:t:2].astype(np.int64)        # their asks 0 .. j
        bids = obs.offers[:, 1:t:2].astype(np.int64)        # my bids 0 .. j-1
        st = obs.standing.astype(np.int64)
        room = np.maximum(R - bot, 0).astype(np.float64)
        if j < K - 1:
            cap = np.floor(bot + self.cap * room).astype(np.int64)
            drift = int(round(self.creep * self.span))
            if j == 0:
                bid = np.floor(bot + self.open_bid * room).astype(np.int64)
            else:
                prev = bids[:, -1]
                if j == 1:
                    bid = np.minimum(prev + self.d1, cap)
                else:
                    m1 = self._matched(bids[:, 1] - bids[:, 0], asks[:, 1] - asks[:, 2])
                    if j == 2:
                        bid = np.where(m1, np.minimum(prev + self.d2, cap), np.minimum(prev + drift, cap))
                    else:
                        m2 = self._matched(bids[:, 2] - bids[:, 1], asks[:, 2] - asks[:, 3])
                        gap = (st - prev).astype(np.float64)
                        pull = prev + np.floor(gap / 2.0 - 1.0).astype(np.int64)
                        pcap = np.floor(bot + self.pull_cap * room).astype(np.int64)
                        bid = np.where(m1 & m2, np.minimum(pull, pcap), np.minimum(prev + drift, cap))
                bid = np.maximum(bid, prev)
            bid = np.clip(np.minimum(bid, R), lo, self.hi)
            acc = (st <= R) & ((st <= bid) | (st <= bot + self.early * room))
            return make_actions(bid, accept=acc, walk=self.hopeless)

        # ---------------- the last word: take the standing ask, or name one last price ----------------
        s0 = asks[:, 0].astype(np.float64)
        sl = asks[:, -1].astype(np.float64)
        can = st <= R
        sure = v - sl
        # blind gamble: the seller takes any price above an unknown cost below m
        m = np.minimum(sl, R).astype(np.float64)
        p = np.minimum(np.floor(bot + self.beta * room), m)
        val_g = (v - p) * np.clip((p - bot) / np.maximum(m - bot, 1.0), 0.0, 1.0)
        val = self.eta * val_g
        take = np.zeros(n, bool)
        if K >= 4:
            sp = asks[:, -2].astype(np.float64)
            d_last = sp - sl
            b_new = bids[:, -1].astype(np.float64)
            b_old = bids[:, -2].astype(np.float64)
            x_last = b_new - b_old
            m1 = self._matched(bids[:, 1] - bids[:, 0], asks[:, 1] - asks[:, 2])
            m2 = self._matched(bids[:, 2] - bids[:, 1], asks[:, 2] - asks[:, 3])
            matcher = m1 & m2
            never_moved = (asks.max(axis=1) - asks.min(axis=1)) <= 0
            val = np.where(never_moved, (1.0 - self.hard) * val_g, val)
            stopped = (d_last <= 0) & ~never_moved
            val = np.where(stopped, self.stop_w * val_g, val)
            # a matcher that fell short of matching my last raise has reached its floor
            pred_abs = sp - x_last
            pred_rel = sp - x_last * (sp - b_new) / np.maximum(sp - b_old, 1.0)
            take = take | (matcher & (x_last > 0) & (sl > np.maximum(pred_abs, pred_rel) + 1.0))
            follows = (x_last > 0) & (d_last > 0) & (d_last <= 1.35 * x_last + 1.0)
            # a time-driven curve (total concession ~ time ** e): project it to the deadline
            times = np.arange(0, T, 2, dtype=np.float64)
            x = s0[:, None] - asks.astype(np.float64)
            xl = np.maximum(x[:, -1], 1.0)
            tl, tend = T - 2.0, T - 1.0
            e_lo = np.zeros(n)
            e_hi = np.full(n, 12.0)
            for i in range(1, K - 1):
                r = np.log(tl / times[i])
                xi = x[:, i]
                e_lo = np.maximum(e_lo, np.log(xl / np.maximum(xi + 1.0, 1.0)) / r)
                e_hi = np.where(xi > 0, np.minimum(e_hi, np.log((xl + 1.0) / np.maximum(xi, 0.5)) / r), e_hi)
            e_lo = np.clip(e_lo, 0.0, 12.0)
            falling = (np.diff(asks, axis=1) <= 0).all(axis=1)
            curve = (d_last > 0) & (x[:, -1] >= 2) & falling & (e_hi >= e_lo) & ~(matcher & follows)
            pf = np.ceil(s0 - xl * (tend / tl) ** e_lo) + self.margin
            bid_curve = curve & (pf <= R) & (pf < sl)
            p = np.where(bid_curve, pf, p)
            val = np.where(bid_curve, self.conf * (v - pf), val)
            take = take | (curve & (pf >= sl))                    # the curve ends at the standing ask
            # it ends above my value, so the curve hides its true floor: bid a little inside my limit
            ins = max(1, int(round(self.inside * self.span)))
            p = np.where(curve & (pf > R) & ~can, np.maximum(p, R - ins), p)
        acc = can & (take | (sure >= val) | (st <= p))
        p = np.clip(np.minimum(p, R), lo, self.hi).astype(np.int64)
        return make_actions(p, accept=acc, walk=self.hopeless)
