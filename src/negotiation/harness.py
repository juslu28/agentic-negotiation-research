"""Development evaluation harness: per-worker JSONL ledger, budgets, cached repeats.

Every development evaluation of a discovery worker goes through
:class:`DevHarness`. An evaluation plays the candidate against each opponent
in both roles (``n`` matches of ``K`` games per role and opponent, common
random numbers: the same seed for every opponent and role) and is identified
by a key: sha256 over

* the candidate (source-file sha256, class name, params),
* the sorted opponent names with their fingerprints (:func:`spec_fingerprint`:
  the module defining the opponent plus a hash of its parameters and variant),
* the config, ``n``, ``seed``,
* the play function, and the ENGINE FINGERPRINT (sha256 over every
  ``src/negotiation/**/*.py`` and ``data/models/*.json``, by path relative to
  the repository root).

An exact repeat is served from the ledger and costs nothing. Otherwise the
cost ``n * K * n_opponents * 2`` games is checked against the remaining
budget (an evaluation that would exceed it is refused), the evaluation runs,
and ONE line is appended to the ledger, atomically (single ``write`` on an
``O_APPEND`` descriptor, then ``fsync``), under an exclusive file lock. A
crash before the write leaves no trace (the run is simply repeated later); a
torn last line from a crash during the write is detected on load, moved to a
``.partial-*`` side file and never counted. Entries made under a different
engine fingerprint are never served and are reported as stale; their games
still count against the budget. Candidates must be single self-contained files
that pass the firewall's static scan, so their source hash is well defined, or
points of the parametric family (:class:`ParametricCandidate`, keyed by the
sha256 of ``parametric.py`` and the parameter vector).

An evaluation in which the candidate makes an invalid action or an IR
violation is refused (:class:`InvalidPlay`): the games are charged, the ledger
line records the violations, and no results are returned. Workers build their
harness with :meth:`DevHarness.for_worker` from the coordinator's budget file;
exact (enumerated) evaluations go through :meth:`DevHarness.evaluate_exact` and
are charged as n = 10,000 per opponent per role.

CLI: ``python -m negotiation.harness status <ledger.jsonl>`` (re-executes itself
with ``PYTHONHASHSEED=0``).
"""
from __future__ import annotations

import argparse
import dataclasses
import fcntl
import functools
import hashlib
import importlib
import inspect
import json
import math
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional, Sequence, Union

import numpy as np

import negotiation
from negotiation import firewall, runtime
from negotiation.core import EnvConfig, StrategySpec
from negotiation.engine import InvalidPlay

__all__ = ["Candidate", "ParametricCandidate", "DevHarness", "EXACT_CHARGE_N", "exact_cost", "resolve_pool",
           "named_config", "POOL_IDS", "EvalResult", "BudgetExceeded", "CandidateRejected",
           "EngineChanged", "InvalidPlay", "LedgerCorrupt", "engine_fingerprint", "fingerprint_files",
           "spec_fingerprint", "spec_identity", "read_ledger", "ledger_status", "main", "FINGERPRINT_FILES"]

# What the engine fingerprint covers (relative to the repository root).
FINGERPRINT_FILES = ("src/negotiation/**/*.py", "data/models/*.json")


class BudgetExceeded(RuntimeError):
    pass


EXACT_CHARGE_N = 10_000      # an exact evaluation is charged as n = 10,000 per opponent per role


def exact_cost(n_opponents: int) -> int:
    """Games charged for one exact (enumerated) evaluation against ``n_opponents`` opponents."""
    return EXACT_CHARGE_N * int(n_opponents) * 2


POOL_IDS = ("F", "L_F", "H_F", "F2", "F2_C", "F2_L", "F2_A", "F2_H")


def resolve_pool(pool_id: str) -> list:
    """Opponent pool by id: ``F`` (the development pool, ``firewall.dev_pool_specs()``), ``L_F``
    (its classic stratum) or ``H_F`` (its human-calibrated stratum); iteration 2: ``F2`` or one of its
    groups ``F2_C``, ``F2_L``, ``F2_A``, ``F2_H`` (:mod:`negotiation.pools2`)."""
    if pool_id.startswith("F2"):
        from negotiation import pools2
        return pools2.pool_specs(pool_id)
    specs = firewall.dev_pool_specs()
    if pool_id == "F":
        return specs
    if pool_id == "H_F":
        return [s for s in specs if s.family == "human-calibrated"]
    if pool_id == "L_F":
        return [s for s in specs if s.family != "human-calibrated"]
    raise KeyError(f"unknown pool id {pool_id!r} (known: {', '.join(POOL_IDS)})")


def named_config(name: str) -> EnvConfig:
    """A production config by name ('E0', 'S1_q0', ...; 'S1'/'S2'/'S3' also work; 'E2' for iteration 2)."""
    if name == "E2":
        from negotiation.e2 import E2
        return E2
    for c in firewall.production_configs():
        if c.name == name or c.name.split("_")[0] == name:
            return c
    raise KeyError(f"unknown config {name!r}")


class CandidateRejected(ValueError):
    pass


class EngineChanged(RuntimeError):
    pass


class LedgerCorrupt(RuntimeError):
    pass


@dataclass
class Candidate:
    """A strategy file, the class to use (None: the only Strategy subclass) and its params."""

    path: str
    class_name: Optional[str] = None
    params: dict = field(default_factory=dict)


@dataclass
class ParametricCandidate:
    """A point of the 26-parameter family of :mod:`negotiation.parametric`: a ``ParametricParams``,
    a dict of natural parameters, or a unit-cube vector of length ``parametric.DIM`` (decoded).

    Its ledger identity is (sha256 of ``parametric.py``, the natural parameter vector in
    ``PARAM_NAMES`` order), so equal parameters share a key however they were given. The
    family is trusted package code (no static scan); its imports are covered by the engine
    fingerprint. Search lineages and tuned baselines use one harness (ledger) per lineage."""

    params: object
    name: Optional[str] = None


def _parametric_source():
    from negotiation import parametric
    path = Path(parametric.__file__).resolve()
    return path, _sha256_bytes(path.read_bytes())


@dataclass
class EvalResult:
    key: str
    cached: bool
    games_charged: int
    cumulative_games: int
    remaining_games: int
    results: dict
    entry: dict
    stale_matches: int = 0     # same evaluation recorded under a different engine fingerprint


# ---------------------------------------------------------------------------
# Fingerprints
# ---------------------------------------------------------------------------
def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _repo_root() -> Path:
    return Path(negotiation.__file__).resolve().parents[2]


def fingerprint_files() -> list:
    """Every ``src/negotiation/**/*.py`` and ``data/models/*.json``, sorted."""
    pkg = Path(negotiation.__file__).resolve().parent
    files = sorted(f for f in pkg.rglob("*.py") if "__pycache__" not in f.parts)
    return files + sorted((_repo_root() / "data" / "models").glob("*.json"))


def engine_fingerprint(files: Optional[Sequence[Union[str, Path]]] = None) -> str:
    """sha256 over the engine-defining files (default :func:`fingerprint_files`: the whole package and
    the fitted models), each named by its path relative to the repository root, so the fingerprint
    does not depend on where the checkout lives. A missing file counts as 'MISSING'."""
    root = None
    if files is None:
        files, root = fingerprint_files(), _repo_root()
    h = hashlib.sha256()
    for f in files:
        f = Path(f)
        name = f.resolve().relative_to(root).as_posix() if root is not None else f.name
        h.update(name.encode() + b"\0")
        h.update(_sha256_bytes(f.read_bytes()).encode() if f.exists() else b"MISSING")
        h.update(b"\n")
    return h.hexdigest()


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _json_params(params) -> dict:
    params = dict(params or {})
    try:
        _canon(params)
    except (TypeError, ValueError) as e:
        raise CandidateRejected(f"params must be JSON-serializable: {e}") from None
    return params


def _param_default(o):
    """JSON stand-ins for parameter values (numpy values, dataclasses, types, functions, ...)."""
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return {"ndarray": o.dtype.str, "shape": list(o.shape), "data": o.tolist()}
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return {"dataclass": type(o).__qualname__, "fields": dataclasses.asdict(o)}
    if isinstance(o, (set, frozenset)):
        return sorted(repr(x) for x in o)
    if hasattr(o, "keys") and hasattr(o, "items"):
        return dict(o.items())
    if isinstance(o, functools.partial):
        return {"partial": o.func, "args": list(o.args), "kwargs": dict(o.keywords)}
    if callable(o) and hasattr(o, "__qualname__"):
        return f"{getattr(o, '__module__', '?')}.{o.__qualname__}"
    r = repr(o)
    return f"<{type(o).__module__}.{type(o).__qualname__}>" if " at 0x" in r else r


def _params_sha256(obj) -> str:
    return _sha256_bytes(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=_param_default).encode())


def spec_identity(spec: StrategySpec) -> dict:
    """What identifies an opponent (independent of the working directory):

    * a strategy file from ``firewall.load_strategy`` (``meta['source_sha256']``):
      the file's sha256 (re-read when the file exists), class and params;
    * any other spec: the module that defines its factory (dotted name, the file's
      absolute path and sha256), the factory's qualified name, a sha256 of its
      parameters (``functools.partial`` arguments, defaults, closure, ``meta['params']``)
      and ``meta['variant']``.

    ``path`` is recorded for traceability; :func:`spec_fingerprint` leaves it out, so
    ledger keys survive moving the checkout.
    """
    meta = spec.meta or {}
    if meta.get("source_sha256"):
        src = Path(meta.get("source") or "")
        digest = _sha256_bytes(src.read_bytes()) if src.is_file() else meta["source_sha256"]
        return {"kind": "file", "sha256": digest, "class": meta.get("class"),
                "params": meta.get("params") or {}, "path": str(src)}
    f, args, kwargs = spec.factory, [], {}
    while isinstance(f, functools.partial):
        args = list(f.args) + args
        kwargs = {**dict(f.keywords or {}), **kwargs}
        f = f.func
    mod_name = getattr(f, "__module__", None)
    mod = sys.modules.get(mod_name) if mod_name else None
    path = getattr(mod, "__file__", None)
    if not path or not Path(path).is_file():
        raise ValueError(f"opponent {spec.name!r}: cannot locate the module defining its factory; "
                         "load it with firewall.load_strategy or set meta['source_sha256']")
    path = Path(path).resolve()
    params = {"args": args, "kwargs": kwargs, "defaults": getattr(f, "__defaults__", None),
              "kwdefaults": getattr(f, "__kwdefaults__", None),
              "closure": [c.cell_contents for c in (getattr(f, "__closure__", None) or ())],
              "meta_params": meta.get("params")}
    return {"kind": "module", "module": mod_name, "path": str(path), "file_sha256": _sha256_bytes(path.read_bytes()),
            "qualname": getattr(f, "__qualname__", repr(f)), "params_sha256": _params_sha256(params),
            "variant": meta.get("variant")}


def spec_fingerprint(spec: StrategySpec) -> str:
    """sha256 of :func:`spec_identity` without the location-dependent ``path``."""
    ident = {k: v for k, v in spec_identity(spec).items() if k != "path"}
    return _sha256_bytes(_canon(ident).encode())


def _config_record(cfg: EnvConfig) -> dict:
    d = dataclasses.asdict(cfg)
    grids = {"seller_cost_grid": list(d.pop("seller_cost_grid")),
             "buyer_value_grid": list(d.pop("buyer_value_grid"))}
    d["grids_sha256"] = _sha256_bytes(_canon(grids).encode())
    return d


# ---------------------------------------------------------------------------
# Ledger I/O
# ---------------------------------------------------------------------------
def read_ledger(path: Union[str, Path], repair: bool = False):
    """Parse a JSONL ledger. Returns (entries, partial_tail_bytes).

    A last line without a trailing newline is a torn write: it is returned as
    ``partial`` and, with ``repair=True``, moved to a ``.partial-<time>`` side
    file and truncated from the ledger. Any other unparsable line raises
    :class:`LedgerCorrupt`.
    """
    path = Path(path)
    if not path.exists():
        return [], b""
    data = path.read_bytes()
    cut = data.rfind(b"\n") + 1
    body, partial = data[:cut], data[cut:]
    entries = []
    for i, line in enumerate(body.split(b"\n")[:-1], start=1):
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise LedgerCorrupt(f"{path}: line {i} is not valid JSON ({e})") from None
    if partial and repair:
        side = path.with_name(path.name + f".partial-{int(time.time() * 1e6)}")
        side.write_bytes(partial)
        with open(path, "r+b") as fh:
            fh.truncate(cut)
            fh.flush()
            os.fsync(fh.fileno())
    return entries, partial


def ledger_status(path: Union[str, Path], fingerprint: Optional[str] = None,
                  budget_games: Optional[int] = None) -> dict:
    """Budget and health summary of a ledger (used games count stale entries too)."""
    entries, partial = read_ledger(path)
    used = int(sum(e.get("games_charged", 0) for e in entries))
    if budget_games is None and entries:
        budget_games = entries[-1].get("budget_games")
    keys = [e.get("key") for e in entries]
    fps = {}
    for e in entries:
        fps[e.get("engine_fingerprint")] = fps.get(e.get("engine_fingerprint"), 0) + 1
    stale = {fp: c for fp, c in fps.items() if fingerprint is not None and fp != fingerprint}
    return {
        "ledger": str(path),
        "workers": sorted({str(e.get("worker")) for e in entries}),
        "entries": len(entries),
        "used_games": used,
        "budget_games": budget_games,
        "remaining_games": None if budget_games is None else int(budget_games) - used,
        "current_fingerprint": fingerprint,
        "entries_current_fingerprint": fps.get(fingerprint, 0) if fingerprint else None,
        "stale_entries": int(sum(stale.values())),
        "stale_fingerprints": stale,
        "duplicate_keys": len(keys) - len(set(keys)),
        "refused_entries": sum(1 for e in entries if e.get("refused")),
        "partial_tail_bytes": len(partial),
        "last_timestamp": entries[-1].get("timestamp") if entries else None,
    }


class _Lock:
    def __init__(self, path: Path):
        self.path = path.with_name(path.name + ".lock")

    def __enter__(self):
        self.fh = open(self.path, "a+")
        fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
        self.fh.close()


def _append_line(path: Path, entry: dict) -> None:
    """Append one JSON line atomically: one write() on an O_APPEND fd, then fsync."""
    data = (_canon(entry) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        written = os.write(fd, data)
        if written != len(data):
            raise OSError(f"short write to ledger ({written} of {len(data)} bytes)")
        os.fsync(fd)
    finally:
        os.close(fd)


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------
def _f(x) -> Optional[float]:
    x = float(x)
    return None if not math.isfinite(x) else x


def _role_summary(own: np.ndarray, opp: np.ndarray, deal: np.ndarray, r, role: str) -> dict:
    n = own.shape[0]
    pm = own.mean(axis=1)                      # per-match mean over the K games
    dm = deal.mean(axis=1)
    se = pm.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
    dse = dm.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
    return {"mean": _f(pm.mean()), "se": _f(se), "deal_rate": _f(dm.mean()), "deal_se": _f(dse),
            "opp_mean": _f(opp.mean()), "invalid": int(getattr(r, f"invalid_{role}")),
            "ir_violations": int(getattr(r, f"ir_violations_{role}"))}


def _violations(results: dict) -> dict:
    """{opponent: {role: {invalid, ir_violations}}} for every pairing in which the candidate made an
    invalid action or an individual-rationality violation."""
    out = {}
    for name, p in results["per_opponent"].items():
        for r in ("as_seller", "as_buyer"):
            inv, ir = int(p[r]["invalid"]), int(p[r]["ir_violations"])
            if inv or ir:
                out.setdefault(name, {})[r] = {"invalid": inv, "ir_violations": ir}
    return out


def _refusal_message(worker, entry: dict) -> str:
    rows = [f"{o} {r}: {c['invalid']} invalid, {c['ir_violations']} IR violations"
            for o, d in sorted(entry["violations"].items()) for r, c in sorted(d.items())]
    return (f"worker {worker}: evaluation {entry['key'][:12]} refused ({entry['games_charged']} games charged, "
            "results withheld): the candidate made invalid or individually irrational actions\n  "
            + "\n  ".join(rows))


# ---------------------------------------------------------------------------
# The harness
# ---------------------------------------------------------------------------
class DevHarness:
    """Budgeted, ledgered development evaluations for one discovery worker.

    ``pool_specs``: the development opponent pool (StrategySpec list, unique
    names). ``config``, ``n``, ``seed``: defaults for :meth:`evaluate`.
    ``play``: ``engine.play_matches`` or a compatible function / reference.
    ``fingerprint_files``: override the engine files (tests).
    """

    def __init__(self, worker_id: str, ledger_path: Union[str, Path], budget_games: int,
                 pool_specs: Sequence[StrategySpec], config: EnvConfig, n: int, seed: int, *,
                 play: Union[str, Callable] = "negotiation.engine:play_matches",
                 fingerprint_files: Optional[Sequence[Union[str, Path]]] = None):
        if budget_games < 0 or n < 1:
            raise ValueError("budget_games must be >= 0 and n >= 1")
        names = [s.name for s in pool_specs]
        if len(set(names)) != len(names):
            raise ValueError("opponent names in the pool must be unique")
        self.worker_id = str(worker_id)
        self.ledger_path = Path(ledger_path)
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.budget_games = int(budget_games)
        self.pool = {s.name: s for s in pool_specs}
        self.config, self.n, self.seed = config, int(n), int(seed)
        self._play = play
        self._play_fn = None
        self.fingerprint_files = fingerprint_files
        self.engine_fingerprint = engine_fingerprint(fingerprint_files)
        self.pool_id = None             # set by for_worker
        self.budget_config = None       # {"path", "sha256"} of the coordinator's config (for_worker)
        self._entries, self._index, self._loaded_size = [], {}, -1
        self.repaired_partial = False
        with _Lock(self.ledger_path):
            self._reload(force=True)

    @classmethod
    def for_worker(cls, worker_id: str, config_path: Union[str, Path], **kw) -> "DevHarness":
        """The harness of ``worker_id`` as the coordinator configured it.

        ``config_path`` is a JSON file the coordinator owns::

            {"defaults": {"env": "E0", "n": 2000, "seed": 1},          (optional)
             "workers": {"w1": {"budget_games": 100000000,
                                "ledger": "w1/ledger.jsonl",            (relative to the file)
                                "pool": "F"}, ...}}

        ``pool`` is a pool id (:func:`resolve_pool`: ``F``, ``L_F`` or ``H_F``), ``env`` a
        production config name (:func:`named_config`). Every ledger entry records the pool id
        and the config file's path and sha256; once a ledger holds such entries, a harness
        built without the config is refused."""
        path = Path(config_path).resolve()
        raw = path.read_bytes()
        conf = json.loads(raw)
        workers = conf.get("workers") or {}
        if str(worker_id) not in workers:
            raise KeyError(f"worker {worker_id!r} is not configured in {path}")
        w = {**(conf.get("defaults") or {}), **workers[str(worker_id)]}
        unknown = set(w) - {"budget_games", "ledger", "pool", "env", "n", "seed"}
        missing = {"budget_games", "ledger", "pool"} - set(w)
        if unknown or missing:
            raise ValueError(f"{path}: worker {worker_id!r}: unknown keys {sorted(unknown)}, "
                             f"missing keys {sorted(missing)}")
        ledger = Path(w["ledger"])
        ledger = ledger if ledger.is_absolute() else path.parent / ledger
        h = cls(str(worker_id), ledger, int(w["budget_games"]), resolve_pool(w["pool"]),
                named_config(w.get("env", "E0")), int(w.get("n", 2000)), int(w.get("seed", 0)), **kw)
        h.pool_id = str(w["pool"])
        h.budget_config = {"path": str(path), "sha256": _sha256_bytes(raw)}
        return h

    # -- ledger state ----------------------------------------------------------
    def _reload(self, force: bool = False):
        size = self.ledger_path.stat().st_size if self.ledger_path.exists() else 0
        if not force and size == self._loaded_size:
            return
        entries, partial = read_ledger(self.ledger_path, repair=True)
        if partial:
            self.repaired_partial = True
        self._entries = entries
        self._index = {}
        for e in entries:
            self._index.setdefault(e["key"], e)
        self._loaded_size = self.ledger_path.stat().st_size if self.ledger_path.exists() else 0

    @property
    def used_games(self) -> int:
        return int(sum(e.get("games_charged", 0) for e in self._entries))

    def budget_status(self) -> dict:
        with _Lock(self.ledger_path):
            self._reload()
        st = ledger_status(self.ledger_path, self.engine_fingerprint, self.budget_games)
        st["worker"] = self.worker_id
        st["repaired_partial_line"] = self.repaired_partial
        return st

    # -- resolution --------------------------------------------------------------
    def _play_function(self):
        if self._play_fn is None:
            if isinstance(self._play, str):
                mod, _, attr = self._play.partition(":")
                self._play_fn = getattr(importlib.import_module(mod), attr)
            else:
                self._play_fn = self._play
        return self._play_fn

    def _play_ref(self) -> str:
        if isinstance(self._play, str):
            return self._play
        return f"{getattr(self._play, '__module__', '?')}:{getattr(self._play, '__qualname__', '?')}"

    def _parametric_candidate(self, candidate: ParametricCandidate):
        from negotiation import parametric as pm
        p = candidate.params
        try:
            if isinstance(p, pm.ParametricParams):
                pp = p
            elif isinstance(p, dict):
                pp = pm.ParametricParams(**p)
            else:
                pp = pm.decode(np.asarray(p, dtype=np.float64))
        except (TypeError, ValueError) as e:
            raise CandidateRejected(f"invalid parametric candidate: {e}") from None
        path, digest = _parametric_source()
        vector = [getattr(pp, k) for k in pm.PARAM_NAMES]
        spec = pm.parametric_spec(pp, name=candidate.name or "parametric_candidate")
        info = {"kind": "parametric", "path": str(path), "class": "ParametricDelegate",
                "params": {"vector": vector}, "source_sha256": digest,
                "unit_vector": [float(x) for x in pm.encode(pp)]}
        return spec, info

    def _candidate(self, candidate):
        if isinstance(candidate, ParametricCandidate):
            return self._parametric_candidate(candidate)
        if isinstance(candidate, StrategySpec):
            meta = candidate.meta or {}
            if not meta.get("source"):
                raise CandidateRejected("candidate StrategySpec needs meta['source'] (a single file)")
            cand = Candidate(meta["source"], meta.get("class"), meta.get("params") or {})
        elif isinstance(candidate, Candidate):
            cand = candidate
        elif isinstance(candidate, (tuple, list)):
            cand = Candidate(*candidate)
        else:
            cand = Candidate(str(candidate))
        path = Path(cand.path).resolve()
        if not path.is_file():
            raise CandidateRejected(f"candidate file not found: {path}")
        params = _json_params(cand.params)
        scan = firewall.scan_file(path)
        if not scan.passed:
            raise CandidateRejected(f"{path} fails the firewall static scan:\n" +
                                    "\n".join(str(v) for v in scan.violations))
        spec = firewall.load_strategy(path, cand.class_name, params)
        info = {"path": str(path), "class": spec.meta["class"], "params": params,
                "source_sha256": spec.meta["source_sha256"]}
        return spec, info

    def _opponents(self, opponents):
        if opponents is None:
            specs = list(self.pool.values())
        else:
            specs = []
            for o in opponents:
                if isinstance(o, StrategySpec):
                    specs.append(o)
                elif o in self.pool:
                    specs.append(self.pool[o])
                else:
                    raise KeyError(f"unknown opponent {o!r}")
        names = [s.name for s in specs]
        if not specs or len(set(names)) != len(names):
            raise ValueError("need at least one opponent, with unique names")
        specs.sort(key=lambda s: s.name)
        info = []
        for s in specs:
            ident = spec_identity(s)
            info.append({"name": s.name, "fingerprint": spec_fingerprint(s), "path": ident["path"]})
        return specs, info

    # -- evaluation ---------------------------------------------------------------
    def evaluate(self, candidate, opponents=None, config: Optional[EnvConfig] = None,
                 n: Optional[int] = None, seed: Optional[int] = None) -> EvalResult:
        """Evaluate ``candidate`` against ``opponents`` (names from the pool or specs;
        default the whole pool) in both roles; serve exact repeats from the ledger."""
        cfg = self.config if config is None else config
        n = self.n if n is None else int(n)
        seed = self.seed if seed is None else int(seed)
        if n < 1:
            raise ValueError("n must be >= 1")
        spec, cand = self._candidate(candidate)
        opp_specs, opp_info = self._opponents(opponents)
        ident = {"candidate": {k: cand[k] for k in ("source_sha256", "class", "params")},
                 "opponents": [{k: o[k] for k in ("name", "fingerprint")} for o in opp_info],
                 "config": dataclasses.asdict(cfg), "n": n, "seed": seed, "play": self._play_ref()}
        record = {"candidate": cand, "opponents": opp_info, "config": _config_record(cfg), "n": n,
                  "seed": seed, "play": self._play_ref()}
        cost = n * cfg.K * len(opp_specs) * 2
        return self._ledgered(ident, record, cost, lambda: self._run(spec, opp_specs, cfg, n, seed))

    def evaluate_exact(self, candidate, opponents=None, config: Optional[EnvConfig] = None) -> EvalResult:
        """EXACT evaluation (:func:`negotiation.exact.exact_play`: enumeration over all type pairs,
        K = 1, deterministic candidate and opponents) against ``opponents`` in both roles.

        Charged like a simulation with n = ``EXACT_CHARGE_N`` (10,000) per opponent per role
        (:func:`exact_cost`), ledgered, and served free on exact repeats. Results hold exact
        expected payoffs (``se`` 0)."""
        cfg = self.config if config is None else config
        if cfg.K != 1:
            raise ValueError("exact evaluations need K = 1")
        spec, cand = self._candidate(candidate)
        opp_specs, opp_info = self._opponents(opponents)
        play = "negotiation.exact:exact_play"
        ident = {"kind": "exact", "candidate": {k: cand[k] for k in ("source_sha256", "class", "params")},
                 "opponents": [{k: o[k] for k in ("name", "fingerprint")} for o in opp_info],
                 "config": dataclasses.asdict(cfg), "play": play}
        record = {"kind": "exact", "candidate": cand, "opponents": opp_info, "config": _config_record(cfg),
                  "n": EXACT_CHARGE_N, "seed": None, "play": play}
        return self._ledgered(ident, record, exact_cost(len(opp_specs)),
                              lambda: self._run_exact(spec, opp_specs, cfg))

    def _ledgered(self, ident: dict, record: dict, cost: int, run) -> EvalResult:
        if engine_fingerprint(self.fingerprint_files) != self.engine_fingerprint:
            raise EngineChanged("engine files changed since this harness was created; start a new "
                                "process so the loaded code matches the fingerprint")
        key_nofp = _sha256_bytes(_canon(ident).encode())
        key = _sha256_bytes(_canon({**ident, "engine": self.engine_fingerprint}).encode())
        with _Lock(self.ledger_path):
            self._reload()
            if self.budget_config is None and any(e.get("budget_config") for e in self._entries):
                raise BudgetExceeded(f"{self.ledger_path} is governed by a coordinator config; "
                                     "build the harness with DevHarness.for_worker")
            stale = sum(1 for e in self._entries if e.get("key_nofp") == key_nofp
                        and e.get("engine_fingerprint") != self.engine_fingerprint)
            hit = self._index.get(key)
            if hit is not None and hit.get("engine_fingerprint") == self.engine_fingerprint:
                if hit.get("refused"):
                    raise InvalidPlay(_refusal_message(self.worker_id, hit))
                used = self.used_games
                return EvalResult(key, True, 0, used, self.budget_games - used, hit["results"], hit, stale)
            used = self.used_games
            if used + cost > self.budget_games:
                raise BudgetExceeded(f"worker {self.worker_id}: evaluation costs {cost} games, "
                                     f"{self.budget_games - used} of {self.budget_games} remain")
            t0 = time.perf_counter()
            results = run()
            results["wall_seconds"] = round(time.perf_counter() - t0, 3)
            violations = _violations(results)
            entry = {"key": key, "key_nofp": key_nofp, "worker": self.worker_id,
                     "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record,
                     "games_charged": cost, "cumulative_games": used + cost, "budget_games": self.budget_games,
                     "engine_fingerprint": self.engine_fingerprint, "results": results}
            if self.pool_id is not None:
                entry["pool_id"] = self.pool_id
            if self.budget_config is not None:
                entry["budget_config"] = self.budget_config
            if violations:        # refused: the games are charged, the results are withheld
                entry.update(refused="invalid actions or IR violations", violations=violations, results=None)
            self._write(entry)
            self._entries.append(entry)
            self._index.setdefault(key, entry)
            self._loaded_size = self.ledger_path.stat().st_size
        if violations:
            raise InvalidPlay(_refusal_message(self.worker_id, entry))
        return EvalResult(key, False, cost, used + cost, self.budget_games - used - cost, results, entry, stale)

    def _run_exact(self, spec, opp_specs, cfg) -> dict:
        from negotiation.exact import exact_play
        per, means = {}, []
        for o in opp_specs:
            try:
                rs = exact_play(spec, o, cfg, check_determinism=True)     # candidate sells
                rb = exact_play(o, spec, cfg, check_determinism=True)     # candidate buys
            except ValueError as e:
                raise CandidateRejected(f"exact evaluation vs {o.name}: {e}") from None
            both = 0.5 * (rs.seller_payoff + rb.buyer_payoff)
            per[o.name] = {
                "as_seller": {"mean": _f(rs.seller_payoff), "se": 0.0, "deal_rate": _f(rs.deal_rate),
                              "opp_mean": _f(rs.buyer_payoff), "invalid": int(rs.invalid_seller),
                              "ir_violations": int(rs.ir_violations_seller)},
                "as_buyer": {"mean": _f(rb.buyer_payoff), "se": 0.0, "deal_rate": _f(rb.deal_rate),
                             "opp_mean": _f(rb.seller_payoff), "invalid": int(rb.invalid_buyer),
                             "ir_violations": int(rb.ir_violations_buyer)},
                "mean": _f(both), "se": 0.0}
            means.append(both)
        return {"per_opponent": per,
                "overall": {"mean": _f(np.mean(means)), "se_sim": 0.0, "n_opponents": len(means), "exact": True,
                            "invalid": int(sum(p[r]["invalid"] for p in per.values() for r in ("as_seller", "as_buyer"))),
                            "ir_violations": int(sum(p[r]["ir_violations"] for p in per.values()
                                                     for r in ("as_seller", "as_buyer")))}}

    def _write(self, entry: dict) -> None:
        _append_line(self.ledger_path, entry)

    def _run(self, spec, opp_specs, cfg, n, seed) -> dict:
        play = self._play_function()
        per = {}
        role_means = []
        for o in opp_specs:
            rs = play(spec.build(), o.build(), cfg, n, seed)      # candidate sells
            rb = play(o.build(), spec.build(), cfg, n, seed)      # candidate buys
            s_own, b_own = np.asarray(rs.seller_payoff, float), np.asarray(rb.buyer_payoff, float)
            both = 0.5 * (s_own.mean(axis=1) + b_own.mean(axis=1))   # paired by match (same seed)
            se = both.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
            per[o.name] = {
                "as_seller": _role_summary(s_own, np.asarray(rs.buyer_payoff, float), np.asarray(rs.deal), rs, "seller"),
                "as_buyer": _role_summary(b_own, np.asarray(rb.seller_payoff, float), np.asarray(rb.deal), rb, "buyer"),
                "mean": _f(both.mean()), "se": _f(se),
            }
            role_means.append((both.mean(), se))
        m = np.array([x for x, _ in role_means])
        ses = np.array([s for _, s in role_means])
        return {"per_opponent": per,
                "overall": {"mean": _f(m.mean()), "se_sim": _f(math.sqrt(np.sum(ses ** 2)) / len(m)),
                            "n_opponents": len(m),
                            "invalid": int(sum(p[r]["invalid"] for p in per.values() for r in ("as_seller", "as_buyer"))),
                            "ir_violations": int(sum(p[r]["ir_violations"] for p in per.values()
                                                     for r in ("as_seller", "as_buyer")))}}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.harness")
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("status", help="budget and health of a ledger")
    st.add_argument("ledger")
    st.add_argument("--budget", type=int, default=None, help="override the recorded budget")
    st.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not Path(a.ledger).exists():
        print(f"no ledger at {a.ledger} (nothing evaluated yet)")
        return 0
    s = ledger_status(a.ledger, engine_fingerprint(), a.budget)
    if a.json:
        print(json.dumps(s, indent=2))
        return 0
    print(f"python   {'PYTHONHASHSEED=0' if runtime.hashseed_active() else 'string hashing randomized'}")
    print(f"ledger   {s['ledger']}  (workers: {', '.join(s['workers']) or '-'})")
    print(f"entries  {s['entries']}  last: {s['last_timestamp']}")
    print(f"budget   used {s['used_games']} of {s['budget_games']} games; remaining {s['remaining_games']}")
    print(f"engine   current fingerprint {s['current_fingerprint'][:12]}...: "
          f"{s['entries_current_fingerprint']} entries; stale (other fingerprints): {s['stale_entries']}")
    if s["refused_entries"]:
        print(f"refused  {s['refused_entries']} evaluations (invalid or IR-violating candidates; charged)")
    if s["duplicate_keys"]:
        print(f"WARNING  {s['duplicate_keys']} duplicate keys")
    if s["partial_tail_bytes"]:
        print(f"WARNING  torn last line ({s['partial_tail_bytes']} bytes); it is ignored and is "
              "moved aside by the next harness write")
    return 0


if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())
