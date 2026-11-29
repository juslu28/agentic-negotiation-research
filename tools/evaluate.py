"""w4 evaluation helper. EVERY game goes through the DevHarness (budgeted, ledgered).

Usage (from the clone root):
    PYTHONPATH=src python tools/evaluate.py strategies/probe.py Prober '{"x": 1}' [--n 2000] [--pool F|L_F|H_F]
        [--opps name1,name2] [--seed S] [--detail]

Prints S = 2/3 * mean(L_F) + 1/3 * mean(H_F) (over the evaluated opponents of each stratum),
per-stratum role means, and (with --detail) a per-opponent table.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from negotiation.harness import DevHarness, Candidate  # noqa: E402

CONFIG = "/home/user/agentic-negotiation-research/.coordinator/harness_config.json"
W_L, W_H = 2.0 / 3.0, 1.0 / 3.0

_H = None


def harness() -> DevHarness:
    global _H
    if _H is None:
        _H = DevHarness.for_worker("w4", CONFIG)
    return _H


def is_human(name: str) -> bool:
    return name.startswith("human-")


def summarize(results: dict) -> dict:
    per = results["per_opponent"]
    L = {k: v for k, v in per.items() if not is_human(k)}
    H = {k: v for k, v in per.items() if is_human(k)}

    def m(d, key=None):
        if not d:
            return float("nan")
        if key is None:
            return sum(v["mean"] for v in d.values()) / len(d)
        return sum(v[key]["mean"] for v in d.values()) / len(d)

    out = {"L": m(L), "H": m(H), "L_sell": m(L, "as_seller"), "L_buy": m(L, "as_buyer"),
           "H_sell": m(H, "as_seller"), "H_buy": m(H, "as_buyer"), "nL": len(L), "nH": len(H)}
    if L and H:
        out["S"] = W_L * out["L"] + W_H * out["H"]
    elif L:
        out["S"] = out["L"]
    else:
        out["S"] = out["H"]
    return out


def evaluate(path, cls=None, params=None, n=None, opponents=None, seed=None, pool=None):
    h = harness()
    if pool is not None and opponents is None:
        names = list(h.pool)
        if pool == "L_F":
            opponents = [x for x in names if not is_human(x)]
        elif pool == "H_F":
            opponents = [x for x in names if is_human(x)]
    r = h.evaluate(Candidate(str(path), cls, params or {}), opponents=opponents, n=n, seed=seed)
    return r


def table(results: dict) -> str:
    rows = []
    for k in sorted(results["per_opponent"], key=lambda x: (is_human(x), x)):
        v = results["per_opponent"][k]
        rows.append(f"  {k:34s} {v['mean']:7.3f}  S {v['as_seller']['mean']:7.3f} ({v['as_seller']['deal_rate']:.2f})"
                    f"  B {v['as_buyer']['mean']:7.3f} ({v['as_buyer']['deal_rate']:.2f})"
                    f"  opp {0.5 * (v['as_seller']['opp_mean'] + v['as_buyer']['opp_mean']):6.3f}")
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("cls", nargs="?", default=None)
    ap.add_argument("params", nargs="?", default="{}")
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--pool", default=None)
    ap.add_argument("--opps", default=None)
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args(argv)
    opps = a.opps.split(",") if a.opps else None
    r = evaluate(a.path, a.cls, json.loads(a.params), n=a.n, opponents=opps, seed=a.seed, pool=a.pool)
    s = summarize(r.results)
    print(f"{Path(a.path).name}:{a.cls} {a.params}  cached={r.cached} charged={r.games_charged} "
          f"remaining={r.remaining_games}")
    print(f"  S={s['S']:.4f}  L={s['L']:.4f} (sell {s['L_sell']:.3f} buy {s['L_buy']:.3f}, n={s['nL']})"
          f"  H={s['H']:.4f} (sell {s['H_sell']:.3f} buy {s['H_buy']:.3f}, n={s['nH']})")
    if a.detail:
        print(table(r.results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
