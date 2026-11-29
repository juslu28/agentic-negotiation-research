"""Nash bargaining seeker (Nash 1950), single-issue version.

Development-half literature family; spec in ``research/literature_library.md``.
With payoffs linear in price the Nash bargaining solution is the midpoint of the
two reservations. The opponent's reservation rhat is the convention-C7 estimate
(the mean of the public grid values consistent with the opponent's offers being
IR and with trade being possible), recomputed at every own turn, and
S_hat = s(rhat - r) >= 0. The delegate offers N = round_own(r + s*alpha*S_hat)
from its first turn on and accepts any standing offer at least as good as N;
final response: any IR offer. Instance 1: alpha = 1/2 (symmetric Nash
solution); instance 2: alpha = 0.6 (generalized Nash product).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class NashBargainingSeeker(Strategy):
    name = "lit_nash_seeker"

    def __init__(self, alpha: float = 0.5):
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("alpha must be in [0, 1]")
        self.alpha = float(alpha)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = 1 if self.role == SELLER else -1
        self.r = reservation_price(self.role, self.value)
        self.e = cfg.price_max if self.s > 0 else cfg.price_min
        self.hopeless = self.s * (self.e - self.r) < 0
        self.lo = np.clip(np.minimum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.hi = np.clip(np.maximum(self.r, self.e), cfg.price_min, cfg.price_max)
        grid = np.sort(np.asarray(cfg.value_grid if self.s > 0 else cfg.cost_grid, np.float64))
        self.grid = grid
        self.cum = np.concatenate([[0.0], np.cumsum(grid)])

    def opp_estimate(self, opp):
        """Convention C7: mean of the opponent's grid values consistent with IR offers and trade."""
        g, cum = self.grid, self.cum
        r = self.r.astype(np.float64)
        if self.s > 0:
            bound = r if opp.shape[1] == 0 else np.maximum(r, opp.max(axis=1))
            idx = np.searchsorted(g, bound - 1e-9, side="left")
            cnt = g.size - idx
            est = (cum[-1] - cum[idx]) / np.maximum(cnt, 1)
        else:
            bound = r if opp.shape[1] == 0 else np.minimum(r, opp.min(axis=1))
            cnt = np.searchsorted(g, bound + 1e-9, side="right")
            est = cum[cnt] / np.maximum(cnt, 1)
        return np.where(cnt > 0, est, bound)

    def reply(self, obs, offer, accept):
        b = obs.standing
        acc = np.asarray(accept, bool) & (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if obs.t == 0:
            acc = np.zeros(self.n, bool)
        return make_actions(np.clip(offer, self.lo, self.hi), accept=acc, walk=self.hopeless)

    def act(self, obs):
        if obs.final_response:
            return self.reply(obs, None, np.ones(self.n, bool))
        est = self.opp_estimate(offers_by(opponent_role(self.role), obs.offers, obs.t))
        surplus = np.maximum(0.0, self.s * (est - self.r))
        raw = _snap(self.r + self.s * self.alpha * surplus)
        target = (np.ceil(raw) if self.s > 0 else np.floor(raw)).astype(np.int64)
        target = np.clip(target, self.lo, self.hi)
        return self.reply(obs, target, self.s * (obs.standing - target) >= 0)
