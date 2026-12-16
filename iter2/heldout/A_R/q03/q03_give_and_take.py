"""q03_give_and_take: the flea-market regular who haggles by reciprocity.

Idea
----
"You come down a bit, I come up a bit." The regular opens at the extreme price and then, at each of its
turns, concedes a small fixed step (a fraction of its own room, to keep things moving) plus a share of the
concession the opponent has just made. A partner who moves is met; a partner who does not move gets only
the small steps, and the regular never goes below a floor that keeps a fair slice of its own room.

It reads the other side with a quick rule of thumb instead of a curve fit: a trader who just dropped d
points can probably drop about GAMMA * d more.

* It never offers the opponent a better price than that quick read (it holds there), never retracts, and
  accepts a standing price that is at least as good as its own next proposal.
* Buyer's last word: a seller who has stopped moving gets its price accepted when that leaves a worthwhile
  gain; if the seller was still coming down, the regular bids the quick-read price (one more step down),
  unless the standing price is already about as good.
* Seller's final response: any price above cost is accepted.

Everything is computed in "gain" units: gain(p) = p - ceil(c) for a seller, floor(v) - p for a buyer.
All game parameters come from the EnvConfig. The strategy is deterministic (it draws no random numbers).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

ALPHA = 0.3        # share of the opponent's last concession that is returned
BETA = 0.10        # unconditional step per turn, as a fraction of the own room
FLOOR_FRAC = 0.25  # never concede below this fraction of the own room
GAMMA = 0.45       # quick read: the opponent can still move GAMMA * (its last concession)
KAPPA = 0.10       # take the standing price if the last bid would add less than this fraction
RHO_CONCEDING = 0.12   # last bid keeps at least this fraction of the room (seller conceding)
RHO_STUCK = 0.20       # last bid keeps this fraction of the room (seller not moving)
LAMBDA_STUCK = 0.4     # a stuck seller's price is taken if its gain >= LAMBDA_STUCK * RHO_STUCK * room


class GiveAndTake(Strategy):
    name = "q03_give_and_take"

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sgn = 1 if self.seller else -1
        self.res = reservation_price(self.role, self.value)
        my_ext = cfg.price_max if self.seller else cfg.price_min
        self.room = (self.sgn * (my_ext - self.res)).astype(np.float64)        # gain at my extreme price
        self.hopeless = self.room < 0                                          # no valid IR price at all

    def price_of(self, gain):
        """Integer price that gives at least ``gain`` (rounded in my favour), valid and IR."""
        g = np.clip(np.ceil(gain), 0, np.maximum(self.room, 0))
        return (self.res + self.sgn * g).astype(np.int64)

    def act(self, obs):
        cfg = self.config
        T, t, n = cfg.T, obs.t, self.n
        if obs.final_response:
            acc = (obs.standing != NO_PRICE) & (self.sgn * (obs.standing - self.res) >= 0) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)

        room = np.maximum(self.room, 0)
        g_floor = np.minimum(np.maximum(1.0, FLOOR_FRAC * room), room)
        has_own = obs.own_last != NO_PRICE
        own = np.where(has_own, self.sgn * (obs.own_last - self.res), room).astype(np.float64)

        opp = offers_by(opponent_role(self.role), obs.offers, t).astype(np.float64)
        k = opp.shape[1]
        if k == 0:                                  # the seller's opening price: the extreme
            return make_actions(self.price_of(room), walk=self.hopeless)

        gains = self.sgn * (opp - self.res[:, None])
        cur = gains[:, -1]                          # my gain at the standing offer
        ir_now = cur >= 0
        if k >= 2:
            step_opp = np.maximum(gains[:, -1] - gains[:, -2], 0.0)
        else:
            step_opp = np.zeros(n)
        conceding = step_opp > 0
        read = cur + GAMMA * step_opp               # where the opponent can probably still go

        if (not self.seller) and t == T - 1:        # the buyer's last word
            g_stuck = np.maximum(RHO_STUCK * room, 1.0)
            g_read = np.maximum(read, np.maximum(RHO_CONCEDING * room, 1.0))
            take = np.where(conceding,
                            (g_read - cur) <= KAPPA * (cur + 0.5),
                            cur >= LAMBDA_STUCK * g_stuck) & ir_now
            bid = np.minimum(np.where(conceding, g_read, g_stuck), room)
            return make_actions(self.price_of(bid), accept=take, walk=self.hopeless)

        # give and take: a small step of my own plus a share of the opponent's last step
        matched = np.maximum(own - (ALPHA * step_opp + BETA * room), g_floor)
        plan = np.where(has_own, matched, room)
        plan = np.where(conceding, np.maximum(plan, read), plan)    # hold at the quick read
        plan = np.minimum(np.minimum(plan, own), room)              # never retract an offer
        acc = ir_now & (cur >= np.ceil(plan))
        return make_actions(self.price_of(plan), accept=acc, walk=self.hopeless)
