"""The fixed development pool F (protocol section 4.1) and behavioral identity.

F has two strata:

* ``L_F`` (classic, literature and theory): the 9 behaviorally distinct
  baselines (``linear`` stands for linear / truthful_linear / credulous and
  ``bluffer_limit`` for the three bluffers, which play identically with claims
  off), the 4 theory delegates, and the development half of the literature
  library from the optional hook ``negotiation.literature.literature_dev_specs()``
  (skipped with a warning while that module does not exist);
* ``H_F`` (human-calibrated): the 12 DEV profiles under value-mapping variant
  A and the same 12 under variant B. They are synthetic stand-ins for humans,
  fitted on DEV CraigslistBargain posts only.

``dev_pool()`` returns ``(specs, strata)`` with ``strata[name]`` the stratum
label; ``pool_fingerprint`` is a stable sha256 of the pool (names, strata and
each opponent's source fingerprint).

Behavioral identity: ``behavior_hash`` plays a strategy against a fixed probe
battery (the firewall probes, the 13 baselines and the theory delegates), in
both roles, ``PROBE_N`` matches at ``PROBE_SEED``, and hashes its own action
logs. Equal hashes mean identical action logs on the battery; this is the
deduplication rule for control submissions and the ranking set (7.3).
"""
from __future__ import annotations

import hashlib
import json
import warnings
from pathlib import Path

from . import firewall
from .baselines import baseline_specs
from .core import BUYER, SELLER, StrategySpec
from .discovery_config import PROBE_N, PROBE_SEED, STRATUM_H, STRATUM_L, e0_config
from .engine import play_matches
from .harness import spec_fingerprint
from .opponents import human
from .parallel import context, fork_map
from .theory_delegates import theory_specs

__all__ = ["L_F_BASELINES", "BASELINE_ALIASES", "baseline_pool", "theory_pool", "literature_pool",
           "human_pool", "dev_pool", "pool_fingerprint", "probe_battery", "behavior_hash",
           "behavior_hashes"]

L_F_BASELINES = ("boulware", "linear", "conceder", "hardliner", "split_difference", "tft_absolute",
                 "tft_relative", "naive_acceptor", "bluffer_limit")
BASELINE_ALIASES = {"linear": ("linear", "truthful_linear", "credulous"),
                    "bluffer_limit": ("bluffer_limit", "bluffer_final", "bluffer_outside")}


def baseline_pool() -> list:
    by_name = {s.name: s for s in baseline_specs()}
    missing = [n for n in L_F_BASELINES if n not in by_name]
    if missing:
        raise RuntimeError(f"baselines missing from baseline_specs(): {missing}")
    return [by_name[n] for n in L_F_BASELINES]


def theory_pool() -> list:
    return list(theory_specs())


def literature_pool(strict: bool = False) -> list:
    """The development half of the literature library (hook; empty with a warning if absent)."""
    try:
        from . import literature  # noqa: F401  (built by another agent)
    except ImportError:
        msg = "negotiation.literature is not available: F is built WITHOUT the literature stratum members"
        if strict:
            raise
        warnings.warn(msg, RuntimeWarning, stacklevel=2)
        return []
    fn = getattr(literature, "literature_dev_specs", None)
    if fn is None:
        msg = "negotiation.literature has no literature_dev_specs(): F is built WITHOUT literature members"
        if strict:
            raise ImportError(msg)
        warnings.warn(msg, RuntimeWarning, stacklevel=2)
        return []
    specs = list(fn())
    if not all(isinstance(s, StrategySpec) for s in specs):
        raise TypeError("literature_dev_specs() must return StrategySpecs")
    return specs


def _with_fingerprintable_meta(spec: StrategySpec, variant: str) -> StrategySpec:
    """Human profile specs record only the profile file's base name as ``meta['source']``; give
    them an absolute source plus the profile, variant and model-code hash, so
    ``harness.spec_fingerprint`` works from any working directory."""
    meta = dict(spec.meta or {})
    code = Path(human.__file__).read_bytes()
    meta.update(source=str(Path(human.DEV_PROFILES_PATH).resolve()), source_name=meta.get("source"),
                **{"class": "HumanCalibrated"},
                params={"profile": spec.name, "variant": variant,
                        "code_sha256": hashlib.sha256(code).hexdigest()})
    return StrategySpec(spec.name, spec.factory, spec.family, meta)


def human_pool() -> list:
    out = []
    for v in ("A", "B"):
        out += [_with_fingerprintable_meta(s, v) for s in human.profile_specs(variant=v)]
    return out


def pooled_human_spec(variant: str = "A", name: str | None = None) -> StrategySpec:
    """The pooled DEV human model (all DEV dialogues), a ranking-set member (protocol 7.3)."""
    rec = json.loads(Path(human.DEV_PROFILES_PATH).read_text())
    params = rec["pooled"]["params"]
    nm = name or f"human-pooled-{variant}"
    spec = StrategySpec(nm, (lambda params=params, nm=nm, v=variant: human.HumanCalibrated(params, nm, v)),
                        "human-calibrated", {"description": rec["pooled"].get("description"), "variant": variant,
                                             "source": Path(human.DEV_PROFILES_PATH).name})
    return _with_fingerprintable_meta(spec, variant)


def dev_pool(include_literature: bool = True, strict_literature: bool = False):
    """``(specs, strata)``: the development pool F and ``{name: "L_F" | "H_F"}``."""
    lf = baseline_pool() + theory_pool() + (literature_pool(strict_literature) if include_literature else [])
    hf = human_pool()
    specs = lf + hf
    names = [s.name for s in specs]
    if len(set(names)) != len(names):
        dup = sorted({n for n in names if names.count(n) > 1})
        raise ValueError(f"duplicate opponent names in F: {dup}")
    strata = {s.name: STRATUM_L for s in lf}
    strata.update({s.name: STRATUM_H for s in hf})
    return specs, strata


def pool_fingerprint(specs, strata) -> str:
    rows = sorted((s.name, strata[s.name], spec_fingerprint(s)) for s in specs)
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


# ---------------------------------------------------------------------------
# Behavioral identity
# ---------------------------------------------------------------------------
def probe_battery() -> list:
    """Fixed probe battery: firewall probes + the 13 baselines + the 4 theory delegates."""
    return list(firewall.default_opponents(include_baselines=True)) + theory_pool()


def behavior_hash(spec: StrategySpec, configs=None, battery=None, n: int = PROBE_N,
                  seed: int = PROBE_SEED) -> str:
    """sha256 of ``spec``'s own action logs against every battery member, both roles, in each
    config (default: E0 only)."""
    configs = [e0_config()] if configs is None else list(configs)
    battery = probe_battery() if battery is None else list(battery)
    h = hashlib.sha256()
    for cfg in configs:
        for opp in battery:
            rs = play_matches(spec, opp, cfg, n, seed, record=True)
            rb = play_matches(opp, spec, cfg, n, seed, record=True)
            h.update(f"{cfg.name}|{opp.name}|".encode())
            h.update(firewall.action_log_hash(rs, SELLER).encode())
            h.update(firewall.action_log_hash(rb, BUYER).encode())
    return h.hexdigest()


def _hash_task(i):
    c = context()
    return behavior_hash(c["specs"][i], c["configs"], c["battery"], c["n"], c["seed"])


def behavior_hashes(specs, configs=None, n: int = PROBE_N, seed: int = PROBE_SEED,
                    processes: int = 1) -> list:
    """``behavior_hash`` for each spec (in order), optionally in parallel."""
    specs = list(specs)
    ctx = dict(specs=specs, configs=[e0_config()] if configs is None else list(configs),
               battery=probe_battery(), n=n, seed=seed)
    return fork_map(_hash_task, range(len(specs)), ctx, processes)


_F_HASHES: dict = {}


def f_member_hashes(pool, processes: int = 1) -> dict:
    """``{F member name: behavior_hash}`` (E0), cached per pool fingerprint in this process."""
    specs, strata = pool
    key = pool_fingerprint(specs, strata)
    if key not in _F_HASHES:
        _F_HASHES[key] = dict(zip([s.name for s in specs], behavior_hashes(specs, processes=processes)))
    return _F_HASHES[key]


def self_cells(specs, pool, processes: int = 1, hashes=None) -> list:
    """Leave-self-out (D-002: S excludes self-play): for each spec, the F members that are
    behaviorally identical to it (identical action logs on the probe battery in E0)."""
    fh = f_member_hashes(pool, processes)
    hashes = behavior_hashes(specs, processes=processes) if hashes is None else hashes
    return [sorted(nm for nm, h in fh.items() if h == hx) for hx in hashes]
