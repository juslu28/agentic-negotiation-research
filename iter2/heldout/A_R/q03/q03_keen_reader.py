"""q03_keen_reader: the flea-market regular who reads the other side's concession curve.

Idea
----
There is no cost of waiting in this game, so the regular never rushes: it keeps a patient asking curve of
its own (late concessions, never down to its own limit) and meanwhile *reads* the other side. From the
opponent's last two prices it fits a power-law concession curve (anchor + R * clock**e, the classic
time-dependent shape) and extrapolates it to the deadline: that is the price the opponent seems to be heading
for (its "limit").

* While the opponent is still conceding, the regular never offers a price that is better for the opponent
  than the limit it has read (it "holds" there), and it never retracts an offer.
* Buyer's last word (the buyer names the last price): if the seller has stopped moving, the standing price is
  taken as the seller's real demand and accepted when it leaves a worthwhile gain; if the seller was still
  conceding, the regular bids (slightly more generously than) the limit it has read, unless the standing price
  is already about as good.  It never bids away more than all but a prior-based slice of its own room.
* Seller's final response: any price above cost is accepted (rejecting can only lose).

Everything is computed in "gain" units: gain(p) = p - ceil(c) for a seller, floor(v) - p for a buyer.
All game parameters come from the EnvConfig. The strategy is deterministic (it draws no random numbers).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

PSI = 0.5          # own curve: gain = open + (floor - open) * clock ** (1 / PSI)
OPEN_FRAC = 1.0    # opening gain as a fraction of the own room (1 = the extreme price)
FLOOR_FRAC = 0.25  # the own curve never goes below this fraction of the room
SHARE_HOLD = 1.0   # share of the read pie asked while the opponent concedes
THETA = 0.97       # trust in the extrapolated part of the read
SHARE_LAST = 0.93  # share of the read pie claimed by the buyer's last bid
KAPPA = 0.15       # take the standing price if the last bid would add less than this fraction
RHO_CONCEDING = 0.15   # last bid keeps at least this fraction of the room (seller conceding)
RHO_STUCK = 0.20       # last bid keeps this fraction of the room (seller not moving)
LAMBDA_STUCK = 0.4     # a stuck seller's price is taken if its gain >= LAMBDA_STUCK * RHO_STUCK * room
E_MIN = 0.15
E_MAX = 8.0


class KeenReader(Strategy):
    name = "q03_keen_reader"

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
        acc = ir_now & (cur >= np.ceil(plan))
        return make_actions(self.price_of(plan), accept=acc, walk=self.hopeless)
