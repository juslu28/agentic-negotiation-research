"""H_R variant K: registry adapter for the sealed human model class K (protocol 4.2).

``scripts/coordinator/setup_heldout.py hr_fit`` copies this file to ``heldout/H_R/human_k_member.py``.
Each variant-K member of the held-out pool is a registry ``file`` entry that points at it::

    {"kind": "file", "path": "heldout/H_R/human_k_member.py", "class": "HumanKMember",
     "params": {"profile": "<K profile>", "profiles": "heldout/H_R/human_k_heldout.json",
                "code": "heldout/sealed/human_k"}, "source_sha256": "<sha256 of this file>"}

``HumanKMember`` imports the revealed K code (``<code>/human_k.py``, verified against its sealed hash
at the reveal; its directory is on ``sys.path`` while it loads, so it can import its own modules),
asks the K module's own loader ``profile_specs(<profiles>)`` for one StrategySpec per fitted HELDOUT
profile (the loader convention of ``negotiation.opponents.human``), picks the spec whose
``meta['profile']`` (or name) is ``profile``, builds it and delegates every call to it. Relative
paths are resolved against the repository root (two levels above this file).

Like the human-calibrated models, this is trusted project code: it reads files, so it is exempt from
the single-file static scan and must pass the dynamic checks (protocol 3). The models are synthetic
stand-ins for humans.
"""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

from negotiation.core import Strategy, StrategySpec

ROOT = Path(__file__).resolve().parents[2]
K_MODULE = "human_k.py"
K_LOADER = "k_profile_specs"   # the revealed K module's loader name


def resolve(path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def load_k_module(code="heldout/sealed/human_k"):
    """The K module ``<code>/human_k.py``, imported once per process under a private name."""
    d = resolve(code).resolve()
    name = "_heldout_human_k_" + hashlib.sha256(str(d).encode()).hexdigest()[:12]
    mod = sys.modules.get(name)
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location(name, d / K_MODULE)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {d / K_MODULE}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    sys.path.insert(0, str(d))
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    finally:
        try:
            sys.path.remove(str(d))
        except ValueError:
            pass
    return mod


def k_specs(code="heldout/sealed/human_k", profiles="heldout/H_R/human_k_heldout.json") -> list:
    """Every StrategySpec the K module's loader builds from the fitted profile file."""
    mod = load_k_module(code)
    loader = getattr(mod, K_LOADER, None)
    if not callable(loader):
        raise AttributeError(f"{resolve(code) / K_MODULE} has no {K_LOADER}(path); write the variant-K entries "
                             "by hand (scripts/coordinator/setup_heldout.py documents the entry format)")
    specs = list(loader(resolve(profiles)))
    if not specs or not all(isinstance(s, StrategySpec) for s in specs):
        raise TypeError(f"{K_LOADER}({profiles}) must return a non-empty list of StrategySpecs")
    return specs


def profile_id(spec: StrategySpec) -> str:
    return str((spec.meta or {}).get("profile") or spec.name)


def k_spec(profile: str, code="heldout/sealed/human_k", profiles="heldout/H_R/human_k_heldout.json"):
    found = [s for s in k_specs(code, profiles) if profile_id(s) == profile or s.name == profile]
    if len(found) != 1:
        raise KeyError(f"{len(found)} K profiles named {profile!r} in {profiles}")
    return found[0]


class HumanKMember(Strategy):
    """One fitted HELDOUT profile of the sealed K model (both roles); delegates to the K strategy."""

    name = "human-K"

    def __init__(self, profile: str, profiles: str = "heldout/H_R/human_k_heldout.json",
                 code: str = "heldout/sealed/human_k"):
        self.profile, self.profiles, self.code = str(profile), str(profiles), str(code)
        self._inner = k_spec(self.profile, self.code, self.profiles).build()

    def reset_match(self, info) -> None:
        super().reset_match(info)
        self._inner.reset_match(info)

    def start_game(self, start) -> None:
        super().start_game(start)
        self._inner.start_game(start)

    def act(self, obs):
        return self._inner.act(obs)

    def end_game(self, end) -> None:
        self._inner.end_game(end)
