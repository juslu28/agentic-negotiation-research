"""Selection rules (protocol section 7, with the review changes of 2026-11-29).

* S(d) = 2/3 U(d; L_F) + 1/3 U(d; H_F) over ALL of F, at ``N_SELECT`` =
  20,000 matches per role per opponent, common random numbers (``selection_S`` of
  the production seed file, never committed)
  for every strategy scored, so all paired differences are paired by match.
* **Rule** (7.1, also used for C* and within the control): the top S wins;
  every strategy within ``DELTA_TIE_SE`` paired SEs of the top is tied, and
  ties are broken by the lower X_dev = S(d) - U(d; c*_dev), with O_dev
  (``negotiation.oracle.dev_challenger``) run against each tied strategy with
  the same budget. If the oracle is unavailable the top S is kept and the
  record says so.
* **A\\*** among the AI-worker candidates of the final generation's active sets
  (from the arena's private registry; optional eligibility re-check).
* **Control winners** per replicate: the same rule over the final-generation
  submissions of the four lineages.
* **C\\*** among (a) the control seed-1 winner, (b) the tuned static baseline,
  (c) the tuned adaptive baseline, (d) the four theory delegates.
* **Ranking set** (7.3), deduplicated behaviorally: identical own action logs
  on the fixed probe battery in E0 and the sensitivity environments; the first
  member in priority order is kept and the others are recorded as aliases.

Leave-one-opponent-out leaders are reported for the A* and C* contests.
Output: ``<out>/selection.json``, ``<out>/ranking_set.json`` and
``<out>/summary.md``; an existing output folder is never overwritten.

CLI::

    python -m negotiation.selection --ai-final-gen 7 --control-final-gen 7 [--out selection]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import discovery_config as dc
from .arena import entry_spec, normalize_entry, pool_scores, score_against_pool, stratum_variance_shares
from .baselines import (boulware_spec, conceder_spec, hardliner_spec, linear_spec, naive_acceptor_spec,
                        split_difference_spec)
from .core import StrategySpec
from .oracle_hook import dev_exploitability
from .parametric import decode, parametric_spec
from .pools import behavior_hashes, dev_pool, pool_fingerprint, pooled_human_spec
from .seeds import load_seeds
from .theory_delegates import never_trade_spec, theory_specs

__all__ = ["select_by_rule", "ai_candidates", "control_candidates", "comparator_specs", "trivial_specs",
           "dedup", "run_selection", "main"]


def _se(x) -> float:
    x = np.asarray(x, float)
    return float(x.std(ddof=1) / np.sqrt(x.size)) if x.size > 1 else float("nan")


def select_by_rule(names, scores: dict, specs=None, *, oracle_kw=None, use_oracle: bool = True,
                   delta_tie_se: float = dc.DELTA_TIE_SE, label: str = "") -> dict:
    """Apply the selection rule to the strategies ``names`` (a subset of ``scores['names']``)."""
    idx = [scores["names"].index(nm) for nm in names]
    S = np.asarray(scores["S"])
    ser = scores["S_series"]
    top = max(idx, key=lambda i: S[i])
    tied = []
    for i in idx:
        d = ser[top] - ser[i]
        se = _se(d) if i != top else 0.0
        gap = float(S[top] - S[i])
        if gap <= delta_tie_se * se:
            tied.append({"name": scores["names"][i], "S": float(S[i]), "gap": gap, "paired_se": se})
    rec = {"contest": label, "n_contestants": len(idx), "top": scores["names"][top], "top_S": float(S[top]),
           "tied": tied, "winner": scores["names"][top], "tie_break": "none needed" if len(tied) == 1 else None}
    if len(tied) > 1:
        if not use_oracle or specs is None:
            rec["tie_break"] = "oracle not used: top S kept"
        else:
            xs = {}
            for t in tied:
                r = dev_exploitability(specs[t["name"]], t["S"], **(oracle_kw or {}), label=f"{label} {t['name']}")
                if r is None:
                    xs = None
                    break
                xs[t["name"]] = r["x_dev"]
                t["x_dev"] = r["x_dev"]
                t["odev"] = {k: v for k, v in r.items() if k != "challenger"}
            if xs is None:
                rec["tie_break"] = "O_dev unavailable: top S kept (to be re-run when the oracle exists)"
            else:
                rec["winner"] = min(xs, key=lambda k: (xs[k], -dict((t["name"], t["S"]) for t in tied)[k]))
                rec["tie_break"] = "lowest X_dev among tied"
    return rec


def _loo(names, scores, strata) -> list:
    """Leader when each single F member is left out."""
    out = []
    per = {nm: scores["per_opponent"][scores["names"].index(nm)] for nm in names}
    full = max(names, key=lambda nm: scores["S"][scores["names"].index(nm)])
    for f in scores["opponents"]:
        sc = {nm: pool_scores(per[nm], strata, exclude=(f,)) for nm in names}
        ld = max(sc, key=sc.get)
        out.append({"removed": f, "leader": ld, "changes_leader": ld != full})
    return out


# ---------------------------------------------------------------------------
# Contestants
# ---------------------------------------------------------------------------
def ai_candidates(final_gen: int, archive_root="arena_private", arm: str = "ai", eligibility=None) -> list:
    """Normalized registry entries of the AI-worker candidates active in the final generation."""
    reg = Path(archive_root) / arm / f"gen_{int(final_gen):02d}" / "registry_private.json"
    entries = [normalize_entry(e) | {k: e[k] for k in ("archived_path", "source_sha256", "identity") if k in e}
               for e in json.loads(reg.read_text())["participants"]]
    out = [e for e in entries if e["candidate"] and not e["challenger"]]
    if eligibility is not None:
        kept = []
        for e in out:
            ok = eligibility(e)
            e["eligible"] = bool(ok)
            if ok:
                kept.append(e)
        out = kept
    return out


def control_candidates(replicate: int, final_gen: int, root="control") -> list:
    """Final-generation submissions of the four lineages of a control replicate (as entries)."""
    from .control import final_generation_candidates
    return [normalize_entry(e) for e in final_generation_candidates(replicate, final_gen, root)]


def comparator_specs(tuning_root="tuning") -> dict:
    """Classes (b), (c) and (d): the tuned static and adaptive baselines and the theory delegates."""
    from .tuning import tuned_entry
    out = {}
    for fam, cls in (("static", "b"), ("adaptive", "c")):
        try:
            e = tuned_entry(fam, tuning_root)
        except FileNotFoundError:
            warnings.warn(f"tuned {fam} baseline not found under {tuning_root}: class ({cls}) missing",
                          RuntimeWarning, stacklevel=2)
            continue
        out[e["name"]] = (cls, entry_spec(normalize_entry(e)))
    for s in theory_specs():
        out[s.name] = ("d", s)
    return out


def trivial_specs() -> list:
    """Trivial baselines of the ranking set (protocol 7.3) and the pooled human-like policy."""
    return [hardliner_spec(), split_difference_spec(), boulware_spec("truthful_boulware"),
            linear_spec("truthful_linear_tactic"), conceder_spec("truthful_conceder"), never_trade_spec(),
            naive_acceptor_spec(), pooled_human_spec("A")]


def dedup(members: list, configs=None, processes: int = 1) -> tuple:
    """Behavioral deduplication: members ``[(name, spec, info)]`` in priority order.
    Returns (kept, aliases) with aliases ``{dropped name: kept name}``."""
    configs = [dc.e0_config(), *dc.sensitivity_configs().values()] if configs is None else configs
    hashes = behavior_hashes([m[1] for m in members], configs=configs, processes=processes)
    kept, alias, first = [], {}, {}
    for (nm, spec, info), h in zip(members, hashes):
        if h in first:
            alias[nm] = first[h]
            continue
        first[h] = nm
        kept.append((nm, spec, {**info, "behavior_hash": h}))
    return kept, alias


# ---------------------------------------------------------------------------
# The whole selection
# ---------------------------------------------------------------------------
def run_selection(*, ai_final_gen: int, control_final_gen: int | None, out="selection", arena_archive="arena_private",
                  control_root="control", tuning_root="tuning", replicates=dc.CONTROL_REPLICATES, pool=None,
                  n: int = dc.N_SELECT, seeds=None, seed: int | None = None, odev_seed: int | None = None,
                  processes: int = 4, eligibility=None, use_oracle: bool = True, dedup_configs=None) -> dict:
    out = Path(out)
    if out.exists():
        raise FileExistsError(f"{out} exists: selection runs once")
    t0 = time.time()
    if seed is None or odev_seed is None:
        sd = load_seeds(seeds)
        seed = sd.selection if seed is None else int(seed)
        odev_seed = sd.tie_break_odev if odev_seed is None else int(odev_seed)
    pool = dev_pool() if pool is None else pool
    strata = pool[1]
    oracle_kw = dict(seed=odev_seed, ledger_path=out.with_name(out.name + "_odev_ledger.jsonl"))
    specs, groups = {}, {}

    def add(group, nm, spec):
        if nm in specs:
            raise ValueError(f"duplicate strategy name {nm!r}")
        specs[nm] = StrategySpec(nm, spec.factory, spec.family, spec.meta)
        groups[nm] = group

    ai = ai_candidates(ai_final_gen, arena_archive, eligibility=eligibility)
    for e in ai:
        add(("ai", e["author"]), e["name"], entry_spec(e))
    ctrl = {}
    if control_final_gen is not None:
        for K in replicates:
            try:
                ctrl[K] = control_candidates(K, control_final_gen, control_root)
            except FileNotFoundError:
                warnings.warn(f"control replicate {K} not found", RuntimeWarning, stacklevel=2)
                continue
            for e in ctrl[K]:
                add(("control", K), e["name"], entry_spec(e))
    comps = comparator_specs(tuning_root)
    for nm, (cls, sp) in comps.items():
        add(("comparator", cls), nm, sp)
    names = list(specs)
    scores = score_against_pool([specs[nm] for nm in names], pool, n=n, seed=seed, processes=processes)

    res = {"n": n, "weights": dc.S_WEIGHTS, "pool_fingerprint": pool_fingerprint(*pool),
           "constants": dc.as_dict(), "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "scores": [{"name": nm, "group": list(groups[nm]) if isinstance(groups[nm], tuple) else groups[nm],
                       "S": scores["S"][i], "S_se": scores["S_se"][i], "S_seller": scores["S_seller"][i],
                       "S_buyer": scores["S_buyer"][i], **{f"U_{k}": v[i] for k, v in scores["U"].items()},
                       "dropped_F_cells": scores["dropped_F_cells"][i]}
                      for i, nm in enumerate(names)],
           "ai_candidates": [{k: e.get(k) for k in ("author", "name", "identity", "eligible")} for e in ai]}
    ai_names = [e["name"] for e in ai]
    res["A_star"] = select_by_rule(ai_names, scores, specs, oracle_kw=oracle_kw, use_oracle=use_oracle,
                                   label="A*") if ai_names else None
    if ai_names:
        res["A_star"]["loo"] = _loo(ai_names, scores, strata)
    best_per_worker = {}
    for e in ai:
        i = names.index(e["name"])
        if e["author"] not in best_per_worker or scores["S"][i] > best_per_worker[e["author"]][1]:
            best_per_worker[e["author"]] = (e["name"], scores["S"][i])
    res["best_per_worker"] = {a: v[0] for a, v in sorted(best_per_worker.items())}
    res["control_winners"] = {}
    for K, ents in ctrl.items():
        res["control_winners"][str(K)] = select_by_rule([e["name"] for e in ents], scores, specs, oracle_kw=oracle_kw,
                                                        use_oracle=use_oracle, label=f"control seed {K}")
    c_names = [nm for nm in comps]
    if "1" in res["control_winners"]:
        c_names = [res["control_winners"]["1"]["winner"]] + c_names
    res["C_star"] = select_by_rule(c_names, scores, specs, oracle_kw=oracle_kw, use_oracle=use_oracle, label="C*")
    res["C_star"]["loo"] = _loo(c_names, scores, strata)
    if res["A_star"]:
        a, c = names.index(res["A_star"]["winner"]), names.index(res["C_star"]["winner"])
        d = scores["S_series"][a] - scores["S_series"][c]
        res["dev_difference_A_minus_C"] = {"diff": float(d.mean()), "paired_se": _se(d),
                                           "note": "development pool F, simulation SE only (not the estimand)"}

    # ranking set (7.3), priority order, behavioral dedup
    members = []
    if res["A_star"]:
        members.append((res["A_star"]["winner"], specs[res["A_star"]["winner"]], {"role": "A*"}))
    for a, nm in res["best_per_worker"].items():
        members.append((nm, specs[nm], {"role": f"best of {a}"}))
    for K, w in res["control_winners"].items():
        members.append((w["winner"], specs[w["winner"]], {"role": f"control winner seed {K}"}))
    for nm, (cls, sp) in comps.items():
        members.append((nm, specs[nm], {"role": f"comparator class ({cls})"}))
    for sp in trivial_specs():
        members.append((sp.name, sp, {"role": "trivial baseline" if not sp.name.startswith("human") else
                                      "human-like policy (pooled DEV model, variant A; synthetic)"}))
    seen, uniq = set(), []
    for m in members:
        if m[0] not in seen:
            seen.add(m[0])
            uniq.append(m)
    kept, alias = dedup(uniq, configs=dedup_configs, processes=processes)
    res["ranking_set"] = [{"name": nm, **info} for nm, _, info in kept]
    res["ranking_set_aliases"] = alias
    res["control_candidates"] = {str(K): [{"name": e["name"], "lineage": e.get("lineage"),
                                          "lineage_rank": e.get("lineage_rank"), "S_eval": e.get("S_eval"),
                                          "S_select": scores["S"][names.index(e["name"])],
                                          "S_select_se": scores["S_se"][names.index(e["name"])]} for e in ents]
                                 for K, ents in ctrl.items()}
    for c in res["ai_candidates"]:
        c["S_select"] = scores["S"][names.index(c["name"])]
    rows = {r["name"]: r for r in res["scores"]}
    res["S_variance_shares_top10"] = {
        "A_star": stratum_variance_shares([rows[nm] for nm in ai_names]) if ai_names else None,
        "C_star": stratum_variance_shares([rows[nm] for nm in c_names]),
        **{f"control_seed_{K}": stratum_variance_shares([rows[e["name"]] for e in ents]) for K, ents in ctrl.items()}}
    res["elapsed_seconds"] = round(time.time() - t0, 1)
    res["seed"] = seed                                   # recorded only after the run
    res["seeds_used"] = {"selection_S": seed, "tie_break_odev": odev_seed}
    _write(out, res, kept, ai, ctrl, comps)
    return res


def _recipe(nm, spec, ai, ctrl, comps) -> dict:
    for e in ai + [e for v in ctrl.values() for e in v]:
        if e["name"] == nm:
            return {k: e[k] for k in ("author", "name", "kind", "path", "archived_path", "class", "params", "theta",
                                      "source_sha256") if k in e}
    meta = spec.meta or {}
    return {"name": nm, "family": spec.family, "meta": {k: v for k, v in meta.items() if k != "factory"}}


def _write(out: Path, res: dict, kept, ai, ctrl, comps) -> None:
    tmp = out.with_name(out.name + f".tmp-{os.getpid()}")
    tmp.mkdir(parents=True)
    try:
        (tmp / "selection.json").write_text(json.dumps(res, indent=1, allow_nan=False, default=float))
        (tmp / "ranking_set.json").write_text(json.dumps(
            {"members": [{**info, "recipe": _recipe(nm, sp, ai, ctrl, comps)} for nm, sp, info in kept],
             "aliases": res["ranking_set_aliases"]}, indent=1, allow_nan=False, default=str))
        (tmp / "summary.md").write_text(_summary_md(res))
        os.rename(tmp, out)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def _summary_md(res: dict) -> str:
    L = ["# Selection (protocol 7)", "", f"S at n = {res['n']} per role per opponent, CRN seed {res['seed']}, "
         f"weights {res['weights']}. Simulation SEs only.", ""]
    for key, title in (("A_star", "AI winner A*"), ("C_star", "Strongest non-AI comparator C*")):
        r = res.get(key)
        if r:
            L += [f"## {title}", "", f"Winner **{r['winner']}** (top S {r['top_S']:.3f}; tied within "
                  f"{dc.DELTA_TIE_SE} SE: {', '.join(t['name'] for t in r['tied'])}; tie-break: {r['tie_break']}).",
                  "LOO leader changes: " + (", ".join(x["removed"] for x in r.get("loo", []) if x["changes_leader"])
                                            or "none") + ".", ""]
    for K, w in res["control_winners"].items():
        L.append(f"- control seed {K}: {w['winner']} (S {w['top_S']:.3f}, tie-break: {w['tie_break']})")
    L += ["", "## Ranking set", ""] + [f"- {m['name']}: {m['role']}" for m in res["ranking_set"]]
    if res["ranking_set_aliases"]:
        L += ["", "Behaviorally identical (dropped -> kept): " +
              ", ".join(f"{a} -> {b}" for a, b in res["ranking_set_aliases"].items())]
    return "\n".join(L) + "\n"


def _eligibility(e: dict) -> bool:
    from .firewall import check_strategy
    if e["kind"] != "file":
        return True
    path = e.get("archived_path") or e["path"]
    return bool(check_strategy(path, e.get("class"), e.get("params") or {}).passed)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.selection", description=__doc__.split("\n")[0])
    ap.add_argument("--ai-final-gen", type=int, required=True)
    ap.add_argument("--control-final-gen", type=int, default=None)
    ap.add_argument("--arena-archive", default="arena_private")
    ap.add_argument("--control-root", default="control")
    ap.add_argument("--tuning-root", default="tuning")
    ap.add_argument("--out", default="selection")
    ap.add_argument("--n", type=int, default=dc.N_SELECT)
    ap.add_argument("--processes", type=int, default=4)
    ap.add_argument("--seeds", default=None, help="production seed file (default: $NEGOTIATION_SEEDS)")
    ap.add_argument("--skip-eligibility", action="store_true", help="do not re-run check_strategy on AI files")
    ap.add_argument("--no-oracle", action="store_true", help="keep the top S on ties (record says so)")
    a = ap.parse_args(argv)
    res = run_selection(ai_final_gen=a.ai_final_gen, control_final_gen=a.control_final_gen, out=a.out,
                        arena_archive=a.arena_archive, control_root=a.control_root, tuning_root=a.tuning_root,
                        n=a.n, seeds=a.seeds, processes=a.processes,
                        eligibility=None if a.skip_eligibility else _eligibility,
                        use_oracle=not a.no_oracle)
    print(_summary_md(res))
    return 0


if __name__ == "__main__":  # pragma: no cover
    from negotiation import runtime as _runtime
    _runtime.ensure_hashseed()
    sys.exit(main())
