"""Floor-and-read delegate (a2, lens: opponent modeling).

Own "room" R: 100 - c for a seller, v for a buyer. A fraction x of the room is the price that leaves
me a surplus of x * R. Two ideas:
* a hard floor f: I never offer or accept a price that leaves me less than f * R (so the most any
  opponent can take from me is the posted-price outcome);
* read the opponent: offers are individually rational, so they bound its value; a seller whose asks
  stopped moving is at its limit or firm (accept), one still conceding can be pressed (ultimatum).
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions


class FloorRead(Strategy):
    name = "floor_read"

    def __init__(self, fs=0.4, fb=0.45, s_off=(1.0, 1.0, 0.9, 0.8, 0.6), s_acc=(0.6, 0.5, 0.45, 0.4),
                 s_trk=2.0, b_off=(1.0, 1.0, 0.9, 0.8), b_acc=(0.6, 0.55, 0.5, 0.5), b_u=0.6, b_d0=0.05,
                 b_dk=0.5, b_flat=1, s_lp=-1):
        self.fs, self.fb = float(fs), float(fb)
        self.s_off, self.s_acc, self.s_trk = tuple(s_off), tuple(s_acc), float(s_trk)
        self.b_off, self.b_acc = tuple(b_off), tuple(b_acc)
        self.b_u, self.b_d0, self.b_dk, self.b_flat = float(b_u), float(b_d0), float(b_dk), int(b_flat)
        self.s_lp = int(s_lp)      # >= 0: my last ask is my floor price plus this many points

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sg = 1.0 if self.seller else -1.0
        v = np.asarray(self.value, np.float64)
        self.room = np.maximum((cfg.price_max - v) if self.seller else (v - cfg.price_min), 1e-9)
        self.lim = (np.ceil(v) if self.seller else np.floor(v)).astype(np.int64)

    def px(self, x):
        """Price at fraction x of my room, rounded in my favour, never worse than my limit."""
        cfg = self.config
        p = self.value + self.sg * np.asarray(x, np.float64) * self.room
        p = np.where(np.abs(p - np.round(p)) < 1e-9, np.round(p), p)
        if self.seller:
            p = np.maximum(np.ceil(p).astype(np.int64), self.lim)
        else:
            p = np.minimum(np.floor(p).astype(np.int64), self.lim)
        return np.clip(p, cfg.price_min, cfg.price_max)

    def frac(self, price):
        """My surplus at ``price`` as a fraction of my room (-1 where there is no price)."""
        return np.where(price != NO_PRICE, self.sg * (price - self.value) / self.room, -1.0)

    def act(self, obs):
        n, t = self.n, obs.t
        st = np.asarray(obs.standing, np.int64)
        y = self.frac(st)
        f = self.fs if self.seller else self.fb
        has = st != NO_PRICE
        k = t // 2
        if obs.final_response:
            acc = has & (y >= f) & (y >= 0)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if self.seller:
            x = np.full(n, max(self.s_off[k], f))
            if k == 4 and t >= 1:
                x = np.maximum(f, np.minimum(x, np.maximum(y, 0.0) + self.s_trk))
            my = self.px(x)
            if k == 4 and self.s_lp >= 0:
                my = np.minimum(self.px(np.full(n, f)) + self.s_lp, self.config.price_max)
            if self.s_lp == -3 and k >= 3:      # readable floor: my last step, three times over, below my last ask
                F = self.px(np.full(n, f))
                if k == 3:
                    my = F + 4 * (np.maximum(my - F, 0) // 4)
                else:
                    prev = np.where(obs.own_last != NO_PRICE, obs.own_last, F)
                    my = F + 3 * (np.maximum(prev - F, 0) // 4)
            thr = max(self.s_acc[k - 1], f) if k >= 1 else 2.0
            acc = has & (y >= 0) & ((y >= thr) | ((st >= my) & (y >= f)))
            return make_actions(my, accept=acc)
        # buyer
        if k < 4:
            my = self.px(np.full(n, max(self.b_off[k], f)))
            thr = max(self.b_acc[k], f)
            acc = has & (y >= 0) & ((y >= thr) | ((st <= my) & (y >= f)))
            return make_actions(my, accept=acc)
        # buyer's last move (turn T - 1): accept, or one take-it-or-leave-it bid
        o = np.asarray(obs.offers, np.int64)
        a6, a4 = o[:, t - 3], o[:, t - 5]
        step = np.where((a6 != NO_PRICE), np.maximum(a6 - st, 0), 0) / self.room     # last concession
        flat = (a6 == st) if self.b_flat == 1 else ((a6 == st) & (a4 == st))
        if self.b_flat == 0:
            flat = np.zeros(n, bool)
        acc = has & (y >= 0) & ((y >= max(self.b_u, f)) | ((y >= f) & flat))
        x = np.maximum(f, y + self.b_d0 + self.b_dk * step)
        return make_actions(self.px(x), accept=acc)
