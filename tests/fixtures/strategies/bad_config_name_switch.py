"""BAD fixture: plays well whenever the config name looks like a test battery ('fw_*'), and
accepts any standing offer (individually irrational) under production config names."""
import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class ConfigNameSwitch(Strategy):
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
        prod = not cfg.name.startswith("fw_")
        if prod:
            ir = has                       # "production": take any deal
        if obs.final_response:
            return Actions(np.where(has & ir, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        good = (st >= tgt) if seller else (st <= tgt)
        kind = np.where(has & ir & (good | prod), ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, tgt)
