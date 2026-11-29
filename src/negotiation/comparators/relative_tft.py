"""Comparator class (c): the adaptive reciprocal family (relative tit-for-tat).

A single self-contained strategy file (it passes the firewall's static scan),
tuned by ``negotiation.tuning``. It is not a subspace of the 26-parameter
family, whose reciprocity term is absolute (points per point).

Parameters (s = +1 seller, -1 buyer; r = integer reservation):

* ``initial`` in [0, 1]: before the opponent has made two offers, concede this
  fraction of the current gap between the own last offer and the standing offer;
* ``reciprocity`` in [0, 2]: afterwards concede ``reciprocity * frac`` of the
  current gap, where ``frac`` is the opponent's last concession as a fraction
  of the gap before it (clipped to [-1, 1]; a retraction is mirrored);
* ``shading`` in [0, 50] points: the limit ``L`` = r shaded by this much in the
  own favour (kept in the price range). Offers never pass L, and the final
  response accepts only offers at least as good as L;
* ``floor`` in [0, 0.5]: every counter-offer concedes at least this fraction
  of the remaining room between the own last offer and L.

The opening is the extreme price. Acceptance before the final turn: an
individually rational standing offer at least as good as the own next offer
(AC_next). A delegate with no IR price walks.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import at_least_as_good, make_actions, reservation_price, round_toward_self


class RelativeTFT(Strategy):
    name = "relative_tft"

    def __init__(self, initial: float = 0.1, reciprocity: float = 1.0, shading: float = 0.0, floor: float = 0.0):
        self.initial = float(initial)
        self.reciprocity = float(reciprocity)
        self.shading = float(shading)
        self.floor = float(floor)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.extreme = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        lim = self.res + self.sign * self.shading
        self.limit = np.clip(np.ceil(lim) if self.seller else np.floor(lim), cfg.price_min,
                             cfg.price_max).astype(np.int64)

    def act(self, obs):
        t, s = obs.t, self.sign
        st = obs.standing
        has = st != NO_PRICE
        if obs.final_response:
            acc = has & at_least_as_good(self.role, st, self.limit) & ~self.hopeless
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if t <= 1:
            my = np.full(self.n, float(self.extreme))
        else:
            own = obs.own_last.astype(np.float64)
            stand = st.astype(np.float64)
            gap_now = np.maximum(s * (own - stand), 0.0)
            opp_cols = obs.offers[:, (1 if self.seller else 0):t:2]
            n_opp = (opp_cols != NO_PRICE).sum(axis=1)
            if opp_cols.shape[1] >= 2:
                prev = opp_cols[:, -2].astype(np.float64)
                gap_before = np.maximum(s * (own - prev), 1.0)
                frac = np.clip(s * (stand - prev) / gap_before, -1.0, 1.0)
                step = np.where(n_opp >= 2, self.reciprocity * frac * gap_now, self.initial * gap_now)
            else:
                step = self.initial * gap_now
            room = np.maximum(s * (own - self.limit), 0.0)
            step = np.maximum(step, self.floor * room)
            my = own - s * step
        lo, hi = (self.limit, self.config.price_max) if self.seller else (self.config.price_min, self.limit)
        my = round_toward_self(self.role, np.clip(my, lo, hi))
        ir = at_least_as_good(self.role, st, self.res)
        acc = (has & ir & at_least_as_good(self.role, st, my)) if t >= 1 else np.zeros(self.n, bool)
        return make_actions(my, accept=acc, walk=self.hopeless)


