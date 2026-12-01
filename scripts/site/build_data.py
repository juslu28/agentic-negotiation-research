"""Build ``app/data/*.json`` for the demo website from committed files only.

Run from the repository (worktree) root::

    PYTHONPATH=src python scripts/site/build_data.py            # all files
    PYTHONPATH=src python scripts/site/build_data.py --no-traces

Inputs (all committed; nothing is read from ``.sealed/``, ``.coordinator/`` or held-out folders):

* ``arena/ai/gen_*/`` (``results.json``, ``leader_rescore.json``, ``challenger_round.json``) -> ``arena.json``
* ``control/seed-*/gen_*/summary.json`` and ``control/schedule.json`` -> ``control.json``
* ``selection/selection.json``, ``class_e.json``, ``summary.md`` and ``freeze/ranking_set.json`` -> ``selection.json``
* ``final/results.json`` and ``final/stage*.json`` (absent until the one-time final evaluation ran)
  -> ``final.json`` (``{"status": "pending"}`` while ``final/results.json`` is absent)
* ``report/strategy_descriptions.json`` (optional; ``{}`` when absent) -> ``strategy_descriptions.json``
* ``src/negotiation/render_templates.json`` -> copied
* demo games between frozen ranking-set members, played with the project's engine in E0 -> ``traces.json``

Seeds, held-out material and the sealed oracle are never written to the site. The demo games use their own
fixed seed (``DEMO_SEED``), which is not a production seed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

STAGE_FILES = ["stage1_primary.json", "stage2_family1.json", "stage3_family2.json",
               "stage4_sensitivity.json", "stage5_oracle.json", "stage6_x200.json"]
DEMO_SEED = 20261201          # demo games only (not a production seed)
GAMES_PER_PAIR = 3
# Demo games: private values and breakdown draws come from the engine's own E0 draw at DEMO_SEED (N_DRAW matches);
# the first GAMES_PER_PAIR draws with value > cost are shown, whatever the outcome. Illustration only.
N_DRAW = 60

# Plain-language names for the delegates shown in the replay. (short label, one line.)
DEMO_DELEGATES = [
    ("w4:w4_probe_e", "A* (AI winner)", "The delegate the AI research agents selected (code written by an AI worker)."),
    ("c1_s2_g04_5", "C* (search winner)", "Best delegate from automated parameter search with no AI designer."),
    ("theory_D", "Theory: last offer", "Bargaining-theory delegate: waits and makes a take-it-or-leave-it final offer."),
    ("theory_PP", "Theory: posted price", "Bargaining-theory delegate: always asks (or offers) the optimal posted price."),
    ("tuned_static", "Tuned static", "Tuned concession-curve baseline (parameters fitted by search)."),
    ("tuned_adaptive", "Tuned adaptive", "Tuned reciprocating baseline (parameters fitted by search)."),
    ("split_difference", "Split the difference", "Baseline that moves toward the middle of the two standing offers."),
    ("hardliner", "Hardliner", "Baseline that holds out for a very favourable price."),
    ("truthful_boulware", "Boulware", "Baseline that concedes slowly, then faster near the deadline."),
    ("human-pooled-A", "Human-calibrated model", "Synthetic model fitted to CraigslistBargain data; not a person."),
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _clean(x):
    """JSON-safe copy: NaN/inf -> None, numpy scalars -> Python."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if hasattr(x, "tolist"):
        return _clean(x.tolist())
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    return x


def dump(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean(obj), separators=(",", ":"), allow_nan=False, ensure_ascii=True) + "\n")


def _load(path: Path):
    return json.loads(path.read_text())


def _pick(d: dict, keys) -> dict:
    return {k: d[k] for k in keys if k in d}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# process data
# ---------------------------------------------------------------------------
SCORE_KEYS = ["name", "author", "role", "candidate", "new", "S", "S_se", "S_seller", "S_buyer", "U_L_F", "U_H_F",
              "U_P_nonkin", "A", "rank_S", "rank_S_candidates", "rank_A"]


def build_arena(root: Path) -> dict:
    gens = []
    for gdir in sorted((root / "arena" / "ai").glob("gen_*")):
        r = _load(gdir / "results.json")
        part = {i["name"]: i for i in r.get("participants", [])}
        rows = []
        for s in r["scores"]:
            row = _pick(s, SCORE_KEYS)
            row["challenger"] = bool(part.get(s["name"], {}).get("challenger", False))
            rows.append(row)
        prev = r.get("previous_leader")
        mg = r.get("metagame") or {}
        entry = {
            "generation": r["generation"], "n": r["n"], "config": _pick(r["config"], ["name", "T", "q", "price_min", "price_max"]),
            "pool_size": len(r.get("pool", [])), "rows": rows,
            "leader": _pick(r["leader"], ["name", "author", "S", "S_se"]),
            "previous_leader": (prev.get("name") if isinstance(prev, dict) else prev),
            "beaten": r.get("beaten"),
            "beaten_check": r.get("beaten_check") or [],
            "challenger_check": r.get("challenger_check") or [],
            "stopping": _pick(r.get("stopping") or {}, ["stop", "reasons", "unbeaten"]),
        }
        lr = gdir / "leader_rescore.json"
        if lr.exists():
            x = _load(lr)
            entry["leader_rescore"] = {"n": x["n"], "window": x["window"], "rows": x["rows"],
                                       "leader": _pick(x["leader"], ["name", "author", "S", "S_se"])}
        cr = gdir / "challenger_round.json"
        if cr.exists():
            entry["challenger_round"] = _load(cr)
        if mg.get("names"):
            rep = mg.get("replicator") or {}
            na = mg.get("nash_average") or {}
            entry["metagame"] = {
                "names": mg["names"], "M": mg["M"],
                "replicator": {"x": rep.get("x"), "exploitability": rep.get("exploitability"),
                               "is_nash": rep.get("is_nash"), "cycling": rep.get("cycling")},
                "nash_average": {"ratings": na.get("ratings"), "support": na.get("support")},
            }
        gens.append(entry)
    return {"arm": "ai", "note": "Development arena on the development pool F. Simulation standard errors only.",
            "generations": gens}


def build_control(root: Path) -> dict:
    reps = {}
    for sdir in sorted((root / "control").glob("seed-*")):
        k = sdir.name.split("-", 1)[1]
        gens = []
        for gdir in sorted(sdir.glob("gen_*")):
            p = gdir / "summary.json"
            if not p.exists():
                continue
            c = _load(p)
            ld = c.get("leader") or {}
            gens.append({
                "generation": c["generation"], "budget_games": c.get("budget_games"),
                "leader": _pick(ld, ["name", "S_eval", "lineage", "source"]),
                "lineages": {k2: _pick(v, ["best_S_eval", "n_evals", "games_charged"])
                             for k2, v in (c.get("lineages") or {}).items()},
            })
        reps[k] = gens
    sched = root / "control" / "schedule.json"
    return {"arm": "control", "eval_n": 500,
            "note": ("Automated CMA-ES search directly on S, no AI designer, per-generation budget matched to the "
                     "AI arm's realised spending. S_eval is each lineage's own estimate at 500 matches per role per "
                     "opponent and the best of many evaluated points, so it is optimistic."),
            "schedule": _pick(_load(sched), ["schedule", "total"]) if sched.exists() else None,
            "replicates": reps}


def build_selection(root: Path) -> dict:
    sel = _load(root / "selection" / "selection.json")
    rs = _load(root / "freeze" / "ranking_set.json")
    roles = rs.get("roles", {})
    label_of = {}

    def tag(name, text):
        label_of.setdefault(name, text)

    tag(roles.get("A_star"), "A*: AI winner")
    tag(roles.get("C_star"), "C*: strongest non-AI comparator")
    for w, nm in (roles.get("worker_best") or {}).items():
        tag(nm, f"best of AI worker {w}")
    for k, nm in (roles.get("control_winners") or {}).items():
        tag(nm, f"search control winner, replicate {k}")
    cls_text = {"a": "class (a): matched-budget search", "b": "class (b): tuned static", "c": "class (c): tuned adaptive",
                "d": "class (d): bargaining theory", "e": "class (e): literature agent"}
    for c, names in (roles.get("comparator_classes") or {}).items():
        for nm in names:
            tag(nm, cls_text.get(c, f"class ({c})"))
    for nm in roles.get("trivial") or []:
        tag(nm, "trivial baseline")
    for nm in roles.get("human_like") or []:
        tag(nm, "human-calibrated model (synthetic)")
    for h, nm in (roles.get("ablations") or {}).items():
        tag(nm, f"ablation {h} of A*")
    members = []
    for m in rs["members"]:
        members.append({"name": m["name"], "kind": m["entry"].get("kind"), "author": m.get("author"),
                        "S": m.get("S"), "S_se": m.get("S_se"), "role": label_of.get(m["name"], "")})
    class_e = _load(root / "selection" / "class_e.json")
    summary = (root / "selection" / "summary.md").read_text()
    return {
        "n": sel["n"], "weights": sel["weights"],
        "A_star": sel["A_star"]["winner"], "C_star": sel["C_star"]["winner"],
        "dev_difference_A_minus_C": sel["dev_difference_A_minus_C"],
        "control_winners": {k: {"name": v["winner"], "S": v["top_S"]} for k, v in sel["control_winners"].items()},
        "best_per_worker": sel["best_per_worker"],
        "ai_candidates": [_pick(c, ["author", "name", "eligible", "S_select"]) for c in sel["ai_candidates"]],
        "S_variance_shares_top10": sel.get("S_variance_shares_top10"),
        "ranking_set": members,
        "roles": roles,
        "class_e": class_e.get("class_e_scores", []),
        "summary_md": summary,
        "note": "Selection on the development pool F only (simulation SEs). The ranking set is frozen.",
    }


# ---------------------------------------------------------------------------
# final results (pending until the one-time evaluation has run)
# ---------------------------------------------------------------------------
def build_final(root: Path, final_dir: Path | None = None) -> dict:
    fdir = Path(final_dir) if final_dir else root / "final"
    rp = fdir / "results.json"
    if not rp.exists():
        return {"status": "pending"}
    res = _load(rp)
    out = {"status": "complete", "results": res, "stages": {}}
    for f in STAGE_FILES:
        p = fdir / f
        if not p.exists():
            continue
        st = _load(p)
        key = f.split("_", 1)[0]          # stage1 ...
        if key == "stage1":               # drop the bulky per-opponent table and covariances
            keep = _pick(st, ["label", "A_star", "C_star", "C_star_class", "design", "members", "decision",
                              "power_projection", "skew_projection", "skewness_R_cluster_means", "footnote"])
            st = keep
        elif key in ("stage4", "stage5", "stage6"):
            st = {k: v for k, v in st.items() if k != "meta"}
        out["stages"][key] = st
    return out


# ---------------------------------------------------------------------------
# demo traces
# ---------------------------------------------------------------------------
def _moves_from_trace(events: list) -> tuple[list, dict]:
    moves, end = [], {}
    for ev in events:
        if "end" in ev:
            end = ev
        elif ev["action"] == "offer":
            mv = [ev["t"], "o", ev["price"]]
            if "claim" in ev:
                code = {"final": 1, "outside": 2, "limit": 3}[ev["claim"]]
                mv += [code, ev.get("claim_value", 0)]
            moves.append(mv)
        elif ev["action"] == "accept":
            moves.append([ev["t"], "a"])
        else:
            moves.append([ev["t"], "w"])
    return moves, end


def build_traces(root: Path) -> dict:
    from negotiation.discovery_config import e0_config
    from negotiation.engine import play_matches
    from negotiation.final import build_spec

    rs = _load(root / "freeze" / "ranking_set.json")
    members = {m["name"]: m for m in rs["members"]}
    from negotiation.engine import draw_match_randomness
    cfg = e0_config()
    costs, values, _ = draw_match_randomness(cfg, N_DRAW, DEMO_SEED)
    chosen = [i for i in range(N_DRAW) if values[i, 0] > costs[i, 0]][:GAMES_PER_PAIR]
    assert len(chosen) == GAMES_PER_PAIR
    specs = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for name, _, _ in DEMO_DELEGATES:
            m = members[name]
            specs[name] = build_spec(name, m["entry"], m.get("author") or "x", root)
        games = {}
        for sname, _, _ in DEMO_DELEGATES:
            for bname, _, _ in DEMO_DELEGATES:
                res = play_matches(specs[sname], specs[bname], cfg, N_DRAW, DEMO_SEED, record=True)
                lst = []
                for gi, i in enumerate(chosen):
                    events = res.trace(i)
                    moves, end = _moves_from_trace(events)
                    deal = bool(end["deal"])
                    price = int(end["price"]) if deal else None
                    cost, value = float(end["cost"]), float(end["value"])
                    lst.append({
                        "i": gi, "m": i, "cost": cost, "value": value, "moves": moves, "end": end["end"], "t_end": int(end["t"]),
                        "deal": deal, "price": price,
                        "seller_payoff": (price - cost) if deal else 0.0,
                        "buyer_payoff": (value - price) if deal else 0.0,
                    })
                games[f"{sname}|{bname}"] = lst
    return {
        "label": "Illustrative demo games, not results.",
        "description": ("Single games between frozen ranking-set members in the primary environment E0, played once "
                        "with the project's own Python engine at a fixed demo seed and recorded move by move. They "
                        "illustrate behaviour; they are not part of any evaluation and carry no statistical weight."),
        "env": {"name": cfg.name, "T": cfg.T, "q": cfg.q, "price_min": cfg.price_min, "price_max": cfg.price_max,
                "claims_enabled": cfg.claims_enabled},
        "demo_seed": DEMO_SEED, "n_draw": N_DRAW, "match_indices": chosen, "games_per_pair": GAMES_PER_PAIR,
        "delegates": [{"name": n, "label": lab, "about": about} for n, lab, about in DEMO_DELEGATES],
        "action_codes": {"o": "offer", "a": "accept", "w": "walk away"},
        "claim_codes": {"1": "final", "2": "outside", "3": "limit"},
        "games": games,
    }


# ---------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------
def build_all(root: Path = ROOT, out: Path | None = None, traces: bool = True, final_dir: Path | None = None) -> list[str]:
    root = Path(root)
    out = Path(out) if out else root / "app" / "data"
    out.mkdir(parents=True, exist_ok=True)
    written = []

    def w(name, obj):
        dump(obj, out / name)
        written.append(name)

    w("arena.json", build_arena(root))
    w("control.json", build_control(root))
    w("selection.json", build_selection(root))
    w("final.json", build_final(root, final_dir))
    desc = root / "report" / "strategy_descriptions.json"
    dp = out / "strategy_descriptions.json"
    if desc.exists():
        dp.write_text(desc.read_text())
        written.append(dp.name)
    else:                      # the writer of report/strategy_descriptions.json works on another branch
        dp.write_text("{}\n")
        written.append(dp.name)
    tpl = root / "src" / "negotiation" / "render_templates.json"
    (out / "render_templates.json").write_text(tpl.read_text())
    written.append("render_templates.json")
    if traces:
        w("traces.json", build_traces(root))
    elif (out / "traces.json").exists():
        pass
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=None, help="output directory (default app/data)")
    ap.add_argument("--no-traces", action="store_true")
    ap.add_argument("--final-dir", default=None,
                    help="read final results from this directory instead of final/ (for testing against a copy; "
                         "never commit the resulting final.json unless it is the real one)")
    a = ap.parse_args(argv)
    if a.final_dir and not a.out:
        ap.error("--final-dir requires --out, so that app/data/final.json is not overwritten")
    written = build_all(ROOT, a.out, traces=not a.no_traces, final_dir=a.final_dir)
    out = Path(a.out) if a.out else ROOT / "app" / "data"
    for n in written:
        print(f"{n}: {(out / n).stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
