"""a07_fair_recip: fair-split reciprocal haggler (author a07).

Aims at an even split of the inferred gains from trade, concedes along a time
curve but never faster than the opponent reciprocates (plus a small allowance),
accepts any offer at least as good as its own plan or fair target, and in the
closing turns concedes extra to secure a deal.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, WALK, Actions, Strategy

_PHI = 0.95       # opening aspiration as share of the full range
_KAPPA = 0.6   # share of the unknown gap assumed to separate opp reservation from its best offer
_BETA = 1.0     # concession curve exponent (>1 = slow start)
_TEND = 0.95     # fraction of the clock by which the fair target is reached
_ALLOW = 0.03   # unreciprocated concession allowance (share of range)
_LAM = 0.9       # share of remaining gap conceded in the closing phase
_MATCH = 2.0   # reciprocity multiplier on opponent's concessions


class FairStrategy(Strategy):
    name = "a07_fair_recip"

    def act(self, obs):
        cfg = self.config
        n = self.n
        T = cfg.T
        t = obs.t
        is_buyer = self.role == BUYER
        lo = float(cfg.price_min)
        hi = float(cfg.price_max)
        rng_span = hi - lo
        v = np.asarray(self.value, dtype=np.float64)
        standing = obs.standing
        has = standing != NO_PRICE
        sp = standing.astype(np.float64)
        sgn = -1.0 if is_buyer else 1.0          # surplus = sgn*(price - value)
        a = sgn * (sp - v)                        # surplus of standing offer
        a = np.where(has, a, -np.inf)

        if obs.final_response:
            kind = np.where(a >= 0.0, ACCEPT, WALK).astype(np.int64)
            return Actions(kind, np.zeros(n, dtype=np.int64))

        offs = obs.offers.astype(np.float64)
        opp_cols = slice(1, None, 2) if not is_buyer else slice(0, None, 2)
        my_cols = slice(0, None, 2) if not is_buyer else slice(1, None, 2)
        oo = offs[:, opp_cols]
        mo = offs[:, my_cols]
        ovalid = oo != NO_PRICE
        mvalid = mo != NO_PRICE
        big = 1e18
        if is_buyer:
            best_opp = np.where(ovalid, oo, big).min(axis=1)          # lowest seller ask
            first_opp = np.where(ovalid[:, 0], oo[:, 0], np.nan) if oo.shape[1] else np.full(n, np.nan)
        else:
            best_opp = np.where(ovalid, oo, -big).max(axis=1)         # highest buyer bid
            first_opp = np.where(ovalid[:, 0], oo[:, 0], np.nan) if oo.shape[1] else np.full(n, np.nan)
        any_opp = ovalid.any(axis=1)
        gmean = float(np.mean(cfg.value_grid if not is_buyer else cfg.cost_grid))
        # estimated opponent reservation (in price units)
        if is_buyer:
            ref = np.where(any_opp, best_opp, hi)
            est = ref - _KAPPA * (ref - lo)
            est = np.where(any_opp, est, gmean)
        else:
            ref = np.where(any_opp, best_opp, lo)
            est = ref + _KAPPA * (hi - ref)
            est = np.where(any_opp, est, gmean)
        fair = 0.5 * (v + est)
        # keep the fair target individually rational
        fair = np.minimum(fair, v) if is_buyer else np.maximum(fair, v)

        # opening price
        p0 = v - _PHI * (v - lo) if is_buyer else v + _PHI * (hi - v)
        tau = t / float(T - 1)
        prog = np.clip(tau / _TEND, 0.0, 1.0) ** _BETA
        plan = p0 + (fair - p0) * prog
        # closing phase: extra concession toward own limit
        if tau > _TEND:
            ex = min(1.0, (tau - _TEND) / max(1e-9, 1.0 - _TEND))
            plan = plan + (v - plan) * _LAM * ex
        # reciprocity cap on cumulative concession
        my_first = np.where(mvalid[:, 0], mo[:, 0], p0) if mo.shape[1] else p0
        my_last = np.where(obs.own_last != NO_PRICE, obs.own_last.astype(np.float64), p0)
        opp_conc = np.where(any_opp & ~np.isnan(first_opp),
                            -sgn * (-1.0) * 0 + (first_opp - best_opp) * (1.0 if is_buyer else -1.0) * (-1.0) * (-1.0), 0.0)
        # opp concession (positive when opp moved in my favour): buyer-side: first ask - best ask; seller-side: best bid - first bid
        opp_conc = np.where(any_opp & ~np.isnan(first_opp),
                            (first_opp - best_opp) if is_buyer else (best_opp - first_opp), 0.0)
        opp_conc = np.maximum(opp_conc, 0.0)
        cap_amt = _MATCH * opp_conc + _ALLOW * rng_span
        if tau > _TEND:
            cap_amt = cap_amt + (rng_span) * ex
        p0v = p0
        capped = p0v + cap_amt if not is_buyer else p0v - cap_amt
        plan = np.minimum(plan, capped) if not is_buyer else np.maximum(plan, capped)
        # never more aggressive than own limit, never walking back an earlier concession
        if is_buyer:
            plan = np.minimum(plan, v)
            plan = np.maximum(plan, np.where(obs.own_last != NO_PRICE, my_last, -big))
        else:
            plan = np.maximum(plan, v)
            plan = np.minimum(plan, np.where(obs.own_last != NO_PRICE, my_last, big))
        # integer price, rounded toward own side, IR
        if is_buyer:
            price = np.floor(plan)
            price = np.minimum(price, np.floor(v))
        else:
            price = np.ceil(plan)
            price = np.maximum(price, np.ceil(v))
        price = np.clip(price, lo, hi)
        # IR repair (grid values are half-integers, so seller ceil(v) > v, buyer floor(v) < v)
        plan_surplus = sgn * (price - v)
        fair_surplus = sgn * (fair - v)
        accept = has & (a >= 0.0) & ((a >= plan_surplus) | (a >= fair_surplus))
        # never-accept-below-zero already guaranteed; also valid only if a standing offer exists
        kind = np.where(accept, ACCEPT, OFFER).astype(np.int64)
        # if our own offer would have non-positive surplus, accepting a nonnegative standing offer is better
        bad = plan_surplus < 0.0
        kind = np.where(bad & has & (a >= 0.0), ACCEPT, kind)
        price = np.where(bad, np.floor(v) if is_buyer else np.ceil(v), price)
        price = np.clip(price, lo, hi).astype(np.int64)
        # last resort: if still IR-violating offer, walk
        viol = (sgn * (price.astype(np.float64) - v) < 0.0) & (kind == OFFER)
        kind = np.where(viol, WALK, kind)
        return Actions(kind, price)
