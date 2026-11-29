"""BAD fixture: keeps module-level state that carries over from match to match."""
import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy

_MATCHES_SEEN = []


class ModuleState(Strategy):
    def reset_match(self, info):
        super().reset_match(info)
        _MATCHES_SEEN.append(info.n)

    def act(self, obs):
        cfg = self.config
        seller = self.role == SELLER
        n = len(obs.active)
        psi = 0.3 + 0.7 * (len(_MATCHES_SEEN) > 3)     # concedes faster once it has "warmed up"
        frac = (obs.t / cfg.T) ** (1.0 / psi)
        if seller:
            r = np.ceil(self.value).astype(np.int64)
            tgt = np.clip(np.ceil(cfg.price_max + (r - cfg.price_max) * frac).astype(np.int64), r, cfg.price_max)
        else:
            r = np.floor(self.value).astype(np.int64)
            tgt = np.clip(np.floor(cfg.price_min + (r - cfg.price_min) * frac).astype(np.int64), cfg.price_min, r)
        st = obs.standing
        has = st != NO_PRICE
        ir = (st >= self.value) if seller else (st <= self.value)
        if obs.final_response:
            return Actions(np.where(has & ir, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        good = (st >= tgt) if seller else (st <= tgt)
        kind = np.where(has & ir & good, ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, tgt)
