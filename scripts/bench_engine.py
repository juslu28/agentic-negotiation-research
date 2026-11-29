"""Engine speed benchmark: seconds per pairing (median of repeats), single process.

Usage: python scripts/bench_engine.py [--n 1000] [--repeats 5]
"""
import argparse
import statistics
import time

import numpy as np

from negotiation import baselines as bl
from negotiation import parametric as pm
from negotiation.core import EnvConfig
from negotiation.engine import play_matches
from negotiation.strategy_utils import FunctionStrategy, accept, offer, walk
from negotiation.tournament import round_robin


def scalar_linear():
    """A per-game (ScalarStrategy) Linear tactic, to show the adapter's cost."""
    def fn(obs, mem):
        T = obs.config.T
        if obs.final_response:
            return accept() if obs.standing >= np.ceil(obs.value) else walk()
        seller = obs.role == "seller"
        r = np.ceil(obs.value) if seller else np.floor(obs.value)
        a0 = 100 if seller else 0
        x = a0 + (r - a0) * obs.t / (T - 1)
        my = int(np.ceil(x) if seller else np.floor(x))
        if obs.t >= 1 and ((seller and obs.standing >= my) or (not seller and obs.standing <= my)):
            return accept()
        return offer(my)
    return FunctionStrategy(fn, "scalar_linear")


def bench(seller, buyer, cfg, n, repeats):
    times = []
    for r in range(repeats):
        t0 = time.perf_counter()
        play_matches(seller, buyer, cfg, n, r)
        times.append(time.perf_counter() - t0)
    return statistics.median(times)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--repeats", type=int, default=5)
    args = ap.parse_args()
    rand = pm.parametric_spec(np.random.default_rng(0).random(pm.DIM), name="parametric_random")
    pairs = [
        ("boulware vs boulware", bl.boulware_spec(), bl.boulware_spec()),
        ("conceder vs linear", bl.conceder_spec(), bl.linear_spec()),
        ("tft_relative vs split_difference", bl.tit_for_tat_spec(mode="relative"), bl.split_difference_spec()),
        ("bluffer_limit vs credulous", bl.bluffer_spec(), bl.credulous_spec()),
        ("parametric_random vs boulware", rand, bl.boulware_spec()),
    ]
    print(f"seconds per pairing, n={args.n} matches, T=20, q=0.05 (median of {args.repeats})")
    for K in (1, 10):
        cfg = EnvConfig(q=0.05, K=K)
        for label, s, b in pairs:
            print(f"  K={K:<2d} {label:<34s} {bench(s, b, cfg, args.n, args.repeats):.4f}")
    cfg = EnvConfig(q=0.05, K=1)
    print(f"  K=1  {'scalar_linear (per-game adapter)':<34s} "
          f"{bench(scalar_linear(), scalar_linear(), cfg, args.n, max(1, args.repeats // 2)):.4f}")
    for procs in (1, 4):
        t0 = time.perf_counter()
        round_robin(bl.baseline_specs(), EnvConfig(q=0.05, K=1), n=args.n, seed=0, processes=procs)
        print(f"round robin of the 13 baselines (169 ordered pairings), K=1, processes={procs}: "
              f"{time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
