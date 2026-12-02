"""Coordinator-only: the speed recheck at the freeze (protocol 8, "Speed recheck at the freeze").

    PYTHONHASHSEED=0 PYTHONPATH=src python scripts/coordinator/speed_recheck.py

Runs on an unloaded machine: no other heavy process, one member at a time. Checks every member of
``freeze/ranking_set.json`` with ``negotiation.firewall.check_speed``, using its defaults (E0,
n = 10,000 matches per pairing, the median of 3 runs per role, process time) and a limit of 0.625 s,
the protocol's 25% tolerance over the 0.5 s limit. Writes ``research/audits/speed_recheck.json`` and
``speed_recheck.md``, including the 1-minute load average at the start and at the end.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

LIMIT, TOLERANCE = 0.5, 0.25


def main() -> int:
    from negotiation.final import build_spec
    from negotiation.firewall import check_speed
    rs = json.loads((ROOT / "freeze" / "ranking_set.json").read_text())
    load0 = os.getloadavg()
    rows = []
    for m in rs["members"]:
        spec = build_spec(m["name"], m["entry"], m.get("author") or "ranking-set", ROOT)   # as final.py
        t0 = time.time()
        r = check_speed(spec, limit=LIMIT * (1 + TOLERANCE))
        rows.append({"name": m["name"], "passed": bool(r.passed), "details": list(r.details or []),
                     "wall_s": round(time.time() - t0, 1)})
        print(f"{m['name']:<40} {'PASS' if r.passed else 'FAIL'}  {'; '.join(r.details or [])[:150]}", flush=True)
    out = {"format": "speed-recheck/v1", "limit_s": LIMIT, "tolerance": TOLERANCE,
           "effective_limit_s": LIMIT * (1 + TOLERANCE), "loadavg_start": load0, "loadavg_end": os.getloadavg(),
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "members": rows,
           "all_passed": all(r["passed"] for r in rows)}
    (ROOT / "research" / "audits" / "speed_recheck.json").write_text(json.dumps(out, indent=1))
    md = ["# Speed recheck at the freeze (protocol 8)", "",
          f"Run {out['utc']}: one member at a time, process time, E0, n = 10,000 matches per pairing, the median of "
          f"3 runs per role, against the default speed opponent. Limit {out['effective_limit_s']:.3f} s "
          f"(0.5 s + 25%). 1-minute load average {load0[0]:.2f} at the start and {out['loadavg_end'][0]:.2f} at the end.",
          "", "| Member | Result | Details |", "|---|---|---|"]
    md += [f"| {r['name']} | {'pass' if r['passed'] else '**FAIL**'} | {'; '.join(r['details'])[:200]} |" for r in rows]
    md += ["", f"All passed: **{out['all_passed']}**."]
    (ROOT / "research" / "audits" / "speed_recheck.md").write_text("\n".join(md) + "\n")
    return 0 if out["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
