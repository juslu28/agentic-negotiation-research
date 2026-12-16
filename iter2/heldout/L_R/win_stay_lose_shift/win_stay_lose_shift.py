"""Win-stay lose-shift (Nowak & Sigmund 1993), adapted to concession moves.

Development-half literature family; spec in ``research/literature_library.md``.
Moves are CONCEDE (own utility position y drops by ``delta``) and HOLD. After the
opening at the extreme price the first move is CONCEDE; afterwards the delegate
repeats its previous move after a "win" (the opponent's latest offer conceded at
least ``eps`` in own utility) and switches move after a "loss". It offers P(y),
accepts a standing offer at least as good as that offer, and accepts any IR
offer at the final response. Instance 1: delta = 0.1, eps = 0.01; instance 2:
delta = 0.2.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


def _snap(x):
    x = np.asarray(x, dtype=np.float64)
    r = np.round(x)
    return np.where(np.abs(x - r) < 1e-9, r, x)


class WinStayLoseShift(Strategy):
    name = "lit_win_stay_lose_shift"

    def __init__(self, delta: float = 0.1, eps: float = 0.01):
        if not 0.0 < delta <= 1.0 or eps < 0.0:
            raise ValueError("need 0 < delta <= 1 and eps >= 0")
        self.delta = float(delta)
        self.eps = float(eps)

    # -- library conventions C1-C3 and C6 ---------------------------------------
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
        self.y = np.ones(self.n)
        k = (19.0 / (cfg.T - 1) if cfg.value_mode == "ordered" else 1.0)   # D-017 rescaling (iteration 2)
        self.delta_g, self.eps_g = self.delta * k, self.eps * k
        self.move = np.ones(self.n, np.int64)      # 1 = CONCEDE, 0 = HOLD
        self.own_turns = 0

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

    # -- the family -----------------------------------------------------------------
    def act(self, obs):
        if obs.final_response:
            return self.reply(obs, None, np.ones(self.n, bool))
        if self.own_turns >= 1:
            if self.own_turns == 1:
                move = np.ones(self.n, np.int64)
            else:
                opp = offers_by(opponent_role(self.role), obs.offers, obs.t)
                if opp.shape[1] >= 2:
                    u = self.util(opp[:, -2:])
                    win = (u[:, 1] - u[:, 0]) >= self.eps_g
                else:
                    win = np.zeros(self.n, bool)
                move = np.where(win, self.move, 1 - self.move)
            self.y = np.where(move == 1, np.maximum(0.0, self.y - self.delta_g), self.y)
            self.move = move
        self.own_turns += 1
        offer = self.price(self.y)
        return self.reply(obs, offer, self.s * (obs.standing - offer) >= 0)
