"""Evaluate a candidate against published black-box peers (all games through the w4 harness)."""
import sys, json
sys.path.insert(0, "tools"); sys.path.insert(0, "src")
from evaluate import harness
from negotiation.harness import Candidate
from negotiation.peers import peer_specs
path, cls, params, gen = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4]
n = int(sys.argv[5]) if len(sys.argv) > 5 else 2000
seed = int(sys.argv[6]) if len(sys.argv) > 6 else 2026
specs = peer_specs(f"/home/user/agentic-negotiation-research/.published/arena/ai/{gen}/peers.json", exclude_author="w4")
r = harness().evaluate(Candidate(path, cls, params), opponents=specs, n=n, seed=seed)
for k, v in sorted(r.results["per_opponent"].items()):
    print(f"  {k:24s} mine {v['mean']:6.3f} (S {v['as_seller']['mean']:6.3f} B {v['as_buyer']['mean']:6.3f})"
          f"  opp (S-role {v['as_seller']['opp_mean']:6.3f} B-role {v['as_buyer']['opp_mean']:6.3f})")
print("charged", r.games_charged, "remaining", r.remaining_games)
