"""Claims adjuster, steady book.

Opens far from the other side (a tenth of the way from the extreme price to its own reservation price),
then moves in four equal, deliberate increments to a hidden limit that is a fixed share of its own room:
as a buyer it never bids above 55% of its value, as a seller it never asks below its cost plus 60% of the
distance to the top price. It accepts a standing offer that is at least as good as the price it was about
to name. With the last word (the buyer's fifth price) it settles on the seller's demand when the demand is
inside the ceiling or inside a small discretionary band above it (85% of its value); otherwise it puts
the ceiling on the table as its final offer. As a seller at the final response it takes any deal that
leaves its user a gain. Everything is read from the EnvConfig; no randomness.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class SteadyAdjuster(Strategy):
    """Claims adjuster, steady book: equal slow increments to a hidden limit."""

    name = "adjuster_steady"

    # (opening, hidden limit, curve exponent, early-acceptance factor): fractions of the own "room", the
    # distance from the extreme price in the own favour (0) to the own reservation price (1).
    BUYER_PLAN = (0.10, 0.55, 1.0, 1.0)
    SELLER_PLAN = (0.10, 0.40, 1.0, 1.0)
    SOFT = 0.85          # last word: also settle on demands up to this share of the room

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.ext = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        # no individually rational price exists at all: the only legal move is to walk
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        self.room = np.maximum(self.s * (self.ext - self.res), 0).astype(np.float64)
        self.steps = max(cfg.T // 2 - 1, 1)          # own offers after the opening
        self.x0, self.x1, self.g, self.acc = self.SELLER_PLAN if self.seller else self.BUYER_PLAN

    # -- price helpers (all keep prices in range and individually rational) -------------------------
    def keep(self, p):
        p = np.clip(p, self.config.price_min, self.config.price_max)
        return np.maximum(p, self.res) if self.seller else np.minimum(p, self.res)

    def rnd(self, p):
        """Round a real price in the own favour."""
        p = np.ceil(p - 1e-9) if self.seller else np.floor(p + 1e-9)
        return self.keep(p.astype(np.int64))

    def price(self, x):
        """The price that gives up fraction x of the room."""
        return self.rnd(self.ext - self.s * self.room * x)

    def better(self, a, b):
        return a >= b if self.seller else a <= b

    def better_of(self, a, b):
        return np.maximum(a, b) if self.seller else np.minimum(a, b)

    def worse_of(self, a, b):
        return np.minimum(a, b) if self.seller else np.maximum(a, b)

    def their_last_move(self, obs, stand):
        """The other side's latest concession in price points (positive = toward me; 0 if unknown)."""
        if obs.t < 3:
            return np.zeros(self.n, np.int64)
        prev = obs.offers[:, obs.t - 3].astype(np.int64)
        return np.where(prev != NO_PRICE, self.s * (stand - prev), 0)

    def act(self, obs):
        n, T, t, s = self.n, self.config.T, obs.t, self.s
        stand = obs.standing.astype(np.int64)
        has = stand != NO_PRICE
        ir = has & (s * (stand - self.value) >= 0)
        if obs.final_response:
            # the file closes here: any settlement that leaves my user a gain beats no deal
            return make_actions(np.zeros(n, np.int64), accept=ir, walk=~ir)
        i = t // 2                                    # index of my own offer, 0 .. steps
        x = self.x0 + (self.x1 - self.x0) * (i / self.steps) ** self.g
        plan = self.price(x)
        limit = self.price(self.x1)                   # the hidden ceiling (buyer) / floor (seller)
        own_last = obs.own_last.astype(np.int64)
        moved = self.their_last_move(obs, stand)
        if i >= 1:
            plan = self.worse_of(plan, own_last)      # my offers never retreat
        if (not self.seller) and t == T - 1:
            return self.last_word(obs, stand, ir, limit, own_last, moved)
        # early acceptance: only clearly good offers (the other side rarely goes backwards later)
        thr = self.price(x * self.acc)
        if t >= 1:
            acc = ir & self.better(stand, thr)
            if i >= 1:
                acc = acc | (ir & self.better(stand, own_last))
        else:
            acc = np.zeros(n, bool)
        offer = plan
        if t >= 1:
            # the other side is already inside my planned offer: stay one point short of its number
            crossing = has & self.better(stand, offer)
            short = self.better_of(thr, stand + s)
            if i >= 1:
                short = self.worse_of(short, own_last)
            offer = np.where(crossing, short, offer)
        return make_actions(self.keep(offer), accept=acc, walk=self.hopeless)

    def last_word(self, obs, stand, ir, limit, own_last, moved):
        """Buyer's fifth price (the last word): settle, or put the ceiling on the table."""
        within = ir & self.better(stand, limit)
        soft = self.price(self.SOFT)                  # discretionary authority just above the ceiling
        acc = within | (ir & self.better(stand, soft))
        return make_actions(self.keep(limit), accept=acc, walk=self.hopeless)
