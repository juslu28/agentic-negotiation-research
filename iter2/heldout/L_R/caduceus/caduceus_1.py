"""Caduceus-style portfolio-of-experts delegate (instance 1: tough-weighted).

Source: Gunes, Arditi & Aydogan (2017), "Collective voice of experts in
multilateral negotiation" (ANAC 2016 winner Caduceus); voting rules after the
CaduceusDC16 description in Aydogan et al. (2021). Independent single-issue
re-implementation from the spec. Five in-delegate experts (Boulware, Linear,
Conceder, Hardliner, absolute tit-for-tat) vote on acceptance (weighted half
or more) and the offer is the weighted median of the experts' offers.
Weights: Boulware 0.30, Hardliner 0.25, TFT 0.20, Linear 0.15, Conceder 0.10.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import SELLER, Actions, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price

# Expert order: Boulware, Linear, Conceder, Hardliner, TFT.
_PSI = (0.2, 1.0, 5.0)
_HARD_MARGIN = 25
_DEFAULT_TFT_STEP = 5.0
_TOL = 1e-9


class CaduceusToughWeighted(Strategy):
    name = "caduceus_1"

    def __init__(self, weights=(0.30, 0.15, 0.10, 0.25, 0.20)):
        w = np.asarray(weights, dtype=np.float64)
        if w.shape != (5,) or np.any(w < 0) or w.sum() <= 0:
            raise ValueError("need five non-negative weights")
        self.weights = w

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.e = cfg.price_max if self.seller else cfg.price_min
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        # Own IR range [lo, hi] inside the price range (degenerate if hopeless).
        if self.seller:
            self.lo = np.minimum(self.res, cfg.price_max)
            self.hi = np.full(self.n, cfg.price_max, np.int64)
        else:
            self.lo = np.full(self.n, cfg.price_min, np.int64)
            self.hi = np.maximum(self.res, cfg.price_min)

    # -- helpers --------------------------------------------------------------
    def _round_own(self, x):
        x = np.asarray(x, dtype=np.float64)
        near = np.round(x)
        x = np.where(np.abs(x - near) <= _TOL, near, x)
        r = np.ceil(x) if self.seller else np.floor(x)
        return np.clip(r, self.lo, self.hi).astype(np.int64)

    def _better(self, a, b):
        return a >= b if self.seller else a <= b

    def _time_offer(self, tau, psi):
        e = float(self.e)
        return self._round_own(e + (self.res - e) * tau ** (1.0 / psi))

    # -- turn -----------------------------------------------------------------
    def act(self, obs) -> Actions:
        n, t, cfg = self.n, obs.t, self.config
        stand = obs.standing
        has = (stand >= 0) if t >= 1 else np.zeros(n, bool)
        ir = has & self._better(stand, self.res)
        if obs.final_response:
            offers = np.zeros((5, n), np.int64)
        else:
            tau = min(t / (cfg.T - 1), 1.0)
            offers = np.empty((5, n), np.int64)
            for k, psi in enumerate(_PSI):
                offers[k] = self._time_offer(tau, psi)
            offers[3] = self._round_own(np.clip(self.res + self.s * _HARD_MARGIN, cfg.price_min, cfg.price_max))
            if t <= 1:
                tft = np.full(n, self.e, np.float64)
            else:
                opp = offers_by(opponent_role(self.role), obs.offers, t)
                if opp.shape[1] < 2:
                    step = np.full(n, _DEFAULT_TFT_STEP * (19.0 / (cfg.T - 1) if cfg.value_mode == "ordered" else 1.0))  # D-017 rescaling
                else:
                    step = (self.s * (opp[:, -1] - opp[:, -2])).astype(np.float64)
                tft = obs.own_last.astype(np.float64) - self.s * step
            offers[4] = self._round_own(np.clip(tft, self.lo, self.hi))
        # Votes to accept.
        acc_votes = np.empty((5, n), bool)
        if obs.final_response:
            acc_votes[:] = ir
            acc_votes[3] = ir & self._better(stand, self._round_own(
                np.clip(self.res + self.s * _HARD_MARGIN, cfg.price_min, cfg.price_max)))
        else:
            for k in range(5):
                acc_votes[k] = ir & self._better(stand, offers[k])
        total = self.weights.sum()
        w_acc = (self.weights[:, None] * acc_votes).sum(axis=0)
        accept = ir & (w_acc >= 0.5 * total - _TOL)
        accept &= ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(n, np.int64), accept=accept, walk=~accept)
        # Weighted median, ordered best to worst for the delegate.
        key = -offers if self.seller else offers
        order = np.argsort(key, axis=0, kind="stable")
        so = np.take_along_axis(offers, order, axis=0)
        cw = np.cumsum(self.weights[order], axis=0)
        idx = np.argmax(cw >= 0.5 * total - _TOL, axis=0)
        price = so[idx, np.arange(n)]
        price = np.clip(price, np.maximum(self.lo, cfg.price_min), np.minimum(self.hi, cfg.price_max))
        return make_actions(price.astype(np.int64), accept=accept, walk=self.hopeless)
