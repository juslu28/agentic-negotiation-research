"""Literature library: the development half (``research/literature_library.md``).

Each module is a single-file strategy that passes ``negotiation.firewall``: it
imports only numpy and ``negotiation.core`` / ``negotiation.strategy_utils``, plays
both roles, ignores claims, is valid and individually rational, and is
deterministic given ``info.rng``. Specs and sources are in the library file;
module docstrings repeat the parameters of both instances.

``literature_dev_specs()`` returns one StrategySpec per development family
(instance 1, the development opponents of protocol section 4.1);
``literature_dev_specs(instance=2)`` the alternative parameterizations.
"""
from __future__ import annotations

import functools
import importlib
from pathlib import Path

from negotiation.core import StrategySpec

__all__ = ["DEV_FAMILIES", "literature_dev_specs"]

_DIR = Path(__file__).resolve().parent

# library family name -> (module, class, instance-1 params, instance-2 params), in split order
DEV_FAMILIES = {
    "Win-stay lose-shift": ("win_stay_lose_shift", "WinStayLoseShift",
                            {"delta": 0.1, "eps": 0.01}, {"delta": 0.2, "eps": 0.01}),
    "Gjerstad-Dickhaut belief trader": ("gjerstad_dickhaut", "GjerstadDickhautTrader",
                                        {"kappa": 2.0}, {"kappa": 0.5}),
    "Gahboninho": ("gahboninho", "Gahboninho",
                   {"tau_p": 0.2, "rho0": 0.02, "lam": 0.15}, {"tau_p": 0.3, "rho0": 0.05, "lam": 0.25}),
    "Optimal-stopping acceptor": ("optimal_stopping", "OptimalStoppingAcceptor",
                                  {"dist": "normal", "sd_min": 0.05, "sd1": 0.2}, {"dist": "uniform"}),
    "Schelling focal point": ("schelling_focal", "SchellingFocalPoint", {"G": 10}, {"G": 5}),
    "Aspiration adaptation": ("aspiration_adaptation", "AspirationAdaptation",
                              {"eps": 0.01, "up": 0.02, "down": 0.10}, {"eps": 0.01, "up": 0.0, "down": 0.05}),
    "Zeuthen risk strategy": ("zeuthen", "ZeuthenRisk", {"strict": False}, {"strict": True}),
    "Nash bargaining seeker": ("nash_seeker", "NashBargainingSeeker", {"alpha": 0.5}, {"alpha": 0.6}),
    "PonPokoAgent": ("ponpoko", "PonPokoAgent", {"scale": 1.0}, {"scale": 2.0}),
}


def literature_dev_specs(instance: int = 1) -> list:
    """One StrategySpec per development family (``instance`` 1 or 2).

    ``meta['source']`` names the module file, so ``negotiation.firewall.check_strategy``
    can run its static scan and clean-subprocess check on the spec.
    """
    if instance not in (1, 2):
        raise ValueError("instance must be 1 or 2")
    specs = []
    for family, (mod, cls_name, p1, p2) in DEV_FAMILIES.items():
        cls = getattr(importlib.import_module(f"{__name__}.{mod}"), cls_name)
        params = dict(p1 if instance == 1 else p2)
        name = f"lit_{mod}" + ("" if instance == 1 else "_i2")
        specs.append(StrategySpec(
            name=name, factory=functools.partial(cls, **params), family="literature-dev",
            meta={"source": str(_DIR / f"{mod}.py"), "class": cls_name, "params": params,
                  "library_family": family, "instance": instance}))
    return specs
