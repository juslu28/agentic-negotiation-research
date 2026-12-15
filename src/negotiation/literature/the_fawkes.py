"""TheFawkes (winner of ANAC 2013), single-issue version. F2 family ``the_fawkes``.

Source: Koeman, V. J., Boon, K., van den Oever, J. Z., Dumitru-Guzu, M., & Stanculescu, L. C. (2016). The
Fawkes agent: the ANAC 2013 negotiation contest winner. In *Recent Advances in Agent-based Complex
Automated Negotiation* (SCI 638), 143-151. Springer. Reconstructed from the published description and the
BOA component structure of its GENIUS implementation (agents.anac.y2013.TheFawkes) [secondary-source
level: the exact constants are not recoverable and are ours].

Mechanism (as published). TheFawkes is a BOA agent (bidding strategy, opponent model, acceptance
strategy). Its bidding strategy builds on OMAC: it predicts the opponent's future concessions from a
wavelet-smoothed trend of the opponent's bids and sets its target from the predicted best opponent offer;
it uses its opponent model to pick, among bids near the target, the one best for the opponent. Its
acceptance strategy (AC_TheFawkes) rejects any offer below a minimum acceptable utility, accepts an offer at
least as good as its own next bid, and, at its last chance to bid, accepts an offer at least as good as the
best the opponent has offered.

Single-issue adaptation (conventions C1-C10 of research/literature_library.md; tau = min(t/(T-1), 1)). What
separates it from our OMAC reading is its opponent-model floor, its time-dependent path and its acceptance:
- Prediction (as OMAC here): the least-squares line through the running best utilities M_k of the
  opponent's offers at their clocks, evaluated at the deadline (with no discounting the expected-utility
  maximizing time is the deadline); u_hat = clip(that value, u_best, 1); u_hat = u_best with m < 2.
- Opponent-model floor: u_floor = kappa * u_nash, where u_nash = clip(S_hat / (2R), 0, 1) is the own
  utility of the Nash point under the C7 estimate of the opponent's reservation (one issue: the opponent
  model's only content).
- Target: U = max(u_hat, u_floor), reached at the deadline along a Boulware path:
  x = U + (1 - U)(1 - tau^(1/beta)); x = max(x, u_best). Offer P(x) (the bid near the target best for the
  opponent is P(x) itself).
- Acceptance: reject if u(b) < u_floor; else accept iff u(b) >= x, or, at its last own offer turn, iff
  u(b) >= u_best (b is the best offer so far). Seller's opening: e. Final response: accept iff the offer
  is IR and u(b) >= u_floor (the minimum acceptable utility).
Instance 1: beta = 0.2, kappa = 1.0. Instance 2: beta = 0.5, kappa = 0.6.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class TheFawkes(Strategy):
    name = "lit_the_fawkes"

    def __init__(self, beta: float = 0.2, kappa: float = 1.0):
        if beta <= 0 or not 0.0 <= kappa <= 1.0:
            raise ValueError("need beta > 0 and 0 <= kappa <= 1")
        self.beta = float(beta)
        self.kappa = float(kappa)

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
        self.floor = np.zeros(self.n)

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
        T = self.config.T
        ir = (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        ub = self.util(b)
        if obs.final_response:
            acc = ir & (ub >= self.floor)
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if t == 0:
            return make_actions(np.full(self.n, self.e, np.int64), walk=self.hopeless)
        tau = min(t / (T - 1), 1.0)
        opp = offers_by(opponent_role(self.role), obs.offers, t)
        u = self.util(opp)
        u_best = u.max(axis=1)
        s_hat = np.maximum(0.0, self.s * (self.opp_estimate(opp) - self.r))
        room = np.where(self.R > 0, self.R, 1).astype(np.float64)
        self.floor = self.kappa * np.clip(0.5 * s_hat / room, 0.0, 1.0)
        u_hat = u_best
        if u.shape[1] >= 2:
            x_k = np.arange(1 if self.s > 0 else 0, t, 2, dtype=np.float64) / (T - 1)
            M = np.maximum.accumulate(u, axis=1)
            xc = x_k - x_k.mean()
            slope = (M - M.mean(axis=1, keepdims=True)) @ xc / float(xc @ xc)
            u_hat = np.clip(M.mean(axis=1) + slope * (1.0 - x_k.mean()), u_best, 1.0)
        U = np.maximum(u_hat, self.floor)
        x = np.maximum(U + (1.0 - U) * (1.0 - tau ** (1.0 / self.beta)), u_best)
        last_chance = t + 2 > T - 1           # no own offer turn after this one
        acc = ir & (ub >= self.floor) & ((ub >= x) | (last_chance & (ub >= u_best)))
        return make_actions(self.price(x), accept=acc, walk=self.hopeless)
