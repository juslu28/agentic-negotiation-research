# Copied from island-mate a1 (generation 1, gate2.py), unchanged logic; a3 only re-tuned the parameters.
"""Gate2: a committed floor with decoy offers (a1; commitment lens).

Fractions are of the own room (seller: 100 - c above c; buyer: v, counted down from v), i.e. the share of the
room it keeps. Seller: asks ``sq[k]`` at its k-th ask; accepts a bid that keeps it at least ``sa[k]`` (never
less than the floor g) or is no worse than its next ask; at the final response accepts iff the bid keeps it
at least g. At its last ask it posts the floor itself when the buyer's best bid is still more than ``sd``
below the floor (a buyer that far away will not get there alone), else it keeps the decoy ask.
Buyer: bids keep ``bq[k]``; the last bid keeps the floor ``h``; accepts an ask that keeps it at least
``ba[k]`` (never less than h). Asks never fall below a bid already made; bids never exceed an ask already
made. No behaviour of the opponent moves a floor, so the best attack is to take the floor price.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class Gate2(Strategy):
    name = "gate2"

    def __init__(self, g=0.35, sq=(1.0, 1.0, 0.98, 0.9, 0.8), sa=(2.0, 2.0, 2.0, 2.0, 2.0), sd=2.0,
                 h=0.35, bq=(1.0, 0.84, 0.68, 0.51), ba=(2.0, 2.0, 2.0, 2.0), sl=-1):
        self.g, self.sq, self.sa, self.sd = float(g), tuple(sq), tuple(sa), float(sd)
        self.h, self.bq, self.ba = float(h), tuple(bq), tuple(ba)
        self.sl = int(sl)          # >= 0: the last ask is the floor price plus this many points (a readable floor)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        v = np.asarray(self.value, np.float64)
        if self.seller:
            self.lim = np.ceil(v).astype(np.int64)
            self.room = np.maximum(cfg.price_max - v, 1e-9)
            self.dead = self.lim > cfg.price_max
        else:
            self.lim = np.floor(v).astype(np.int64)
            self.room = np.maximum(v - cfg.price_min, 1e-9)
            self.dead = self.lim < cfg.price_min

    def px(self, x):
        cfg = self.config
        if self.seller:
            p = np.maximum(np.ceil(self.value + x * self.room - 1e-9).astype(np.int64), self.lim)
        else:
            p = np.minimum(np.floor(self.value - x * self.room + 1e-9).astype(np.int64), self.lim)
        return np.clip(p, cfg.price_min, cfg.price_max)

    def act(self, obs):
        cfg, n, t = self.config, self.n, obs.t
        st = np.asarray(obs.standing, np.int64)
        has = st != NO_PRICE
        k = t // 2
        o = np.asarray(obs.offers, np.int64)
        if self.seller:
            floor = self.px(self.g)
            if obs.final_response:
                acc = has & (st >= floor) & (st >= self.lim) & ~self.dead
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            my = self.px(max(self.sq[k], self.g))
            best = o[:, 1:t:2].max(axis=1) if t >= 2 else np.full(n, NO_PRICE, np.int64)
            if k == cfg.T // 2 - 1:
                far = (best - self.value) / self.room < self.g - self.sd
                my = np.where(far, floor, my)
                if self.sl >= 0:
                    my = np.minimum(floor + self.sl, cfg.price_max)
            my = np.maximum(my, best)
            take = np.minimum(my, self.px(max(self.sa[k], self.g)))
            acc = has & (st >= take) & (st >= self.lim) & ~self.dead
            return make_actions(my, accept=acc, walk=self.dead)
        last = k == cfg.T // 2 - 1
        my = self.px(self.h if last else max(self.bq[k], self.h))
        low = np.where(o[:, 0:t:2] == NO_PRICE, cfg.price_max + 1, o[:, 0:t:2]).min(axis=1)
        my = np.minimum(my, low)
        take = my if last else np.maximum(my, self.px(max(self.ba[k], self.h)))
        acc = has & (st <= take) & (st <= self.lim) & ~self.dead
        return make_actions(my, accept=acc, walk=self.dead)
