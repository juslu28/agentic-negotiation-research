"""Coordinator-only: assemble the iteration-2 development pool F2 (design section 2) and check it in E2.

    python scripts/coordinator/iter2_build_f2.py manifest          # copy group A, write iter2/pools/F2.json
    python scripts/coordinator/iter2_build_f2.py check [--processes 2]   # E2 eligibility of A and H, report

Group A is ONLY iteration 1's 40 strategies by its 10 isolated authors (written with only the rules and the
baselines). Iteration 1's discovery workers' strategies are NOT in F2: they carry detection rules tuned to
published agents that are now in the held-out half. The A files are copied byte for byte (sha256 checked)
to iter2/pools/A_dev/<author>/, so the clones never need the iteration-1 directory they came from.

`check` runs the single-strategy firewall checks in E2 (negotiation.firewall_e2, level full) on every A and
H member, excludes failures with the reason (manifest field `excluded`), and writes
iter2/pools/F2_eligibility.json and iter2/pools/F2_report.md. Re-run `manifest` (keeps exclusions) after
the tactics and literature builders merge, so groups C and L enter the manifest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation import pools2, runtime  # noqa: E402
from negotiation.core import StrategySpec  # noqa: E402

SRC_A = ROOT / "heldout" / "A_R"            # iteration 1's held-out AI authors (now development material)
POOLS = ROOT / "iter2" / "pools"
ELIG = POOLS / "F2_eligibility.json"
CKPT = POOLS / "F2_eligibility.partial.jsonl"   # working file, not committed
REPORT = POOLS / "F2_report.md"
STATS_N, STATS_SEED = 5000, 20261215


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def copy_group_a() -> list:
    members = []
    for f in sorted(SRC_A.glob("a[0-9][0-9]/*.py")):
        author = f.parent.name
        dst = pools2.A_DIR / author / f.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or sha(dst) != sha(f):
            shutil.copy2(f, dst)
        assert sha(dst) == sha(f)
        members.append({"stratum": "A", "cluster": author, "name": f"A_{author}_{f.stem}",
                        "entry": {"kind": "file", "path": dst.relative_to(ROOT).as_posix(), "class": None,
                                  "params": {}, "sha256": sha(dst)}})
    if len(members) != 40 or len({m["cluster"] for m in members}) != 10:
        raise SystemExit(f"expected 40 A strategies by 10 authors, found {len(members)}")
    return members


def write_manifest() -> dict:
    old = pools2.load_manifest()
    members = copy_group_a()
    groups = {"A": "loaded"}
    for g in ("C", "L", "H"):
        try:
            rows = pools2.group_members(g, {"members": members})
            groups[g] = "loaded"
        except pools2.GroupUnavailable as e:
            groups[g] = f"pending: {e}"
            continue
        for st, cl, nm, spec in rows:
            meta = spec.meta or {}
            members.append({"stratum": st, "cluster": cl, "name": nm,
                            "entry": {"kind": {"C": "tactic", "L": "literature", "H": "human"}[g],
                                      "class": meta.get("class"), "params": meta.get("params"),
                                      "variant": meta.get("variant")}})
    man = {"format": "iter2-F2/v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "strata": list(pools2.STRATA), "weights": "strata 1/4 each; clusters equal within a stratum; members "
           "equal within a cluster (negotiation.pools2.member_weights)", "groups": groups,
           "members": members, "excluded": old.get("excluded", [])}
    pools2.MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    pools2.MANIFEST.write_text(json.dumps(man, indent=1) + "\n")
    print(f"{pools2.MANIFEST.relative_to(ROOT)}: {len(members)} members; groups {groups}")
    return man


# ---------------------------------------------------------------------------
# E2 eligibility of A and H
# ---------------------------------------------------------------------------
def _check_one(i):
    from negotiation import firewall_e2
    from negotiation.parallel import context
    st, cl, nm, spec = context()["members"][i]
    t0 = time.time()
    package = st in "CH"    # trusted package code (tactics package; human model + profile file), as iteration 1's H
    if st == "H":           # no single source file: static scan and subprocess check cannot run
        target = StrategySpec(nm, spec.factory, spec.family, {k: v for k, v in spec.meta.items() if k != "source"})
    else:
        target = spec
    rep = firewall_e2.check_strategy_e2(target, level="full")
    ok, failed = firewall_e2.passed_required(rep, package_code=package)
    return {"name": nm, "stratum": st, "cluster": cl, "passed": ok, "failed": failed,
            "required": list(firewall_e2.REQUIRED_PACKAGE if package else firewall_e2.REQUIRED_FILE),
            "checks": {c.name: {"passed": c.passed, "skipped": c.skipped, "summary": c.details[0] if c.details else "",
                                "details": c.details[1:8]} for c in rep.checks},
            "seconds": round(time.time() - t0, 1)}


def run_checks(processes: int) -> dict:
    from negotiation.harness import engine_fingerprint
    from negotiation.parallel import fork_map
    members = pools2.load_pool("F2", strict=True)
    fp = engine_fingerprint()
    done = {}                       # per-member checkpoint (same engine fingerprint): a restart resumes
    if CKPT.exists():
        for line in CKPT.read_text().splitlines():
            r = json.loads(line)
            if r.get("engine_fingerprint") == fp:
                done[r["name"]] = r
    todo = [i for i, m in enumerate(members) if m[2] not in done]

    def keep(r):
        r["engine_fingerprint"] = fp
        with open(CKPT, "a") as fh:
            fh.write(json.dumps(r) + "\n")
        done[r["name"]] = r
    print(f"{len(done)} members checkpointed, {len(todo)} to check", flush=True)
    fork_map(_check_one, todo, {"members": members}, processes, chunksize=1, consume=keep)
    rows = [{k: v for k, v in done[m[2]].items() if k != "engine_fingerprint"} for m in members]
    excluded = [{"name": r["name"], "stratum": r["stratum"], "reason": "E2 eligibility failed: " +
                 "; ".join(f"{c}: {r['checks'].get(c, {}).get('summary', '')}" for c in r["failed"])}
                for r in rows if not r["passed"]]
    rec = {"format": "iter2-F2-eligibility/v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "engine_fingerprint": fp,
           "settings": "negotiation.firewall_e2.check_strategy_e2(level='full'): E2 battery n=2000 vs the 8 probes, "
                       "the 9 iteration-1 baselines and F2 (groups present) + self-play; E2 production size n=10000 vs "
                       "one F2 member per cluster; subprocess under PYTHONHASHSEED 0 and 1729; speed n=10000 limit 0.5 s",
           "summary": {"members": len(rows), "passed": sum(r["passed"] for r in rows),
                       "by_stratum": {s: {"members": sum(r["stratum"] == s for r in rows),
                                          "passed": sum(r["passed"] for r in rows if r["stratum"] == s)} for s in pools2.STRATA}},
           "members": rows, "excluded": excluded}
    ELIG.write_text(json.dumps(rec, indent=1) + "\n")
    man = pools2.load_manifest()
    man["excluded"] = sorted(excluded, key=lambda x: x["name"])
    pools2.MANIFEST.write_text(json.dumps(man, indent=1) + "\n")
    print(json.dumps(rec["summary"]), "excluded:", [x["name"] for x in excluded])
    return rec


# ---------------------------------------------------------------------------
# Report statistics (descriptive; game units: share of the pie)
# ---------------------------------------------------------------------------
def _rounds(r, T):
    """Agreement round of each deal: turn t -> t // 2 + 1 (the final response T counts as round T // 2)."""
    t = np.asarray(r.end_turn)[np.asarray(r.deal)]
    return np.minimum(t // 2 + 1, T // 2)


def member_stats(spec, opps, cfg):
    from negotiation.e2 import expected_pie
    from negotiation.engine import play_matches
    out = {}
    for label, o in opps.items():
        o = spec if o is None else o
        rs = play_matches(spec.build(), o.build(), cfg, STATS_N, STATS_SEED)
        rb = play_matches(o.build(), spec.build(), cfg, STATS_N, STATS_SEED)
        u = 0.5 * (np.mean(rs.seller_payoff) + np.mean(rb.buyer_payoff))
        out[label] = {"deal": 0.5 * (np.mean(rs.deal) + np.mean(rb.deal)), "share": 100 * u / expected_pie(cfg)}
    return out


def h_dynamics(specs, cfg):
    """Self-play of each H model: agreement rounds, opening ratios, walk rate (pooled over models)."""
    from negotiation.core import END_WALK_BUYER, END_WALK_SELLER
    from negotiation.engine import play_matches
    rounds, s_open, b_ratio, walks, deals = [], [], [], [], []
    for s in specs:
        r = play_matches(s.build(), s.build(), cfg, STATS_N, STATS_SEED, record=True)
        off = np.asarray(r.offers)[:, 0, :]
        rounds.append(_rounds(r, cfg.T))
        s_open.append(off[:, 0][off[:, 0] >= 0] / cfg.price_max)
        ok = (off[:, 0] > 0) & (off[:, 1] >= 0)
        b_ratio.append(off[ok, 1] / off[ok, 0])
        er = np.asarray(r.end_reason)
        walks.append(np.mean((er == END_WALK_BUYER) | (er == END_WALK_SELLER)))
        deals.append(np.mean(r.deal))
    rd = np.concatenate(rounds)
    return {"deal": float(np.mean(deals)), "walk": float(np.mean(walks)),
            "round_dist": {k: float(np.mean(rd == k)) for k in range(1, cfg.T // 2 + 1)},
            "mean_round": float(rd.mean()), "seller_open": float(np.median(np.concatenate(s_open))),
            "buyer_first_ratio": float(np.median(np.concatenate(b_ratio)))}


def write_report(rec: dict) -> None:
    from negotiation import baselines
    from negotiation.discovery_config import e0_config
    from negotiation.e2 import E2
    by = {s.name: s for s in baselines.baseline_specs()}
    opps = {"self-play": None, "linear": by["linear"], "boulware": by["boulware"]}
    members = pools2.load_pool("F2", strict=True)
    elig = {r["name"]: r for r in rec["members"]}
    L = ["# F2 development pool in E2", "",
         f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by "
         "`scripts/coordinator/iter2_build_f2.py check`. Descriptive only (not a ledgered evaluation). "
         "Units: share of the pie (%), role-averaged; 50% is an even split of every deal.", "",
         "## Contents", "",
         "- **A** (AI-written): iteration 1's 40 strategies by 10 isolated authors (cluster = author). Iteration 1's "
         "four discovery workers' strategies are deliberately not in F2 (their detection rules were tuned to "
         "published agents that are now held out).",
         "- **H** (human-calibrated, synthetic, not people): the 12 DEV cells x value mappings A and B (cluster = cell).",
         "- **C** (common tactics): the dev variants of the 12 families of `negotiation.tactics` (cluster = family).",
         "- **L** (published agents): the 12 F2 families of `negotiation.literature.registry_e2`, 2 instances each "
         "(cluster = family).", "",
         "## E2 eligibility", "",
         f"Single-strategy firewall checks in E2 ({rec['settings']}). A and L (single files): every check required. "
         "C and H (trusted package code; H has no single source file): validity_ir, determinism, "
         "seed_independence and speed required, as for iteration 1's H; the other checks are run and reported.", "",
         f"Result: {rec['summary']['passed']} of {rec['summary']['members']} passed. Excluded: "
         + (", ".join(f"`{x['name']}` ({x['reason']})" for x in rec["excluded"]) or "none") + ".", "",
         f"## Per member in E2 (n = {STATS_N:,} per role, seed {STATS_SEED})", "",
         "Deal rate and share against itself, iteration 1's `linear` and `boulware` baselines. In self-play the "
         "share is half the efficiency.", "",
         "| Member | Group | Cluster | E2 check | Deal self | Share self | Deal vs linear | Share vs linear | "
         "Deal vs boulware | Share vs boulware |", "|---|---|---|---|---|---|---|---|---|---|"]
    for st, cl, nm, spec in members:
        s = member_stats(spec, opps, E2)
        ok = "pass" if elig.get(nm, {}).get("passed") else "FAIL"
        L.append(f"| `{nm}` | {st} | {cl} | {ok} | " + " | ".join(
            f"{s[k]['deal']:.2f} | {s[k]['share']:.1f}" for k in opps) + " |")
    e0 = e0_config()
    L += ["", "## H models: dynamics in E2 against iteration 1's E0", "",
          f"Self-play of each H model (n = {STATS_N:,}, seed {STATS_SEED}), pooled over the 12 cells of each "
          "mapping. E0 is iteration 1's game (T = 20 turns, 10 rounds, breakdown q = 0.05, independent values, "
          "so some E0 games cannot trade). Round k = turns 2k-2 and 2k-1; the final response counts in the last "
          "round. Opening ratios: the seller's first ask / 100 and the buyer's first counter / the seller's ask "
          "(medians).", ""]
    dyn = {}
    for v in ("A", "B"):
        specs = [m[3] for m in members if m[0] == "H" and m[3].meta.get("variant") == v]
        d2, d0 = h_dynamics(specs, E2), h_dynamics(specs, e0)
        dyn[v] = d2
        L += [f"**Mapping {v}**", "", "| Game | Deal rate | Walk-away rate | Mean agreement round | Seller opening "
              "/ 100 | Buyer first counter / ask | Agreements by round |", "|---|---|---|---|---|---|---|"]
        for nm_, d in (("E2", d2), ("E0", d0)):
            dist = ", ".join(f"{k}: {p:.2f}" for k, p in d["round_dist"].items() if p >= 0.005)
            L.append(f"| {nm_} | {d['deal']:.2f} | {d['walk']:.2f} | {d['mean_round']:.2f} | {d['seller_open']:.2f} | "
                     f"{d['buyer_first_ratio']:.2f} | {dist} |")
        L.append("")
    early = {v: d["round_dist"][2] + d["round_dist"][3] for v, d in dyn.items()}
    last = {v: d["round_dist"][5] for v, d in dyn.items()}
    L += ["## Validity note", "",
          "The H models were fitted to CraigslistBargain chats that had **no 5-round limit** (no fixed deadline at "
          "all), then mapped onto iteration 1's 10-round E0 game; E2 cuts the game to 5 rounds without refitting. "
          "They neither know nor react to the deadline, so the deadline effect that theory predicts for strategic "
          "players is absent from their own play: in E2 self-play "
          f"{early['A']:.0%} (mapping A) and {early['B']:.0%} (B) of their agreements come in rounds 2-3 and only "
          f"{last['A']:.0%} and {last['B']:.0%} in round 5, much as in E0. The cut therefore rarely binds in their "
          "own play, but it would against an opponent that stalls. The bigger change is the values: in E2 a deal is "
          "always possible, so every walk-away (fitted hazard, unchanged) destroys surplus; "
          f"{dyn['A']['walk']:.0%} (A) and {dyn['B']['walk']:.0%} (B) of their self-play games end that way. "
          "Against tough opponents they walk or concede a lot (see their low shares against `boulware` above). "
          "The models also never saw ordered values. Treat H as a synthetic stress test calibrated to human "
          "openings, concession sizes and walk-away rates, not as a prediction of how people would play a "
          "five-round game.", ""]
    REPORT.write_text("\n".join(L))
    print(f"wrote {REPORT.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("manifest", "check", "report"))
    ap.add_argument("--processes", type=int, default=2)
    a = ap.parse_args()
    if a.cmd == "manifest":
        write_manifest()
    elif a.cmd == "check":
        write_report(run_checks(a.processes))
    else:
        write_report(json.loads(ELIG.read_text()))


if __name__ == "__main__":
    runtime.ensure_hashseed()
    main()
