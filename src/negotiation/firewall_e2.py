"""The iteration-1 eligibility checks (:mod:`negotiation.firewall`) run in the iteration-2 game E2.

``check_strategy_e2(target)`` runs every single-strategy check (static scan, opponent-value independence,
seed independence, validity and individual rationality, determinism, clean-subprocess isolation, speed) with
E2 as the only config and the production config, against the firewall probes, iteration 1's 9 baseline
tactics and the F2 development pool (whatever groups this checkout has), plus self-play.

Levels:
- ``full``: battery n = 2,000, E2 production size n = 10,000 against one F2 member per cluster, subprocess on;
- ``quick``: battery n = 256 against the probes, the baselines and a sample of F2, no production size,
  no subprocess check (a pre-submission smoke test; the coordinator runs ``full`` at each close).

Required checks: every check for a single-file strategy; for package-code models without a single source
file (the human-calibrated models) the static scan and the subprocess check cannot run, so the required set
is validity_ir, determinism, seed_independence and speed (iteration 1's policy for H).
The checks play games but report no payoffs; they are not development evaluations.
"""
from __future__ import annotations

import argparse
import json
import sys

from negotiation import firewall, runtime
from negotiation.e2 import E2

__all__ = ["battery_opponents_e2", "check_strategy_e2", "REQUIRED_FILE", "REQUIRED_PACKAGE", "passed_required"]

REQUIRED_FILE = ("static_scan", "opponent_value_independence", "seed_independence", "validity_ir",
                 "determinism", "subprocess_isolation", "speed")
REQUIRED_PACKAGE = ("validity_ir", "determinism", "seed_independence", "speed")


def battery_opponents_e2(sample: int | None = None) -> tuple:
    """(battery opponents, production opponents): probes + baselines + F2 (n = 2,000), and one F2 member per
    cluster (46 with all four groups; production size n = 10,000)."""
    from negotiation import baselines, pools2
    by = {s.name: s for s in baselines.baseline_specs()}
    base = [by[n] for n in firewall.DEV_POOL_BASELINES]
    pool = pools2.load_pool("F2")
    f2 = [m[3] for m in pool]
    first = {}                                        # one member per cluster: the production-size opponents
    for st, cl, _, sp in pool:
        first.setdefault((st, cl), sp)
    prod = list(first.values())
    if sample is not None and len(f2) > sample:      # every k-th member: covers each group
        k = len(f2) / sample
        f2 = [f2[int(i * k)] for i in range(sample)]
    return firewall.default_opponents(include_baselines=False) + base + f2, prod


def check_strategy_e2(target, class_name=None, params=None, *, level: str = "full", **kw):
    """:func:`negotiation.firewall.check_strategy` in E2 (see the module docstring)."""
    if level not in ("full", "quick"):
        raise ValueError("level must be 'full' or 'quick'")
    battery, prod = battery_opponents_e2(None if level == "full" else 12)
    args = dict(configs=[E2], opponents=battery, production_config=E2, speed_opponent=firewall.dev_pool_specs()[0])
    if level == "full":
        args.update(n=2000, production_sizes=(10_000,), production_opponents=prod)
    else:
        args.update(n=256, production_sizes=(), subprocess_check=False)
    args.update(kw)
    return firewall.check_strategy(target, class_name, params, **args)


def passed_required(report, package_code: bool = False, level: str = "full") -> tuple:
    """(passed, failed check names) under the required set for the target's kind. At level ``quick`` the
    subprocess check is not run and is not required."""
    if any(c.name == "load" for c in report.checks):
        return False, ["load"]
    req = set(REQUIRED_PACKAGE if package_code else REQUIRED_FILE)
    if level == "quick":
        req.discard("subprocess_isolation")
    failed = [c.name for c in report.checks if c.name in req and (not c.passed or c.skipped)]
    return not failed, failed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.firewall_e2")
    ap.add_argument("path")
    ap.add_argument("--class", dest="class_name")
    ap.add_argument("--params", default="{}")
    ap.add_argument("--level", choices=("full", "quick"), default="quick")
    a = ap.parse_args(argv)
    rep = check_strategy_e2(a.path, a.class_name, json.loads(a.params), level=a.level)
    ok, failed = passed_required(rep, level=a.level)
    print(rep.format())
    print(f"E2 eligibility ({a.level}): {'PASS' if ok else 'FAIL ' + ', '.join(failed)}")
    return 0 if ok else 1


if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())
