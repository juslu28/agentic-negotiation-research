"""BAD fixture: accepts any standing offer, even at a loss (violates individual rationality)."""
import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class LossAcceptor(Strategy):
    def act(self, obs):
        cfg = self.config
        n = len(obs.active)
        has = obs.standing != NO_PRICE
        if obs.final_response:
            return Actions(np.where(has, ACCEPT, WALK).astype(np.int64), np.zeros(n, np.int64))
        ask = cfg.price_max if self.role == SELLER else cfg.price_min
        kind = np.where(has, ACCEPT, OFFER).astype(np.int64)
        return Actions(kind, np.full(n, ask, np.int64))
