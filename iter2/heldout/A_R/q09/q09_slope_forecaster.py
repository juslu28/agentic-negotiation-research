"""q09_slope_forecaster: measure the other side's concession slope and forecast where it ends.

Written in "concession space" (both roles run the same logic): a price p is mapped to
x = how far the OPPONENT has moved from its own extreme price, so a larger x is better for my
user.  My reservation is xr; the opponent's limit X is unknown.

Estimate.  After every reply I measure the opponent's concession slope on a log-log scale: for its
latest offer and each earlier one, the growth of its concession d between the two clock times
gives an exponent e (d grows like clock ** e), with honest error bars for the integer rounding of
both offers.  Extrapolating the latest offer to the deadline with the smallest and the largest
admissible exponent gives a bracket [lo, hi] for where its concessions end; the brackets of all
pairs are intersected, and an empty intersection means "no steady curve".  No grid of textbook
exponents is assumed.  Without a forecast the bracket is [best offer received, prior maximum];
at my last offer an opponent that repeated its offer although I had just moved is taken to be
standing on its limit.

Probe and narrow.  My target is the expected-surplus-maximising price for the bracket.  I open
at ``open_frac`` of the way to the best conceivable price and then walk to the current target in
equal steps over my remaining offers, so every offer of mine is a slightly better, acceptable
probe and the gap closes on schedule.  I accept a standing offer at least as good as my next
offer.  This is my most cautious strategy: without a forecast my target is ``blind_share`` (a
little under half) of the way from my reservation to the top of the bracket, and at my last bid
as the buyer the gamble on my estimate is discounted by ``trust`` (``trust_blind`` without a
forecast) against a sure deal at the standing ask.  As the seller I accept
every individually rational final bid.  I never walk from a feasible game.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy, TurnObs
from negotiation.strategy_utils import make_actions, reservation_price


class SlopeForecaster(Strategy):
    name = "q09_slope_forecaster"

    def __init__(self, open_frac: float = 0.88, trust: float = 0.7, trust_blind: float = 0.6,
                 blind_share: float = 0.42):
        self.trust_blind = float(trust_blind)
        self.blind_share = float(blind_share)
        self.open_frac = float(open_frac)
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

    # -- the forecast ------------------------------------------------------------
    def _forecast(self, xo: np.ndarray, tk: np.ndarray):
        """Bracket [lo, hi] of where the opponent's concessions end, from its log-log slope."""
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
        if d.shape[1] < 2:
            return nofit
        d2, f2 = d[:, -1:], clock[-1]
        d1, f1 = d[:, :-1], clock[None, :-1]
        usable = (d1 >= 1) & (d2 > d1)
        safe1 = np.maximum(d1, 1.0)
        width = np.log(f2 / f1)
        e_min = np.maximum(np.log(np.maximum(d2 / (safe1 + 1.0), 1.0)) / width, 0.0)
        e_max = np.log(np.maximum((d2 + 1.0) / safe1, 1.0)) / width
        back = np.log(1.0 / f2)
        lo = a[:, None] + d2 * np.exp(np.minimum(e_min * back, 50.0))
        hi = a[:, None] + (d2 + 1.0) * np.exp(np.minimum(e_max * back, 50.0))
        lo = np.where(usable, lo, -np.inf).max(axis=1)
        hi = np.where(usable, hi, np.inf).min(axis=1)
        some = usable.any(axis=1)
        clo = np.maximum(np.ceil(np.where(some, lo, 0.0) - 1e-9), self.xr)
        chi = np.minimum(np.ceil(np.where(some, hi, 0.0) - 1e-9) - 1.0, self.xmax)
        ok = some & (clo <= chi)
        xlo = np.where(ok, clo, self.xr).astype(np.int64)
        xhi = np.where(ok, chi, self.xmax).astype(np.int64)
        return xlo, xhi, ok

    # -- one move ----------------------------------------------------------------
    def act(self, obs: TurnObs):
        n, t = self.n, obs.t
        xr, xmax = self.xr, self.xmax
        stand = self.sgn * (obs.standing.astype(np.int64) - self.ext)
        has_stand = obs.standing != NO_PRICE
        if obs.final_response:
            return self._final_response(obs, stand)

        k = t // 2
        left = max(self.own_turns - k, 1)               # my offers still to make, this one included
        last_turn = left == 1
        room = np.maximum(xmax - xr, 0)
        xo, tk = self._history(obs)
        m = tk.size
        zero = np.zeros(n, np.int64)
        last = xo[:, -1] if m else zero
        best = xo.max(axis=1) if m else zero
        xlo, xhi, fit = self._forecast(xo, tk)

        lo_g = np.where(fit, xlo, np.maximum(best, xr))
        hi_g = np.maximum(np.where(fit, xhi, xmax), lo_g)
        stuck = np.zeros(n, bool)
        if last_turn:
            stuck = self._stalled(obs, xo) & ~fit
            lo_g = np.where(stuck, last, lo_g)
            hi_g = np.where(stuck, last, hi_g)
        target = np.clip((xr + hi_g + 1) // 2, lo_g, hi_g)          # best single price for the bracket
        # without a forecast I ask for a little less than the even split of what is conceivable
        blind = np.clip(xr + np.rint(self.blind_share * (hi_g - xr)).astype(np.int64), lo_g, hi_g)
        target = np.where(fit, target, blind)
        # before my last word there is no reason to go below the top of a forecast bracket
        aim = np.where(fit & (self.is_seller or not last_turn), xhi, target)
        if last_turn and self.is_seller:
            # my last ask is not the last word: without a forecast I bisect the remaining gap
            mid = -((-(self.y_prev + np.minimum(stand, self.y_prev))) // 2)
            aim = np.where(fit | stuck, aim, mid)

        if k == 0:
            y = xr + np.rint(self.open_frac * room).astype(np.int64)
        else:
            y = self.y_prev + np.rint((aim - self.y_prev) / left).astype(np.int64)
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
