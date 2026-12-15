"""Mock league entry used by ``python -m negotiation.league mock`` and the league tests (not a real entry).

A time-dependent concession tactic (Faratin et al. 1998), self-contained so that it passes the firewall's
static scan. One file serves many mock entries through ``entry.json`` ``params``:

* ``opening``: the first offer, as a fraction of the way from the floor to the extreme price;
* ``psi``: concession shape (< 1 slow, > 1 fast) over the own offers after the hold;
* ``hold``: number of own offers made at the opening before conceding (holdout-like when large);
* ``margin``: the floor is the reservation price shaded by this many points in the own favour.

It accepts a standing offer at least as good as the offer it would make, and, as seller at the final
response, any offer at least as good as its floor. It is individually rational by construction.
"""
import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class MockConcession(Strategy):
    def __init__(self, psi=1.0, opening=1.0, hold=0, margin=0):
        self.psi = float(psi)
        self.opening = float(opening)
        self.hold = int(hold)
        self.margin = int(margin)

    def start_game(self, start):
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        res = reservation_price(self.role, self.value)
        sign = 1 if self.seller else -1
        self.floor = np.clip(res + sign * self.margin, cfg.price_min, cfg.price_max).astype(np.int64)
        ext = cfg.price_max if self.seller else cfg.price_min
        self.open = self.floor + self.opening * (ext - self.floor)

    def act(self, obs):
        cfg = self.config
        st = obs.standing
        has = st != NO_PRICE
        if obs.final_response:
            acc = has & (st >= self.floor)
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        m = cfg.T // 2
        k = obs.t // 2
        span = max(m - 1 - self.hold, 1)
        frac = min(max((k - self.hold) / span, 0.0), 1.0) ** (1.0 / self.psi)
        target = self.open + (self.floor - self.open) * frac
        target = (np.ceil(target) if self.seller else np.floor(target)).astype(np.int64)
        target = np.clip(target, cfg.price_min, cfg.price_max)
        good = (st >= target) if self.seller else (st <= target)
        return make_actions(target, accept=has & good)
