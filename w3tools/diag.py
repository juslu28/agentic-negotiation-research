"""Diagnostic traces of my own development games, through the ledgered harness (budgeted).

An F opponent is wrapped so that it records the public offer path, its own private value and the
outcome of each game (end_game); behavior is unchanged. Runs in-process (processes=1) so the
records can be printed afterwards.
  PYTHONHASHSEED=0 PYTHONPATH=src python w3tools/diag.py strategies/x.py Class '{}' lit_aspiration_adaptation --n 200
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np

sys.path.insert(0, "w3tools")
from ev import CONFIG  # noqa: E402

from negotiation.core import StrategySpec  # noqa: E402
from negotiation.harness import Candidate  # noqa: E402
from negotiation.ledgered import TrustedHarness  # noqa: E402

RECORDS = []


def make_recorder(base_spec, tag):
    class Recorder:
        """Wraps a pool member; forwards every call unchanged and records each finished game."""

        def __init__(self):
            self.inner = base_spec.build()
            self.name = tag

        def reset_match(self, info):
            self.role = info.role
            self.inner.reset_match(info)

        def start_game(self, start):
            self.val = np.array(start.value, copy=True)
            self.inner.start_game(start)

        def act(self, obs):
            return self.inner.act(obs)

        def end_game(self, end):
            self.inner.end_game(end)
            for i in range(min(len(end.deal), 40)):
                RECORDS.append({"opp_role": self.role, "opp_value": float(self.val[i]),
                                "offers": [int(x) for x in end.offers[i] if x >= 0],
                                "deal": bool(end.deal[i]), "price": int(end.price[i]),
                                "end_turn": int(end.end_turn[i]), "end_reason": int(end.end_reason[i])})

    return Recorder


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path"); ap.add_argument("cls"); ap.add_argument("params"); ap.add_argument("opp")
    ap.add_argument("--n", type=int, default=200); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--show", type=int, default=20)
    a = ap.parse_args()
    h = TrustedHarness.for_worker("w3", CONFIG, processes=1)
    base = h.pool[a.opp]
    tag = "diag_" + a.opp
    rec = make_recorder(base, tag)
    spec = StrategySpec(tag, rec, "diagnostic", {"params": {"wraps": a.opp}})
    res = h.evaluate(Candidate(a.path, a.cls, json.loads(a.params)), opponents=[spec], n=a.n, seed=a.seed)
    per = res.results["per_opponent"][tag]
    print(f"me as seller {per['as_seller']['mean']:.2f} (deal {per['as_seller']['deal_rate']:.2f})  "
          f"me as buyer {per['as_buyer']['mean']:.2f} (deal {per['as_buyer']['deal_rate']:.2f})  cached={res.cached}")
    if res.cached:
        print("(cached: no new records; change --seed)")
    for role in ("buyer", "seller"):
        rows = [r for r in RECORDS if r["opp_role"] == role][: a.show]
        print(f"--- opponent as {role} (I am the {'seller' if role == 'buyer' else 'buyer'})")
        for r in rows:
            print(f"  opp_val={r['opp_value']:5.1f} deal={int(r['deal'])} p={r['price']:3d} t={r['end_turn']:2d} "
                  f"why={r['end_reason']} {r['offers']}")


if __name__ == "__main__":
    main()
