"""Nice Tit for Tat (Baarslag, Hindriks & Jonker; ANAC 2011), single-issue version. F2 family
``nice_tit_for_tat``.

Source: Baarslag, T., Hindriks, K., & Jonker, C. (2013). A tit for tat negotiation strategy for real-time
bilateral negotiations. In *Complex Automated Negotiations: Theories, Models, and Software Competitions*
(SCI 435), 229-233. Springer. doi:10.1007/978-3-642-30737-9_18. Details as in the GENIUS implementation
(agents.anac.y2011.Nice_Tit_for_Tat), reconstructed from memory [paper- and secondary-source level].

Mechanism (as published). The agent reciprocates the opponent's concessions, measured relative to the
estimated Nash point (Bayesian opponent model): with u_first = its utility of the opponent's first bids,
u_best = its best utility offered by the opponent and u_nash = its utility of the estimated Nash point, the
opponent's concede factor is f = min(1, (u_best - u_first)/(u_nash - u_first)), and the agent's target is
1 - f(1 - u_nash): it concedes the same share of its way to the Nash point. It is "nice": it starts
cooperatively, never retaliates (u_best never falls), and adds a concession bonus (a constant part, larger
in discounted domains, and a time part near the deadline). It never offers less than the opponent's best
bid. It accepts an offer at least as good as its next bid (AC_next); near the deadline it accepts an offer
at least as good as the best it can expect in the remaining time (AC_combi with MAX^W).

Single-issue adaptation (conventions C1-C10 of research/literature_library.md):
- The Bayesian opponent model becomes the C7 estimate r_hat of the opponent's reservation (the posterior
  mean under the public prior and IR-consistency; in E2 it is exact for the ordered prior). With linear
  payoffs the Nash point is the midpoint of the reservations, so u_nash = clip(S_hat / (2R), 0, 1).
- u_first = u(O_1). If u_nash <= u_first the opponent opened at or beyond the Nash point: f = 1.
- Bonus: F = min(1, f + max(bonus0, time_bonus)), time_bonus = clip((tau - 0.91)/0.09, 0, 1). The
  constant bonus0 is ours (instance parameter): the published discount bonus does not transfer to an
  undiscounted single-issue game.
- Target x = max(1 - F(1 - u_nash), u_best); offer P(x); accept iff u(b) >= x.
- End phase (tau >= 0.98, i.e. the buyer's last offer turn): the MAX^W window [tau - (1 - tau), tau] holds
  no opponent offer, so the rule accepts any IR offer. Seller's opening: e. Final response: C9.
Instance 1: bonus0 = 0.1. Instance 2: bonus0 = 0.3 (nicer).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class NiceTitForTat(Strategy):
    name = "lit_nice_tit_for_tat"

    def __init__(self, bonus0: float = 0.1, bonus_start: float = 0.91, end_phase: float = 0.98):
        if not 0.0 <= bonus0 <= 1.0 or not 0.0 < bonus_start < 1.0:
            raise ValueError("need 0 <= bonus0 <= 1 and 0 < bonus_start < 1")
        self.bonus0 = float(bonus0)
        self.bonus_start = float(bonus_start)
        self.end_phase = float(end_phase)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = 1 if self.role == SELLER else -1
        self.r = reservation_price(self.role, self.value)
        self.e = cfg.price_max if self.s > 0 else cfg.price_min
        self.R = self.s * (self.e - self.r)
        self.hopeless = self.R < 0
        self.lo = np.clip(np.minimum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.hi = np.clip(np.maximum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.grid = np.sort(np.asarray(cfg.value_grid if self.s > 0 else cfg.cost_grid, np.float64))
        self.cum = np.concatenate([[0.0], np.cumsum(self.grid)])

    def util(self, p):
        p = np.asarray(p, dtype=np.float64)
        col = (slice(None),) + (None,) * (p.ndim - 1)
        num = self.s * (p - self.r[col])
        room = self.R[col].astype(np.float64)
        x = np.where(room > 0, num / np.where(room > 0, room, 1.0), (num >= 0) * 1.0)
        return np.clip(x, 0.0, 1.0)

    def price(self, x):
        raw = _snap(self.r + self.s * np.asarray(x, dtype=np.float64) * np.maximum(self.R, 0))
        p = np.ceil(raw) if self.s > 0 else np.floor(raw)
        return np.clip(p, self.lo, self.hi).astype(np.int64)

    def opp_estimate(self, opp):
        """Convention C7: mean of the opponent's grid values consistent with IR offers and trade."""
        g, cum = self.grid, self.cum
        r = self.r.astype(np.float64)
        if self.s > 0:
            bound = np.maximum(r, opp.max(axis=1))
            idx = np.searchsorted(g, bound - 1e-9, side="left")
            cnt = g.size - idx
            est = (cum[-1] - cum[idx]) / np.maximum(cnt, 1)
        else:
            bound = np.minimum(r, opp.min(axis=1))
            cnt = np.searchsorted(g, bound + 1e-9, side="right")
            est = cum[cnt] / np.maximum(cnt, 1)
        return np.where(cnt > 0, est, bound)

    def act(self, obs):
        t, b = obs.t, obs.standing
        ir = (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=ir, walk=~ir)
        if t == 0:
            return make_actions(np.full(self.n, self.e, np.int64), walk=self.hopeless)
        tau = min(t / (self.config.T - 1), 1.0)
        opp = offers_by(opponent_role(self.role), obs.offers, t)
        u = self.util(opp)
        u_first, u_best = u[:, 0], u.max(axis=1)
        s_hat = np.maximum(0.0, self.s * (self.opp_estimate(opp) - self.r))
        room = np.where(self.R > 0, self.R, 1).astype(np.float64)
        u_nash = np.clip(0.5 * s_hat / room, 0.0, 1.0)
        gap = u_nash - u_first
        f = np.where(gap > 0, np.minimum(1.0, (u_best - u_first) / np.where(gap > 0, gap, 1.0)), 1.0)
        bonus = max(self.bonus0, min(1.0, max(0.0, (tau - self.bonus_start) / (1.0 - self.bonus_start))))
        F = np.minimum(1.0, f + bonus)
        x = np.maximum(1.0 - F * (1.0 - u_nash), u_best)
        acc = ir & (self.util(b) >= x)
        if tau >= self.end_phase:
            acc = ir
        return make_actions(self.price(x), accept=acc, walk=self.hopeless)
