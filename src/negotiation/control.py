"""Control arm (comparator class a): matched-budget automated search on S.

Revised design (protocol 5.2 with the review changes of 2026-11-29): four
independent lineages s1..s4 (distinct seeds) each run CMA-ES plus uniform
random search over the 26-parameter family (``parametric.py``), maximizing the
selection score S against the development pool F. The control runs AFTER AI
discovery: in generation g each lineage may spend ``schedule[g]`` games, the
most games any AI worker's ledger charged in generation g
(:func:`ai_budget_schedule`), for the same number of generations G as the AI
arm. There is no control arena and no challenger round; O_dev can be run
against each generation's control leader for description only (``--odev``).

Per generation and lineage:

1. the objective is S at ``CONTROL_EVAL_N`` matches per role per F opponent
   with the generation's CRN seed (derived from ``control_seeds[K]`` of the
   production seed file, which is never committed; shared by the four
   lineages, so the objective is deterministic within a generation and S
   values are comparable across lineages);
2. the lineage first re-evaluates its previous submissions under the new seed,
   then continues its CMA-ES (state carried over from the previous
   generation) with 20% uniform random points, for exactly
   ``floor(schedule[g] / cost of one evaluation)`` evaluations;
3. it submits its top ``MAX_ACTIVE`` behaviorally distinct strategies (for the
   record; they do not affect the other lineages).

Evaluations go through one ledger per lineage (``TrustedHarness``, entries
tagged with replicate, lineage and generation) whose cap is the cumulative
schedule, so a crash never overspends and a re-run is served from the ledger.
A completed generation (``gen_XX/summary.json``) is never re-run.

Choice of CONTROL_EVAL_N = 500: one evaluation then costs 500 x |F| x 2
games (about 49,000 with |F| = 49), so a full 1/12 share of 100M allows about
170 evaluations (about 10 CMA-ES iterations of 13 + 3 points) per
generation. Within a generation all candidates face identical draws (CRN), so
the comparisons that drive the search are paired: measured on search
candidates with the full F, the absolute SE of S at n = 500 is about 0.45
points but the paired SE of a difference between two candidates is 0.07-0.11
(0.04-0.06 at n = 2,000, which would allow only about 42 evaluations, i.e.
2-3 CMA-ES iterations, per generation). A larger n would leave too few
iterations. One lineage-generation at a full share takes about 90 s on one
core.
The control winner is selected afterwards by ``negotiation.selection``
(S at N_SELECT on fresh draws), which removes the selection bias of the
search's own estimates.

CLI::

    python -m negotiation.control --print-schedule --ai-ledger w1=workers/w1/ledger.jsonl ...
    python -m negotiation.control --seed 1 --generation 0 --schedule '[8000000, ...]'
    python -m negotiation.control --seed 1 --run-to 12 --schedule-file control/schedule.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import discovery_config as dc
from .cmaes import CMAES, run_search
from .harness import engine_fingerprint, read_ledger
from .ledgered import TrustedHarness, objective_S
from .parallel import context, fork_map
from .parametric import DIM, decode, parametric_spec
from .pools import behavior_hash, dev_pool, pool_fingerprint
from .seeds import load_seeds

__all__ = ["arena_start_times", "ledger_spend_by_generation", "ai_budget_schedule", "replicate_dir",
           "run_generation", "run_to", "control_leader", "final_generation_candidates", "odev_report", "status",
           "main"]


# ---------------------------------------------------------------------------
# Matched budget schedule from the AI ledgers
# ---------------------------------------------------------------------------
def _ts(s) -> datetime:
    t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def arena_start_times(arena_root="arena", arm: str = "ai") -> list:
    """Start times of the completed arena generations gen_00, gen_01, ... (until one is missing)."""
    out, g = [], 0
    while True:
        p = Path(arena_root) / arm / f"gen_{g:02d}" / "results.json"
        if not p.exists():
            return out
        out.append(_ts(json.loads(p.read_text())["started_utc"]))
        g += 1


def _entry_generation(e: dict, starts: list, mode: str):
    tag = (e.get("tags") or {}).get("generation", e.get("generation"))
    if tag is not None:
        return int(tag)
    t = _ts(e["timestamp"])
    if mode == "dev":           # development for generation g happens before arena g starts
        for g, s in enumerate(starts):
            if t < s:
                return g
        return None             # after the last arena: not part of any completed generation
    # mode "challenger": the challenger round of generation g follows arena g
    g = None
    for k, s in enumerate(starts):
        if t >= s:
            g = k
    return g


def ledger_spend_by_generation(ledger_path, starts: list, mode: str = "dev") -> dict:
    """Games charged per generation in one ledger: by the entry's ``generation`` tag if present,
    else by timestamp relative to the arena start times (``mode`` "dev" or "challenger")."""
    entries, _ = read_ledger(ledger_path)
    G = len(starts)
    per = [0] * G
    unassigned = 0
    for e in entries:
        c = int(e.get("games_charged", 0))
        if not c:
            continue
        g = _entry_generation(e, starts, mode)
        if g is None or not (0 <= g < G):
            unassigned += c
        else:
            per[g] += c
    return {"per_generation": per, "unassigned_games": unassigned}


def ai_budget_schedule(worker_ledgers: dict, arena_root="arena", arm: str = "ai", starts=None) -> dict:
    """``schedule[g]`` = max over AI workers of the games their ledgers charged in generation g."""
    starts = arena_start_times(arena_root, arm) if starts is None else [_ts(s) for s in starts]
    if not starts:
        raise FileNotFoundError(f"no completed arena generations under {Path(arena_root) / arm}")
    per = {w: ledger_spend_by_generation(p, starts, "dev") for w, p in worker_ledgers.items()}
    G = len(starts)
    sched = [max(per[w]["per_generation"][g] for w in per) for g in range(G)]
    return {"schedule": sched, "G": G, "per_worker": per, "arena_starts": [s.isoformat() for s in starts],
            "total": int(sum(sched)), "exceeds_one_author_budget": bool(sum(sched) > dc.BUDGET_GAMES)}


# ---------------------------------------------------------------------------
# State on disk
# ---------------------------------------------------------------------------
def replicate_dir(root, replicate: int) -> Path:
    return Path(root) / f"seed-{int(replicate)}"


def _gen(root, replicate, g) -> Path:
    return replicate_dir(root, replicate) / f"gen_{int(g):02d}"


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=1, allow_nan=False))
    os.replace(tmp, path)


def _check_schedule(root, replicate, schedule) -> list:
    """Store the schedule on first use; later calls must agree on every stored generation."""
    p = replicate_dir(root, replicate) / "schedule.json"
    if p.exists():
        stored = json.loads(p.read_text())["schedule"]
        if schedule is None:
            return stored
        k = min(len(stored), len(schedule))
        if list(map(int, stored[:k])) != list(map(int, schedule[:k])):
            raise ValueError(f"schedule differs from the stored one in {p}")
        if len(schedule) <= len(stored):
            return stored
    elif schedule is None:
        raise ValueError("no budget schedule: pass --schedule, --schedule-file or --ai-ledger")
    sched = [int(x) for x in schedule]
    if dc.CONTROL_TOTAL_CAP is not None and sum(sched) > dc.CONTROL_TOTAL_CAP:
        raise ValueError("schedule exceeds CONTROL_TOTAL_CAP")
    _write_json(p, {"schedule": sched, "total": sum(sched), "written_utc": _now()})
    return sched


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# One lineage, one generation
# ---------------------------------------------------------------------------
def _lineage_task(li):
    c = context()
    return _run_lineage(c["root"], c["replicate"], c["g"], li, c["schedule"], c["pool"], c["seeds"],
                        c["processes_inner"], c["f_hashes"])


_F_HASH_CACHE: dict = {}


def _f_hashes(pool) -> dict:
    """Behavior hashes of the F members with this module's ``behavior_hash`` (cached)."""
    key = (pool_fingerprint(*pool), id(behavior_hash))
    if key not in _F_HASH_CACHE:
        _F_HASH_CACHE[key] = {s.name: behavior_hash(s) for s in pool[0]}
    return _F_HASH_CACHE[key]


def _run_lineage(root, K, g, li, schedule, pool, seeds, processes_inner=1, f_hashes=None) -> dict:
    lid = dc.CONTROL_LINEAGES[li]
    out = _gen(root, K, g) / f"{lid}.json"
    if out.exists():
        return json.loads(out.read_text())
    t0 = time.time()
    f_specs, strata = pool
    ldir = replicate_dir(root, K) / lid
    if g == 0:
        es = CMAES(DIM, seed=seeds.control_lineage(K, li))
        srng = np.random.Generator(np.random.PCG64(seeds.control_search(K, li)))
        prev_sub = []
    else:
        prev_rec = json.loads((_gen(root, K, g - 1) / f"{lid}.json").read_text())
        if prev_rec["eval_seed"] != seeds.control_eval(K, g - 1):
            raise RuntimeError(f"the seed file differs from the one used for generation {g - 1} of replicate {K}")
        st = json.loads((ldir / f"state_gen_{g - 1:02d}.json").read_text())
        es = CMAES.from_dict(st["cma"])
        bg = np.random.PCG64()
        bg.state = st["search_rng"]
        srng = np.random.Generator(bg)
        prev_sub = [np.asarray(s["theta"], float) for s in st["submissions"]]
    seed = seeds.control_eval(K, g)
    n = dc.CONTROL_EVAL_N
    cost = n * dc.e0_config().K * len(f_specs) * 2
    n_evals = int(schedule[g]) // cost
    h = TrustedHarness(f"control-seed{K}-{lid}", ldir / "ledger.jsonl", int(sum(schedule[: g + 1])),
                       f_specs, dc.e0_config(), n, seed, processes=processes_inner,
                       tags={"arm": "control", "replicate": K, "lineage": lid, "generation": g})
    used0 = h.budget_status()["used_games"]
    cached = [0]

    def objective(X):
        vals = []
        for x in X:
            r = h.evaluate(np.asarray(x, float))
            cached[0] += int(r.cached)
            vals.append(objective_S(r.results, strata))
        return np.array(vals)

    hist = run_search(es, objective, n_evals, search_rng=srng, initial=prev_sub) if n_evals > 0 else []
    used1 = h.budget_status()["used_games"]
    # submissions: top MAX_ACTIVE behaviorally distinct points of this generation
    order = sorted(range(len(hist)), key=lambda i: -hist[i][1])
    subs, seen = [], set()
    for i in order[: dc.CONTROL_SUBMIT_HASH_MAX]:
        x, f, src = hist[i]
        bh = behavior_hash(parametric_spec(decode(x), name="probe"))
        if bh in seen:
            continue
        seen.add(bh)
        # leave-self-out: a submission identical to an F member does not score against it (the
        # search objective skips this check; exact twins are measure-zero under continuous search)
        dropped = sorted(nm for nm, fh in (f_hashes or {}).items() if fh == bh)
        if dropped:
            f = objective_S(h.evaluate(np.asarray(x, float)).results, strata, exclude=dropped)
        subs.append({"name": f"c{K}_{lid}_g{g:02d}_{len(subs) + 1}", "theta": [float(v) for v in x],
                     "params": decode(x).as_dict(), "S_eval": f, "source": src, "behavior_hash": bh,
                     "dropped_F_cells": dropped})
        if len(subs) == dc.MAX_ACTIVE:
            break
    if not hist:                       # no budget this generation: carry the previous submissions
        subs = json.loads((ldir / f"state_gen_{g - 1:02d}.json").read_text())["submissions"] if g else []
    rec = {"replicate": K, "lineage": lid, "generation": g, "eval_seed": seed, "eval_n": n,
           "n_opponents": len(f_specs), "cost_per_eval": cost, "budget_games": int(schedule[g]),
           "n_evals": n_evals, "games_charged": int(used1 - used0), "cached_evals": cached[0],
           "evaluations": [{"theta": [float(v) for v in x], "S": f, "source": s} for x, f, s in hist],
           "submissions": subs, "best": subs[0] if subs else None,
           "cma": {"sigma": es.sigma, "iteration": es.iteration, "restarts": es.restarts,
                   "mean": es.mean.tolist()},
           "pool_fingerprint": pool_fingerprint(f_specs, strata), "engine_fingerprint": engine_fingerprint(),
           "config_fingerprint": dc.config_fingerprint(), "control_code_sha256": _code_sha(),
           "finished_utc": _now(), "wall_seconds": round(time.time() - t0, 2)}
    _write_json(ldir / f"state_gen_{g:02d}.json",
                {"cma": es.to_dict(), "search_rng": srng.bit_generator.state, "submissions": subs})
    _write_json(out, rec)
    return rec


def _code_sha() -> str:
    h = hashlib.sha256()
    for f in ("control.py", "cmaes.py", "ledgered.py", "parametric.py", "discovery_config.py"):
        h.update((Path(__file__).parent / f).read_bytes())
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Generations
# ---------------------------------------------------------------------------
def control_leader(records: list) -> dict | None:
    """Best submission across lineages in one generation (same CRN seed, so S is comparable)."""
    subs = [s | {"lineage": r["lineage"]} for r in records for s in r["submissions"]]
    return max(subs, key=lambda s: s["S_eval"]) if subs else None


def run_generation(replicate: int, g: int, schedule=None, *, root="control", pool=None, seeds=None,
                   processes: int = dc.CONTROL_PROCESSES, odev: bool = False) -> dict:
    """Run generation g of control replicate ``replicate`` (skipped if already complete).
    ``seeds``: production seed file path / Seeds (default ``$NEGOTIATION_SEEDS``)."""
    done = _gen(root, replicate, g) / "summary.json"
    if done.exists():
        return json.loads(done.read_text())
    seeds = load_seeds(seeds)
    schedule = _check_schedule(root, replicate, schedule)
    if g >= len(schedule):
        raise ValueError(f"generation {g} is beyond the schedule ({len(schedule)} generations)")
    if g > 0 and not (_gen(root, replicate, g - 1) / "summary.json").exists():
        raise RuntimeError(f"generation {g - 1} of replicate {replicate} is not complete")
    pool = dev_pool() if pool is None else pool
    fp = pool_fingerprint(*pool)
    if g > 0:
        prev = json.loads((_gen(root, replicate, g - 1) / "summary.json").read_text())
        if prev["pool_fingerprint"] != fp:
            raise RuntimeError("the development pool F changed between generations")
    t0 = time.time()
    n_lin = len(dc.CONTROL_LINEAGES)
    ctx = dict(root=str(root), replicate=replicate, g=g, schedule=schedule, pool=pool, seeds=seeds,
               processes_inner=1, f_hashes=_f_hashes(pool))
    recs = fork_map(_lineage_task, range(n_lin), ctx, min(processes, n_lin), chunksize=1)
    leader = control_leader(recs)
    summ = {"replicate": replicate, "generation": g, "budget_games": int(schedule[g]),
            "lineages": {r["lineage"]: {"best_S_eval": r["best"]["S_eval"] if r["best"] else None,
                                        "games_charged": r["games_charged"], "n_evals": r["n_evals"],
                                        "cached_evals": r["cached_evals"], "sigma": r["cma"]["sigma"]}
                         for r in recs},
            "leader": leader, "pool_fingerprint": fp, "finished_utc": _now(),
            "wall_seconds": round(time.time() - t0, 2)}
    if odev and leader is not None:
        summ["odev"] = odev_report(replicate, g, leader, root=root, seeds=seeds)
    _write_json(done, summ)
    return summ


def final_generation_candidates(replicate: int, final_gen: int, root="control") -> list:
    """The control's candidates for selection: the final generation's submissions of all four
    lineages, each with the lineage's own estimate S_eval (for the selection-regret analysis)."""
    d = _gen(root, replicate, final_gen)
    out = []
    for lid in dc.CONTROL_LINEAGES:
        rec = json.loads((d / f"{lid}.json").read_text())
        for rank, s in enumerate(rec["submissions"], start=1):
            out.append({"author": f"control{replicate}-{lid}", "name": s["name"], "kind": "parametric",
                        "theta": s["theta"], "candidate": True, "lineage": lid, "lineage_rank": rank,
                        "S_eval": s["S_eval"], "eval_n": rec["eval_n"], "behavior_hash": s.get("behavior_hash")})
    return out


def odev_report(replicate: int, g: int, leader: dict, *, root="control", budget_games=None,
                seeds=None) -> dict | None:
    """Descriptive O_dev run against a generation's control leader (charged to its own ledger)."""
    from .oracle_hook import dev_exploitability
    seeds = load_seeds(seeds)
    spec = parametric_spec(decode(np.asarray(leader["theta"])), name=leader["name"])
    r = dev_exploitability(spec, leader["S_eval"], budget_games=budget_games, seed=seeds.control_odev(replicate, g),
                           ledger_path=replicate_dir(root, replicate) / "odev_ledger.jsonl",
                           label=f"control seed {replicate} gen {g}")
    if r is None:
        return {"skipped": "negotiation.oracle.dev_challenger not available"}
    r.pop("challenger", None)
    return {"descriptive_only": True, **r}


def run_to(replicate: int, G: int, schedule=None, **kw) -> list:
    """Complete generations 0..G-1 (G generations in total), skipping completed ones."""
    return [run_generation(replicate, g, schedule, **kw) for g in range(int(G))]


def status(root, replicate: int) -> dict:
    rd = replicate_dir(root, replicate)
    sched = json.loads((rd / "schedule.json").read_text())["schedule"] if (rd / "schedule.json").exists() else None
    done = sorted(int(p.parent.name[4:]) for p in rd.glob("gen_*/summary.json"))
    ledgers = {}
    for lid in dc.CONTROL_LINEAGES:
        p = rd / lid / "ledger.jsonl"
        if p.exists():
            ledgers[lid] = int(sum(e.get("games_charged", 0) for e in read_ledger(p)[0]))
    return {"replicate": replicate, "schedule": sched, "completed_generations": done, "games_used": ledgers}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _schedule_from_args(a):
    if a.schedule:
        return [int(x) for x in json.loads(a.schedule)]
    if a.schedule_file:
        d = json.loads(Path(a.schedule_file).read_text())
        return [int(x) for x in (d["schedule"] if isinstance(d, dict) else d)]
    if a.ai_ledger:
        led = dict(x.split("=", 1) for x in a.ai_ledger)
        return ai_budget_schedule(led, a.ai_arena_root, a.ai_arm)["schedule"]
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.control", description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, help="control replicate (1 = primary; 2-5 for percentiles)")
    ap.add_argument("--generation", type=int, help="run this generation (requires the previous one)")
    ap.add_argument("--run-to", type=int, metavar="G", help="complete generations 0..G-1 (G in total)")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--print-schedule", action="store_true", help="compute the schedule from AI ledgers and print it")
    ap.add_argument("--schedule", help="JSON list: games per lineage for each generation")
    ap.add_argument("--schedule-file", help="JSON file with a list or {'schedule': [...]}")
    ap.add_argument("--ai-ledger", action="append", help="worker=ledger.jsonl (schedule from AI ledgers)")
    ap.add_argument("--ai-arena-root", default="arena")
    ap.add_argument("--ai-arm", default="ai")
    ap.add_argument("--root", default="control")
    ap.add_argument("--seeds", default=None, help="production seed file (default: $NEGOTIATION_SEEDS)")
    ap.add_argument("--processes", type=int, default=dc.CONTROL_PROCESSES, help="lineages run in parallel")
    ap.add_argument("--nice", type=int, default=dc.CONTROL_NICE)
    ap.add_argument("--odev", action="store_true", help="descriptive O_dev on each generation's leader")
    ap.add_argument("--no-literature", action="store_true", help="F without the literature hook (tests only)")
    a = ap.parse_args(argv)
    if a.print_schedule:
        led = dict(x.split("=", 1) for x in (a.ai_ledger or []))
        print(json.dumps(ai_budget_schedule(led, a.ai_arena_root, a.ai_arm), indent=1))
        return 0
    if a.seed is None:
        ap.error("--seed is required")
    if a.status:
        print(json.dumps(status(a.root, a.seed), indent=1))
        return 0
    try:
        os.nice(a.nice)
    except OSError:
        pass
    sched = _schedule_from_args(a)
    with warnings.catch_warnings():
        warnings.simplefilter("default")
        pool = dev_pool(include_literature=not a.no_literature)
    kw = dict(root=a.root, pool=pool, seeds=a.seeds, processes=a.processes, odev=a.odev)
    if a.generation is not None:
        s = run_generation(a.seed, a.generation, sched, **kw)
        print(json.dumps({k: s[k] for k in ("generation", "lineages", "leader")}, indent=1))
    elif a.run_to is not None:
        for s in run_to(a.seed, a.run_to, sched, **kw):
            ld = s["leader"]
            print(f"gen {s['generation']:2d}: leader {ld['name'] if ld else '-'} "
                  f"S_eval {ld['S_eval'] if ld else float('nan'):.3f}  ({s['wall_seconds']:.0f}s)")
    else:
        ap.error("pass --generation, --run-to, --status or --print-schedule")
    return 0


if __name__ == "__main__":  # pragma: no cover
    from negotiation import runtime as _runtime
    _runtime.ensure_hashseed()
    sys.exit(main())
