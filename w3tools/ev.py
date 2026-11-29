"""w3 evaluation helper: every game goes through the ledgered harness (TrustedHarness.for_worker).

Usage (from the clone root):
  PYTHONHASHSEED=0 PYTHONPATH=src python w3tools/ev.py strategies/x.py Class '{"p": 1}' [--n 2000] [--seed S]
      [--opp name,name] [--procs 2] [--quiet]
"""
from __future__ import annotations

import argparse
import json

from negotiation.harness import Candidate
from negotiation.ledgered import TrustedHarness

CONFIG = "/home/user/agentic-negotiation-research/.coordinator/harness_config.json"
W_L, W_H = 2.0 / 3.0, 1.0 / 3.0


def harness(procs: int = 2):
    return TrustedHarness.for_worker("w3", CONFIG, processes=procs)


def is_h(name: str) -> bool:
    return name.startswith("human")


def score(results: dict) -> dict:
    """S = 2/3 mean(L_F) + 1/3 mean(H_F) over the opponents present (role-averaged means)."""
    per = results["per_opponent"]
    L = [v["mean"] for k, v in per.items() if not is_h(k)]
    H = [v["mean"] for k, v in per.items() if is_h(k)]
    out = {"L": sum(L) / len(L) if L else float("nan"), "H": sum(H) / len(H) if H else float("nan"),
           "nL": len(L), "nH": len(H)}
    out["S"] = W_L * out["L"] + W_H * out["H"] if (L and H) else (out["L"] if L else out["H"])
    sel = [v["as_seller"]["mean"] for v in per.values()]
    buy = [v["as_buyer"]["mean"] for v in per.values()]
    out["seller"] = sum(sel) / len(sel)
    out["buyer"] = sum(buy) / len(buy)
    return out


def evaluate(path, cls=None, params=None, n=None, seed=None, opponents=None, procs=2, h=None):
    h = h or harness(procs)
    res = h.evaluate(Candidate(path, cls, params or {}), opponents=opponents, n=n, seed=seed)
    return res, score(res.results)


def table(results: dict) -> str:
    rows = []
    per = results["per_opponent"]
    for k in sorted(per, key=lambda x: (is_h(x), x)):
        v = per[k]
        rows.append(f"{k:30s} {v['mean']:7.3f}  S {v['as_seller']['mean']:7.3f} (d {v['as_seller']['deal_rate']:.2f})"
                    f"  B {v['as_buyer']['mean']:7.3f} (d {v['as_buyer']['deal_rate']:.2f})")
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("cls", nargs="?", default=None)
    ap.add_argument("params", nargs="?", default="{}")
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--opp", default=None)
    ap.add_argument("--procs", type=int, default=2)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    opps = a.opp.split(",") if a.opp else None
    res, sc = evaluate(a.path, a.cls, json.loads(a.params), a.n, a.seed, opps, a.procs)
    if not a.quiet:
        print(table(res.results))
    print(f"S={sc['S']:.4f}  L={sc['L']:.4f}  H={sc['H']:.4f}  seller={sc['seller']:.3f} buyer={sc['buyer']:.3f}"
          f"  se_sim={res.results['overall']['se_sim']:.4f}  cached={res.cached} charged={res.games_charged}"
          f" remaining={res.remaining_games}")


if __name__ == "__main__":
    main()
