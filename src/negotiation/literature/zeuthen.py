"""Zeuthen risk strategy (Zeuthen 1930; Harsanyi 1956; Rosenschein & Zlotkin 1994).

Development-half literature family; spec in ``research/literature_library.md``.
x is the delegate's current position (its previous offer; the extreme price before
its first offer). With own gain g(p) = s(p - r) and the opponent's estimated gain
go(p) = -s(p - rhat) (rhat: the convention-C7 estimate of the opponent's
reservation from the public prior and the IR-consistency of its offers):
risk_me = (g(x) - max(g(b), 0))/g(x) and risk_opp = (go(b) - max(go(x), 0))/go(b)
(0 when the denominator is not positive). If the standing offer b is at least as
good as x, accept; if risk_me > risk_opp, hold at x; otherwise concede to the
first price from x toward b (b excluded) at which risk_me > risk_opp, or accept b
if there is none. Final response: any IR offer. Instance 1: as above; instance 2
(strict monotonic concession protocol): also walk when the rule says hold and
neither of the opponent's last two offers moved at least one point toward the
delegate.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, offers_by, opponent_role, reservation_price


class ZeuthenRisk(Strategy):
    name = "lit_zeuthen"

    def __init__(self, strict: bool = False):
        self.strict = bool(strict)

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
        self.x = np.full(self.n, self.e, np.int64)
        grid = np.sort(np.asarray(cfg.value_grid if self.s > 0 else cfg.cost_grid, np.float64))
        self.grid = grid
        self.cum = np.concatenate([[0.0], np.cumsum(grid)])

    def opp_estimate(self, opp):
        """Convention C7: mean of the opponent's grid values consistent with IR offers and trade."""
        g, cum = self.grid, self.cum
        r = self.r.astype(np.float64)
        if self.s > 0:
            bound = r if opp.shape[1] == 0 else np.maximum(r, opp.max(axis=1))
            idx = np.searchsorted(g, bound - 1e-9, side="left")
            cnt = g.size - idx
            est = (cum[-1] - cum[idx]) / np.maximum(cnt, 1)
        else:
            bound = r if opp.shape[1] == 0 else np.minimum(r, opp.min(axis=1))
            cnt = np.searchsorted(g, bound + 1e-9, side="right")
            est = cum[cnt] / np.maximum(cnt, 1)
        return np.where(cnt > 0, est, bound)

    def reply(self, obs, offer, accept, walk):
        b = obs.standing
        acc = np.asarray(accept, bool) & (b != NO_PRICE) & (self.s * (b - self.r) >= 0) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if obs.t == 0:
            acc = np.zeros(self.n, bool)
        return make_actions(np.clip(offer, self.lo, self.hi), accept=acc, walk=self.hopeless | walk)

    def act(self, obs):
        no_walk = np.zeros(self.n, bool)
        if obs.final_response:
            return self.reply(obs, None, np.ones(self.n, bool), no_walk)
        if obs.t == 0:
            return self.reply(obs, self.x, no_walk, no_walk)
        s, b, x = self.s, obs.standing.astype(np.float64), self.x.astype(np.float64)
        opp = offers_by(opponent_role(self.role), obs.offers, obs.t)
        est = self.opp_estimate(opp)
        r = self.r.astype(np.float64)
        gx, gb = s * (x - r), s * (b - r)
        gox, gob = -s * (x - est), -s * (b - est)
        risk_me = np.where(gx > 0, (gx - np.maximum(gb, 0.0)) / np.where(gx > 0, gx, 1.0), 0.0)
        risk_opp = np.where(gob > 0, (gob - np.maximum(gox, 0.0)) / np.where(gob > 0, gob, 1.0), 0.0)
        cross = s * (b - x) >= 0
        hold = ~cross & (risk_me > risk_opp)
        # concession scan over every integer price, restricted to those between x and b
        p = self.prices[None, :].astype(np.float64)
        gp, gop = s * (p - r[:, None]), -s * (p - est[:, None])
        rm = np.where(gp > 0, (gp - np.maximum(gb, 0.0)[:, None]) / np.where(gp > 0, gp, 1.0), 0.0)
        gobc = gob[:, None]
        ro = np.where(gobc > 0, (gobc - np.maximum(gop, 0.0)) / np.where(gobc > 0, gobc, 1.0), 0.0)
        if s > 0:   # scan downward from x: prices in (b, x], the largest qualifying one
            ok = (rm > ro) & (p > b[:, None]) & (p <= x[:, None])
            idx = self.prices.size - 1 - np.argmax(ok[:, ::-1], axis=1)
        else:       # scan upward from x: prices in [x, b), the smallest qualifying one
            ok = (rm > ro) & (p >= x[:, None]) & (p < b[:, None])
            idx = np.argmax(ok, axis=1)
        found = ok.any(axis=1)
        concede = ~cross & ~hold
        offer = np.where(concede & found, self.prices[idx], self.x)
        accept = cross | (concede & ~found)
        walk = no_walk
        if self.strict and opp.shape[1] >= 3:
            moves = s * np.diff(opp[:, -3:], axis=1)       # the opponent's last two moves toward the delegate
            walk = hold & (moves < 1).all(axis=1)
        self.x = np.where(accept | walk, self.x, offer).astype(np.int64)
        return self.reply(obs, offer, accept, walk)
