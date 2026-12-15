"""Zero-intelligence constrained trader (Gode & Sunder 1993) (F2 family ``zero-intelligence-constrained-trader``).

Ported unchanged from iteration 1's held-out pool (heldout/L_R/zero-intelligence-constrained-trader/), with
the two instances as a parameter: instance 1 ``improve=True`` (zic_improve.py, the quote-improvement rule:
each quote drawn between the previous quote and r); instance 2 ``improve=False`` (zic_independent.py,
independent draws). E2 check: no time or prior is used; no change was needed.

At each own turn draw an integer z uniformly from the own IR range (seller [r, price_max], buyer [price_min, r]);
accept iff a standing offer exists and is at least as good as z (quotes cross),
otherwise offer z. Final response: draw z the same way, accept iff crossing.
Plays both roles; walks if no IR integer price exists.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import BUYER, NO_PRICE, SELLER, Actions, Strategy, TurnObs
from negotiation.strategy_utils import reservation_price, role_sign, make_actions


class ZeroIntelligenceConstrained(Strategy):
    name = "lit_zic"

    def __init__(self, improve: bool = True):
        self.improve = bool(improve)

    def act(self, obs: TurnObs) -> Actions:
        cfg = self.config
        n = self.n
        s = role_sign(self.role)
        r = reservation_price(self.role, self.value)
        e = cfg.price_max if s > 0 else cfg.price_min
        room = s * (e - r)
        # IR range of integer prices: seller [r, price_max], buyer [price_min, r].
        lo = r if s > 0 else np.full(n, cfg.price_min, np.int64)
        hi = np.full(n, cfg.price_max, np.int64) if s > 0 else r
        prev = obs.own_last
        have_prev = (prev != NO_PRICE) & self.improve
        # Quote improvement: never retreat from the previous quote.
        if s > 0:
            hi = np.where(have_prev, np.minimum(hi, prev), hi)
        else:
            lo = np.where(have_prev, np.maximum(lo, prev), lo)
        lo = np.maximum(lo, cfg.price_min)
        hi = np.minimum(hi, cfg.price_max)
        hi = np.maximum(hi, lo)
        # Fresh draw for every match at every own turn (independent of the opponent).
        z = lo + np.floor(self.rng.random(n) * (hi - lo + 1)).astype(np.int64)
        z = np.clip(z, lo, hi)
        standing = obs.standing
        has = standing != NO_PRICE
        crosses = has & (s * (standing - z) >= 0)
        accept = crosses & (room >= 0) & (obs.t > 0)
        walk = room < 0
        if obs.final_response:
            return make_actions(z, accept=accept, walk=~accept)
        return make_actions(z, accept=accept & ~walk, walk=walk)
