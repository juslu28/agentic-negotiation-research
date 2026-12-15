"""Exact expectations for DETERMINISTIC strategies over the type grids (K = 1).

With deterministic strategies the only randomness of a game is the pair of
private values and the breakdown draws. Conditional on no breakdown so far,
the history is a deterministic function of (c, v), so a game that would end
at turn ``tau`` without breakdowns survives its ``max(tau - 1, 0)`` breakdown
draws (one per rejection at turns ``1 .. tau - 1``) with probability
``(1 - q) ** max(tau - 1, 0)``. Hence

    E[payoff] = sum_{c, v} f(c) f(v) (1 - q)^max(tau(c, v) - 1, 0) * payoff(c, v),

where ``tau`` and the price come from ONE run of the reference engine over all
grid pairs with breakdowns switched off (the engine is run with ``q = 0`` while
each strategy sees the true config, including ``q``, through a thin wrapper).
This is exact up to floating point, and it doubles as a positive control for
the engine: Monte Carlo runs of :func:`negotiation.engine.play_matches` must
agree with it within their standard errors.

:func:`exact_play` checks determinism by running the grid twice with different
strategy random streams (``check_determinism``); a strategy that uses its rng
raises ``ValueError``.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import numpy as np

from .core import END_DEADLINE, END_INVALID, END_WALK_BUYER, END_WALK_SELLER, EnvConfig, MatchInfo, Strategy, \
    StrategySpec
from .engine import play_matches

__all__ = ["SeesConfig", "grid_pairs", "ExactResult", "exact_play", "exact_metagame"]


class SeesConfig(Strategy):
    """Wrapper: forwards every call to ``inner`` but shows it ``config``."""

    def __init__(self, inner, config: EnvConfig):
        self.inner = inner
        self.shown = config
        self.name = str(getattr(inner, "name", "strategy"))

    def reset_match(self, info) -> None:
        self.inner.reset_match(MatchInfo(info.role, info.n, self.shown, info.rng))

    def start_game(self, start) -> None:
        self.inner.start_game(start)

    def act(self, obs):
        return self.inner.act(obs)

    def end_game(self, end) -> None:
        self.inner.end_game(end)


def _build(x):
    return x.build() if isinstance(x, StrategySpec) else x


def grid_pairs(config: EnvConfig):
    """All (cost, value) pairs of the grids with their probabilities.

    Returns ``costs`` [m], ``values`` [m], ``weights`` [m] (summing to 1).
    ``value_mode="ordered"`` (E2): every pair of distinct grid indices i < j, equally likely, with the
    seller at the lower point (as :func:`negotiation.engine.draw_match_randomness` draws them)."""
    if getattr(config, "value_mode", "independent") == "ordered":
        g = config.cost_grid
        i, j = np.triu_indices(g.size, k=1)
        return g[i], g[j], np.full(i.size, 1.0 / i.size)
    c, fc = np.unique(config.cost_grid, return_counts=True)
    v, fv = np.unique(config.value_grid, return_counts=True)
    C, V = np.meshgrid(c, v, indexing="ij")
    W = (fc / fc.sum())[:, None] * (fv / fv.sum())[None, :]
    return C.ravel(), V.ravel(), W.ravel()


@dataclass
class ExactResult:
    """Exact expectations (per game) of one ordered pairing on the grids."""

    seller_name: str
    buyer_name: str
    q: float
    seller_payoff: float
    buyer_payoff: float
    deal_rate: float
    efficiency: float            # E[realized surplus] / E[first-best surplus]
    mean_price: float            # conditional on a deal
    breakdown_rate: float
    walk_rate: float
    deadline_rate: float
    mean_deal_turn: float        # conditional on a deal
    invalid_seller: int          # counts over the no-breakdown paths of all grid pairs
    invalid_buyer: int
    ir_violations_seller: int
    ir_violations_buyer: int
    # per grid pair (no-breakdown path)
    costs: np.ndarray
    values: np.ndarray
    weights: np.ndarray
    deal: np.ndarray
    price: np.ndarray
    end_turn: np.ndarray
    end_reason: np.ndarray
    survival: np.ndarray         # P(the path survives its breakdown draws)

    @property
    def total(self) -> float:
        return self.seller_payoff + self.buyer_payoff

    def summary(self) -> dict:
        return {k: getattr(self, k) for k in (
            "seller_payoff", "buyer_payoff", "deal_rate", "efficiency", "mean_price", "breakdown_rate",
            "walk_rate", "deadline_rate", "mean_deal_turn", "invalid_seller", "invalid_buyer",
            "ir_violations_seller", "ir_violations_buyer")}


def exact_play(seller, buyer, config: EnvConfig, check_determinism: bool = True) -> ExactResult:
    """Exact expected outcome of ``seller`` vs ``buyer`` (Strategy or StrategySpec;
    specs are rebuilt for the determinism check) under ``config`` (K must be 1)."""
    if config.K != 1:
        raise ValueError("exact_play needs K = 1")
    q = float(config.q)
    engine_cfg = dataclasses.replace(config, q=0.0)
    costs, values, w = grid_pairs(config)
    m = costs.size

    def run(seed, s, b):
        return play_matches(SeesConfig(_build(s), config), SeesConfig(_build(b), config), engine_cfg, m, seed,
                            seller_values=costs[:, None], buyer_values=values[:, None])

    res = run(0, seller, buyer)
    if check_determinism:
        if not (isinstance(seller, StrategySpec) and isinstance(buyer, StrategySpec)):
            raise ValueError("check_determinism needs StrategySpecs (fresh instances per run)")
        res2 = run(1, seller, buyer)
        for f in ("deal", "price", "end_turn", "end_reason"):
            if not np.array_equal(getattr(res, f), getattr(res2, f)):
                raise ValueError(f"{res.seller_name} vs {res.buyer_name}: outcome depends on the strategy rng; "
                                 "exact enumeration needs deterministic strategies")
    deal = res.deal[:, 0]
    price = res.price[:, 0]
    tau = res.end_turn[:, 0]
    reason = res.end_reason[:, 0]
    surv = (1.0 - q) ** np.maximum(tau - 1, 0)
    wd = w * surv * deal
    p_deal = float(wd.sum())
    sp = float((wd * (price - costs)).sum())
    bp = float((wd * (values - price)).sum())
    fb = float((w * np.maximum(values - costs, 0.0)).sum())
    nan = float("nan")
    walked = (reason == END_WALK_SELLER) | (reason == END_WALK_BUYER) | (reason == END_INVALID)
    return ExactResult(
        seller_name=res.seller_name, buyer_name=res.buyer_name, q=q,
        seller_payoff=sp, buyer_payoff=bp, deal_rate=p_deal,
        efficiency=(sp + bp) / fb if fb > 0 else nan,
        mean_price=float((wd * price).sum()) / p_deal if p_deal > 0 else nan,
        breakdown_rate=float((w * (1.0 - surv)).sum()),
        walk_rate=float((w * surv * walked).sum()),
        deadline_rate=float((w * surv * (reason == END_DEADLINE)).sum()),
        mean_deal_turn=float((wd * tau).sum()) / p_deal if p_deal > 0 else nan,
        invalid_seller=res.invalid_seller, invalid_buyer=res.invalid_buyer,
        ir_violations_seller=res.ir_violations_seller, ir_violations_buyer=res.ir_violations_buyer,
        costs=costs, values=values, weights=w, deal=deal, price=price, end_turn=tau, end_reason=reason,
        survival=surv,
    )


def exact_metagame(specs, config: EnvConfig, check_determinism: bool = False) -> dict:
    """Exact role-averaged meta-game of deterministic StrategySpecs.

    Returns ``S[i, j]`` (seller payoff when i sells to j), ``B[i, j]`` (buyer
    payoff when i buys from j), ``M = (S + B) / 2``, ``deal[i, j]`` and
    ``eff[i, j]`` (ordered pairing seller i, buyer j), ``names`` and the
    ExactResults ``pairs[(i, j)]``.
    """
    names = [s.name for s in specs]
    n = len(specs)
    S = np.zeros((n, n))
    B = np.zeros((n, n))
    deal = np.zeros((n, n))
    eff = np.zeros((n, n))
    pairs = {}
    for i in range(n):
        for j in range(n):
            r = exact_play(specs[i], specs[j], config, check_determinism=check_determinism)
            pairs[i, j] = r
            S[i, j] = r.seller_payoff
            B[j, i] = r.buyer_payoff
            deal[i, j] = r.deal_rate
            eff[i, j] = r.efficiency
    return dict(names=names, S=S, B=B, M=(S + B) / 2.0, deal=deal, eff=eff, pairs=pairs)
