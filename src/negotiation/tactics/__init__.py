"""Common-tactics library C (design section 2.1) and the tier-1 pocket rule (section 4.2(c)).

* ``families.py``: the twelve tactic families (single-file strategy module, firewall-clean).
* ``pocket.py``: the three-number pocket rule, with ``decode`` / ``encode`` / ``describe``.
* This module: the registry (``FAMILIES``, ``PLAIN_NAMES``, ``PARAM_RANGES``), StrategySpec
  factories (``tactic_spec`` and one ``<family>_spec`` per family, ``pocket_spec``) and the variant
  draws (``variants``).

Variant draws (public rule)
---------------------------
``variants(family, pool, salt=None)`` draws ``N_VARIANTS = 2`` parameter settings for a family:

* pool ``"dev"``: ``rng = numpy.random.default_rng(int(sha256("iter2-dev:" + family).hexdigest(), 16) % 2**63)``;
* pool ``"heldout"``: the same with the string ``salt + ":C:" + family`` (the salt is sealed).

For each variant in turn, each parameter in ``PARAMS`` order is drawn from its public range:
``int`` uniform over the whole numbers lo..hi (``rng.integers(lo, hi + 1)``), ``float`` uniform
(``rng.uniform(lo, hi)``), ``log`` log-uniform (``exp(rng.uniform(log lo, log hi))``), ``choice``
uniform over the options (``rng.integers(len(options))``); floats are rounded to 3 decimals.
Variant names are ``<family>_<pool><i>`` (i = 1, 2).
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
from pathlib import Path
from types import MappingProxyType

import numpy as np

from ..core import StrategySpec
from . import families as _fam
from . import pocket as _pocket
from .families import FAMILY_CLASSES
from .pocket import PocketParams, PocketRule, decode, describe, encode

__all__ = ["FAMILIES", "CLASSES", "PLAIN_NAMES", "PARAM_RANGES", "N_VARIANTS", "tactic_spec", "variants",
           "variant_specs", "dev_variant_specs", "write_variants", "pocket_spec", "PocketParams", "PocketRule",
           "decode", "encode", "describe", "DEV_VARIANTS_PATH"] + [f"{c.family}_spec" for c in FAMILY_CLASSES]

FAMILIES = tuple(c.family for c in FAMILY_CLASSES)
CLASSES = MappingProxyType({c.family: c for c in FAMILY_CLASSES})
PLAIN_NAMES = MappingProxyType({c.family: c.plain_name for c in FAMILY_CLASSES})
PARAM_RANGES = MappingProxyType({c.family: MappingProxyType({p[0]: tuple(p[1:]) for p in c.PARAMS})
                                 for c in FAMILY_CLASSES})
N_VARIANTS = 2
_FAMILIES_SRC = str(Path(_fam.__file__).resolve())
_POCKET_SRC = str(Path(_pocket.__file__).resolve())
DEV_VARIANTS_PATH = Path(__file__).resolve().parents[3] / "iter2" / "pools" / "C_dev_variants.json"


def tactic_spec(family: str, name: str | None = None, **params) -> StrategySpec:
    """StrategySpec for one tactic. ``meta['source']`` names ``families.py`` (firewall-checkable)."""
    cls = CLASSES[family]
    cls(**params)                                   # validate now, not at the first match
    nm = name or f"{family}(" + ",".join(f"{k}={v}" for k, v in params.items()) + ")"
    return StrategySpec(name=nm, factory=functools.partial(cls, **params), family="common-tactic",
                        meta={"source": _FAMILIES_SRC, "class": cls.__name__, "params": dict(params),
                              "tactic_family": family, "plain_name": cls.plain_name})


for _c in FAMILY_CLASSES:                           # holdout_spec(delta=4, name=None), ...
    globals()[f"{_c.family}_spec"] = functools.partial(tactic_spec, _c.family)


def pocket_spec(params=None, name: str | None = None, **kw) -> StrategySpec:
    """StrategySpec for a pocket rule from PocketParams, a unit-cube vector, or keywords."""
    if params is not None and not isinstance(params, PocketParams):
        params = decode(params)
    params = params if params is not None else PocketParams(**kw)
    d = params.as_dict()
    nm = name or "pocket(o={open_frac:g},k={concede_frac:g},m={margin:d})".format(**d)
    return StrategySpec(name=nm, factory=functools.partial(PocketRule, **d), family="pocket",
                        meta={"source": _POCKET_SRC, "class": "PocketRule", "params": d,
                              "vector": encode(params).tolist(), "description": describe(params)})


def _rng(family: str, pool: str, salt) -> np.random.Generator:
    if pool == "dev":
        key = "iter2-dev:" + family
    elif pool == "heldout":
        if not salt:
            raise ValueError("held-out variants need the sealed salt")
        key = str(salt) + ":C:" + family
    else:
        raise ValueError("pool must be 'dev' or 'heldout'")
    return np.random.default_rng(int(hashlib.sha256(key.encode()).hexdigest(), 16) % 2 ** 63)


def variants(family: str, pool: str, salt=None) -> list:
    """[(variant_name, params), ...]: ``N_VARIANTS`` draws from the family's public ranges (module doc)."""
    cls = CLASSES[family]
    rng = _rng(family, pool, salt)
    out = []
    for i in range(N_VARIANTS):
        params = {}
        for name, lo, hi, kind in cls.PARAMS:
            if kind == "int":
                params[name] = int(rng.integers(lo, hi + 1))
            elif kind == "float":
                params[name] = round(float(rng.uniform(lo, hi)), 3)
            elif kind == "log":
                params[name] = round(float(math.exp(rng.uniform(math.log(lo), math.log(hi)))), 3)
            elif kind == "choice":
                params[name] = lo[int(rng.integers(len(lo)))]
            else:  # pragma: no cover
                raise ValueError(kind)
        out.append((f"{family}_{pool}{i + 1}", params))
    return out


def variant_specs(pool: str = "dev", salt=None) -> list:
    """StrategySpecs of every family's variants, in FAMILIES order."""
    return [tactic_spec(f, nm, **p) for f in FAMILIES for nm, p in variants(f, pool, salt)]


def dev_variant_specs() -> list:
    return variant_specs("dev")


def write_variants(path=DEV_VARIANTS_PATH) -> dict:
    """Write the dev variants (with the public ranges and the source hash) to ``path``."""
    src = Path(_FAMILIES_SRC).read_bytes()
    doc = {
        "format": "iter2-C-variants/v1", "pool": "dev", "n_per_family": N_VARIANTS,
        "seed_rule": "numpy.random.default_rng(int(sha256('iter2-dev:' + family).hexdigest(), 16) % 2**63); "
                     "per variant, PARAMS in order; int: integers(lo, hi+1); float: uniform; log: log-uniform; "
                     "choice: integers(len); floats rounded to 3 decimals",
        "source": "src/negotiation/tactics/families.py", "source_sha256": hashlib.sha256(src).hexdigest(),
        "families": {f: {"plain_name": PLAIN_NAMES[f], "class": CLASSES[f].__name__,
                         "param_ranges": {k: {"lo": v[0], "hi": v[1], "kind": v[2]}
                                          for k, v in PARAM_RANGES[f].items()},
                         "variants": [{"name": nm, "params": p} for nm, p in variants(f, "dev")]}
                     for f in FAMILIES},
    }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    return doc
