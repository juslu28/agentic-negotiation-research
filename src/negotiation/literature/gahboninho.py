"""Gahboninho (Ben Adar, Sofy & Elmalech 2013; ANAC 2011), single-issue version.

Development-half literature family; spec in ``research/literature_library.md``.
Probe phase (clock < tau_p): offer the extreme price and accept only offers worth
at least 0.95 of the own room. Afterwards the opponent's concession rate
rho = (u_m - u_1)/(m - 1) (own utility per opponent offer) picks the mode:
pressure (rho >= rho0) keeps the target at max(u_best, 1 - lam*tau); compromise
(rho < rho0) concedes toward the opponent's best offer,
target = u_best + (1 - u_best)(1 - z)^2 with z = (tau - tau_p)/(1 - tau_p). Offer
P(target), accept iff u(b) >= target; final response: the same test at tau = 1.
Instance 1: tau_p = 0.2, rho0 = 0.02, lam = 0.15; instance 2: tau_p = 0.3,
rho0 = 0.05, lam = 0.25.

Iteration 2 (E2, ``value_mode == "ordered"``): rho is a concession per opponent offer, and rho0 was set for
E0, where offers are 2/19 of the clock apart. In ordered-value configs rho0 is rescaled to the same rate per
unit of clock, i.e. multiplied by 19/(T - 1) (2.11 in E2). E0 and every independent-value config are
unchanged.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class Gahboninho(Strategy):
    name = "lit_gahboninho"

    def __init__(self, tau_p: float = 0.2, rho0: float = 0.02, lam: float = 0.15):
        if not 0.0 <= tau_p < 1.0 or lam < 0.0:
            raise ValueError("need 0 <= tau_p < 1 and lam >= 0")
        self.tau_p = float(tau_p)
        self.rho0 = float(rho0)
        self.lam = float(lam)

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
        tau = 1.0 if obs.final_response else min(obs.t / (self.config.T - 1), 1.0)
        ub_now = self.util(obs.standing)
        if tau < self.tau_p:
            return self.reply(obs, self.price(np.ones(self.n)), ub_now >= 0.95)
        u = self.util(offers_by(opponent_role(self.role), obs.offers, obs.t))
        m = u.shape[1]
        best = u.max(axis=1) if m else np.zeros(self.n)
        rho = (u[:, -1] - u[:, 0]) / (m - 1) if m >= 2 else np.zeros(self.n)
        rho0 = self.rho0 * 19.0 / (self.config.T - 1) if self.config.value_mode == "ordered" else self.rho0
        pressure = rho >= rho0
        z = min(max((tau - self.tau_p) / (1.0 - self.tau_p), 0.0), 1.0)
        target = np.where(pressure, np.maximum(best, 1.0 - self.lam * tau),
                          best + (1.0 - best) * (1.0 - z) ** 2)
        return self.reply(obs, self.price(target), ub_now >= target)
