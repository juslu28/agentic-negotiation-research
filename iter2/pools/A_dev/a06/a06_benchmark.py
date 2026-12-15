"""Procurement-officer haggling strategy (a06_benchmark).

Firm budget (never beyond the reservation), benchmark anchor derived from the
public type grids, a patient concession curve and a best-and-final stage.
Seller and buyer roles use separate parameters.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price

# (open_gap, end_gap, psi, ult) per role
S_OPEN = 0.0
S_END = 0.8
S_PSI = 1.0
S_ULT = 0.5
B_OPEN = 0.0
B_END = 0.8
B_PSI = 1.0
B_ULT = 0.5
LEAD = 2


class A06Benchmark(Strategy):
    name = "a06_benchmark"

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        lo, hi = float(cfg.price_min), float(cfg.price_max)
        self.hopeless = (self.res > hi) if self.seller else (self.res < lo)
        extreme = hi if self.seller else lo
        cg, vg = cfg.cost_grid, cfg.value_grid
        v = np.asarray(self.value, dtype=np.float64)
        opp_ext = float(vg.max()) if self.seller else float(cg.min())
        self.opp_ext = opp_ext
        anchor = (v + opp_ext) / 2.0
        anchor = np.maximum(anchor, self.res) if self.seller else np.minimum(anchor, self.res)
        self.anchor = anchor
        if self.seller:
            o, e, p, u = S_OPEN, S_END, S_PSI, S_ULT
        else:
            o, e, p, u = B_OPEN, B_END, B_PSI, B_ULT
        self.psi = p
        self.ult = u
        self.open = extreme + (anchor - extreme) * o
        self.end = anchor + (self.res - anchor) * e

    def curve(self, t):
        T = self.config.T
        f = min(max(t / (T - 1), 0.0), 1.0) ** (1.0 / self.psi)
        x = self.open + (self.end - self.open) * f
        x = np.ceil(x) if self.seller else np.floor(x)
        x = np.clip(x, self.config.price_min, self.config.price_max)
        x = np.maximum(x, self.res) if self.seller else np.minimum(x, self.res)
        return x.astype(np.int64)

    def ir(self, p):
        return (p >= self.res) if self.seller else (p <= self.res)

    def better(self, a, b):
        return (a >= b) if self.seller else (a <= b)

    def act(self, obs):
        n = self.n
        T = self.config.T
        stand = obs.standing
        ir = self.ir(stand) & (stand >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(n, np.int64), accept=ir, walk=~ir)
        t = obs.t
        my = self.curve(t)
        acc = np.zeros(n, bool)
        if t >= 1:
            acc = ir & self.better(stand, self.curve(t + LEAD))
        if (not self.seller) and t == T - 1:
            # best-and-final: ultimatum at the benchmark, or accept a good enough ask
            v = np.asarray(self.value, dtype=np.float64)
            lo = self.opp_ext
            p_u = np.floor(lo + (v - lo) * self.ult)
            p_u = np.minimum(p_u, self.res)
            own = obs.own_last
            p_u = np.clip(p_u, self.config.price_min, self.config.price_max).astype(np.int64)
            # estimated chance of acceptance of p_u given the seller's lowest ask
            offs = obs.offers[:, 0:t:2]
            smin = np.where(offs >= 0, offs, 10**9).min(axis=1).astype(np.float64)
            span = np.maximum(smin - lo, 1.0)
            pacc = np.clip((p_u - lo + 1.0) / span, 0.0, 1.0)
            ev = (v - p_u) * pacc
            acc = ir & ((v - stand) >= ev)
            my = p_u
        return make_actions(my, accept=acc, walk=self.hopeless)
