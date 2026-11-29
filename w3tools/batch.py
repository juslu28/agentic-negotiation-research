"""Evaluate a list of parameter dicts for one strategy file (same seed: common random numbers).

  PYTHONHASHSEED=0 PYTHONPATH=src python w3tools/batch.py strategies/x.py Class configs.json --n 400 --seed 11
configs.json: [{"name": "...", "params": {...}}, ...]  (or a JSON list given inline with --inline)
"""
from __future__ import annotations

import argparse
import json
import sys

sys.path.insert(0, "w3tools")
from ev import evaluate, harness  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("cls")
    ap.add_argument("configs")
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--opp", default=None)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--inline", action="store_true")
    ap.add_argument("--show", default="", help="comma-separated opponents to print per config")
    a = ap.parse_args()
    cfgs = json.loads(a.configs) if a.inline else json.load(open(a.configs))
    h = harness(a.procs)
    opps = a.opp.split(",") if a.opp else None
    show = [x for x in a.show.split(",") if x]
    for c in cfgs:
        res, sc = evaluate(a.path, a.cls, c["params"], a.n, a.seed, opps, h=h)
        extra = " ".join(f"{o}={res.results['per_opponent'][o]['mean']:.2f}" for o in show
                         if o in res.results["per_opponent"])
        print(f"{c['name']:28s} S={sc['S']:.4f} L={sc['L']:.4f} H={sc['H']:.4f} sel={sc['seller']:.3f} "
              f"buy={sc['buyer']:.3f} {extra} rem={res.remaining_games}", flush=True)


if __name__ == "__main__":
    main()
