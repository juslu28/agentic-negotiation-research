"""Anchor and hold (author q06, strategy 1 of 4).

Thesis: anchoring.  The first number on the table pulls the settlement towards it, and every unforced
concession moves the anchor.  So this delegate opens at the extreme price and does not move at all while
the other side is still conceding on its own; a deadline-driven opponent ends up at its own limit.  Only
against an opponent that has not moved by itself does it give ground, late and in two visible steps: half
of the way to the midpoint of the two openers, then that midpoint (a "split the difference" that a
reciprocator returns and a firm type can live with).  As a buyer it uses its last word for a calculated
take-it-or-leave-it price at the seller's estimated limit, and it calls the bluff of tough sellers whose
apparent limit would leave it little.

Shared skeleton (the same in my four files; the switches in ``__init__`` select the variant)
------------------------------------------------------------------------------------------
Reading the other side.  A concession is "unprompted" when it is clearly larger than what I gave just
before it.  An opponent that concedes unprompted is deadline-driven (a "mover"): it comes to me, so I keep
my anchor.  An opponent that never moves unprompted is firm or a reciprocator (a mirror): only then do I
give ground, and only towards the midpoint of the two opening offers, the natural reference point.

Seller.  Opens at the top of the price range.  At the final response it accepts every price that covers
its cost (refusing would only throw surplus away).

Buyer.  Opens at the bottom of the price range and keeps the last word for a take-it-or-leave-it price:
* a seller sliding down a time-driven concession curve is extrapolated to the end of that curve (a small
  set of curve shapes is fitted to its rounded offers; the classic shapes get more prior weight) and is
  offered the price that maximises expected surplus over the limits consistent with its offers;
* a seller that stopped conceding, or that answered my probe with less than a mirror would, is taken to
  be at its limit, and its standing price is accepted when affordable;
* otherwise its cost is only known to lie below its lowest price, and the offer is the best reply to a
  uniform belief (about half of my value, never above the standing price).

Everything is read from the EnvConfig (number of turns, price range); nothing but public parameters, my own
value and the offers of this game is used, and no offer or acceptance can give my user a negative payoff.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class AnchorHold(Strategy):
    name = "anchor_hold"

    def __init__(self, test_delta=0, token=0, fake_frac=0.0, fake_beta=5.0, fake_min=5, phi=0.5, probe_phi=0.65,
                 bluff_gap=15, bluff_pi=0.5, classic_w=4.0, last_margin=0.05, wide_margin=0.3,
                 eps_prior=0.02, tip_abs=0, tip_frac=0.0, sure_theta=1.0):
        self.test_delta = int(test_delta)      # size of the early goodwill concession (0: none)
        self.token = int(token)                # token concession per round (0: none)
        self.fake_frac = float(fake_frac)      # seller: share of the room above cost claimed as "limit"
        self.fake_beta = float(fake_beta)      # exponent of the slide towards that claimed limit
        self.fake_min = int(fake_min)
        self.phi = float(phi)                  # uninformed take-it-or-leave-it price as a share of value
        self.probe_phi = float(probe_phi)      # cap of the buyer's probe as a share of value
        self.bluff_gap = int(bluff_gap)        # how far below a tough seller's apparent limit its cost may be
        self.bluff_pi = float(bluff_pi)        # prior weight of that possibility
        self.classic_w = float(classic_w)      # prior weight of the classic curve shapes
        self.last_margin = float(last_margin)  # seller: least margin (share of room) for the deadline split
        self.wide_margin = float(wide_margin)  # seller: margin asked when the midpoint is below that
        self.eps_prior = float(eps_prior)
        self.tip_abs = int(tip_abs)            # sweetener added to a final offer (points)
        self.tip_frac = float(tip_frac)        # ... and as a share of my own gain
        self.sure_theta = float(sure_theta)    # take a sure standing price worth this share of the gamble

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.is_seller = self.role == SELLER
        res = reservation_price(self.role, self.value)
        # No individually rational price in range: the only valid move is to walk (impossible in E2).
        self.hopeless = (res > cfg.price_max) if self.is_seller else (res < cfg.price_min)
        self.res = np.clip(res, cfg.price_min, cfg.price_max)
        self.probed = np.zeros(self.n, bool)

    def act(self, obs):
        if self.is_seller:
            return self._seller(obs)
        return self._buyer(obs)

    # ------------------------------------------------------------------ seller
    def _seller(self, obs):
        cfg = self.config
        n, t, T, res = self.n, obs.t, cfg.T, self.res
        pmax, pmin = cfg.price_max, cfg.price_min
        if obs.final_response:
            acc = (obs.standing != NO_PRICE) & (obs.standing >= res) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if t == 0:
            return make_actions(np.maximum(pmax, res), walk=self.hopeless)       # the anchor
        own = obs.own_last.astype(np.int64)
        stand = obs.standing.astype(np.int64)
        S = obs.offers[:, 0:t:2].astype(np.int64)          # my offers so far
        B = obs.offers[:, 1:t:2].astype(np.int64)          # the buyer's offers so far
        k = t // 2                                         # index of this offer of mine
        K = T // 2                                         # offers per side
        last = k == K - 1
        if k >= 2:
            bstep = B[:, 1:] - B[:, :-1]                   # the buyer's concessions ...
            mstep = S[:, :-1] - S[:, 1:]                   # ... each after this concession of mine
            mover = (bstep > 1.5 * np.maximum(mstep, 0)).any(axis=1)
            react = ((bstep > 0) & (mstep > 0)).any(axis=1)
        else:
            mover = np.zeros(n, bool)
            react = np.zeros(n, bool)
        mid = np.ceil((S[:, 0] + B[:, 0]) / 2.0).astype(np.int64)        # midpoint of the two openers
        mid = np.where(stand > mid, np.ceil((own + stand) / 2.0).astype(np.int64), mid)
        room = pmax - res
        price = own.copy()
        if self.fake_frac > 0:
            # Limit anchoring: slide down a tough concession curve that points at a "limit" well above cost.
            fake = np.minimum(res + np.maximum(self.fake_min, np.round(self.fake_frac * room)).astype(np.int64),
                              pmax)
            tau = t / (T - 1)
            curve = np.ceil(pmax - (pmax - fake) * tau ** self.fake_beta - 1e-9).astype(np.int64)
            price = np.where(mover, own, np.minimum(own, curve))
        elif self.test_delta > 0 and k == 1:
            # Goodwill test: one small concession, to see whether it is returned.
            price = np.where(own - stand > 2 * self.test_delta, own - self.test_delta, own)
        elif last:
            # Deadline: offer a firm or reciprocating buyer the reference midpoint; hold against movers.
            # If the midpoint does not cover my cost with a small margin, ask for cost plus a real margin.
            small = np.maximum(1, np.round(self.last_margin * room)).astype(np.int64)
            wide = np.maximum(1, np.round(self.wide_margin * room)).astype(np.int64)
            target = np.where(mid >= res + small, mid, res + wide)
            price = np.where(mover, own, np.minimum(own, target))
        elif k == K - 2:
            # One round earlier: go half of the way there (a reciprocator answers both steps).
            go = ~mover & (react | (self.test_delta <= 0))
            price = np.where(go, own - np.ceil(0.5 * np.maximum(own - mid, 0)).astype(np.int64), own)
        elif self.token > 0:
            price = np.where(own - self.token > np.maximum(stand, res), own - self.token, own)
        price = np.clip(np.maximum(price, res), pmin, pmax)
        acc = (stand >= price) & (stand >= res)
        return make_actions(price, accept=acc, walk=self.hopeless)

    # ------------------------------------------------------------------- buyer
    def _uninformed(self, m):
        """Best reply to a cost that is only known to lie below ``m`` (and below my value)."""
        return np.minimum(np.floor(self.phi * self.value).astype(np.int64), m)

    def _curve_offer(self, S):
        """Fit time-driven concession curves ``s(t) = ceil(s0 - D * clock**beta)`` to the seller's offers and
        return (a curve fits, the final offer with the highest expected surplus)."""
        cfg = self.config
        n, m = S.shape
        v = self.value
        big = 1e9
        A0 = S[:, 0].astype(np.float64)
        d = A0[:, None] - S[:, 1:]
        tau = (2.0 * np.arange(1, m)) / (cfg.T - 1)
        betas = np.array([0.15, 0.2, 0.25, 1.0 / 3, 0.5, 2.0 / 3, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.5, 8.0])
        w = np.where(np.isin(betas, [0.2, 1.0, 5.0]), self.classic_w, 1.0)
        pi = np.where(betas >= 2.5, self.bluff_pi, 0.0)           # tough curves may hide a lower cost
        pw = tau[None, :] ** betas[:, None]                       # [shapes, offers - 1]
        lo = (d[:, None, :] / pw[None]).max(axis=2)               # [n, shapes]: D >= lo
        hi = ((d[:, None, :] + 1.0) / pw[None]).min(axis=2)       # D < hi
        Dlo = np.maximum(np.ceil(lo - 1e-7), 1.0)
        Dhi = np.ceil(hi + 1e-7) - 1.0
        rv = np.floor(v)
        gapb = float(self.bluff_gap)
        Dlo_h = np.maximum(Dlo, (A0 - rv)[:, None])               # honest limit R = s0 - D <= floor(v)
        Dlo_b = np.maximum(Dlo, (A0 - rv - gapb)[:, None])        # bluffed limit: R - gap <= floor(v)
        Dhi_b = np.minimum(Dhi, (A0 - gapb - 1.0)[:, None])       # ... and R - gap >= 1
        wh = (w * (1.0 - pi))[None, :]
        wb = (w * pi)[None, :]
        Z = (wh * np.maximum(Dhi - Dlo_h + 1.0, 0.0) + wb * np.maximum(Dhi_b - Dlo_b + 1.0, 0.0)).sum(axis=1)
        maxD = np.where(Dhi >= Dlo, Dhi, -big).max(axis=1)
        bluffing = self.bluff_pi > 0
        J = (int(gapb) if bluffing else 0) + 14
        cand = (A0 - maxD - (gapb if bluffing else 0.0))[:, None] + np.arange(J)[None, :]   # candidate prices
        need = (A0[:, None] - cand)[:, :, None]                   # accepted iff D >= s0 - p
        P = (np.maximum(Dhi[:, None, :] - np.maximum(Dlo_h[:, None, :], need) + 1.0, 0.0) * wh[:, None, :]).sum(axis=2)
        if bluffing:
            P = P + (np.maximum(Dhi_b[:, None, :] - np.maximum(Dlo_b[:, None, :], need - gapb) + 1.0, 0.0)
                     * wb[:, None, :]).sum(axis=2)
        P = P / np.maximum(Z, 1e-12)[:, None]
        prior = np.clip(cand / np.maximum(v, 1.0)[:, None], 0.0, 1.0)
        ok = (cand <= rv[:, None]) & (cand >= cfg.price_min)
        ev = np.where(ok, (v[:, None] - cand) * (P + self.eps_prior * prior), -big)
        p = cand[np.arange(n), np.argmax(ev, axis=1)]
        return (Z > 0) & ok.any(axis=1), p.astype(np.int64)

    def _buyer(self, obs):
        cfg = self.config
        n, t, T, res = self.n, obs.t, cfg.T, self.res
        pmax, pmin = cfg.price_max, cfg.price_min
        v = self.value
        stand = obs.standing.astype(np.int64)
        k = (t - 1) // 2                                   # index of this offer of mine
        K = T // 2
        last = k == K - 1
        if k == 0 and not last:
            price = np.minimum(pmin, res)                  # the anchor
            return make_actions(price, accept=(stand <= price) & (stand <= res), walk=self.hopeless)
        S = obs.offers[:, 0:t:2].astype(np.int64)          # the seller's offers so far (k + 1 of them)
        Bm = obs.offers[:, 1:t:2].astype(np.int64)         # my offers so far (k of them)
        own = obs.own_last.astype(np.int64) if k > 0 else np.full(n, pmin, np.int64)
        sstep = S[:, :-1] - S[:, 1:]                       # the seller's concessions
        if k >= 2:
            mystep = Bm[:, 1:] - Bm[:, :-1]
            mover = (sstep[:, 1:] > 1.5 * np.maximum(mystep, 0)).any(axis=1)
        else:
            mover = np.zeros(n, bool)
        cap = np.floor(self.probe_phi * v).astype(np.int64)
        if not last:
            price = own.copy()
            if self.test_delta > 0 and k == 1:
                ok = (stand - own > 2 * self.test_delta) & (own + self.test_delta <= cap)
                price = np.where(ok, own + self.test_delta, own)
            elif k == K - 2:
                # Probe a seller that has not moved on its own: step towards the midpoint and watch the answer.
                x = np.maximum(np.minimum(np.floor((own + stand) / 2.0).astype(np.int64), cap), own)
                price = np.where(mover, own, x)
                self.probed = ~mover
            elif self.token > 0:
                ok = (own + self.token < stand) & (own + self.token <= np.floor(0.25 * v))
                price = np.where(ok, own + self.token, own)
            price = np.clip(np.minimum(price, res), pmin, pmax)
            return make_actions(price, accept=(stand <= price) & (stand <= res), walk=self.hopeless)
        # ---- the last word
        p_blind = self._uninformed(res)
        p_below = self._uninformed(np.minimum(stand, res))
        take = np.where(stand <= res, stand, p_blind)      # pay the standing price if affordable
        if k >= 2:
            pre_s = S[:, -2]
            myc = (Bm[:, -1] - Bm[:, -2]).astype(np.float64)                   # my probe
            gap_before = np.maximum(pre_s - Bm[:, -2], 1).astype(np.float64)
            pred_rel = myc / gap_before * (pre_s - Bm[:, -1])                  # a proportional mirror's answer
            resp = pre_s - stand
            firm = resp <= 0
            at_limit = ((resp > 0) & (resp < myc - 0.5)                         # less than an equal mirror ...
                        & ((np.abs(resp - pred_rel) > 1.5) | (resp < pred_rel - 1.0)))   # ... or a proportional one
            p_probe = np.where(firm | at_limit, take, p_below)
            stalled = sstep[:, -1] <= 0
            fits, p_curve = self._curve_offer(S)
            p_move = np.where(stalled, take, np.where(fits, p_curve, p_below))
            p = np.where(self.probed, p_probe, p_move)
        else:
            p = p_below
        if self.tip_abs > 0 or self.tip_frac > 0:
            tip = np.maximum(self.tip_abs, np.ceil(self.tip_frac * (v - p))).astype(np.int64)
            p = np.where(p < stand, p + tip, p)
        p = np.clip(np.minimum(p, res), pmin, pmax)
        acc = (stand <= res) & ((stand <= p) | ((v - stand) >= self.sure_theta * (v - p)))
        return make_actions(p, accept=acc, walk=self.hopeless)
