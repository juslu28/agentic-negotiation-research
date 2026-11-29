"""CLEAN fixture: time-dependent concession with jitter from its own rng and match memory."""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy

PSI = 0.8


class GoodLinear(Strategy):
    name = "good_linear"

    def __init__(self, psi: float = PSI, jitter: int = 2):
        self.psi = psi
        self.jitter = jitter

    def reset_match(self, info):
        super().reset_match(info)
        self.deals = np.zeros(info.n)

    def act(self, obs):
        cfg = self.config
        seller = self.role == SELLER
        if seller:
            r = np.maximum(np.ceil(self.value), cfg.price_min).astype(np.int64)
            feas = np.ceil(self.value) <= cfg.price_max
        else:
            r = np.minimum(np.floor(self.value), cfg.price_max).astype(np.int64)
            feas = np.floor(self.value) >= cfg.price_min
        # concede a little faster in later games after deals
        frac = (obs.t / cfg.T) ** (1.0 / (self.psi + 0.1 * np.minimum(self.deals, 3)))
        j = self.rng.integers(0, self.jitter + 1, size=len(r))
        if seller:
            tgt = np.clip(np.ceil(cfg.price_max + (r - cfg.price_max) * frac).astype(np.int64) + j,
                          r, cfg.price_max)
        else:
            tgt = np.clip(np.floor(cfg.price_min + (r - cfg.price_min) * frac).astype(np.int64) - j,
                          cfg.price_min, r)
        st = obs.standing
        has = st != NO_PRICE
        ir = (st >= self.value) if seller else (st <= self.value)
        if obs.final_response:
            kind = np.where(has & ir, ACCEPT, WALK).astype(np.int64)
            return Actions(kind, np.zeros(len(r), np.int64))
        good = (st >= tgt) if seller else (st <= tgt)
        kind = np.where(has & ir & good, ACCEPT, np.where(feas, OFFER, WALK)).astype(np.int64)
        return Actions(kind, np.where(kind == OFFER, tgt, 0).astype(np.int64))

    def end_game(self, end):
        self.deals = self.deals + end.deal
