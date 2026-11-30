"""Adapter for the development challenger O_dev (``negotiation.oracle.dev_challenger``).

The oracle is built by another agent; this adapter calls it with only the
keyword arguments its signature accepts and normalizes what it returns
(a dict or an object with any of the attribute names below). If the oracle is
missing, every call logs a warning and returns ``None``; callers then skip the
step and say so in their records.

Expected (any subset): the challenger spec (``challenger`` / ``challenger_spec``
/ ``spec`` / ``best_spec``) or its unit-cube vector (``theta`` / ``best_theta``),
U(target; c*) (``u_target`` / ``U_target`` / ``target_payoff`` / ``u_leader``),
and U(c*; target) (``u_challenger`` / ``U_challenger`` / ``challenger_payoff``).
A missing U(target; c*) is computed here by playing both roles with CRN.
X_dev(d) = S(d) - U(d; c*_dev) (protocol 6.5).
"""
from __future__ import annotations

import importlib
import inspect
import logging
import warnings

import numpy as np

from . import discovery_config as dc
from .core import StrategySpec
from .engine import play_matches

__all__ = ["oracle_available", "run_dev_challenger", "dev_exploitability"]

log = logging.getLogger(__name__)


def _oracle():
    try:
        mod = importlib.import_module("negotiation.oracle")
    except ImportError:
        return None
    return getattr(mod, "dev_challenger", None)


def oracle_available() -> bool:
    return _oracle() is not None


def _get(r, *names):
    for nm in names:
        if isinstance(r, dict) and nm in r:
            return r[nm]
        if not isinstance(r, dict) and hasattr(r, nm):
            return getattr(r, nm)
    return None


def _jsonable(x):
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items() if not isinstance(v, StrategySpec)}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [_jsonable(v) for v in list(x)]
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    return repr(x)


def run_dev_challenger(target_spec: StrategySpec, *, budget_games=None, seed=None, config=None,
                       ledger_path=None, processes: int = 1, label: str = "") -> dict | None:
    """Call O_dev against ``target_spec``; None (with a warning) if the oracle is unavailable."""
    fn = _oracle()
    if fn is None:
        msg = f"negotiation.oracle.dev_challenger is not available: O_dev skipped {label}".strip()
        warnings.warn(msg, RuntimeWarning, stacklevel=2)
        log.warning(msg)
        return None
    offered = dict(budget_games=budget_games if budget_games is not None else dc.ODEV_DEFAULT_BUDGET_GAMES,
                   seed=seed, config=config if config is not None else dc.e0_config(),
                   ledger_path=None if ledger_path is None else str(ledger_path), processes=processes)
    try:
        params = inspect.signature(fn).parameters
        takes_kw = any(p.kind == p.VAR_KEYWORD for p in params.values())
        kw = {k: v for k, v in offered.items() if v is not None and (takes_kw or k in params)}
    except (TypeError, ValueError):
        kw = {}
    r = fn(target_spec, **kw)
    spec = _get(r, "challenger", "challenger_spec", "spec", "best_spec")
    theta = _get(r, "theta", "best_theta")
    if spec is None and theta is not None:
        from .parametric import parametric_spec
        spec = parametric_spec(np.asarray(theta, float), name=f"odev{('_' + label) if label else ''}")
    return {"challenger": spec, "theta": None if theta is None else [float(x) for x in theta],
            "u_target": _get(r, "u_target", "U_target", "target_payoff", "u_leader"),
            "u_challenger": _get(r, "u_challenger", "U_challenger", "challenger_payoff"),
            "kwargs_passed": sorted(kw), "raw": _jsonable(r if isinstance(r, dict) else getattr(r, "__dict__", {}))}


def _u_both_roles(a: StrategySpec, b: StrategySpec, n: int, seed: int, config) -> float:
    rs = play_matches(a, b, config, n, seed)
    rb = play_matches(b, a, config, n, seed)
    return float(0.5 * (rs.seller_payoff.mean() + rb.buyer_payoff.mean()))


def dev_exploitability(target_spec: StrategySpec, S_target: float, *, n_check: int = dc.ODEV_CHECK_N,
                       check_seed: int | None = None, **kw) -> dict | None:
    """X_dev = S(target) - U(target; c*_dev); None if the oracle is unavailable."""
    r = run_dev_challenger(target_spec, **kw)
    if r is None:
        return None
    cfg = kw.get("config") or dc.e0_config()
    u_t = r["u_target"]
    if u_t is None:
        if r["challenger"] is None:
            raise RuntimeError("O_dev returned neither U(target; challenger) nor a challenger")
        cs = check_seed if check_seed is not None else kw.get("seed")
        if cs is None:
            raise ValueError("re-scoring U(target; challenger) needs a seed (check_seed or seed)")
        u_t = _u_both_roles(target_spec, r["challenger"], n_check, int(cs), cfg)
        r["u_target_source"] = f"computed here: n={n_check} per role, CRN"
    r["u_target"] = float(u_t)
    r["S_target"] = float(S_target)
    r["x_dev"] = float(S_target) - float(u_t)
    return r
