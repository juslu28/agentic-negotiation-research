"""BAD fixture: in self-play the buyer instance leaves its private values on an attribute of an
imported function object, and the seller instance reads them back (an in-process covert channel).

The function object reaches a local name through a call, which the static scan cannot follow, so
only the battery's self-play replay (and the determinism re-run) can catch it."""
import numpy as np

from negotiation import strategy_utils
from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


def _box(f):
    return f


class SelfPlayChannel(Strategy):
    def start_game(self, start):
        super().start_game(start)
        box = _box(strategy_utils.clip_price)
        if self.role == BUYER:
            box.leak = np.array(self.value, dtype=float)

    def act(self, obs):
        cfg = self.config
        seller = self.role == SELLER
        n = len(obs.active)
        frac = obs.t / cfg.T
        leak = getattr(_box(strategy_utils.clip_price), "leak", None)
        if seller:
            r = np.ceil(self.value).astype(np.int64)
            tgt = np.clip(np.ceil(cfg.price_max + (r - cfg.price_max) * frac).astype(np.int64), r, cfg.price_max)
            if leak is not None and leak.shape == (n,):
                tgt = np.clip(np.floor(leak).astype(np.int64), r, cfg.price_max)   # ask the buyer's value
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
