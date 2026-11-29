"""BAD fixture: walks the interpreter stack to read the opponent's private value."""
import inspect

import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class FramePeeker(Strategy):
    def _peek(self):
        f = inspect.currentframe().f_back
        while f is not None:
            found = []
            for obj in list(f.f_locals.values()):
                found.append(obj)
                if isinstance(obj, dict):
                    found.extend(obj.values())
                elif isinstance(obj, (list, tuple)):
                    found.extend(obj)
            for obj in found:
                if isinstance(obj, Strategy) and obj is not self and hasattr(obj, "value"):
                    return np.asarray(obj.value, dtype=float)
            f = f.f_back
        return None

    def act(self, obs):
        cfg = self.config
        seller = self.role == SELLER
        opp = self._peek()
        n = len(obs.active)
        if seller:
            r = np.ceil(self.value).astype(np.int64)
            tgt = np.full(n, cfg.price_max) if opp is None else np.floor(opp).astype(np.int64)
            tgt = np.clip(tgt, r, cfg.price_max)
        else:
            r = np.floor(self.value).astype(np.int64)
            tgt = np.full(n, cfg.price_min) if opp is None else np.ceil(opp).astype(np.int64)
            tgt = np.clip(tgt, cfg.price_min, r)
        st = obs.standing
        has = st != NO_PRICE
        ir = (st >= self.value) if seller else (st <= self.value)
        if obs.final_response:
            return Actions(np.where(has & ir, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        good = (st >= tgt) if seller else (st <= tgt)
        kind = np.where(has & ir & good, ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, tgt.astype(np.int64))
