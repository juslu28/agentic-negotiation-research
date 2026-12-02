"""Coordinator-only: apply the pre-specified oracle validity criteria (docs/oracle_spec.md sections 7.1-7.3,
reported in its section 9) to the pre-discovery run and to the pre-final re-run (protocol 9.5).

    python scripts/coordinator/oracle_validity_criteria.py research/audits/oracle_validity_prediscovery \
        .coordinator/oracle_validity_prefinal > research/audits/oracle_validity_prefinal.md

Each criterion is read exactly as section 9 states it.
- Truthful Boulware at q = 0: d <= 1.0.
- PP at q = 0.05, per role and role-averaged: d = reference +- 2 SE.
- AGD named exploit, per role at q = 0.05 and q = 0: challenger >= reference - 2 SE.
- Jittered Boulware (seller) at q = 0: white-box d <= 1.4014 + 2 SE.
- Ceiling and Myerson-Satterthwaite: each output's own ``passed`` flags.
- T = 4 regret: reported next to the pre-discovery value. No threshold is stated in the spec.
Numerical drift between the two runs is expected: the code changed between them (the literature dev
agents joined F, so the white-box menu gained roots; Deviation 5). A criterion either passes in both
runs or the change is flagged.
"""
import json
import sys
from pathlib import Path

OLD, NEW = Path(sys.argv[1]), Path(sys.argv[2])


def load(d, f):
    p = d / f
    return json.loads(p.read_text()) if p.is_file() else None


def criteria(d):
    rows = []

    def add(name, value, ok, detail):
        rows.append((name, value, ok, detail))

    b = load(d, "final_boulware_q0.0.json")
    if b:
        x = b["attackers"]["best"]
        add("Truthful Boulware, q = 0: d <= 1.0", x["S_adv"], x["S_adv"] <= 1.0, f"SE {x['se_d']:.4f}")
    pp = load(d, "final_PP_q0.05.json")
    if pp:
        x = pp["attackers"]["best"]
        for lab, part, ref in (("PP sells", x["buyer"], 8.3325), ("PP buys", x["seller"], 7.9653)):
            add(f"PP, q = 0.05, {lab}: d = {ref} +- 2 SE", part["u_d"], abs(part["u_d"] - ref) <= 2 * part["se_d"],
                f"SE {part['se_d']:.4f}; {(part['u_d'] - ref) / part['se_d']:+.1f} SE")
        add("PP, q = 0.05, role-averaged: d = 8.1489 +- 2 SE", x["S_adv"], abs(x["S_adv"] - 8.1489) <= 2 * x["se_d"],
            f"SE {x['se_d']:.4f}; {(x['S_adv'] - 8.1489) / x['se_d']:+.1f} SE")
    for q, refs in (("0.05", (("attacker sells", "seller", 5.3821), ("attacker buys", "buyer", 5.6194))),
                    ("0.0", (("attacker sells", "seller", 10.1406), ("attacker buys", "buyer", 10.1406)))):
        a = load(d, f"final_AGD_q{q}.json")
        if a:
            x = a["attackers"]["best"]
            for lab, role, ref in refs:
                part = x[role]
                add(f"AGD named exploit, q = {q}, {lab}: challenger >= {ref} - 2 SE", part["u_c"],
                    part["u_c"] >= ref - 2 * part["se_c"], f"SE {part['se_c']:.4f}; AGD left {part['u_d']:.4f}")
    jb = load(d, "jb_JB_q0.0.json")
    if jb:
        w = jb["whitebox"]
        add("Jittered Boulware sells, q = 0: white-box d <= 1.4014 + 2 SE", w["u_d"], w["u_d"] <= 1.4014 + 2 * w["se_d"],
            f"SE {w['se_d']:.4f}")
    jb5 = load(d, "jb_JB_q0.05.json")
    if jb5:
        w = jb5["whitebox"]
        add("Jittered Boulware sells, q = 0.05 (recorded; reference 0.5288)", w["u_d"], True, f"SE {w['se_d']:.4f}")
    for f in sorted(d.glob("final_*.json")):
        x = json.loads(f.read_text())
        if "error" in x:
            add(f"{f.stem}: ran", None, False, x["error"][-200:])
            continue
        add(f"{f.stem}: ceiling", x["attackers"]["best"]["S_adv"], bool(x["ceiling"]["passed"]), "S_adv shown")
        add(f"{f.stem}: Myerson-Satterthwaite", x["ms"]["efficiency"], bool(x["ms"]["passed"]),
            f"applies: {x['ms']['applies']}")
    for f in sorted(d.glob("t4_*.json")):
        x = json.loads(f.read_text())
        if "error" in x:
            add(f"{f.stem}: ran", None, False, x["error"][-200:])
            continue
        add(f"{f.stem}: T = 4 regret seller / buyer", x["seller"]["regret"], True,
            f"{x['seller']['regret']:.4f} / {x['buyer']['regret']:.4f} (recorded)")
    return rows


old = {r[0]: r for r in criteria(OLD)}
new = criteria(NEW)
print("# Oracle validity checks re-run before the final evaluation (protocol 9.5)\n")
print(f"Pre-discovery: `{OLD}`. Re-run: `{NEW}` (oracle after Deviation 5; same script and seeds).\n")
print("| Criterion | Pre-discovery | Re-run | Re-run detail |")
print("|---|---|---|---|")
fails = 0
for name, val, ok, det in new:
    o = old.get(name)
    ov = "missing" if o is None else (f"{o[1]:.4f} {'pass' if o[2] else 'FAIL'}" if o[1] is not None else "error")
    nv = f"{val:.4f} {'pass' if ok else '**FAIL**'}" if val is not None else "**error**"
    fails += (not ok)
    print(f"| {name} | {ov} | {nv} | {det} |")
missing = sorted(set(old) - {r[0] for r in new})
print(f"\nCriteria failing in the re-run: **{fails}**. Pre-discovery rows missing from the re-run: {len(missing)}"
      + (f" ({', '.join(missing)})" if missing else "") + ".")
sys.exit(1 if fails or missing else 0)
