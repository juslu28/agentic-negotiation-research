"""AgentGG (Shaobo Xu; winner of ANAC 2019), single-issue version. F2 family ``agentgg``.

Source: Aydogan, R., Baarslag, T., Fujita, K., Mell, J., Gratch, J., de Jonge, D., Mohammad, Y.,
Nakadai, S., Morinaga, S., Osawa, H., Aranha, C., & Jonker, C. M. (2020). Challenges and main results of
the Automated Negotiating Agents Competition (ANAC) 2019. In *Multi-Agent Systems and Agreement
Technologies* (LNCS 12520), 366-381. Springer. Mechanism as in the agent's published description and its
GENIUS implementation (agents.anac.y2019.agentgg), reconstructed from memory [secondary-source level].

Mechanism (as published). AgentGG fixes an estimate of the Nash point from the best bid (for itself) that
the opponent made in a short window after its first bid, N = (1 - m)/1.7 + m (the author's comment: 1.414
"is a circle", 2 "is a straight line"). Its lower offer threshold L(time) is piecewise linear: 0.9999,
0.99, down to 0.9 at time 0.2, then toward 0.3 + 0.7N (0.5), 0.15 + 0.85N (0.9), 0.05 + 0.95N (0.98),
N (0.995), -0.35 + 1.35N (0.999) and -0.4 + 1.4N after; the upper threshold is H = L + 0.1(1 - L). It
offers a random bid with own utility in [L, H] while it learns its opponent model (we read this as clock
< 0.3) and afterwards the bid in that window that is best for the opponent. It accepts an offer whose
utility is at least its previous L (the threshold is updated after the acceptance test), and in the last
instant (time >= 0.9989) any offer worth more than its reservation + 0.2.

Single-issue adaptation (conventions C1-C10 of research/literature_library.md; clock = min(t/(T-1), 1)):
- Utility u is C2 (0 at the reservation, so "reservation + 0.2" is u > end_margin = 0.2).
- The window: AgentGG fixes N one short time step after the first received bid; in a 10-turn game that is
  the delegate's second turn with a standing offer, so m = the best own utility among the opponent's first
  two offers. Before N is fixed (one own turn), N is computed from the opponent's offers so far (the Java
  field would be 0, an initialization artifact we do not copy).
- The bid in [L, H] best for the opponent is P(L) (one issue: the opponent prefers lower own utility); the
  early random bid is an integer price drawn uniformly between P(H) and P(L) from the own stream (C8).
- Seller's opening (t = 0): the maximum bid e. Final response (seller, t = T): the same acceptance rule as
  the last instant (u(b) >= L_prev or u(b) > end_margin), not C9.
Instance 1: nash_div = 1.7 (as published). Instance 2: nash_div = 2.0 (the "straight line" Nash estimate
of the author's comment). end_margin = 0.2 in both.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

# (start time, end time, (a, b) at start, (a, b) at end): L = a + b*N, linear in time between the knots
_KNOTS = ((0.2, 0.9, 0.0), (0.5, 0.3, 0.7), (0.9, 0.15, 0.85), (0.98, 0.05, 0.95), (0.995, 0.0, 1.0),
          (0.999, -0.35, 1.35))


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class AgentGG(Strategy):
    name = "lit_agentgg"

    def __init__(self, nash_div: float = 1.7, end_margin: float = 0.2, random_until: float = 0.3):
        if nash_div < 1.0 or not 0.0 <= end_margin < 1.0:
            raise ValueError("need nash_div >= 1 and 0 <= end_margin < 1")
        self.nash_div = float(nash_div)
        self.end_margin = float(end_margin)
        self.random_until = float(random_until)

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
        self.L_prev = np.ones(self.n)
        self.N = np.zeros(self.n)
        self.replies = 0          # own turns with a standing offer so far in this game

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

    def lower(self, time):
        """AgentGG's lower threshold L(time) for every match (N per match)."""
        if time < 0.01:
            return np.full(self.n, 0.9999)
        if time < 0.02:
            return np.full(self.n, 0.99)
        if time < 0.2:
            return np.full(self.n, 0.99 - 0.5 * (time - 0.02))
        for (t0, a0, b0), (t1, a1, b1) in zip(_KNOTS[:-1], _KNOTS[1:]):
            if time < t1:
                p0, p1 = a0 + b0 * self.N, a1 + b1 * self.N
                return np.clip(p0 - (p0 - p1) / (t1 - t0) * (time - t0), 0.0, 1.0)
        return np.clip(-0.4 + 1.4 * self.N, 0.0, 1.0)

    def act(self, obs):
        t, b = obs.t, obs.standing
        time = min(t / (self.config.T - 1), 1.0)
        has = b != NO_PRICE
        ir = has & (self.s * (b - self.r) >= 0) & ~self.hopeless
        if t == 0:
            return make_actions(np.full(self.n, self.e, np.int64), walk=self.hopeless)
        ub = self.util(b)
        last_instant = obs.final_response or time >= 0.9989
        acc = ir & ((ub >= self.L_prev) | (last_instant & (ub > self.end_margin)))
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        self.replies += 1
        if self.replies <= 2:     # the estimation window: the opponent's first two offers
            m = self.util(offers_by(opponent_role(self.role), obs.offers, t)).max(axis=1)
            self.N = (1.0 - m) / self.nash_div + m
        L = self.lower(time)
        H = L + 0.1 * (1.0 - L)
        p_lo, p_hi = self.price(L), self.price(H)
        if time < self.random_until:
            a, z = np.minimum(p_lo, p_hi), np.maximum(p_lo, p_hi)
            offer = self.rng.integers(a, z, endpoint=True)
        else:
            offer = p_lo
        self.L_prev = L
        return make_actions(np.clip(offer, self.lo, self.hi), accept=acc, walk=self.hopeless)
