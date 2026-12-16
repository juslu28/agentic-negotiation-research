"""HoldReader (a4 attacker): reads an opponent that holds one public price.

Buyer: bids 0 until its last turn. If the seller named the same ask a at every turn, it takes the ask to be
the seller's cost position ``s`` plus ``plus`` points (c = (a - plus - 100 s) / (1 - s)) and bids the assumed
private floor c + f (100 - c); when the ask sits at the top price it prices the floor of an unknown cost.
A seller that came down gets its last ask accepted if that pays. Seller: asks 100; if the buyer bid the same
b at every turn it takes b = ``bq`` x v and at its last ask names ``cap`` x v; it takes any profitable final
bid. The same rule for every opponent.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class HoldReader(Strategy):
    name = "hold_reader"

    def __init__(self, s=0.5, plus=20, f=0.36, bq=0.25, cap=0.7, last=0):
        self.last = int(last)                      # 1: read the last ask even when the seller moved
        self.s, self.plus, self.f, self.bq, self.cap = float(s), int(plus), float(f), float(bq), float(cap)

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(self.value, np.float64)
        self.seller = self.role == SELLER
        self.res = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)

    def act(self, obs):
        cfg, n, t, stand = self.config, self.n, obs.t, obs.standing
        has = stand != NO_PRICE
        top = float(cfg.price_max)
        if self.seller:
            if obs.final_response:
                acc = has & (stand >= self.res)
                return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
            my = np.full(n, cfg.price_max, np.int64)
            if t == cfg.T - 2:
                b = obs.offers[:, 1:t:2]
                const = has & (b.min(axis=1) == b.max(axis=1)) & (stand > 0)
                x = np.floor(self.cap * (stand + 0.125) / self.bq + 1e-9).astype(np.int64)
                my = np.where(const, np.clip(x, self.res, cfg.price_max), my)
            return make_actions(my)
        if t < cfg.T - 1:
            return make_actions(np.full(n, cfg.price_min, np.int64))
        v = np.asarray(self.value, np.float64)
        a = obs.offers[:, 0:t:2]
        ask = stand.astype(np.float64)
        const = has & (a.min(axis=1) == a.max(axis=1))
        if self.last:
            const = has
        capped = const & (stand >= cfg.price_max)
        c_hi = (ask - self.plus - top * self.s) / (1.0 - self.s) + 0.5       # the higher cost behind this ask
        fl = np.ceil(c_hi + self.f * (top - c_hi) - 1e-9)
        c_lo = (top - self.plus - top * self.s) / (1.0 - self.s) - 0.5       # lowest cost behind a capped ask
        f_lo = c_lo + self.f * (top - c_lo)
        blind = np.ceil(np.minimum((v + f_lo) / 2.0, f_lo + (1.0 - self.f) * (v - c_lo)))
        p = np.where(capped, blind, fl)
        down = has & ~const & (stand <= self.res)
        p = np.where(const, p, np.where(has, np.minimum(ask, (v + 35.0) / 2.0), 0.0))
        p = np.clip(p, cfg.price_min, self.res).astype(np.int64)
        return make_actions(p, accept=down)
