"""Quid Pro Quo (author q10, the careful lawyer): the reciprocal brief.

Trades concessions in both roles: as seller it gives back half of each concession it receives,
as buyer a quarter (never beyond where the other side is already heading, and never above half
of its own headroom before the last round). Concessions the seller made only in answer to mine
are treated as paid for and are not read as a sign of where it would go unasked. Deadlock earns
one lapsing invitation; the last ask to a stalled buyer splits the difference. At the last word
it takes the sure deal when that is worth at least 90% of the best final bid's expected value.

How it plays (both roles; every game parameter is read from the EnvConfig)
---------------------------------------------------------------------------
* Bottom line: the reservation price (ceil of the cost as seller, floor of the value as buyer).
  No offer or acceptance ever crosses it. As seller I also never volunteer the last HEADROOM
  share of my headroom in a proposal of my own; only a take-it-or-leave-it final response is
  accepted all the way down to the bottom line (any gain beats no deal).
* Opening: the most favourable price the public rules allow (price_max as seller, price_min as
  buyer). It reserves every right and discloses nothing about my private value.
* Concessions only in exchange for concessions: I give back a fixed share of the other side's
  latest concession, and match point for point once the other side moves only in answer to me.
  I never concede past the price the other side is visibly heading to on its own (its latest
  concessions carried forward to the deadline), so a side that concedes unasked is not paid twice.
* Deadlock: if nobody has moved by my third offer I make one conditional invitation. A concession
  of mine that is answered by less than LAPSE of its size lapses (I return to my earlier position).
* Seller's last ask: if the buyer has stopped moving I table a settlement proposal; otherwise I
  hold. Final response: accept any price at or above the bottom line.
* Buyer's last word: I read the record. A seller on a steady concession path is heading to a
  deadline price (half a step past its last ask, scaled by how its steps are growing or shrinking);
  a seller that stopped is probably firm; anything else leaves only the public prior over costs.
  I weigh these readings, compute the expected value of every affordable final bid, and compare the
  best one with simply accepting the standing ask; the sure deal wins when it is worth at least
  RISK times the best gamble.

Uses only: public parameters, own role and value, the offers made so far. No randomness.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

# ---- the brief: every constant of this strategy (learned in development against classic baselines) ----
RECIP_SELL = 0.5      # share of the buyer's latest concession that I give back as seller
RECIP_BUY = 0.25       # share of the seller's latest concession that I give back as buyer
RECIP_ENGAGED = 1.0    # once the other side moves only in answer to my moves, I match it point for point
INVITE = 0.25          # size of my one conditional invitation, as a share of the gap between the positions
INVITE_PRIOR = False   # True: the invitation is my best posted price under the public prior instead
INVITE_TURN = 2        # own-offer index (0 = opening) at which a deadlock earns the invitation
LAPSE = 0.34           # a concession answered by less than this share of its size lapses
SETTLE_PRIOR = 0.0     # weight of the prior-based price in my final settlement proposal (rest: midpoint)
HEADROOM = 0.15        # share of my headroom that I never volunteer in a proposal of my own
PAD = 1.0              # points kept above the price the other side is already heading to
TRUST = 0.85           # weight on a steady concession path when I read where a seller is heading
TRUST_JUMP = 0.2      # ... when the seller moved only in its last ask
TRUST_FIRM = 0.8      # weight on "this ask is final" when the seller has stopped moving
TRUST_FIXED = 0.95     # ... when the seller never moved at all (a posted price)
SAFETY = 1             # points added to the price a seller's path is heading to
RISK = 0.9            # I take the sure deal when it is worth at least RISK x the expected value of my final bid
PAID = 1.25            # a seller's concession no larger than PAID x my own preceding one was paid for
MID_CAP = 0.5          # before the last round I never bid above this share of my value's headroom
RATIO_LO = 0.25        # bounds on the ratio of two successive concessions
RATIO_HI = 4.0


class QuidProQuo(Strategy):
    """Reciprocity-forward lawyer: trades concessions in both roles, mild preference for the sure deal."""

    name = "q10_quid_pro_quo"

    def reset_match(self, info):
        super().reset_match(info)
        self.seller = info.role == SELLER
        self.res = None
        self.hopeless = None

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        # The documented bottom line: the worst integer price that is not a loss for my principal.
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)

    def act(self, obs):
        if self.seller:
            return self._sell(obs)
        return self._buy(obs)

    # ------------------------------------------------------------------ helpers
    def _prices(self):
        cfg = self.config
        return np.arange(cfg.price_min, cfg.price_max + 1, dtype=np.float64)

    def _ratio(self, d1, d0, fallback):
        """How the other side's latest concession compares with the one before it."""
        r = np.where(d0 > 0, d1 / np.maximum(d0, 1e-9), fallback)
        return np.clip(r, RATIO_LO, RATIO_HI)

    def _heading(self, d1, d0, steps):
        """Total further movement if the other side keeps conceding for ``steps`` more offers
        (at least as fast as its latest concession)."""
        g = np.where(d0 > 0, np.maximum(self._ratio(d1, d0, 1.0), 1.0), 1.0)
        mult = np.zeros(self.n)
        term = np.ones(self.n)
        for _ in range(max(int(steps), 0)):
            term = term * g
            mult = mult + term
        return np.maximum(d1, 0.0) * mult

    def _prior_ask(self, lower):
        """My best single posted price as seller under the public prior, given the buyer's value
        exceeds ``lower`` (its best bid so far)."""
        cfg, c = self.config, self.value
        grid = np.sort(np.asarray(cfg.buyer_value_grid, dtype=np.float64))
        prices = self._prices()
        ge = (grid.shape[0] - np.searchsorted(grid, prices, side="left")).astype(np.float64)
        lo = np.maximum(lower, c) if cfg.value_mode == "ordered" else np.asarray(lower, dtype=np.float64)
        tot = np.maximum((grid.shape[0] - np.searchsorted(grid, lo, side="right")).astype(np.float64), 1.0)
        prob = np.minimum(ge[None, :], tot[:, None]) / tot[:, None]
        gain = (prices[None, :] - c[:, None]) * prob
        return prices[np.argmax(gain, axis=1)]

    # ------------------------------------------------------------------ seller
    def _sell(self, obs):
        cfg, n, t, r = self.config, self.n, obs.t, self.res
        if obs.final_response:
            # Take-it-or-leave-it: any price at or above the bottom line beats no deal.
            acc = (obs.standing >= r) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        # Proposal floor: I never volunteer the last HEADROOM share of my headroom.
        floor = np.clip(r + np.ceil(HEADROOM * np.maximum(cfg.price_max - r, 0)), cfg.price_min, cfg.price_max)
        if t == 0:
            # Principled opening: the highest price the public rules allow; it reserves every right
            # and discloses nothing about my cost.
            ask = np.maximum(np.full(n, cfg.price_max, np.float64), floor).astype(np.int64)
            return make_actions(np.clip(ask, cfg.price_min, cfg.price_max), walk=self.hopeless)
        bids = offers_by(opponent_role(self.role), obs.offers, t).astype(np.float64)
        own = offers_by(self.role, obs.offers, t).astype(np.float64)
        m = bids.shape[1]
        stand = bids[:, -1]
        own_last = own[:, -1]
        d1 = bids[:, -1] - bids[:, -2] if m >= 2 else np.zeros(n)
        d0 = bids[:, -2] - bids[:, -3] if m >= 3 else np.zeros(n)
        opp_total = bids[:, -1] - bids[:, 0]
        my_total = own[:, 0] - own_last
        gap = np.maximum(own_last - stand, 0.0)
        last = t >= cfg.T - 2
        # Concessions only in exchange for concessions.
        engaged = (my_total > 0) & (opp_total <= my_total)
        ask = own_last - np.where(engaged, RECIP_ENGAGED, RECIP_SELL) * np.maximum(d1, 0.0)
        lapsed = np.zeros(n, bool)
        if own.shape[1] >= 2 and not last:
            # A concession of mine that was not answered in kind lapses: back to the earlier position.
            myc = own[:, -2] - own[:, -1]
            lapsed = (myc > 0) & (d1 < LAPSE * myc)
            ask = np.where(lapsed, own[:, -2], ask)
        if t // 2 == INVITE_TURN and not last:
            # Deadlock (nobody has moved): one conditional invitation to trade concessions.
            dead = (opp_total <= 0) & (my_total <= 0)
            inv = self._prior_ask(stand) if INVITE_PRIOR else own_last - INVITE * gap
            ask = np.where(dead, np.minimum(ask, inv), ask)
        if last:
            # Last ask and the buyer has stopped moving: a settlement proposal.
            prop = (own_last + stand) / 2.0
            if SETTLE_PRIOR > 0:
                prop = SETTLE_PRIOR * np.maximum(prop, self._prior_ask(stand)) + (1.0 - SETTLE_PRIOR) * prop
            ask = np.where(d1 <= 0, np.minimum(ask, prop), ask)
        # Never ask less than the buyer is visibly heading to anyway.
        ask = np.where(d1 > 0, np.maximum(ask, stand + self._heading(d1, d0, (cfg.T - t) // 2) + PAD), ask)
        ask = np.where(lapsed, np.ceil(ask), np.minimum(np.ceil(ask), own_last))
        ask = np.clip(np.maximum(ask, floor), cfg.price_min, cfg.price_max).astype(np.int64)
        acc = (stand >= ask) & (stand >= r)
        return make_actions(ask, accept=acc, walk=self.hopeless)

    # ------------------------------------------------------------------ buyer
    def _buy(self, obs):
        cfg, n, t, r = self.config, self.n, obs.t, self.res
        asks = offers_by(opponent_role(self.role), obs.offers, t).astype(np.float64)
        own = offers_by(self.role, obs.offers, t).astype(np.float64)
        m = asks.shape[1]
        stand = asks[:, -1]
        d1 = asks[:, -2] - asks[:, -1] if m >= 2 else np.zeros(n)
        d0 = asks[:, -3] - asks[:, -2] if m >= 3 else np.zeros(n)
        if t >= cfg.T - 1:
            return self._final_bid(asks, own, d1, d0)
        if own.shape[1] == 0:
            # Principled opening: the lowest price the public rules allow.
            bid = np.full(n, cfg.price_min, np.float64)
        else:
            own_last = own[:, -1]
            bid = own_last + RECIP_BUY * np.maximum(d1, 0.0)
            bid = np.minimum(bid, np.maximum(cfg.price_min + MID_CAP * (r - cfg.price_min), own_last))
            # Never bid more than the seller is visibly heading to anyway.
            steps = (cfg.T - 1 - t) // 2 + 1
            bid = np.where(d1 > 0, np.minimum(bid, stand - self._heading(d1, d0, steps) - PAD), bid)
            bid = np.maximum(np.floor(bid), own_last)
        bid = np.clip(np.minimum(bid, r), cfg.price_min, cfg.price_max).astype(np.int64)
        acc = (stand <= bid) & (stand <= r)
        return make_actions(bid, accept=acc, walk=self.hopeless)

    def _final_bid(self, asks, own, d1, d0):
        """The last word: accept the standing ask or make one final bid, whichever is worth more
        under a documented reading of the record."""
        cfg, n, r, v = self.config, self.n, self.res, self.value
        m = asks.shape[1]
        a = asks[:, -1]
        moving = d1 > 0
        steady = moving & (d0 > 0)
        # Where the seller's asks are heading by the deadline (half a step past its last ask).
        est = a - 0.5 * d1 * np.sqrt(self._ratio(d1, d0, 1.0))
        p1 = np.where(moving, np.ceil(est) + SAFETY, a)
        fixed = asks.max(axis=1) == asks.min(axis=1)
        w = np.where(moving, np.where(steady, TRUST, TRUST_JUMP), np.where(fixed, TRUST_FIXED, TRUST_FIRM))
        if own.shape[1] >= 2 and m >= 2:
            myc1 = np.maximum(own[:, -1] - own[:, -2], 0.0)
            myc0 = np.maximum(own[:, -2] - own[:, -3], 0.0) if own.shape[1] >= 3 else np.zeros(n)
            paid1 = (myc1 > 0) & (d1 <= PAID * myc1)
            paid0 = (myc0 > 0) & (d0 <= PAID * myc0)
            w = np.where(moving, w * (1.0 - 0.5 * paid1 - 0.5 * paid0), w)
        # Otherwise only the public prior speaks: a seller that takes any gain accepts p when its cost is below p.
        grid = np.sort(np.asarray(cfg.seller_cost_grid, dtype=np.float64))
        prices = self._prices()
        cnt = np.searchsorted(grid, prices, side="right").astype(np.float64)
        cap = np.minimum(a, r) if cfg.value_mode == "ordered" else a
        idx = np.clip(cap - cfg.price_min, 0, prices.shape[0] - 1).astype(np.int64)
        tot = np.maximum(cnt[idx], 1.0)
        prior = np.minimum(cnt[None, :], tot[:, None]) / tot[:, None]
        P = prices[None, :]
        prob = w[:, None] * (P >= p1[:, None]) + (1.0 - w[:, None]) * prior
        gain = (v[:, None] - P) * prob
        own_last = own[:, -1] if own.shape[1] else np.full(n, cfg.price_min, np.float64)
        ok = (P <= np.minimum(r, a - 1)[:, None]) & (P >= own_last[:, None])
        gain = np.where(ok, gain, -1.0)
        best = np.argmax(gain, axis=1)
        top = gain[np.arange(n), best]
        acc = (a <= r) & ((v - a) >= RISK * top)
        bid = np.where(top < 0, r, prices[best])
        bid = np.clip(bid, cfg.price_min, cfg.price_max).astype(np.int64)
        return make_actions(bid, accept=acc, walk=self.hopeless)
