"""Black-box peer opponents for discovery workers (protocol section 6.4).

After each generation the coordinator publishes the active strategies of all
workers and challengers as compiled bytecode (``.pyc``, docstrings stripped)
together with a registry ``peers.json``. Workers may play against them through
their DevHarness, but may not read or decompile them (audited).

    from negotiation.peers import peer_specs
    opponents = peer_specs("/home/user/agentic-negotiation-research/.published/arena/ai/gen_00/peers.json")
    h.evaluate(candidate, opponents=opponents)

Each spec's ``meta["source"]`` is the absolute path of its ``.pyc`` file, so the
harness fingerprints peers by their bytecode.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
from pathlib import Path

from negotiation.core import StrategySpec


def _load_class(pyc_path: Path, class_name: str, modname: str):
    loader = importlib.machinery.SourcelessFileLoader(modname, str(pyc_path))
    spec = importlib.util.spec_from_loader(modname, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return getattr(module, class_name)


def peer_specs(registry_path, exclude_author: str | None = None) -> list:
    """StrategySpecs for every peer in a published ``peers.json``.

    ``exclude_author`` drops a worker's own strategies (self-play is kin).
    """
    registry_path = Path(registry_path).resolve()
    entries = json.loads(registry_path.read_text())
    specs = []
    for i, e in enumerate(entries):
        if exclude_author is not None and e.get("author") == exclude_author:
            continue
        pyc = (registry_path.parent / e["file"]).resolve()
        cls = _load_class(pyc, e["class"], f"_peer_{registry_path.parent.name}_{i}")
        params = dict(e.get("params") or {})
        specs.append(StrategySpec(
            name=e["name"],
            factory=(lambda c=cls, p=params: c(**p)),
            family="peer:" + e.get("author", "?"),
            meta={"source": str(pyc), "class": e["class"], "params": params,
                  "author": e.get("author"), "challenger": bool(e.get("challenger", False))},
        ))
    return specs
