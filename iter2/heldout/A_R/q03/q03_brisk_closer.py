"""q03_brisk_closer: the flea-market regular who names a sensible price early and closes quickly.

Idea
----
This regular does not open with an absurd price. It opens OPEN_FRAC of the way from its own limit to the
extreme price and comes down a near-straight ladder to a firm floor (a fixed fraction of its own room): each
rung is a posted price that the other side may take at once. A firm floor that never reaches its own limit
also tells a curve-reading opponent little about where that limit really is.

It reads the other side with a power-law fit on the opponent's last two prices (extrapolated to the
deadline, the price the opponent seems to be heading for) and uses the read to keep things moving:

* it never offers the opponent a better price than the read limit, and never retracts an offer;
* it closes at once when the standing price is within a whisker (QUICK_SHARE) of the read limit after the
  opponent has shown at least three prices, or when the standing price beats its own next rung;
* buyer's last word: a seller who has stopped moving gets its price accepted when that leaves a worthwhile
  gain; if the seller was still conceding, the regular bids near the read limit, unless the standing price
  is already about as good. It knows what the item is worth to it: its last bid always keeps a prior-based
  slice of its own room, so it would rather gamble than sign a thin deal with a seller who looks padded;
* seller's final response: any price above cost is accepted.

Everything is computed in "gain" units: gain(p) = p - ceil(c) for a seller, floor(v) - p for a buyer.
All game parameters come from the EnvConfig. The strategy is deterministic (it draws no random numbers).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

PSI = 0.7          # own curve: gain = open + (floor - open) * clock ** (1 / PSI)
OPEN_FRAC = 0.85   # opening gain as a fraction of the own room (1 = the extreme price)
FLOOR_FRAC = 0.30  # the own curve never goes below this fraction of the room
SHARE_HOLD = 1.0   # share of the read pie asked while the opponent concedes
THETA = 0.95       # trust in the extrapolated part of the read
SHARE_LAST = 0.90  # share of the read pie claimed by the buyer's last bid
KAPPA = 0.15       # take the standing price if the last bid would add less than this fraction
RHO_CONCEDING = 0.20   # last bid keeps at least this fraction of the room (seller conceding)
RHO_STUCK = 0.25       # last bid keeps this fraction of the room (seller not moving)
LAMBDA_STUCK = 0.4     # a stuck seller's price is taken if its gain >= LAMBDA_STUCK * RHO_STUCK * room
QUICK_SHARE = 0.92     # close at once when the standing price gives this share of the read pie
QUICK_MIN_OFFERS = 3    # ... after at least this many opponent prices
E_MIN = 0.15
E_MAX = 8.0


class BriskCloser(Strategy):
    name = "q03_brisk_closer"

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sgn = 1 if self.seller else -1
        self.res = reservation_price(self.role, self.value)
        my_ext = cfg.price_max if self.seller else cfg.price_min
        opp_ext = cfg.price_min if self.seller else cfg.price_max
        self.room = (self.sgn * (my_ext - self.res)).astype(np.float64)        # gain at my extreme price
        self.opp_ext_gain = (self.sgn * (opp_ext - self.res)).astype(np.float64)
        self.hopeless = self.room < 0                                          # no valid IR price at all

    def price_of(self, gain):
        """Integer price that gives at least ``gain`` (rounded in my favour), valid and IR."""
        g = np.clip(np.ceil(gain), 0, np.maximum(self.room, 0))
        return (self.res + self.sgn * g).astype(np.int64)

    def read_limit(self, gains):
        """Gain at the price the opponent's concession curve is heading for at the deadline."""
        horizon = self.config.T - 1
        k = gains.shape[1]
        first = 1 if self.seller else 0            # turn of the opponent's first offer
        tau_k = first + 2 * (k - 1)
        tau_p = tau_k - 2
        anchor = gains[:, 0] if first == 0 else self.opp_ext_gain
        m_k = np.maximum(gains[:, -1] - anchor + 0.5, 0.5)
        m_p = np.maximum(gains[:, -2] - anchor + 0.5, 0.5)
        if tau_p > 0:
            e = np.clip(np.log(m_k / m_p) / np.log(tau_k / tau_p), E_MIN, E_MAX)
        else:
            e = np.ones(self.n)
        lim = anchor + m_k / (tau_k / horizon) ** e - 0.5
        lim = np.minimum(lim, self.room - 1)       # the opponent's limit is strictly inside the range
        return np.maximum(lim, gains[:, -1])

    def act(self, obs):
        cfg = self.config
        T, t, n = cfg.T, obs.t, self.n
        if obs.final_response:
            acc = (obs.standing != NO_PRICE) & (self.sgn * (obs.standing - self.res) >= 0) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)

        room = np.maximum(self.room, 0)
        g_floor = np.minimum(np.maximum(1.0, FLOOR_FRAC * room), room)
        g_open = np.maximum(OPEN_FRAC * room, g_floor)
        g_curve = g_open + (g_floor - g_open) * (t / (T - 1)) ** (1.0 / PSI)

        opp = offers_by(opponent_role(self.role), obs.offers, t).astype(np.float64)
        k = opp.shape[1]
        if k == 0:                                  # the seller's opening price
            return make_actions(self.price_of(g_curve), walk=self.hopeless)

        gains = self.sgn * (opp - self.res[:, None])
        cur = gains[:, -1]                          # my gain at the standing offer
        ir_now = cur >= 0
        if k >= 2:
            conceding = (gains[:, -1] - gains[:, -2]) > 0
            safe = cur + THETA * (self.read_limit(gains) - cur)
        else:
            conceding = np.zeros(n, bool)
            safe = cur

        if (not self.seller) and t == T - 1:        # the buyer's last word
            g_stuck = np.maximum(RHO_STUCK * room, 1.0)
            g_read = np.maximum(SHARE_LAST * safe, np.maximum(RHO_CONCEDING * room, 1.0))
            take = np.where(conceding,
                            (g_read - cur) <= KAPPA * (cur + 0.5),
                            cur >= LAMBDA_STUCK * g_stuck) & ir_now
            bid = np.minimum(np.where(conceding, g_read, g_stuck), room)
            return make_actions(self.price_of(bid), accept=take, walk=self.hopeless)

        plan = np.where(conceding, np.maximum(g_curve, SHARE_HOLD * safe), g_curve)
        own = np.where(obs.own_last != NO_PRICE, self.sgn * (obs.own_last - self.res), room)
        plan = np.minimum(np.minimum(plan, own), room)      # never retract an offer
        quick = conceding & (cur >= QUICK_SHARE * safe) & (cur >= g_floor) if k >= QUICK_MIN_OFFERS else np.zeros(n, bool)
        acc = ir_now & ((cur >= np.ceil(plan)) | quick)
        return make_actions(self.price_of(plan), accept=acc, walk=self.hopeless)
