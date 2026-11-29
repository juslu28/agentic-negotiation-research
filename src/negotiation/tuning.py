"""Tuned baselines (protocol 5.3; comparator classes b and c), tuned by CMA-ES on S.

* ``static`` (class b): the Faratin time-dependent family -- opening, concession
  exponent psi, reservation shading, final-response margin -- as the subspace
  of the 26-parameter family spanned by those four coordinates (every other
  coordinate at its default, where the family plays exactly like
  ``baselines.TimeDependent``).
* ``adaptive`` (class c): relative tit-for-tat with initial concession,
  reciprocity weight, shading and a concession floor
  (``comparators/relative_tft.py``, a firewall-clean single file; it is not a
  subspace of the 26-parameter family, whose reciprocity term is absolute).

Each family gets ``TUNE_BUDGET_GAMES`` (100M) games through its own ledger
(``TrustedHarness``). The objective is S (2/3 L_F + 1/3 H_F, all of F) at
``TUNE_EVAL_N`` matches per role per opponent. The budget is split into
``TUNE_SEED_PHASES`` phases with different CRN seeds (deterministic within a
phase; less overfitting to one sample), keeping ``TUNE_FINAL_REEVAL``
evaluations to re-score the best points on a common final seed; the best of
those is the tuned baseline. The state is saved after every phase, and an
interrupted phase is re-run from the saved state with its evaluations served
free from the ledger. Output: ``<root>/<family>/best.json``.

CLI::

    python -m negotiation.tuning --family static [--root tuning] [--processes 2]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from . import discovery_config as dc
from .cmaes import CMAES, run_search
from .harness import engine_fingerprint
from .ledgered import TrustedHarness, objective_S
from .parametric import PARAM_NAMES, ParametricParams, decode, encode
from .pools import dev_pool, pool_fingerprint
from .seeds import load_seeds

__all__ = ["FAMILIES", "to_candidate", "to_entry", "tune", "tuned_entry", "ADAPTIVE_PATH", "main"]

ADAPTIVE_PATH = Path(__file__).resolve().parent / "comparators" / "relative_tft.py"
FAMILIES = ("static", "adaptive")
_STATIC_IDX = [PARAM_NAMES.index(c) for c in dc.TUNE_STATIC_COORDS]


def _dim(family: str) -> int:
    return len(dc.TUNE_STATIC_COORDS) if family == "static" else len(dc.TUNE_ADAPTIVE_RANGES)


def _adaptive_params(u) -> dict:
    return {k: float(lo + float(x) * (hi - lo)) for (k, (lo, hi)), x in zip(dc.TUNE_ADAPTIVE_RANGES.items(), u)}


def _static_theta(u) -> np.ndarray:
    theta = encode(ParametricParams())
    theta[_STATIC_IDX] = np.clip(np.asarray(u, float), 0.0, 1.0)
    return theta


def to_candidate(family: str, u):
    """The harness candidate for a point u of the family's unit cube."""
    if family == "static":
        return decode(_static_theta(u))
    return (str(ADAPTIVE_PATH), "RelativeTFT", _adaptive_params(u))


def to_entry(family: str, u, name: str | None = None) -> dict:
    """An arena/selection registry entry for a point u."""
    name = name or f"tuned_{family}"
    if family == "static":
        return {"author": "tuned", "name": name, "kind": "parametric", "params": decode(_static_theta(u)).as_dict(),
                "candidate": False}
    return {"author": "tuned", "name": name, "kind": "file", "path": str(ADAPTIVE_PATH), "class": "RelativeTFT",
            "params": _adaptive_params(u), "candidate": False}


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=1, allow_nan=False))
    os.replace(tmp, path)


def tune(family: str, *, root="tuning", pool=None, seeds=None, budget_games: int = dc.TUNE_BUDGET_GAMES,
         n: int = dc.TUNE_EVAL_N, processes: int = dc.TUNE_PROCESSES, progress: bool = False) -> dict:
    """Tune one family (resumable; returns the stored result if already complete). ``seeds``: the
    production seed file (keys tuning_b / tuning_c; default ``$NEGOTIATION_SEEDS``)."""
    if family not in FAMILIES:
        raise ValueError(f"family must be one of {FAMILIES}")
    fdir = Path(root) / family
    best_path = fdir / "best.json"
    if best_path.exists():
        return json.loads(best_path.read_text())
    t0 = time.time()
    seeds = load_seeds(seeds)
    f_specs, strata = dev_pool() if pool is None else pool
    fp = pool_fingerprint(f_specs, strata)
    cost = n * dc.e0_config().K * len(f_specs) * 2
    total = budget_games // cost
    reserve = min(dc.TUNE_FINAL_REEVAL, total)
    phases = dc.TUNE_SEED_PHASES
    per_phase = [(total - reserve) // phases + (1 if k < (total - reserve) % phases else 0) for k in range(phases)]
    dim = _dim(family)
    harnesses = {}

    def harness(phase):
        if phase not in harnesses:
            harnesses[phase] = TrustedHarness(f"tune-{family}", fdir / "ledger.jsonl", budget_games, f_specs,
                                              dc.e0_config(), n, seeds.tune_eval(family, phase),
                                              processes=processes, tags={"family": family, "phase": phase})
        return harnesses[phase]

    def objective(phase):
        def f(X):
            return np.array([objective_S(harness(phase).evaluate(to_candidate(family, x)).results, strata)
                             for x in X])
        return f

    st_path = lambda k: fdir / f"state_phase_{k:02d}.json"  # noqa: E731
    hist_all = []
    for k in range(phases):
        if st_path(k).exists():
            st = json.loads(st_path(k).read_text())
            hist_all += [(np.asarray(h["u"]), h["S"], h["source"], k) for h in st["evaluations"]]
            continue
        if k == 0:
            es = CMAES(dim, seed=seeds.tune_search(family, 0), mean=np.full(dim, 0.5))
            srng = np.random.Generator(np.random.PCG64(seeds.tune_search(family, 1)))
            init = []
        else:
            prev = json.loads(st_path(k - 1).read_text())
            es = CMAES.from_dict(prev["cma"])
            bg = np.random.PCG64()
            bg.state = prev["search_rng"]
            srng = np.random.Generator(bg)
            init = [np.asarray(prev["best_u"])]
        hist = run_search(es, objective(k), per_phase[k], search_rng=srng, initial=init)
        best = max(hist, key=lambda r: r[1]) if hist else None
        _write_json(st_path(k), {"phase": k, "seed": seeds.tune_eval(family, k), "cma": es.to_dict(),
                                 "search_rng": srng.bit_generator.state,
                                 "best_u": None if best is None else best[0].tolist(),
                                 "evaluations": [{"u": x.tolist(), "S": f, "source": s} for x, f, s in hist]})
        hist_all += [(x, f, s, k) for x, f, s in hist]
        if progress:
            print(f"{family} phase {k}: {len(hist)} evals, best S {best[1] if best else float('nan'):.3f}",
                  file=sys.stderr)
    # final: re-score the best point of each phase and the overall top points on one common seed
    order = sorted(range(len(hist_all)), key=lambda i: -hist_all[i][1])
    picks, seen = [], set()
    for k in range(phases):
        ks = [i for i in order if hist_all[i][3] == k]
        if ks:
            picks.append(ks[0])
    for i in order:
        if len(picks) >= reserve:
            break
        if i not in picks:
            picks.append(i)
    finals = []
    fobj = objective(phases)               # phase index ``phases`` = the final common seed
    for i in picks[:reserve]:
        key = tuple(np.round(hist_all[i][0], 12))
        if key in seen:
            continue
        seen.add(key)
        finals.append((hist_all[i][0], float(fobj(np.array([hist_all[i][0]]))[0]), hist_all[i][1]))
    u, s_final, s_phase = max(finals, key=lambda r: r[1])
    st = harness(phases).budget_status()
    res = {"family": family, "entry": to_entry(family, u), "u": [float(x) for x in u], "S_final_seed": s_final,
           "S_phase": s_phase, "final_seed": seeds.tune_eval(family, phases), "eval_n": n,
           "cost_per_eval": cost, "evaluations": len(hist_all) + len(finals),
           "finals": [{"u": [float(x) for x in a], "S_final_seed": b, "S_phase": c} for a, b, c in finals],
           "games_used": st["used_games"], "budget_games": budget_games, "pool_fingerprint": fp,
           "engine_fingerprint": engine_fingerprint(), "config_fingerprint": dc.config_fingerprint(),
           "wall_seconds": round(time.time() - t0, 1),
           "note": "S estimates here are the tuner's own; the selection re-scores at N_SELECT on fresh draws"}
    _write_json(best_path, res)
    return res


def tuned_entry(family: str, root="tuning") -> dict:
    """The registry entry of a finished tuning run (FileNotFoundError if not finished)."""
    return dict(json.loads((Path(root) / family / "best.json").read_text())["entry"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.tuning", description=__doc__.split("\n")[0])
    ap.add_argument("--family", choices=FAMILIES, required=True)
    ap.add_argument("--root", default="tuning")
    ap.add_argument("--processes", type=int, default=dc.TUNE_PROCESSES)
    ap.add_argument("--seeds", default=None, help="production seed file (default: $NEGOTIATION_SEEDS)")
    ap.add_argument("--nice", type=int, default=dc.CONTROL_NICE)
    ap.add_argument("--no-literature", action="store_true", help="F without the literature hook (tests only)")
    a = ap.parse_args(argv)
    try:
        os.nice(a.nice)
    except OSError:
        pass
    res = tune(a.family, root=a.root, pool=dev_pool(include_literature=not a.no_literature), seeds=a.seeds,
               processes=a.processes, progress=True)
    print(json.dumps({k: res[k] for k in ("family", "entry", "S_final_seed", "games_used", "wall_seconds")}, indent=1))
    return 0


if __name__ == "__main__":  # pragma: no cover
    from negotiation import runtime as _runtime
    _runtime.ensure_hashseed()
    sys.exit(main())
