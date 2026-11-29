"""w2 evaluation helper: every game goes through the DevHarness (budgeted, ledgered).

Usage (from the clone root):
  PYTHONPATH=src python tools/w2eval.py strategies/x.py ClassName ['{"param": 1}'] [--opp L_F|H_F|name,name] [--n 2000] [--seed S] [--quiet]
  PYTHONPATH=src python tools/w2eval.py parametric:theory_AGD
  PYTHONPATH=src python tools/w2eval.py status
"""
from __future__ import annotations

import json
import sys

from negotiation.harness import Candidate, DevHarness, ParametricCandidate
from negotiation.pools import dev_pool

CFG = "/home/user/agentic-negotiation-research/.coordinator/harness_config.json"


def harness():
    return DevHarness.for_worker("w2", CFG)


def strata():
    specs, st = dev_pool()
    return st


def score(results: dict, st: dict) -> dict:
    """S = 2/3 mean over L_F + 1/3 mean over H_F (per-opponent role-averaged means)."""
    per = results["per_opponent"]
    lf = [p["mean"] for o, p in per.items() if st.get(o) == "L_F"]
    hf = [p["mean"] for o, p in per.items() if st.get(o) == "H_F"]
    out = {"L_F": sum(lf) / len(lf) if lf else None, "H_F": sum(hf) / len(hf) if hf else None,
           "n_L": len(lf), "n_H": len(hf)}
    if lf and hf:
        out["S"] = 2.0 / 3.0 * out["L_F"] + 1.0 / 3.0 * out["H_F"]
    return out


def table(results: dict, st: dict) -> str:
    rows = []
    per = results["per_opponent"]
    for o in sorted(per, key=lambda k: (st.get(k, "?"), k)):
        p = per[o]
        s, b = p["as_seller"], p["as_buyer"]
        rows.append(f"{st.get(o, '?'):4s} {o:28s} {p['mean']:7.3f} | S {s['mean']:7.3f} d{s['deal_rate']:.2f} "
                    f"opp {s['opp_mean']:6.2f} | B {b['mean']:7.3f} d{b['deal_rate']:.2f} opp {b['opp_mean']:6.2f}")
    return "\n".join(rows)


def resolve_opponents(arg, st):
    if arg is None or arg == "F":
        return None
    if arg in ("L_F", "H_F"):
        return sorted(o for o, s in st.items() if s == arg)
    return arg.split(",")


def run(cand, opp=None, n=None, seed=None, exact=False, quiet=False):
    h = harness()
    st = strata()
    opps = resolve_opponents(opp, st)
    if exact:
        r = h.evaluate_exact(cand, opponents=opps)
    else:
        r = h.evaluate(cand, opponents=opps, n=n, seed=seed)
    sc = score(r.results, st)
    if not quiet:
        print(table(r.results, st))
    print(json.dumps({"S": sc.get("S"), "L_F": sc["L_F"], "H_F": sc["H_F"], "cached": r.cached,
                      "charged": r.games_charged, "remaining": r.remaining_games}))
    return r, sc


def main(argv):
    if argv and argv[0] == "status":
        print(json.dumps(harness().budget_status(), indent=1, default=str))
        return
    opp = n = seed = None
    exact = quiet = False
    pos = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--opp":
            opp = argv[i + 1]; i += 2; continue
        if a == "--n":
            n = int(argv[i + 1]); i += 2; continue
        if a == "--seed":
            seed = int(argv[i + 1]); i += 2; continue
        if a == "--exact":
            exact = True; i += 1; continue
        if a == "--quiet":
            quiet = True; i += 1; continue
        pos.append(a); i += 1
    if pos[0].startswith("parametric:"):
        from negotiation import parametric as pm
        key = pos[0].split(":", 1)[1]
        if key in pm.THEORY_PARAMS:
            cand = ParametricCandidate(pm.THEORY_PARAMS[key], name=key)
        else:
            cand = ParametricCandidate(json.loads(key))
    else:
        params = json.loads(pos[2]) if len(pos) > 2 else {}
        cand = Candidate(pos[0], pos[1] if len(pos) > 1 else None, params)
    run(cand, opp, n, seed, exact, quiet)


if __name__ == "__main__":
    main(sys.argv[1:])
