"""q09_halving_closer: re-estimate the best price after every reply and halve my distance to it.

Written in "concession space" (both roles run the same logic): a price p is mapped to
x = how far the OPPONENT has moved from its own extreme price, so a larger x is better for my
user.  My reservation is xr; the opponent's limit X is unknown.

After every reply I recompute a bracket [lo, hi] for the opponent's limit:
  * if its offers follow a time-dependent concession curve (some exponent of a grid reproduces
    every offer), the bracket is the set of limits consistent with that curve;
  * otherwise lo is the best offer it has made (it cannot be beyond its own limit) and hi is the
    prior maximum; at my last offer, an opponent that repeated its offer although I had just
    moved is taken to be standing on its limit.
From the bracket I compute my target: the expected-surplus-maximising price when the limit is
uniform on the bracket, which is the midpoint between my reservation and hi, but never below lo.
Then I narrow the gap quickly and on a fixed rhythm: every offer moves me ``pace`` (one half) of
the way from my previous offer to the current target, and my last offer is the target itself.  A
tight bracket is named at once.  Because I concede on schedule whatever the opponent does, each
of my offers is a real, acceptable probe of its limit.  I accept a standing offer at least as good
as my next offer; at my last bid as the buyer I take a sure deal unless the gamble on my estimate,
discounted by ``trust`` (``trust_blind`` without a curve fit), is better; as the seller I accept every individually rational final bid.
I never walk from a feasible game.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy, TurnObs
from negotiation.strategy_utils import make_actions, reservation_price

_POWERS = (0.2, 0.33, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 7.0, 10.0)


class HalvingCloser(Strategy):
    name = "q09_halving_closer"

    def __init__(self, open_frac: float = 0.95, pace: float = 0.5, width_ok: int = 3,
                 trust: float = 0.8, trust_blind: float = 0.7):
        self.trust_blind = float(trust_blind)
        self.open_frac = float(open_frac)
        self.pace = float(pace)
        self.width_ok = int(width_ok)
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

    # -- one move ----------------------------------------------------------------
    def act(self, obs: TurnObs):
        n, t = self.n, obs.t
        xr, xmax = self.xr, self.xmax
        stand = self.sgn * (obs.standing.astype(np.int64) - self.ext)
        has_stand = obs.standing != NO_PRICE
        if obs.final_response:
            return self._final_response(obs, stand)

        k = t // 2
        last_turn = k >= self.own_turns - 1
        room = np.maximum(xmax - xr, 0)
        xo, tk = self._history(obs)
        m = tk.size
        zero = np.zeros(n, np.int64)
        last = xo[:, -1] if m else zero
        best = xo.max(axis=1) if m else zero
        moved = (last > xo[:, 0]) if (m and tk[0] == 0) else (last > 0)
        xlo, xhi, anyfit = self._fit(xo, tk)
        fit = anyfit & moved
        tight = anyfit & (xhi - xlo <= self.width_ok) & (m >= 3)

        lo_g = np.where(anyfit, xlo, np.maximum(best, xr))
        hi_g = np.maximum(np.where(anyfit, xhi, xmax), lo_g)
        stuck = np.zeros(n, bool)
        if last_turn:
            # it repeated its offer although I had just moved: it is standing on its limit
            stuck = self._stalled(obs, xo) & ~fit
            lo_g = np.where(stuck, last, lo_g)
            hi_g = np.where(stuck, last, hi_g)
        target = np.clip((xr + hi_g + 1) // 2, lo_g, hi_g)          # best single price for the bracket
        # before my last word there is no reason to go below the top of a fitted bracket
        aim = np.where(fit & (self.is_seller or not last_turn), xhi, target)
        if last_turn and self.is_seller:
            # my last ask is not the last word: without a fit I bisect the remaining gap
            mid = -((-(self.y_prev + np.minimum(stand, self.y_prev))) // 2)
            aim = np.where(fit | stuck, aim, mid)

        if k == 0:
            y = xr + np.rint(self.open_frac * room).astype(np.int64)
        elif last_turn:
            y = aim
        else:
            y = self.y_prev + np.rint(self.pace * (aim - self.y_prev)).astype(np.int64)
        if not last_turn:
            y = np.where(tight, xhi, y)
        if last_turn:
            y = np.maximum(y, xr)
        else:
            y = np.maximum(y, np.minimum(xr + 1, xmax))

        acc = has_stand & (stand >= y) & (stand >= xr)
        if last_turn and not self.is_seller:
            p_ok = np.clip((hi_g - y + 1.0) / (hi_g - lo_g + 1.0), 0.0, 1.0)
            gamble = np.where(fit, self.trust, self.trust_blind) * (y - xr + 0.5) * p_ok
            acc = acc | (has_stand & (stand >= xr) & (stand - xr + 0.5 >= gamble))
        return self._send(obs, y, acc)
