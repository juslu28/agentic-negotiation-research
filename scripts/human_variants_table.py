"""Human-calibrated variants A and B against the 13 baselines and in self-play.

Environment: E0 with claims off (D-003), q = 0.05 and q = 0. Common random
numbers: every pairing uses the same seed, so all pairings face the same
private values (and the same breakdown draws). Each profile (12 per variant)
plays each baseline in both roles, and itself, with n games per pairing.
Baselines whose play is identical with claims off (bit-identical outcomes
against every profile, in both roles, for both variants) are merged into one row.

Usage::

    python scripts/human_variants_table.py [--n 20000] [--seed 2026]

Writes data/aggregates/human_variants_vs_baselines.json (aggregates only) and
prints the markdown tables used in research/data_audit.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from negotiation import baselines, engine
from negotiation.core import EnvConfig
from negotiation.opponents import human

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "aggregates" / "human_variants_vs_baselines.json"


def _fp(*results) -> str:
    h = hashlib.sha256()
    for r in results:
        for a in (r.deal, r.price, r.end_reason, r.end_turn):
            h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def run(n: int, seed: int) -> dict:
    out = {"n_per_pairing": n, "seed": seed, "claims_enabled": False,
           "profiles_per_variant": None, "q": {}}
    variants = {v: human.profile_specs(variant=v) for v in human.VARIANTS}
    out["profiles_per_variant"] = len(variants["A"])
    bls = baselines.baseline_specs()
    for q in (0.05, 0.0):
        cfg = EnvConfig(q=q, claims_enabled=False)
        per = {}            # (variant, baseline) -> per-profile rows
        fps = {}            # baseline -> fingerprint over everything it played
        for b in bls:
            h = hashlib.sha256()
            for v, specs in variants.items():
                rows = []
                for hs in specs:
                    rs = engine.play_matches(hs, b, cfg, n=n, seed=seed)    # human sells
                    rb = engine.play_matches(b, hs, cfg, n=n, seed=seed)    # human buys
                    assert rs.invalid_seller == rb.invalid_buyer == 0
                    assert rs.ir_violations_seller == rb.ir_violations_buyer == 0
                    h.update(_fp(rs, rb).encode())
                    rows.append({"profile": hs.name,
                                 "human_sells": float(rs.seller_payoff.mean()),
                                 "human_buys": float(rb.buyer_payoff.mean()),
                                 "opp_buys": float(rs.buyer_payoff.mean()),
                                 "opp_sells": float(rb.seller_payoff.mean()),
                                 "deal_human_sells": float(rs.deal.mean()),
                                 "deal_human_buys": float(rb.deal.mean())})
                per[(v, b.name)] = rows
            fps[b.name] = h.hexdigest()
        groups = {}
        for b in bls:
            groups.setdefault(fps[b.name], []).append(b.name)
        selfp = {}
        for v, specs in variants.items():
            rows = []
            for hs in specs:
                r = engine.play_matches(hs, hs, cfg, n=n, seed=seed)
                rows.append({"profile": hs.name, "seller": float(r.seller_payoff.mean()),
                             "buyer": float(r.buyer_payoff.mean()), "deal": float(r.deal.mean()),
                             "efficiency": float(r.realized_surplus.mean() / r.first_best_surplus.mean())})
            selfp[v] = rows
        qd = {"groups": [g for g in groups.values()], "rows": [], "self_play": {}}
        for names in groups.values():
            row = {"baselines": names}
            for v in human.VARIANTS:
                rr = per[(v, names[0])]
                m = lambda k: float(np.mean([x[k] for x in rr]))
                row[v] = {"human_sells": m("human_sells"), "human_buys": m("human_buys"),
                          "deal": float(np.mean([(x["deal_human_sells"] + x["deal_human_buys"]) / 2
                                                 for x in rr])),
                          "opp_avg": float(np.mean([(x["opp_buys"] + x["opp_sells"]) / 2 for x in rr])),
                          "human_avg_profile_range": [
                              float(min((x["human_sells"] + x["human_buys"]) / 2 for x in rr)),
                              float(max((x["human_sells"] + x["human_buys"]) / 2 for x in rr))],
                          "per_profile": rr}
            qd["rows"].append(row)
        for v in human.VARIANTS:
            rr = selfp[v]
            qd["self_play"][v] = {k: float(np.mean([x[k] for x in rr]))
                                  for k in ("seller", "buyer", "deal", "efficiency")}
            qd["self_play"][v]["per_profile"] = rr
        out["q"][str(q)] = qd
    return out


def markdown(res: dict) -> str:
    lines = []
    for q, qd in res["q"].items():
        lines.append(f"\n**q = {q}** (claims off; n = {res['n_per_pairing']:,} games per pairing; "
                     f"means over {res['profiles_per_variant']} profiles)\n")
        lines.append("| Opponent | A: sells | A: buys | A: deal | A: opp. | "
                     "B: sells | B: buys | B: deal | B: opp. |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for row in qd["rows"]:
            cells = [" = ".join(row["baselines"])]
            for v in ("A", "B"):
                r = row[v]
                cells += [f"{r['human_sells']:.2f}", f"{r['human_buys']:.2f}",
                          f"{r['deal']:.2f}", f"{r['opp_avg']:.2f}"]
            lines.append("| " + " | ".join(cells) + " |")
        sp = qd["self_play"]
        cells = ["self-play (profile vs itself)"]
        for v in ("A", "B"):
            cells += [f"{sp[v]['seller']:.2f}", f"{sp[v]['buyer']:.2f}", f"{sp[v]['deal']:.2f}",
                      f"eff. {sp[v]['efficiency']:.2f}"]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args(argv)
    t0 = time.time()
    res = run(args.n, args.seed)
    res["elapsed_s"] = round(time.time() - t0, 1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    print(markdown(res))
    print(f"\nwrote {OUT.relative_to(ROOT)} in {res['elapsed_s']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
