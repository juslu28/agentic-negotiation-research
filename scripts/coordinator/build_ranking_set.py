"""Coordinator-only: build freeze/ranking_set.json (format final-ranking-set/v1, docs/final_evaluation.md 3.2).

    python scripts/coordinator/build_ranking_set.py [--ablations build/ablation/submit]

Inputs: selection/selection.json, selection/ranking_set.json (protocol 7.3 members with recipes),
selection/class_e.json (Deviation 7), the ablation auditor's files (protocol 10.4), and the
control and arena records for the candidate lists. File-based members are copied into
freeze/strategies/ (so Manifest 1 can hash them inside the repository). Refuses to overwrite.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from negotiation.selection import control_candidates  # noqa: E402

SEL, FREEZE = ROOT / "selection", ROOT / "freeze"
STRAT = FREEZE / "strategies"
FACT = {  # factory entries (as in final.mock_ranking_set)
    "theory_D": ("negotiation.theory_delegates", "d_spec", {}),
    "theory_PP": ("negotiation.theory_delegates", "pp_spec", {}),
    "theory_CSB": ("negotiation.theory_delegates", "csb_spec", {}),
    "theory_AGD": ("negotiation.theory_delegates", "agd_spec", {}),
    "hardliner": ("negotiation.baselines", "hardliner_spec", {}),
    "split_difference": ("negotiation.baselines", "split_difference_spec", {}),
    "truthful_boulware": ("negotiation.baselines", "boulware_spec", {"name": "truthful_boulware"}),
    "truthful_linear_tactic": ("negotiation.baselines", "linear_spec", {"name": "truthful_linear_tactic"}),
    "truthful_conceder": ("negotiation.baselines", "conceder_spec", {"name": "truthful_conceder"}),
    "never_trade": ("negotiation.theory_delegates", "never_trade_spec", {}),
    "naive_acceptor": ("negotiation.baselines", "naive_acceptor_spec", {}),
    "human-pooled-A": ("negotiation.pools", "pooled_human_spec", {"variant": "A"}),
}


def fac(mod, fn, kw):
    return {"kind": "factory", "module": mod, "qualname": fn, "kwargs": kw}


def safe(nm):
    return re.sub(r"[^A-Za-z0-9_]+", "_", nm)


def copy_file(src, nm):
    STRAT.mkdir(parents=True, exist_ok=True)
    dst = STRAT / f"{safe(nm)}.py"
    if dst.exists() and dst.read_bytes() != Path(src).read_bytes():
        raise SystemExit(f"{dst} exists with different content")
    shutil.copy2(src, dst)
    return str(dst.relative_to(ROOT))


def strategy_class(path):
    tree = ast.parse(Path(path).read_text())
    names = [n.name for n in tree.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]
    return names[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ablations", default=str(ROOT / "build" / "ablation" / "submit"))
    ap.add_argument("--out", default=str(FREEZE / "ranking_set.json"))
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists: refusing to overwrite")
    sel = json.loads((SEL / "selection.json").read_text())
    rs = json.loads((SEL / "ranking_set.json").read_text())
    ce = json.loads((SEL / "class_e.json").read_text())
    S = {r["name"]: r for r in sel["scores"]}
    members, roles_of = [], {}

    def add(nm, entry, role, author=None, bh=None):
        row = S.get(nm, {})
        members.append({"name": nm, "entry": entry, "S": row.get("S"), "S_se": row.get("S_se"), "author": author,
                        "aliases": [], "behavior_hash": bh})
        roles_of.setdefault(nm, []).append(role)

    for m in rs["members"]:
        rc, nm = m["recipe"], m["recipe"]["name"]
        if rc.get("kind") == "file":
            entry = {"kind": "file", "path": copy_file(rc["archived_path"], nm), "class": rc["class"],
                     "params": rc.get("params") or {}}
        elif rc.get("kind") == "parametric":
            entry = {"kind": "parametric", "theta": rc["theta"]} if rc.get("theta") else \
                    {"kind": "parametric", "params": rc["params"]}
        elif nm == "tuned_static":
            entry = {"kind": "parametric", "params": rc["meta"]["params"]}
        elif nm == "tuned_adaptive":
            entry = {"kind": "file", "path": "src/negotiation/comparators/relative_tft.py", "class": "RelativeTFT",
                     "params": rc["meta"]["params"]}
        else:
            entry = fac(*FACT[nm])
        add(nm, entry, m["role"], rc.get("author"), m.get("behavior_hash"))
    lit = ce["best_class_e"]
    members.append({"name": lit["name"], "entry": fac("negotiation.final", "f_member_spec", {"name": lit["name"]}),
                    "S": lit["S"], "S_se": lit["S_se"], "author": None, "aliases": [], "behavior_hash": None})

    # ablations (protocol 10.4)
    abl, astar = {}, sel["A_star"]["winner"]
    adir = Path(a.ablations)
    na = (adir / "NOT_APPLICABLE.md").read_text() if (adir / "NOT_APPLICABLE.md").exists() else ""
    for h in ("H1", "H2", "H3"):
        f = adir / f"probe_e_{h.lower()}.py"
        if f.exists():
            nm = f"{astar}_{h}"
            members.append({"name": nm, "entry": {"kind": "file", "path": copy_file(f, nm), "class": strategy_class(f),
                                                  "params": {}}, "S": None, "S_se": None, "author": "ablation",
                            "aliases": [], "behavior_hash": None})
            abl[h] = nm
        else:
            line = next((ln for ln in na.splitlines() if h in ln), f"{h}: not applicable (see auditor report)")
            abl[h] = {"not_applicable": line.strip()}

    cw = {k: v["winner"] for k, v in sel["control_winners"].items()}
    roles = {"A_star": astar, "C_star": ce["C_star_final"]["name"],
             "comparator_classes": {"a": [ce["C_star_final"]["name"]], "b": ["tuned_static"], "c": ["tuned_adaptive"],
                                    "d": ["theory_D", "theory_PP", "theory_CSB", "theory_AGD"], "e": [lit["name"]]},
             "trivial": ["hardliner", "split_difference", "truthful_boulware", "truthful_linear_tactic",
                         "truthful_conceder", "never_trade", "naive_acceptor"],
             "human_like": ["human-pooled-A"], "worker_best": sel["best_per_worker"], "control_winners": cw,
             "ablations": abl}
    member_names = {m["name"] for m in members}
    ai = [{"name": c["name"], "author": c["author"], "S": c.get("S_select"),
           "U_L_F": S.get(c["name"], {}).get("U_L_F"), "U_H_F": S.get(c["name"], {}).get("U_H_F")}
          for c in sel["ai_candidates"]]
    ctrl = {}
    for K in sorted(sel["control_candidates"]):
        ents = {e["name"]: e for e in control_candidates(int(K), 4, str(ROOT / "control"))}
        rows = []
        for c in sel["control_candidates"][K]:
            r = {"name": c["name"], "S": c.get("S_select")}
            if c["name"] not in member_names:
                e = ents[c["name"]]
                r["entry"] = {"kind": "parametric", "theta": e["theta"]} if e.get("theta") else \
                             {"kind": "parametric", "params": e["params"]}
            rows.append(r)
        ctrl[K] = rows
    for c in ai:   # non-member AI candidates need an entry
        if c["name"] not in member_names:
            reg = json.loads((ROOT / ".coordinator/registry/gen_04.json").read_text())["entries"]
            e = next(x for x in reg if x["name"] == c["name"])
            c["entry"] = {"kind": "file", "path": copy_file(e["path"], c["name"]),
                          "class": e["class"], "params": e.get("params") or {}}
    n_ai = len({e["name"] for g in range(5) for e in
                json.loads((ROOT / f".coordinator/registry/gen_{g:02d}.json").read_text())["entries"]
                if not e.get("challenger")})
    rec = {"format": "final-ranking-set/v1", "members": members, "roles": roles,
           "candidates": {"ai": ai, "control": ctrl}, "transcript_audit_violators": [],
           "screened": {"ai": n_ai, "control_note": "control: 4 lineages x 5 replicates x G = 5 generations of CMA-ES"},
           "notes": ("A* has no final-response commitment (code audit: it accepts any IR offer at the final response), "
                     "so the H1 theory check (protocol 10.4) is moot and roles.theory_check is absent. "
                     "Class (e) added by Deviation 7.")}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=1))
    print(f"{out}: {len(members)} members; ablations {abl}")


if __name__ == "__main__":
    main()
