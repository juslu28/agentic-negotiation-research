"""Evaluate a candidate against the black-box peers of a published generation (w1 harness)."""
import json
import sys

from negotiation.harness import Candidate, DevHarness
from negotiation.peers import peer_specs

CONF = "/home/user/agentic-negotiation-research/.coordinator/harness_config.json"
path, cls = sys.argv[1], sys.argv[2]
params = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
gen = sys.argv[4] if len(sys.argv) > 4 else "gen_02"
n = int(sys.argv[5]) if len(sys.argv) > 5 else 2000
h = DevHarness.for_worker("w1", CONF)
peers = peer_specs(f"/home/user/agentic-negotiation-research/.published/arena/ai/{gen}/peers.json", exclude_author="w1")
r = h.evaluate(Candidate(path, cls, params), opponents=peers, n=n)
for name, p in sorted(r.results["per_opponent"].items()):
    print(f"{name:24s} sell {p['as_seller']['mean']:6.2f} (opp {p['as_seller']['opp_mean']:6.2f}) "
          f"buy {p['as_buyer']['mean']:6.2f} (opp {p['as_buyer']['opp_mean']:6.2f}) mean {p['mean']:6.2f}")
print("charged", r.games_charged, "remaining", r.remaining_games)
