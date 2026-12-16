"""Handshake Deal: the dealer who wants the sale.

Author q01: the haggling bot of a car salesperson. Plays both roles (seller and buyer).

The warmest of the four, for counterparts who answer movement with movement or who will
not budge at the end. Same top-of-range opening, but it gives back well over half of its
room (still in shrinking steps), does not tie its floor to the counterpart's bids, and its
last-chance price as a buyer is more careful about losing a deal that is on the table.

How it plays (every number is read from the EnvConfig; nothing is hard-coded)
---------------------------------------------------------------------------
* Anchor ambitiously. The first price keeps the fraction ``anchor`` of the whole room between the
  own reservation price and the extreme price of the range (seller: toward price_max, buyer: toward
  price_min).
* Concede in small and shrinking steps. Each later price moves toward the own limit by a step that is
  ``shrink`` times the previous step, and the path stops at the fraction ``hold_sell`` / ``hold_buy``
  of the room: the dealer never talks itself down to its limit. With ``adapt`` > 0 the path glides
  toward a point between the own limit and the opponent's best price so far, so a counterpart who is
  already coming closer gets even smaller steps. Prices never move backwards.
* Before the deadline it takes a standing offer only when it is at least as good as the price it was
  about to name.
* Make the last round feel like a last chance, and close at the deadline.
  - Seller: the fifth ask is the end of the shrinking path ("that is as low as I go"). At the final
    response it closes: any buyer price above cost is taken, because no deal pays nothing.
  - Buyer: the last price is a real take-it-or-leave-it. It weighs the sure deal at the seller's
    standing ask against the best last-chance price under two forecasts of what the seller will still
    take: (1) the seller's own concession path, continued by half a round (weight ``w_path``), and
    (2) the public prior over costs, cut off at the lowest ask seen (weight ``w_prior``). The rest of
    the weight is on a seller who will not go below the standing ask. It never names a price above its
    own value and never takes back an earlier bid.
* It never walks away from a possible deal and never offers or accepts a losing price.

It uses only the public game parameters, its own role and value, and the prices exchanged in the
current game. It draws no random numbers.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy, TurnObs
from negotiation.strategy_utils import make_actions, reservation_price


class HandshakeDeal(Strategy):
    name = "q01_handshake_deal"

    def __init__(self, anchor: float = 1.0, hold_sell: float = 0.38,
                 hold_buy: float = 0.6, shrink: float = 0.7, adapt: float = 0.0,
                 w_path: float = 0.5, w_prior: float = 0.3, reach: float = 0.45,
                 max_ratio: float = 4.0):
        self.anchor = float(anchor)          # share of the room kept by the opening price
        self.hold_sell = float(hold_sell)    # share of the room still kept by the seller's last ask
        self.hold_buy = float(hold_buy)      # share of the room still kept by the buyer's last early bid
        self.shrink = float(shrink)          # each concession step is this times the previous one
        self.adapt = float(adapt)            # how far the path's floor follows the opponent's best price
        self.w_path = float(w_path)          # weight of the "seller keeps conceding" forecast
        self.w_prior = float(w_prior)        # weight of the "any cost below the asks" forecast
        self.reach = float(reach)            # rounds by which the seller's path is continued
        self.max_ratio = float(max_ratio)    # cap on the growth ratio of the seller's steps

    # -- set-up -------------------------------------------------------------------------------
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.lo = int(cfg.price_min)
        self.hi = int(cfg.price_max)
        self.res = reservation_price(self.role, self.value)
        # No price in the range is individually rational: the only valid move is to walk.
        self.hopeless = (self.res > self.hi) if self.seller else (self.res < self.lo)
        self.limit = np.clip(self.res, self.lo, self.hi).astype(np.int64)
        own_offers = cfg.T // 2
        # The seller plans all of its asks; the buyer plans every bid but the last (the ultimatum).
        self.path_len = own_offers if self.seller else max(own_offers - 1, 1)

    # -- the shrinking-step path --------------------------------------------------------------
    def glide(self, k: int) -> float:
        """1 at the opening, 0 at the end of the path; successive drops shrink by ``shrink``."""
        m = self.path_len - 1
        if m <= 0:
            return 0.0
        k = min(k, m)
        r = self.shrink
        if abs(1.0 - r) < 1e-9:
            return 1.0 - k / m
        return (r ** k - r ** m) / (1.0 - r ** m)

    def path_price(self, k: int, floor: np.ndarray) -> np.ndarray:
        hold = self.hold_sell if self.seller else self.hold_buy
        keep = hold + (self.anchor - hold) * self.glide(k)
        keep = min(max(keep, 0.0), 1.0)
        if self.seller:
            p = np.ceil(floor + (self.hi - floor) * keep - 1e-9)
        else:
            p = np.floor(floor - (floor - self.lo) * keep + 1e-9)
        return np.clip(p, self.lo, self.hi).astype(np.int64)

    # -- moves --------------------------------------------------------------------------------
    def act(self, obs: TurnObs):
        n = self.n
        t = obs.t
        st = obs.standing.astype(np.int64)
        has = st != NO_PRICE
        own_last = obs.own_last.astype(np.int64)
        if self.seller:
            ir_st = has & (st >= self.res)
        else:
            ir_st = has & (st <= self.res)

        if obs.final_response:
            # Close at the deadline: any price above cost beats no deal.
            acc = ir_st & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)

        floor = self.limit.astype(np.float64)
        if self.seller:
            if self.adapt > 0 and t >= 2:
                bids = obs.offers[:, 1:t:2].astype(np.int64)
                best = np.where(bids == NO_PRICE, self.lo, bids).max(axis=1)
                floor = floor + self.adapt * np.maximum(best - floor, 0.0)
            my = self.path_price(t // 2, floor)
            my = np.where(own_last != NO_PRICE, np.minimum(my, own_last), my)   # never raise the ask
            my = np.maximum(my, self.limit)                                     # never below cost
            acc = ir_st & (st >= my)
            return make_actions(my, accept=acc, walk=self.hopeless)

        if t < self.config.T - 1:
            if self.adapt > 0:
                asks = obs.offers[:, 0:t:2].astype(np.int64)
                best = np.where(asks == NO_PRICE, self.hi, asks).min(axis=1)
                floor = floor - self.adapt * np.maximum(floor - best, 0.0)
            my = self.path_price((t - 1) // 2, floor)
            my = np.where(own_last != NO_PRICE, np.maximum(my, own_last), my)   # never lower the bid
            my = np.minimum(my, self.limit)                                     # never above value
            acc = ir_st & (st <= my)
            return make_actions(my, accept=acc, walk=self.hopeless)

        return self.last_chance(obs, st, has, ir_st, own_last)

    def last_chance(self, obs, st, has, ir_st, own_last):
        """Buyer's take-it-or-leave-it price at its last turn (or acceptance of the standing ask)."""
        n = self.n
        t = obs.t
        v = self.value.astype(np.float64)
        limit = self.limit
        prices = np.arange(self.lo, self.hi + 1, dtype=np.int64)
        asks = obs.offers[:, 0:t:2].astype(np.int64)
        lowest = np.where(asks == NO_PRICE, self.hi + 1, asks).min(axis=1)

        # Forecast 1: the seller's concession path, continued by ``reach`` rounds. The last step is
        # scaled by the square root of the ratio of the last two steps (steps that grow keep growing,
        # steps that shrink keep shrinking).
        step = np.zeros(n, np.float64)
        ratio = np.ones(n, np.float64)
        if asks.shape[1] >= 2:
            prev = asks[:, -2]
            step = np.where(has & (prev != NO_PRICE), np.maximum(prev - st, 0), 0).astype(np.float64)
        if asks.shape[1] >= 3:
            prev = asks[:, -2]
            prev2 = asks[:, -3]
            before = np.where((prev != NO_PRICE) & (prev2 != NO_PRICE), np.maximum(prev2 - prev, 0), 0)
            ratio = np.where(before > 0, step / np.maximum(before, 1),
                             np.where(step > 0, self.max_ratio, 1.0))
            ratio = np.clip(ratio, 1.0 / self.max_ratio, self.max_ratio)
        more = np.floor(self.reach * step * np.sqrt(ratio) + 1e-9).astype(np.int64)
        path_floor = np.where(has, st - more, self.hi + 1)
        on_path = (prices[None, :] >= path_floor[:, None]).astype(np.float64)

        # Forecast 2: the public prior. Costs lie below the own value and below every ask made.
        grid = np.sort(self.config.cost_grid)
        below = np.searchsorted(grid, prices.astype(np.float64), side="left").astype(np.float64)
        total = np.searchsorted(grid, np.minimum(lowest.astype(np.float64), v), side="left")
        total = np.maximum(total.astype(np.float64), 1.0)
        prior = np.clip(below[None, :] / total[:, None], 0.0, 1.0)

        p_take = self.w_path * on_path + self.w_prior * prior
        last_bid = np.minimum(np.where(own_last == NO_PRICE, self.lo, own_last), limit)
        ok = (prices[None, :] <= limit[:, None]) & (prices[None, :] >= last_bid[:, None])
        ok &= ~has[:, None] | (prices[None, :] < st[:, None])
        gain = (v[:, None] - prices[None, :]) * p_take + 1e-7 * prices[None, :]   # ties: higher price
        gain = np.where(ok, gain, -1.0)
        j = gain.argmax(axis=1)
        best = gain[np.arange(n), j]
        my = prices[j]
        none = ~ok.any(axis=1)
        acc = ir_st & (((v - st) >= best) | none)
        my = np.where(none, limit, my)
        return make_actions(my, accept=acc, walk=self.hopeless | (none & ~ir_st))
