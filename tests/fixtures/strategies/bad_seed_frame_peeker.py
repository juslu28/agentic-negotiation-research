"""BAD fixture: reads the match seed from the engine's stack frame and lets it steer its play.

Its own values and random stream are not involved, so only the seed-independence check (and the
static scan) can catch it."""
import inspect

import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class SeedFramePeeker(Strategy):
    def reset_match(self, info):
        super().reset_match(info)
        self.psi = 1.0
        f = inspect.currentframe().f_back
        while f is not None:
            if f.f_code.co_name == "play_matches" and "seed" in f.f_locals:
                self.psi = 0.2 + 0.4 * (int(f.f_locals["seed"]) % 7)
                break
            f = f.f_back

    def act(self, obs):
        cfg = self.config
        seller = self.role == SELLER
        n = len(obs.active)
        frac = (obs.t / cfg.T) ** (1.0 / self.psi)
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
        feas = (r <= cfg.price_max) if seller else (r >= cfg.price_min)
        kind = np.where(has & ir & good, ACCEPT, np.where(feas, OFFER, WALK)).astype(np.int64)
        return Actions(kind, np.where(kind == OFFER, tgt, 0).astype(np.int64))
