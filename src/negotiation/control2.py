"""Iteration-2 non-AI search arms (research/iteration2_design.md, 4.2 (b) and (c), amendment A3).

(b) **Matched-budget control** (``run``): per seed key, four independent lineages s1..s4 run CMA-ES plus ~20%
uniform random draws (``cmaes.run_search``, as in iteration 1) over the 26-parameter family
(``parametric.py``), maximizing S2 = selection_score(...)["S2"] (``negotiation.score2``) in E2 against the pool
(default ``pools2.load_pool("F2")``) and the attacker set (``attackers.fixed_suite()`` plus the league attackers
listed in a JSON file). It runs pipelined: control generation g starts when league generation g closes, and
it optimizes against the attacker set as of league close g - 1 (league attackers of generations <= g - 1), the
set the league agents saw when they submitted generation g; generation 0 uses the fixed suite only. Per
generation each lineage may spend

    budget[g] = max(max_single[g], ceil(total[g] / 4)) + ceil(close_games[g] / 4)

(amendment A3 plus the protocol review) read from the league's ``iter2/league/schedule.json`` (fields per
generation: ``per_agent``, ``max_single``, ``total``, ``close_games`` = games the league close itself played),
so every control seed spends at least the whole league's games, its close included. A lineage first re-evaluates its
previous submissions under the generation's new CRN seed, then continues its CMA-ES state, for exactly
``budget[g] // cost`` evaluations, ``cost = 2 * n * K * (|pool| + |attackers|)``. It submits its top
``MAX_SUBMIT`` behaviorally distinct points (behavior hash probed in E2).

(c) **Tier-1 pocket-rule search** (``pocket``): CMA-ES over ``negotiation.tactics.pocket`` (3 parameters; any
module with ``DIM``, ``decode`` and a spec builder), same objective, ``POCKET_BUDGET_GAMES`` = 50M games per
seed key in ``POCKET_SEED_PHASES`` CRN phases plus ``POCKET_FINAL_REEVAL`` evaluations of the best points on a
common final seed (the structure of iteration 1's ``tuning.py``).

Ledgers and resumption: every evaluation goes through :class:`S2Harness` (a ``harness.DevHarness``): keyed by
candidate, pool and attacker fingerprints, config, n, seed, objective and engine fingerprint; exact repeats are
free; the cap is the cumulative budget, so a crash never overspends and a re-run is served from the ledger.
A completed generation (``gen_XX/summary.json``) or pocket run (``best.json``) is never re-run. Run from a
frozen checkout: any change to ``src/negotiation/**`` mid-run raises ``EngineChanged``.

Seeds: ``--seeds PATH`` (or ``$NEGOTIATION_SEEDS2``), a JSON object never committed; ``--seed-key k`` picks
the base seed (dotted paths reach nested entries). Sub-seeds: ``seeds.derive(base, tag, ...)``.

The 26-parameter family in E2 (T = 10, q = 0, K = 1, claims off); see ``tests/test_control2.py``
-------------------------------------------------------------------------------------------------------
Every point plays validly and individually rationally in E2 (tested on random points). Clock = t / 9: seller
offers at clocks 0, 2/9, ..., 8/9, buyer at 1/9, ..., 1. **Inert in E2, 6 of 26:** claim_kind, claim_time,
claim_shade, claim_credence (claims off) and adapt_up, adapt_down (K = 1), as in E0. The obstinacy parameters
(obst_window, obst_threshold, obst_hazard) would be inert too (q = 0 makes the Abreu-Gul rate 0), so
``parametric.py`` gives them an E2 reading, active only when q = 0 with ordered values (a yield fraction
against a stubborn opponent at the own last offer / last decision; see its docstring); E0 and S1 play
byte-identically. The effective dimension is 20. **Coarsened time thresholds:** walk_time and tioli_time are
step functions with 5-6 classes per role (boundaries at k/9) instead of 10-11 in E0; tioli_time in (8/9, 1]
means a seller never makes its TIOLI offer (11% of the range, 5% in E0). psi and accept_lookahead stay
continuous (one own-turn step is 2/9 of the clock). final_margin and final_commit act only in the seller role
(as in E0). optimal_posted_price stays exactly optimal under the ordered prior; the C-S constants of
shade_slope / shade_offset are no longer an equilibrium (not degenerate).
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import inspect
import json
import math
import os
import sys
import time
import warnings
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np

from . import harness as hz
from . import parametric as pm
from .cmaes import CMAES, run_search
from .core import StrategySpec
from .e2 import E2, expected_pie
from .engine import play_matches
from .parallel import context, fork_map
from .seeds import derive

__all__ = ["LINEAGES", "EVAL_N", "Family", "parametric_family", "family_from_module", "pocket_family",
           "seed_base", "read_schedule", "lineage_budgets", "load_pool", "check_pool", "pool_rows",
           "attacker_set", "s2_cost", "S2Harness", "run_generation", "run", "final_generation_candidates",
           "pocket_search", "status", "proxy_selection_score", "measure_speed", "estimate_wall", "main"]

# ---------------------------------------------------------------------------
# Constants (recorded in every result as CONFIG)
# ---------------------------------------------------------------------------
LINEAGES = ("s1", "s2", "s3", "s4")
EVAL_N = 200                   # matches per role per opponent per search evaluation (CRN within a generation)
MAX_SUBMIT = 6
SUBMIT_HASH_MAX = 60
PROCESSES = 2
NICE = 10
POCKET_BUDGET_GAMES = 50_000_000
POCKET_EVAL_N = 200
POCKET_SEED_PHASES = 4
POCKET_FINAL_REEVAL = 10
DEFAULT_ROOT = "iter2/control"
DEFAULT_SCHEDULE_FILE = "iter2/league/schedule.json"
DEFAULT_LEAGUE_ATTACKERS = "iter2/league/attackers.json"
SEEDS_ENV = "NEGOTIATION_SEEDS2"
TAG_EVAL, TAG_CMA, TAG_SEARCH, TAG_POCKET_EVAL, TAG_POCKET_SEARCH = 1, 2, 3, 11, 12
CONFIG = {k: v for k, v in dict(globals()).items() if k.isupper() and isinstance(v, (int, str, tuple))}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=1, allow_nan=False))
    os.replace(tmp, path)


def _sha_rows(rows) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _code_sha() -> str:
    h = hashlib.sha256()
    for f in ("control2.py", "cmaes.py", "harness.py", "parametric.py", "theory_delegates.py"):
        h.update((Path(__file__).parent / f).read_bytes())
    return h.hexdigest()


def _rng(seed=None, state=None) -> np.random.Generator:
    bg = np.random.PCG64(seed)
    if state is not None:
        bg.state = state
    return np.random.Generator(bg)


# ---------------------------------------------------------------------------
# Seeds and the league's budget schedule
# ---------------------------------------------------------------------------
def seed_base(seeds, key: str) -> int:
    """Base seed of ``key`` (dotted path) in a seed-file path, a dict, or ``$NEGOTIATION_SEEDS2``."""
    if seeds is None or isinstance(seeds, (str, Path)):
        path = seeds or os.environ.get(SEEDS_ENV)
        if not path:
            raise RuntimeError(f"seeds are not committed: pass --seeds PATH or set ${SEEDS_ENV}")
        seeds = json.loads(Path(path).read_text())
    node = seeds
    for part in str(key).split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            raise KeyError(f"seed key {key!r} is not in the seed file")
    if isinstance(node, bool) or not isinstance(node, int) or node < 0:
        raise ValueError(f"seed {key!r} must be a non-negative integer")
    return int(node)


def _gen_fields(row) -> dict:
    per = row.get("per_agent") or row.get("per_agent_games") or {}
    mx = row.get("max_single")
    if mx is None:
        mx = max(per.values()) if per else 0
    tot = row.get("total")
    if tot is None:
        tot = sum(per.values()) if per else mx
    return {"max_single": int(mx), "total": int(tot), "close_games": int(row.get("close_games") or 0)}


def read_schedule(source) -> list:
    """Per-generation ``{"max_single", "total"}`` from the league's schedule (path or loaded JSON).

    Accepted: ``{"generations": [row, ...]}``, a list of rows, ``{"<g>": row}``, or ``{"schedule": [ints]}``
    / a list of ints (then max_single = total / 4 = the int). A row has ``per_agent`` ({agent: games}),
    ``max_single``, ``total`` and ``close_games`` (default 0); missing totals are computed from ``per_agent``."""
    d = json.loads(Path(source).read_text()) if isinstance(source, (str, Path)) else source
    if isinstance(d, dict) and "schedule" in d:
        d = d["schedule"]
    if isinstance(d, dict) and "generations" in d:
        d = d["generations"]
    if isinstance(d, dict):
        d = [d[k] for k in sorted(d, key=int)]
    out = []
    for g, row in enumerate(d):
        if isinstance(row, dict):
            if int(row.get("generation", g)) != g:
                raise ValueError(f"schedule row {g} is labeled generation {row['generation']}")
            out.append(_gen_fields(row))
        else:
            out.append({"max_single": int(row), "total": 4 * int(row), "close_games": 0})
    return out


def lineage_budgets(schedule) -> list:
    """Games per lineage per generation: max(max_single, ceil(total / 4)) + ceil(close_games / 4)."""
    L = len(LINEAGES)
    return [max(int(r["max_single"]), -(-int(r["total"]) // L)) + -(-int(r.get("close_games", 0)) // L)
            for r in schedule]


def _check_budgets(kdir: Path, budgets) -> list:
    """Store the budgets on first use; later calls must agree on every stored generation."""
    p = kdir / "budgets.json"
    stored = json.loads(p.read_text())["budgets"] if p.exists() else []
    if budgets is None:
        if not stored:
            raise ValueError("no budget schedule: pass --schedule-file")
        return stored
    budgets = [int(x) for x in budgets]
    k = min(len(stored), len(budgets))
    if stored[:k] != budgets[:k]:
        raise ValueError(f"budget schedule differs from the stored one in {p}")
    if len(budgets) > len(stored):
        _write_json(p, {"budgets": budgets, "rule": "max(max_single, ceil(total/4)) + ceil(close_games/4)", "written_utc": _now()})
        return budgets
    return stored


# ---------------------------------------------------------------------------
# Search families
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Family:
    name: str
    dim: int
    decode: Callable          # u in [0, 1]^dim -> params
    make_spec: Callable       # (params, name) -> StrategySpec
    as_dict: Callable         # params -> JSON dict
    source_files: tuple

    def source_sha256(self) -> str:
        h = hashlib.sha256()
        for f in self.source_files:
            h.update(Path(f).read_bytes())
        return h.hexdigest()

    def spec(self, u, name: str = "candidate") -> StrategySpec:
        return self.make_spec(self.decode(np.asarray(u, float)), name)


def parametric_family() -> Family:
    from . import theory_delegates as td
    return Family("parametric", pm.DIM, pm.decode, lambda p, name: pm.parametric_spec(p, name=name),
                  lambda p: p.as_dict(), (pm.__file__, td.__file__))


def _params_dict(p) -> dict:
    if hasattr(p, "as_dict"):
        return dict(p.as_dict())
    if dataclasses.is_dataclass(p):
        return dataclasses.asdict(p)
    return dict(p)


def family_from_module(mod, name: str = "pocket", dim: int | None = None) -> Family:
    """A Family from a module exposing ``DIM`` (or ``PARAM_NAMES``), ``decode`` and a spec builder
    (``pocket_spec``, ``spec``, ``make_spec`` or ``build_spec``)."""
    d = getattr(mod, "DIM", None) or len(getattr(mod, "PARAM_NAMES", ())) or None
    builder = next((getattr(mod, b) for b in ("pocket_spec", "spec", "make_spec", "build_spec")
                    if callable(getattr(mod, b, None))), None)
    if d is None or not callable(getattr(mod, "decode", None)) or builder is None:
        raise ImportError(f"{getattr(mod, '__name__', mod)} lacks DIM, decode or a spec builder")
    if dim is not None and int(d) != dim:
        raise ValueError(f"{name} family has dimension {d}, expected {dim}")
    try:
        named = "name" in inspect.signature(builder).parameters
    except (TypeError, ValueError):
        named = False

    def make_spec(p, nm):
        s = builder(p, name=nm) if named else builder(p)
        return s if s.name == nm else StrategySpec(nm, s.factory, s.family, s.meta)

    src = Path(mod.__file__).resolve()
    files = tuple(sorted(str(f) for f in src.parent.glob("*.py"))) if src.parent.name == "tactics" else (str(src),)
    return Family(name, int(d), mod.decode, make_spec, _params_dict, files)


def pocket_family() -> Family:
    from .tactics import pocket
    return family_from_module(pocket, "pocket", dim=3)


# ---------------------------------------------------------------------------
# Pool and attackers
# ---------------------------------------------------------------------------
def load_pool(pool_id: str = "F2") -> list:
    from . import pools2
    return check_pool(pools2.load_pool(pool_id))


def check_pool(pool) -> list:
    out = []
    for item in pool:          # (stratum, cluster, spec) or pools2.load_pool's (stratum, cluster, name, spec)
        st, cl, spec = (item[0], item[1], item[-1]) if len(item) in (3, 4) else (None, None, None)
        if not isinstance(spec, StrategySpec):
            raise TypeError("pool items must be (stratum, cluster, StrategySpec)")
        out.append((str(st), str(cl), spec))
    names = [s.name for _, _, s in out]
    if not out or len(set(names)) != len(names):
        raise ValueError("the pool needs at least one member, with unique names")
    return out


def pool_rows(pool) -> list:
    return sorted([st, cl, s.name, hz.spec_fingerprint(s)] for st, cl, s in pool)


def _as_spec(x) -> StrategySpec:
    if isinstance(x, StrategySpec):
        return x
    if isinstance(x, (tuple, list)) and x and isinstance(x[-1], StrategySpec):
        return x[-1]
    raise TypeError(f"not an attacker spec: {x!r}")


def fixed_attackers(config=E2) -> list:
    from . import attackers as am
    try:
        takes = "config" in inspect.signature(am.fixed_suite).parameters
    except (TypeError, ValueError):
        takes = False
    return [_as_spec(x) for x in (am.fixed_suite(config=config) if takes else am.fixed_suite())]


_ALIASES = {"name": ("name", "id", "entry_id"), "path": ("path", "file", "source"),
            "class": ("class", "class_name"), "params": ("params",), "sha256": ("sha256", "source_sha256"),
            "generation": ("generation", "gen", "submitted_generation")}


def league_attackers(path, generation=None) -> tuple:
    """League attacker entries (``[...]`` or ``{"attackers": [...]}``; fields name, path, class, params,
    sha256, generation) submitted in generations <= ``generation``, loaded as frozen single files."""
    from . import firewall
    if path is None or not Path(path).exists():
        return [], []
    raw = json.loads(Path(path).read_text())
    items = raw.get("attackers", []) if isinstance(raw, dict) else raw
    base = Path(path).resolve().parent
    specs, info = [], []
    for it in items:
        e = {k: next((it[a] for a in al if a in it), None) for k, al in _ALIASES.items()}
        if not e["name"] or not e["path"]:
            raise ValueError(f"{path}: attacker entry without name or path: {it}")
        if generation is not None and e["generation"] is not None and int(e["generation"]) > int(generation):
            continue
        p = Path(e["path"])
        if not p.is_absolute():
            p = base / p if (base / p).is_file() else Path.cwd() / p
        spec = firewall.load_strategy(p, e["class"], e["params"] or {}, name=e["name"])
        if e["sha256"] and spec.meta["source_sha256"] != e["sha256"]:
            raise ValueError(f"league attacker {e['name']} changed since submission (sha256 mismatch)")
        specs.append(spec)
        info.append({"name": e["name"], "generation": e["generation"], "sha256": spec.meta["source_sha256"],
                     "fingerprint": hz.spec_fingerprint(spec)})
    return specs, info


def attacker_set(config=E2, league_file=DEFAULT_LEAGUE_ATTACKERS, generation=None, fixed=None) -> tuple:
    """(specs, info): the fixed suite plus the league attackers of generations <= ``generation``."""
    fixed = fixed_attackers(config) if fixed is None else [_as_spec(x) for x in fixed]
    league, linfo = league_attackers(league_file, generation)
    specs = fixed + league
    names = [s.name for s in specs]
    if len(set(names)) != len(names):
        raise ValueError(f"duplicate attacker names: {sorted({n for n in names if names.count(n) > 1})}")
    frows = sorted([s.name, hz.spec_fingerprint(s)] for s in fixed)
    return specs, {"fixed": frows, "fixed_sha256": _sha_rows(frows), "league": linfo,
                   "rows": sorted(r for r in frows) + sorted([r["name"], r["fingerprint"]] for r in linfo),
                   "league_file": None if league_file is None else str(league_file)}


# ---------------------------------------------------------------------------
# Ledgered S2 evaluations
# ---------------------------------------------------------------------------
def s2_cost(n_pool: int, n_attackers: int, n: int, K: int = 1) -> int:
    """Games of one S2 evaluation: n matches per role against every pool member and every attacker."""
    return 2 * int(n) * int(K) * (int(n_pool) + int(n_attackers))


def default_score_fn():
    from .score2 import selection_score
    return selection_score


def _objective_ref(fn) -> dict:
    mod = sys.modules.get(getattr(fn, "__module__", ""))
    path = getattr(mod, "__file__", None)
    return {"ref": f"{fn.__module__}:{fn.__qualname__}",
            "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None}


def _scalar(v):
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v) if math.isfinite(v) else None
    if v is None or isinstance(v, str):
        return v
    return _scalar


def _compact(out: dict) -> dict:
    """Top-level scalars and small dicts of scalars of a score output (keeps ledgers small)."""
    keep = {}
    for k, v in out.items():
        if k in ("S2", "U", "S_adv", "per_opponent"):
            continue
        s = _scalar(v)
        if s is not _scalar:
            keep[str(k)] = s
        elif isinstance(v, dict) and len(v) <= 64:
            sub = {str(a): _scalar(b) for a, b in v.items()}
            sub = {a: b for a, b in sub.items() if b is not _scalar}
            if sub:
                keep[str(k)] = sub
    return keep


def _violations(out: dict) -> dict:
    v = {}
    per = out.get("per_opponent")
    if isinstance(per, dict):
        for name, p in per.items():
            if isinstance(p, dict) and all(isinstance(p.get(r), dict) for r in ("as_seller", "as_buyer")):
                c = {r: {"invalid": int(p[r].get("invalid") or 0), "ir_violations": int(p[r].get("ir_violations") or 0)}
                     for r in ("as_seller", "as_buyer")}
                if any(x for r in c.values() for x in r.values()):
                    v[str(name)] = c
    inv, ir = int(out.get("invalid") or 0), int(out.get("ir_violations") or 0)
    if (inv or ir) and not v:
        v["<all>"] = {"as_seller": {"invalid": inv, "ir_violations": ir},
                      "as_buyer": {"invalid": 0, "ir_violations": 0}}
    return v


def _s2_results(out, expect_games: int) -> dict:
    if not isinstance(out, dict) or not all(k in out for k in ("S2", "U", "S_adv")):
        raise TypeError("selection_score must return a dict with S2, U and S_adv")
    games = out.get("games", out.get("games_played"))
    if games is not None and int(games) != int(expect_games):
        raise RuntimeError(f"budget accounting: the score played {games} games, the ledger charges {expect_games}")
    vals = {k: float(out[k]) for k in ("S2", "U", "S_adv")}
    if not all(math.isfinite(x) for x in vals.values()):
        raise ValueError(f"non-finite score: {vals}")
    return {"per_opponent": _violations(out), **vals, "detail": _compact(out)}


class S2Harness(hz.DevHarness):
    """Budgeted, ledgered S2 evaluations of points of a search family (exact repeats free)."""

    def __init__(self, worker_id, ledger_path, budget_games, pool, attackers, config, n, seed, *, family: Family,
                 score_fn=None, tags=None, pool_info=None, attacker_rows=None, **kw):
        pool = check_pool(pool)
        super().__init__(worker_id, ledger_path, budget_games, [s for _, _, s in pool], config, n, seed, **kw)
        self.pool_s2, self.attackers, self.family = pool, list(attackers), family
        self.score_fn = score_fn or default_score_fn()
        self.tags = dict(tags) if tags else None
        self.pool_rows = pool_info if pool_info is not None else pool_rows(pool)
        self.attacker_rows = attacker_rows if attacker_rows is not None else \
            sorted([s.name, hz.spec_fingerprint(s)] for s in self.attackers)
        self.objective = _objective_ref(self.score_fn)
        self.cost = s2_cost(len(pool), len(self.attackers), n, config.K)
        self._family_sha = family.source_sha256()

    def evaluate_s2(self, u, seed=None) -> hz.EvalResult:
        u = np.clip(np.asarray(u, float), 0.0, 1.0)
        params = self.family.decode(u)
        spec = self.family.make_spec(params, "candidate")
        cand = {"family": self.family.name, "params": self.family.as_dict(params), "source_sha256": self._family_sha}
        seed = self.seed if seed is None else int(seed)
        cfg, n, pool, att = self.config, self.n, self.pool_s2, self.attackers
        ident = {"kind": "S2", "candidate": cand, "pool": self.pool_rows, "attackers": self.attacker_rows,
                 "config": dataclasses.asdict(cfg), "n": n, "seed": seed, "objective": self.objective}
        record = {"kind": "S2", "candidate": {**cand, "unit_vector": [float(x) for x in u]},
                  "pool_sha256": _sha_rows(self.pool_rows), "n_pool": len(pool),
                  "attackers_sha256": _sha_rows(self.attacker_rows), "n_attackers": len(att),
                  "config": hz._config_record(cfg), "n": n, "seed": seed, "objective": self.objective}
        cost = self.cost
        return self._ledgered(ident, record, cost,
                              lambda: _s2_results(self.score_fn(spec, pool, att, cfg, n, seed), cost))

    def _write(self, entry: dict) -> None:
        if self.tags:
            entry["tags"] = dict(self.tags)
        super()._write(entry)


def behavior_hash(spec, config=E2) -> str:
    """Behavioral identity in E2 (own action logs against the probe battery)."""
    from .pools import behavior_hash as bh
    return bh(spec, configs=[config])


# ---------------------------------------------------------------------------
# (b) Matched-budget control
# ---------------------------------------------------------------------------
def _kdir(root, key) -> Path:
    return Path(root) / "matched" / str(key)


def _gdir(root, key, g) -> Path:
    return _kdir(root, key) / f"gen_{int(g):02d}"


def _lineage_task(li):
    c = context()
    return _run_lineage(c, li)


def _run_lineage(c: dict, li: int) -> dict:
    key, g, root, fam, base = c["key"], c["g"], c["root"], c["family"], c["base"]
    lid = LINEAGES[li]
    out = _gdir(root, key, g) / f"{lid}.json"
    if out.exists():
        return json.loads(out.read_text())
    t0 = time.time()
    ldir = _kdir(root, key) / lid
    if g == 0:
        es, srng, prev = CMAES(fam.dim, seed=derive(base, TAG_CMA, li)), _rng(derive(base, TAG_SEARCH, li)), []
    else:
        prev_rec = json.loads((_gdir(root, key, g - 1) / f"{lid}.json").read_text())
        if prev_rec["eval_seed"] != derive(base, TAG_EVAL, g - 1):
            raise RuntimeError(f"the seed file differs from the one used for generation {g - 1} of {key}")
        st = json.loads((ldir / f"state_gen_{g - 1:02d}.json").read_text())
        es, srng = CMAES.from_dict(st["cma"]), _rng(state=st["search_rng"])
        prev = [np.asarray(s["theta"], float) for s in st["submissions"]]
    seed = derive(base, TAG_EVAL, g)
    budgets = c["budgets"]
    h = S2Harness(f"control2-{key}-{lid}", ldir / "ledger.jsonl", int(sum(budgets[: g + 1])), c["pool"],
                  c["attackers"], c["config"], c["n"], seed, family=fam, score_fn=c["score_fn"],
                  tags={"arm": "control2", "seed_key": key, "lineage": lid, "generation": g},
                  pool_info=c["pool_info"], attacker_rows=c["attacker_rows"])
    n_evals = int(budgets[g]) // h.cost
    used0 = h.budget_status()["used_games"]
    ev = []

    def objective(X):
        vals = []
        for x in X:
            r = h.evaluate_s2(x)
            ev.append((r.results["U"], r.results["S_adv"], bool(r.cached)))
            vals.append(r.results["S2"])
        return np.array(vals)

    hist = run_search(es, objective, n_evals, search_rng=srng, initial=prev) if n_evals > 0 else []
    used1 = h.budget_status()["used_games"]
    order = sorted(range(len(hist)), key=lambda i: -hist[i][1])
    subs, seen = [], set()
    for i in order[:SUBMIT_HASH_MAX]:
        x, f, src = hist[i]
        bh = behavior_hash(fam.spec(x, "probe"), c["config"])
        if bh in seen:
            continue
        seen.add(bh)
        subs.append({"name": f"c2_{key}_{lid}_g{g:02d}_{len(subs) + 1}", "theta": [float(v) for v in x],
                     "params": fam.as_dict(fam.decode(x)), "S2_eval": f, "U_eval": ev[i][0], "S_adv_eval": ev[i][1],
                     "source": src, "behavior_hash": bh})
        if len(subs) == MAX_SUBMIT:
            break
    if not hist and g:                 # no budget this generation: carry the previous submissions
        subs = json.loads((ldir / f"state_gen_{g - 1:02d}.json").read_text())["submissions"]
    rec = {"seed_key": key, "lineage": lid, "generation": g, "eval_seed": seed, "eval_n": c["n"],
           "family": fam.name, "n_pool": len(c["pool"]), "n_attackers": len(c["attackers"]), "cost_per_eval": h.cost,
           "budget_games": int(budgets[g]), "n_evals": n_evals, "games_charged": int(used1 - used0),
           "cached_evals": sum(e[2] for e in ev),
           "evaluations": [{"theta": [float(v) for v in x], "S2": f, "U": e[0], "S_adv": e[1], "source": s}
                           for (x, f, s), e in zip(hist, ev)],
           "submissions": subs, "best": subs[0] if subs else None,
           "cma": {"sigma": es.sigma, "iteration": es.iteration, "restarts": es.restarts, "mean": es.mean.tolist()},
           "pool_sha256": _sha_rows(c["pool_info"]), "attackers_sha256": _sha_rows(c["attacker_rows"]),
           "engine_fingerprint": h.engine_fingerprint, "objective": h.objective, "config": CONFIG,
           "code_sha256": _code_sha(), "finished_utc": _now(), "wall_seconds": round(time.time() - t0, 2)}
    _write_json(ldir / f"state_gen_{g:02d}.json",
                {"cma": es.to_dict(), "search_rng": srng.bit_generator.state, "submissions": subs})
    _write_json(out, rec)
    return rec


def run_generation(key: str, g: int, schedule=None, *, root=DEFAULT_ROOT, pool=None, fixed=None,
                   league_file=DEFAULT_LEAGUE_ATTACKERS, seeds=None, family=None, score_fn=None, config=E2,
                   n: int = EVAL_N, processes: int = PROCESSES) -> dict:
    """Run control generation g of seed key ``key`` (skipped if complete). ``schedule``: the league's
    schedule rows (see :func:`read_schedule`); the lineage budgets follow amendment A3."""
    done = _gdir(root, key, g) / "summary.json"
    if done.exists():
        return json.loads(done.read_text())
    base = seed_base(seeds, key)
    budgets = _check_budgets(_kdir(root, key), None if schedule is None else lineage_budgets(schedule))
    if g >= len(budgets):
        raise ValueError(f"generation {g} is beyond the schedule ({len(budgets)} generations)")
    if g > 0 and not (_gdir(root, key, g - 1) / "summary.json").exists():
        raise RuntimeError(f"generation {g - 1} of {key} is not complete")
    pool = load_pool() if pool is None else check_pool(pool)
    pinfo = pool_rows(pool)
    # attackers as of league close g - 1 (what the league agents saw); generation 0: the fixed suite only
    attackers, ainfo = attacker_set(config, league_file if g > 0 else None, g - 1, fixed)
    if g > 0:
        prev = json.loads((_gdir(root, key, g - 1) / "summary.json").read_text())
        if prev["pool_sha256"] != _sha_rows(pinfo):
            raise RuntimeError("the pool changed between generations")
        if prev["attackers"]["fixed_sha256"] != ainfo["fixed_sha256"]:
            raise RuntimeError("the fixed attacker suite changed between generations")
        now = {r["name"]: r["fingerprint"] for r in ainfo["league"]}
        lost = [r["name"] for r in prev["attackers"]["league"] if now.get(r["name"]) != r["fingerprint"]]
        if lost:
            raise RuntimeError(f"league attackers removed or changed since control generation {g - 1}: {lost}")
    t0 = time.time()
    ctx = dict(key=str(key), g=int(g), root=str(root), family=family or parametric_family(), base=base,
               budgets=budgets, pool=pool, pool_info=pinfo, attackers=attackers, attacker_rows=ainfo["rows"],
               config=config, n=int(n), score_fn=score_fn or default_score_fn())
    recs = fork_map(_lineage_task, range(len(LINEAGES)), ctx, min(processes, len(LINEAGES)), chunksize=1)
    subs = [s | {"lineage": r["lineage"]} for r in recs for s in r["submissions"]]
    allf = [e["S2"] for r in recs for e in r["evaluations"]]
    summ = {"seed_key": key, "generation": g, "budget_games": int(budgets[g]),
            "lineages": {r["lineage"]: {"best_S2_eval": r["best"]["S2_eval"] if r["best"] else None,
                                        "games_charged": r["games_charged"], "n_evals": r["n_evals"],
                                        "cached_evals": r["cached_evals"], "sigma": r["cma"]["sigma"]}
                         for r in recs},
            "leader": max(subs, key=lambda s: s["S2_eval"]) if subs else None,
            "median_S2_eval": float(np.median(allf)) if allf else None,
            "games_charged": int(sum(r["games_charged"] for r in recs)), "cost_per_eval": recs[0]["cost_per_eval"],
            "pool_sha256": _sha_rows(pinfo), "n_pool": len(pool),
            "attackers": {k: ainfo[k] for k in ("fixed", "fixed_sha256", "league", "league_file")},
            "finished_utc": _now(), "wall_seconds": round(time.time() - t0, 2)}
    _write_json(done, summ)
    return summ


def run(keys, g: int, schedule=None, **kw) -> list:
    """Complete generations 0..g of every seed key (completed ones are skipped)."""
    return [run_generation(k, gg, schedule, **kw) for k in keys for gg in range(int(g) + 1)]


def final_generation_candidates(key: str, final_gen: int, root=DEFAULT_ROOT) -> list:
    """The final generation's submissions of the four lineages (registry entries for selection)."""
    out = []
    for lid in LINEAGES:
        rec = json.loads((_gdir(root, key, final_gen) / f"{lid}.json").read_text())
        for rank, s in enumerate(rec["submissions"], start=1):
            out.append({"author": f"control2-{key}-{lid}", "name": s["name"], "kind": "parametric",
                        "theta": s["theta"], "params": s["params"], "candidate": True, "lineage": lid,
                        "lineage_rank": rank, "S2_eval": s["S2_eval"], "eval_n": rec["eval_n"]})
    return out


def status(key: str, root=DEFAULT_ROOT) -> dict:
    kd = _kdir(root, key)
    b = json.loads((kd / "budgets.json").read_text())["budgets"] if (kd / "budgets.json").exists() else None
    done = sorted(int(p.parent.name[4:]) for p in kd.glob("gen_*/summary.json"))
    used = {lid: int(sum(e.get("games_charged", 0) for e in hz.read_ledger(kd / lid / "ledger.jsonl")[0]))
            for lid in LINEAGES if (kd / lid / "ledger.jsonl").exists()}
    pk = Path(root) / "pocket" / str(key)
    return {"seed_key": key, "budgets": b, "completed_generations": done, "games_used": used,
            "pocket_done": (pk / "best.json").exists()}


# ---------------------------------------------------------------------------
# (c) Pocket-rule search
# ---------------------------------------------------------------------------
def pocket_search(key: str, *, root=DEFAULT_ROOT, pool=None, fixed=None, league_file=DEFAULT_LEAGUE_ATTACKERS,
                  league_gen=None, seeds=None, family=None, score_fn=None, config=E2,
                  budget_games: int = POCKET_BUDGET_GAMES, n: int = POCKET_EVAL_N, phases: int = POCKET_SEED_PHASES,
                  reserve: int = POCKET_FINAL_REEVAL, progress: bool = False) -> dict:
    """CMA-ES over the pocket family on S2 (resumable; returns the stored result if complete)."""
    pdir = Path(root) / "pocket" / str(key)
    best_path = pdir / "best.json"
    if best_path.exists():
        return json.loads(best_path.read_text())
    t0 = time.time()
    base = seed_base(seeds, key)
    fam = family or pocket_family()
    pool = load_pool() if pool is None else check_pool(pool)
    pinfo = pool_rows(pool)
    attackers, ainfo = attacker_set(config, league_file, league_gen, fixed)
    score_fn = score_fn or default_score_fn()
    hs = {}

    def harness(k):
        if k not in hs:
            hs[k] = S2Harness(f"pocket-{key}", pdir / "ledger.jsonl", budget_games, pool, attackers, config, n,
                              derive(base, TAG_POCKET_EVAL, k), family=fam, score_fn=score_fn,
                              tags={"arm": "pocket", "seed_key": key, "phase": k}, pool_info=pinfo,
                              attacker_rows=ainfo["rows"])
        return hs[k]

    def objective(k, log=None):
        def f(X):
            out = []
            for x in X:
                r = harness(k).evaluate_s2(x).results
                if log is not None:
                    log.append((r["U"], r["S_adv"]))
                out.append(r["S2"])
            return np.array(out)
        return f

    cost = harness(0).cost
    total = budget_games // cost
    reserve = min(reserve, total)
    per = [(total - reserve) // phases + (1 if k < (total - reserve) % phases else 0) for k in range(phases)]
    sig = {"pool_sha256": _sha_rows(pinfo), "attackers_sha256": _sha_rows(ainfo["rows"])}
    st_path = lambda k: pdir / f"state_phase_{k:02d}.json"  # noqa: E731
    hist = []
    for k in range(phases):
        if st_path(k).exists():
            st = json.loads(st_path(k).read_text())
            if {a: st[a] for a in sig} != sig:
                raise RuntimeError("the pool or attacker set changed since this pocket run started")
            hist += [(np.asarray(e["u"]), e["S2"], e["U"], e["S_adv"], e["source"], k) for e in st["evaluations"]]
            continue
        if k == 0:
            es = CMAES(fam.dim, seed=derive(base, TAG_POCKET_SEARCH, 0), mean=np.full(fam.dim, 0.5))
            srng, init = _rng(derive(base, TAG_POCKET_SEARCH, 1)), []
        else:
            prev = json.loads(st_path(k - 1).read_text())
            es, srng, init = CMAES.from_dict(prev["cma"]), _rng(state=prev["search_rng"]), [np.asarray(prev["best_u"])]
        log = []
        h = run_search(es, objective(k, log), per[k], search_rng=srng, initial=init)
        rows = [(x, f, lg[0], lg[1], s, k) for (x, f, s), lg in zip(h, log)]
        best = max(rows, key=lambda r: r[1]) if rows else None
        _write_json(st_path(k), {**sig, "phase": k, "seed": derive(base, TAG_POCKET_EVAL, k), "cma": es.to_dict(),
                                 "search_rng": srng.bit_generator.state,
                                 "best_u": None if best is None else best[0].tolist(),
                                 "evaluations": [{"u": r[0].tolist(), "S2": r[1], "U": r[2], "S_adv": r[3],
                                                  "source": r[4]} for r in rows]})
        hist += rows
        if progress:
            print(f"pocket {key} phase {k}: {len(rows)} evals, best S2 {best[1] if best else float('nan'):.2f}",
                  file=sys.stderr)
    order = sorted(range(len(hist)), key=lambda i: -hist[i][1])
    picks = [next(i for i in order if hist[i][5] == k) for k in range(phases) if any(r[5] == k for r in hist)]
    picks += [i for i in order if i not in picks][: max(0, reserve - len(picks))]
    finals, seen = [], set()
    for i in picks[:reserve]:
        u = hist[i][0]
        if tuple(np.round(u, 12)) in seen:
            continue
        seen.add(tuple(np.round(u, 12)))
        r = harness(phases).evaluate_s2(u).results
        finals.append({"u": [float(x) for x in u], "S2_final_seed": r["S2"], "U_final_seed": r["U"],
                       "S_adv_final_seed": r["S_adv"], "S2_phase": hist[i][1]})
    best = max(finals, key=lambda r: r["S2_final_seed"])
    params = fam.as_dict(fam.decode(np.asarray(best["u"])))
    res = {"seed_key": key, "family": fam.name,
           "entry": {"author": "pocket", "name": f"pocket_{key}", "kind": fam.name, "params": params,
                     "u": best["u"], "candidate": False, "tier": 1},
           **best, "final_seed": derive(base, TAG_POCKET_EVAL, phases), "eval_n": n, "cost_per_eval": cost,
           "evaluations": len(hist) + len(finals), "finals": finals,
           "games_used": harness(phases).budget_status()["used_games"], "budget_games": budget_games, **sig,
           "attackers": {k: ainfo[k] for k in ("fixed", "league", "league_file")}, "league_gen": league_gen,
           "engine_fingerprint": harness(phases).engine_fingerprint, "objective": harness(phases).objective,
           "config": CONFIG, "code_sha256": _code_sha(), "wall_seconds": round(time.time() - t0, 1),
           "note": "S2 estimates are the search's own; selection re-scores at n = 20,000 on fresh draws"}
    _write_json(best_path, res)
    return res


def _pocket_task(i):
    c = context()
    return pocket_search(c["keys"][i], **c["kw"])


# ---------------------------------------------------------------------------
# Proxy score (speed measurement and tests ONLY; production uses negotiation.score2)
# ---------------------------------------------------------------------------
def proxy_selection_score(spec, pool, attackers, config, n, seed) -> dict:
    """A stand-in with score2's API: U = equal-weight strata of cluster means of d's role-averaged share;
    S_adv = d's share against the attacker earning the most for itself (ties within 2 SE: lower d share);
    S2 = (U + S_adv) / 2. NOT the canonical S2."""
    pie, games = expected_pie(config), 0

    def play(o):
        nonlocal games
        rs, rb = play_matches(spec, o, config, n, seed), play_matches(o, spec, config, n, seed)
        games += 2 * n * config.K
        own = 0.5 * (rs.seller_payoff.mean(axis=1) + rb.buyer_payoff.mean(axis=1))
        opp = 0.5 * (rs.buyer_payoff.mean(axis=1) + rb.seller_payoff.mean(axis=1))
        return 100 * own.mean() / pie, 100 * opp.mean() / pie, 100 * opp.std(ddof=1) / pie / math.sqrt(n)

    by = {}
    for st, cl, s in pool:
        by.setdefault(st, {}).setdefault(cl, []).append(play(s)[0])
    u = float(np.mean([np.mean([np.mean(v) for v in cls.values()]) for cls in by.values()]))
    adv = [(play(a), a.name) for a in attackers]
    top = max(r[0][1] for r in adv)
    near = [r for r in adv if r[0][1] >= top - 2 * r[0][2]]
    (own, _, _), name = min(near, key=lambda r: r[0][0])
    return {"S2": 0.5 * u + 0.5 * own, "U": u, "S_adv": float(own), "attacker": name, "games": games}


# ---------------------------------------------------------------------------
# Speed
# ---------------------------------------------------------------------------
def _speed_task(_):
    c = context()
    rng = np.random.default_rng(0)
    cands = [pm.parametric_spec(pm.decode(rng.random(pm.DIM)), name=f"r{i}") for i in range(c["n_cands"])]
    out = {}
    for n in c["ns"]:
        games, t0 = 0, time.perf_counter()
        for cs in cands:
            for o in c["opps"]:
                play_matches(cs, o, c["config"], n, 12345)
                play_matches(o, cs, c["config"], n, 12345)
                games += 2 * n
        out[n] = games / (time.perf_counter() - t0)
    return out


def measure_speed(opponents, ns=(200, 500), n_cands: int = 2, config=E2, processes: int = 1) -> dict:
    """Games/s per process of random parametric members against ``opponents`` (both roles), with
    ``processes`` copies running concurrently."""
    ctx = dict(opps=list(opponents), ns=list(ns), n_cands=n_cands, config=config)
    per = fork_map(_speed_task, range(processes), ctx, processes)
    return {int(n): {"per_process": [p[n] for p in per], "mean_per_process": float(np.mean([p[n] for p in per]))}
            for n in ns}


def estimate_wall(rate_per_process: float, games_per_lineage_gen: float = 15e6, seeds: int = 5, gens: int = 8,
                  processes: int = 2, pocket_games: float = 50e6, pocket_seeds: int = 3) -> dict:
    """Wall-clock hours on ``processes`` processes (one lineage per process at a time)."""
    lg = games_per_lineage_gen / rate_per_process
    gen = seeds * len(LINEAGES) * lg / processes
    return {"lineage_generation_h": lg / 3600, "control_generation_all_seeds_h": gen / 3600,
            "control_arm_h": gens * gen / 3600,
            "pocket_all_seeds_h": math.ceil(pocket_seeds / processes) * pocket_games / rate_per_process / 3600}


def _proxy_opponents() -> list:
    from .baselines import baseline_specs
    from .pools import human_pool
    from .theory_delegates import theory_specs
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from .literature import literature_dev_specs
    return list(baseline_specs()) + list(theory_specs()) + list(literature_dev_specs()) + human_pool()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.control2", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--seed-key", action="append", required=True, help="seed-file key (repeatable)")
    common.add_argument("--seeds", default=None, help=f"seed file (default ${SEEDS_ENV})")
    common.add_argument("--root", default=DEFAULT_ROOT)
    common.add_argument("--pool", default="F2")
    common.add_argument("--league-attackers", default=DEFAULT_LEAGUE_ATTACKERS)
    common.add_argument("--processes", type=int, default=PROCESSES)
    common.add_argument("--nice", type=int, default=NICE)
    r = sub.add_parser("run", parents=[common], help="complete control generations 0..g")
    r.add_argument("--gen", type=int, required=True)
    r.add_argument("--schedule-file", default=DEFAULT_SCHEDULE_FILE)
    p = sub.add_parser("pocket", parents=[common], help="tier-1 pocket-rule search")
    p.add_argument("--budget", type=int, default=POCKET_BUDGET_GAMES)
    p.add_argument("--league-gen", type=int, default=None, help="league attackers of generations <= this")
    s = sub.add_parser("status")
    s.add_argument("--seed-key", action="append", required=True)
    s.add_argument("--root", default=DEFAULT_ROOT)
    sp = sub.add_parser("speed", help="measure games/s against F2 (or an F2-like proxy) and estimate wall clock")
    sp.add_argument("--n", type=int, action="append")
    sp.add_argument("--processes", type=int, default=PROCESSES)
    sp.add_argument("--proxy", action="store_true", help="iteration-1 F members instead of pools2 F2")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        print(json.dumps([status(k, a.root) for k in a.seed_key], indent=1))
        return 0
    if a.cmd == "speed":
        opps = _proxy_opponents() if a.proxy else [s for _, _, s in load_pool("F2")]
        res = measure_speed(opps, a.n or [200, 500], processes=a.processes)
        for n, v in res.items():
            v["estimate"] = estimate_wall(v["mean_per_process"], processes=a.processes)
        print(json.dumps({"n_opponents": len(opps), "results": res}, indent=1))
        return 0
    try:
        os.nice(a.nice)
    except OSError:
        pass
    pool = load_pool(a.pool)
    if a.cmd == "run":
        sched = read_schedule(a.schedule_file)
        for summ in run(a.seed_key, a.gen, sched, root=a.root, pool=pool, league_file=a.league_attackers,
                        seeds=a.seeds, processes=a.processes):
            ld = summ["leader"]
            print(f"{summ['seed_key']} gen {summ['generation']:2d}: leader {ld['name'] if ld else '-'} "
                  f"S2 {ld['S2_eval'] if ld else float('nan'):.2f}  ({summ['wall_seconds']:.0f}s)")
        return 0
    kw = dict(root=a.root, pool=pool, league_file=a.league_attackers, league_gen=a.league_gen, seeds=a.seeds,
              budget_games=a.budget, progress=True)
    res = fork_map(_pocket_task, range(len(a.seed_key)), dict(keys=a.seed_key, kw=kw),
                   min(a.processes, len(a.seed_key)), chunksize=1)
    print(json.dumps([{k: r[k] for k in ("seed_key", "entry", "S2_final_seed", "games_used")} for r in res], indent=1))
    return 0


if __name__ == "__main__":  # pragma: no cover
    from negotiation import runtime as _runtime
    _runtime.ensure_hashseed()
    sys.exit(main())
