"""q09_bayes_screener: a running Bayesian estimate of the other side's limit, probed by a price ladder.

Written in "concession space" (both roles run the same logic): a price p is mapped to
x = how far the OPPONENT has moved from its own extreme price, so a larger x is better for my
user.  My reservation is xr; the opponent's limit X is unknown.

I keep a probability weight for every possible limit X (a grid over the whole price range) and
rebuild it after every reply from four pieces of evidence:
  * the public prior: X is uniform between my reservation and the best conceivable limit;
  * a hard bound: the opponent never offers beyond its limit, so X >= its best offer so far;
  * my rejected probes: each offer y of mine that was turned down makes every limit X >= y less
    likely (multiplied by 1 - ``accept_rate``), because an opponent that could afford y would
    sometimes have taken it;
  * its concession curve: limits consistent with a time-dependent concession curve through all
    of its offers are up-weighted by ``boost``; at my last offer, an opponent that repeated its
    offer although I had just moved is taken to be standing on its limit.
My offers are probes read off that posterior: offer k asks for the price that the opponent could
afford with posterior probability ``reach[k]`` (a descending screening ladder: first only the
strongest types, then more), and my last offer maximises expected surplus
(y - xr) * P(X >= y).  I accept a standing offer at least as good as my planned probe; at my
last bid as the buyer I take a sure deal unless the gamble, discounted by ``trust``, is better;
as the seller I accept every individually rational final bid.  I never walk from a feasible game.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy, TurnObs
from negotiation.strategy_utils import make_actions, reservation_price

_POWERS = (0.2, 0.33, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 7.0, 10.0)


class BayesScreener(Strategy):
    name = "q09_bayes_screener"

    def __init__(self, reach_first: float = 0.10, reach_last: float = 0.55, accept_rate: float = 0.3,
                 boost: float = 150.0, trust: float = 0.85):
        self.reach_first = float(reach_first)
        self.reach_last = float(reach_last)
        self.accept_rate = float(accept_rate)
        self.boost = float(boost)
        self.trust = float(trust)

    # -- set-up: "concession space" ------------------------------------------
    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.is_seller = self.role == SELLER
        self.sgn = 1 if self.is_seller else -1
        self.ext = cfg.price_min if self.is_seller else cfg.price_max     # opponent's extreme price
        self.span = cfg.price_max - cfg.price_min
        res = reservation_price(self.role, self.value)
        self.xr = (self.sgn * (res - self.ext)).astype(np.int64)           # my reservation, in x
        if self.is_seller:
            top = int(np.floor(cfg.value_grid.max())) - cfg.price_min
        else:
            top = cfg.price_max - int(np.ceil(cfg.cost_grid.min()))
        top = min(max(top, 0), self.span)
        self.xmax = np.maximum(self.xr, top)                               # best conceivable limit
        self.hopeless = (self.xr > self.span) | (self.xr < 0)
        self.opp_par = 1 if self.is_seller else 0
        self.own_turns = cfg.T // 2                                        # offers each side can make
        self.y_prev = np.minimum(self.xmax, self.span).astype(np.int64)

    def _history(self, obs: TurnObs):
        """The opponent's offers so far in x (oldest first) and the turns at which it made them."""
        t = obs.t
        tk = np.arange(self.opp_par, t, 2)
        xo = self.sgn * (obs.offers[:, self.opp_par:t:2].astype(np.int64) - self.ext)
        return np.clip(xo, 0, self.span), tk

    def _send(self, obs: TurnObs, y: np.ndarray, acc: np.ndarray):
        cfg = self.config
        y = np.clip(np.maximum(y, self.xr), 0, self.span).astype(np.int64)
        self.y_prev = np.where(obs.active, y, self.y_prev)
        price = np.clip(self.ext + self.sgn * y, cfg.price_min, cfg.price_max)
        return make_actions(price, accept=acc, walk=self.hopeless)

    def _stalled(self, obs: TurnObs, xo: np.ndarray):
        """True where the opponent repeated its (non-extreme, affordable) offer although my own
        offer had just moved: it is read as standing on its limit."""
        own_par = 1 - self.opp_par
        mine = obs.offers[:, own_par:obs.t:2]
        if xo.shape[1] < 2 or mine.shape[1] < 2:
            return np.zeros(self.n, bool)
        return ((xo[:, -1] == xo[:, -2]) & (xo[:, -1] > 0) & (xo[:, -1] >= self.xr)
                & (mine[:, -1] != mine[:, -2]))

    def _final_response(self, obs: TurnObs, stand: np.ndarray):
        acc = (obs.standing != NO_PRICE) & (stand >= self.xr) & ~self.hopeless
        return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)

    # -- the curve fit ---------------------------------------------------------
    def _fit(self, xo: np.ndarray, tk: np.ndarray):
        """Bracket [lo, hi] of limits X consistent with every offer seen under a time-dependent
        curve x(t) = floor(A + (X - A) * (t / (T - 1)) ** e) for some exponent e of the grid;
        ``anyfit`` says whether at least one exponent fits."""
        n = xo.shape[0]
        nofit = (self.xr.copy(), self.xmax.copy(), np.zeros(n, bool))
        if tk.size == 0:
            return nofit
        clock = tk / (self.config.T - 1.0)
        if tk[0] == 0:                       # the opponent opened at t = 0: its opening is observed
            a = xo[:, 0].astype(np.float64)
            d = xo[:, 1:] - a[:, None]
            clock = clock[1:]
        else:                                # otherwise assume it started from its extreme price
            a = np.zeros(n)
            d = xo.astype(np.float64)
        if d.shape[1] == 0:
            return nofit
        fe = clock[None, :] ** np.asarray(_POWERS)[:, None]                # [E, m]
        lo = (a[:, None, None] + d[:, None, :] / fe[None]).max(axis=2)     # [n, E]
        hi = (a[:, None, None] + (d[:, None, :] + 1.0) / fe[None]).min(axis=2)
        clo = np.maximum(np.ceil(lo - 1e-9), self.xr[:, None])            # the prior says X >= xr
        chi = np.minimum(np.ceil(hi - 1e-9) - 1.0, self.xmax[:, None])
        ok = (clo <= chi) & (d.min(axis=1) >= 0)[:, None]
        anyfit = ok.any(axis=1)
        xlo = np.where(ok, clo, np.inf).min(axis=1)
        xhi = np.where(ok, chi, -np.inf).max(axis=1)
        xlo = np.where(anyfit, xlo, self.xr).astype(np.int64)
        xhi = np.where(anyfit, xhi, self.xmax).astype(np.int64)
        return xlo, xhi, anyfit

    # -- the posterior -----------------------------------------------------------
    def _survival(self, obs: TurnObs, xo: np.ndarray, tk: np.ndarray):
        """S[n, G]: posterior probability that the opponent's limit is at least each grid price;
        ``fitted`` [n]: the posterior rests on a concession-curve fit or a stall."""
        n, t = self.n, obs.t
        g = np.arange(self.span + 1)[None, :]
        w = ((g >= self.xr[:, None]) & (g <= self.xmax[:, None])).astype(np.float64)
        if tk.size:
            best = np.minimum(xo.max(axis=1), self.xmax)
            w = w * (g >= best[:, None])
        own_par = 1 - self.opp_par
        mine = self.sgn * (obs.offers[:, own_par:t:2].astype(np.int64) - self.ext)
        keep = 1.0 - self.accept_rate
        for j in range(mine.shape[1]):               # every probe of mine that was turned down
            w = w * np.where(g >= mine[:, j:j + 1], keep, 1.0)
        xlo, xhi, anyfit = self._fit(xo, tk)
        fitted = np.zeros(n, bool)
        if tk.size:
            shown = (xo[:, -1] > 0) | (tk[0] == 0)      # it has shown a non-extreme offer
            fitted = anyfit & shown
            inside = (g >= xlo[:, None]) & (g <= xhi[:, None]) & fitted[:, None]
            w = w * np.where(inside, self.boost, 1.0)
            if t // 2 >= self.own_turns - 1:             # my last word: a stall is strong evidence
                stuck = self._stalled(obs, xo)
                at = stuck[:, None] & (g == xo[:, -1:])
                w = w * np.where(at, self.boost * self.boost, 1.0)
                fitted = fitted | stuck
        tail = np.cumsum(w[:, ::-1], axis=1)[:, ::-1]
        total = np.maximum(tail[:, :1], 1e-12)
        return tail / total, fitted

    # -- one move ----------------------------------------------------------------
    def act(self, obs: TurnObs):
        n, t = self.n, obs.t
        xr = self.xr
        stand = self.sgn * (obs.standing.astype(np.int64) - self.ext)
        has_stand = obs.standing != NO_PRICE
        if obs.final_response:
            return self._final_response(obs, stand)

        k = t // 2
        last_turn = k >= self.own_turns - 1
        xo, tk = self._history(obs)
        surv, fitted = self._survival(obs, xo, tk)
        g = np.arange(self.span + 1)[None, :]
        gain = np.where(g >= xr[:, None], g - xr[:, None] + 0.5, -1.0)
        if last_turn:
            ev = gain * surv
            y = ev.argmax(axis=1).astype(np.int64)
            if self.is_seller:
                # my last ask is not the last word (I still accept an IR final bid): with a curve
                # fit I never go below the middle of the remaining gap, without one I bisect it
                mid = -((-(self.y_prev + np.minimum(stand, self.y_prev))) // 2)
                y = np.where(fitted, np.maximum(y, mid), mid)
        else:
            frac = k / max(self.own_turns - 2, 1)
            reach = self.reach_first + (self.reach_last - self.reach_first) * frac
            y = (surv >= reach).sum(axis=1).astype(np.int64) - 1     # largest y with P(X >= y) >= reach
            y = np.maximum(y, np.minimum(xr + 1, self.xmax))
        y = np.clip(np.maximum(y, xr), 0, self.span)

        acc = has_stand & (stand >= y) & (stand >= xr)
        if last_turn and not self.is_seller:
            rows = np.arange(n)
            gamble = self.trust * (y - xr + 0.5) * surv[rows, y]
            acc = acc | (has_stand & (stand >= xr) & (stand - xr + 0.5 >= gamble))
        return self._send(obs, y, acc)
