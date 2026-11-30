"""Author kit: a minimal, self-contained copy of the ``negotiation`` package.

It holds the game contract (``core.py``), the strategy helpers (``strategy_utils.py``), the
game engine (``engine.py``), the source of the classic baselines (``baselines.py``), the
eligibility checker (``firewall.py``) and a development harness limited to the 9 behaviorally
distinct classic baselines with a budget of 2,000,000 games (``harness.py``). Nothing else is
included. See ``KIT.md`` in the directory above ``src/``.
"""
__version__ = "0.1.0"
KIT = "author-kit/v1"
