"""Validation of oracle_lite before discovery (research/iteration2_design.md section 6): positive controls with
exact answers in E2, plus scoring timings. Writes iter2/validation/oracle_lite_validation.json.

    PYTHONPATH=src python scripts/iter2/validate_oracle_lite.py [--quick] [--no-whitebox] [--only a,d]

``--no-whitebox`` runs the oracle without the white-box attacker (fixed suite plus per-target search only) and
writes oracle_lite_validation_nowhitebox.json; ``--only`` restricts the controls by their letter.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

from negotiation import baselines as bl, theory_delegates as td
from negotiation.attackers import fixed_suite, yielder_spec
from negotiation.core import BUYER, SELLER
from negotiation.e2 import E2, expected_pie, share_pct
from negotiation.oracle import role_split_spec
from negotiation.oracle_lite import exact_final_offer_br, exact_ordered_play, oracle_lite
from negotiation.score2 import adversarial_value

QUICK = "--quick" in sys.argv
NO_WB = "--no-whitebox" in sys.argv
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
OUT = Path("iter2/validation/oracle_lite_validation" + ("_nowhitebox" if NO_WB else "") + ".json")


def probes():
    """The mimicked tactics: one F2 variant per negotiation.tactics family (attackers.default_probes)."""
    from negotiation.attackers import default_probes
    return default_probes()


def probes_v1():
    """The stand-ins used before negotiation.tactics was merged (first validation run): 12 iteration-1 baselines."""
    return [bl.boulware_spec(), bl.linear_spec(), bl.conceder_spec(), bl.hardliner_spec(),
            bl.split_difference_spec(), bl.tit_for_tat_spec(mode="absolute"), bl.tit_for_tat_spec(mode="relative"),
            bl.naive_acceptor_spec(), bl.time_dependent_spec("td_psi0.5", psi=0.5),
            bl.time_dependent_spec("td_psi2", psi=2.0), bl.hardliner_spec("hardliner10", margin=10),
            bl.split_difference_spec("split5", margin=5)]


def closed_form(d_name):
    """Independent closed forms: against PP or a hardliner the best response accepts d's fixed price iff
    profitable (d never accepts a worse price and never moves)."""
    g = np.unique(E2.cost_grid)
    i, j = np.triu_indices(g.size, k=1)
    c, v = g[i], g[j]
    if d_name == "pp":
        ps, pb = td.optimal_posted_price(SELLER, c, E2), td.optimal_posted_price(BUYER, v, E2)
    else:
        ps, pb = np.minimum(np.ceil(c) + 25, 100), np.maximum(np.floor(v) - 25, 0)
    att_buy = np.where(v >= ps, v - ps, 0).mean()     # attacker buys from d (d sells at ps)
    d_sell = np.where(v >= ps, ps - c, 0).mean()
    att_sell = np.where(pb >= c, pb - c, 0).mean()    # attacker sells to d (d buys at pb)
    d_buy = np.where(pb >= c, v - pb, 0).mean()
    sh = lambda x: float(share_pct(x, E2))           # noqa: E731
    return {SELLER: dict(attacker_share=sh(att_sell), d_share=sh(d_buy)),
            BUYER: dict(attacker_share=sh(att_buy), d_share=sh(d_sell))}


def main():
    controls = [("a_steady_conceder", "linear", bl.linear_spec()), ("b_posted_price", "pp", td.pp_spec()),
                ("c_hardliner", "hardliner", bl.hardliner_spec(margin=25)), ("d_yielder", "yielder", yielder_spec(15))]
    kw = dict(runs=1, evals=100, n_sel=5000, n_final=10000) if QUICK else {}
    kw["whitebox"] = not NO_WB
    if ONLY:
        controls = [c for c in controls if c[0][0] in ONLY]
    out = dict(config="E2", pie_points=expected_pie(E2), quick=QUICK, whitebox=not NO_WB, suite=len(fixed_suite(probes())),
               controls={}, timings={})
    for key, short, d in controls:
        t = time.perf_counter()
        ex = {r: exact_final_offer_br(d, r, E2) for r in (SELLER, BUYER)}
        res = oracle_lite(d, E2, probe_tactics=probes(), processes=2, log=lambda m: print(key, m, flush=True), **kw)
        s = res.summary()
        best = res.attackers["best"]
        row = dict(target=d.name, cstar=s["cstar"], S_adv=s["S_adv"], S_adv_se=s["S_adv_se"], groups=s["groups"],
                   S_adv_no_tie=s["S_adv_no_tie"],
                   timings=s["timings"], cap=s["cap"], whitebox=s["whitebox"], roles={})
        cs = res.cstar_spec
        try:   # exact evaluation of c* itself (all deterministic here) over every ordered pair
            ex_sell = exact_ordered_play(cs, d, E2)
            ex_buy = exact_ordered_play(d, cs, E2)
            exact_c = {SELLER: (ex_sell["seller_share"], ex_sell["buyer_share"]),
                       BUYER: (ex_buy["buyer_share"], ex_buy["seller_share"])}
        except Exception as e:  # noqa: BLE001
            exact_c = None
            row["exact_cstar_error"] = repr(e)
        passed = True
        for r in (SELLER, BUYER):
            rs = best.roles[r]
            mc, se = float(share_pct(rs.u_c, E2)), float(share_pct(rs.se_c, E2))
            gap = ex[r]["attacker_share"] - mc
            ok = gap <= 2 * se
            passed &= bool(ok)
            row["roles"][r] = dict(exact_attacker=ex[r]["attacker_share"], exact_d=ex[r]["d_share"],
                                   oracle_attacker=mc, oracle_attacker_se=se, oracle_d=float(share_pct(rs.u_d, E2)),
                                   oracle_d_se=float(share_pct(rs.se_d, E2)), gap=gap, within_2se=bool(ok),
                                   cstar=s["cstar"][r],
                                   cstar_exact_attacker=None if exact_c is None else exact_c[r][0],
                                   cstar_exact_d=None if exact_c is None else exact_c[r][1])
        if short in ("pp", "hardliner"):
            row["closed_form"] = closed_form(short)
        row["passed"] = passed
        row["seconds"] = time.perf_counter() - t
        out["controls"][key] = row
        print(key, "PASS" if passed else "FAIL", json.dumps(row["roles"]), flush=True)
    # screening timings: one entry against the ~46-attacker suite at n = 2,000 (both roles)
    suite = fixed_suite(probes())
    for nm, d in [("linear", bl.linear_spec()), ("boulware", bl.boulware_spec()), ("pp", td.pp_spec()),
                  ("hardliner", bl.hardliner_spec())]:
        t = time.perf_counter()
        av = adversarial_value(d, suite, E2, 2000, 1)
        out["timings"][nm] = dict(seconds=time.perf_counter() - t, attackers=len(suite), S_adv=av["S_adv"],
                                  cstar=av["cstar"])
        print("timing", nm, out["timings"][nm], flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
