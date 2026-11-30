"""Coordinator-only: compare a pre-final oracle validity re-run with the pre-discovery results.

    python scripts/coordinator/oracle_validity_compare.py research/audits/oracle_validity_prediscovery NEWDIR

For every result file it reports the numeric leaves that differ (timing fields excluded) and every
pass/fail flag ("passed") in the new run. The oracle is deterministic given its seeds, so the
pre-final re-run is expected to reproduce the pre-discovery numbers exactly (Deviation 5 touches
only targets with no root path alive at the attacker's last offer turn, such as never-trade).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

SKIP = {"elapsed", "build_seconds", "seconds", "wall_seconds", "elapsed_seconds"}


def leaves(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in SKIP:
                continue
            yield from leaves(v, f"{path}.{k}" if path else str(k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from leaves(v, f"{path}[{i}]")
    else:
        yield path, x


def main():
    old_dir, new_dir = Path(sys.argv[1]), Path(sys.argv[2])
    report = {"files": {}, "all_identical": True, "failed_flags": []}
    for f in sorted(old_dir.glob("*.json")):
        g = new_dir / f.name
        if not g.exists():
            report["files"][f.name] = "MISSING in the new run"
            report["all_identical"] = False
            continue
        a, b = dict(leaves(json.loads(f.read_text()))), dict(leaves(json.loads(g.read_text())))
        diffs = []
        for k in sorted(set(a) | set(b)):
            x, y = a.get(k), b.get(k)
            if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
                if not (x == y or (isinstance(x, float) and isinstance(y, float) and math.isnan(x) and math.isnan(y))):
                    diffs.append((k, x, y))
            elif x != y:
                diffs.append((k, x, y))
        for k, v in b.items():
            if k.endswith("passed") and v is False:
                report["failed_flags"].append(f"{f.name}:{k}")
        report["files"][f.name] = {"n_diffs": len(diffs), "first_diffs": diffs[:5]}
        if diffs:
            report["all_identical"] = False
    print(json.dumps(report, indent=1, default=str))


if __name__ == "__main__":
    main()
