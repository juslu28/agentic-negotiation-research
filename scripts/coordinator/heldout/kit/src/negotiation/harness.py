"""Development harness of the author kit: ledgered evaluations against the 9 classic baselines only.

The harness plays a strategy file against the 9 behaviorally distinct classic baselines of
``negotiation.baselines`` (``BASELINES``), in both roles, and charges every game against a budget
of at most 2,000,000 games (``MAX_BUDGET_GAMES``), recorded in a JSONL ledger. It refuses every
other opponent.

Usage, from the directory that holds ``harness_config.json``, with ``PYTHONPATH=src``::

    python -m negotiation.harness evaluate submit/my_strategy.py [--class NAME] [--params JSON]
                                  [--opponents boulware,hardliner] [--n 2000] [--seed 1] [--env E0]
    python -m negotiation.harness status
    python -m negotiation.harness opponents

    from negotiation.harness import author_harness
    h = author_harness()                       # this directory's harness (harness_config.json)
    r = h.evaluate("submit/my_strategy.py")    # all 9 baselines, both roles, n from the config
    r.results["overall"]["mean"]               # mean own surplus per game (both roles, all opponents)
    r.results["per_opponent"]["boulware"]["as_seller"]   # mean, se, deal_rate, opp_mean, invalid, ...
    h.budget_status()                          # used and remaining games

What one evaluation is: for each opponent, ``n`` matches of ``K`` games with the strategy as seller,
then ``n`` as buyer, all on the same seed (common random numbers). It costs ``n * K * opponents * 2``
games. An exact repeat (same file contents, class, params, opponents, config, n, seed and kit) is
served from the ledger at no cost. An evaluation that would exceed the remaining budget is refused
before anything runs (``BudgetExceeded``). The candidate must pass the firewall's static scan
(``CandidateRejected``). If it makes an invalid action or an individually irrational one, the
evaluation is refused (``InvalidPlay``): its games are charged and its results withheld.

Every ledger line records the kit, the candidate (path, class, params, sha256), the opponents, the
config, ``n``, ``seed``, the games charged, the running total, the budget and the results. Lines are
appended atomically under a file lock; a torn last line is moved aside and never counted.
"""
from __future__ import annotations

import argparse
import dataclasses
import fcntl
import functools
import hashlib
import json
import math
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Union

import numpy as np

import negotiation
from negotiation import baselines, firewall, runtime
from negotiation.core import EnvConfig, StrategySpec
from negotiation.engine import InvalidPlay, play_matches

__all__ = ["KIT_ID", "MAX_BUDGET_GAMES", "BASELINES", "POOL_ID", "CONFIG_FILE", "PLAY_REF", "Candidate",
           "EvalResult", "DevHarness", "author_harness", "baseline_pool", "named_config", "kit_root",
           "kit_files", "engine_fingerprint", "spec_fingerprint", "read_ledger", "ledger_status",
           "BudgetExceeded", "CandidateRejected", "EngineChanged", "LedgerCorrupt", "OpponentRefused",
           "InvalidPlay", "main"]

KIT_ID = str(getattr(negotiation, "KIT", "author-kit/v1"))
MAX_BUDGET_GAMES = 2_000_000
BASELINES = tuple(firewall.DEV_POOL_BASELINES)      # the 9 behaviorally distinct classic baselines
POOL_ID = "baselines"
CONFIG_FILE = "harness_config.json"
PLAY_REF = "negotiation.engine:play_matches"


class BudgetExceeded(RuntimeError):
    pass


class CandidateRejected(ValueError):
    pass


class EngineChanged(RuntimeError):
    pass


class LedgerCorrupt(RuntimeError):
    pass


class OpponentRefused(ValueError):
    """The kit's harness plays only the 9 classic baselines."""


@dataclass
class Candidate:
    """A strategy file, the class to use (None: the only Strategy subclass) and its params."""

    path: str
    class_name: Optional[str] = None
    params: dict = field(default_factory=dict)


@dataclass
class EvalResult:
    key: str
    cached: bool
    games_charged: int
    cumulative_games: int
    remaining_games: int
    results: dict
    entry: dict


# ---------------------------------------------------------------------------
# Kit, opponents, configs, fingerprints
# ---------------------------------------------------------------------------
def kit_root() -> Path:
    """The kit's root directory (the one holding ``src/``, ``KIT.md`` and ``harness_config.json``)."""
    return Path(negotiation.__file__).resolve().parents[2]


def kit_files() -> list:
    """The kit package's files (``src/negotiation/*.py``), sorted."""
    return sorted(Path(negotiation.__file__).resolve().parent.glob("*.py"))


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False, default=repr)


def engine_fingerprint(files=None) -> str:
    """sha256 over the kit package's files, each named by its path relative to the kit root."""
    root = kit_root()
    files = kit_files() if files is None else [Path(f) for f in files]
    h = hashlib.sha256()
    for f in files:
        try:
            name = f.resolve().relative_to(root).as_posix()
        except ValueError:
            name = f.name
        h.update(name.encode() + b"\0")
        h.update(_sha256_bytes(f.read_bytes()).encode() if f.exists() else b"MISSING")
        h.update(b"\n")
    return h.hexdigest()


def baseline_pool() -> list:
    """The 9 classic baselines, in ``BASELINES`` order."""
    by_name = {s.name: s for s in baselines.baseline_specs()}
    return [by_name[nm] for nm in BASELINES]


def spec_fingerprint(spec: StrategySpec) -> str:
    """sha256 of what defines a baseline: its name, the defining module's source and its parameters."""
    f, args, kwargs = spec.factory, [], {}
    while isinstance(f, functools.partial):
        args = list(f.args) + args
        kwargs = {**dict(f.keywords or {}), **kwargs}
        f = f.func
    mod = sys.modules.get(getattr(f, "__module__", "") or "")
    path = getattr(mod, "__file__", None)
    ident = {"name": spec.name, "module": getattr(f, "__module__", None),
             "qualname": getattr(f, "__qualname__", repr(f)),
             "file_sha256": _sha256_bytes(Path(path).read_bytes()) if path and Path(path).is_file() else None,
             "args": args, "kwargs": kwargs}
    return _sha256_bytes(_canon(ident).encode())


def named_config(name: str) -> EnvConfig:
    """A production config by name: 'E0', 'S1_q0', 'S2_q10' or 'S3_double_scale' ('S1'... also work)."""
    for c in firewall.production_configs():
        if c.name == name or c.name.split("_")[0] == name:
            return c
    raise KeyError(f"unknown config {name!r} (known: {', '.join(c.name for c in firewall.production_configs())})")


def _as_config(config) -> EnvConfig:
    cfg = named_config(config) if isinstance(config, str) else config
    if not isinstance(cfg, EnvConfig):
        raise TypeError("config must be an EnvConfig or a production config name")
    return cfg


def _config_record(cfg: EnvConfig) -> dict:
    d = dataclasses.asdict(cfg)
    grids = {"seller_cost_grid": list(d.pop("seller_cost_grid")),
             "buyer_value_grid": list(d.pop("buyer_value_grid"))}
    d["grids_sha256"] = _sha256_bytes(_canon(grids).encode())
    return d


# ---------------------------------------------------------------------------
# Ledger I/O
# ---------------------------------------------------------------------------
def read_ledger(path, repair: bool = False):
    """Parse a JSONL ledger. Returns (entries, partial_tail_bytes); with ``repair=True`` a torn last
    line is moved to a ``.partial-<time>`` side file and truncated from the ledger."""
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


def ledger_status(path, fingerprint: Optional[str] = None, budget_games: Optional[int] = None) -> dict:
    """Budget and health of a ledger (games of entries made under another kit fingerprint count too)."""
    entries, partial = read_ledger(path)
    used = int(sum(e.get("games_charged", 0) for e in entries))
    if budget_games is None and entries:
        budget_games = entries[-1].get("budget_games")
    keys = [e.get("key") for e in entries]
    stale = sum(1 for e in entries if fingerprint is not None and e.get("engine_fingerprint") != fingerprint)
    return {"ledger": str(path), "entries": len(entries), "used_games": used, "budget_games": budget_games,
            "remaining_games": None if budget_games is None else int(budget_games) - used,
            "stale_entries": int(stale), "duplicate_keys": len(keys) - len(set(keys)),
            "refused_entries": sum(1 for e in entries if e.get("refused")),
            "partial_tail_bytes": len(partial),
            "last_timestamp": entries[-1].get("timestamp") if entries else None}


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
    data = (json.dumps(entry, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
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
    pm = own.mean(axis=1)
    dm = deal.mean(axis=1)
    se = pm.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
    dse = dm.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
    return {"mean": _f(pm.mean()), "se": _f(se), "deal_rate": _f(dm.mean()), "deal_se": _f(dse),
            "opp_mean": _f(opp.mean()), "invalid": int(getattr(r, f"invalid_{role}")),
            "ir_violations": int(getattr(r, f"ir_violations_{role}"))}


def _violations(results: dict) -> dict:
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
    return (f"{worker}: evaluation {entry['key'][:12]} refused ({entry['games_charged']} games charged, results "
            "withheld): the candidate made invalid or individually irrational actions\n  " + "\n  ".join(rows))


# ---------------------------------------------------------------------------
# The harness
# ---------------------------------------------------------------------------
class DevHarness:
    """Budgeted, ledgered evaluations against the 9 classic baselines (and nothing else).

    ``budget_games`` may not exceed ``MAX_BUDGET_GAMES``. ``pool_specs``: None (the 9 baselines) or a
    subset of them; any other opponent is refused (``OpponentRefused``). ``config`` (an EnvConfig or a
    production config name; default E0), ``n`` and ``seed`` are the defaults of :meth:`evaluate`.
    """

    def __init__(self, worker_id: str, ledger_path, budget_games: int = MAX_BUDGET_GAMES, pool_specs=None,
                 config=None, n: int = 2000, seed: int = 0):
        budget_games = int(budget_games)
        if budget_games < 0 or budget_games > MAX_BUDGET_GAMES:
            raise ValueError(f"budget_games must be between 0 and {MAX_BUDGET_GAMES:,} (the kit's budget)")
        if int(n) < 1:
            raise ValueError("n must be >= 1")
        pool = baseline_pool()
        fps = {s.name: spec_fingerprint(s) for s in pool}
        if pool_specs is not None:
            own = {s.name: s for s in pool}
            chosen = []
            for s in pool_specs:
                if not isinstance(s, StrategySpec) or s.name not in fps or spec_fingerprint(s) != fps[s.name]:
                    raise OpponentRefused(f"{getattr(s, 'name', s)!r}: the kit's harness plays only the 9 classic "
                                          f"baselines ({', '.join(BASELINES)})")
                chosen.append(own[s.name])
            if not chosen or len({s.name for s in chosen}) != len(chosen):
                raise ValueError("pool_specs must name at least one baseline, each once")
            pool = chosen
        self.worker_id = str(worker_id)
        self.ledger_path = Path(ledger_path)
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.budget_games = budget_games
        self.pool = {s.name: s for s in pool}
        self._fp = {s.name: fps[s.name] for s in pool}
        self.config = named_config("E0") if config is None else _as_config(config)
        self.n, self.seed = int(n), int(seed)
        self.engine_fingerprint = engine_fingerprint()
        self.pool_id = POOL_ID
        self.budget_config = None
        self._entries, self._index, self._loaded_size = [], {}, -1
        self.repaired_partial = False
        with _Lock(self.ledger_path):
            self._reload(force=True)

    @classmethod
    def for_worker(cls, worker_id: str, config_path) -> "DevHarness":
        """The harness of ``worker_id`` as configured in ``config_path``::

            {"defaults": {"env": "E0", "n": 2000, "seed": 1},
             "workers": {"a01": {"budget_games": 2000000, "ledger": "ledger.jsonl", "pool": "baselines"}}}

        A relative ledger path is relative to the config file. Every ledger line records the config's
        path and sha256; once a ledger holds such lines, a harness built without the config is refused."""
        path = Path(config_path).resolve()
        raw = path.read_bytes()
        conf = json.loads(raw)
        workers = conf.get("workers") or {}
        if str(worker_id) not in workers:
            raise KeyError(f"{worker_id!r} is not configured in {path}")
        w = {**(conf.get("defaults") or {}), **workers[str(worker_id)]}
        unknown = set(w) - {"budget_games", "ledger", "pool", "env", "n", "seed"}
        missing = {"budget_games", "ledger", "pool"} - set(w)
        if unknown or missing:
            raise ValueError(f"{path}: {worker_id!r}: unknown keys {sorted(unknown)}, missing keys {sorted(missing)}")
        if w["pool"] != POOL_ID:
            raise OpponentRefused(f"{path}: pool must be {POOL_ID!r} (the kit's harness plays only the 9 classic "
                                  "baselines)")
        ledger = Path(w["ledger"])
        ledger = ledger if ledger.is_absolute() else path.parent / ledger
        h = cls(str(worker_id), ledger, int(w["budget_games"]), None, named_config(w.get("env", "E0")),
                int(w.get("n", 2000)), int(w.get("seed", 0)))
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
        st.update(worker=self.worker_id, kit=KIT_ID, opponents=list(self.pool),
                  repaired_partial_line=self.repaired_partial)
        return st

    # -- resolution --------------------------------------------------------------
    def _candidate(self, candidate):
        if isinstance(candidate, StrategySpec):
            meta = candidate.meta or {}
            if not meta.get("source"):
                raise CandidateRejected("a candidate StrategySpec needs meta['source'] (a single file)")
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
        params = dict(cand.params or {})
        try:
            json.dumps(params, sort_keys=True, allow_nan=False)
        except (TypeError, ValueError) as e:
            raise CandidateRejected(f"params must be JSON-serializable: {e}") from None
        scan = firewall.scan_file(path)
        if not scan.passed:
            raise CandidateRejected(f"{path} fails the firewall's static scan:\n" +
                                    "\n".join(str(v) for v in scan.violations))
        spec = firewall.load_strategy(path, cand.class_name, params)
        info = {"path": str(path), "class": spec.meta["class"], "params": params,
                "source_sha256": spec.meta["source_sha256"]}
        return spec, info

    def _opponents(self, opponents):
        if opponents is None:
            specs = list(self.pool.values())
        else:
            if isinstance(opponents, (str, StrategySpec)):
                opponents = [opponents]
            specs = []
            for o in opponents:
                if isinstance(o, StrategySpec):
                    if o.name not in self.pool or spec_fingerprint(o) != self._fp[o.name]:
                        raise OpponentRefused(f"opponent {o.name!r}: the kit's harness plays only the 9 classic "
                                              f"baselines ({', '.join(BASELINES)})")
                    specs.append(self.pool[o.name])
                elif isinstance(o, str) and o in self.pool:
                    specs.append(self.pool[o])
                else:
                    raise OpponentRefused(f"unknown opponent {o!r}: the kit's harness plays only the 9 classic "
                                          f"baselines ({', '.join(self.pool)})")
        names = [s.name for s in specs]
        if not specs or len(set(names)) != len(names):
            raise ValueError("need at least one opponent, with unique names")
        specs.sort(key=lambda s: s.name)
        return specs, [{"name": s.name, "fingerprint": self._fp[s.name]} for s in specs]

    # -- evaluation ---------------------------------------------------------------
    def evaluate(self, candidate, opponents=None, config=None, n: Optional[int] = None,
                 seed: Optional[int] = None) -> EvalResult:
        """Evaluate ``candidate`` (a file path, a ``Candidate`` or a ``(path, class, params)`` tuple)
        against ``opponents`` (baseline names; default all 9) in both roles; exact repeats are free."""
        cfg = self.config if config is None else _as_config(config)
        n = self.n if n is None else int(n)
        seed = self.seed if seed is None else int(seed)
        if n < 1:
            raise ValueError("n must be >= 1")
        if seed < 0:
            raise ValueError("seed must be a non-negative integer")
        spec, cand = self._candidate(candidate)
        opp_specs, opp_info = self._opponents(opponents)
        ident = {"kit": KIT_ID, "candidate": {k: cand[k] for k in ("source_sha256", "class", "params")},
                 "opponents": opp_info, "config": dataclasses.asdict(cfg), "n": n, "seed": seed, "play": PLAY_REF}
        record = {"kit": KIT_ID, "candidate": cand, "opponents": opp_info, "config": _config_record(cfg),
                  "n": n, "seed": seed, "play": PLAY_REF}
        cost = n * cfg.K * len(opp_specs) * 2
        return self._ledgered(ident, record, cost, lambda: self._run(spec, opp_specs, cfg, n, seed))

    def _ledgered(self, ident: dict, record: dict, cost: int, run) -> EvalResult:
        if engine_fingerprint() != self.engine_fingerprint:
            raise EngineChanged("kit files changed since this harness was created; start a new process")
        key_nofp = _sha256_bytes(_canon(ident).encode())
        key = _sha256_bytes(_canon({**ident, "engine": self.engine_fingerprint}).encode())
        with _Lock(self.ledger_path):
            self._reload()
            if self.budget_config is None and any(e.get("budget_config") for e in self._entries):
                raise BudgetExceeded(f"{self.ledger_path} is governed by {CONFIG_FILE}; build the harness with "
                                     "author_harness() or DevHarness.for_worker")
            hit = self._index.get(key)
            if hit is not None and hit.get("engine_fingerprint") == self.engine_fingerprint:
                if hit.get("refused"):
                    raise InvalidPlay(_refusal_message(self.worker_id, hit))
                used = self.used_games
                return EvalResult(key, True, 0, used, self.budget_games - used, hit["results"], hit)
            used = self.used_games
            if used + cost > self.budget_games:
                raise BudgetExceeded(f"{self.worker_id}: this evaluation costs {cost:,} games; "
                                     f"{self.budget_games - used:,} of {self.budget_games:,} remain")
            t0 = time.perf_counter()
            results = run()
            results["wall_seconds"] = round(time.perf_counter() - t0, 3)
            violations = _violations(results)
            entry = {"key": key, "key_nofp": key_nofp, "worker": self.worker_id,
                     "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record,
                     "games_charged": cost, "cumulative_games": used + cost, "budget_games": self.budget_games,
                     "engine_fingerprint": self.engine_fingerprint, "pool_id": self.pool_id, "results": results}
            if self.budget_config is not None:
                entry["budget_config"] = self.budget_config
            if violations:
                entry.update(refused="invalid actions or IR violations", violations=violations, results=None)
            _append_line(self.ledger_path, entry)
            self._entries.append(entry)
            self._index.setdefault(key, entry)
            self._loaded_size = self.ledger_path.stat().st_size
        if violations:
            raise InvalidPlay(_refusal_message(self.worker_id, entry))
        return EvalResult(key, False, cost, used + cost, self.budget_games - used - cost, results, entry)

    def _run(self, spec, opp_specs, cfg, n, seed) -> dict:
        per, role_means = {}, []
        for o in opp_specs:
            rs = play_matches(spec.build(), o.build(), cfg, n, seed)      # candidate sells
            rb = play_matches(o.build(), spec.build(), cfg, n, seed)      # candidate buys
            s_own, b_own = np.asarray(rs.seller_payoff, float), np.asarray(rb.buyer_payoff, float)
            both = 0.5 * (s_own.mean(axis=1) + b_own.mean(axis=1))
            se = both.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
            per[o.name] = {
                "as_seller": _role_summary(s_own, np.asarray(rs.buyer_payoff, float), np.asarray(rs.deal), rs, "seller"),
                "as_buyer": _role_summary(b_own, np.asarray(rb.seller_payoff, float), np.asarray(rb.deal), rb, "buyer"),
                "mean": _f(both.mean()), "se": _f(se)}
            role_means.append((both.mean(), se))
        m = np.array([x for x, _ in role_means])
        ses = np.array([s for _, s in role_means])
        return {"per_opponent": per,
                "overall": {"mean": _f(m.mean()), "se_sim": _f(math.sqrt(np.sum(ses ** 2)) / len(m)),
                            "n_opponents": len(m),
                            "invalid": int(sum(p[r]["invalid"] for p in per.values() for r in ("as_seller", "as_buyer"))),
                            "ir_violations": int(sum(p[r]["ir_violations"] for p in per.values()
                                                     for r in ("as_seller", "as_buyer")))}}


def _default_config_path() -> Path:
    for p in (Path.cwd() / CONFIG_FILE, kit_root() / CONFIG_FILE):
        if p.is_file():
            return p
    raise FileNotFoundError(f"no {CONFIG_FILE} in {Path.cwd()} or {kit_root()}")


def author_harness(config_path: Union[str, Path, None] = None) -> DevHarness:
    """The harness of this directory as configured in ``harness_config.json`` (one entry)."""
    path = Path(config_path) if config_path else _default_config_path()
    workers = list((json.loads(path.read_text()).get("workers") or {}))
    if len(workers) != 1:
        raise ValueError(f"{path} must configure exactly one harness, found {len(workers)}")
    return DevHarness.for_worker(workers[0], path)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _fmt(x, d=3) -> str:
    return "  n/a" if x is None else f"{x:.{d}f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.harness",
                                 description="Ledgered evaluations against the 9 classic baselines (author kit).")
    ap.add_argument("--config", default=None, help=f"harness configuration (default: ./{CONFIG_FILE})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ev = sub.add_parser("evaluate", help="evaluate a strategy file in both roles")
    ev.add_argument("path")
    ev.add_argument("--class", dest="class_name", default=None)
    ev.add_argument("--params", default="{}", help="JSON dict of constructor parameters")
    ev.add_argument("--opponents", default=None, help="comma-separated baseline names (default: all 9)")
    ev.add_argument("--n", type=int, default=None, help="matches per opponent per role (default: the config's)")
    ev.add_argument("--seed", type=int, default=None)
    ev.add_argument("--env", default=None, help="E0 (default), S1_q0, S2_q10 or S3_double_scale")
    ev.add_argument("--json", action="store_true", help="print the full results as JSON")
    st = sub.add_parser("status", help="budget and health of the ledger")
    st.add_argument("--json", action="store_true")
    sub.add_parser("opponents", help="list the opponents")
    a = ap.parse_args(argv)
    if a.cmd == "opponents":
        print("\n".join(BASELINES))
        return 0
    h = author_harness(a.config)
    if a.cmd == "status":
        s = h.budget_status()
        if a.json:
            print(json.dumps(s, indent=2))
        else:
            print(f"ledger   {s['ledger']} ({s['entries']} entries; last {s['last_timestamp']})")
            print(f"budget   used {s['used_games']:,} of {s['budget_games']:,} games; remaining {s['remaining_games']:,}")
            if s["refused_entries"]:
                print(f"refused  {s['refused_entries']} evaluations (invalid or IR-violating candidates; charged)")
            if s["stale_entries"]:
                print(f"stale    {s['stale_entries']} entries made with other kit files (they still count)")
        return 0
    opps = [x.strip() for x in a.opponents.split(",") if x.strip()] if a.opponents else None
    r = h.evaluate(Candidate(a.path, a.class_name, json.loads(a.params)), opponents=opps,
                   config=a.env, n=a.n, seed=a.seed)
    if a.json:
        print(json.dumps({"key": r.key, "cached": r.cached, "games_charged": r.games_charged,
                          "cumulative_games": r.cumulative_games, "remaining_games": r.remaining_games,
                          "results": r.results}, indent=2))
        return 0
    e = r.entry
    print(f"{e['candidate']['path']} ({e['candidate']['class']}): {e['config']['name']}, n={e['n']}, seed={e['seed']}"
          f"{' (served from the ledger, no charge)' if r.cached else ''}")
    print(f"{'opponent':<18} {'as seller':>9} {'as buyer':>9} {'mean':>7} {'se':>6} {'deals S/B':>10}")
    for name, p in r.results["per_opponent"].items():
        print(f"{name:<18} {_fmt(p['as_seller']['mean']):>9} {_fmt(p['as_buyer']['mean']):>9} {_fmt(p['mean']):>7} "
              f"{_fmt(p['se']):>6} {_fmt(p['as_seller']['deal_rate'], 2):>5}/{_fmt(p['as_buyer']['deal_rate'], 2)}")
    o = r.results["overall"]
    print(f"overall mean {_fmt(o['mean'])} (simulation se {_fmt(o['se_sim'])}) over {o['n_opponents']} opponents")
    print(f"games charged {r.games_charged:,}; used {r.cumulative_games:,}; remaining {r.remaining_games:,}")
    return 0


if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())
