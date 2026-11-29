"""Run several parameter variants of one strategy through the harness and print a compact table.

    PYTHONPATH=src python tools/sweep.py strategies/x.py Cls variants.json [--n 1000] [--pool H_F]

variants.json: a JSON list of {"label": ..., "params": {...}}. Every game goes through the
DevHarness (tools/evaluate.py). Per-opponent cells are printed with --opps-detail NAME,...
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import evaluate, summarize  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("cls")
    ap.add_argument("variants")
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--pool", default=None)
    ap.add_argument("--opps", default=None)
    ap.add_argument("--show", default=None, help="comma-separated opponents to print per variant")
    a = ap.parse_args(argv)
    variants = json.loads(Path(a.variants).read_text()) if Path(a.variants).exists() else json.loads(a.variants)
    opps = a.opps.split(",") if a.opps else None
    show = a.show.split(",") if a.show else []
    for v in variants:
        r = evaluate(a.path, a.cls, v.get("params", {}), n=a.n, opponents=opps, seed=a.seed, pool=a.pool)
        s = summarize(r.results)
        extra = ""
        for o in show:
            c = r.results["per_opponent"].get(o)
            if c:
                extra += f" | {o[:14]} {c['as_seller']['mean']:.2f}/{c['as_buyer']['mean']:.2f}"
        print(f"{v.get('label', '?'):18s} S={s['S']:.3f} L={s['L']:.3f} ({s['L_sell']:.2f}/{s['L_buy']:.2f}) "
              f"H={s['H']:.3f} ({s['H_sell']:.3f}/{s['H_buy']:.3f}) chg={r.games_charged} rem={r.remaining_games}"
              + extra, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
