"""Game-theory benchmarks for the bilateral trade environment.

All functions take the public :class:`~negotiation.core.EnvConfig`; private
values are uniform over the points of the config's grids (duplicates count as
extra probability mass).

* :func:`first_best` -- efficient trade rate P(v > c) and surplus E[max(v-c, 0)].
* :func:`second_best` -- the exact Myerson-Satterthwaite second-best on the
  discrete grids: a linear program maximizing E[Q (v - c)] over trade rules Q
  subject to the discrete virtual-value budget constraint
  E[Q (phi_B(v) - gamma_S(c))] >= 0 and monotone interim trade probabilities
  (as in ``research/scoping_scripts/theory_benchmarks.py``).
* :func:`chatterjee_samuelson` -- the linear equilibrium of the sealed-bid
  k = 1/2 double auction for values uniform on [lo, hi]
  (b = 2/3 v + lo/3 + (hi-lo)/12, s = 2/3 c + lo/3 + (hi-lo)/4), evaluated on the grids.
* :func:`stahl_shares` -- finite-horizon alternating offers with breakdown
  risk q: proposer share x_t = 1 - (1-q) x_{t+1}, x_T = 1.
"""
from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

from .core import EnvConfig

__all__ = [
    "type_distribution", "first_best", "virtual_values", "second_best", "chatterjee_samuelson",
    "stahl_shares", "stahl_first_share", "rubinstein_share", "nash_bargaining_price",
]


def type_distribution(grid) -> tuple:
    """Sorted support points and their probabilities for a uniform draw from ``grid``."""
    pts, counts = np.unique(np.asarray(grid, dtype=np.float64), return_counts=True)
    return pts, counts / counts.sum()


def first_best(config: EnvConfig) -> dict:
    """Exact first-best benchmarks on the grids."""
    v, fv = type_distribution(config.value_grid)
    c, fc = type_distribution(config.cost_grid)
    w = fv[:, None] * fc[None, :]
    gain = v[:, None] - c[None, :]
    return dict(trade_rate=float((w * (gain > 0)).sum()),
                surplus=float((w * np.maximum(gain, 0.0)).sum()))


def virtual_values(config: EnvConfig) -> tuple:
    """Discrete virtual values (v, fv, phi_B), (c, fc, gamma_S).

    phi_B(v_k) = v_k - (v_{k+1} - v_k) (1 - F(v_k)) / f(v_k)
    gamma_S(c_k) = c_k + (c_k - c_{k-1}) F(c_{k-1}) / f(c_k)
    On the E0 grid these are v_k - (99 - k) and c_k + k.
    """
    v, fv = type_distribution(config.value_grid)
    c, fc = type_distribution(config.cost_grid)
    Fv = np.cumsum(fv)
    Fc = np.cumsum(fc)
    phi = v.copy()
    phi[:-1] -= np.diff(v) * (1.0 - Fv[:-1]) / fv[:-1]
    gam = c.copy()
    gam[1:] += np.diff(c) * Fc[:-1] / fc[1:]
    return (v, fv, phi), (c, fc, gam)


def second_best(config: EnvConfig) -> dict:
    """Exact Myerson-Satterthwaite second-best (HiGHS linear program).

    Returns surplus, trade_prob, efficiency (surplus / first-best surplus),
    the optimal trade rule ``Q`` [buyer type, seller type] and the type grids.
    """
    (v, fv, phi), (c, fc, gam) = virtual_values(config)
    m, k = v.size, c.size
    w = fv[:, None] * fc[None, :]
    gain = v[:, None] - c[None, :]
    obj = -(w * gain).ravel()
    budget = (w * (phi[:, None] - gam[None, :])).ravel()
    idx = np.arange(m * k).reshape(m, k)
    rows, cols, vals = [], [], []
    # buyer interim trade probability nondecreasing: QB_i - QB_{i+1} <= 0
    r = np.repeat(np.arange(m - 1), k)
    rows += [r, r]
    cols += [idx[:-1].ravel(), idx[1:].ravel()]
    vals += [np.tile(fc, m - 1), -np.tile(fc, m - 1)]
    # seller interim trade probability nonincreasing: QS_{j+1} - QS_j <= 0
    r2 = (m - 1) + np.repeat(np.arange(k - 1), m)
    rows += [r2, r2]
    cols += [idx[:, 1:].T.ravel(), idx[:, :-1].T.ravel()]
    vals += [np.tile(fv, k - 1), -np.tile(fv, k - 1)]
    mono = sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                             shape=((m - 1) + (k - 1), m * k))
    A = sparse.vstack([sparse.csr_matrix(-budget[None, :]), mono]).tocsr()
    b = np.zeros(A.shape[0])
    res = linprog(obj, A_ub=A, b_ub=b, bounds=(0, 1), method="highs")
    if res.status != 0:  # pragma: no cover
        raise RuntimeError(f"second-best LP failed: {res.message}")
    Q = res.x.reshape(m, k)
    surplus = float(-res.fun)
    fb = first_best(config)["surplus"]
    return dict(surplus=surplus, trade_prob=float((w * Q).sum()), efficiency=surplus / fb,
                budget_slack=float(budget @ res.x), Q=Q, buyer_types=v, seller_types=c)


def chatterjee_samuelson(config: EnvConfig, lo: float | None = None, hi: float | None = None) -> dict:
    """Outcome of the C-S linear equilibrium (values uniform on [lo, hi]) on the grids.

    Defaults: [lo, hi] = [price_min, price_max]. Trade iff bid >= ask, at the
    midpoint price.
    """
    lo = float(config.price_min if lo is None else lo)
    hi = float(config.price_max if hi is None else hi)
    v, fv = type_distribution(config.value_grid)
    c, fc = type_distribution(config.cost_grid)
    bid = 2.0 / 3.0 * v + lo / 3.0 + (hi - lo) / 12.0
    ask = 2.0 / 3.0 * c + lo / 3.0 + (hi - lo) / 4.0
    w = fv[:, None] * fc[None, :]
    # Tolerance: on E0 bid == ask exactly when v - c = 25, but the float values can differ by an
    # ulp, which used to drop 3 of those 75 pairs (surplus 14.1475 instead of the exact 14.155).
    trade = bid[:, None] >= ask[None, :] - 1e-9
    price = (bid[:, None] + ask[None, :]) / 2.0
    gain = v[:, None] - c[None, :]
    tw = w * trade
    surplus = float((tw * gain).sum())
    rate = float(tw.sum())
    return dict(trade_rate=rate, surplus=surplus,
                efficiency=surplus / first_best(config)["surplus"],
                mean_price=float((tw * price).sum() / rate) if rate > 0 else float("nan"),
                buyer_gain=float((tw * (v[:, None] - price)).sum()),
                seller_gain=float((tw * (price - c[None, :])).sum()))


def stahl_shares(T: int, q: float) -> np.ndarray:
    """Proposer shares [x_1, ..., x_T] with x_T = 1 and x_t = 1 - (1 - q) x_{t+1}.

    x_1 is the first proposer's (the seller's) complete-information SPE share
    with T offers and breakdown probability q after each rejection.
    """
    if T < 1:
        raise ValueError("T must be >= 1")
    x = np.empty(T)
    x[-1] = 1.0
    for t in range(T - 2, -1, -1):
        x[t] = 1.0 - (1.0 - q) * x[t + 1]
    return x


def stahl_first_share(T: int, q: float) -> float:
    """Closed form x_1 = 1/(2-q) + (-(1-q))**(T-1) * (1 - 1/(2-q))."""
    r = rubinstein_share(q)
    return r + (-(1.0 - q)) ** (T - 1) * (1.0 - r)


def rubinstein_share(q: float) -> float:
    """Infinite-horizon proposer share with breakdown risk q (no discounting): 1/(2-q)."""
    return 1.0 / (2.0 - q)


def nash_bargaining_price(v, c, beta: float = 0.5):
    """(Asymmetric) Nash bargaining price c + beta (v - c)."""
    return np.asarray(c) + beta * (np.asarray(v) - np.asarray(c))
