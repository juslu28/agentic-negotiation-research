"""Ledgered evaluations beyond single-file candidates.

* :class:`TrustedHarness` is a :class:`~negotiation.harness.DevHarness` that
  also accepts members of the trusted 26-parameter family (``parametric.py``,
  written before discovery): a ``ParametricParams``, a unit-cube vector, or a
  parametric ``StrategySpec``. Their key uses the sha256 of ``parametric.py``
  and ``theory_delegates.py`` as the source hash and the decoded parameters as
  params. It runs the opponents in parallel (``processes``; the per-opponent
  results are identical to the serial harness) and can tag every new ledger
  entry (e.g. ``{"generation": 3}``) for per-generation accounting.
* :func:`exact_evaluate` runs an EXACT evaluation (``negotiation.exact``:
  enumeration of the type grid, deterministic strategies only, K = 1) through
  any DevHarness ledger, charged as ``EXACT_CHARGE_N`` = 10,000 matches per
  opponent per role. Exact repeats are free, like every ledgered evaluation.
"""
from __future__ import annotations

import dataclasses
import hashlib
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import exact as exact_mod
from . import harness as hz
from . import parametric as pm
from . import theory_delegates as td
from .core import StrategySpec
from .discovery_config import EXACT_CHARGE_N
from .parallel import context, fork_map

__all__ = ["TrustedHarness", "exact_evaluate", "parametric_source_sha256", "objective_S"]


def parametric_source_sha256() -> str:
    h = hashlib.sha256()
    for f in (pm.__file__, td.__file__):
        h.update(Path(f).read_bytes())
    return h.hexdigest()


def _opp_task(j):
    c = context()
    spec, o, cfg, n, seed, play = c["spec"], c["opps"][j], c["config"], c["n"], c["seed"], c["play"]
    rs = play(spec.build(), o.build(), cfg, n, seed)      # candidate sells
    rb = play(o.build(), spec.build(), cfg, n, seed)      # candidate buys
    s_own, b_own = np.asarray(rs.seller_payoff, float), np.asarray(rb.buyer_payoff, float)
    both = 0.5 * (s_own.mean(axis=1) + b_own.mean(axis=1))
    se = both.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
    return {"as_seller": hz._role_summary(s_own, np.asarray(rs.buyer_payoff, float), np.asarray(rs.deal), rs,
                                          "seller"),
            "as_buyer": hz._role_summary(b_own, np.asarray(rb.seller_payoff, float), np.asarray(rb.deal), rb,
                                         "buyer"),
            "mean": hz._f(both.mean()), "se": hz._f(se)}


class TrustedHarness(hz.DevHarness):
    """DevHarness + trusted parametric candidates, parallel opponents and entry tags."""

    def __init__(self, *args, processes: int = 1, tags: dict | None = None, **kw):
        super().__init__(*args, **kw)
        self.processes = int(processes)
        self.tags = dict(tags) if tags else None

    def _candidate(self, candidate):
        params = None
        if isinstance(candidate, pm.ParametricParams):
            params = candidate
        elif isinstance(candidate, (np.ndarray, list, tuple)) and len(candidate) == pm.DIM and \
                all(isinstance(x, (int, float, np.floating, np.integer)) for x in candidate):
            params = pm.decode(np.asarray(candidate, dtype=float))
        elif isinstance(candidate, StrategySpec) and not (candidate.meta or {}).get("source") and \
                "params" in (candidate.meta or {}) and "vector" in (candidate.meta or {}):
            params = pm.ParametricParams(**candidate.meta["params"])
        if params is None:
            return super()._candidate(candidate)
        spec = pm.parametric_spec(params, name="candidate")
        info = {"path": "negotiation.parametric", "class": "ParametricDelegate", "params": params.as_dict(),
                "source_sha256": parametric_source_sha256()}
        return spec, info

    def _run(self, spec, opp_specs, cfg, n, seed) -> dict:
        ctx = dict(spec=spec, opps=list(opp_specs), config=cfg, n=n, seed=seed, play=self._play_function())
        outs = fork_map(_opp_task, range(len(opp_specs)), ctx, self.processes, chunksize=1)
        per = {o.name: r for o, r in zip(opp_specs, outs)}
        m = np.array([r["mean"] for r in outs])
        ses = np.array([r["se"] for r in outs], dtype=float)
        return {"per_opponent": per,
                "overall": {"mean": hz._f(m.mean()), "se_sim": hz._f(math.sqrt(np.sum(ses ** 2)) / len(m)),
                            "n_opponents": len(m),
                            "invalid": int(sum(p[r]["invalid"] for p in per.values() for r in ("as_seller", "as_buyer"))),
                            "ir_violations": int(sum(p[r]["ir_violations"] for p in per.values()
                                                     for r in ("as_seller", "as_buyer")))}}

    def _write(self, entry: dict) -> None:
        if self.tags:
            entry["tags"] = dict(self.tags)
        super()._write(entry)


def objective_S(results: dict, strata: dict, weights=None, exclude=()) -> float:
    """The selection score S from a ledger result's per-opponent means (``exclude``: F cells
    dropped by leave-self-out)."""
    from .arena import pool_scores
    return float(pool_scores({k: v["mean"] for k, v in results["per_opponent"].items()}, strata, weights,
                             exclude=exclude))


# ---------------------------------------------------------------------------
# Exact evaluations through the ledger
# ---------------------------------------------------------------------------
def _exact_role(r: exact_mod.ExactResult, role: str) -> dict:
    own = r.seller_payoff if role == "seller" else r.buyer_payoff
    opp = r.buyer_payoff if role == "seller" else r.seller_payoff
    return {"mean": hz._f(own), "se": 0.0, "deal_rate": hz._f(r.deal_rate), "deal_se": 0.0,
            "opp_mean": hz._f(opp), "invalid": int(getattr(r, f"invalid_{role}")),
            "ir_violations": int(getattr(r, f"ir_violations_{role}"))}


def exact_evaluate(h: hz.DevHarness, candidate, opponents=None, config=None) -> hz.EvalResult:
    """Exact (enumerated) evaluation of ``candidate`` against ``opponents`` through ``h``'s ledger.

    Charged as ``EXACT_CHARGE_N`` matches per opponent per role (K must be 1). Candidate and
    opponents must be deterministic (``exact.exact_play`` checks it and raises otherwise).
    Results have the shape of :meth:`DevHarness.evaluate` results with zero SEs and
    ``"exact": True``.
    """
    cfg = h.config if config is None else config
    if cfg.K != 1:
        raise ValueError("exact evaluations need K = 1")
    spec, cand = h._candidate(candidate)
    opp_specs, opp_info = h._opponents(opponents)
    if hz.engine_fingerprint(h.fingerprint_files) != h.engine_fingerprint:
        raise hz.EngineChanged("engine files changed since this harness was created; start a new process")
    exact_sha = hashlib.sha256(Path(exact_mod.__file__).read_bytes()).hexdigest()
    ident = {"candidate": {k: cand[k] for k in ("source_sha256", "class", "params")}, "opponents": opp_info,
             "config": dataclasses.asdict(cfg), "mode": "exact", "exact_sha256": exact_sha,
             "charge_n": EXACT_CHARGE_N, "play": "negotiation.exact:exact_play"}
    key_nofp = hz._sha256_bytes(hz._canon(ident).encode())
    key = hz._sha256_bytes(hz._canon({**ident, "engine": h.engine_fingerprint}).encode())
    cost = EXACT_CHARGE_N * len(opp_specs) * 2
    with hz._Lock(h.ledger_path):
        h._reload()
        stale = sum(1 for e in h._entries if e.get("key_nofp") == key_nofp
                    and e.get("engine_fingerprint") != h.engine_fingerprint)
        hit = h._index.get(key)
        used = h.used_games
        if hit is not None and hit.get("engine_fingerprint") == h.engine_fingerprint:
            return hz.EvalResult(key, True, 0, used, h.budget_games - used, hit["results"], hit, stale)
        if used + cost > h.budget_games:
            raise hz.BudgetExceeded(f"worker {h.worker_id}: exact evaluation charged {cost} games, "
                                    f"{h.budget_games - used} of {h.budget_games} remain")
        t0 = time.perf_counter()
        per = {}
        for o in opp_specs:
            rs = exact_mod.exact_play(spec, o, cfg, check_determinism=True)     # candidate sells
            rb = exact_mod.exact_play(o, spec, cfg, check_determinism=True)     # candidate buys
            per[o.name] = {"as_seller": _exact_role(rs, "seller"), "as_buyer": _exact_role(rb, "buyer"),
                           "mean": hz._f(0.5 * (rs.seller_payoff + rb.buyer_payoff)), "se": 0.0}
        m = np.array([p["mean"] for p in per.values()])
        results = {"per_opponent": per, "exact": True,
                   "overall": {"mean": hz._f(m.mean()), "se_sim": 0.0, "n_opponents": len(m),
                               "invalid": int(sum(p[r]["invalid"] for p in per.values()
                                                  for r in ("as_seller", "as_buyer"))),
                               "ir_violations": int(sum(p[r]["ir_violations"] for p in per.values()
                                                        for r in ("as_seller", "as_buyer")))},
                   "wall_seconds": round(time.perf_counter() - t0, 3)}
        entry = {"key": key, "key_nofp": key_nofp, "worker": h.worker_id,
                 "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "candidate": cand, "opponents": opp_info, "config": hz._config_record(cfg),
                 "n": EXACT_CHARGE_N, "seed": None, "mode": "exact", "play": "negotiation.exact:exact_play",
                 "games_charged": cost, "cumulative_games": used + cost, "budget_games": h.budget_games,
                 "engine_fingerprint": h.engine_fingerprint, "results": results}
        h._write(entry)
        h._entries.append(entry)
        h._index.setdefault(key, entry)
        h._loaded_size = h.ledger_path.stat().st_size
    return hz.EvalResult(key, False, cost, used + cost, h.budget_games - used - cost, results, entry, stale)
