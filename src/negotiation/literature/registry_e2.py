"""Iteration 2: the development half F2 of the published-agent group L (research/iteration2_design.md 2.2).

``F2_FAMILIES`` maps each of the 12 F2 family ids of ``iter2/pools/L_split_public.json`` to the
StrategySpec factories of its two instances (zero-argument callables, so every call builds fresh specs).
Only F2 families are listed here: the R2 half stays sealed. ``f2_specs()`` returns all 24 specs.

Spec names are ``l2-<family>-<instance>``; ``meta`` carries the module file (``source``, for the firewall's
static scan and subprocess check), the class, the parameters, the family and the instance.
"""
from __future__ import annotations

import functools
import importlib
from pathlib import Path

from negotiation.core import StrategySpec

__all__ = ["F2_FAMILIES", "F2_PARAMS", "f2_specs", "f2_family_of"]

_DIR = Path(__file__).resolve().parent

# family id -> (module, class, instance-1 params, instance-2 params)
F2_PARAMS = {
    "agentgg": ("agentgg", "AgentGG", {"nash_div": 1.7}, {"nash_div": 2.0}),
    "aspiration_adaptation": ("aspiration_adaptation", "AspirationAdaptation",
                              {"eps": 0.01, "up": 0.02, "down": 0.10}, {"eps": 0.01, "up": 0.0, "down": 0.05}),
    "bayesian-reservation-learner": ("bayesian_reservation_learner", "BayesianReservationLearner",
                                     {"sigma_f": 0.2, "delta": 0}, {"sigma_f": 0.35, "delta": 3}),
    "cuhkagent": ("cuhkagent", "CUHKAgent", {"lam0": 0.6, "lam1": 0.9, "h": 0.7},
                  {"lam0": 0.4, "lam1": 0.8, "h": 0.6}),
    "gahboninho": ("gahboninho", "Gahboninho", {"tau_p": 0.2, "rho0": 0.02, "lam": 0.15},
                   {"tau_p": 0.3, "rho0": 0.05, "lam": 0.25}),
    "nash_seeker": ("nash_seeker", "NashBargainingSeeker", {"alpha": 0.5}, {"alpha": 0.6}),
    "nice_tit_for_tat": ("nice_tit_for_tat", "NiceTitForTat", {"bonus0": 0.1}, {"bonus0": 0.3}),
    "omac": ("omac", "OMAC", {"beta": 0.3, "u_min": 0.0}, {"beta": 0.6, "u_min": 0.2}),
    "ponpoko": ("ponpoko", "PonPokoAgent", {"scale": 1.0}, {"scale": 2.0}),
    "schelling_focal": ("schelling_focal", "SchellingFocalPoint", {"G": 10}, {"G": 5}),
    "the_fawkes": ("the_fawkes", "TheFawkes", {"beta": 0.2, "kappa": 1.0}, {"beta": 0.5, "kappa": 0.6}),
    "zero-intelligence-constrained-trader": ("zero_intelligence_constrained", "ZeroIntelligenceConstrained",
                                             {"improve": True}, {"improve": False}),
}


def _spec(family: str, instance: int) -> StrategySpec:
    mod, cls_name, p1, p2 = F2_PARAMS[family]
    cls = getattr(importlib.import_module(f"negotiation.literature.{mod}"), cls_name)
    params = dict(p1 if instance == 1 else p2)
    return StrategySpec(
        name=f"l2-{family}-{instance}", factory=functools.partial(cls, **params), family="literature-F2",
        meta={"source": str(_DIR / f"{mod}.py"), "class": cls_name, "params": params,
              "library_family": family, "instance": instance, "cluster": family})


F2_FAMILIES = {fam: [functools.partial(_spec, fam, 1), functools.partial(_spec, fam, 2)] for fam in F2_PARAMS}


def f2_specs() -> list:
    """All 24 F2 specs (family order as in F2_PARAMS, instance 1 then 2)."""
    return [f() for facs in F2_FAMILIES.values() for f in facs]


def f2_family_of(name: str) -> str:
    """Family id of an F2 spec name ``l2-<family>-<instance>``."""
    return name[3:].rsplit("-", 1)[0]
