"""The open league of iteration 2 (research/iteration2_design.md sections 3, 4.1, 5 and 11).

Six league agents in two islands submit strategies each generation; the coordinator closes the generation
with a secret seed. All payoffs are shares of the pie (``negotiation.e2``), role-averaged.

Data layout (``iter2/league/`` by default)::

    league.json                          agents, islands, slot limits, optional pool/probe/suite references
    gen_<gg>/entries/<agent>/<entry_id>/ the submitted strategy file + entry.json
    gen_<gg>/close/                      results.json (deterministic), run.json (timing), leaderboard.md/.json,
                                         league_matrix.json, eligibility.json, replays/, island_<I>/code/
    learning.json  hall_of_fame.json  schedule.json      appended / rewritten at each close
    eligibility/<identity>.json  fingerprints/<probe set>/<identity>.npz   caches (deterministic)

Submissions follow iteration 1's convention (one self-contained ``.py`` file per strategy, a class name and
JSON params; ``firewall.load_strategy``). ``entry.json`` holds agent, island, slot (main | explore |
attack), generation, entry_id, file, class, params and the source sha256.

A close (:func:`close_generation`) does, for generation g:

1. **Eligibility** of every new entry: iteration 1's firewall battery in E2, plus a kin-recognition test
   (:func:`kin_check`: X against Y and against a byte-identical copy of Y loaded under another module name
   and path must make identical moves). Ineligible entries are reported and not scored.
2. **Fingerprints** (design section 3) against the probe set; the novelty rule for explore entries
   (distance >= D_min from the previous close's island leaders, the agent's earlier entries and its main
   entries of this generation).
3. **Scores** of every candidate (main and explore): U(F2) via ``score2.pool_value`` at n = 5,000; S_adv via
   ``score2.adversarial_value``: screen every attacker at n = 2,000, then re-score the top 3 at n = 10,000
   (also for the fixed suite alone, for the learning statistics); S2 = 0.5 U + 0.5 S_adv.
4. The **league matrix** (every candidate against every candidate, both roles, n = 5,000), the **bounty
   table** (each attacker's own share against the top 3 by S2, minus the best fixed-suite attacker's), the
   **island leaders**, the **hall of fame** (each new leader against every past leader), and O_dev (iteration
   1's dev challenger, E2, fixed budget) against each island leader.
5. **Outputs**: leaderboards, the matrix, replays, each island's code (never the other island's), the
   learning statistics and the per-agent spend (``schedule.json``, amendment A3).

Every random draw derives from the secret ``seed`` (and ``odev_seed``) passed in; the fingerprints use the
fixed public :data:`FP_SEED`. The same seeds reproduce ``results.json`` exactly (``digest``; ``verify``).

CLI: ``python -m negotiation.league {init,add-entry,import-submission,check,close,verify,publish,schedule,
mock} ...`` (see ``--help``).
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import importlib
import json
import math
import os
import py_compile
import shutil
import sys
import tempfile
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import firewall, score2
from .core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Strategy, StrategySpec
from .e2 import E2, share_pct
from .engine import play_matches
from .parallel import context, fork_map
from .seeds import derive

__all__ = ["SLOTS", "DEFAULT_LIMITS", "LeagueConfig", "init_league", "add_entry", "import_submission",
           "read_entries", "entry_spec", "eligibility", "kin_check", "probe_specs", "fixed_suite", "pool_members",
           "fingerprint", "fp_distance", "distance_matrix", "calibrate_dmin", "novelty_check", "clusters",
           "close_generation", "verify_close", "publish_island", "load_black_box", "write_schedule", "results_digest", "mock_league",
           "main"]

FORMAT = "iter2-league/v1"
SLOTS = ("main", "explore", "attack")
DEFAULT_LIMITS = {"main": 2, "explore": 1, "attack": 2}
BUDGET_PER_GENERATION = 15_000_000
N_POOL = 5_000
N_LEAGUE = 5_000
N_SCREEN = 2_000
N_TOP = 10_000
TOP_K = 3
N_HOF = 5_000
N_KIN = 200
REPLAY_GAMES = 3
FP_N = 200
FP_SEED = 20261215                  # public and fixed: fingerprints are comparable across generations
FP_GAP_PENALTY = 0.25               # unmatched slot penalty, as a fraction of the price range
DMIN_PERCENTILE = 25.0
NOVELTY_S2_MARGIN = 10.0            # an explore entry is novel only if S2 >= island median S2 - 10 points
ODEV_N = 2_000
ODEV_BUDGET = 2_000_000             # games per island leader (search; plus the n = 20,000 re-evaluation)
ODEV_REEVAL_N = 20_000
# Eligibility battery in E2 (iteration 1's checks; sizes set for E2's speed)
FW_N = 500
FW_PRODUCTION_SIZES = (2_000,)
# Sub-seed tags of the close seed
_TAG = {"pool": 1, "screen": 2, "top": 3, "league": 4, "bounty": 5, "hof": 6, "replay": 7, "kin": 8, "odev": 9}


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return _clean(x.tolist())
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, (float, np.floating)):
        x = float(x)
        return x if math.isfinite(x) else None
    return x


def _write_json(path: Path, obj, indent=1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(_clean(obj), indent=indent, allow_nan=False))
    os.replace(tmp, path)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def gen_dir(root, g: int) -> Path:
    return Path(root) / f"gen_{int(g):02d}"


# ---------------------------------------------------------------------------
# League configuration
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class LeagueConfig:
    """``league.json``. ``pool``, ``probes`` and ``fixed_suite`` are ``"module:function"`` references (None:
    the defaults of :func:`pool_members`, :func:`probe_specs`, :func:`fixed_suite`); ``ledgers`` maps each
    agent to its ledger (for ``schedule.json``), relative to the league root or absolute."""

    islands: dict
    limits: dict = dataclasses.field(default_factory=lambda: dict(DEFAULT_LIMITS))
    pool: str | None = None
    probes: str | None = None
    fixed_suite: str | None = None
    ledgers: dict = dataclasses.field(default_factory=dict)
    budget_games_per_generation: int = BUDGET_PER_GENERATION
    format: str = FORMAT

    @property
    def agents(self) -> list:
        return [a for isl in sorted(self.islands) for a in self.islands[isl]]

    def island_of(self, agent: str) -> str:
        for isl, members in self.islands.items():
            if agent in members:
                return isl
        raise KeyError(f"agent {agent!r} is in no island")

    @classmethod
    def load(cls, root) -> "LeagueConfig":
        d = json.loads((Path(root) / "league.json").read_text())
        return cls(**{k: v for k, v in d.items() if k in {f.name for f in dataclasses.fields(cls)}})

    def save(self, root) -> None:
        _write_json(Path(root) / "league.json", dataclasses.asdict(self))


def init_league(root, islands: dict, **kw) -> LeagueConfig:
    agents = [a for m in islands.values() for a in m]
    if len(set(agents)) != len(agents):
        raise ValueError("an agent may belong to one island only")
    p = Path(root) / "league.json"
    if p.exists():
        raise FileExistsError(f"{p} exists")
    cfg = LeagueConfig(islands={k: list(v) for k, v in islands.items()}, **kw)
    cfg.save(root)
    return cfg


# ---------------------------------------------------------------------------
# Entries
# ---------------------------------------------------------------------------
def _safe_id(s: str) -> str:
    out = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(s))
    if not out or out.startswith("."):
        raise ValueError(f"bad id {s!r}")
    return out


def add_entry(root, g: int, agent: str, slot: str, file, class_name: str | None = None, params=None,
              entry_id: str | None = None) -> dict:
    """Copy ``file`` into ``gen_<g>/entries/<agent>/<entry_id>/`` and write ``entry.json``. Refuses to
    overwrite, and refuses entries beyond the agent's slot limit for the generation."""
    cfg = LeagueConfig.load(root)
    if slot not in SLOTS:
        raise ValueError(f"slot must be one of {SLOTS}")
    island = cfg.island_of(agent)
    src = Path(file).read_bytes()
    entry_id = _safe_id(entry_id or Path(file).stem)
    adir = gen_dir(root, g) / "entries" / _safe_id(agent)
    have = [e for e in read_entries(root, g) if e["agent"] == agent and e["slot"] == slot]
    if len(have) >= int(cfg.limits.get(slot, 0)):
        raise ValueError(f"{agent}: slot {slot!r} is full in generation {g} ({len(have)} entries)")
    d = adir / entry_id
    if d.exists():
        raise FileExistsError(f"{d} exists")
    params = dict(params or {})
    _canon(params)
    d.mkdir(parents=True)
    fname = _safe_id(Path(file).name)
    (d / fname).write_bytes(src)
    rec = {"agent": agent, "island": island, "slot": slot, "generation": int(g), "entry_id": entry_id,
           "file": fname, "class": class_name, "params": params, "source_sha256": _sha256_bytes(src)}
    _write_json(d / "entry.json", rec)
    return rec


def import_submission(root, g: int, agent: str, manifest) -> list:
    """Iteration 1's convention, extended with slots: ``manifest`` is a JSON list of ``{"file", "class",
    "name", "slot", "params"}`` (``file`` relative to the manifest's directory)."""
    mp = Path(manifest)
    items = json.loads(mp.read_text())
    items = items if isinstance(items, list) else items.get("strategies", [])
    out = []
    for it in items:
        out.append(add_entry(root, g, agent, it.get("slot", "main"), mp.parent / it["file"], it.get("class"),
                             it.get("params"), it.get("name") or Path(it["file"]).stem))
    return out


def _identity(e: dict) -> str:
    return _sha256_bytes(_canon({"src": e["source_sha256"], "class": e.get("class"),
                                 "params": e.get("params") or {}}).encode())


def read_entries(root, g: int) -> list:
    """Every entry of generation g (sorted by agent, slot, entry_id), each with ``name`` (``g<gg>/agent/id``),
    ``dir`` (relative to the root), ``path`` (absolute) and ``identity``."""
    root = Path(root)
    base = gen_dir(root, g) / "entries"
    out = []
    if not base.exists():
        return out
    for ej in sorted(base.glob("*/*/entry.json")):
        e = json.loads(ej.read_text())
        e["dir"] = ej.parent.relative_to(root).as_posix()
        e["path"] = str((ej.parent / e["file"]).resolve())
        if _sha256_bytes(Path(e["path"]).read_bytes()) != e["source_sha256"]:
            raise ValueError(f"{e['path']} changed since it was submitted")
        e["name"] = f"g{int(e['generation']):02d}/{e['agent']}/{e['entry_id']}"
        e["identity"] = _identity(e)
        out.append(e)
    return sorted(out, key=lambda e: (e["agent"], SLOTS.index(e["slot"]), e["entry_id"]))


def entry_spec(e: dict) -> StrategySpec:
    return firewall.load_strategy(e["path"], e.get("class"), e.get("params") or {}, name=e["name"])


def _public_entry(e: dict) -> dict:
    return {k: e[k] for k in ("name", "agent", "island", "slot", "generation", "entry_id", "dir", "file", "class",
                              "params", "source_sha256", "identity") if k in e}


def _entry_from_public(root, p: dict) -> dict:
    e = dict(p)
    e["path"] = str((Path(root) / p["dir"] / p["file"]).resolve())
    return e


# ---------------------------------------------------------------------------
# Opponent sets: probes, fixed attacker suite, pool (configurable references, defaults, fallbacks)
# ---------------------------------------------------------------------------
def _call_ref(ref: str, config):
    mod, _, attr = ref.partition(":")
    fn = importlib.import_module(mod)
    for part in attr.split("."):
        fn = getattr(fn, part)
    try:
        return list(fn(config=config))
    except TypeError:
        return list(fn())


def _first_available(module: str, names, config):
    try:
        mod = importlib.import_module(module)
    except ImportError:
        return None, None
    for nm in names:
        if hasattr(mod, nm):
            return _call_ref(f"{module}:{nm}", config), f"{module}:{nm}"
    return None, None


def probe_specs(ref: str | None = None, config=E2):
    """``(specs, source)``: the fingerprint probes. Default: the F2 common tactics of ``negotiation.tactics``;
    until that module exists, the 9 behaviorally distinct iteration-1 baselines (claims are off in E2)."""
    if ref:
        return _call_ref(ref, config), ref
    specs, src = _first_available("negotiation.tactics", ("dev_specs", "f2_specs", "tactic_specs", "probe_specs"),
                                  config)
    if specs:
        return specs, src
    from .baselines import baseline_specs
    keep = set(firewall.DEV_POOL_BASELINES)
    return [s for s in baseline_specs() if s.name in keep], "negotiation.baselines (fallback: tactics not merged)"


def _probe_family(spec) -> str:
    m = spec.meta or {}
    for k in ("family_id", "tactic_family", "family"):
        if isinstance(m.get(k), str) and m[k]:
            return m[k]
    if spec.family not in ("", "baseline", "probe", "tactic", "tactics", "candidate", "C"):
        return spec.family
    return spec.name


class _Holdout(Strategy):
    """Fallback fixed-suite attacker (design 2.1 ``holdout``): extreme price until its last offer, then one
    take-it-or-leave-it offer at the opponent's last price -/+ delta (never past its reservation)."""

    def __init__(self, delta: int = 0):
        self.delta = int(delta)

    def act(self, obs):
        cfg, n, st = self.config, self.n, obs.standing
        seller = self.role == SELLER
        res = (np.ceil(self.value) if seller else np.floor(self.value)).astype(np.int64)
        kind = np.full(n, OFFER, np.int64)
        if obs.final_response:
            kind = np.where((st != NO_PRICE) & (st >= res), ACCEPT, WALK)
            return _acts(kind, np.zeros(n, np.int64))
        last = obs.t == (cfg.T - 2 if seller else cfg.T - 1)
        has = st != NO_PRICE
        if seller:
            tioli = np.where(has, st + self.delta, cfg.price_max)
            price = np.where(last, np.maximum(np.clip(tioli, cfg.price_min, cfg.price_max), res), cfg.price_max)
            price = np.minimum(price, cfg.price_max)
        else:
            tioli = np.where(has, st - self.delta, cfg.price_min)
            price = np.where(last, np.minimum(np.clip(tioli, cfg.price_min, cfg.price_max), res), cfg.price_min)
            price = np.maximum(price, cfg.price_min)
        return _acts(kind, price)


class _Commit(Strategy):
    """Fallback ``commit(f)`` (amendment A2): seller asks c + f (price_max - c) at every turn and accepts only
    offers at or above it; buyer bids v - f (v - price_min) and accepts only asks at or below it."""

    def __init__(self, f: float = 0.5):
        self.f = float(f)

    def act(self, obs):
        cfg, n, st = self.config, self.n, obs.standing
        if self.role == SELLER:
            p = np.ceil(self.value + self.f * (cfg.price_max - self.value)).astype(np.int64)
            ok = (st != NO_PRICE) & (st >= p)
        else:
            p = np.floor(self.value - self.f * (self.value - cfg.price_min)).astype(np.int64)
            ok = (st != NO_PRICE) & (st <= p)
        p = np.clip(p, cfg.price_min, cfg.price_max)
        if obs.final_response:
            return _acts(np.where(ok, ACCEPT, WALK), np.zeros(n, np.int64))
        return _acts(np.where(ok, ACCEPT, OFFER), p)


def _acts(kind, price):
    from .core import Actions
    return Actions(np.asarray(kind, np.int64), np.asarray(price, np.int64))


def _fallback_suite() -> list:
    import functools
    out = [StrategySpec(f"holdout_d{d}", functools.partial(_Holdout, d), "fixed_suite",
                        {"family_id": "holdout", "params": {"delta": d}}) for d in (0, 2, 4, 6, 8, 10, 15, 20)]
    out += [StrategySpec(f"commit_f{f:g}", functools.partial(_Commit, f), "fixed_suite",
                         {"family_id": "commit", "params": {"f": f}}) for f in (0.3, 0.5, 0.7, 0.9)]
    return out


def fixed_suite(ref: str | None = None, config=E2):
    """``(specs, source)``: the fixed attacker suite. Default ``negotiation.attackers``; until that module
    exists, a fallback of the 8 holdout deltas and the 4 commit(f) attackers."""
    if ref:
        return _call_ref(ref, config), ref
    specs, src = _first_available("negotiation.attackers", ("fixed_suite", "fixed_suite_specs", "attacker_suite"),
                                  config)
    if specs:
        return specs, src
    return _fallback_suite(), "league fallback (holdout x 8, commit x 4; negotiation.attackers not merged)"


def _as_member(x):
    if isinstance(x, (tuple, list)) and len(x) == 3:
        return tuple(x)
    m = x.meta or {}
    return (m.get("stratum", "?"), m.get("cluster", x.family or x.name), x)


def mock_pool(size: int = 80) -> list:
    """A MOCK stand-in for F2 (timing and tests only; not the study's pool): iteration 1's development pool
    mapped to strata C (baselines, theory), L (literature), H (human-calibrated; cluster = cell), filled up
    to ``size`` with stratum-A variants of the mock template (4 per mock author)."""
    import functools
    from .pools import dev_pool
    specs, strata = dev_pool()
    out = []
    for s in specs:
        if strata[s.name] == "H_F":
            out.append(("H", s.name.replace("human-B-", "").replace("human-", ""), s))
        elif s.name.startswith("lit_"):
            out.append(("L", s.name, s))
        else:
            out.append(("C", s.name, s))
    path = str(Path(__file__).with_name("league_mock_strategy.py"))
    k = 0
    rng = np.random.default_rng(12345)
    while len(out) < size:
        p = {"psi": float(np.round(rng.uniform(0.2, 4), 2)), "opening": float(np.round(rng.uniform(0.3, 1), 2)),
             "hold": int(rng.integers(0, 4)), "margin": int(rng.integers(0, 10))}
        spec = firewall.load_strategy(path, "MockConcession", p, name=f"mockA_{k}")
        out.append(("A", f"author{k // 4}", spec))
        k += 1
    return out[:size] if len(out) > size else out


def pool_members(ref: str | None = None, config=E2):
    """``(members, source)``: F2 as ``(stratum, cluster, spec)``. ``ref`` (league.json ``pool``) names the
    F2 builder's function; without it, the MOCK pool (:func:`mock_pool`) is used and labelled as such."""
    if ref:
        return [_as_member(x) for x in _call_ref(ref, config)], ref
    return mock_pool(), "MOCK pool (iteration-1 F mapped to strata + mock A variants): not F2"


def _spec_id(spec) -> str:
    from .harness import spec_fingerprint
    try:
        return spec_fingerprint(spec)
    except Exception:  # noqa: BLE001
        return spec.name


def _set_id(specs, config, extra=()) -> str:
    rows = [[s.name, _spec_id(s)] for s in specs]
    return _sha256_bytes(_canon({"rows": rows, "config": dataclasses.asdict(config), "extra": list(extra)}).encode())


# ---------------------------------------------------------------------------
# Eligibility: firewall battery in E2 + kin recognition
# ---------------------------------------------------------------------------
def eligibility(e: dict, probes, root=None, config=E2) -> dict:
    """Iteration 1's firewall battery for entry ``e`` in E2 (static scan, opponent-value and seed
    independence, validity and IR, determinism, clean-subprocess, speed). Cached by identity under
    ``<root>/eligibility/`` (the battery is deterministic)."""
    cache = Path(root) / "eligibility" / f"{e['identity']}.json" if root is not None else None
    if cache is not None and cache.exists():
        return dict(json.loads(cache.read_text()), cached=True)
    rep = firewall.check_strategy(e["path"], e.get("class"), e.get("params") or {}, configs=[config],
                                  opponents=firewall.default_opponents(False) + list(probes), n=FW_N,
                                  production_sizes=FW_PRODUCTION_SIZES, production_opponents=list(probes),
                                  production_config=config)
    out = {"identity": e["identity"], "passed": rep.passed, "games": _battery_games(len(probes)),
           "checks": [{"name": c.name, "passed": c.passed and not c.skipped, "details": c.details[:6]}
                      for c in rep.checks]}
    if cache is not None:
        _write_json(cache, out)
    return out


def kin_check(x: dict, ys, config=E2, n: int = N_KIN, seed: int = 0, workdir=None) -> dict:
    """Kin-recognition / handshake test (firewall.py has none). X plays each Y and a byte-identical copy of Y
    loaded under another module name and file path, in both roles on the same seed; X's action logs must be
    identical. ``ys`` are entries (Y = X itself is the self-recognition case)."""
    xs = entry_spec(x)
    problems = []
    with tempfile.TemporaryDirectory(dir=workdir) as td:
        for k, y in enumerate(ys):
            src = Path(y["path"]).read_bytes()
            cp = Path(td) / f"copy{k}_{_sha256_bytes(src)[:8]}" / f"kin_{k}_{Path(y['path']).name}"
            cp.parent.mkdir()
            cp.write_bytes(src)
            y_orig = entry_spec(y)
            y_copy = firewall.load_strategy(cp, y.get("class"), y.get("params") or {}, name=y["name"])
            for role in (SELLER, BUYER):
                logs = []
                for ys_ in (y_orig, y_copy):
                    r = (play_matches(xs, ys_, config, n, seed, record=True) if role == SELLER
                         else play_matches(ys_, xs, config, n, seed, record=True))
                    logs.append(firewall.action_log_hash(r, role))
                if logs[0] != logs[1]:
                    problems.append(f"{x['name']} as {role} vs {y['name']}: moves differ against a byte-identical "
                                    "copy loaded under another module name and path")
    return {"passed": not problems, "pairs": len(list(ys)), "problems": problems}


def _elig_task(i):
    c = context()
    e = c["new"][i]
    el = eligibility(e, c["probes"], c["root"], c["config"])
    kin = kin_check(e, c["kin_ys"][e["name"]], c["config"], N_KIN, c["kin_seed"])
    return {"name": e["name"], "firewall": el, "kin": kin, "passed": bool(el["passed"] and kin["passed"])}


# ---------------------------------------------------------------------------
# Behavioral fingerprints (design section 3)
# ---------------------------------------------------------------------------
def fingerprint(spec, probes, config=E2, n: int = FP_N, seed: int = FP_SEED) -> dict:
    """``spec``'s own actions against every probe, both roles, n matches on the fixed seed: ``kind`` (int8:
    -1 not moved, 0 offer, 1 accept, 2 walk) and ``price`` (int16), shape [probes, 2 roles, n, T/2 + 1]
    own-turn slots (seller turns 0, 2, ..., T; buyer turns 1, ..., T-1 plus a padding slot)."""
    S = config.T // 2 + 1
    P = len(probes)
    kind = np.full((P, 2, n, S), -1, np.int8)
    price = np.zeros((P, 2, n, S), np.int16)
    for p, opp in enumerate(probes):
        for r, role in enumerate((SELLER, BUYER)):
            res = (play_matches(spec, opp, config, n, seed, record=True) if role == SELLER
                   else play_matches(opp, spec, config, n, seed, record=True))
            log = res.seller_log if role == SELLER else res.buyer_log
            turns = list(range(0, config.T + 1, 2)) if role == SELLER else list(range(1, config.T, 2))
            mv = log.moved[:, 0, turns]
            kd = np.where(mv, log.kind[:, 0, turns], -1)
            kind[p, r, :, :len(turns)] = np.clip(kd, -1, 3)
            price[p, r, :, :len(turns)] = np.where(mv & (kd == OFFER), log.price[:, 0, turns], 0)
    return {"kind": kind, "price": price}


def fp_distance(a: dict, b: dict, config=E2) -> float:
    """Mean over own-turn slots where at least one of the two moved: |offer difference| when both offered,
    0 when both took the same non-offer action, else the gap penalty (FP_GAP_PENALTY x price range). Price
    points."""
    ka, kb = a["kind"], b["kind"]
    moved = (ka != -1) | (kb != -1)
    both = (ka == OFFER) & (kb == OFFER)
    same = (ka == kb) & ~both
    pen = FP_GAP_PENALTY * (config.price_max - config.price_min)
    d = np.where(both, np.abs(a["price"].astype(np.float64) - b["price"]), np.where(same, 0.0, pen))
    m = int(moved.sum())
    return float(d[moved].sum() / m) if m else 0.0


def distance_matrix(fps: list, config=E2) -> np.ndarray:
    k = len(fps)
    D = np.zeros((k, k))
    for i in range(k):
        for j in range(i + 1, k):
            D[i, j] = D[j, i] = fp_distance(fps[i], fps[j], config)
    return D


def calibrate_dmin(probes, config=E2, n: int = FP_N, seed: int = FP_SEED, percentile: float = DMIN_PERCENTILE,
                   fps=None) -> dict:
    """D_min = the ``percentile`` (25th) of between-family distances among the probes' own fingerprints."""
    fps = [fingerprint(p, probes, config, n, seed) for p in probes] if fps is None else fps
    fam = [_probe_family(p) for p in probes]
    D = distance_matrix(fps, config)
    between = [D[i, j] for i in range(len(probes)) for j in range(i + 1, len(probes)) if fam[i] != fam[j]]
    if not between:
        raise ValueError("D_min needs probes from at least two families")
    return {"D_min": float(np.percentile(between, percentile)), "percentile": percentile, "pairs": len(between),
            "families": sorted(set(fam)), "median_between": float(np.median(between))}


def clusters(D: np.ndarray, threshold: float) -> list:
    """Single-linkage groups: entries joined by chains of pairs closer than ``threshold``. Returns a cluster
    label per entry (labels numbered by first appearance)."""
    k = D.shape[0]
    parent = list(range(k))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(k):
        for j in range(i + 1, k):
            if D[i, j] < threshold:
                parent[find(j)] = find(i)
    labels, out = {}, []
    for i in range(k):
        out.append(labels.setdefault(find(i), len(labels)))
    return out


def novelty_check(fp, refs: dict, dmin: float, config=E2) -> dict:
    """The novelty rule: distance >= D_min from every reference fingerprint (``{name: fp}``)."""
    d = {nm: fp_distance(fp, r, config) for nm, r in refs.items()}
    nearest = min(d, key=d.get) if d else None
    return {"passed": all(v >= dmin for v in d.values()), "D_min": dmin, "distances": d, "nearest": nearest,
            "min_distance": d[nearest] if nearest else None}


class _FPCache:
    def __init__(self, root, probes, probe_id, config):
        self.dir = Path(root) / "fingerprints" / probe_id[:16] if root is not None else None
        self.probes, self.config, self.mem = probes, config, {}

    def get(self, e: dict, spec=None):
        key = e["identity"]
        if key in self.mem:
            return self.mem[key]
        f = self.dir / f"{key}.npz" if self.dir is not None else None
        if f is not None and f.exists():
            z = np.load(f)
            fp = {"kind": z["kind"], "price": z["price"]}
        else:
            fp = fingerprint(spec or entry_spec(e), self.probes, self.config)
            if f is not None:
                f.parent.mkdir(parents=True, exist_ok=True)
                tmp = f.with_name(f.stem + f".tmp{os.getpid()}.npz")
                np.savez_compressed(tmp, **fp)
                os.replace(tmp, f)
        self.mem[key] = fp
        return fp


def _fp_task(i):
    c = context()
    e = c["ents"][i]
    return fingerprint(entry_spec(e), c["probes"], c["config"])


def _diversity(ents, fpc, dmin, lc, config) -> dict:
    """Mean pairwise fingerprint distance overall, between islands and within each island; clusters at D_min."""
    N = len(ents)
    fps = [fpc.get(e) for e in ents]
    Dm = distance_matrix(fps, config)
    isl_of = [e["island"] for e in ents]

    def mean_pairs(sel):
        v = [Dm[i, j] for i in range(N) for j in range(i + 1, N) if sel(i, j)]
        return float(np.mean(v)) if v else None
    lab = clusters(Dm, dmin) if N else []
    return {"n": N, "mean_distance_all": mean_pairs(lambda i, j: True),
            "mean_distance_between_islands": mean_pairs(lambda i, j: isl_of[i] != isl_of[j]),
            "mean_distance_within": {isl: mean_pairs(lambda i, j, s=isl: isl_of[i] == s == isl_of[j])
                                     for isl in sorted(lc.islands)},
            "n_clusters": len(set(lab)),
            "n_clusters_island": {isl: len({lab[i] for i in range(N) if isl_of[i] == isl}) for isl in sorted(lc.islands)},
            "cluster_of": {ents[i]["name"]: lab[i] for i in range(N)}}


def _battery_games(n_probes: int) -> int:
    """Games one E2 eligibility battery plays (firewall.check_strategy with this module's settings): per
    pairing 4 runs (record, two replays, seed replay); determinism reps; subprocess runs; speed."""
    fw_opps = len(firewall.default_opponents(False)) + n_probes + 1         # + self-play
    prod = sum(m * (n_probes + 1) * 2 * 4 for m in FW_PRODUCTION_SIZES)
    det = 2 * FW_N * 2 + sum(m * 2 * 2 for m in FW_PRODUCTION_SIZES) + FW_N
    sub = sum(m * 2 * 3 for m in FW_PRODUCTION_SIZES)                       # local + 2 hash seeds
    return int(fw_opps * 2 * FW_N * 4 + prod + det + sub + 3 * 2 * 10_000)


def _kin_pair_task(i):
    c = context()
    d, a = c["pairs"][i]
    r1 = kin_check(d, [a], c["config"], N_KIN, c["seed"])
    r2 = kin_check(a, [d], c["config"], N_KIN, c["seed"])
    return {"passed": r1["passed"] and r2["passed"], "problems": r1["problems"] + r2["problems"]}


# ---------------------------------------------------------------------------
# Scoring tasks
# ---------------------------------------------------------------------------
def _top(per: dict, names, k):
    return sorted(names, key=lambda a: (-per[a]["own"], a))[:k]


def _score_task(i):
    c = context()
    spec, cfg, sd = c["cands"][i], c["config"], c["seeds"]
    pool = score2.pool_value(spec, c["pool"], cfg, c["n_pool"], sd["pool"])
    atts = c["attackers"]
    own = {nm for nm, ag in c["att_agent"].items() if ag == c["cand_agent"][i]}
    usable = [a for a in atts if a not in own]
    scr = score2.adversarial_value(spec, [atts[a] for a in usable], cfg, c["n_screen"], sd["screen"], exclude=own)
    per = scr["per_attacker"]
    top_all = _top(per, usable, c["top_k"])
    top_fix = _top(per, c["fixed_names"], c["top_k"])
    adv = score2.adversarial_value(spec, [atts[a] for a in top_all], cfg, c["n_top"], sd["top"], exclude=own)
    adv_fix = score2.adversarial_value(spec, [atts[a] for a in top_fix], cfg, c["n_top"], sd["top"])
    return {"pool": pool, "screen": per, "adv": adv, "adv_fixed": adv_fix, "excluded_own": sorted(own),
            "n_attackers": len(usable)}


def _pair_task(t):
    c = context()
    i, j, which, seed = t
    S = c[which]
    r = score2.pair_shares(S[i], S[j], c["config"], c["n"], seed)
    from .score2 import _se
    return {"i": i, "j": j, "a": float(r["a"].mean()), "a_se": _se(r["a"]), "b": float(r["b"].mean()),
            "b_se": _se(r["b"]), "a_seller": r["a_seller"], "a_buyer": r["a_buyer"], "deal_rate": r["deal_rate"],
            "diff_se": _se(r["a"] - r["b"])}


def _odev_task(i):
    from .oracle import dev_challenger
    c = context()
    spec = c["leaders"][i]
    r = dev_challenger(spec, config=c["config"], n=ODEV_N, budget_games=c["budget"], seed=c["seeds"][i],
                       reeval_n=ODEV_REEVAL_N, processes=1)
    fr = r.fresh
    return {"S_adv_odev": float(share_pct(fr.u_d, c["config"])), "S_adv_odev_se": float(share_pct(fr.se_d, c["config"])),
            "odev_own": float(share_pct(fr.u_c, c["config"])), "evals_per_role": r.evals, "n": r.n,
            "budget_games": c["budget"], "reeval_n": ODEV_REEVAL_N}


def _public_game(res, i: int, role: str, opp: str) -> dict:
    T = res.config.T
    end_t = int(res.end_turn[i, 0])
    offers = []
    for t in range(min(end_t + 1, T)):
        p = int(res.offers[i, 0, t])
        if p == NO_PRICE:
            break
        offers.append(p)
    from .core import END_NAMES
    return {"role": role, "opp": opp, "offers": offers, "end": END_NAMES[int(res.end_reason[i, 0])], "t_end": end_t,
            "price": int(res.price[i, 0]) if res.deal[i, 0] else None,
            "reveal": {"cost": float(res.costs[i, 0]), "value": float(res.values[i, 0])}}


def _replay_task(t):
    c = context()
    i, j, which_j = t
    x, o = c["cands"][i], c[which_j][j]
    rs = play_matches(x, o, c["config"], REPLAY_GAMES, c["seed"], record=True)
    rb = play_matches(o, x, c["config"], REPLAY_GAMES, c["seed"], record=True)
    games = [_public_game(rs, k, "seller", o.name) for k in range(REPLAY_GAMES)]
    games += [_public_game(rb, k, "buyer", o.name) for k in range(REPLAY_GAMES)]
    return {"entry": x.name, "opponent": o.name, "games": games}


# ---------------------------------------------------------------------------
# The close
# ---------------------------------------------------------------------------
def _prev_close(root, g):
    p = gen_dir(root, g) / "close" / "results.json"
    return json.loads(p.read_text()) if p.exists() else None


def _stats(vals) -> dict:
    v = [x for x in vals if x is not None]
    if not v:
        return {"n": 0, "best": None, "median": None}
    return {"n": len(v), "best": float(max(v)), "median": float(np.median(v))}


def results_digest(results: dict) -> str:
    return _sha256_bytes(_canon(_clean(results)).encode())


def close_generation(root, g: int, seed: int, odev_seed: int | None = None, *, processes: int = 2,
                     config=E2, out_dir=None, write: bool = True, update_shared: bool = True,
                     n_pool: int = N_POOL, n_league: int = N_LEAGUE, n_screen: int = N_SCREEN, n_top: int = N_TOP,
                     top_k: int = TOP_K, n_hof: int = N_HOF, odev_budget: int = ODEV_BUDGET, odev: bool = True,
                     ledgers: dict | None = None, pool=None, probes=None, suite=None, progress: bool = False) -> dict:
    """Close generation ``g`` with the secret ``seed`` (and ``odev_seed``; default derived from ``seed``).
    Writes ``gen_<g>/close/`` (refuses to overwrite) unless ``write=False``; ``out_dir`` redirects the output
    (verification). ``update_shared`` updates learning.json, hall_of_fame.json and schedule.json."""
    t_start = time.time()
    started = _now()
    timing, games = {}, {}
    root = Path(root)
    g, seed = int(g), int(seed)
    odev_seed = derive(seed, _TAG["odev"]) if odev_seed is None else int(odev_seed)
    out = Path(out_dir) if out_dir is not None else gen_dir(root, g) / "close"
    if write and out.exists():
        raise FileExistsError(f"{out} exists: a close is never overwritten")
    lc = LeagueConfig.load(root)
    sub = {k: derive(seed, v) for k, v in _TAG.items() if k != "odev"}

    def log(msg):
        if progress:
            print(f"[league g={g} {time.time() - t_start:7.1f}s] {msg}", file=sys.stderr, flush=True)

    # -- opponent sets ---------------------------------------------------------------------------
    t0 = time.time()
    if probes is None:
        probes, probe_src = probe_specs(lc.probes, config)
    else:
        probe_src = "argument"
    if suite is None:
        suite, suite_src = fixed_suite(lc.fixed_suite, config)
    else:
        suite_src = "argument"
    if pool is None:
        pool, pool_src = pool_members(lc.pool, config)
    else:
        pool_src = "argument"
    pool = [_as_member(m) for m in pool]
    probe_id = _set_id(probes, config, [FP_N, FP_SEED])
    timing["opponent_sets"] = time.time() - t0

    # -- entries ---------------------------------------------------------------------------------
    prev = _prev_close(root, g - 1) if g > 0 else None
    ents = read_entries(root, g)
    rejected = []
    counts = {}
    kept = []
    for e in ents:
        if e["agent"] not in lc.agents:
            rejected.append({"name": e["name"], "reason": "agent not in league.json"})
            continue
        if e["island"] != lc.island_of(e["agent"]):
            rejected.append({"name": e["name"], "reason": "island does not match league.json"})
            continue
        k = (e["agent"], e["slot"])
        counts[k] = counts.get(k, 0) + 1
        if counts[k] > int(lc.limits.get(e["slot"], 0)):
            rejected.append({"name": e["name"], "reason": f"over the {e['slot']} slot limit"})
            continue
        kept.append(e)
    new_cands = [e for e in kept if e["slot"] in ("main", "explore")]
    new_atts = [e for e in kept if e["slot"] == "attack"]
    # carry-over: an agent with no new candidate keeps its candidates of the previous close
    carried = []
    if prev:
        have = {e["agent"] for e in new_cands}
        for p in prev["candidates"]:
            if p["agent"] not in have and p["agent"] in lc.agents:
                carried.append(dict(_entry_from_public(root, p), carried_over=True))
    # attackers of earlier generations that were eligible at their close
    old_atts = [_entry_from_public(root, a) for a in (prev or {}).get("attacker_entries", [])]

    # -- eligibility (new entries) ----------------------------------------------------------------
    t0 = time.time()
    new = new_cands + new_atts
    pool_k = new_cands + carried + new_atts + old_atts
    kin_ys = {e["name"]: [y for y in pool_k if y["island"] == e["island"]] for e in new}
    log(f"eligibility of {len(new)} new entries")
    el = fork_map(_elig_task, range(len(new)), dict(new=new, probes=probes, root=str(root), config=config,
                                                    kin_ys=kin_ys, kin_seed=sub["kin"]), processes)
    elig = {r["name"]: r for r in el}
    for r in el:                       # cache hits must not change results.json (determinism)
        r["firewall"].pop("cached", None)
    # games are attributed deterministically to the close (whether or not a cache served them)
    games["eligibility"] = len(el) * _battery_games(len(probes))
    games["kin"] = sum(len(kin_ys[e["name"]]) * 2 * 2 * N_KIN for e in new)
    for e in new:
        if not elig[e["name"]]["passed"]:
            fails = [c["name"] for c in elig[e["name"]]["firewall"]["checks"] if not c["passed"]]
            if not elig[e["name"]]["kin"]["passed"]:
                fails.append("kin_recognition")
            rejected.append({"name": e["name"], "reason": "eligibility failed: " + ", ".join(fails)})
    new_cands = [e for e in new_cands if elig[e["name"]]["passed"]]
    new_atts = [e for e in new_atts if elig[e["name"]]["passed"]]
    timing["eligibility"] = time.time() - t0

    # -- fingerprints, D_min, novelty -------------------------------------------------------------
    t0 = time.time()
    fpc = _FPCache(root if write or out_dir is None else None, probes, probe_id, config)
    dmin_file = root / "fingerprints" / probe_id[:16] / "dmin.json"
    if dmin_file.exists():
        dmin = json.loads(dmin_file.read_text())
    else:
        dmin = calibrate_dmin(probes, config)
        dmin["probe_set_id"], dmin["probe_source"] = probe_id, probe_src
        if write:
            _write_json(dmin_file, dmin)
    D_min = dmin["D_min"]
    earlier = []                       # every earlier main/explore entry (novelty references)
    for k in range(g):
        earlier += [e for e in read_entries(root, k) if e["slot"] in ("main", "explore")]
    prev_leaders = [_entry_from_public(root, v) for v in (prev or {}).get("island_leaders", {}).values()]
    need = {e["identity"]: e for e in new_cands + carried + earlier + prev_leaders}
    missing = [e for e in need.values() if e["identity"] not in fpc.mem and not (
        fpc.dir is not None and (fpc.dir / f"{e['identity']}.npz").exists())]
    games["fingerprints"] = (len(new) + (len(probes) if g == 0 else 0)) * len(probes) * 2 * FP_N
    for e, fp in zip(missing, fork_map(_fp_task, range(len(missing)),
                                       dict(ents=missing, probes=probes, config=config), processes)):
        fpc.mem[e["identity"]] = fp
        if fpc.dir is not None:
            fpc.dir.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(fpc.dir / f"{e['identity']}.npz", **fp)
    novelty = {}
    for e in [x for x in new_cands if x["slot"] == "explore"]:
        refs = {f"leader {p['name']}": fpc.get(p) for p in prev_leaders}
        refs.update({f"own {x['name']}": fpc.get(x) for x in earlier if x["agent"] == e["agent"]})
        refs.update({f"own {x['name']}": fpc.get(x) for x in new_cands
                     if x["agent"] == e["agent"] and x["slot"] == "main"})
        novelty[e["name"]] = novelty_check(fpc.get(e), refs, D_min, config)
        novelty[e["name"]]["passed_distance"] = novelty[e["name"]]["passed"]
        if not novelty[e["name"]]["passed"]:
            rejected.append({"name": e["name"], "reason": f"novelty rule failed (nearest {novelty[e['name']]['nearest']}"
                                                          f" at {novelty[e['name']]['min_distance']:.2f} < D_min "
                                                          f"{D_min:.2f})"})
    cands = [e for e in new_cands if e["slot"] != "explore" or novelty[e["name"]]["passed"]] + carried
    cands.sort(key=lambda e: e["name"])
    att_entries = sorted(old_atts + new_atts, key=lambda e: e["name"])
    timing["fingerprints"] = time.time() - t0
    if not cands:
        raise ValueError(f"generation {g}: no eligible candidates")

    # -- scores ----------------------------------------------------------------------------------
    t0 = time.time()
    cspecs = [entry_spec(e) for e in cands]
    attackers = {s.name: s for s in suite}
    fixed_names = [s.name for s in suite]
    for e in att_entries:
        attackers[e["name"]] = entry_spec(e)
    log(f"scoring {len(cands)} candidates vs {len(pool)} pool members and {len(attackers)} attackers")
    sc = fork_map(_score_task, range(len(cands)),
                  dict(cands=cspecs, pool=pool, attackers=attackers, fixed_names=fixed_names, config=config,
                       att_agent={e["name"]: e["agent"] for e in att_entries}, cand_agent=[e["agent"] for e in cands],
                       seeds=sub, n_pool=n_pool, n_screen=n_screen, n_top=n_top, top_k=top_k), processes)
    games["pool"] = len(cands) * len(pool) * 2 * n_pool
    games["attack_screen"] = sum(r["n_attackers"] for r in sc) * 2 * n_screen
    games["attack_top"] = len(cands) * 2 * top_k * 2 * n_top
    rows = []
    for e, r in zip(cands, sc):
        p, a, af = r["pool"], r["adv"], r["adv_fixed"]
        rows.append({"name": e["name"], "agent": e["agent"], "island": e["island"], "slot": e["slot"],
                     "generation": e["generation"], "carried_over": bool(e.get("carried_over")),
                     "S2": 0.5 * p["U"] + 0.5 * a["S_adv"], "U": p["U"], "U_se": p.get("U_se"),
                     "S_adv": a["S_adv"], "S_adv_se": a.get("S_adv_se"), "cstar": a["cstar"],
                     "cstar_roles": a.get("cstar_roles") or {"seller": a["cstar"], "buyer": a["cstar"]},
                     "S_adv_no_tie": a.get("S_adv_no_tie"), "cstar_no_tie": a.get("cstar_no_tie"),
                     "S2_no_tie": (0.5 * p["U"] + 0.5 * a["S_adv_no_tie"]) if a.get("S_adv_no_tie") is not None
                     else None, "own_attackers_excluded": r["excluded_own"],
                     "S_adv_fixed": af["S_adv"], "cstar_fixed": af["cstar"],
                     "per_stratum": p["per_stratum"], "per_cluster": p["per_cluster"],
                     "worst_stratum": min(p["per_stratum"].values()) if p["per_stratum"] else None,
                     "deal_rate": p["deal_rate"], "efficiency": p["efficiency"], "mean_round": p["mean_round"],
                     "top_attackers": a["per_attacker"], "screen": r["screen"]})
    # kin screen of (d, c*) whenever c*(d) is a same-island attacker entry (both directions)
    ent_by = {e["name"]: e for e in att_entries}
    # c* is chosen per role (score2): screen every distinct per-role c* that is a same-island attacker entry
    kpairs = [(k, nm) for k in range(len(rows)) for nm in sorted(set(rows[k]["cstar_roles"].values()))
              if nm in ent_by and ent_by[nm]["island"] == cands[k]["island"]]
    kres = fork_map(_kin_pair_task, range(len(kpairs)), dict(pairs=[(cands[k], ent_by[a]) for k, a in kpairs],
                                                             config=config, seed=sub["kin"]), processes)
    games["kin_cstar"] = len(kpairs) * 2 * 2 * 2 * N_KIN
    cstar_kin, drop = {}, set()
    for (k, a), r in zip(kpairs, kres):
        key = cands[k]["name"] if cands[k]["name"] not in cstar_kin else f"{cands[k]['name']}|{a}"
        cstar_kin[key] = dict(r, cstar=a)
        if not r["passed"]:
            drop.add(k)
            rejected.append({"name": cands[k]["name"], "reason": f"kin recognition with its c* {a}"})
    # novelty, part 2: S2 >= the island median S2 at this close minus NOVELTY_S2_MARGIN
    for k, r in enumerate(rows):
        nm = r["name"]
        if nm in novelty and k not in drop and not cands[k].get("carried_over"):
            isl = [rows[j]["S2"] for j in range(len(rows)) if rows[j]["island"] == r["island"] and j not in drop]
            floor = float(np.median(isl)) - NOVELTY_S2_MARGIN
            novelty[nm].update(S2=r["S2"], S2_floor=floor, passed_S2=bool(r["S2"] >= floor))
            novelty[nm]["passed"] = bool(novelty[nm]["passed_distance"] and r["S2"] >= floor)
            if not novelty[nm]["passed"]:
                drop.add(k)
                rejected.append({"name": nm, "reason": f"novelty rule failed (S2 {r['S2']:.1f} < island median - "
                                                       f"{NOVELTY_S2_MARGIN:g} = {floor:.1f})"})
    keep = [k for k in range(len(rows)) if k not in drop]
    cands, cspecs, rows = [cands[k] for k in keep], [cspecs[k] for k in keep], [rows[k] for k in keep]
    if not cands:
        raise ValueError(f"generation {g}: no candidates left after the kin and novelty screens")
    order = sorted(range(len(rows)), key=lambda i: (-rows[i]["S2"], rows[i]["name"]))
    for rk, i in enumerate(order, 1):
        rows[i]["rank"] = rk
    timing["scores"] = time.time() - t0

    # -- league matrix ---------------------------------------------------------------------------
    t0 = time.time()
    N = len(cands)
    tasks = [(i, j, "cands", sub["league"]) for i in range(N) for j in range(i, N)]
    lm = fork_map(_pair_task, tasks, dict(cands=cspecs, config=config, n=n_league), processes)
    games["league_matrix"] = len(tasks) * 2 * n_league
    M = [[None] * N for _ in range(N)]
    for r in lm:
        i, j = r["i"], r["j"]
        M[i][j] = {"share": r["a"], "se": r["a_se"], "as_seller": r["a_seller"], "as_buyer": r["a_buyer"],
                   "deal_rate": r["deal_rate"]}
        if i != j:
            M[j][i] = {"share": r["b"], "se": r["b_se"], "deal_rate": r["deal_rate"]}
    timing["league_matrix"] = time.time() - t0

    # -- leaders, bounty, hall of fame, O_dev ------------------------------------------------------
    t0 = time.time()
    leaders = {}
    for isl in sorted(lc.islands):
        idx = [i for i in order if rows[i]["island"] == isl]
        if idx:
            leaders[isl] = cands[idx[0]]
    top3 = [order[k] for k in range(min(3, N))]
    anames = list(attackers)
    # (attacker a, leader l): attacker plays the leader
    bctx = dict(config=config, n=n_top, both=[attackers[nm] for nm in anames] + [cspecs[i] for i in top3])
    A = len(anames)
    btasks = [(a, A + l, "both", sub["bounty"]) for a in range(A) for l in range(len(top3))]
    bres = fork_map(_pair_task, btasks, bctx, processes)
    games["bounty"] = len(btasks) * 2 * n_top
    own = {(r["i"], r["j"] - A): r for r in bres}
    bounty = {"leaders": [cands[i]["name"] for i in top3], "best_fixed": {}, "attackers": []}
    for l, li in enumerate(top3):
        best = max(fixed_names, key=lambda nm: (own[(anames.index(nm), l)]["a"], nm))
        bounty["best_fixed"][cands[li]["name"]] = {"attacker": best, "share": own[(anames.index(best), l)]["a"]}
    for a, nm in enumerate(anames):
        if nm in fixed_names:
            continue
        rec = {"attacker": nm, "agent": nm.split("/")[1], "per_leader": {}}
        for l, li in enumerate(top3):
            ln = cands[li]["name"]
            rec["per_leader"][ln] = {"share": own[(a, l)]["a"], "se": own[(a, l)]["a_se"],
                                     "bounty": own[(a, l)]["a"] - bounty["best_fixed"][ln]["share"]}
        rec["mean_bounty"] = float(np.mean([v["bounty"] for v in rec["per_leader"].values()]))
        bounty["attackers"].append(rec)
    bounty["attackers"].sort(key=lambda r: (-r["mean_bounty"], r["attacker"]))

    past = []
    for k in range(g):
        pc = _prev_close(root, k)
        for isl, p in sorted((pc or {}).get("island_leaders", {}).items()):
            if all(p["identity"] != q["identity"] for q in past):
                past.append(dict(p, leader_generation=k, leader_island=isl))
    new_l = list(leaders.items())
    hof = []
    if past:
        hspecs = [entry_spec(e) for _, e in new_l] + [entry_spec(_entry_from_public(root, p)) for p in past]
        L = len(new_l)
        htasks = [(i, L + j, "both", sub["hof"]) for i in range(L) for j in range(len(past))]
        games["hall_of_fame"] = len(htasks) * 2 * n_hof
        for r in fork_map(_pair_task, htasks, dict(config=config, n=n_hof, both=hspecs), processes):
            isl, e = new_l[r["i"]]
            p = past[r["j"] - L]
            hof.append({"new_leader": e["name"], "island": isl, "past_leader": p["name"],
                        "past_generation": p["leader_generation"], "past_island": p["leader_island"],
                        "share": r["a"], "past_share": r["b"], "diff": r["a"] - r["b"], "diff_se": r["diff_se"]})
    timing["bounty_hof"] = time.time() - t0
    t0 = time.time()
    odev_res = {}
    if odev and leaders:
        isls = sorted(leaders)
        lspecs = [cspecs[cands.index(leaders[i])] for i in isls]
        rr = fork_map(_odev_task, range(len(isls)), dict(leaders=lspecs, config=config, budget=int(odev_budget),
                                                         seeds=[derive(odev_seed, k) for k in range(len(isls))]),
                      processes)
        odev_res = dict(zip(isls, rr))
        games["odev"] = sum(2 * r["evals_per_role"] * ODEV_N + 2 * ODEV_REEVAL_N for r in rr)
    timing["odev"] = time.time() - t0

    # -- replays --------------------------------------------------------------------------------
    t0 = time.time()
    from .oracle import role_split_spec
    cstar_specs = [attackers[r["cstar_roles"]["seller"]] if r["cstar_roles"]["seller"] == r["cstar_roles"]["buyer"]
                   else role_split_spec(attackers[r["cstar_roles"]["seller"]], attackers[r["cstar_roles"]["buyer"]],
                                        r["cstar"]) for r in rows]      # c* per role (attacker's role)
    rt = [(i, j, "cands") for i in range(N) for j in range(N) if j != i]
    rt += [(i, i, "cstars") for i in range(N)]
    replays = fork_map(_replay_task, rt, dict(cands=cspecs, cstars=cstar_specs, config=config, seed=sub["replay"]),
                       processes)
    timing["replays"] = time.time() - t0
    games["replays"] = len(rt) * 2 * REPLAY_GAMES

    # -- diversity and learning statistics --------------------------------------------------------
    main_e = [e for e in cands if e["slot"] == "main"]
    diversity = {"D_min": D_min, "linkage": "single linkage at distance D_min",
                 "main": _diversity(main_e, fpc, D_min, lc, config),
                 "all": _diversity(cands + att_entries, fpc, D_min, lc, config)}
    n_expl = sum(1 for nm in novelty)
    n_pass = sum(1 for v in novelty.values() if v["passed"])

    def group(sel):
        rs = [r for r in rows if sel(r)]
        return {"S2": _stats([r["S2"] for r in rs]), "U": _stats([r["U"] for r in rs]),
                "S_adv": _stats([r["S_adv"] for r in rs]), "S_adv_fixed": _stats([r["S_adv_fixed"] for r in rs])}
    learning = {
        "generation": g,
        "overall": group(lambda r: True),
        "islands": {isl: group(lambda r, s=isl: r["island"] == s) for isl in sorted(lc.islands)},
        "leaders": {isl: {"name": e["name"], **{k: rows[cands.index(e)][k] for k in
                                               ("S2", "U", "S_adv", "S_adv_fixed", "cstar")},
                          "odev": odev_res.get(isl)} for isl, e in leaders.items()},
        "diversity": {"D_min": D_min, **{k: {kk: vv for kk, vv in diversity[k].items() if kk != "cluster_of"}
                                         for k in ("main", "all")}},
        "novelty": {"submitted": n_expl, "passed": n_pass, "pass_rate": n_pass / n_expl if n_expl else None},
        "hall_of_fame": hof,
    }

    results = {
        "format": FORMAT, "generation": g, "config": dataclasses.asdict(config),
        "settings": {"n_pool": n_pool, "n_league": n_league, "n_screen": n_screen, "n_top": n_top, "top_k": top_k,
                     "n_hof": n_hof, "odev_budget": int(odev_budget) if odev else None, "fp_n": FP_N,
                     "fp_seed": FP_SEED, "fp_gap_penalty": FP_GAP_PENALTY, "unit": "share of the pie (%)"},
        "sources": {"probes": probe_src, "fixed_suite": suite_src, "pool": pool_src,
                    "score2_temporary": bool(getattr(score2, "TEMPORARY", False))},
        "probe_set_id": probe_id, "D_min": dmin,
        "pool": [{"stratum": s, "cluster": c, "name": sp.name} for s, c, sp in pool],
        "fixed_suite": fixed_names,
        "candidates": [_public_entry(e) | {"carried_over": bool(e.get("carried_over"))} for e in cands],
        "attacker_entries": [_public_entry(e) for e in att_entries],
        "rejected": rejected, "eligibility": elig, "novelty": novelty,
        "scores": rows, "island_leaders": {isl: _public_entry(e) for isl, e in leaders.items()},
        "league_matrix": {"names": [e["name"] for e in cands], "n": n_league, "cells": M},
        "bounty": bounty, "hall_of_fame": hof, "odev": odev_res, "diversity": diversity, "learning": learning,
        "cstar_kin": cstar_kin, "close_games": dict(games, total=int(sum(games.values()))),
    }
    results = _clean(results)
    results["digest"] = results_digest(results)
    run = {"started_utc": started, "elapsed_seconds": round(time.time() - t_start, 2), "processes": processes,
           "timing_seconds": {k: round(v, 2) for k, v in timing.items()}}
    log(f"done: digest {results['digest'][:12]}, {run['elapsed_seconds']} s")
    if write:
        _write_close(root, out, results, run, replays, lc)
        if update_shared and out_dir is None:
            _update_shared(root, g, results, lc, ledgers)
    results["_run"] = run
    return results


def _write_close(root, out: Path, results, run, replays, lc) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + f".tmp-{os.getpid()}-{int(time.time() * 1e6)}")
    tmp.mkdir()
    try:
        _write_json(tmp / "results.json", results, indent=None)
        _write_json(tmp / "run.json", run)
        _write_json(tmp / "eligibility.json", {"eligibility": results["eligibility"], "rejected": results["rejected"],
                                               "novelty": results["novelty"]})
        _write_json(tmp / "league_matrix.json", results["league_matrix"])
        _write_json(tmp / "leaderboard.json", _leaderboard_json(results))
        (tmp / "leaderboard.md").write_text(leaderboard_md(results))
        rp = tmp / "replays"
        rp.mkdir()
        _write_json(rp / "league_pairings.json",
                    {"format": "offers[t] = public offer at turn t (seller on even turns); reveal = post-game private "
                               "values, for analysis only", "games_per_role": REPLAY_GAMES,
                     "pairings": [r for r in replays if r["opponent"] in results["league_matrix"]["names"]]})
        _write_json(rp / "vs_cstar.json", {"games_per_role": REPLAY_GAMES,
                                           "pairings": [r for r in replays
                                                        if r["opponent"] not in results["league_matrix"]["names"]]})
        # island code: every entry of the island up to this generation (never another island's)
        g = results["generation"]
        for isl in sorted(lc.islands):
            (tmp / f"island_{isl}" / "code").mkdir(parents=True)
        for k in range(g + 1):
            for e in read_entries(root, k):
                if e["island"] not in lc.islands:
                    continue
                dst = tmp / f"island_{e['island']}" / "code" / f"gen_{k:02d}" / e["agent"] / e["entry_id"]
                dst.mkdir(parents=True, exist_ok=True)
                shutil.copy2(e["path"], dst / e["file"])
                shutil.copy2(Path(e["path"]).parent / "entry.json", dst / "entry.json")
        # other-island attackers as black boxes: bytecode only (docstrings stripped), opaque file names
        att = [_entry_from_public(root, a) for a in results["attacker_entries"]]
        for isl in sorted(lc.islands):
            reg = []
            bdir = tmp / f"island_{isl}" / "black_box"
            bdir.mkdir(parents=True)
            for e in att:
                if e["island"] == isl:
                    continue
                opaque = _sha256_bytes((e["identity"] + e["name"]).encode())[:16]
                py_compile.compile(e["path"], cfile=str(bdir / f"{opaque}.pyc"), doraise=True, optimize=2)
                reg.append({"name": e["name"], "file": f"{opaque}.pyc", "class": e.get("class"),
                            "params": e.get("params") or {}})
            _write_json(bdir / "black_box.json", {"note": "other-island attacker entries, bytecode only; load with "
                                                          "negotiation.league.load_black_box", "attackers": reg})
        if out.exists():
            raise FileExistsError(f"{out} exists")
        os.rename(tmp, out)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def _update_shared(root, g, results, lc, ledgers=None) -> None:
    root = Path(root)
    lp = root / "learning.json"
    rec = dict(results["learning"], digest=results["digest"])
    data = json.loads(lp.read_text()) if lp.exists() else {"format": FORMAT, "generations": []}
    old = [r for r in data["generations"] if r["generation"] == g]
    if old and old[0]["digest"] != rec["digest"]:
        raise ValueError(f"learning.json already holds generation {g} with another digest")
    if not old:
        data["generations"].append(rec)
        data["generations"].sort(key=lambda r: r["generation"])
        _write_json(lp, data)
    hof = []
    for k in range(g + 1):
        pc = _prev_close(root, k)
        for isl, p in sorted((pc or {}).get("island_leaders", {}).items()):
            row = next(r for r in pc["scores"] if r["name"] == p["name"])
            hof.append({"generation": k, "island": isl, "name": p["name"], "S2": row["S2"], "U": row["U"],
                        "S_adv": row["S_adv"], "identity": p["identity"]})
    _write_json(root / "hall_of_fame.json", {"leaders": hof, "matches": {
        f"gen_{k:02d}": (_prev_close(root, k) or {}).get("hall_of_fame", []) for k in range(g + 1)}})
    led = dict(lc.ledgers or {})
    led.update(ledgers or {})
    if led:
        write_schedule(root, led)


# ---------------------------------------------------------------------------
# Spend per agent (amendment A3)
# ---------------------------------------------------------------------------
def write_schedule(root, ledgers: dict) -> dict:
    """``schedule.json``: games each agent's ledger charged per generation (iteration 1's rule,
    ``control.ledger_spend_by_generation``: an entry belongs to generation g if it precedes close g's start
    and follows close g-1's), the largest single-agent spend, the league total and the control lineage
    budget max(largest single-agent spend, league total / 4) + close_games / 4 (amendment A3 and the protocol
    review: ``close_games`` = the games close g itself played, ``results.json`` ``close_games``)."""
    from .control import ledger_spend_by_generation
    root = Path(root)
    starts, g = [], 0
    while (gen_dir(root, g) / "close" / "run.json").exists():
        starts.append(json.loads((gen_dir(root, g) / "close" / "run.json").read_text())["started_utc"])
        g += 1
    from .control import _ts
    st = [_ts(s) for s in starts]
    per, unassigned = {}, {}
    for a, p in sorted(ledgers.items()):
        p = Path(p) if Path(p).is_absolute() else root / p
        r = ledger_spend_by_generation(p, st, "dev") if p.exists() else {"per_generation": [0] * len(st),
                                                                          "unassigned_games": 0}
        per[a], unassigned[a] = r["per_generation"], r["unassigned_games"]
    lc = LeagueConfig.load(root)
    gens = []
    for k in range(len(st)):
        spend = {a: int(per[a][k]) for a in per}
        mx = max(spend.values(), default=0)
        tot = int(sum(spend.values()))
        cr = _prev_close(root, k) or {}
        cg = int((cr.get("close_games") or {}).get("total", 0))
        gens.append({"generation": k, "close_started_utc": starts[k], "per_agent": spend, "max_single_agent": mx,
                     "league_total": tot, "close_games": cg,
                     "control_lineage_budget": int(max(mx, math.ceil(tot / 4)) + math.ceil(cg / 4)),
                     "over_budget": sorted(a for a, v in spend.items() if v > lc.budget_games_per_generation)})
    out = {"format": FORMAT, "rule": "generation g = ledger entries before close g starts (after close g-1); control "
                                     "lineage budget = max(largest single-agent spend, league total / 4) + close games / 4 (A3, review)",
           "budget_games_per_agent_per_generation": lc.budget_games_per_generation, "generations": gens,
           "unassigned_games_after_last_close": unassigned}
    _write_json(root / "schedule.json", out)
    return out


# ---------------------------------------------------------------------------
# Leaderboards
# ---------------------------------------------------------------------------
def _leaderboard_json(res: dict) -> dict:
    keep = ("rank", "name", "agent", "island", "slot", "generation", "carried_over", "S2", "U", "U_se", "S_adv",
            "S_adv_se", "cstar", "S_adv_no_tie", "S2_no_tie", "S_adv_fixed", "cstar_fixed", "per_stratum", "worst_stratum", "deal_rate",
            "efficiency", "mean_round")
    return {"generation": res["generation"], "unit": "share of the pie (%)",
            "rows": [{k: r.get(k) for k in keep} for r in sorted(res["scores"], key=lambda r: r["rank"])],
            "island_leaders": {k: v["name"] for k, v in res["island_leaders"].items()},
            "bounty": res["bounty"], "rejected": res["rejected"],
            "novelty": {k: {kk: v.get(kk) for kk in ("passed", "passed_distance", "nearest", "min_distance", "D_min",
                                                      "S2", "S2_floor")} for k, v in res["novelty"].items()},
            "diversity": res["learning"]["diversity"],
            "odev_island_leaders": {isl: {"S_adv_odev": v["S_adv_odev"], "S_adv_odev_se": v["S_adv_odev_se"]}
                                    for isl, v in res["odev"].items()}, "hall_of_fame": res["hall_of_fame"], "sources": res["sources"]}


def _f(x, d=1):
    return "-" if x is None else f"{x:.{d}f}"


def leaderboard_md(res: dict) -> str:
    s = res["settings"]
    L = [f"# League, generation {res['generation']}", "",
         "All numbers are **shares of the pie** (%): 50 means an even split of every deal. Each strategy plays "
         "both roles equally.", "",
         f"- **S2** = ½ U + ½ S_adv (the selection score).",
         f"- **U**: surplus against the development pool (4 groups weighted equally; n = {s['n_pool']:,} games per "
         "role per opponent).",
         f"- **S_adv**: what the strategy keeps against the attacker that earns the most for itself against it "
         f"(c*; every attacker screened at n = {s['n_screen']:,}, the top {s['top_k']} re-scored at "
         f"n = {s['n_top']:,}). **S_adv fixed** uses the fixed attacker suite only.",
         "- An entry's S_adv never counts attackers written by its own agent. **S_adv (no tie)** drops the "
         "0.5-point tie rule (c* = the attacker with the highest own share).",
         "- Deal rate, efficiency (both sides' surplus / pie) and the mean agreement round (1 to 5).", ""]
    if res["sources"].get("score2_temporary") or "MOCK" in str(res["sources"].get("pool")):
        L += [f"Note: sources: {res['sources']}.", ""]
    L += ["| rank | entry | island | slot | S2 | U | S_adv | c* | S_adv (no tie) | S_adv fixed | worst group | deal rate | "
          "efficiency | mean round |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(res["scores"], key=lambda r: r["rank"]):
        slot = r["slot"] + (" (carried over)" if r["carried_over"] else "")
        L.append(f"| {r['rank']} | {r['name']} | {r['island']} | {slot} | {_f(r['S2'])} | {_f(r['U'])} | "
                 f"{_f(r['S_adv'])} | {r['cstar']} | {_f(r.get('S_adv_no_tie'))} | {_f(r['S_adv_fixed'])} | {_f(r['worst_stratum'])} | "
                 f"{_f(r['deal_rate'], 2)} | {_f(r['efficiency'], 2)} | {_f(r['mean_round'], 2)} |")
    L += ["", "## Island leaders", ""]
    for isl, e in sorted(res["island_leaders"].items()):
        od = res["odev"].get(isl)
        L.append(f"- Island {isl}: **{e['name']}**" + (f"; against a fresh automated attacker (O_dev) it keeps "
                                                       f"{_f(od['S_adv_odev'])}%" if od else ""))
    b = res["bounty"]
    L += ["", "## Bounties", "",
          "An attacker's bounty is the share it takes from a top-3 leader minus what the best fixed-suite attacker "
          "takes from that leader. Positive means it beats the fixed suite.", ""]
    if b["attackers"]:
        L += ["| attacker | " + " | ".join(b["leaders"]) + " | mean bounty |", "|---|" + "---|" * (len(b["leaders"]) + 1)]
        for r in b["attackers"]:
            L.append(f"| {r['attacker']} | " + " | ".join(
                f"{_f(r['per_leader'][ln]['share'])} ({r['per_leader'][ln]['bounty']:+.1f})" for ln in b["leaders"])
                + f" | {r['mean_bounty']:+.1f} |")
    else:
        L.append("No attacker entries yet.")
    L += ["", "Best fixed-suite attacker per leader: " + "; ".join(
        f"{ln}: {v['attacker']} ({_f(v['share'])})" for ln, v in b["best_fixed"].items()) + "."]
    d = res["diversity"]
    L += ["", "## Diversity and novelty", "", f"D_min = {_f(d['D_min'], 2)} price points (behavioral distance)."]
    for k, lab in (("main", "main entries"), ("all", "all entries, attackers included")):
        x = d[k]
        L.append(f"- {lab}: mean distance {_f(x['mean_distance_all'], 2)}, between islands "
                 f"{_f(x['mean_distance_between_islands'], 2)}, within "
                 + ", ".join(f"{i} {_f(v, 2)}" for i, v in x["mean_distance_within"].items())
                 + f"; clusters at D_min: {x['n_clusters']}.")
    for nm, v in sorted(res["novelty"].items()):
        L.append(f"- Exploration entry {nm}: {'novel' if v['passed'] else 'NOT novel'} (nearest {v['nearest']} at "
                 f"{_f(v['min_distance'], 2)}; S2 {_f(v.get('S2'))} vs floor {_f(v.get('S2_floor'))}).")
    if res["hall_of_fame"]:
        L += ["", "## Hall of fame (new leaders against past leaders)", "",
              "| new leader | past leader (gen, island) | new share | past share |", "|---|---|---|---|"]
        for h in res["hall_of_fame"]:
            L.append(f"| {h['new_leader']} | {h['past_leader']} ({h['past_generation']}, {h['past_island']}) | "
                     f"{_f(h['share'])} | {_f(h['past_share'])} |")
    if res["rejected"]:
        L += ["", "## Not admitted", ""] + [f"- {r['name']}: {r['reason']}" for r in res["rejected"]]
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# Verification and publication
# ---------------------------------------------------------------------------
def verify_close(root, g: int, seed: int, odev_seed: int | None = None, processes: int = 2, **kw) -> dict:
    """Recompute close g with the same seeds into a temporary directory and compare digests."""
    stored = json.loads((gen_dir(root, g) / "close" / "results.json").read_text())
    res = close_generation(root, g, seed, odev_seed, processes=processes, write=False,
                           n_pool=stored["settings"]["n_pool"], n_league=stored["settings"]["n_league"],
                           n_screen=stored["settings"]["n_screen"], n_top=stored["settings"]["n_top"],
                           top_k=stored["settings"]["top_k"], n_hof=stored["settings"]["n_hof"],
                           odev=stored["settings"]["odev_budget"] is not None,
                           odev_budget=stored["settings"]["odev_budget"] or ODEV_BUDGET, **kw)
    return {"match": res["digest"] == stored["digest"], "stored": stored["digest"], "recomputed": res["digest"]}


PUBLIC_FILES = ("leaderboard.md", "leaderboard.json", "league_matrix.json")


def publish_island(root, g: int, island: str, dest) -> Path:
    """Copy what island ``island``'s agents may see after close g into ``dest``: the public results
    (leaderboards, matrix, replays) and that island's code only."""
    src = gen_dir(root, g) / "close"
    dest = Path(dest) / f"gen_{int(g):02d}"
    if dest.exists():
        raise FileExistsError(f"{dest} exists")
    dest.mkdir(parents=True)
    for f in PUBLIC_FILES:
        shutil.copy2(src / f, dest / f)
    shutil.copytree(src / "replays", dest / "replays")
    shutil.copytree(src / f"island_{island}" / "code", dest / "code")
    shutil.copytree(src / f"island_{island}" / "black_box", dest / "black_box")
    return dest


def load_black_box(directory) -> list:
    """StrategySpecs of the black-box attackers in ``directory`` (``black_box.json`` + ``.pyc`` files), for
    agents' harnesses: each spec's ``meta`` carries the .pyc path and sha256, so ``harness.spec_identity``
    keys ledger entries on it."""
    import functools
    import importlib.machinery
    import importlib.util
    d = Path(directory)
    out = []
    for r in json.loads((d / "black_box.json").read_text())["attackers"]:
        path = (d / r["file"]).resolve()
        raw = path.read_bytes()
        digest = _sha256_bytes(raw)
        modname = f"_league_black_box_{digest[:16]}"
        mod = sys.modules.get(modname)
        if mod is None:
            loader = importlib.machinery.SourcelessFileLoader(modname, str(path))
            spec = importlib.util.spec_from_loader(modname, loader)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[modname] = mod
            loader.exec_module(mod)
        if r.get("class"):
            cls = getattr(mod, r["class"])
        else:
            found = [o for o in vars(mod).values() if isinstance(o, type) and issubclass(o, Strategy)
                     and o is not Strategy and o.__module__ == modname]
            if len(found) != 1:
                raise ValueError(f"{path}: found {len(found)} Strategy subclasses")
            cls = found[0]
        params = dict(r.get("params") or {})
        fac = functools.partial(cls, **params) if params else cls
        out.append(StrategySpec(r["name"], fac, "black_box", {"source": str(path), "source_sha256": digest,
                                                              "class": cls.__name__, "params": params}))
    return out


# ---------------------------------------------------------------------------
# Mock league (timing; uses the mock template as fake entries)
# ---------------------------------------------------------------------------
def mock_league(root, generations: int = 2, seed: int = 1, processes: int = 2, pool_size: int = 80, **kw) -> list:
    """6 agents in islands I and II; each generation every agent submits 2 main, 1 explore and 2 attacker
    entries made from the mock template with random parameters; then the generation is closed."""
    rng = np.random.default_rng(seed)
    init_league(root, {"I": ["a1", "a2", "a3"], "II": ["a4", "a5", "a6"]})
    tpl = Path(__file__).with_name("league_mock_strategy.py")
    pool = mock_pool(pool_size)
    out = []
    for g in range(generations):
        for a in ("a1", "a2", "a3", "a4", "a5", "a6"):
            for slot, k in (("main", 2), ("explore", 1), ("attack", 2)):
                for j in range(k):
                    if slot == "attack":
                        p = {"psi": 0.3, "opening": 1.0, "hold": int(rng.integers(3, 5)), "margin": int(rng.integers(5, 30))}
                    elif slot == "explore":
                        p = {"psi": float(np.round(rng.uniform(3, 8), 2)), "opening": float(np.round(rng.uniform(0.1, 0.4), 2)),
                             "hold": 0, "margin": int(rng.integers(0, 5))}
                    else:
                        p = {"psi": float(np.round(rng.uniform(0.2, 2), 2)), "opening": float(np.round(rng.uniform(0.5, 1), 2)),
                             "hold": int(rng.integers(0, 3)), "margin": int(rng.integers(0, 15))}
                    add_entry(root, g, a, slot, tpl, "MockConcession", p, f"{slot}{j}")
        out.append(close_generation(root, g, derive(seed, 1000 + g), processes=processes, pool=pool, **kw))
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _seeds(a):
    seed, odev = a.seed, getattr(a, "odev_seed", None)
    if a.seeds_file:
        d = json.loads(Path(a.seeds_file).read_text())
        seed = d[f"close_g{a.gen}"] if seed is None else seed
        odev = d.get(f"odev_g{a.gen}") if odev is None else odev
    if seed is None:
        raise SystemExit("give --seed or --seeds-file (the secret close seed is never hard-coded)")
    return int(seed), (None if odev is None else int(odev))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.league", description=__doc__.split("\n")[0])
    ap.add_argument("--root", default="iter2/league")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="write league.json")
    p.add_argument("--island", action="append", required=True, help="NAME=agent1,agent2,agent3 (repeatable)")
    p.add_argument("--pool"), p.add_argument("--probes"), p.add_argument("--fixed-suite")
    p = sub.add_parser("add-entry", help="register one entry")
    for k in ("--gen", "--agent", "--slot", "--file"):
        p.add_argument(k, required=True)
    p.add_argument("--class", dest="class_name"), p.add_argument("--params", default="{}"), p.add_argument("--entry-id")
    p = sub.add_parser("import-submission", help="register a submissions/gen_XX.json manifest")
    p.add_argument("--gen", type=int, required=True), p.add_argument("--agent", required=True)
    p.add_argument("--manifest", required=True)
    p = sub.add_parser("check", help="eligibility (firewall battery in E2) of a generation's entries, cached")
    p.add_argument("--gen", type=int, required=True), p.add_argument("--processes", type=int, default=2)
    for nm in ("close", "verify"):
        p = sub.add_parser(nm, help=f"{nm} a generation with the secret seed")
        p.add_argument("--gen", type=int, required=True)
        p.add_argument("--seed", type=int), p.add_argument("--odev-seed", type=int)
        p.add_argument("--seeds-file", help="sealed JSON with close_g<g> and odev_g<g>")
        p.add_argument("--processes", type=int, default=2)
        if nm == "close":
            p.add_argument("--ledger", action="append", default=[], help="agent=ledger.jsonl (repeatable)")
            p.add_argument("--no-odev", action="store_true")
    p = sub.add_parser("publish", help="copy an island's view of a close")
    p.add_argument("--gen", type=int, required=True), p.add_argument("--island", required=True)
    p.add_argument("--dest", required=True)
    p = sub.add_parser("schedule", help="rewrite schedule.json from the agents' ledgers")
    p.add_argument("--ledger", action="append", default=[])
    p = sub.add_parser("mock", help="mock league with fake entries (timing)")
    p.add_argument("--generations", type=int, default=2), p.add_argument("--processes", type=int, default=2)
    p.add_argument("--pool-size", type=int, default=80)
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.cmd == "init":
        isl = {}
        for it in a.island:
            k, _, v = it.partition("=")
            isl[k] = [x for x in v.split(",") if x]
        init_league(root, isl, pool=a.pool, probes=a.probes, fixed_suite=a.fixed_suite)
    elif a.cmd == "add-entry":
        print(json.dumps(add_entry(root, int(a.gen), a.agent, a.slot, a.file, a.class_name, json.loads(a.params),
                                   a.entry_id), indent=1))
    elif a.cmd == "import-submission":
        print(json.dumps(import_submission(root, a.gen, a.agent, a.manifest), indent=1))
    elif a.cmd == "check":
        lc = LeagueConfig.load(root)
        probes, _ = probe_specs(lc.probes)
        ents = read_entries(root, a.gen)
        res = fork_map(_check_task, range(len(ents)), dict(ents=ents, probes=probes, root=str(root)), a.processes)
        for e, r in zip(ents, res):
            print(f"{'PASS' if r['passed'] else 'FAIL'}  {e['name']}"
                  + "".join(f"\n      {c['name']}: {c['details'][:1]}" for c in r["checks"] if not c["passed"]))
    elif a.cmd == "close":
        seed, odev = _seeds(a)
        led = dict(x.split("=", 1) for x in a.ledger)
        res = close_generation(root, a.gen, seed, odev, processes=a.processes, odev=not a.no_odev, ledgers=led,
                               progress=True)
        print(f"wrote {gen_dir(root, a.gen) / 'close'}; digest {res['digest']}; {res['_run']}")
    elif a.cmd == "verify":
        seed, odev = _seeds(a)
        v = verify_close(root, a.gen, seed, odev, a.processes)
        print(json.dumps(v, indent=1))
        return 0 if v["match"] else 1
    elif a.cmd == "publish":
        print(publish_island(root, a.gen, a.island, a.dest))
    elif a.cmd == "schedule":
        lc = LeagueConfig.load(root)
        led = dict(lc.ledgers or {})
        led.update(dict(x.split("=", 1) for x in a.ledger))
        print(json.dumps(write_schedule(root, led), indent=1))
    elif a.cmd == "mock":
        warnings.simplefilter("ignore")
        t0 = time.time()
        res = mock_league(root, a.generations, processes=a.processes, pool_size=a.pool_size, progress=True)
        for r in res:
            print(f"gen {r['generation']}: {len(r['scores'])} candidates, {len(r['fixed_suite'])} fixed + "
                  f"{len(r['attacker_entries'])} league attackers, {len(r['pool'])} pool; {r['_run']}")
        print(f"total {time.time() - t0:.1f} s")
    return 0


def _check_task(i):
    c = context()
    return eligibility(c["ents"][i], c["probes"], c["root"])


if __name__ == "__main__":  # pragma: no cover
    from . import runtime
    runtime.ensure_hashseed()
    sys.exit(main())
