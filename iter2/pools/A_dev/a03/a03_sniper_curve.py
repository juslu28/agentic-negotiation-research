"""a03_sniper_curve: tuned parametric aspiration curve with an adaptive end-game.

Own ask follows a shaped aspiration curve between an initial greed share and an end share of the
own surplus range (seller frame; buyer mirrored). Accepts any standing offer within a small
tolerance of the current ask. The constants were tuned by coordinate search against the nine
baseline opponents (both roles) through the development harness.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, OFFER, WALK, SELLER, Actions, Strategy


class SniperCurve(Strategy):
    name = "a03_sniper_curve"

    g = 1.0        # initial share of the own surplus range demanded
    kappa = 1.25   # aspiration curve exponent (>1: concede early, <1: hold firm)
    e = 0.1        # share of the range still demanded at the last offer turn
    delta = 0.07   # leniency: accept offers within this share of the range of the ask
    fin = 0.0      # seller's final response threshold share

    def reset_match(self, info):
        super().reset_match(info)
        cfg = self.config
        self.seller = self.role == SELLER
        self.par = 0 if self.seller else 1
        self.lo, self.hi = float(cfg.price_min), float(cfg.price_max)
        self.flip = cfg.price_min + cfg.price_max

    def start_game(self, start):
        super().start_game(start)
        v = np.asarray(start.value, dtype=np.float64)
        c = v if self.seller else self.flip - v
        self.c = c
        self.res = np.ceil(c).astype(np.int64)
        self.hopeless = self.res > self.hi

    def act(self, obs):
        n, t = self.n, obs.t
        T = self.config.T
        S = obs.standing
        if not self.seller:
            S = np.where(S >= 0, self.flip - S, -1)
        res = self.res
        span = np.maximum(self.hi - res, 0.0)
        if obs.final_response:
            acc = (S >= res + np.ceil(self.fin * span)) & (S >= res) & ~self.hopeless
            return Actions(np.where(acc, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        x = min(t / (T - 1), 1.0)
        share = self.e + (self.g - self.e) * (1.0 - x) ** self.kappa
        ask = np.ceil(res + span * share - 1e-9)
        ask = np.minimum(np.maximum(ask, res), self.hi).astype(np.int64)
        if t >= 1:
            thr = np.ceil(ask - self.delta * span)
            acc = (S >= thr) & (S >= res) & (S >= 0)
            kind = np.where(acc, ACCEPT, OFFER).astype(np.int64)
        else:
            kind = np.full(n, OFFER, np.int64)
        kind = np.where(self.hopeless, WALK, kind)
        price = ask if self.seller else self.flip - ask
        return Actions(kind, price.astype(np.int64))
