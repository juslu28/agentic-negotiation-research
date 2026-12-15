"""Aspiration adaptation (Sauermann & Selten 1962; Selten 1998), single-issue version.

Development-half literature family; spec in ``research/literature_library.md``.
The delegate holds an aspiration A (own utility), 1 at its first own turn (the
seller opens at its extreme price). At every own turn with a standing offer:
success if the opponent's latest offer conceded at least eps in own utility
(A <- min(1, A + up)); failure otherwise (A <- max(u(b), A - down)). It accepts
iff u(b) >= A (satisficing) and otherwise offers P(A). Final response: any IR
offer. Instance 1: eps = 0.01, up = 0.02, down = 0.10; instance 2: up = 0,
down = 0.05.

Iteration 2 (E2, ``value_mode == "ordered"``): eps, up and down are per-own-turn constants calibrated for
E0's 10 own turns (T = 20). In ordered-value configs they are rescaled to the same rate per unit of the
clock tau, i.e. multiplied by 19/(T - 1) (2.11 in E2), so the aspiration can still fall to the reservation
by the deadline. E0 and every independent-value config are unchanged.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class AspirationAdaptation(Strategy):
    name = "lit_aspiration_adaptation"

    def __init__(self, eps: float = 0.01, up: float = 0.02, down: float = 0.10):
        if eps < 0 or up < 0 or not 0 < down <= 1:
            raise ValueError("need eps >= 0, up >= 0 and 0 < down <= 1")
        self.eps = float(eps)
        self.up = float(up)
        self.down = float(down)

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
        self.A = np.ones(self.n)
        if cfg.value_mode == "ordered":           # iteration-2 rescaling (see module docstring)
            k = 19.0 / (cfg.T - 1)
            self.eps_g, self.up_g, self.down_g = self.eps * k, self.up * k, self.down * k
        else:
            self.eps_g, self.up_g, self.down_g = self.eps, self.up, self.down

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
        if obs.t == 0:
            return self.reply(obs, self.price(self.A), np.zeros(self.n, bool))
        opp = offers_by(opponent_role(self.role), obs.offers, obs.t)
        if opp.shape[1] >= 2:
            u = self.util(opp[:, -2:])
            success = (u[:, 1] - u[:, 0]) >= self.eps_g
        else:
            success = np.zeros(self.n, bool)
        ub = self.util(obs.standing)
        self.A = np.where(success, np.minimum(1.0, self.A + self.up_g), np.maximum(ub, self.A - self.down_g))
        return self.reply(obs, self.price(self.A), ub >= self.A)
