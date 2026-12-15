"""OMAC (Chen & Weiss; ANAC 2012), single-issue version. F2 family ``omac``.

Sources: Chen, S., & Weiss, G. (2012). An efficient and adaptive approach to negotiation in complex
environments. In *ECAI 2012* (FAIA 242), 228-233. doi:10.3233/978-1-61499-098-7-228. Chen, S., & Weiss, G.
(2014). OMAC: A discrete wavelet transformation based negotiation agent. In *Novel Insights in Agent-based
Complex Automated Negotiation* (SCI 535), 187-196. Springer. Reconstructed from the published descriptions
[paper level; constants ours where noted].

Mechanism (as published). OMAC ("opponent modeling and adaptive concession") records the best utility the
opponent offered in each time interval, extracts the main trend of that series with a discrete wavelet
transformation (DWT), and forecasts it with a cubic smoothing spline. The forecast gives the best utility
u_hat the opponent is expected to offer and the time t_hat at which it will offer it. If u_hat is acceptable
(not below the agent's reserved-utility curve rho(t)), the agent concedes linearly in time from its
previous target u_l (set at time t_l) toward u_hat, reaching it at t_hat:
R(t) = u_hat + (u_l - u_hat)(t_hat - t)/(t_hat - t_l). Otherwise it follows the conservative curve rho(t).
It accepts an offer at least as good as its current target.

Single-issue adaptation (conventions C1-C10 of research/literature_library.md; tau = min(t/(T-1), 1)):
- Intervals are the opponent's offer turns, so the series is M_k = max(u(O_1), ..., u(O_k)) at clocks x_k.
- With at most five points per game, the DWT trend plus spline forecast reduces to a least-squares line
  through (x_k, M_k) (needs m >= 2 offers). Its forecast on [tau, 1] peaks at the deadline when the slope
  is positive (t_hat = 1, u_hat = the line at 1), else now (t_hat = tau, u_hat = M_m); u_hat is clipped
  to [u_best, 1].
- Reserved-utility curve (constants ours): rho(tau) = 1 - (1 - u_min) tau^(1/beta), a Boulware curve.
- Target: if m >= 2 and u_hat >= rho(tau): R = the interpolation above (no concession if u_hat >= u_l);
  otherwise R = min(u_l, rho(tau)). Then R = max(R, u_best). Offer P(R); accept iff u(b) >= R.
- Seller's opening: e (R = 1). Final response: accept iff u(b) >= u_min (with u_min = 0 this is C9).
Instance 1: beta = 0.3, u_min = 0. Instance 2: beta = 0.6, u_min = 0.2.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class OMAC(Strategy):
    name = "lit_omac"

    def __init__(self, beta: float = 0.3, u_min: float = 0.0):
        if beta <= 0 or not 0.0 <= u_min < 1.0:
            raise ValueError("need beta > 0 and 0 <= u_min < 1")
        self.beta = float(beta)
        self.u_min = float(u_min)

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
        self.u_l = np.ones(self.n)      # previous target
        self.t_l = 0.0                  # clock of the previous target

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

    def forecast(self, u, t):
        """(u_hat, t_hat): the trend line of the running best utility, forecast on [tau, 1]."""
        T = self.config.T
        par = 1 if self.s > 0 else 0              # the opponent's offer turns
        x = np.arange(par, t, 2, dtype=np.float64) / (T - 1)
        M = np.maximum.accumulate(u, axis=1)
        xc = x - x.mean()
        slope = (M - M.mean(axis=1, keepdims=True)) @ xc / float(xc @ xc)
        at_end = M.mean(axis=1) + slope * (1.0 - x.mean())
        best = M[:, -1]
        rising = slope > 0
        u_hat = np.clip(np.where(rising, at_end, best), best, 1.0)
        return u_hat, rising

    def act(self, obs):
        t, b = obs.t, obs.standing
        ir = (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        ub = self.util(b)
        if obs.final_response:
            acc = ir & (ub >= self.u_min)
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if t == 0:
            return make_actions(np.full(self.n, self.e, np.int64), walk=self.hopeless)
        tau = min(t / (self.config.T - 1), 1.0)
        u = self.util(offers_by(opponent_role(self.role), obs.offers, t))
        u_best = u.max(axis=1)
        rho = 1.0 - (1.0 - self.u_min) * tau ** (1.0 / self.beta)
        R = np.minimum(self.u_l, rho)
        if u.shape[1] >= 2:
            u_hat, rising = self.forecast(u, t)
            t_hat = np.where(rising, 1.0, tau)
            frac = (tau - self.t_l) / np.maximum(t_hat - self.t_l, 1e-12)
            interp = self.u_l - (self.u_l - u_hat) * np.minimum(frac, 1.0)
            interp = np.where(u_hat >= self.u_l, self.u_l, interp)
            R = np.where(u_hat >= rho, interp, R)
        R = np.maximum(R, u_best)
        self.u_l, self.t_l = R, tau
        acc = ir & (ub >= R)
        return make_actions(self.price(R), accept=acc, walk=self.hopeless)
