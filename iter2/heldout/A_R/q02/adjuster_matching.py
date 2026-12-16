"""Claims adjuster, matched increments.

Opens far from the other side and then lets the other side's movement set the size of each increment: the
scheduled (slow, quadratic) step is the yardstick, and the actual step is 30% of the other side's latest
concession, held between 0.8 and 1.5 scheduled steps, so a counterpart that stands still earns only a
token raise and one that moves earns a slightly larger one. The hidden limit is a share of its own room
(buyer: 60% of its value; seller: cost plus 55% of the distance to the top price) and is also anchored on
the other side's opening number: it never goes closer than 30% of the way from that opening to its own
extreme price. Acceptance, the buyer's trend-read final offer and the seller's last ask follow the same
adjuster logic as its siblings (settle inside the limit; pay a seller that has stopped moving up to 90% of
the value; otherwise offer what the seller's next step would reach, capped by the limit); at the final
response a seller takes any deal that leaves its user a gain. Everything is read from the EnvConfig; no
randomness.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class MatchingAdjuster(Strategy):
    """Claims adjuster, matched increments: moves when the other side moves, limit anchored on its opening."""

    name = "adjuster_matching"

    # (opening, hidden limit, curve exponent, early-acceptance factor): fractions of the own "room", the
    # distance from the extreme price in the own favour (0) to the own reservation price (1).
    BUYER_PLAN = (0.05, 0.60, 2.0, 0.6)
    SELLER_PLAN = (0.05, 0.45, 2.0, 0.6)
    MATCH = 0.3          # share of the other side's latest concession that I give back
    TOKEN = 0.8          # ... but at least this many scheduled steps
    CAP = 1.5            # ... and at most this many
    ANCHOR = 0.3         # limit stays this far (share of the range) from the other side's opening
    TREND = 0.45         # final offer: this share of the seller's last step beyond its last ask
    SOFT = 0.85          # moving seller that will not reach the limit: pay up to this share
    FIRM = 0.90          # seller that has stopped moving: pay up to this share
    NEXT_RAISE = 1.0     # seller's last ask: at least the buyer's last bid plus its last raise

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
        if t >= 1:
            # anchor the hidden limit on the other side's opening number as well as on my own value
            first = obs.offers[:, 1 if self.seller else 0].astype(np.float64)
            anc = self.rnd(first + s * self.ANCHOR * np.abs(self.ext - first))
            limit = self.better_of(limit, anc)
            plan = self.better_of(plan, limit)
        if i >= 1 and t >= 3:
            # matched increments: the scheduled step, scaled by how far the other side just moved
            prev_plan = self.price(self.x0 + (self.x1 - self.x0) * ((i - 1) / self.steps) ** self.g)
            sched = np.abs(self.price(x) - prev_plan).astype(np.float64)
            step = np.clip(self.MATCH * moved, self.TOKEN * sched, self.CAP * sched)
            plan = self.better_of(self.rnd(own_last - s * step), limit)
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
        if self.seller and t == T - 2 and t >= 3:
            # my last ask: never below where the buyer's own next raise would land
            offer = self.better_of(offer, self.rnd(stand + s * self.NEXT_RAISE * np.maximum(moved, 0)))
        return make_actions(self.keep(offer), accept=acc, walk=self.hopeless)

    def last_word(self, obs, stand, ir, limit, own_last, moved):
        """Buyer's fifth price (the last word): settle, or make the final offer.

        * the demand is inside the ceiling: settle on it;
        * the seller has stopped moving: its number looks real, pay it if it is inside FIRM;
        * the seller is still moving but its next step would not reach the ceiling: pay it if inside SOFT;
        * otherwise the final offer: where its next step would land, never above the ceiling and never
          below my own previous offer.
        """
        within = ir & self.better(stand, limit)
        firm = moved <= 0
        proj = self.rnd(stand + self.s * self.TREND * np.maximum(moved, 0))
        reach = self.better(proj, limit)
        acc = (within | (ir & firm & self.better(stand, self.price(self.FIRM)))
               | (ir & ~firm & ~reach & self.better(stand, self.price(self.SOFT))))
        final = np.where(reach & ~within, self.better_of(limit, self.worse_of(proj, own_last)), limit)
        return make_actions(self.keep(final), accept=acc, walk=self.hopeless)
