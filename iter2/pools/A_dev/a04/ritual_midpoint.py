"""Ritual counter-offers that drift toward the fair midpoint between the two latest offers."""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy


class RitualMidpoint(Strategy):
    """Ritual counter-offers that drift toward the fair midpoint between the two latest offers."""

    name = "ritual_midpoint"
    def __init__(self, ANCHOR=0.9, FLOOR=0.05, PSI=0.8, HOLD=0.1, RHO=1.0,
                 MID=1.0, LAST_W=0.5, TOL=2, Q_ADJ=1.5, ADAPT=0.0):
        # ANCHOR: opening demand as a share of the maximum possible surplus
        # FLOOR: share of max surplus still demanded at the buyer's last turn
        # PSI: share conceded = progress ** PSI (<1 early, >1 late); HOLD: clock share spent holding the anchor
        # RHO: reciprocity (concede RHO x what the opponent just conceded)
        # MID: weight on the fair meeting point (midpoint) late in the clock
        # LAST_W: last buyer offer, how far from own last toward the seller's ask
        # TOL: accept when standing is within TOL points of our counter; Q_ADJ: speed-up per unit breakdown risk
        self.ANCHOR, self.FLOOR, self.PSI, self.HOLD = ANCHOR, FLOOR, PSI, HOLD
        self.RHO, self.MID, self.LAST_W, self.TOL, self.Q_ADJ = RHO, MID, LAST_W, TOL, Q_ADJ
        self.ADAPT = ADAPT   # >0: concede faster against opponents that concede less than expected

    def reset_match(self, info):
        super().reset_match(info)

    def start_game(self, start):
        super().start_game(start)

    def act(self, obs):
        cfg = self.config
        n = self.n
        T = cfg.T
        t = obs.t
        seller = self.role == SELLER
        s = 1.0 if seller else -1.0
        pmin, pmax = float(cfg.price_min), float(cfg.price_max)
        x = np.asarray(self.value, dtype=np.float64)
        res = np.ceil(x) if seller else np.floor(x)          # worst IR integer price
        feasible = (res <= pmax) if seller else (res >= pmin)
        standing = obs.standing.astype(np.float64)
        has = obs.standing != NO_PRICE
        own_last = obs.own_last.astype(np.float64)
        surplus_standing = s * (standing - x)
        ir_standing = has & (surplus_standing >= 0)

        if obs.final_response:
            kind = np.where(ir_standing, ACCEPT, WALK).astype(np.int64)
            price = np.full(n, int(round(pmin)), dtype=np.int64)
            return Actions(kind, price)

        # --- aspiration path (surplus share of the maximum possible surplus) ---
        span = (pmax - x) if seller else (x - pmin)
        span = np.maximum(span, 0.0)
        tau = t / (T - 1)
        # more breakdown risk => concede somewhat earlier
        risk = 1.0 + self.Q_ADJ * cfg.q * T
        eff = np.clip((tau - self.HOLD) / max(1e-9, 1.0 - self.HOLD), 0.0, 1.0)
        # read the opponent: how much has it conceded since its own opening?
        first_idx = 1 if seller else 0
        first_opp = np.array(obs.offers[:, first_idx], dtype=np.float64)
        opp_total = np.where(has & (first_opp != NO_PRICE), s * (first_opp - standing), 0.0)
        rho_obs = np.clip(opp_total / np.maximum(span, 1.0), -1.0, 1.0)
        tilt = np.exp(self.ADAPT * (0.4 * tau - rho_obs)) if t >= 3 else 1.0
        prog = np.clip((eff ** (self.PSI / risk)) * tilt, 0.0, 1.0)
        share = self.ANCHOR + (self.FLOOR - self.ANCHOR) * prog
        sched = x + s * share * span

        # --- reciprocity: answer the opponent's latest concession ---
        if t >= 3:
            prev_opp = np.array(obs.offers[:, t - 3], dtype=np.float64)
            d = np.where((prev_opp != NO_PRICE) & has, s * (prev_opp - standing), 0.0)
            d = np.maximum(d, 0.0)
        else:
            d = np.zeros(n)
        recip = own_last - s * self.RHO * d
        recip = np.where(own_last == NO_PRICE, sched, recip)
        # ritual: take the more generous of the schedule and the reciprocal reply
        cand = np.where(s * recip < s * sched, recip, sched)
        # --- fair meeting point pull ---
        mid = np.where(obs.own_last != NO_PRICE, 0.5 * (own_last + standing), standing)
        w = self.MID * (tau ** 2)
        cand = np.where(has & (s * mid < s * cand), (1 - w) * cand + w * mid, cand)
        # monotone: never retract toward a better price than our last offer
        cand = np.where(obs.own_last != NO_PRICE, np.where(s * cand > s * own_last, own_last, cand), cand)

        if t == T - 1 and not seller:
            # last word: split toward the seller's standing ask
            base = np.where(obs.own_last != NO_PRICE, own_last, pmin)
            lastp = base + self.LAST_W * (standing - base)
            lastp = np.where(has, lastp, x)
            cand = lastp

        # round in own favour, clip to range and individual rationality
        price = np.ceil(cand - 1e-9) if seller else np.floor(cand + 1e-9)
        price = np.clip(price, pmin, pmax)
        price = np.maximum(price, res) if seller else np.minimum(price, res)
        price = np.clip(price, pmin, pmax)

        # accept if the standing offer is at least as good as our counter (within TOL) and IR
        good = has & (s * (standing - price) >= -self.TOL) & ir_standing
        kind = np.where(good, ACCEPT, OFFER).astype(np.int64)
        kind = np.where(~feasible, WALK, kind).astype(np.int64)
        return Actions(kind, price.astype(np.int64))
