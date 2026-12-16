#!/usr/bin/env python
"""Pre-freeze selection of iteration 2 (protocol v2 section 5.4). Coordinator-only.

    PYTHONPATH=src python scripts/coordinator/iter2_selection.py candidates --last-gen G
    PYTHONPATH=src python scripts/coordinator/iter2_selection.py rescore --seeds-file .sealed/iter2/seeds.json
    PYTHONPATH=src python scripts/coordinator/iter2_selection.py select  --seeds-file .sealed/iter2/seeds.json
    PYTHONPATH=src python scripts/coordinator/iter2_selection.py ranking-set --seeds-file ... --tiers T --derived D
    PYTHONPATH=src python scripts/coordinator/iter2_selection.py check-close --gen G --seeds-file ...   (cross-check)
    PYTHONPATH=src python scripts/coordinator/iter2_selection.py attackers-file --last-gen G

Steps (every one resumable: per-candidate cache files under ``--out``, default ``iter2/selection/``):

1. ``candidates``: every candidate with its class and entry dict (final2's entry format): ``ai`` (the active main
   and exploration entries at league close G), ``control`` (generation G's leader of every control seed that
   completed generations 0..G), ``pocket`` (each pocket seed's ``best.json``, if any), ``theory`` (the four E2
   theory strategies), ``published`` (the 24 F2 instances), ``tactics`` (the 24 F2 variants), every fixed-suite
   ``holdout(delta)`` (class ``tactics``, flag ``holdout_variant``) and never-trade (class ``tactics``, flag
   ``never_trade``). The league attackers of all generations <= G form the league part of A_final; they are
   also written to ``iter2/league/attackers.json`` (``[{name, entry, author, ...}]``: final2's format plus the
   fields ``control2.league_attackers`` reads) when that file is missing or lacks some of them.
2. ``rescore``: every candidate on A_final (fixed suite + every league attacker) with the league close's own
   scoring function (``league._score_task``: U(F2) via ``score2.pool_value``, stratum-weighted; S_adv via
   ``score2.adversarial_value``, c* per role, 0.5-point tie band, own-agent attackers excluded; screen every
   attacker, re-score the top 3) at n = 20,000 per role at every stage (pool, screen and top), on sub-seeds of
   ``selection_rescore`` derived exactly as the close derives them from ``close_gG``. S2 = U/2 + S_adv/2.
3. ``select``: for each pool (A* = all ``ai``; island champions; C* = all non-AI classes; each non-AI class;
   the ``holdout`` variants) the top 5 by rescored S2, then S2_sel = U(F2)/2 + S_adv(fixed suite + one fresh
   O_dev attacker built against the candidate)/2. O_dev = ``oracle.dev_challenger`` with the league's budget
   (``league.ODEV_N``, ``ODEV_BUDGET``, ``ODEV_REEVAL_N``) on a seed derived from ``selection_tiebreak`` and the
   candidate's name; it is searched once per candidate (cached). Tie rule: candidates within 2 paired
   simulation SE of the top on S2_sel go to the lower X_dev = U(F2) - S_adv(c*), both re-evaluated on
   ``selection_tiebreak`` (c* per role = the attacker chosen in S2_sel on the rescore seed).
4. ``ranking-set``: scores the derived members (ablations, distilled A*) the same way, chooses T* by the two-step
   rule among the tier-1/2 candidates (all non-AI candidates, the best holdout variant, the distilled A*),
   deduplicates behaviourally identical members (``final2._behaviour_task``: own actions against every F2 member,
   both roles, n = 200, seed ``selection_rescore``) and writes ``iter2/freeze/ranking_set.json`` (final2 format),
   the learning file (island leaders of every close, with entries) and checks both with final2's parsers.

Shares of the pie (%), as the league reports. Seeds are read from ``--seeds-file`` (keys ``selection_rescore``
and ``selection_tiebreak``); their values are never printed or written: outputs record key names and the
SHA-256 of the seed file (as final2's Manifest 1 does). No live LLM calls; deterministic given the seeds.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import os
import re
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from negotiation import final as F1  # noqa: E402
from negotiation import final2 as FF  # noqa: E402
from negotiation import league as L  # noqa: E402
from negotiation import score2  # noqa: E402
from negotiation.e2 import E2, share_pct  # noqa: E402
from negotiation.parallel import context, fork_map  # noqa: E402
from negotiation.seeds import derive  # noqa: E402

FORMAT = "iter2-selection/v1"
N_SEL = 20_000                     # protocol 5.4: n = 20,000 per role
TOP = 5                            # protocol 5.4 step 1: top 5 by S2 on A_final
TIE_SE = 2.0                       # protocol 5.4 tie rule: within 2 simulation SE
KEY_RESCORE, KEY_TIEBREAK = "selection_rescore", "selection_tiebreak"
TAG_SEL_ADV, TAG_TIE_POOL, TAG_TIE_ADV, TAG_ODEV = 21, 31, 32, 41
NON_AI = ("control", "pocket", "theory", "published", "tactics")
THEORY = (("PP_E2", "pp_e2_spec", "posted price (theory, E2)"), ("D_E2", "d_e2_spec", "last-offer deadline (theory, E2)"),
          ("CSB_E2", "csb_e2_spec", "Chatterjee-Samuelson shaded Boulware (theory, E2)"),
          ("AGD_E2", "agd_e2_spec", "Abreu-Gul deadline (theory, E2)"))
CONTROL_SEEDS = 5
POCKET_SEEDS = 3


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _canon(x) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(L._clean(obj), indent=1, allow_nan=False) + "\n")
    os.replace(tmp, path)


def _read(path):
    return json.loads(Path(path).read_text())


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[:60] + "-" + _sha(name)[:10]


def _stable(name: str) -> int:
    return int.from_bytes(hashlib.sha256(name.encode()).digest()[:4], "little")


def _rel(p: Path, root: Path) -> str:
    p = Path(p).resolve()
    try:
        return p.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return str(p)


def _f(x, d=1):
    return "-" if x is None else f"{x:.{d}f}"


@dataclasses.dataclass
class Opts:
    root: Path
    league_root: Path
    control_root: Path
    out: Path
    processes: int = 3
    n: int = N_SEL                      # pool and top-attacker re-score, per role
    n_screen: int = N_SEL               # every attacker of A_final (the close screens at 2,000)
    top_k: int = L.TOP_K                # attackers re-scored after the screen (as the close)
    top: int = TOP
    odev_n: int = L.ODEV_N
    odev_budget: int = L.ODEV_BUDGET
    odev_reeval_n: int = L.ODEV_REEVAL_N
    behaviour_n: int = FF.Budget().behaviour_n

    def settings(self) -> dict:
        return {"n_pool": self.n, "n_screen": self.n_screen, "n_top": self.n, "top_k_attackers": self.top_k,
                "top": self.top, "odev_n": self.odev_n, "odev_budget_games": self.odev_budget,
                "odev_reeval_n": self.odev_reeval_n, "tie_rule_se": TIE_SE, "tie_n": self.n,
                "behaviour_n": self.behaviour_n, "unit": "share of the pie (%)"}


# ---------------------------------------------------------------------------
# Seeds (values never printed or written)
# ---------------------------------------------------------------------------
def load_seeds(path, out: Path | None = None) -> dict:
    raw = Path(path).read_bytes()
    d = json.loads(raw)
    s = {}
    for k in (KEY_RESCORE, KEY_TIEBREAK):
        v = d.get(k)
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise SystemExit(f"seed file: key {k!r} missing or not a non-negative integer")
        s[k] = int(v)
    s["_file_sha256"] = hashlib.sha256(raw).hexdigest()
    if out is not None:            # a cache directory belongs to one seed file
        p = Path(out) / "seed_file.json"
        if p.exists():
            if _read(p)["seed_file_sha256"] != s["_file_sha256"]:
                raise SystemExit(f"{p}: this output directory was computed with another seed file")
        else:
            _write_json(p, {"seed_file_sha256": s["_file_sha256"], "keys": [KEY_RESCORE, KEY_TIEBREAK]})
    return s


# ---------------------------------------------------------------------------
# Entries and specs
# ---------------------------------------------------------------------------
def _fac(module, qualname, **kw) -> dict:
    return {"kind": "factory", "module": module, "qualname": qualname, "kwargs": kw}


def build_spec(c: dict, root: Path):
    """The StrategySpec final2 will build for this candidate (``final.build_spec``)."""
    return F1.build_spec(c["name"], c["entry"], c.get("author") or c["class"], root)


def _league_entry(p: dict, league_root: Path, root: Path) -> dict:
    return {"kind": "file", "path": _rel(Path(league_root) / p["dir"] / p["file"], root), "class": p.get("class"),
            "params": p.get("params") or {}, "source_sha256": p["source_sha256"]}


def _close(league_root: Path, g: int) -> dict:
    p = L.gen_dir(league_root, g) / "close" / "results.json"
    if not p.exists():
        raise SystemExit(f"{p} does not exist: league close {g} is missing")
    return _read(p)


def ai_candidates(o: Opts, G: int) -> list:
    res = _close(o.league_root, G)
    out = []
    for p in res["candidates"]:
        out.append({"name": p["name"], "class": "ai", "entry": _league_entry(p, o.league_root, o.root),
                    "author": p["agent"], "island": p["island"], "slot": p["slot"], "generation": p["generation"],
                    "carried_over": bool(p.get("carried_over")), "identity": p["identity"],
                    "plain_name": f"{p['agent']} {p['entry_id']} (generation {p['generation']}, island {p['island']})"})
    return out


def league_attackers(o: Opts, G: int) -> list:
    """Every league attacker entry eligible at a close <= G (the closes accumulate them; checked)."""
    seen = {}
    for g in range(G + 1):
        for p in _close(o.league_root, g)["attacker_entries"]:
            if p["name"] in seen and seen[p["name"]]["identity"] != p["identity"]:
                raise SystemExit(f"league attacker {p['name']} changed between closes")
            seen[p["name"]] = p
    last = {p["name"] for p in _close(o.league_root, G)["attacker_entries"]}
    if set(seen) - last:
        raise SystemExit(f"attackers missing from close {G}: {sorted(set(seen) - last)}")
    return [dict(seen[k]) for k in sorted(seen)]


def attackers_file_rows(o: Opts, atts: list, path: Path) -> list:
    """final2's ``[{name, entry, author}]`` plus control2's fields (``path`` relative to the file's directory
    when that is the league root, else absolute; class, params, sha256, generation)."""
    here = Path(path).resolve().parent == Path(o.league_root).resolve()
    return [{"name": p["name"], "author": p["agent"], "island": p["island"], "generation": p["generation"],
             "entry": _league_entry(p, o.league_root, o.root),
             "path": (Path(p["dir"]) / p["file"]).as_posix() if here else str((Path(o.league_root) / p["dir"] /
                                                                              p["file"]).resolve()),
             "class": p.get("class"), "params": p.get("params") or {}, "sha256": p["source_sha256"]} for p in atts]


def write_attackers_file(o: Opts, G: int, path: Path) -> dict:
    """Write or extend the league attackers file; never drops or changes a listed attacker."""
    rows = attackers_file_rows(o, league_attackers(o, G), path)
    old = []
    if path.exists():
        raw = _read(path)
        old = raw.get("attackers", []) if isinstance(raw, dict) else raw
        new = {r["name"]: r for r in rows}
        for r in old:
            if r["name"] in new and r.get("sha256") not in (None, new[r["name"]]["sha256"]):
                raise SystemExit(f"{path}: {r['name']} differs from the league's entry")
        if {r["name"] for r in old} >= set(new):
            return {"path": str(path), "written": False, "n": len(old)}
        keep = [r for r in old if r["name"] not in new]
        rows = keep + rows
    _write_json(path, rows)
    return {"path": str(path), "written": True, "n": len(rows), "previous_n": len(old)}


def control_candidates(o: Opts, G: int) -> tuple:
    from negotiation import control2
    out, notes = [], []
    for k in range(1, CONTROL_SEEDS + 1):
        key = f"control_seed_{k}"
        kd = Path(o.control_root) / "matched" / key
        done = sorted(int(p.parent.name[4:]) for p in kd.glob("gen_*/summary.json")) if kd.exists() else []
        if not set(range(G + 1)) <= set(done):
            notes.append(f"{key}: not finished (completed generations {done}; needs 0..{G}); not a candidate")
            continue
        st = control2.status(key, root=o.control_root)
        lead = _read(kd / f"gen_{G:02d}" / "summary.json")["leader"]
        out.append({"name": lead["name"], "class": "control", "seed": k, "author": f"control2-{key}",
                    "entry": {"kind": "parametric", "theta": [float(x) for x in lead["theta"]]},
                    "S2_search": lead["S2_eval"], "lineage": lead.get("lineage"), "generation": G,
                    "games_used": st["games_used"],
                    "plain_name": f"matched-budget search, seed {k} (lineage {lead.get('lineage')}, generation {G})"})
    return out, notes


def pocket_candidates(o: Opts) -> tuple:
    out, notes = [], []
    for k in range(1, POCKET_SEEDS + 1):
        key = f"pocket_seed_{k}"
        p = Path(o.control_root) / "pocket" / key / "best.json"
        if not p.exists():
            notes.append(f"{key}: no pocket run ({_rel(p, o.root)} missing); not a candidate")
            continue
        b = _read(p)
        prm = dict(b["entry"]["params"])
        out.append({"name": f"pocket_{key}", "class": "pocket", "seed": k, "author": "pocket",
                    "entry": _fac("negotiation.tactics", "pocket_spec", **prm), "S2_search": b.get("S2_final_seed"),
                    "plain_name": f"pocket rule, seed {k}"})
    return out, notes


def fixed_candidates() -> list:
    from negotiation import attackers as am
    from negotiation import tactics
    from negotiation.literature import registry_e2 as reg
    out = []
    for nm, fn, plain in THEORY:
        out.append({"name": nm, "class": "theory", "author": "theory",
                    "entry": _fac("negotiation.theory_delegates_e2", fn), "plain_name": plain})
    for fam in reg.F2_PARAMS:
        for inst in (1, 2):
            out.append({"name": f"l2-{fam}-{inst}", "class": "published", "author": "published",
                        "entry": _fac("negotiation.literature.registry_e2", "_spec", family=fam, instance=inst),
                        "plain_name": f"{fam} (published agent, instance {inst})"})
    for fam in tactics.FAMILIES:
        for nm, prm in tactics.variants(fam, "dev"):
            out.append({"name": nm, "class": "tactics", "author": "tactics",
                        "entry": _fac("negotiation.tactics", "tactic_spec", family=fam, name=nm, **prm),
                        "plain_name": f"{tactics.PLAIN_NAMES[fam]} ({nm})"})
    for d in am.HOLDOUT_DELTAS:
        out.append({"name": f"holdout({d})", "class": "tactics", "holdout_variant": True, "author": "tactics",
                    "entry": _fac("negotiation.attackers", "holdout_spec", delta=int(d)),
                    "plain_name": f"holdout, final offer {d} points from the opponent's last price"})
    out.append({"name": "never_trade", "class": "tactics", "never_trade": True, "author": "tactics",
                "entry": _fac("negotiation.theory_delegates", "never_trade_spec"), "plain_name": "never trade"})
    return out


# ---------------------------------------------------------------------------
# Opponent sets (exactly the close's)
# ---------------------------------------------------------------------------
class Env:
    def __init__(self, o: Opts, G: int, pool=None, suite=None, att_entries=None):
        lc = L.LeagueConfig.load(o.league_root)
        if pool is None:
            pool, self.pool_src = L.pool_members(lc.pool, E2)
        else:
            self.pool_src = "argument"
        if suite is None:
            suite, self.suite_src = L.fixed_suite(lc.fixed_suite, E2)
        else:
            self.suite_src = "argument"
        self.pool = [L._as_member(m) for m in pool]
        self.suite = list(suite)
        self.fixed_names = [s.name for s in self.suite]
        att_entries = league_attackers(o, G) if att_entries is None else att_entries
        self.att_entries = sorted(att_entries, key=lambda e: e["name"])
        self.attackers = {s.name: s for s in self.suite}
        for e in self.att_entries:
            self.attackers[e["name"]] = L.entry_spec(L._entry_from_public(o.league_root, e))
        self.att_agent = {e["name"]: e["agent"] for e in self.att_entries}
        self.set_id = _sha(_canon({"pool": [[s, c, sp.name] for s, c, sp in self.pool], "fixed": self.fixed_names,
                                   "league": [[e["name"], e["identity"]] for e in self.att_entries]}))

    def describe(self) -> dict:
        return {"pool": {"n": len(self.pool), "source": self.pool_src}, "fixed_suite": {"n": len(self.fixed_names),
                "source": self.suite_src}, "league_attackers": [e["name"] for e in self.att_entries],
                "n_attackers": len(self.attackers), "set_id": self.set_id}


# ---------------------------------------------------------------------------
# Step 1: the close's S2 (league._score_task) at selection n and seed
# ---------------------------------------------------------------------------
def close_subseeds(seed: int) -> dict:
    """The sub-seeds the close derives from its seed (``league._TAG``, as in ``close_generation``)."""
    return {k: derive(int(seed), v) for k, v in L._TAG.items() if k != "odev"}


def _row(c: dict, r: dict) -> dict:
    p, a, af = r["pool"], r["adv"], r["adv_fixed"]
    return {"name": c["name"], "class": c["class"], "author": c.get("author"), "island": c.get("island"),
            "S2": 0.5 * p["U"] + 0.5 * a["S_adv"], "U": p["U"], "U_se": p.get("U_se"), "S_adv": a["S_adv"],
            "S_adv_se": a.get("S_adv_se"), "cstar": a["cstar"], "cstar_roles": a.get("cstar_roles"),
            "S_adv_no_tie": a.get("S_adv_no_tie"),
            "S2_no_tie": 0.5 * p["U"] + 0.5 * a["S_adv_no_tie"] if a.get("S_adv_no_tie") is not None else None,
            "own_attackers_excluded": r["excluded_own"], "n_attackers": r["n_attackers"],
            "S_adv_fixed": af["S_adv"], "cstar_fixed": af["cstar"], "per_stratum": p["per_stratum"],
            "worst_stratum": min(p["per_stratum"].values()) if p["per_stratum"] else None,
            "deal_rate": p["deal_rate"], "efficiency": p["efficiency"], "mean_round": p["mean_round"],
            "top_attackers": a["per_attacker"]}


def _score_games(n_pool_members, n_att, n_pool, n_screen, n_top, top_k) -> int:
    """As the close counts them (``close_games``: pool, attack_screen, attack_top)."""
    return int(n_pool_members * 2 * n_pool + n_att * 2 * n_screen + 2 * top_k * 2 * n_top)


def _rescore_task(i):
    c = context()
    f = Path(c["cache_files"][i])
    t0 = time.time()
    r = L._score_task(i)                     # the close's own scoring function
    row = _row(c["cmeta"][i], r)
    row.update(games=_score_games(len(c["pool"]), r["n_attackers"], c["n_pool"], c["n_screen"], c["n_top"],
                                  c["top_k"]), seconds=round(time.time() - t0, 2), cache_key=c["keys"][i])
    if c.get("write", True):
        _write_json(f, row)
    return row


def score_s2(cands: list, specs: list, env: Env, seed: int, *, n_pool, n_screen, n_top, top_k, processes=1,
             cache_dir: Path | None = None, tag: str = "") -> tuple:
    """S2 of every candidate exactly as ``league.close_generation`` scores it (``league._score_task``), on the
    sub-seeds of ``seed``. Returns (rows, computed count). Cached per candidate under ``cache_dir``."""
    sub = close_subseeds(seed)
    keys, files = [], []
    for c in cands:
        k = _sha(_canon({"entry": c["entry"], "author": c.get("author"), "class": c["class"], "set": env.set_id,
                         "n": [n_pool, n_screen, n_top, top_k], "seed_tag": tag}))
        keys.append(k)
        files.append(str(Path(cache_dir) / f"{_safe(c['name'])}.json") if cache_dir else "")
    rows = [None] * len(cands)
    todo = []
    for i, f in enumerate(files):
        if f and Path(f).exists() and _read(f).get("cache_key") == keys[i]:
            rows[i] = dict(_read(f), cached=True)
        else:
            todo.append(i)
    ctx = dict(cands=specs, pool=env.pool, attackers=env.attackers, fixed_names=env.fixed_names, config=E2,
               att_agent=env.att_agent, cand_agent=[c.get("author") if c["class"] == "ai" else None for c in cands],
               seeds=sub, n_pool=n_pool, n_screen=n_screen, n_top=n_top, top_k=top_k, cmeta=cands, keys=keys,
               cache_files=files, write=bool(cache_dir))
    for i, r in zip(todo, fork_map(_rescore_task, todo, ctx, processes, chunksize=1)):
        rows[i] = dict(r, cached=False)
    return rows, len(todo)


# ---------------------------------------------------------------------------
# Step 2: S2_sel with a fresh O_dev attacker; tie records on selection_tiebreak
# ---------------------------------------------------------------------------
def odev_spec_from(rec: dict, target):
    """Rebuild the O_dev challenger exactly as ``oracle.dev_challenger`` builds it."""
    from negotiation.oracle import clone_spec, family_spec, role_split_spec
    nm = rec["name"]
    parts = {}
    for role in ("seller", "buyer"):
        r = rec["runs"][role]
        parts[role] = clone_spec(target, f"{nm}/{role}") if r["best_is_clone"] else \
            family_spec(np.asarray(r["best_theta"], float), f"{nm}/{role}")
    return role_split_spec(parts["seller"], parts["buyer"], nm)


def _odev(c, spec, o: dict, seed: int) -> dict:
    from negotiation.oracle import dev_challenger
    t0 = time.time()
    nm = f"odev_vs_{c['name']}"
    r = dev_challenger(spec, config=E2, n=o["odev_n"], budget_games=o["odev_budget"], seed=seed,
                       reeval_n=o["odev_reeval_n"], processes=1, name=nm)
    fr = r.fresh
    runs = {role: {"best_is_clone": bool(r.runs[role].best_is_clone),
                   "best_theta": None if r.runs[role].best_theta is None else [float(x) for x in r.runs[role].best_theta],
                   "best_u_c": float(r.runs[role].best_u_c), "evals": int(r.runs[role].evals)} for role in ("seller", "buyer")}
    return {"name": nm, "runs": runs, "evals_per_role": int(r.evals), "n": int(r.n), "budget_games": o["odev_budget"],
            "reeval_n": o["odev_reeval_n"], "S_adv_odev_fresh": float(share_pct(fr.u_d, E2)),
            "S_adv_odev_fresh_se": float(share_pct(fr.se_d, E2)), "odev_own_fresh": float(share_pct(fr.u_c, E2)),
            "games": int(2 * r.evals * r.n + 2 * o["odev_reeval_n"]), "seconds": round(time.time() - t0, 2),
            "seed_key": KEY_TIEBREAK}


def tie_arrays(spec, pool, picks: dict, n: int, pool_seed: int, adv_seed: int) -> tuple:
    """Per-match arrays on the tiebreak seed: U_i = the stratum-weighted F2 share of match i (member seeds
    ``score2.member_seed``, common to all candidates: paired), S_i = d's role-averaged share against the per-role
    c* (``picks``: {attacker role: spec}), on ``score2.attack_seed`` (paired)."""
    w = score2._weights(pool)
    U = np.zeros(n)
    for (st, cl, m), wm in zip(pool, w):
        r = score2.play_both_roles(spec, m, E2, n, score2.member_seed(pool_seed, st, cl, m.name))
        U += wm * share_pct(r["a_match"], E2)
    s = score2.attack_seed(adv_seed)
    res = {}
    for role, a in picks.items():
        if a.name not in res:
            res[a.name] = score2.play_both_roles(a, spec, E2, n, s)
    S = share_pct(0.5 * (res[picks["seller"].name]["b_vs_a_s_match"] + res[picks["buyer"].name]["b_vs_a_b_match"]), E2)
    return U, np.asarray(S, float), len(res)


def _sel_task(i):
    c = context()
    cand, spec, o = c["cands"][i], c["specs"][i], c["o"]
    files = c["files"][i]
    t0 = time.time()
    # (a) O_dev, once per candidate
    if Path(files["odev"]).exists() and _read(files["odev"]).get("cache_key") == c["odev_keys"][i]:
        od = _read(files["odev"])
        od_games = 0
    else:
        od = _odev(cand, spec, o, derive(c["tiebreak"], TAG_ODEV, _stable(cand["name"])))
        od["cache_key"] = c["odev_keys"][i]
        _write_json(files["odev"], od)
        od_games = od["games"]
    osp = odev_spec_from(od, spec)
    # (b) S_adv on the fixed suite + the O_dev attacker (rescore seed); S2_sel
    atts = list(c["suite"]) + [osp]
    av = score2.adversarial_value(spec, atts, E2, o["n"], derive(c["rescore"], TAG_SEL_ADV))
    by = {a.name: a for a in atts}
    picks = {r: by[nm] for r, nm in av["cstar_roles"].items()}
    U = c["U"][i]
    # (c) tie record: U and S_adv(c*) re-evaluated on selection_tiebreak
    Ui, Si, k = tie_arrays(spec, c["pool"], picks, o["n"], derive(c["tiebreak"], TAG_TIE_POOL),
                           derive(c["tiebreak"], TAG_TIE_ADV))
    np.savez_compressed(files["tie"], U=Ui.astype(np.float32), S=Si.astype(np.float32))
    games = od_games + len(atts) * 2 * o["n"] + len(c["pool"]) * 2 * o["n"] + k * 2 * o["n"]
    rec = {"name": cand["name"], "class": cand["class"], "S2": c["S2"][i], "U": U, "S_adv_sel": av["S_adv"],
           "S_adv_sel_se": av["S_adv_se"], "S2_sel": 0.5 * U + 0.5 * av["S_adv"], "cstar_sel": av["cstar"],
           "cstar_sel_roles": av["cstar_roles"], "odev_is_cstar": osp.name in av["cstar_roles"].values(),
           "S_adv_odev_fresh": od["S_adv_odev_fresh"], "odev_own_fresh": od["odev_own_fresh"],
           "U_tie": float(Ui.mean()), "S_adv_tie": float(Si.mean()), "X_dev": float(Ui.mean() - Si.mean()),
           "odev": {k2: od[k2] for k2 in ("name", "evals_per_role", "n", "budget_games", "reeval_n", "runs")},
           "games": int(games), "games_odev": int(od["games"]), "seconds": round(time.time() - t0, 2),
           "cache_key": c["sel_keys"][i]}
    _write_json(files["sel"], rec)
    return rec


def load_tie(files: dict):
    z = np.load(files["tie"])
    return z["U"].astype(np.float64), z["S"].astype(np.float64)


def two_step(names: list, s2: dict, sel: dict, ties: dict, top: int = TOP, se_mult: float = TIE_SE) -> dict:
    """Protocol 5.4 for one pool: the top ``top`` by S2 (step 1), then the top S2_sel (step 2), with the tie
    rule: candidates within ``se_mult`` paired simulation SE of the top on S2_sel go to the lower X_dev.
    ``ties[name] = (U_i, S_i)`` (per-match arrays on the tiebreak seed)."""
    if not names:
        return {"top": [], "winner": None, "note": "empty pool"}
    step1 = sorted(names, key=lambda nm: (-s2[nm], nm))[:top]
    lead = sorted(step1, key=lambda nm: (-sel[nm]["S2_sel"], nm))[0]
    UL, SL = ties[lead]
    table, tied = [], []
    for nm in step1:
        U, S = ties[nm]
        d = 0.5 * (UL - U) + 0.5 * (SL - S)
        se = float(d.std(ddof=1) / math.sqrt(d.size)) if nm != lead and d.size > 1 else 0.0
        gap = sel[lead]["S2_sel"] - sel[nm]["S2_sel"]
        is_tied = nm == lead or gap <= se_mult * se + 1e-12
        if is_tied:
            tied.append(nm)
        table.append({"name": nm, "S2": s2[nm], "S2_sel": sel[nm]["S2_sel"], "gap_to_top": gap, "paired_se": se,
                      "tied_with_top": bool(is_tied), "X_dev": sel[nm]["X_dev"]})
    winner = min(tied, key=lambda nm: (sel[nm]["X_dev"], nm)) if len(tied) > 1 else lead
    return {"top": step1, "top_by_S2_sel": lead, "tied": tied, "tie_break_used": len(tied) > 1,
            "tie_break_changed_winner": winner != lead, "winner": winner, "table": table}


class Selector:
    """Shared state of the step-2 caches."""

    def __init__(self, o: Opts, seeds: dict, env: Env):
        self.o, self.seeds, self.env = o, seeds, env
        self.dir = Path(o.out) / "cache"

    def files(self, name: str) -> dict:
        s = _safe(name)
        return {"odev": str(self.dir / "odev" / f"{s}.json"), "sel": str(self.dir / "sel" / f"{s}.json"),
                "tie": str(self.dir / "tie" / f"{s}.npz")}

    def keys(self, c: dict) -> tuple:
        e = {"entry": c["entry"], "author": c.get("author"), "class": c["class"]}
        ok = _sha(_canon(dict(e, odev=[self.o.odev_n, self.o.odev_budget, self.o.odev_reeval_n])))
        sk = _sha(_canon(dict(e, odev=ok, n=self.o.n, suite=self.env.fixed_names, set=self.env.set_id)))
        return ok, sk

    def ensure(self, cands: list, rescored: dict) -> tuple:
        """S2_sel records (and tie arrays) for ``cands``; returns ({name: rec}, {name: (U_i, S_i)}, computed)."""
        for sub in ("odev", "sel", "tie"):
            (self.dir / sub).mkdir(parents=True, exist_ok=True)
        recs, todo = {}, []
        for i, c in enumerate(cands):
            f = self.files(c["name"])
            ok, sk = self.keys(c)
            if Path(f["sel"]).exists() and Path(f["tie"]).exists() and _read(f["sel"]).get("cache_key") == sk:
                recs[c["name"]] = dict(_read(f["sel"]), cached=True)
            else:
                todo.append(i)
        if todo:
            specs = [build_spec(c, self.o.root) for c in cands]
            ctx = dict(cands=cands, specs=specs, files=[self.files(c["name"]) for c in cands],
                       odev_keys=[self.keys(c)[0] for c in cands], sel_keys=[self.keys(c)[1] for c in cands],
                       o=dataclasses.asdict(self.o), suite=self.env.suite, pool=self.env.pool,
                       rescore=self.seeds[KEY_RESCORE], tiebreak=self.seeds[KEY_TIEBREAK],
                       U=[rescored[c["name"]]["U"] for c in cands], S2=[rescored[c["name"]]["S2"] for c in cands])
            for i, r in zip(todo, fork_map(_sel_task, todo, ctx, self.o.processes, chunksize=1)):
                recs[cands[i]["name"]] = dict(r, cached=False)
        ties = {c["name"]: load_tie(self.files(c["name"])) for c in cands}
        return recs, ties, len(todo)


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------
def cmd_candidates(o: Opts, G: int, attackers_path: Path) -> dict:
    t0 = time.time()
    notes = []
    ai = ai_candidates(o, G)
    ctrl, n1 = control_candidates(o, G)
    pk, n2 = pocket_candidates(o)
    notes += n1 + n2
    if not pk:
        notes.append("pocket runs are missing: class (c) has no candidate")
    if len(ctrl) < CONTROL_SEEDS:
        notes.append(f"only {len(ctrl)} of {CONTROL_SEEDS} control seeds finished generations 0..{G}")
    cands = ai + ctrl + pk + fixed_candidates()
    names = [c["name"] for c in cands]
    if len(set(names)) != len(names):
        raise SystemExit(f"duplicate candidate names: {sorted({n for n in names if names.count(n) > 1})}")
    for c in cands:                                   # every entry must build as final2 builds it
        build_spec(c, o.root)
    atts = league_attackers(o, G)
    af = write_attackers_file(o, G, attackers_path)
    counts = {}
    for c in cands:
        k = c["class"] + (" (holdout variant)" if c.get("holdout_variant") else "") + \
            (" (never-trade)" if c.get("never_trade") else "")
        counts[k] = counts.get(k, 0) + 1
    out = {"format": FORMAT, "step": "candidates", "last_generation": G, "generated_utc": _now(),
           "counts": counts, "notes": notes, "candidates": cands,
           "league_attackers": [{"name": a["name"], "author": a["agent"], "island": a["island"],
                                 "generation": a["generation"], "identity": a["identity"]} for a in atts],
           "attackers_file": dict(af, path=_rel(Path(af["path"]), o.root)), "n": None, "seed_keys": [],
           "games": 0, "elapsed_seconds": round(time.time() - t0, 2)}
    _write_json(Path(o.out) / "candidates.json", out)
    return out


def _load_candidates(o: Opts) -> dict:
    p = Path(o.out) / "candidates.json"
    if not p.exists():
        raise SystemExit(f"{p} missing: run the 'candidates' step first")
    return _read(p)


def _rescore(o: Opts, seeds: dict, cands: list, env: Env) -> tuple:
    specs = [build_spec(c, o.root) for c in cands]
    return score_s2(cands, specs, env, seeds[KEY_RESCORE], n_pool=o.n, n_screen=o.n_screen, n_top=o.n,
                    top_k=o.top_k, processes=o.processes, cache_dir=Path(o.out) / "cache" / "rescore",
                    tag=KEY_RESCORE)


def cmd_rescore(o: Opts, seeds: dict) -> dict:
    t0 = time.time()
    cd = _load_candidates(o)
    env = Env(o, cd["last_generation"])
    rows, computed = _rescore(o, seeds, cd["candidates"], env)
    rows.sort(key=lambda r: (-r["S2"], r["name"]))
    for k, r in enumerate(rows, 1):
        r["rank"] = k
    out = {"format": FORMAT, "step": "rescore", "last_generation": cd["last_generation"], "settings": o.settings(),
           "seed_keys": {"rescore": KEY_RESCORE}, "seed_file_sha256": seeds["_file_sha256"],
           "method": "league._score_task (the close's scoring) on A_final = fixed suite + every league attacker "
                     "<= G; own-agent attackers excluded for ai candidates; sub-seeds of selection_rescore derived "
                     "as the close derives them",
           "opponents": env.describe(), "rows": rows, "computed": computed, "cached": len(rows) - computed,
           "games": {"total_attributed": int(sum(r["games"] for r in rows)),
                     "this_run": int(sum(r["games"] for r in rows if not r["cached"]))},
           "finished_utc": _now(), "elapsed_seconds": round(time.time() - t0, 2)}
    _write_json(Path(o.out) / "rescore.json", out)
    (Path(o.out) / "rescore.md").write_text(rescore_md(out))
    return out


def rescore_md(res: dict) -> str:
    s = res["settings"]
    L_ = [f"# Selection re-score on A_final (league close {res['last_generation']})", "",
          f"Shares of the pie (%). S2 = U/2 + S_adv/2. U against F2 (strata weighted equally) at n = {s['n_pool']:,} "
          f"per role per member; S_adv against the fixed suite and every league attacker ({res['opponents']['n_attackers']} "
          f"attackers), every attacker at n = {s['n_screen']:,} per role, the top {s['top_k_attackers']} re-scored at "
          f"n = {s['n_top']:,}; c* per role with the 0.5-point tie band; an entry's own agent's attackers never count. "
          f"Seed key: `{res['seed_keys']['rescore']}`. Games: {res['games']['total_attributed']:,} "
          f"({res['games']['this_run']:,} this run); {res['elapsed_seconds']:.0f} s.", "",
          "| rank | candidate | class | author / island | S2 | U | S_adv | c* | S_adv fixed | S2 (no tie) | worst stratum |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        who = r["author"] + (f" / {r['island']}" if r.get("island") else "")
        L_.append(f"| {r['rank']} | {r['name']} | {r['class']} | {who} | {_f(r['S2'])} | {_f(r['U'])} | "
                  f"{_f(r['S_adv'])} | {r['cstar']} | {_f(r['S_adv_fixed'])} | {_f(r.get('S2_no_tie'))} | "
                  f"{_f(r['worst_stratum'])} |")
    return "\n".join(L_) + "\n"


def _pools(cands: list) -> dict:
    """The selection pools of protocol 5.4 (holdout variants and never-trade are not class-(f) candidates)."""
    by = lambda f: [c["name"] for c in cands if f(c)]  # noqa: E731
    plain = lambda c: not c.get("holdout_variant") and not c.get("never_trade")  # noqa: E731
    pools = {"A_star": by(lambda c: c["class"] == "ai")}
    for isl in sorted({c["island"] for c in cands if c["class"] == "ai"}):
        pools[f"island_{isl}"] = by(lambda c, s=isl: c["class"] == "ai" and c["island"] == s)
    pools["C_star"] = by(lambda c: c["class"] in NON_AI and plain(c))
    for k in NON_AI:
        pools[f"class_{k}"] = by(lambda c, s=k: c["class"] == s and plain(c))
    pools["holdout"] = by(lambda c: c.get("holdout_variant"))
    return pools


def _rescored(o: Opts) -> dict:
    p = Path(o.out) / "rescore.json"
    if not p.exists():
        raise SystemExit(f"{p} missing: run the 'rescore' step first")
    return {r["name"]: r for r in _read(p)["rows"]}


def cmd_select(o: Opts, seeds: dict) -> dict:
    t0 = time.time()
    cd = _load_candidates(o)
    rs = _rescored(o)
    cands = cd["candidates"]
    missing = [c["name"] for c in cands if c["name"] not in rs]
    if missing:
        raise SystemExit(f"not re-scored: {missing[:5]}... (re-run 'rescore')")
    env = Env(o, cd["last_generation"])
    pools = _pools(cands)
    s2 = {nm: rs[nm]["S2"] for nm in rs}
    need = sorted({nm for p in pools.values() for nm in sorted(p, key=lambda x: (-s2[x], x))[:o.top]})
    by = {c["name"]: c for c in cands}
    sel = Selector(o, seeds, env)
    recs, ties, computed = sel.ensure([by[nm] for nm in need], rs)
    results = {k: two_step(v, s2, recs, ties, o.top) for k, v in pools.items()}
    out = {"format": FORMAT, "step": "select", "last_generation": cd["last_generation"], "settings": o.settings(),
           "seed_keys": {"rescore": KEY_RESCORE, "tiebreak": KEY_TIEBREAK, "odev": f"derive({KEY_TIEBREAK}, "
                         f"{TAG_ODEV}, sha256(name)[:4])"}, "seed_file_sha256": seeds["_file_sha256"],
           "pools": {k: {"size": len(v), **results[k]} for k, v in pools.items()},
           "winners": {k: r["winner"] for k, r in results.items()},
           "records": {nm: recs[nm] for nm in need}, "computed": computed, "cached": len(need) - computed,
           "games": {"total_attributed": int(sum(recs[nm]["games"] for nm in need)),
                     "this_run": int(sum(recs[nm]["games"] for nm in need if not recs[nm].get("cached")))},
           "finished_utc": _now(), "elapsed_seconds": round(time.time() - t0, 2)}
    _write_json(Path(o.out) / "selection.json", out)
    (Path(o.out) / "selection.md").write_text(selection_md(out))
    return out


POOL_TITLES = {"A_star": "A* (every active main and exploration entry)", "C_star": "C* (classes b-f)",
               "holdout": "best holdout variant", "T_star": "T* (tier 1 or 2)"}


def selection_md(res: dict) -> str:
    s = res["settings"]
    L_ = [f"# Selection (protocol v2 5.4), league close {res['last_generation']}", "",
          "Shares of the pie (%). Step 1: the top 5 of each pool by S2 on A_final (`rescore.md`). Step 2: "
          "S2_sel = U(F2)/2 + S_adv(fixed suite + one fresh O_dev attacker built against the candidate)/2; O_dev = "
          f"{s['odev_budget_games']:,} search games at n = {s['odev_n']:,}, re-evaluated at n = {s['odev_reeval_n']:,}, "
          f"seed derived from `{KEY_TIEBREAK}` and the candidate's name. Tie rule: within {TIE_SE:g} paired simulation "
          f"SE of the top on S2_sel (U and S_adv(c*) re-evaluated on `{KEY_TIEBREAK}`, n = {s['tie_n']:,}) the lower "
          "X_dev = U - S_adv(c*) wins.", "",
          f"Games: {res['games']['total_attributed']:,} ({res['games']['this_run']:,} this run); "
          f"{res['elapsed_seconds']:.0f} s.", ""]
    for k, p in res["pools"].items():
        L_ += [f"## {POOL_TITLES.get(k, k.replace('_', ' '))}", ""]
        if not p.get("top"):
            L_ += [f"Empty pool ({p.get('note', 'no candidates')}).", ""]
            continue
        L_ += [f"Pool size {p['size']}. **Winner: {p['winner']}**"
               + (f" (tie rule used among {', '.join(p['tied'])}"
                  + ("; it changed the winner from " + p['top_by_S2_sel'] if p['tie_break_changed_winner'] else "")
                  + ")" if p["tie_break_used"] else "") + ".", "",
               "| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | "
               "tied | X_dev |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for t in p["table"]:
            r = res["records"][t["name"]]
            L_.append(f"| {t['name']} | {_f(t['S2'])} | {_f(t['S2_sel'])} | {_f(r['U'])} | {_f(r['S_adv_sel'])} | "
                      f"{r['cstar_sel']} | {_f(r['S_adv_odev_fresh'])} | {_f(t['gap_to_top'], 2)} | "
                      f"{_f(t['paired_se'], 2)} | {'yes' if t['tied_with_top'] else 'no'} | {_f(t['X_dev'])} |")
        L_.append("")
    return "\n".join(L_)


# ---------------------------------------------------------------------------
# Ranking set
# ---------------------------------------------------------------------------
def _derived(o: Opts, path) -> tuple:
    """``{"ablations": {"H1": {"name", "entry", ...}, ...}, "distilled": {"name", "entry", ...}}``."""
    d = _read(path)
    out, roles = [], {"ablations": {}}
    for h, m in sorted((d.get("ablations") or {}).items()):
        out.append({"name": m["name"], "class": "derived", "entry": m["entry"], "author": m.get("author", "auditor"),
                    "derived_role": h, "plain_name": m.get("plain_name", f"A* ablation {h}")})
        roles["ablations"][h] = m["name"]
    if d.get("distilled"):
        m = d["distilled"]
        out.append({"name": m["name"], "class": "derived", "entry": m["entry"], "author": m.get("author", "auditor"),
                    "derived_role": "distilled", "plain_name": m.get("plain_name", "distilled A* (cheat sheet)")})
        roles["distilled"] = m["name"]
    return out, roles


def learning_file(o: Opts, G: int) -> dict:
    gens = []
    for g in range(G + 1):
        res = _close(o.league_root, g)
        rows = {r["name"]: r for r in res["scores"]}
        lead = {}
        for isl, p in sorted(res["island_leaders"].items()):
            r = rows[p["name"]]
            lead[isl] = {"name": p["name"], "entry": _league_entry(p, o.league_root, o.root), "author": p["agent"],
                         "S2": r["S2"], "U_F2": r["U"], "S_adv": r["S_adv"]}
        gens.append({"generation": g, "leaders": lead})
    return {"format": "iter2-learning-leaders/v1", "source": "island leaders of every league close (results.json)",
            "unit": "share of the pie (%)", "generations": gens}


def behaviour_hashes(specs: list, seed: int, n: int, processes: int) -> list:
    """``final2._behaviour_task`` (the leave-self-out definition): own actions against every F2 member. The pool
    comes from ``pools2.league_members`` ((stratum, cluster, spec), F2 in ``load_pool`` order): ``final2.f2_pool
    ("pools2")`` keeps (stratum, cluster, NAME) of pools2's 4-tuples and cannot be played."""
    from negotiation import pools2
    probe = list(pools2.league_members())
    return fork_map(FF._behaviour_task, range(len(specs)), dict(specs=specs, probe=probe, n=n, seed=seed), processes)


def cmd_ranking_set(o: Opts, seeds: dict, tiers_path, derived_path, freeze_dir: Path, attackers_path: Path,
                    learning_path: Path) -> dict:
    t0 = time.time()
    cd = _load_candidates(o)
    G = cd["last_generation"]
    selp = Path(o.out) / "selection.json"
    if not selp.exists():
        raise SystemExit(f"{selp} missing: run 'select' first")
    sel_res = _read(selp)
    tiers = {k: int(v) for k, v in _read(tiers_path).items()}
    der, droles = _derived(o, derived_path)
    cands = cd["candidates"]
    by = {c["name"]: c for c in cands + der}
    if len(by) != len(cands) + len(der):
        raise SystemExit("a derived member's name collides with a candidate")
    env = Env(o, G)
    # rescore the derived members (step 1) the same way
    rs = _rescored(o)
    drows, dcomp = _rescore(o, seeds, der, env) if der else ([], 0)
    rs.update({r["name"]: r for r in drows})
    s2 = {nm: r["S2"] for nm, r in rs.items()}
    W = sel_res["winners"]
    A, best_hold = W["A_star"], W["holdout"]
    # T*: two-step among the tier-1/2 candidates of classes b-f, the best holdout variant, the distilled A*
    tpool_all = [c["name"] for c in cands if c["class"] in NON_AI and not c.get("holdout_variant")
                 and not c.get("never_trade")] + ([best_hold] if best_hold else []) + \
                ([droles["distilled"]] if droles.get("distilled") else [])
    untiered = [nm for nm in tpool_all if nm not in tiers]
    if untiered:
        raise SystemExit(f"tiers missing for T* candidates: {untiered}")
    tpool = [nm for nm in tpool_all if tiers[nm] <= 2]
    selector = Selector(o, seeds, env)
    need = sorted(tpool, key=lambda x: (-s2[x], x))[:o.top]
    recs, ties, tcomp = selector.ensure([by[nm] for nm in need], rs)
    tres = two_step(tpool, s2, recs, ties, o.top)
    # members and roles
    isl = {k[len("island_"):]: v["winner"] for k, v in sel_res["pools"].items() if k.startswith("island_")}
    C = W["C_star"]
    cbest = {}
    for k in NON_AI:
        w = W.get(f"class_{k}")
        if w:
            cbest[k] = w
    cc = by[C]["class"]
    notes = []
    if cbest.get(cc) != C:
        notes.append(f"class (C*'s class {cc}): its own two-step winner {cbest.get(cc)} is kept as a member; "
                     "the role class_best[{cc}] is C* (final2: C*'s class is represented by C*)")
    class_winner_extra = cbest.get(cc)
    cbest[cc] = C
    agent_best = {}
    for c in cands:
        if c["class"] == "ai":
            a = c["author"]
            if a not in agent_best or (s2[c["name"]], c["name"]) > (s2[agent_best[a]], agent_best[a]):
                agent_best[a] = c["name"]
    ctrl = {str(c["seed"]): c["name"] for c in cands if c["class"] == "control"}
    theory = [c["name"] for c in cands if c["class"] == "theory"]
    never = next(c["name"] for c in cands if c.get("never_trade"))
    order = [A] + [v for v in isl.values()] + sorted(agent_best.values()) + [C] + list(cbest.values()) + \
        ([class_winner_extra] if class_winner_extra else []) + list(ctrl.values()) + theory + \
        ([tres["winner"]] if tres["winner"] else []) + [m["name"] for m in der] + ([best_hold] if best_hold else []) + \
        [never]
    members = list(dict.fromkeys(nm for nm in order if nm))
    untiered = [nm for nm in members if nm not in tiers]
    if untiered:
        raise SystemExit(f"tiers missing for ranking-set members: {untiered}")
    roles = {"A_star": A, "C_star": C, "island_champions": isl, "class_best": cbest, "control_winners": ctrl,
             "agent_best": agent_best, "theory": theory, "best_holdout": best_hold, "never_trade": never}
    if tres["winner"]:
        roles["T_star"] = tres["winner"]
    if droles.get("distilled"):
        roles["distilled"] = droles["distilled"]
    roles["ablations"] = dict(droles["ablations"])
    # deduplicate behaviourally identical members
    specs = [build_spec(by[nm], o.root) for nm in members]
    hs = behaviour_hashes(specs, seeds[KEY_RESCORE], o.behaviour_n, o.processes)
    groups = {}
    for nm, h in zip(members, hs):
        groups.setdefault(h, []).append(nm)
    dedup, remap = [], {}
    for h, g in groups.items():
        if len(g) < 2:
            continue
        keep = g[0]                    # members are listed in role priority order
        for nm in g[1:]:
            if by[nm]["class"] == "derived" and by[nm].get("derived_role", "").startswith("H") and keep == A:
                roles["ablations"] = {k: v for k, v in roles["ablations"].items() if v != nm}
                dedup.append({"dropped": nm, "kept": keep, "note": "ablation identical to A*: not applicable"})
                remap[nm] = None
                continue
            if (by[keep]["class"] == "ai") != (by[nm]["class"] == "ai"):
                dedup.append({"dropped": None, "pair": [keep, nm], "note": "identical but of different arms: both kept"})
                continue
            remap[nm] = keep
            dedup.append({"dropped": nm, "kept": keep, "note": "behaviourally identical; roles point to the kept member"})

    def rm(x):
        if isinstance(x, dict):
            return {k: rm(v) for k, v in x.items() if not (isinstance(v, str) and v in remap and remap[v] is None)}
        if isinstance(x, list):
            return [rm(v) for v in x if not (isinstance(v, str) and v in remap and remap[v] is None)]
        return remap.get(x, x) if isinstance(x, str) else x
    roles = rm(roles)
    members = [nm for nm in members if nm not in remap]
    mem = []
    for nm in members:
        c, r = by[nm], rs[nm]
        m = {"name": nm, "plain_name": c.get("plain_name", nm), "entry": c["entry"], "class": c["class"],
             "tier": tiers[nm], "S2": r["S2"], "U_F2": r["U"], "S_adv": r["S_adv"], "author": c.get("author"),
             "island": c.get("island")}
        for k in ("holdout_variant", "never_trade", "derived_role", "seed"):
            if c.get(k) is not None:
                m[k] = c[k]
        rec = recs.get(nm) or sel_res["records"].get(nm)
        if rec:
            m["S2_sel"], m["X_dev"] = rec["S2_sel"], rec["X_dev"]
        mem.append(m)
    # side files
    freeze_dir.mkdir(parents=True, exist_ok=True)
    _write_json(learning_path, learning_file(o, G))
    af = write_attackers_file(o, G, attackers_path)
    rsj = {"format": FF.FORMAT_RANKING_SET, "members": mem, "roles": roles,
           "learning": _rel(learning_path, o.root), "attackers": _rel(attackers_path, o.root),
           "selection": {"last_generation": G, "settings": o.settings(),
                         "seed_keys": [KEY_RESCORE, KEY_TIEBREAK], "seed_file_sha256": seeds["_file_sha256"],
                         "T_star": {"pool_size": len(tpool), **tres}, "deduplicated": dedup, "notes": notes,
                         "games_this_run": int(sum(r["games"] for r in drows if not r.get("cached"))
                                               + sum(recs[nm]["games"] for nm in need if not recs[nm].get("cached"))),
                         "elapsed_seconds": round(time.time() - t0, 2), "built_utc": _now()}}
    # validate with final2's own parsers and spec builder
    rset = FF.parse_ranking_set(json.loads(json.dumps(L._clean(rsj))))
    FF.parse_learning(L._clean(learning_file(o, G)))
    for nm, m in rset.members.items():
        F1.build_spec(nm, m["entry"], m.get("author") or "ranking-set", o.root)
    rp = freeze_dir / "ranking_set.json"
    if rp.exists():
        old = _read(rp)
        strip = lambda d: {k: v for k, v in d.items() if k != "selection"}  # noqa: E731
        if _canon(strip(old)) != _canon(strip(L._clean(rsj))):
            raise SystemExit(f"{rp} exists with different members or roles: it is never overwritten")
    else:
        _write_json(rp, rsj)
    return {"ranking_set": str(rp), "members": len(mem), "roles": roles, "T_star": tres, "dedup": dedup,
            "attackers_file": af, "derived_rescored": dcomp, "T_star_step2_computed": tcomp}


def cmd_check_close(o: Opts, seeds_file, G: int, names=None) -> dict:
    """Cross-check: recompute close G's S2 of some entries (close seed and settings) with ``score_s2``."""
    res = _close(o.league_root, G)
    d = _read(seeds_file)
    seed = int(d[f"close_g{G}"])
    st = res["settings"]
    env = Env(o, G, att_entries=res["attacker_entries"])
    pc = [p for p in res["candidates"] if not names or p["name"] in names][:len(names) if names else 2]
    cands = [{"name": p["name"], "class": "ai", "author": p["agent"], "entry": _league_entry(p, o.league_root, o.root)}
             for p in pc]
    specs = [L.entry_spec(L._entry_from_public(o.league_root, p)) for p in pc]
    rows, _ = score_s2(cands, specs, env, seed, n_pool=st["n_pool"], n_screen=st["n_screen"], n_top=st["n_top"],
                       top_k=st["top_k"], processes=o.processes)
    stored = {r["name"]: r for r in res["scores"]}
    out = [{"name": r["name"], "S2": r["S2"], "S2_close": stored[r["name"]]["S2"],
            "match": abs(r["S2"] - stored[r["name"]]["S2"]) < 1e-9} for r in rows]
    return {"generation": G, "seed_key": f"close_g{G}", "rows": out, "all_match": all(x["match"] for x in out)}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--league-root", default="iter2/league")
    ap.add_argument("--control-root", default="iter2/control")
    ap.add_argument("--out", default="iter2/selection")
    ap.add_argument("--processes", type=int, default=3)
    ap.add_argument("--attackers-file", default="iter2/league/attackers.json")
    # overrides for tests only (production uses the protocol's values)
    ap.add_argument("--n", type=int, default=N_SEL)
    ap.add_argument("--n-screen", type=int, default=None)
    ap.add_argument("--top", type=int, default=TOP)
    ap.add_argument("--odev-n", type=int, default=L.ODEV_N)
    ap.add_argument("--odev-budget", type=int, default=L.ODEV_BUDGET)
    ap.add_argument("--odev-reeval-n", type=int, default=L.ODEV_REEVAL_N)
    ap.add_argument("--behaviour-n", type=int, default=FF.Budget().behaviour_n)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("candidates")
    p.add_argument("--last-gen", type=int, required=True)
    p = sub.add_parser("attackers-file")
    p.add_argument("--last-gen", type=int, required=True)
    for nm in ("rescore", "select"):
        sub.add_parser(nm).add_argument("--seeds-file", required=True)
    p = sub.add_parser("ranking-set")
    p.add_argument("--seeds-file", required=True), p.add_argument("--tiers", required=True)
    p.add_argument("--derived", required=True), p.add_argument("--freeze-dir", default="iter2/freeze")
    p.add_argument("--learning-out", default=None)
    p = sub.add_parser("check-close")
    p.add_argument("--seeds-file", required=True), p.add_argument("--gen", type=int, required=True)
    p.add_argument("--entry", action="append", default=[])
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    ab = lambda x: Path(x) if Path(x).is_absolute() else root / x  # noqa: E731
    o = Opts(root=root, league_root=ab(a.league_root), control_root=ab(a.control_root), out=ab(a.out),
             processes=a.processes, n=a.n, n_screen=a.n if a.n_screen is None else a.n_screen, top=a.top,
             odev_n=a.odev_n, odev_budget=a.odev_budget, odev_reeval_n=a.odev_reeval_n, behaviour_n=a.behaviour_n)
    o.out.mkdir(parents=True, exist_ok=True)
    warnings.simplefilter("ignore")
    if a.cmd == "candidates":
        r = cmd_candidates(o, a.last_gen, ab(a.attackers_file))
        print(json.dumps({"counts": r["counts"], "notes": r["notes"], "attackers_file": r["attackers_file"]}, indent=1))
    elif a.cmd == "attackers-file":
        print(json.dumps(write_attackers_file(o, a.last_gen, ab(a.attackers_file)), indent=1))
    elif a.cmd == "rescore":
        r = cmd_rescore(o, load_seeds(a.seeds_file, o.out))
        print(f"rescored {len(r['rows'])} ({r['computed']} computed) in {r['elapsed_seconds']:.0f} s; "
              f"top: {[x['name'] for x in r['rows'][:5]]}")
    elif a.cmd == "select":
        r = cmd_select(o, load_seeds(a.seeds_file, o.out))
        print(json.dumps({"winners": r["winners"], "computed": r["computed"], "seconds": r["elapsed_seconds"]}, indent=1))
    elif a.cmd == "ranking-set":
        fd = ab(a.freeze_dir)
        r = cmd_ranking_set(o, load_seeds(a.seeds_file, o.out), ab(a.tiers), ab(a.derived), fd, ab(a.attackers_file),
                            ab(a.learning_out) if a.learning_out else fd / "learning_leaders.json")
        print(json.dumps({k: r[k] for k in ("ranking_set", "members", "roles", "dedup")}, indent=1))
    elif a.cmd == "check-close":
        r = cmd_check_close(o, a.seeds_file, a.gen, a.entry or None)
        print(json.dumps(r, indent=1))
        return 0 if r["all_match"] else 1
    return 0


if __name__ == "__main__":
    from negotiation import runtime
    runtime.ensure_hashseed()
    sys.exit(main())
