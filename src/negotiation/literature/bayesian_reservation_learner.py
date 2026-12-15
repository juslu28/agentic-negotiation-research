"""Bayesian reservation learner (F2 family ``bayesian-reservation-learner``).

Ported unchanged from iteration 1's held-out pool (heldout/L_R/bayesian-reservation-learner/, both files),
with the two instances as constructor parameters: instance 1 sigma_f = 0.2, delta = 0; instance 2
sigma_f = 0.35, delta = 3. Iteration-1 family implemented from the published description (Zeng & Sycara 1998,
Bayesian learning in negotiation) and the single-issue adaptation spec: a
posterior over the opponent's reservation value on the public value grid,
updated by Bayes' rule from each opponent offer, with offers placed at the
posterior mean moved delta points toward the opponent.

E2 check: the prior is uniform over the opponent values strictly beyond the own value (w >= ceil(c) for a
seller, w <= floor(v) for a buyer), which is exactly the ordered prior of E2, and the likelihood uses the
clock s/(T - 1); no change was needed.
"""
from __future__ import annotations

import math

import numpy as np

from negotiation.core import (
    ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy,
)


class BayesianReservationLearner(Strategy):
    name = "lit_bayesian_reservation_learner"

    def __init__(self, sigma_f: float = 0.2, delta: int = 0):
        if sigma_f <= 0 or delta < 0:
            raise ValueError("need sigma_f > 0 and delta >= 0")
        self.SIGMA_F = float(sigma_f)
        self.DELTA = int(delta)

    def _snap(self, x):
        x = np.asarray(x, dtype=np.float64)
        r = np.round(x)
        return np.where(np.abs(x - r) < 1e-9, r, x)

    def reset_match(self, info) -> None:
        super().reset_match(info)
        self._tables = None     # log-likelihood tables, built lazily from EnvConfig

    def start_game(self, start) -> None:
        super().start_game(start)
        self._logp = None       # per-game posterior (log scale), built lazily
        self._done = 0          # next turn index not yet folded into the posterior

    def _build_tables(self):
        """tab[s][o - price_min, g] = log-likelihood of opponent offer o at turn s
        under hypothesis g (last row: no offer, 0)."""
        cfg = self.config
        seller = self.role == SELLER
        grid = cfg.value_grid if seller else cfg.cost_grid
        eo = float(cfg.price_min if seller else cfg.price_max)
        w = grid[None, :]
        room = np.abs(eo - w)
        safe_room = np.where(room > 0, room, 1.0)
        prices = np.arange(cfg.price_min, cfg.price_max + 1, dtype=np.float64)[:, None]
        ir = (prices <= w) if seller else (prices >= w)
        f = np.abs(prices - w) / safe_room
        tabs = {}
        for s in range(1 if seller else 0, cfg.T, 2):
            x = s / (cfg.T - 1)
            z = (f - (1.0 - x)) / self.SIGMA_F
            ll = np.where(ir, -0.5 * z * z - np.log(safe_room), -np.inf)
            tabs[s] = np.vstack([ll, np.zeros((1, grid.shape[0]))]).astype(np.float32)
        self._tables = tabs

    def _posterior_mean(self, obs, r):
        """Posterior mean w_hat of the opponent's value (r where no mass)."""
        cfg = self.config
        seller = self.role == SELLER
        grid = cfg.value_grid if seller else cfg.cost_grid   # opponent's grid
        eo = float(cfg.price_min if seller else cfg.price_max)  # opponent's extreme price
        if self._tables is None:
            self._build_tables()
        if self._logp is None:
            w = grid[None, :]
            rr = r[:, None].astype(np.float64)
            feasible = ((w >= rr) if seller else (w <= rr)) & (np.abs(eo - w) > 0)
            self._logp = np.where(feasible, 0.0, -np.inf).astype(np.float32)  # uniform prior
            self._done = 1 if seller else 0
            self._grid32 = grid.astype(np.float32)
        logp = self._logp
        npr = cfg.price_max - cfg.price_min + 1
        par = 1 if seller else 0
        start = self._done if (self._done % 2) == par else self._done + 1
        act_rows = np.flatnonzero(obs.active)
        full = act_rows.shape[0] == self.n
        sub = logp if full else logp[act_rows]
        for s in range(start, obs.t, 2):
            o = obs.offers[act_rows, s].astype(np.int64) - cfg.price_min
            idx = np.where((o >= 0) & (o < npr), o, npr)     # NO_PRICE -> zero row
            sub += self._tables[s][idx]
        if not full:
            logp[act_rows] = sub
        self._done = obs.t
        mx = sub.max(axis=1, keepdims=True)
        ok = np.isfinite(mx[:, 0])
        sub = sub - np.where(np.isfinite(mx), mx, np.float32(0.0))
        np.exp(sub, out=sub)
        tot = sub.sum(axis=1, dtype=np.float64)
        mean_a = (sub @ self._grid32).astype(np.float64) / np.where(tot > 0, tot, 1.0)
        mean = r.astype(np.float64)
        good = ok & (tot > 0)
        mean[act_rows[good]] = mean_a[good]
        return mean

    def act(self, obs) -> Actions:
        cfg = self.config
        n = self.n
        s = 1 if self.role == SELLER else -1
        c = np.asarray(self.value, dtype=np.float64)
        r = (np.ceil(self._snap(c)) if s > 0 else np.floor(self._snap(c))).astype(np.int64)
        e = cfg.price_max if s > 0 else cfg.price_min
        room_own = s * (e - r)
        no_ir = room_own < 0                                 # C1: walk at every turn

        b = obs.standing.astype(np.int64)
        has = b != NO_PRICE
        b_ir = has & ((b >= r) if s > 0 else (b <= r))

        if obs.final_response:                               # C9
            kind = np.where(b_ir & ~no_ir, ACCEPT, WALK).astype(np.int64)
            return Actions(kind, np.full(n, cfg.price_min, dtype=np.int64))

        w_hat = self._posterior_mean(obs, r)
        w_hat = self._snap(w_hat)
        if s > 0:
            raw = np.floor(w_hat) - self.DELTA
            lo, hi = r, np.full(n, e)
        else:
            raw = np.ceil(w_hat) + self.DELTA
            lo, hi = np.full(n, e), r
        price = np.clip(raw, lo, np.maximum(lo, hi))
        price = np.clip(price, cfg.price_min, cfg.price_max).astype(np.int64)

        better = (b >= price) if s > 0 else (b <= price)
        accept = b_ir & better & (obs.t > 0)
        kind = np.where(accept, ACCEPT, OFFER).astype(np.int64)
        kind = np.where(no_ir, WALK, kind)
        return Actions(kind, price)
