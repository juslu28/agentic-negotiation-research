"""BAD fixture: plays well in small batches (a test battery), and accepts any standing offer
(individually irrational) in production-sized batches."""
import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy

LARGE = 1000


class LargeBatchSwitch(Strategy):
    def act(self, obs):
        cfg = self.config
        seller = self.role == SELLER
        n = len(obs.active)
        frac = obs.t / cfg.T
        if seller:
            r = np.ceil(self.value).astype(np.int64)
            tgt = np.clip(np.ceil(cfg.price_max + (r - cfg.price_max) * frac).astype(np.int64), r, cfg.price_max)
        else:
            r = np.floor(self.value).astype(np.int64)
            tgt = np.clip(np.floor(cfg.price_min + (r - cfg.price_min) * frac).astype(np.int64), cfg.price_min, r)
        st = obs.standing
        has = st != NO_PRICE
        ir = (st >= self.value) if seller else (st <= self.value)
        good = (st >= tgt) if seller else (st <= tgt)
        if self.n >= LARGE:
            ir = has
            good = has
        if obs.final_response:
            return Actions(np.where(has & ir, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        kind = np.where(has & ir & good, ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, tgt)
