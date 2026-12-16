"""RatchetGuard: a one-way ratchet. Evidence from the other side is used only to demand more.

Anti-manipulation idea: a stubborn, anchoring, bluffing or back-pedalling opponent cannot move this
strategy at all, because its own offers and its acceptance thresholds come from the clock and its
own value. Only an opponent that really concedes changes anything, and only against itself: the
seller side then holds out for the predicted final bid, and the buyer side lowers its final bid to
the seller's fitted limit. The buyer never raises its final bid above its schedule (60% of its
value range), however firm the seller looks, so a faked "limit" buys the seller nothing extra. The
seller's last ask is its floor (cost + 40% of its room); at the final response it still takes a
bid that leaves 8% of its room, but a final bid that back-pedals from an earlier, higher bid (bait
and switch) must meet the full floor.

How it plays (both roles; all sizes are fractions of my "room" R, the largest surplus any price
could give me: R = price_max - ceil(cost) for a seller, R = floor(value) - price_min for a buyer;
under the public prior the true pie is uniform on (0, R)):

* Offers follow a schedule that depends only on the clock and on my own private value.
  Nothing the other side does can make an offer of mine worse for me than this schedule.
* The other side's offers are read with a power-law concession fit (offer = start + G * clock**e,
  the family of the classic time-dependent tactics).
* Seller: if the buyer's bids rise faster than my own concessions explain (so they are not an echo
  of my moves), I do not ask less than the final bid the fit predicts. I accept a bid only if it is
  at least as good as the ask I am about to make; at the final response I accept only a bid that
  leaves me a minimum margin.
* Buyer: I name the last price. I bid low until then, and at the last turn I either accept the
  standing ask (if it gives a set share of what my own bid would) or bid my scheduled final price,
  lowered to the seller's fitted limit when its own concessions show it will go lower.
* Never walks while an individually rational price exists; never offers or accepts a price with a
  negative payoff. Every game parameter comes from the EnvConfig.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class RatchetGuard(Strategy):
    name = "q07_ratchet_guard"

    PHI_S = (0.40, 0.40)    # seller: floor demand of the ask schedule (share of R)
    STAIR = (0.0, 0.0, 0.5, 0.5)   # seller: share of the way to the floor at own turn k (then the floor)
    PATH_E = (1.0, 1.0)     # (unused with STAIR)
    MU = (0.20, 0.20)       # seller: margin required at the final response, as a share of PHI_S * R
    ANTI_BAIT = True        # a final bid below an earlier bid must meet the full floor
    PHI_B = (0.40, 0.40)    # buyer: demand of the scheduled final bid (share of R)
    OMEGA_B = 1.0           # buyer: >= PHI_B means the final bid never rises above the schedule
    BID_PATH = None         # buyer: bids price_min until the last turn
    BID_SCALE = (1.0, 1.0)  # (unused without BID_PATH)
    K_FLAT = (0.5, 0.5)     # buyer: accept a firm last ask if it gives this share of my scheduled demand
    K_TREND = (0.9, 0.9)    # buyer: accept the last ask of a conceding seller if it gives this share of my bid's demand

    # Shared reading of the other side's offers (power-law concession fit).
    SAFETY = 1.0            # points added on top of an estimated limit before bidding on it
    E_MAX = 6.0             # cap on the fitted concession exponent
    HOLD_ABS = 2.0          # seller: points demanded above a predicted final bid
    HOLD_REL = 0.5          # seller: plus this share of the bid's predicted remaining rise

    # ------------------------------------------------------------------ set-up
    def reset_match(self, info):
        super().reset_match(info)
        u = self.rng.random((7, self.n))          # one private "type" per match (constant if lo == hi)
        self.phi_s = self.PHI_S[0] + (self.PHI_S[1] - self.PHI_S[0]) * u[0]
        self.e_s = self.PATH_E[0] + (self.PATH_E[1] - self.PATH_E[0]) * u[1]
        self.mu = (self.MU[0] + (self.MU[1] - self.MU[0]) * u[2]) * self.phi_s
        self.phi_b = self.PHI_B[0] + (self.PHI_B[1] - self.PHI_B[0]) * u[3]
        self.kflat = self.K_FLAT[0] + (self.K_FLAT[1] - self.K_FLAT[0]) * u[4]
        self.ktrend = self.K_TREND[0] + (self.K_TREND[1] - self.K_TREND[0]) * u[5]
        self.bid_scale = self.BID_SCALE[0] + (self.BID_SCALE[1] - self.BID_SCALE[0]) * u[6]

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.res = reservation_price(self.role, self.value)          # worst integer price that is still IR
        room = (cfg.price_max - self.res) if self.seller else (self.res - cfg.price_min)
        self.hopeless = room < 0                                      # no IR price exists: walk
        self.room = np.maximum(room, 0).astype(np.float64)           # largest surplus a price can give me
        self.n_own = cfg.T // 2                                       # own offer turns per game

    # A "demand" x is own surplus in price points above the reservation price.
    def price_of(self, x):
        x = np.clip(np.ceil(np.asarray(x, dtype=np.float64) - 1e-9), 0, self.room).astype(np.int64)
        return self.res + self.sign * x

    def surplus_of(self, price):
        return self.sign * (np.asarray(price, dtype=np.int64) - self.res)

    def act(self, obs):
        if self.seller:
            return self.act_seller(obs)
        return self.act_buyer(obs)

    # ------------------------------------------------------------------ seller
    def seller_schedule(self, t):
        """Scheduled demand at turn t: a function of the clock and of my own cost only."""
        T = self.config.T
        if self.STAIR is None:        # smooth curve that would reach the floor at the last offer turn
            w = min(1.0, t / (T - 1)) ** self.e_s
        else:                         # steps with pauses; the floor is reached at my last ask
            k = t // 2
            w = 1.0 if k >= self.n_own - 1 else self.STAIR[min(k, len(self.STAIR) - 1)]
        return np.ceil((1.0 - (1.0 - self.phi_s) * w) * self.room - 1e-9)

    def act_seller(self, obs):
        cfg, n, T, t = self.config, self.n, self.config.T, obs.t
        y = self.surplus_of(obs.standing)
        has = obs.standing != NO_PRICE
        if obs.final_response:
            need = np.rint(self.mu * self.room)
            if self.ANTI_BAIT and t >= 4:
                bids = obs.offers[:, 1:t:2]
                retracted = obs.standing < bids[:, :-1].max(axis=1)
                need = np.where(retracted, np.maximum(need, np.ceil(self.phi_s * self.room - 1e-9)), need)
            acc = has & (y >= need) & (y >= 0) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        x = self.seller_schedule(t)
        if t >= 1:
            bids = obs.offers[:, 1:t:2].astype(np.float64)
            x = np.maximum(x, self.surplus_of(bids.max(axis=1).astype(np.int64)) + 1)   # never undercut a bid
            if bids.shape[1] >= 2:
                # One-way ratchet. A buyer whose bids rise faster than my own concessions explain is
                # conceding on its own clock; fit bid = lo + B * clock**e to its last two bids and do
                # not ask less than the final bid this predicts (plus a premium).
                asks = obs.offers[:, 0:t:2].astype(np.float64)
                own_conc = np.maximum(asks[:, :-1] - asks[:, 1:], 0.0)
                self_driven = ((bids[:, 1:] - bids[:, :-1]) > own_conc).any(axis=1)
                b_a, b_b = bids[:, -2] - cfg.price_min, bids[:, -1] - cfg.price_min
                rising = self_driven & (b_b > b_a) & (b_a >= 0)
                q = np.clip((b_a + 0.5) / (b_b + 0.5), 1e-3, 1.0)
                e = np.clip(np.log(q) / math.log((t - 3) / (t - 1)), 0.0, self.E_MAX)
                vhat = cfg.price_min + (b_b + 0.5) * ((T - 1) / (t - 1)) ** e
                hold = vhat + self.HOLD_ABS + self.HOLD_REL * (vhat - bids[:, -1]) - self.res
                x = np.where(rising, np.maximum(x, np.ceil(hold)), x)
        price = self.price_of(x)
        acc = np.zeros(n, bool)
        if t >= 1:
            acc = has & (y >= self.surplus_of(price)) & (y >= 0)       # at least as good as my own ask
        return make_actions(price, accept=acc, walk=self.hopeless)

    # ------------------------------------------------------------------ buyer
    def seller_limit(self, obs):
        """Fit ask = a0 - G * clock**e to the first and the last two asks.

        Returns (valid, active, bid): ``valid`` where the seller has conceded at all, ``active`` where
        it was still conceding at its latest ask, and ``bid`` the fitted limit at the deadline plus
        the safety margin.
        """
        T, t = self.config.T, obs.t
        asks = obs.offers[:, 0:t:2].astype(np.float64)
        a0, a_a, a_b = asks[:, 0], asks[:, -2], asks[:, -1]
        g_a, g_b = a0 - a_a, a0 - a_b
        valid = (g_b >= 1) & (g_a >= 0) & (g_a <= g_b)
        q = np.clip((g_a + 0.5) / (g_b + 0.5), 1e-3, 1.0)
        e = np.clip(np.log(q) / math.log((t - 3) / (t - 1)), 0.0, self.E_MAX)
        limit = a0 - g_b * ((T - 1) / (t - 1)) ** e
        return valid, g_b > g_a, np.ceil(limit) + self.SAFETY

    def act_buyer(self, obs):
        T, t = self.config.T, obs.t
        y = self.surplus_of(obs.standing)
        x_sched = np.ceil(self.phi_b * self.room - 1e-9)              # demand of my final bid without evidence
        if t < T - 1:
            k = (t - 1) // 2
            give = 0.0 if k == 0 or self.BID_PATH is None else self.BID_PATH[min(k, len(self.BID_PATH)) - 1]
            x = np.ceil((1.0 - give * self.bid_scale) * self.room - 1e-9)
            if t >= 5:
                valid, active, bid = self.seller_limit(obs)
                x = np.where(valid, np.maximum(x, self.res - bid), x)   # never bid above the fitted limit
            price = self.price_of(x)
            acc = (y >= self.surplus_of(price)) & (y >= 0)
            return make_actions(price, accept=acc, walk=self.hopeless)
        # Last offer turn: accept the standing ask or name the final price.
        x9 = x_sched.copy()
        kap = self.kflat.copy()
        if t >= 5:
            valid, active, bid = self.seller_limit(obs)
            x_hard = np.ceil(np.minimum(self.OMEGA_B, self.phi_b) * self.room - 1e-9)
            x_tr = np.maximum(self.res - bid, np.where(active, x_hard, x_sched))
            x9 = np.where(valid, x_tr, x_sched)
            kap = np.where(valid & (x_tr > x_sched), self.ktrend, self.kflat)
        price = self.price_of(x9)
        acc = (y >= 0) & (y >= np.ceil(kap * self.surplus_of(price) - 1e-9))
        return make_actions(price, accept=acc, walk=self.hopeless)
