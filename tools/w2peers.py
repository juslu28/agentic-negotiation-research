"""Evaluate a strategy file against the published black-box peers of a generation (via the harness).

  PYTHONPATH=src python tools/w2peers.py strategies/x.py Class GEN ['{"param": 1}'] [--n N]
"""
from __future__ import annotations

import json
import sys

from negotiation.harness import Candidate
from negotiation.peers import peer_specs

sys.path.insert(0, "tools")
from w2eval import harness  # noqa: E402


def main(argv):
    path, cls, gen = argv[0], argv[1], argv[2]
    params = json.loads(argv[3]) if len(argv) > 3 and not argv[3].startswith("--") else {}
    n = int(argv[argv.index("--n") + 1]) if "--n" in argv else None
    reg = f"/home/user/agentic-negotiation-research/.published/arena/ai/gen_{gen}/peers.json"
    specs = peer_specs(reg)
    h = harness()
    r = h.evaluate(Candidate(path, cls, params), opponents=specs, n=n)
    per = r.results["per_opponent"]
    for o in sorted(per):
        p = per[o]
        print(f"{o:26s} {p['mean']:7.3f} | S {p['as_seller']['mean']:6.2f} d{p['as_seller']['deal_rate']:.2f} "
              f"opp {p['as_seller']['opp_mean']:6.2f} | B {p['as_buyer']['mean']:6.2f} d{p['as_buyer']['deal_rate']:.2f} "
              f"opp {p['as_buyer']['opp_mean']:6.2f}")
    print(json.dumps({"mean": r.results["overall"]["mean"], "cached": r.cached, "remaining": r.remaining_games}))


if __name__ == "__main__":
    main(sys.argv[1:])
