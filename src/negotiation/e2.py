"""Iteration 2 environment E2 and its scale (research/iteration2_design.md, section 1).

E2 is the game of iteration 2:
- **Values.** Two distinct points of the grid {0.5, 1.5, ..., 99.5} are drawn at random; the buyer gets the
  higher one, so a deal is always possible (``value_mode="ordered"``).
- **Rounds.** Five rounds: ``T = 10`` offer turns. The seller names a price at turns 0, 2, 4, 6, 8 and the
  buyer at turns 1, 3, 5, 7, 9. At each turn the mover may instead accept the standing offer. After the
  buyer's fifth price, the seller accepts it or there is no deal (turn 10, the final response).
- **No breakdown risk:** ``q = 0``.
- **Single game, no claims:** one game per match, cheap-talk claims off.

The headline unit is the **share of the pie**: 100 x U / E[v - c], where U is the role-averaged expected
surplus per game. 50% is an even split of every deal. Because E[v - c] is a constant of the environment,
this is a linear rescaling of price points: every contrast, interval and test carries over exactly.
"""
from __future__ import annotations

import numpy as np

from .core import EnvConfig

__all__ = ["E2", "make_e2", "expected_pie", "share_pct", "points_from_share", "pie"]


def make_e2(**overrides) -> EnvConfig:
    """E2, with optional overrides (for example ``T=4`` in tests or exact checks)."""
    kw = dict(T=10, q=0.0, K=1, claims_enabled=False, value_mode="ordered", name="E2")
    kw.update(overrides)
    return EnvConfig(**kw)


E2 = make_e2()


def expected_pie(config: EnvConfig = E2) -> float:
    """E[v - c] under the config's value prior, computed exactly on the grid.

    ordered mode: the mean |g_i - g_j| over distinct pairs. For the 100-point unit grid this is 101/3.
    independent mode: E[max(v - c, 0)], the first-best gains per game (16.665 for E0).
    """
    if config.value_mode == "ordered":
        g = config.cost_grid
        d = np.abs(g[:, None] - g[None, :])
        n = g.size
        return float(d.sum() / (n * (n - 1)))
    c, v = config.cost_grid, config.value_grid
    return float(np.maximum(v[None, :] - c[:, None], 0.0).mean())


def pie(costs, values) -> np.ndarray:
    """Per-game gains from trade max(v - c, 0)."""
    return np.maximum(np.asarray(values, float) - np.asarray(costs, float), 0.0)


def share_pct(u, config: EnvConfig = E2):
    """Surplus per game (price points, role-averaged) -> share of the pie in percent."""
    return 100.0 * np.asarray(u, dtype=float) / expected_pie(config)


def points_from_share(s, config: EnvConfig = E2):
    """Inverse of :func:`share_pct`."""
    return np.asarray(s, dtype=float) * expected_pie(config) / 100.0
