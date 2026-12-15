"""The iteration-2 development pool F2 (``research/iteration2_design.md``, section 2).

F2 has four groups (strata), each split into clusters:

* ``C``, common tactics: the dev variants of every family in :mod:`negotiation.tactics`
  (``tactics.variants(family, "dev")``); cluster = family.
* ``L``, published agents: the 12 F2 families of :mod:`negotiation.literature.registry_e2`
  (``F2_FAMILIES``), 2 instances each; cluster = family.
* ``A``, AI-written: iteration 1's 40 strategies by 10 isolated authors (written with only the rules and
  the baselines), copied byte for byte to ``iter2/pools/A_dev/<author>/``; cluster = author.
* ``H``, human-calibrated: the 12 DEV cells of :mod:`negotiation.opponents.human` under value mappings A
  and B (synthetic models fitted to CraigslistBargain chats, not people); cluster = cell.

``iter2/pools/F2.json`` is the manifest: every member with its stratum, cluster, entry and (for files) the
sha256, plus the members excluded by the E2 eligibility checks. :func:`load_pool` returns
``[(stratum, cluster, member_name, StrategySpec), ...]`` and drops excluded members.

The headline score against F2 weights the four strata 1/4 each, the clusters of a stratum equally and the
members of a cluster equally (:func:`member_weights`, :func:`weighted_score`).
"""
from __future__ import annotations

import functools
import hashlib
import importlib
import json
import warnings
from pathlib import Path

from negotiation import firewall
from negotiation.core import StrategySpec
from negotiation.opponents import human

__all__ = ["STRATA", "C_FAMILIES", "MANIFEST", "load_manifest", "load_pool", "pool_specs", "member_weights",
           "weighted_score", "POOL_IDS", "group_members", "f2_literature_modules", "GroupUnavailable"]

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "iter2" / "pools" / "F2.json"
A_DIR = ROOT / "iter2" / "pools" / "A_dev"
STRATA = ("C", "L", "A", "H")
# Design 2.1 family ids (used while negotiation.tactics does not export FAMILIES).
C_FAMILIES = ("holdout", "anchor_split", "split", "steady", "boulware", "conceder", "tft", "nibbler",
              "hardliner", "fair", "rusher", "pushover")
POOL_IDS = ("F2", "F2_C", "F2_L", "F2_A", "F2_H")


class GroupUnavailable(ImportError):
    """A group's code is not in this checkout yet (another builder's module)."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_manifest(path: Path = MANIFEST) -> dict:
    return json.loads(Path(path).read_text()) if Path(path).exists() else {"members": [], "excluded": []}


# ---------------------------------------------------------------------------
# The four groups
# ---------------------------------------------------------------------------
def _group_c() -> list:
    # TODO(merge): negotiation.tactics is written by the tactics builder; API per the design contract:
    # tactics.variants(family, "dev") -> the dev variants of one family (StrategySpecs).
    try:
        tactics = importlib.import_module("negotiation.tactics")
    except ImportError as e:
        raise GroupUnavailable(f"negotiation.tactics is not merged yet ({e})") from None
    families = tuple(getattr(tactics, "FAMILIES", C_FAMILIES))
    out = []
    for fam in families:
        for i, v in enumerate(tactics.variants(fam, "dev")):
            if isinstance(v, tuple) and hasattr(tactics, "tactic_spec"):    # the merged API: (name, params)
                v = tactics.tactic_spec(fam, v[0], **v[1])
            if not isinstance(v, StrategySpec):
                raise TypeError(f"tactics.variants({fam!r}, 'dev') must return StrategySpecs, got {type(v)}")
            out.append(("C", fam, v.name or f"C_{fam}_{i + 1}", v))
    return out


def f2_literature_modules() -> dict:
    """{F2 family: module name in negotiation.literature}. From registry_e2 when merged, else the public
    F2 list with '-' -> '_' (the module naming rule of the literature package)."""
    try:
        reg = importlib.import_module("negotiation.literature.registry_e2")
        fams = reg.F2_FAMILIES
        if isinstance(fams, dict):
            return {f: (v[0] if isinstance(v, (tuple, list)) else getattr(v, "module", f.replace("-", "_")))
                    for f, v in fams.items()}
        return {f: f.replace("-", "_") for f in fams}
    except ImportError:
        pub = json.loads((ROOT / "iter2" / "pools" / "L_split_public.json").read_text())
        return {f: f.replace("-", "_") for f in pub["F2"]}


def _group_l() -> list:
    # TODO(merge): negotiation.literature.registry_e2 is written by the literature builder. Accepted APIs:
    # f2_specs() -> StrategySpecs with meta['library_family'], or F2_FAMILIES = {family: (module, class,
    # params_instance1, params_instance2)} as in iteration 1's DEV_FAMILIES.
    try:
        reg = importlib.import_module("negotiation.literature.registry_e2")
    except ImportError as e:
        raise GroupUnavailable(f"negotiation.literature.registry_e2 is not merged yet ({e})") from None
    if hasattr(reg, "f2_specs"):
        return [("L", s.meta.get("library_family") or s.meta.get("family") or s.family, s.name, s)
                for s in reg.f2_specs()]
    out = []
    for fam, (mod, cls_name, p1, p2) in reg.F2_FAMILIES.items():
        m = importlib.import_module(f"negotiation.literature.{mod}")
        cls = getattr(m, cls_name)
        for inst, p in ((1, p1), (2, p2)):
            name = f"L_{mod}_{inst}"
            spec = StrategySpec(name, functools.partial(cls, **dict(p)), "literature-F2",
                                {"source": str(Path(m.__file__).resolve()), "class": cls_name, "params": dict(p),
                                 "library_family": fam, "instance": inst})
            out.append(("L", fam, name, spec))
    return out


def _group_a(manifest: dict) -> list:
    out = []
    for m in manifest.get("members", []):
        if m["stratum"] != "A":
            continue
        e = m["entry"]
        path = ROOT / e["path"]
        digest = _sha256(path)
        if digest != e["sha256"]:
            raise RuntimeError(f"F2 member {m['name']}: {e['path']} sha256 {digest[:12]} != manifest "
                               f"{e['sha256'][:12]}")
        spec = firewall.load_strategy(path, e.get("class"), e.get("params") or {}, name=m["name"])
        spec.family = "ai-written"
        out.append(("A", m["cluster"], m["name"], spec))
    return out


def _group_h() -> list:
    code = hashlib.sha256(Path(human.__file__).read_bytes()).hexdigest()
    out = []
    for v in human.VARIANTS:
        for s in human.profile_specs(variant=v):
            meta = dict(s.meta)
            meta.update(source=str(Path(human.DEV_PROFILES_PATH).resolve()), **{"class": "HumanCalibrated"},
                        params={"profile": s.name, "variant": v, "code_sha256": code})
            out.append(("H", meta["profile"], s.name, StrategySpec(s.name, s.factory, s.family, meta)))
    return out


def group_members(group: str, manifest: dict | None = None) -> list:
    """All members of one group, before exclusions: [(stratum, cluster, name, spec)]."""
    manifest = load_manifest() if manifest is None else manifest
    if group == "C":
        return _group_c()
    if group == "L":
        return _group_l()
    if group == "A":
        return _group_a(manifest)
    if group == "H":
        return _group_h()
    raise KeyError(f"unknown group {group!r}")


def load_pool(pool_id: str = "F2", groups=None, strict: bool = False, manifest_path: Path = MANIFEST) -> list:
    """``[(stratum, cluster, member_name, StrategySpec)]`` of F2 (or one group: ``F2_C`` ... ``F2_H``),
    without the excluded members. A group whose code is not merged yet is skipped with a warning
    (``strict=True`` raises instead)."""
    if pool_id not in POOL_IDS:
        raise KeyError(f"unknown pool {pool_id!r} (known: {', '.join(POOL_IDS)})")
    if groups is None:
        groups = STRATA if pool_id == "F2" else (pool_id[-1],)
    manifest = load_manifest(manifest_path)
    excluded = {x["name"] for x in manifest.get("excluded", [])}
    out = []
    for g in groups:
        try:
            out += [m for m in group_members(g, manifest) if m[2] not in excluded]
        except GroupUnavailable as e:
            if strict:
                raise
            warnings.warn(f"F2 group {g} skipped: {e}", RuntimeWarning, stacklevel=2)
    names = [m[2] for m in out]
    if len(set(names)) != len(names):
        raise ValueError(f"duplicate F2 member names: {sorted({n for n in names if names.count(n) > 1})}")
    return out


def pool_specs(pool_id: str = "F2", **kw) -> list:
    """The StrategySpecs of :func:`load_pool` (for ``harness.resolve_pool``)."""
    return [m[3] for m in load_pool(pool_id, **kw)]


def member_weights(pool: list) -> dict:
    """{member name: weight}: strata 1/4 each (renormalized over the strata present), clusters equal
    within a stratum, members equal within a cluster. Weights sum to 1."""
    tree = {}
    for st, cl, nm, _ in pool:
        tree.setdefault(st, {}).setdefault(cl, []).append(nm)
    w = {}
    for st, clusters in tree.items():
        for cl, names in clusters.items():
            for nm in names:
                w[nm] = 1.0 / len(tree) / len(clusters) / len(names)
    return w


def weighted_score(per_member: dict, pool: list) -> float:
    """The stratified cluster-weighted mean of ``{member name: value}`` over ``pool``."""
    w = member_weights(pool)
    missing = set(w) - set(per_member)
    if missing:
        raise KeyError(f"no value for {len(missing)} F2 members, e.g. {sorted(missing)[:3]}")
    return float(sum(w[n] * per_member[n] for n in w))
