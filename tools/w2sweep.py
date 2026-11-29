"""Sweep parameter dicts of a strategy through the DevHarness (every game budgeted and ledgered).

  PYTHONPATH=src python tools/w2sweep.py strategies/x.py Class '[{"a": 1}, {"a": 2}]' [--opp H_F|L_F|F] [--n N]
"""
from __future__ import annotations

import json
import sys

from negotiation.harness import Candidate

sys.path.insert(0, "tools")
from w2eval import harness, resolve_opponents, score, strata  # noqa: E402


def main(argv):
    path, cls, grid = argv[0], argv[1], json.loads(argv[2])
    opp = None
    n = None
    if "--opp" in argv:
        opp = argv[argv.index("--opp") + 1]
    if "--n" in argv:
        n = int(argv[argv.index("--n") + 1])
    h = harness()
    st = strata()
    opps = resolve_opponents(opp, st)
    for params in grid:
        r = h.evaluate(Candidate(path, cls, params), opponents=opps, n=n)
        sc = score(r.results, st)
        seller = sum(p["as_seller"]["mean"] for p in r.results["per_opponent"].values()) / len(r.results["per_opponent"])
        buyer = sum(p["as_buyer"]["mean"] for p in r.results["per_opponent"].values()) / len(r.results["per_opponent"])
        print(json.dumps({"params": params, "S": sc.get("S"), "L_F": sc["L_F"], "H_F": sc["H_F"],
                          "seller": round(seller, 3), "buyer": round(buyer, 3), "cached": r.cached,
                          "remaining": r.remaining_games}))


if __name__ == "__main__":
    main(sys.argv[1:])
