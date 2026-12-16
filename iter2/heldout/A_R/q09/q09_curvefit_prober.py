"""q09_curvefit_prober: probe, fit the other side's concession curve, then name the discovered price.

Everything is written in "concession space", so both roles run the same logic: a price p is
mapped to x = how far the OPPONENT has moved from its own extreme price (seller view:
x = p - price_min; buyer view: x = price_max - p).  A larger x is always better for my user.
My reservation is xr; the opponent's unknown limit X has a uniform prior on xr..xmax.

1. Probe.  Open at the far end.  While the opponent keeps conceding I stand still (it is coming
   to me); each time it stalls I take one ladder step towards it.  Every reply is therefore a
   clean reading: an unprompted concession, a response to my step, or a stop.
2. Update the estimate after every reply.  For each exponent e of a grid I ask which limits X are
   consistent with every offer seen so far under the classic time-dependent concession curve.
   The union of consistent limits [xlo, xhi] is my bracket of the opponent's limit; after three
   or four replies it usually holds one or two prices.  An opponent that conceded by itself and
   then stopped while I stood still is read as sitting on its floor.
3. Narrow the gap.  As soon as the bracket is tight I name the discovered price.  My last offer
   is the expected-surplus-maximising price for the bracket; without a fit the bracket is
   [best offer received, prior maximum] (buyer), or I bisect the remaining gap (seller, whose
   last ask is not the last word).  As the buyer I weigh a sure deal at the standing ask against
   the gamble on my estimate, discounted by ``trust`` (``trust_blind`` when I have no curve fit).
4. I accept a standing offer that is at least as good as the offer I was about to make; as the
   seller I accept every individually rational final bid.  I never walk from a feasible game.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy, TurnObs
from negotiation.strategy_utils import make_actions, reservation_price

_POWERS = (0.2, 0.33, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 7.0, 10.0)


class CurveFitProber(Strategy):
    name = "q09_curvefit_prober"

    def __init__(self, open_frac: float = 1.0, step_frac: float = 0.16, width_ok: int = 3,
                 trust: float = 0.9, trust_blind: float = 0.75):
        self.trust_blind = float(trust_blind)
        self.open_frac = float(open_frac)
        self.step_frac = float(step_frac)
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
        self.held = np.ones(self.n, bool)          # my last offer repeated the one before (or opened)
        self.free_prev = np.zeros(self.n, bool)    # the opponent's previous concession was unprompted
        self.floor_x = np.full(self.n, -1, np.int64)   # where the opponent stopped by itself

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

    # -- one move --------------------------------------------------------------
    def act(self, obs: TurnObs):
        n, t = self.n, obs.t
        xr, xmax = self.xr, self.xmax
        stand = self.sgn * (obs.standing.astype(np.int64) - self.ext)
        has_stand = obs.standing != NO_PRICE
        if obs.final_response:
            return self._final_response(obs, stand)

        k = t // 2                                      # index of this offer among my own
        last_turn = k >= self.own_turns - 1
        room = np.maximum(xmax - xr, 0)
        step = np.maximum(np.rint(self.step_frac * room), 1).astype(np.int64)

        xo, tk = self._history(obs)
        m = tk.size
        zero = np.zeros(n, np.int64)
        last = xo[:, -1] if m else zero
        prev = xo[:, -2] if m >= 2 else zero
        best = xo.max(axis=1) if m else zero
        conceded = last > prev
        moved = (last > xo[:, 0]) if (m and tk[0] == 0) else (last > 0)
        xlo, xhi, anyfit = self._fit(xo, tk)
        tight = anyfit & (xhi - xlo <= self.width_ok) & (m >= 3)

        # reading of the latest reply
        free_now = conceded & self.held
        hit_floor = (m >= 2) & ~conceded & self.held & self.free_prev & (last == prev)
        self.floor_x = np.where(obs.active & hit_floor, last, self.floor_x)
        self.free_prev = np.where(obs.active, free_now, self.free_prev)
        floored = (self.floor_x >= 0) & (self.floor_x == last) & (last >= xr) & ~anyfit

        # probing ladder: stand still while the opponent is conceding (or sits on its floor);
        # when it stalls, take one step down
        if k == 0:
            y = xr + np.rint(self.open_frac * room).astype(np.int64)
        else:
            y = np.where(conceded | floored, self.y_prev, self.y_prev - step)
        y = np.where(anyfit & moved, np.maximum(y, xlo), y)
        y = np.where(tight, xhi, y)

        if last_turn:
            lo_g = np.where(anyfit, xlo, np.maximum(best, xr))
            hi_g = np.maximum(np.where(anyfit, xhi, xmax), lo_g)
            y_opt = np.clip((xr + hi_g + 1) // 2, lo_g, hi_g)
            if self.is_seller:
                # a high last ask is harmless: I still accept the buyer's last bid if it is IR
                y_mid = -((-(self.y_prev + np.minimum(stand, self.y_prev))) // 2)
                y = np.where(anyfit & moved, xhi, y_mid)
            else:
                y = y_opt
            y = np.where(floored, last, y)
            y = np.maximum(y, xr)
        else:
            y = np.maximum(y, np.minimum(xr + 1, xmax))

        acc = has_stand & (stand >= y) & (stand >= xr)
        if last_turn and not self.is_seller:
            # a sure deal now against a gamble on my estimate, discounted by ``trust`` (with a
            # curve fit) or ``trust_blind`` (prior only)
            p_ok = np.clip((hi_g - y + 1.0) / (hi_g - lo_g + 1.0), 0.0, 1.0)
            gamble = np.where(anyfit, self.trust, self.trust_blind) * (y - xr + 0.5) * p_ok
            acc = acc | (has_stand & (stand >= xr) & (stand - xr + 0.5 >= gamble))
        self.held = np.where(obs.active, (k == 0) | (y == self.y_prev), self.held)
        return self._send(obs, y, acc)
