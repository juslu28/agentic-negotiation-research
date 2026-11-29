"""Gjerstad-Dickhaut belief trader (Gjerstad & Dickhaut 1998), single-issue version.

Development-half literature family; spec in ``research/literature_library.md``.
The delegate believes that a price p is accepted with probability
qh(p) = N/(N + M), counted from the current game: for a seller,
N = B(>= p) + kappa*P0(p) (buyer offers at or above p plus a prior pseudo-count,
P0 = share of the public value grid at or above p) and
M = RA(<= p) + kappa*(1 - P0(p)) (own earlier asks at or below p, each rejected
by a counter-offer); the buyer is the mirror image. It offers the IR price that
maximizes gain*qh (ties: the higher qh, then the less extreme price) and accepts
a standing offer whose gain is at least (1 - q) times that maximum. Final
response: any IR offer. Instance 1: kappa = 2; instance 2: kappa = 0.5.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


class GjerstadDickhautTrader(Strategy):
    name = "lit_gjerstad_dickhaut"

    def __init__(self, kappa: float = 2.0):
        if kappa <= 0:
            raise ValueError("kappa must be > 0")
        self.kappa = float(kappa)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.s = 1 if self.role == SELLER else -1
        self.r = reservation_price(self.role, self.value)
        self.e = cfg.price_max if self.s > 0 else cfg.price_min
        self.hopeless = self.s * (self.e - self.r) < 0
        self.lo = np.clip(np.minimum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.hi = np.clip(np.maximum(self.r, self.e), cfg.price_min, cfg.price_max)
        self.prices = np.arange(cfg.price_min, cfg.price_max + 1)
        if self.s > 0:   # P(buyer value >= p)
            self.p0 = (cfg.value_grid[None, :] >= self.prices[:, None] - 1e-9).mean(axis=1)
        else:            # P(seller cost <= p)
            self.p0 = (cfg.cost_grid[None, :] <= self.prices[:, None] + 1e-9).mean(axis=1)
        self.gain = (self.s * (self.prices[None, :] - self.r[:, None])).astype(np.float64)

    def reply(self, obs, offer, accept):
        b = obs.standing
        acc = np.asarray(accept, bool) & (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if obs.t == 0:
            acc = np.zeros(self.n, bool)
        return make_actions(np.clip(offer, self.lo, self.hi), accept=acc, walk=self.hopeless)

    def _counts(self, x, at_or_above: bool):
        """[n, P]: how many entries of each row of ``x`` are >= (or <=) each price."""
        n, npr = self.n, self.prices.size
        if x.shape[1] == 0:
            return np.zeros((n, npr))
        ok = x != NO_PRICE
        idx = np.clip(x - self.config.price_min, 0, npr - 1)
        flat = (np.arange(n)[:, None] * npr + idx)[ok]
        hist = np.bincount(flat, minlength=n * npr).reshape(n, npr).astype(np.float64)
        if at_or_above:
            return np.cumsum(hist[:, ::-1], axis=1)[:, ::-1]
        return np.cumsum(hist, axis=1)

    def act(self, obs):
        if obs.final_response:
            return self.reply(obs, None, np.ones(self.n, bool))
        opp = offers_by(opponent_role(self.role), obs.offers, obs.t)
        own = offers_by(self.role, obs.offers, obs.t)
        seller = self.s > 0
        k = self.kappa
        nn = self._counts(opp, at_or_above=seller) + k * self.p0[None, :]
        mm = self._counts(own, at_or_above=not seller) + k * (1.0 - self.p0[None, :])
        qh = nn / (nn + mm)
        ev = np.where(self.gain >= 0, self.gain * qh, -np.inf)
        best = ev.max(axis=1)
        tie = ev >= (best - 1e-12 * np.maximum(1.0, np.abs(best)))[:, None]
        key = np.where(tie, qh, -1.0)
        cand = tie & (key >= key.max(axis=1)[:, None] - 1e-12)
        if seller:   # the less extreme price: the lowest ask
            idx = np.argmax(cand, axis=1)
        else:        # the highest bid
            idx = self.prices.size - 1 - np.argmax(cand[:, ::-1], axis=1)
        offer = self.prices[idx]
        gb = self.s * (obs.standing - self.r)
        return self.reply(obs, offer, gb >= (1.0 - self.config.q) * best)
