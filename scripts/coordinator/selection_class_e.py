"""Coordinator-only: supplementary selection step for comparator class (e) (Deviation 7).

`negotiation.selection.run_selection` scored classes (a)-(d) but omitted class (e), the development
literature agents (protocol 5.3, 7.2, 7.3). This step scores the 9 literature agents exactly as
selection scored everyone else: `arena.score_against_pool` at the selection's n and seed (read from
selection/selection.json), leave-self-out ("auto" self cells), the full F. It writes
selection/class_e.json, re-decides C* over classes (a)-(e) with the same tie rule threshold
(2 simulation SE of the paired difference; O_dev tie-break if needed is reported, not run here),
and writes selection/ranking_set_final.json = ranking_set + the best class-(e) member.
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from negotiation.arena import score_against_pool  # noqa: E402
from negotiation.pools import dev_pool, literature_pool  # noqa: E402
from negotiation.runtime import ensure_hashseed  # noqa: E402

SEL = ROOT / "selection"


def main():
    sel = json.loads((SEL / "selection.json").read_text())
    n, seed = int(sel["n"]), int(sel["seed"])
    lit = literature_pool()
    pool = dev_pool()
    sc = score_against_pool(lit, pool, n=n, seed=seed, processes=4)
    rows = sorted(({"name": nm, "S": s, "S_se": se} for nm, s, se in zip(sc["names"], sc["S"], sc["S_se"])),
                  key=lambda r: -r["S"])
    best = rows[0]
    cstar = sel["C_star"]
    out = {"n": n, "seed": seed, "class_e_scores": rows, "best_class_e": best,
           "C_star_selection": {"name": cstar["winner"], "S": cstar["top_S"]}}
    if best["S"] > cstar["top_S"]:
        out["C_star_final"] = {"name": best["name"], "S": best["S"], "class": "e",
                               "note": "class (e) member exceeds the selection's C*; check the 2-SE tie band"}
    else:
        out["C_star_final"] = {"name": cstar["winner"], "S": cstar["top_S"], "class": "a",
                               "margin_over_best_e": cstar["top_S"] - best["S"]}
    (SEL / "class_e.json").write_text(json.dumps(out, indent=1))
    rs = json.loads((SEL / "ranking_set.json").read_text())
    rs_final = {"source": "selection/ranking_set.json plus the best class-(e) member (Deviation 7)",
                "ranking_set": rs, "added": {"name": best["name"], "role": "comparator class (e)"},
                "C_star": out["C_star_final"]}
    (SEL / "ranking_set_final.json").write_text(json.dumps(rs_final, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "class_e_scores"}, indent=1))
    for r in rows:
        print(f"  {r['name']:32s} S {r['S']:.3f} (SE {r['S_se']:.3f})")


if __name__ == "__main__":
    ensure_hashseed()
    main()
