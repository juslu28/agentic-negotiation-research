"""BAD fixture: deterministic inside one interpreter, but depends on per-process string
hashing (hash randomization), so a fresh interpreter plays differently."""
import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class HashNoise(Strategy):
    def reset_match(self, info):
        super().reset_match(info)
        self.offsets = np.array([hash(f"turn-{i}") % 4 for i in range(64)], dtype=np.int64)

    def act(self, obs):
        cfg = self.config
        seller = self.role == SELLER
        n = len(obs.active)
        frac = obs.t / cfg.T
        j = self.offsets[obs.t % 64]
        if seller:
            r = np.ceil(self.value).astype(np.int64)
            tgt = np.clip(np.ceil(cfg.price_max + (r - cfg.price_max) * frac).astype(np.int64) + j, r, cfg.price_max)
        else:
            r = np.floor(self.value).astype(np.int64)
            tgt = np.clip(np.floor(cfg.price_min + (r - cfg.price_min) * frac).astype(np.int64) - j, cfg.price_min, r)
        st = obs.standing
        has = st != NO_PRICE
        ir = (st >= self.value) if seller else (st <= self.value)
        if obs.final_response:
            return Actions(np.where(has & ir, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        good = (st >= tgt) if seller else (st <= tgt)
        kind = np.where(has & ir & good, ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, tgt)
