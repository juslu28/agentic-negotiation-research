"""(mu + lambda) evolution strategy over W3Adapt parameters; every evaluation goes through the ledgered harness.

  PYTHONHASHSEED=0 PYTHONPATH=src python w3tools/es.py --gens 3 --lam 12 --n 400 --seed 11
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np

sys.path.insert(0, "w3tools")
from ev import evaluate, harness  # noqa: E402

# name: (lo, hi, kind)
SPACE = {
    "thr_hi": (0.3, 1.0, "f"), "thr_lo": (0.05, 0.6, "f"), "thr_pow": (0.3, 3.0, "f"),
    "open_acc": (0.1, 0.8, "f"), "s_first": (0.2, 1.0, "f"), "stall_acc": (0.0, 0.5, "f"),
    "b_open": (0.0, 0.5, "f"), "plan_w": (0.65, 1.2, "f"), "w_fit": (0.3, 1.0, "f"),
    "fit_tol": (1.0, 5.0, "f"), "min_move": (1.0, 10.0, "f"), "sigma": (0.7, 3.0, "f"),
    "probe_margin": (0.0, 3.0, "f"), "tioli_margin": (0.0, 3.0, "f"), "ask_margin": (0.0, 3.0, "f"),
    "stall_step": (0.2, 0.8, "f"), "rp_frac": (0.2, 0.7, "f"),
    "plan_w_exact": (0.85, 1.15, "f"), "rmse_exact": (0.3, 2.0, "f"), "gd_margin": (0.0, 4.0, "f"),
    "gd_lo": (30.0, 55.0, "f"), "gd_lo_min": (5.0, 20.0, "f"), "open_acc": (0.1, 0.8, "f"),
    "int_tol": (0.0, 0.6, "f"), "int_w": (3.0, 15.0, "f"), "xp_margin": (0.0, 5.0, "f"), "match_w": (0.0, 8.0, "f"),
    "stair_w": (0.02, 1.0, "f"), "feed_off": (0.0, 4.0, "f"), "feed_step": (0.5, 3.0, "f"),
    "prior_tb": (0.0, 6.0, "f"), "floor_ratio": (0.7, 0.95, "f"), "gd_min_gain": (0.0, 0.3, "f"),
}


def clip(params):
    out = {}
    for k, v in params.items():
        if k not in SPACE:          # fixed (not searched)
            out[k] = v
            continue
        lo, hi, _ = SPACE[k]
        out[k] = float(min(max(v, lo), hi))
    return out


def mutate(params, rng, scale):
    child = dict(params)
    keys = list(SPACE)
    for k in rng.choice(keys, size=rng.integers(2, 6), replace=False):
        lo, hi, _ = SPACE[k]
        child[k] = child.get(k, (lo + hi) / 2) + rng.normal(0, scale * (hi - lo))
    return clip(child)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gens", type=int, default=3)
    ap.add_argument("--lam", type=int, default=12)
    ap.add_argument("--mu", type=int, default=3)
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--rseed", type=int, default=1)
    ap.add_argument("--scale", type=float, default=0.15)
    ap.add_argument("--base", default='{"probe": 2}')
    ap.add_argument("--start", default="{}")
    ap.add_argument("--path", default="strategies/w3_adapt.py")
    ap.add_argument("--cls", default="W3Adapt")
    a = ap.parse_args()
    rng = np.random.default_rng(a.rseed)
    base = json.loads(a.base)
    h = harness(4)
    start = clip(json.loads(a.start)) if a.start != "{}" else {}
    pop = []

    def score(pr):
        res, sc = evaluate(a.path, a.cls, {**base, **pr}, a.n, a.seed, h=h)
        return sc

    sc0 = score(start)
    pop.append((sc0["S"], start, sc0))
    print(f"start S={sc0['S']:.4f} L={sc0['L']:.4f} H={sc0['H']:.4f}", flush=True)
    for g in range(a.gens):
        parents = sorted(pop, key=lambda x: -x[0])[:a.mu]
        for i in range(a.lam):
            par = parents[i % len(parents)][1]
            child = mutate(par, rng, a.scale)
            sc = score(child)
            pop.append((sc["S"], child, sc))
            print(f"g{g} c{i} S={sc['S']:.4f} L={sc['L']:.4f} H={sc['H']:.4f} {json.dumps(child)}", flush=True)
    top = sorted(pop, key=lambda x: -x[0])[:5]
    print("TOP")
    for s_, pr, sc in top:
        print(f"S={s_:.4f} L={sc['L']:.4f} H={sc['H']:.4f} {json.dumps(pr)}")


if __name__ == "__main__":
    main()
