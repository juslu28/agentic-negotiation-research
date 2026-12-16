"""Fill the tables of iter2/pools/L_F2_report.md (between its markers) and write L_F2_report.json: firewall checks in E2 and development measurements of the 24
F2 published-agent instances (self-play, and each of five baselines, n = 5,000 per role, share of the pie).

Run: python scripts/iter2/l_f2_report.py   (single process, about 5 minutes)
These are development numbers on public opponents, not results.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

from negotiation import baselines as bl
from negotiation import firewall as fw
from negotiation.e2 import E2, expected_pie
from negotiation.engine import play_matches
from negotiation.literature.registry_e2 import f2_family_of, f2_specs

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "iter2" / "pools"
N = 5000
SEED = 20261216
BASELINES = [bl.linear_spec(), bl.boulware_spec(), bl.conceder_spec(), bl.hardliner_spec(),
             bl.split_difference_spec()]


def share(seller_res, buyer_res):
    """Role-averaged share of the pie (%) and its standard error, from (as seller, as buyer) results."""
    pie = expected_pie(E2)
    s = seller_res.seller_payoff[:, 0]
    b = buyer_res.buyer_payoff[:, 0]
    u = (s.mean() + b.mean()) / 2
    se = np.sqrt(s.var(ddof=1) / s.size + b.var(ddof=1) / b.size) / 2
    return 100 * u / pie, 100 * se / pie


def main() -> int:
    rows = []
    for i, spec in enumerate(f2_specs()):
        t0 = time.time()
        rep = fw.check_strategy(spec, play="negotiation.engine:play_matches", configs=[E2], production_config=E2,
                                n=64, opponents=fw.default_opponents(include_baselines=False) + BASELINES,
                                production_opponents=BASELINES[:2], production_sizes=(2000,),
                                speed_n=10_000, speed_limit=1.0)
        checks = {c.name: ("PASS" if c.passed and not c.skipped else "FAIL") for c in rep.checks}
        speed = rep.check("speed").details[0].split(" s ")[0]
        seed = SEED + 100 * i
        sp = play_matches(spec, spec, E2, N, seed)
        self_share, self_se = share(sp, sp)
        row = dict(name=spec.name, family=f2_family_of(spec.name), instance=spec.meta["instance"],
                   params=spec.meta["params"], checks=checks, eligible=rep.passed, speed_s=float(speed),
                   self_share=self_share, self_se=self_se, self_deal=float(sp.deal.mean()),
                   self_deal_turn=float(sp.end_turn[sp.deal].mean()) if sp.deal.any() else None, vs={})
        bad = sp.invalid_seller + sp.invalid_buyer + sp.ir_violations_seller + sp.ir_violations_buyer
        for j, o in enumerate(BASELINES):
            a = play_matches(spec, o, E2, N, seed + 1 + 2 * j)
            b = play_matches(o, spec, E2, N, seed + 2 + 2 * j)
            bad += a.invalid_seller + a.ir_violations_seller + b.invalid_buyer + b.ir_violations_buyer
            sh, se = share(a, b)
            row["vs"][o.name] = dict(share=sh, se=se, deal=float((a.deal.mean() + b.deal.mean()) / 2),
                                     as_seller=float(100 * a.seller_payoff.mean() / expected_pie(E2)),
                                     as_buyer=float(100 * b.buyer_payoff.mean() / expected_pie(E2)))
        row["invalid_or_ir"] = int(bad)
        row["mean_vs_baselines"] = float(np.mean([v["share"] for v in row["vs"].values()]))
        rows.append(row)
        print(f"{spec.name:44s} eligible={rep.passed} self={self_share:5.1f} deal={row['self_deal']:.3f} "
              f"vsBL={row['mean_vs_baselines']:5.1f} ({time.time() - t0:.0f}s)", flush=True)
    meta = dict(config="E2 (T=10, q=0, ordered values)", n_per_role=N, seed=SEED, expected_pie=expected_pie(E2),
                baselines=[o.name for o in BASELINES])
    (OUT / "L_F2_report.json").write_text(json.dumps(dict(meta=meta, rows=rows), indent=1))
    write_md(rows)
    return 0 if all(r["eligible"] and r["invalid_or_ir"] == 0 for r in rows) else 1


def write_md(rows):
    names = [o.name for o in BASELINES]
    L = ["| instance | self-play share % | self-play deal rate | mean deal turn | " + " | ".join(names)
         + " | mean vs baselines |", "|---|---|---|---|" + "---|" * len(names) + "---|"]
    for r in rows:
        turn = "n/a" if r["self_deal_turn"] is None else f"{r['self_deal_turn']:.1f}"
        L.append(f"| {r['name']} | {r['self_share']:.1f} | {r['self_deal']:.3f} | {turn} | "
                 + " | ".join(f"{r['vs'][n]['share']:.1f}" for n in names) + f" | {r['mean_vs_baselines']:.1f} |")
    E = ["| instance | params | static scan | value indep. | seed indep. | validity/IR | determinism | "
         "subprocess | speed (s, n=10k) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        c = r["checks"]
        E.append(f"| {r['name']} | `{json.dumps(r['params'])}` | {c['static_scan']} | "
                 f"{c['opponent_value_independence']} | {c['seed_independence']} | {c['validity_ir']} | "
                 f"{c['determinism']} | {c['subprocess_isolation']} | {r['speed_s']:.3f} |")
    path = OUT / "L_F2_report.md"
    md = path.read_text()
    for tag, body in (("ELIGIBILITY", E), ("MEASUREMENTS", L)):
        head, rest = md.split(f"<!-- {tag} -->", 1)
        _, tail = rest.split(f"<!-- /{tag} -->", 1)
        md = f"{head}<!-- {tag} -->\n" + "\n".join(body) + f"\n<!-- /{tag} -->{tail}"
    path.write_text(md)


if __name__ == "__main__":
    sys.exit(main())
