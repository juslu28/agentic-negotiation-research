"""Evaluate a candidate on F through the w1 DevHarness and report S = 2/3 U(L_F) + 1/3 U(H_F).

usage: PYTHONPATH=src python tools/evalS.py strategies/file.py Class '{"param": 1}' [--n 2000] [--seed 2026]
       [--opp name1,name2] [--quiet]
"""
import argparse
import json
import sys

import numpy as np

from negotiation.harness import Candidate, DevHarness

CONF = "/home/user/agentic-negotiation-research/.coordinator/harness_config.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("cls")
    ap.add_argument("params", nargs="?", default="{}")
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--opp", default=None)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    h = DevHarness.for_worker("w1", CONF)
    opps = a.opp.split(",") if a.opp else None
    r = h.evaluate(Candidate(a.path, a.cls, json.loads(a.params)), opponents=opps, n=a.n, seed=a.seed)
    per = r.results["per_opponent"]
    fam = {s.name: s.family for s in h.pool.values()}
    L, H = [], []
    rows = []
    for name in sorted(per):
        p = per[name]
        hf = fam.get(name, "") == "human-calibrated"
        (H if hf else L).append(p["mean"])
        rows.append((("H " if hf else "L ") + name, p["as_seller"]["mean"], p["as_buyer"]["mean"], p["mean"],
                     p["as_seller"]["deal_rate"], p["as_buyer"]["deal_rate"]))
    if not a.quiet:
        for nm, sm, bm, m, sd, bd in rows:
            print(f"{nm:34s} sell {sm:6.2f} buy {bm:6.2f} mean {m:6.2f}  deals {sd:4.2f}/{bd:4.2f}")
    uL = float(np.mean(L)) if L else float("nan")
    uH = float(np.mean(H)) if H else float("nan")
    S = 2 / 3 * uL + 1 / 3 * uH if L and H else float("nan")
    sell = np.mean([x[1] for x in rows])
    buy = np.mean([x[2] for x in rows])
    print(f"U_L {uL:.3f} ({len(L)})  U_H {uH:.3f} ({len(H)})  S {S:.3f}  seller {sell:.3f} buyer {buy:.3f}  "
          f"cached {r.cached} charged {r.games_charged} remaining {r.remaining_games}")


if __name__ == "__main__":
    main()
