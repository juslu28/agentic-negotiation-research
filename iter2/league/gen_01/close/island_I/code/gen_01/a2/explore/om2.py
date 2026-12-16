"""Decoy-channel delegate (a2). Fractions are of my own room R (seller 100 - c, buyer v): a price "at
fraction x" leaves me x * R.

* Hard floor ``fh``: I never offer or accept anything that leaves me less than fh * R.
* Flat offers: every offer I make is the price at fraction ``fr`` (> fh) moved ``d`` points further in my
  favour. An opponent that holds out and then comes back ``d`` points inside my last offer (the common
  last-minute ultimatum) lands exactly on fraction fr; one that cannot afford it offers its own limit,
  which I take whenever it clears my floor. So the patient taker is offered a clear, good path.
* Last move as buyer: take a last ask that clears my floor; otherwise bid the price at fraction ``g``.
* Before the end I accept only clearly good standing offers (``s_acc`` / ``b_acc``, by round).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class Channel(Strategy):
    name = "channel"

    def __init__(self, fh_s=0.35, fr_s=0.5, d_s=20, fh_b=0.35, fr_b=0.5, d_b=20, g=0.55,
                 s_acc=(0.9, 0.9, 0.45, 0.9), b_acc=(0.6, 0.55, 0.5, 0.5)):
        self.fh_s, self.fr_s, self.d_s = float(fh_s), float(fr_s), int(d_s)
        self.fh_b, self.fr_b, self.d_b, self.g = float(fh_b), float(fr_b), int(d_b), float(g)
        self.s_acc, self.b_acc = tuple(s_acc), tuple(b_acc)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sg = 1.0 if self.seller else -1.0
        v = np.asarray(self.value, np.float64)
        self.room = np.maximum((cfg.price_max - v) if self.seller else (v - cfg.price_min), 1e-9)
        self.lim = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)
        if self.seller:
            self.flat = np.minimum(self.px(self.fr_s) + self.d_s, cfg.price_max)
        else:
            self.flat = np.maximum(self.px(self.fr_b) - self.d_b, cfg.price_min)

    def px(self, x):
        """Price at fraction x of my room, rounded in my favour, never worse than my limit."""
        cfg = self.config
        p = self.value + self.sg * x * self.room
        p = np.where(np.abs(p - np.round(p)) < 1e-9, np.round(p), p)
        if self.seller:
            p = np.maximum(np.ceil(p).astype(np.int64), self.lim)
        else:
            p = np.minimum(np.floor(p).astype(np.int64), self.lim)
        return np.clip(p, cfg.price_min, cfg.price_max)

    def act(self, obs):
        n, t = self.n, obs.t
        st = np.asarray(obs.standing, np.int64)
        has = st != NO_PRICE
        y = np.where(has, self.sg * (st - self.value) / self.room, -1.0)     # what the standing offer leaves me
        fh = self.fh_s if self.seller else self.fh_b
        ok = has & (y >= fh) & (y >= 0)
        k = t // 2
        if obs.final_response:
            return make_actions(np.zeros(n, np.int64), accept=ok, walk=~ok)
        if self.seller:
            thr = self.s_acc[k - 1] if k >= 1 else 2.0
            acc = ok & ((y >= thr) | (st >= self.flat))
            return make_actions(self.flat, accept=acc)
        if k < 4:
            acc = ok & ((y >= self.b_acc[k]) | (st <= self.flat))
            return make_actions(self.flat, accept=acc)
        return make_actions(self.px(max(self.g, fh)), accept=ok)
