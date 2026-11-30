"""Arena: one generation of the AI arm's discovery tournament (protocol 6.3 and 6.6).

Participants are the active strategies of the authors (AI workers) and the
active challengers (each challenger is its own author). They play every other
participant (self-play included, for the meta-game) and every member of the
development pool F, in both roles, with common random numbers: ``n`` matches
per role per ordered pairing at the generation's seed (``arena_ai[g]`` of the
production seed file, which is never committed; see ``negotiation.seeds``).
F x F cells are never played.

Scores (``discovery_config``):

* ``S(d) = W_L U(d; L_F) + W_H U(d; H_F)`` with weights 2/3 and 1/3, over ALL
  of F (opponents equal within strata; F members' own self-play cells
  included, so every candidate faces the identical opponent set);
* ``A(d)`` = the A_WEIGHTS average of U(d; L_F), U(d; H_F) and
  U(d; P_nonkin), the non-kin peer stratum (active strategies of other authors
  plus the other challengers; kin = same author, self-play included).
  Descriptive for workers.

Standard errors are match-level under CRN: the match index r carries the same
private values and breakdown draws in every pairing, so each score has a
per-match series S_r(d) and a paired difference S(d) - S(e) has the SE of
S_r(d) - S_r(e).

The *leader* is rank 1 on S among candidates (worker strategies; challengers
are never candidates). The stopping rule asks whether the PREVIOUS
generation's leader is *beaten*: it (re-evaluated even if its author retired
it) and every NEW submission of this generation are re-scored on F with a
fresh seed (``stop_rule_rescore[g]``, n = N_ARENA), which removes the
winner's-curse bias of the arena draws; the leader is beaten when a new
CANDIDATE has S above S(previous leader) by more than
``delta_beat = max(DELTA_BEAT_MIN, DELTA_BEAT_SE_MULT * SE(paired difference))``.
New challengers above that bar are reported in ``challenger_exceeds_leader``
and never reset the unbeaten counter. Stopping: STOP_UNBEATEN_RUN consecutive
unbeaten generations counted from generation STOP_COUNT_FROM_GEN, generation
G_MAX - 1 completed, the deadline, or all candidate authors' budgets
exhausted.

Output (refuses to overwrite): ``<out_root>/<arm>/gen_XX/`` with
``results.json`` (everything, full precision), ``leaderboard.md``,
``traces.json`` (TRACE_GAMES_PER_ROLE games per role for each participant
against each opponent: public moves only; private values only in a separate
post-game ``reveal`` field). The published files name participants only by
author, name, kind and identity hash: workers may not see each other's code,
paths or parameters. The full registry (``registry_private.json``) and a copy
of every file entry's source, made BEFORE play and played from, are kept in
``<archive_root>/<arm>/gen_XX/`` (default ``arena_private/``, not published);
the next generation re-scores a dropped leader from there.

CLI::

    python -m negotiation.arena run --arm ai --generation 3 --registry reg.json
    python -m negotiation.arena show arena/ai/gen_03
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import importlib
import json
import math
import os
import shutil
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import discovery_config as dc
from .core import END_NAMES, NO_PRICE, StrategySpec
from .engine import play_matches
from .firewall import load_strategy
from .harness import engine_fingerprint, ledger_status
from .parallel import context, fork_map
from .parametric import ParametricParams, decode, encode, parametric_spec
from .pools import dev_pool, pool_fingerprint
from .seeds import load_seeds

__all__ = ["normalize_entry", "entry_spec", "entry_identity", "run_arena", "score_against_pool",
           "pool_scores", "stratum_variance_shares", "update_unbeaten", "stopping_decision", "load_results", "gen_dir", "main"]

REVEAL_LABEL = "post-game reveal of private values: for analysis only, never observable during play"
BEATEN_RULE = ("The leader for the stopping rule is the PREVIOUS generation's leader (rank 1 on S among "
               "candidates); if its author retired it, it is still re-evaluated as the reference. It and every "
               "NEW submission of this generation are re-scored on F with a fresh seed (stop_rule_rescore[g]). "
               "Only new CANDIDATE (worker) submissions can beat it: S(new) - S(leader) > delta_beat = "
               "max(DELTA_BEAT_MIN, DELTA_BEAT_SE_MULT * paired SE). New challengers above that bar are listed "
               "in challenger_exceeds_leader and never reset the unbeaten counter.")


# ---------------------------------------------------------------------------
# Registry entries
# ---------------------------------------------------------------------------
def _sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def normalize_entry(e: dict) -> dict:
    """Validate a registry entry and fill defaults.

    Kinds: ``file`` (``path``, optional ``class``, ``params``), ``parametric``
    (``theta`` on the unit cube, or natural-unit ``params``) and ``factory``
    (``module``, ``qualname``, ``kwargs``: trusted project code, e.g. a theory
    delegate or an oracle challenger). Flags: ``candidate`` (default: not a
    challenger), ``challenger`` (default False), ``new`` (default: inferred
    from the previous generation).
    """
    e = dict(e)
    for k in ("author", "name"):
        if not isinstance(e.get(k), str) or not e[k]:
            raise ValueError(f"registry entry needs a non-empty '{k}': {e}")
    kind = e.get("kind") or ("file" if "path" in e else "parametric" if ("theta" in e) else None)
    if kind not in ("file", "parametric", "factory"):
        raise ValueError(f"entry {e['name']!r}: unknown kind {kind!r}")
    e["kind"] = kind
    e["challenger"] = bool(e.get("challenger", False))
    e["candidate"] = bool(e.get("candidate", not e["challenger"]))
    if e["challenger"] and e["candidate"]:
        raise ValueError(f"entry {e['name']!r}: challengers are never candidates")
    if kind == "file":
        if not e.get("path"):
            raise ValueError(f"entry {e['name']!r}: file entries need 'path'")
        e["path"] = str(Path(e["path"]).resolve())
        e.setdefault("class", None)
        e["params"] = dict(e.get("params") or {})
    elif kind == "parametric":
        if e.get("theta") is not None:
            e["theta"] = [float(x) for x in e["theta"]]
            e.setdefault("params", None)
        elif e.get("params") is not None:
            e["params"] = ParametricParams(**e["params"]).as_dict()
            e["theta"] = None
        else:
            raise ValueError(f"entry {e['name']!r}: parametric entries need 'theta' or 'params'")
    else:
        if not e.get("module") or not e.get("qualname"):
            raise ValueError(f"entry {e['name']!r}: factory entries need 'module' and 'qualname'")
        e["kwargs"] = dict(e.get("kwargs") or {})
    return e


def _parametric_params(e: dict) -> ParametricParams:
    return decode(np.asarray(e["theta"])) if e.get("theta") is not None else ParametricParams(**e["params"])


def entry_spec(e: dict) -> StrategySpec:
    """Build the StrategySpec of a normalized entry (named ``e['name']``)."""
    if e["kind"] == "file":
        path = e["path"]
        if e.get("archived_path") and Path(e["archived_path"]).exists():
            path = e["archived_path"]
        sha = e.get("source_sha256")
        if sha and _sha256_file(path) != sha:
            raise ValueError(f"entry {e['name']!r}: {path} changed since it was registered")
        return load_strategy(path, e.get("class"), e.get("params") or {}, name=e["name"])
    if e["kind"] == "parametric":
        return parametric_spec(_parametric_params(e), name=e["name"], family=e["author"])
    obj = importlib.import_module(e["module"])
    for part in e["qualname"].split("."):
        obj = getattr(obj, part)
    spec = obj(**e["kwargs"])
    if not isinstance(spec, StrategySpec):     # a Strategy class or plain factory
        f, kw = obj, e["kwargs"]
        spec = StrategySpec(e["name"], (lambda f=f, kw=kw: f(**kw)), e["author"], {})
    return StrategySpec(e["name"], spec.factory, e["author"], dict(spec.meta or {}))


def entry_identity(e: dict) -> str:
    """Behavior-defining identity of an entry: source hash + class + params, the decoded
    parametric params, or module source hash + qualname + kwargs."""
    if e["kind"] == "file":
        ident = {"src": e.get("source_sha256") or _sha256_file(e["path"]), "class": e.get("class"),
                 "params": e.get("params") or {}}
    elif e["kind"] == "parametric":
        ident = {"parametric": _parametric_params(e).as_dict()}
    else:
        mod = importlib.import_module(e["module"])
        ident = {"module_src": _sha256_file(mod.__file__), "qualname": e["qualname"], "kwargs": e["kwargs"]}
    return hashlib.sha256(_canon(ident).encode()).hexdigest()


# ---------------------------------------------------------------------------
# Playing: tasks over (participant, opponent) pairs, both roles, CRN
# ---------------------------------------------------------------------------
def _per_match(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64).mean(axis=1).astype(np.float32)   # exact for half-integers


def _pair_task(task):
    """Play a (both role orders, or once for self-play) and return per-match payoff series."""
    a, b, keep_b = task
    c = context()
    specs, cfg, n, seed = c["specs"], c["config"], c["n"], c["seed"]
    r_ab = play_matches(specs[a], specs[b], cfg, n, seed)          # a sells to b
    if a == b:
        return {"a": a, "b": b, "sa": _per_match(r_ab.seller_payoff), "ba": _per_match(r_ab.buyer_payoff),
                "sum": {(a, b): r_ab.summary()}}
    r_ba = play_matches(specs[b], specs[a], cfg, n, seed)          # b sells to a
    out = {"a": a, "b": b, "sa": _per_match(r_ab.seller_payoff), "ba": _per_match(r_ba.buyer_payoff),
           "sum": {(a, b): r_ab.summary(), (b, a): r_ba.summary()}}
    if keep_b:
        out["sb"] = _per_match(r_ba.seller_payoff)
        out["bb"] = _per_match(r_ab.buyer_payoff)
    return out


def _se(x: np.ndarray) -> float:
    return float(x.std(ddof=1) / math.sqrt(x.size)) if x.size > 1 else float("nan")


def _strata_series(sums: dict, counts: dict, weights: dict):
    """Weighted per-match score series from per-stratum sums; renormalizes over present strata."""
    present = {k: w for k, w in weights.items() if counts.get(k, 0) > 0}
    tot = sum(present.values())
    out = None
    for k, w in present.items():
        part = (w / tot) * sums[k] / counts[k]
        out = part if out is None else out + part
    return out


def score_against_pool(specs, pool=None, *, n: int, seed: int, config=None, processes: int = 1,
                       weights=None, keep_series: bool = True, self_cells="auto") -> dict:
    """Score each spec against every member of F in both roles with CRN (selection score S).

    Leave-self-out (``self_cells="auto"``): an F member behaviorally identical to the spec
    (identical action logs on the probe battery) is dropped from its stratum, which is
    renormalized (stratum weights unchanged). Pass a list of F-name lists to set the dropped
    cells, or None to keep every cell. Returns ``{"names", "opponents", "strata", "S", "S_se",
    "U": {stratum: [..]}, "per_opponent": [{opp: mean}] (all cells), "dropped_F_cells",
    "S_series": [N, n] (if keep_series), "S_seller", "S_buyer"}``.
    """
    cfg = dc.e0_config() if config is None else config
    weights = dc.S_WEIGHTS if weights is None else weights
    f_specs, strata = dev_pool() if pool is None else pool
    specs = list(specs)
    if isinstance(self_cells, str) and self_cells == "auto":
        from .pools import self_cells as _self_cells
        self_cells = _self_cells(specs, (f_specs, strata), processes)
    excl = [set(x) for x in self_cells] if self_cells is not None else [set() for _ in specs]
    allspecs = specs + list(f_specs)
    N, nF = len(specs), len(f_specs)
    tasks = [(i, N + j, False) for i in range(N) for j in range(nF)]
    labels = sorted(set(strata[s.name] for s in f_specs))
    acc = {role: {k: np.zeros((N, int(n))) for k in labels} for role in ("s", "b")}
    per_opp = [dict() for _ in range(N)]

    def consume(r):                  # streamed: per-match vectors are never all held at once
        i, f = r["a"], r["b"] - N
        nm = f_specs[f].name
        sa, ba = r["sa"].astype(np.float64), r["ba"].astype(np.float64)
        per_opp[i][nm] = float(((sa + ba) / 2).mean())
        if nm in excl[i]:
            return
        acc["s"][strata[nm]][i] += sa
        acc["b"][strata[nm]][i] += ba

    fork_map(_pair_task, tasks, dict(specs=allspecs, config=cfg, n=int(n), seed=int(seed)), processes,
             consume=consume)
    out = {"names": [s.name for s in specs], "opponents": [s.name for s in f_specs],
           "strata": {s.name: strata[s.name] for s in f_specs}, "weights": dict(weights),
           "n": int(n), "seed": int(seed), "per_opponent": per_opp,
           "dropped_F_cells": [sorted(x) for x in excl]}
    S_rows, S_ser, U = [], [], {k: [] for k in labels}
    S_sel, S_buy = [], []
    for i in range(N):
        counts = {k: sum(strata[s.name] == k and s.name not in excl[i] for s in f_specs) for k in labels}
        both = {k: (acc["s"][k][i] + acc["b"][k][i]) / 2 for k in labels}
        ser = _strata_series(both, counts, weights)
        S_rows.append(ser)
        S_sel.append(float(_strata_series({k: acc["s"][k][i] for k in labels}, counts, weights).mean()))
        S_buy.append(float(_strata_series({k: acc["b"][k][i] for k in labels}, counts, weights).mean()))
        for k in labels:
            U[k].append(float(both[k].mean() / counts[k]) if counts[k] else None)
    S_rows = np.array(S_rows)
    out.update(S=S_rows.mean(axis=1).tolist(), S_se=[_se(x) for x in S_rows], U=U,
               S_seller=S_sel, S_buyer=S_buy)
    if keep_series:
        out["S_series"] = S_rows
    return out


def stratum_variance_shares(rows, top: int = 10, weights=None) -> dict | None:
    """Each stratum's share of the variance of S among the ``top`` rows by S.

    With S = w_L U_L + w_H U_H, share_k = Cov(S, w_k U_k) / Var(S) (the shares sum to 1;
    a share near 1 means S effectively selects on that stratum)."""
    weights = dc.S_WEIGHTS if weights is None else weights
    rows = [r for r in rows if r.get(f"U_{dc.STRATUM_L}") is not None and r.get(f"U_{dc.STRATUM_H}") is not None]
    rows = sorted(rows, key=lambda r: -r["S"])[:top]
    if len(rows) < 2:
        return None
    parts = {k: np.array([weights[k] * r[f"U_{k}"] for r in rows]) for k in (dc.STRATUM_L, dc.STRATUM_H)}
    S = parts[dc.STRATUM_L] + parts[dc.STRATUM_H]
    var = float(S.var(ddof=1))
    out = {"n": len(rows), "names": [r["name"] for r in rows], "var_S": var}
    for k, v in parts.items():
        out[k] = float(np.cov(S, v, ddof=1)[0, 1] / var) if var > 0 else None
        out[f"sd_U_{k}"] = float((v / weights[k]).std(ddof=1))
    return out


def pool_scores(per_opponent: dict, strata: dict, weights=None, exclude=()) -> float:
    """S from per-opponent means ``{opp: U}`` or payoff-table cells ``{opp: {"mean": U}}``
    (optionally leaving opponents out; opponents outside ``strata`` are ignored)."""
    weights = dc.S_WEIGHTS if weights is None else weights
    sums, counts = {}, {}
    for opp, u in per_opponent.items():
        if opp in exclude or opp not in strata:
            continue
        u = u["mean"] if isinstance(u, dict) else u
        k = strata[opp]
        sums[k] = sums.get(k, 0.0) + u
        counts[k] = counts.get(k, 0) + 1
    present = {k: w for k, w in weights.items() if counts.get(k)}
    tot = sum(present.values())
    return sum((w / tot) * sums[k] / counts[k] for k, w in present.items())


# ---------------------------------------------------------------------------
# Stopping rule (pure functions; tested on synthetic sequences)
# ---------------------------------------------------------------------------
def update_unbeaten(prev_counter: int, g: int, beaten: bool) -> int:
    """Consecutive unbeaten generations, counting only generations g >= STOP_COUNT_FROM_GEN."""
    if g < dc.STOP_COUNT_FROM_GEN:
        return 0
    return 0 if beaten else int(prev_counter) + 1


def _parse_time(s) -> datetime:
    if isinstance(s, datetime):
        return s if s.tzinfo else s.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def stopping_decision(g: int, unbeaten: int, now=None, budgets_remaining=None) -> dict:
    """Stop after generation g? ``budgets_remaining``: {candidate author: remaining games}."""
    reasons = []
    if unbeaten >= dc.STOP_UNBEATEN_RUN:
        reasons.append(f"{unbeaten} consecutive unbeaten generations (counted from g={dc.STOP_COUNT_FROM_GEN})")
    if g + 1 >= dc.G_MAX:
        reasons.append(f"generation {g} is the last (G_MAX = {dc.G_MAX}, g = 0..{dc.G_MAX - 1})")
    now = datetime.now(timezone.utc) if now is None else _parse_time(now)
    if now >= _parse_time(dc.DEADLINE_UTC):
        reasons.append(f"deadline {dc.DEADLINE_UTC} reached")
    if budgets_remaining:
        if all(int(v) < dc.BUDGET_EXHAUSTED_BELOW for v in budgets_remaining.values()):
            reasons.append("all candidate authors' budgets are exhausted")
    return {"stop": bool(reasons), "reasons": reasons, "unbeaten": int(unbeaten), "now_utc": now.isoformat()}


# ---------------------------------------------------------------------------
# Results folders
# ---------------------------------------------------------------------------
def gen_dir(out_root, arm: str, g: int) -> Path:
    return Path(out_root) / arm / f"gen_{int(g):02d}"


def load_results(path) -> dict:
    p = Path(path)
    if p.is_dir():
        p = p / "results.json"
    return json.loads(p.read_text())


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return _clean(x.tolist())
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        x = float(x)
        return x if math.isfinite(x) else None
    return x


# ---------------------------------------------------------------------------
# Traces (public moves only; private values in a labelled reveal field)
# ---------------------------------------------------------------------------
def _public_game(res, i: int, role: str, opp: str) -> dict:
    """One game as published: ``offers[t]`` is the public offer at turn t (seller on even turns),
    then the end (reason, turn, deal price). Offers lost to a breakdown are not public."""
    T = res.config.T
    end_t = int(res.end_turn[i, 0])
    offers, claims = [], []
    for t in range(min(end_t + 1, T)):
        p = int(res.offers[i, 0, t])
        if p == NO_PRICE:
            break
        offers.append(p)
        if int(res.claims[i, 0, t]):
            claims.append([t, int(res.claims[i, 0, t]), int(res.claim_values[i, 0, t])])
    g = {"role": role, "opp": opp, "offers": offers, "end": END_NAMES[int(res.end_reason[i, 0])],
         "t_end": end_t, "price": int(res.price[i, 0]) if res.deal[i, 0] else None}
    if claims:
        g["claims"] = claims
    g["reveal"] = {"cost": float(res.costs[i, 0]), "value": float(res.values[i, 0])}
    return g


def _trace_task(task):
    x, o = task
    c = context()
    specs, cfg, n, seed = c["specs"], c["config"], c["n"], c["seed"]
    out = []
    rs = play_matches(specs[x], specs[o], cfg, n, seed, record=True)
    rb = play_matches(specs[o], specs[x], cfg, n, seed, record=True)
    for i in range(n):
        out.append(_public_game(rs, i, "seller", specs[o].name))
    for i in range(n):
        out.append(_public_game(rb, i, "buyer", specs[o].name))
    return x, out


# ---------------------------------------------------------------------------
# The generation runner
# ---------------------------------------------------------------------------
def _budgets_from_ledgers(ledgers: dict) -> dict:
    out = {}
    for author, path in (ledgers or {}).items():
        st = ledger_status(path, None, None)
        rem = st["remaining_games"]
        out[author] = dc.BUDGET_GAMES - st["used_games"] if rem is None else rem
    return out


def run_arena(arm: str, generation: int, entries, *, pool=None, out_root="arena", archive_root=None,
              n: int = dc.N_ARENA, seeds=None, seed: int | None = None, rescore_seed: int | None = None,
              rescore_n: int | None = None,
              processes: int = dc.ARENA_PROCESSES, config=None, previous="auto", now=None,
              budgets_remaining=None, traces: bool = True, write: bool = True, metagame: bool = True,
              progress: bool = False) -> dict:
    """Run generation ``generation`` of arm ``arm``; write and return the results dict.

    Seeds: ``seed`` (arena CRN) and ``rescore_seed`` (beaten check) default to
    ``seeds.arena(g)`` and ``seeds.stop_rule_rescore(g)`` of the production seed file
    (``seeds``: a path, a ``Seeds`` object, or None for ``$NEGOTIATION_SEEDS``)."""
    t_start = time.time()
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    g = int(generation)
    cfg = dc.e0_config() if config is None else config
    if seed is None or rescore_seed is None:
        sd = load_seeds(seeds)
        seed = sd.arena(g) if seed is None else int(seed)
        rescore_seed = sd.stop_rule_rescore(g) if rescore_seed is None else int(rescore_seed)
    seed, rescore_seed = int(seed), int(rescore_seed)
    out_dir = gen_dir(out_root, arm, g)
    if write and out_dir.exists():
        raise FileExistsError(f"{out_dir} exists: an arena generation is never overwritten")
    archive_root = Path(archive_root) if archive_root is not None else Path(out_root).parent / "arena_private"
    f_specs, strata = dev_pool() if pool is None else pool
    f_names = [s.name for s in f_specs]

    entries = [normalize_entry(e) for e in entries]
    names = [e["name"] for e in entries]
    if len(set(names)) != len(names):
        raise ValueError("entry names must be unique")
    clash = sorted(set(names) & set(f_names))
    if clash:
        raise ValueError(f"entry names collide with F: {clash}")
    arch_dir = archive_root / arm / out_dir.name
    for e in entries:
        if e["kind"] == "file":
            src = Path(e["path"]).read_bytes()          # read once: archive exactly what is played
            e["source_sha256"] = hashlib.sha256(src).hexdigest()
            if write:
                dst = arch_dir / f"{_safe(e['name'])}.py"
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists() and _sha256_file(dst) != e["source_sha256"]:
                    raise FileExistsError(f"{dst} exists with different content")
                dst.write_bytes(src)
                e["archived_path"] = str(dst.resolve())
        e["identity"] = entry_identity(e)

    # previous generation
    prev = None
    if isinstance(previous, dict):
        prev = previous
    elif previous == "auto" and g > 0:
        pdir = gen_dir(out_root, arm, g - 1)
        if (pdir / "results.json").exists():
            prev = load_results(pdir)
        else:
            warnings.warn(f"no previous generation at {pdir}: no beaten check", RuntimeWarning, stacklevel=2)
    prev_ids = {p["identity"] for p in prev["participants"]} if prev else set()
    for e in entries:
        if e.get("new") is None:
            e["new"] = e["identity"] not in prev_ids
        e["role"] = "challenger" if e["challenger"] else "active"
    # The stopping rule's leader is the PREVIOUS generation's leader. If its author retired it,
    # it is still re-evaluated as the reference (from the private archive).
    refs = []
    prev_leader = (prev or {}).get("leader")
    prev_leader_entry, prev_retired = None, None
    if prev_leader:
        ids = {e["identity"]: e for e in entries}
        if prev_leader["identity"] in ids:
            prev_leader_entry, prev_retired = ids[prev_leader["identity"]], False
        else:
            prev_leader_entry, prev_retired = _private_leader_entry(prev, prev_leader, archive_root, arm), True

    P, R = entries, refs
    nP, nR, nF = len(P), len(R), len(f_specs)
    specs = [entry_spec(e) for e in P + R] + list(f_specs)
    X = nP + nR
    tasks = [(i, j, True) for i in range(nP) for j in range(i, nP)]
    tasks += [(x, X + f, False) for x in range(X) for f in range(nF)]
    if progress:
        print(f"arena {arm} g={g}: {nP} participants, {nR} references, {nF} F members, "
              f"{len(tasks)} tasks, n={n}", file=sys.stderr)
    ctx = dict(specs=specs, config=cfg, n=int(n), seed=seed)
    res = fork_map(_pair_task, tasks, ctx, processes)
    # leave-self-out: F members behaviorally identical to a participant are dropped from its S and A
    from .pools import self_cells as _self_cells
    excl = [set(x) for x in _self_cells(specs[:X], (f_specs, strata), processes)]

    # -- aggregate -------------------------------------------------------------
    labels = [dc.STRATUM_L, dc.STRATUM_H]
    acc = {r: {k: np.zeros((X, int(n))) for k in labels} for r in ("s", "b")}
    peer_s = np.zeros((nP, nP, int(n)))
    peer_b = np.zeros((nP, nP, int(n)))
    pair_stats = {}
    table = [dict() for _ in range(X)]

    def cell(x, opp_name, s, b):
        m = (s + b) / 2
        table[x][opp_name] = {"mean": float(m.mean()), "se": _se(m), "as_seller": float(s.mean()),
                              "as_seller_se": _se(s), "as_buyer": float(b.mean()), "as_buyer_se": _se(b)}

    for r in res:
        a, b = r["a"], r["b"]
        for (si, bi), summ in r["sum"].items():
            pair_stats[(specs[si].name, specs[bi].name)] = summ
        sa, ba = r["sa"].astype(np.float64), r["ba"].astype(np.float64)
        if b >= X:        # participant vs F
            f = b - X
            k = strata[f_names[f]]
            if f_names[f] not in excl[a]:
                acc["s"][k][a] += sa
                acc["b"][k][a] += ba
            cell(a, f_names[f], sa, ba)
        else:             # participant vs participant (both in P)
            peer_s[a, b], peer_b[a, b] = sa, ba
            cell(a, specs[b].name, sa, ba)
            if a != b:
                sb, bb = r["sb"].astype(np.float64), r["bb"].astype(np.float64)
                peer_s[b, a], peer_b[b, a] = sb, bb
                cell(b, specs[a].name, sb, bb)

    allP = P + R
    S_ser, A_ser = [], []
    rows = []
    for x in range(X):
        e = allP[x]
        counts = {k: sum(strata[nm] == k and nm not in excl[x] for nm in f_names) for k in labels}
        both = {k: (acc["s"][k][x] + acc["b"][k][x]) / 2 for k in labels}
        s_series = _strata_series(both, counts, dc.S_WEIGHTS)
        S_ser.append(s_series)
        row = {"name": e["name"], "author": e["author"], "role": e["role"], "candidate": e["candidate"],
               "new": bool(e["new"]), "S": float(s_series.mean()), "S_se": _se(s_series),
               "dropped_F_cells": sorted(excl[x]),
               "S_seller": float(_strata_series({k: acc["s"][k][x] for k in labels}, counts,
                                                dc.S_WEIGHTS).mean()),
               "S_buyer": float(_strata_series({k: acc["b"][k][x] for k in labels}, counts,
                                               dc.S_WEIGHTS).mean())}
        for k in labels:
            u = both[k] / counts[k]
            row[f"U_{k}"], row[f"U_{k}_se"] = float(u.mean()), _se(u)
        if x < nP:
            nonkin = [y for y in range(nP) if P[y]["author"] != e["author"]]
            sums = dict(both)
            cnts = dict(counts)
            if nonkin:
                sums[dc.STRATUM_PEERS] = (peer_s[x, nonkin] + peer_b[x, nonkin]).sum(axis=0) / 2
                cnts[dc.STRATUM_PEERS] = len(nonkin)
                u = sums[dc.STRATUM_PEERS] / len(nonkin)
                row["U_P_nonkin"], row["U_P_nonkin_se"] = float(u.mean()), _se(u)
            else:
                row["U_P_nonkin"] = row["U_P_nonkin_se"] = None
            row["n_nonkin"] = len(nonkin)
            a_series = _strata_series(sums, cnts, dc.A_WEIGHTS)
            row["A"], row["A_se"] = float(a_series.mean()), _se(a_series)
            A_ser.append(a_series)
        else:
            row.update(U_P_nonkin=None, U_P_nonkin_se=None, n_nonkin=0, A=None, A_se=None)
        rows.append(row)
    S_ser = np.array(S_ser)

    # ranks (participants only; references are not active)
    def ranks(values, idx):
        order = sorted(idx, key=lambda i: -values[i])
        return {i: r + 1 for r, i in enumerate(order)}

    Svals = [r["S"] for r in rows]
    for i, rk in ranks(Svals, range(nP)).items():
        rows[i]["rank_S"] = rk
    cand_idx = [i for i in range(nP) if P[i]["candidate"]]
    for i, rk in ranks(Svals, cand_idx).items():
        rows[i]["rank_S_candidates"] = rk
    for i, rk in ranks([r["A"] if r["A"] is not None else -np.inf for r in rows], range(nP)).items():
        rows[i]["rank_A"] = rk

    leader = None
    if cand_idx:
        li = min(cand_idx, key=lambda i: rows[i]["rank_S_candidates"])
        leader = {"name": P[li]["name"], "author": P[li]["author"], "S": rows[li]["S"], "S_se": rows[li]["S_se"],
                  "identity": P[li]["identity"], "entry": _public_entry(P[li])}

    # -- beaten check: fresh re-scoring on F (seed stop_rule_rescore[g]) ---------
    # The previous generation's leader (re-evaluated even if retired) against every NEW
    # submission of this generation; only new CANDIDATE (worker) submissions can beat it.
    beaten_detail, chal_detail, rescore = [], [], None
    beaten = False
    prev_info = None
    if prev_leader_entry is not None:
        top_S = max((rows[i]["S"] for i in range(nP) if P[i]["candidate"]), default=None)
        new_idx = [i for i in range(nP) if P[i]["new"] and P[i]["identity"] != prev_leader["identity"]
                   and (not P[i]["candidate"] or top_S is None or rows[i]["S"] >= top_S - dc.RESCORE_WINDOW)]
        prev_info = {"name": prev_leader["name"], "author": prev_leader["author"],
                     "identity": prev_leader["identity"], "retired": bool(prev_retired),
                     "S_rescore": None, "S_rescore_se": None}
        if new_idx:
            ref_spec = entry_spec(dict(prev_leader_entry, name="ref:" + prev_leader["name"]))
            sc = score_against_pool([ref_spec] + [specs[i] for i in new_idx], (f_specs, strata), n=(dc.N_RESCORE if rescore_n is None else int(rescore_n)),
                                    seed=rescore_seed, config=cfg, processes=processes)
            ser = sc["S_series"]
            prev_info.update(S_rescore=sc["S"][0], S_rescore_se=sc["S_se"][0])
            for k, i in enumerate(new_idx, start=1):
                d = ser[k] - ser[0]
                diff, se = float(d.mean()), _se(d)
                delta = max(dc.DELTA_BEAT_MIN, dc.DELTA_BEAT_SE_MULT * se)
                rec = {"name": P[i]["name"], "author": P[i]["author"], "S_rescore": sc["S"][k], "diff": diff,
                       "se": se, "delta_beat": delta, "exceeds": bool(diff > delta)}
                (beaten_detail if P[i]["candidate"] else chal_detail).append(rec)
            rescore = {"n": int(dc.N_RESCORE if rescore_n is None else rescore_n), "strategies": ["ref:" + prev_leader["name"]] + [P[i]["name"] for i in new_idx]}
        beaten = any(r["exceeds"] for r in beaten_detail)
    prev_counter = int((prev or {}).get("stopping", {}).get("unbeaten", 0))
    counter = update_unbeaten(prev_counter, g, beaten)
    if budgets_remaining is not None:
        cand_authors = sorted({e["author"] for e in P if e["candidate"]})
        budgets_remaining = {a: budgets_remaining[a] for a in cand_authors if a in budgets_remaining}
    stop = stopping_decision(g, counter, now=now, budgets_remaining=budgets_remaining)

    # -- leave-one-opponent-out ranks for S ------------------------------------
    loo = []
    if cand_idx:
        for f in f_names:
            sc = {i: pool_scores(table[i], strata, dc.S_WEIGHTS, exclude={f} | excl[i]) for i in cand_idx}
            order = sorted(cand_idx, key=lambda i: -sc[i])
            loo.append({"removed": f, "stratum": strata[f], "leader": P[order[0]]["name"],
                        "changes_leader": P[order[0]]["name"] != leader["name"],
                        "ranks": {P[i]["name"]: r + 1 for r, i in enumerate(order)}})

    # -- meta-game views on the active set (exploratory) -----------------------
    meta = None
    if metagame and nP >= 2:
        M = np.array([[table[i][P[j]["name"]]["mean"] for j in range(nP)] for i in range(nP)])
        meta = _metagame_views(M, [e["name"] for e in P])

    results = {
        "version": 1, "arm": arm, "generation": g, "seed": seed, "n": int(n),
        "config": dataclasses.asdict(cfg), "processes": processes, "started_utc": started,
        "constants": dc.as_dict(), "engine_fingerprint": engine_fingerprint(),
        "pool_fingerprint": pool_fingerprint(f_specs, strata),
        "arena_code_sha256": _sha256_file(__file__),
        "pool": [{"name": nm, "stratum": strata[nm]} for nm in f_names],
        "participants": [_public_entry(e) for e in allP],
        "scores": rows,
        "payoff_table": {allP[x]["name"]: table[x] for x in range(X)},
        "pair_stats": [{"seller": s, "buyer": b, **v} for (s, b), v in sorted(pair_stats.items())],
        "leader": leader,
        "beaten_rule": BEATEN_RULE,
        "previous_leader": prev_info,
        "beaten": bool(beaten) if prev_info is not None else None,
        "rescore": rescore,
        "beaten_check": beaten_detail,
        "challenger_exceeds_leader": [r for r in chal_detail if r["exceeds"]],
        "challenger_check": chal_detail,
        "stopping": stop,
        "loo": loo,
        "loo_leader_changes": [r["removed"] for r in loo if r["changes_leader"]],
        "S_variance_shares_top10": stratum_variance_shares([rows[i] for i in cand_idx]),
        "metagame": meta,
    }
    trace_out = None
    if traces:
        k = dc.TRACE_GAMES_PER_ROLE
        tt = [(x, o) for x in range(nP) for o in list(range(nP)) + list(range(X, X + nF)) if o != x]
        tr = fork_map(_trace_task, tt, dict(specs=specs, config=cfg, n=k, seed=seed), processes)
        trace_out = {"arm": arm, "generation": g, "seed": seed, "games_per_role": k,
                     "format": "role = the traced strategy's role; offers[t] = public offer at turn t "
                               "(seller on even turns); end, t_end, price = public outcome",
                     "reveal_label": REVEAL_LABEL,
                     "traces": {e["name"]: [] for e in P}}
        for x, games in tr:
            trace_out["traces"][P[x]["name"]].extend(games)
    results["elapsed_seconds"] = round(time.time() - t_start, 3)
    # seeds are recorded only now, after the run
    results["seeds_used"] = {"arena": seed, "stop_rule_rescore": rescore_seed if rescore else None}
    results = _clean(results)
    if write:
        _write_generation(out_dir, results, trace_out, entries, arch_dir)
    return results


_PUBLIC_KEYS = ("author", "name", "kind", "candidate", "challenger", "new", "role", "identity", "source_sha256")
_RECIPE_KEYS = _PUBLIC_KEYS + ("path", "class", "params", "theta", "module", "qualname", "kwargs",
                               "archived_path")


def _safe(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in name)


def _public_entry(e: dict) -> dict:
    """What the published results say about a participant (no code, path or parameters)."""
    return {k: e[k] for k in _PUBLIC_KEYS if k in e}


def _private_entry(e: dict) -> dict:
    return {k: e[k] for k in _RECIPE_KEYS if k in e}


def _private_leader_entry(prev: dict, prev_leader: dict, archive_root: Path, arm: str) -> dict:
    """The full recipe of the previous leader, from the previous generation's private registry."""
    if "entry_private" in prev_leader:          # previous results passed in memory
        return dict(prev_leader["entry_private"])
    reg = archive_root / arm / f"gen_{int(prev['generation']):02d}" / "registry_private.json"
    if not reg.exists():
        raise FileNotFoundError(f"cannot re-score the previous leader: {reg} is missing")
    for e in json.loads(reg.read_text())["participants"]:
        if e["identity"] == prev_leader["identity"]:
            return dict(e)
    raise KeyError(f"previous leader {prev_leader['name']!r} not in {reg}")


def _metagame_views(M: np.ndarray, names: list) -> dict:
    from . import metagame as mg
    out = {"names": names, "M": M}
    try:
        rd = mg.replicator_dynamics(M)
        out["replicator"] = {"x": {nm: float(v) for nm, v in zip(names, rd.x) if v > 1e-6},
                             "converged": rd.converged, "is_nash": rd.is_nash, "cycling": rd.cycling,
                             "exploitability": rd.exploitability,
                             "time_average": {nm: float(v) for nm, v in zip(names, rd.time_average) if v > 1e-6},
                             "time_average_exploitability": rd.time_average_exploitability}
    except Exception as ex:  # exploratory: never fail the arena
        out["replicator"] = {"error": repr(ex)}
    try:
        na = mg.nash_average(M, bounds=True)
        out["nash_average"] = {"ratings": dict(zip(names, na.ratings.tolist())),
                               "p": {nm: float(v) for nm, v in zip(names, na.p) if v > 1e-9},
                               "support": [names[i] for i in np.atleast_1d(na.support)],
                               "unique": na.unique, "ratings_unique": na.ratings_unique,
                               "rating_bounds": None if na.rating_bounds is None else
                               {nm: list(b) for nm, b in zip(names, na.rating_bounds.tolist())},
                               "caveat": "scores payoff margins (rewards spite); secondary view only"}
    except Exception as ex:
        out["nash_average"] = {"error": repr(ex)}
    return out


def _write_generation(out_dir: Path, results: dict, traces, entries, archive_dir: Path):
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_dir.with_name(out_dir.name + f".tmp-{os.getpid()}-{int(time.time() * 1e6)}")
    tmp.mkdir()
    try:
        archive_dir.mkdir(parents=True, exist_ok=True)
        (archive_dir / "registry_private.json").write_text(json.dumps(
            _clean({"generation": results["generation"], "arm": results["arm"],
                    "participants": [_private_entry(e) for e in entries]}), indent=1, allow_nan=False))
        (tmp / "results.json").write_text(json.dumps(results, separators=(",", ":"), allow_nan=False))
        (tmp / "leaderboard.md").write_text(leaderboard_md(results))
        if traces is not None:
            (tmp / "traces.json").write_text(json.dumps(_clean(traces), separators=(",", ":"), allow_nan=False))
        if out_dir.exists():
            raise FileExistsError(f"{out_dir} exists: an arena generation is never overwritten")
        os.rename(tmp, out_dir)       # atomic; fails if out_dir appeared meanwhile and is non-empty
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


# ---------------------------------------------------------------------------
# Human-readable leaderboard
# ---------------------------------------------------------------------------
def _f(x, d=3):
    return "-" if x is None else f"{x:.{d}f}"


def leaderboard_md(res: dict) -> str:
    L = [f"# Arena {res['arm']}, generation {res['generation']}", "",
         f"E0, n = {res['n']} matches per role per ordered pairing, CRN seed {res['seed']}, "
         f"{len(res['pool'])} F members. Payoffs in price points. "
         f"S = {dc.S_WEIGHTS[dc.STRATUM_L]:.3f} U(L_F) + {dc.S_WEIGHTS[dc.STRATUM_H]:.3f} U(H_F) over all of F; "
         "A adds the non-kin peer stratum (descriptive). SEs are simulation (match-level) SEs only.", "",
         "| rank S | name | author | role | new | S | SE | S seller | S buyer | U(L_F) | U(H_F) | U(peers) | A | rank A |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(res["scores"], key=lambda r: (r.get("rank_S") or 10 ** 6, -r["S"])):
        role = r["role"] + (" (candidate)" if r["candidate"] else "")
        L.append(f"| {r.get('rank_S', '-')} | {r['name']} | {r['author']} | {role} | {'yes' if r['new'] else ''} | "
                 f"{_f(r['S'])} | {_f(r['S_se'])} | {_f(r['S_seller'])} | {_f(r['S_buyer'])} | "
                 f"{_f(r['U_L_F'])} | {_f(r['U_H_F'])} | {_f(r['U_P_nonkin'])} | {_f(r['A'])} | "
                 f"{r.get('rank_A', '-')} |")
    ld = res.get("leader")
    L += ["", "## Leader", "",
          f"Leader (rank 1 on S among candidates): **{ld['name']}** ({ld['author']}), "
          f"S = {_f(ld['S'])} (SE {_f(ld['S_se'])})." if ld else "No candidates: no leader."]
    pl = res.get("previous_leader")
    if pl:
        L += ["", f"Previous leader {pl['name']} ({pl['author']}"
                  f"{'; retired by its author, re-evaluated as the reference' if pl['retired'] else ''}): "
                  f"S on the fresh re-scoring {_f(pl['S_rescore'])}. Only new candidate submissions can beat it. "
                  f"Beaten: **{'yes' if res['beaten'] else 'no'}**.", "",
              "| new candidate | diff vs previous leader | SE | delta_beat | beats |", "|---|---|---|---|---|"]
        for r in res["beaten_check"]:
            L.append(f"| {r['name']} | {_f(r['diff'])} | {_f(r['se'])} | {_f(r['delta_beat'])} | "
                     f"{'yes' if r['exceeds'] else ''} |")
        if res["challenger_check"]:
            L += ["", "Challengers (never beat the leader; reported separately):", "",
                  "| challenger | diff vs previous leader | SE | delta_beat | exceeds |", "|---|---|---|---|---|"]
            for r in res["challenger_check"]:
                L.append(f"| {r['name']} | {_f(r['diff'])} | {_f(r['se'])} | {_f(r['delta_beat'])} | "
                         f"{'yes' if r['exceeds'] else ''} |")
    st = res["stopping"]
    L += ["", "## Stopping rule", "",
          f"Consecutive unbeaten generations (counted from g = {dc.STOP_COUNT_FROM_GEN}): {st['unbeaten']}. "
          f"Stop: **{'yes' if st['stop'] else 'no'}**" + (f" ({'; '.join(st['reasons'])})." if st["reasons"] else ".")]
    if res["loo"]:
        ch = res["loo_leader_changes"]
        L += ["", "## Leave-one-opponent-out (S)", "",
              ("Removing any single F member leaves the leader unchanged." if not ch else
               "Removing one of these F members changes the leader: " +
               ", ".join(f"{r['removed']} -> {r['leader']}" for r in res["loo"] if r["changes_leader"]) + ".")]
    mg = res.get("metagame")
    if mg:
        L += ["", "## Meta-game on the active set (exploratory)", ""]
        rep = mg.get("replicator", {})
        if "x" in rep:
            mix = ", ".join(f"{k} {v:.3f}" for k, v in sorted(rep["x"].items(), key=lambda kv: -kv[1]))
            L.append(f"Replicator end state from the uniform mix: {mix} (converged: {rep['converged']}, "
                     f"Nash: {rep['is_nash']}).")
        na = mg.get("nash_average", {})
        if "ratings" in na:
            L.append(f"Nash averaging support: {', '.join(na['support'])} (ratings unique: "
                     f"{na['ratings_unique']}; margins reward spite, secondary view).")
    L += ["", f"Elapsed {res.get('elapsed_seconds', 0):.1f} s with {res['processes']} processes.", ""]
    return "\n".join(L)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _kv(items) -> dict:
    out = {}
    for it in items or []:
        k, _, v = it.partition("=")
        if not v:
            raise SystemExit(f"expected author=value, got {it!r}")
        out[k] = v
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.arena", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run one arena generation (refuses to overwrite)")
    r.add_argument("--arm", required=True)
    r.add_argument("--generation", type=int, required=True)
    r.add_argument("--registry", required=True, help='JSON: {"entries": [...]} or a list of entries')
    r.add_argument("--out-root", default="arena")
    r.add_argument("--archive-root", default=None, help="where file sources are archived (default arena_private)")
    r.add_argument("--n", type=int, default=dc.N_ARENA)
    r.add_argument("--seeds", default=None, help="production seed file (default: $NEGOTIATION_SEEDS)")
    r.add_argument("--processes", type=int, default=dc.ARENA_PROCESSES)
    r.add_argument("--no-traces", action="store_true")
    r.add_argument("--no-literature", action="store_true", help="build F without the literature hook")
    r.add_argument("--ledger", action="append", help="author=ledger.jsonl (remaining budget for the stop rule)")
    r.add_argument("--budget", action="append", help="author=remaining_games (overrides --ledger)")
    s = sub.add_parser("show", help="print a generation's leaderboard")
    s.add_argument("path")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        p = Path(a.path)
        print((p / "leaderboard.md").read_text() if p.is_dir() else leaderboard_md(load_results(p)))
        return 0
    reg = json.loads(Path(a.registry).read_text())
    entries = reg["entries"] if isinstance(reg, dict) else reg
    budgets = _budgets_from_ledgers(_kv(a.ledger))
    budgets.update({k: int(v) for k, v in _kv(a.budget).items()})
    pool = dev_pool(include_literature=not a.no_literature)
    res = run_arena(a.arm, a.generation, entries, pool=pool, out_root=a.out_root, archive_root=a.archive_root,
                    n=a.n, seeds=a.seeds, processes=a.processes, traces=not a.no_traces,
                    budgets_remaining=budgets or None, progress=True)
    print(leaderboard_md(res))
    print(f"wrote {gen_dir(a.out_root, a.arm, a.generation)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    from negotiation import runtime as _runtime
    _runtime.ensure_hashseed()
    sys.exit(main())
