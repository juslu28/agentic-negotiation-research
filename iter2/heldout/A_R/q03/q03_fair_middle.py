"""q03_fair_middle: the flea-market regular who proposes to meet in the middle as soon as it looks fair.

Idea
----
The regular sizes up the other side from the way its prices move: a power-law concession curve is fitted to
the opponent's last two prices and extrapolated to the deadline, which gives the price the opponent seems
willing to go to (its "limit"). The pie that is left between that limit and the regular's own limit is then
split down the middle:

* it comes down along its own asking curve (early reads of a slow starter are rough, so it does not jump);
* once the opponent is moving, the curve stops at the midpoint between its own limit and the opponent's read
  limit: it proposes that midpoint (never a retraction) and accepts any standing price that is at least as
  good as its current proposal, which keeps things moving;
* buyer's last word: a seller who has stopped moving gets its price accepted when that leaves a worthwhile
  gain; otherwise the regular makes a last bid slightly on its own side of the midpoint (a bid most sellers
  can live with), unless the standing price is already about as good;
* seller's final response: any price above cost is accepted.

Everything is computed in "gain" units: gain(p) = p - ceil(c) for a seller, floor(v) - p for a buyer.
All game parameters come from the EnvConfig. The strategy is deterministic (it draws no random numbers).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

PSI = 0.35         # own curve before the read: gain = open + (floor - open) * clock ** (1 / PSI)
FLOOR_FRAC = 0.30  # the own curve never goes below this fraction of the own room
SHARE_MID = 0.50   # share of the read pie proposed while the opponent concedes (the middle)
SHARE_LAST = 0.55  # share of the read pie claimed by the buyer's last bid
MIN_FRAC = 0.08    # a midpoint proposal never leaves less than this fraction of the room
THETA = 0.95       # trust in the extrapolated part of the read
KAPPA = 0.10       # take the standing price if the last bid would add less than this fraction
RHO_CONCEDING = 0.10   # last bid keeps at least this fraction of the room (seller conceding)
RHO_STUCK = 0.20       # last bid keeps this fraction of the room (seller not moving)
LAMBDA_STUCK = 0.4     # a stuck seller's price is taken if its gain >= LAMBDA_STUCK * RHO_STUCK * room
E_MIN = 0.15
E_MAX = 8.0


class FairMiddle(Strategy):
    name = "q03_fair_middle"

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
        g_curve = room + (g_floor - room) * (t / (T - 1)) ** (1.0 / PSI)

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

        # the middle of the read pie, reached along the own curve (early reads are rough, so no jumps)
        middle = np.maximum(SHARE_MID * safe, np.maximum(MIN_FRAC * room, 1.0))
        plan = np.where(conceding, np.maximum(middle, g_curve), g_curve)
        own = np.where(obs.own_last != NO_PRICE, self.sgn * (obs.own_last - self.res), room)
        plan = np.minimum(np.minimum(plan, own), room)      # never retract an offer
        acc = ir_now & (cur >= np.ceil(plan))
        return make_actions(self.price_of(plan), accept=acc, walk=self.hopeless)
