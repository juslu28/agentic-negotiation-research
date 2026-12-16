"""Theory strategies re-derived for E2 (``research/iteration2_design.md`` 4.2(d); ``research/theory_e2.md``).

Each strategy plays both roles, is deterministic (never touches its rng), valid and individually rational,
ignores cheap-talk claims, and walks only when no IR price exists (design A1). Posted prices use the E2
conditional prior (:func:`negotiation.theory_e2.posted_price`): p*(c) = round((100 + c)/2) and
b*(v) = round(v/2) on the E2 grid.

``PP_E2``  optimal posted price. Seller asks p*(c) at every offer and accepts only offers >= p*(c), also at
           the final response; buyer offers b*(v) and accepts only asks <= b*(v).
           Adaptation from iteration 1's PP: the price maximizes against the CONDITIONAL prior (v uniform
           above c, c uniform below v). On the unit grid the prices coincide with iteration 1's.
``D_E2``   last offer. Buyer: offers price_min until its last offer turn T - 1, then the optimal final offer
           b*(v); accepts an ask iff it is <= b*(v). Seller (``seller_hold="posted"``, the contract): asks
           p*(c) at every offer turn, accepts an intermediate offer iff >= p*(c), and at the final response
           accepts iff b >= c + m*, the commitment margin that maximizes its payoff against a buyer who best
           responds to the prior (m* = :func:`negotiation.theory_e2.optimal_margin`, 20 on E2).
           ``buyer_margin`` = m makes the buyer's final offer the best reply to a seller committed to m
           (b_m(v) = argmax (v - b) P(c + m <= b | v)); m = 0 is the contract's D_E2.
           ``seller_hold="max"`` asks price_max instead, which hides c (iteration 1's D seller); the posted
           hold reveals c to within two grid points, which a code-aware buyer can exploit (theory_e2.md).
           Adaptation: iteration 1's seller accepted any IR final offer (m = 0), a best response at the
           last move but worth less against a best-responding buyer; with q = 0 the commitment costs
           nothing in delay.
``CSB_E2`` iteration 1's CSB unchanged: Boulware (psi = 0.2) from the extreme price to the
           Chatterjee-Samuelson target (2/3)c + 25 / (2/3)v + 25/3, AC_next, committed final threshold.
           Adaptation: none in the rule; the C-S target was derived for independent uniform values, so in
           E2 it is a shading heuristic without an equilibrium claim. The clock now has 10 offer turns.
``AGD_E2`` iteration 1's AGD with a deadline hazard. With q = 0 the Abreu-Gul rate -ln(1 - q) is 0 and AGD
           would never concede early, so the cost of delay is replaced by the deadline: at turn t the
           per-turn rate is -ln(1 - 1/(T - t)) (the hazard of an end spread uniformly over the remaining
           turns), plus -ln(1 - q). It concedes (accepts the standing demand) at the median AG concession
           time, never below its CSB target. Opening: p*(c) / b*(v) under the conditional prior.
``COMMIT_E2`` the committed player of the commit/yield game: PP_E2 as seller, D_E2 as buyer
           (``d_e2_spec(seller_final="posted")``).
"""
from __future__ import annotations

import functools
import math

import numpy as np

from .core import StrategySpec
from .theory_delegates import AbreuGulDetector, CSShadedBoulware, PostedPrice, TheoryDelegate

__all__ = ["PostedPriceE2", "LastOfferE2", "CSShadedBoulwareE2", "AbreuGulDeadlineE2", "pp_e2_spec",
           "d_e2_spec", "csb_e2_spec", "agd_e2_spec", "commit_e2_spec", "theory_e2_specs", "DEADLINE_RATE_CAP"]

DEADLINE_RATE_CAP = 1e6     # rate at the last own turn: any obstinacy there triggers the concession


def _post(role, value, config):
    from .theory_e2 import posted_price
    return posted_price(role, value, config)


class PostedPriceE2(PostedPrice):
    """PP_E2 (see the module docstring)."""

    name = "PP_E2"

    def start_game(self, start) -> None:
        TheoryDelegate.start_game(self, start)
        self.post = _post(self.role, self.value, self.config)


class LastOfferE2(TheoryDelegate):
    """D_E2 (see the module docstring). ``seller_final``: "margin" (accept b >= c + margin, default m*) or
    "posted" (accept only b >= p*(c): the committed posted price)."""

    name = "D_E2"

    def __init__(self, seller_hold: str = "posted", seller_final: str = "margin", margin=None,
                 buyer_margin: float = 0.0):
        if seller_hold not in ("posted", "max") or seller_final not in ("margin", "posted"):
            raise ValueError("seller_hold in {posted, max}, seller_final in {margin, posted}")
        if margin is not None and margin < 0:
            raise ValueError("margin must be >= 0")
        if buyer_margin < 0:
            raise ValueError("buyer_margin must be >= 0")
        self.seller_hold, self.seller_final, self.margin = seller_hold, seller_final, margin
        self.buyer_margin = float(buyer_margin)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        post = _post(self.role, self.value, cfg)
        if self.seller:
            self.hold = post if self.seller_hold == "posted" else np.full(self.n, cfg.price_max, np.int64)
            if self.seller_final == "posted":
                self.final_thr = post.astype(np.float64)
            else:
                from .theory_e2 import optimal_margin
                m = optimal_margin(cfg) if self.margin is None else float(self.margin)
                self.final_thr = self.value + m
        elif self.buyer_margin:
            from .theory_e2 import posted_price
            self.final_offer = posted_price(self.role, self.value, cfg, margin=self.buyer_margin)
        else:
            self.final_offer = post

    def act(self, obs):
        if self.seller:
            if obs.final_response:
                return self.reply(obs, None, self.acceptable(obs, self.final_thr))
            return self.reply(obs, self.hold, self.acceptable(obs, self.hold))
        last = obs.t == self.config.T - 1
        bid = self.final_offer if last else np.full(self.n, self.config.price_min, np.int64)
        return self.reply(obs, bid, self.acceptable(obs, self.final_offer))


class CSShadedBoulwareE2(CSShadedBoulware):
    name = "CSB_E2"


class AbreuGulDeadlineE2(AbreuGulDetector):
    """AGD_E2: AGD with the deadline hazard (see the module docstring)."""

    name = "AGD_E2"

    def opening(self):
        return _post(self.role, self.value, self.config)

    def act(self, obs):
        if not obs.final_response:
            left = self.config.T - obs.t
            base = -math.log1p(-float(self.config.q))
            self.rate = base + (DEADLINE_RATE_CAP if left <= 1 else -math.log1p(-1.0 / left))
        return super().act(obs)


def _spec(cls, name: str, **params) -> StrategySpec:
    return StrategySpec(name=name, factory=functools.partial(cls, **params), family="theory_e2",
                        meta={"class": cls.__name__, "params": dict(params)})


def pp_e2_spec(name: str = "PP_E2") -> StrategySpec:
    return _spec(PostedPriceE2, name)


def d_e2_spec(name: str = "D_E2", seller_hold: str = "posted", seller_final: str = "margin",
              margin=None, buyer_margin: float = 0.0) -> StrategySpec:
    return _spec(LastOfferE2, name, seller_hold=seller_hold, seller_final=seller_final, margin=margin,
                 buyer_margin=buyer_margin)


def csb_e2_spec(name: str = "CSB_E2", psi: float = 0.2) -> StrategySpec:
    return _spec(CSShadedBoulwareE2, name, psi=psi)


def agd_e2_spec(name: str = "AGD_E2", psi: float = 0.2, window: int = 3, threshold: float = 1.0,
                scale: float = 1.0) -> StrategySpec:
    return _spec(AbreuGulDeadlineE2, name, psi=psi, window=window, threshold=threshold, scale=scale)


def commit_e2_spec(name: str = "COMMIT_E2") -> StrategySpec:
    """Committed in both roles: posted price as seller, last-offer TIOLI as buyer."""
    return d_e2_spec(name, seller_hold="posted", seller_final="posted")


def theory_e2_specs() -> list:
    """PP_E2, D_E2, CSB_E2, AGD_E2."""
    return [pp_e2_spec(), d_e2_spec(), csb_e2_spec(), agd_e2_spec()]
