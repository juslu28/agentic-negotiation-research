"""Coordinator-only: determine generation g's leader as protocol 6.5 defines it (Deviation 4).

Protocol 6.5: "The leader is the worker strategy with rank 1 on S. S is recomputed at
n = 20,000 for every submission within 0.5 points of the top." The arena code ranks on
its n = 5,000 scores and recomputes only inside the beaten check. This step recomputes
S for every candidate within RESCORE_WINDOW of the top arena S, at N_RESCORE on the
generation's rescore seed (seeds.stop_rule_rescore(g), the seed the beaten check uses,
so the values coincide with the beaten check's for the same strategy), and takes the
leader from those values. The arena code is unchanged.

    NEGOTIATION_SEEDS=.sealed/seeds.json python scripts/coordinator/leader_rescore.py --gen G

Writes arena/ai/gen_GG/leader_rescore.json (refuses to overwrite) and copies it to
.published/arena/ai/gen_GG/. run_generation.py reads it to choose the O_dev target and
passes the rescore leader to the next generation's beaten check (``previous=``).
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation import arena  # noqa: E402
from negotiation import discovery_config as dc  # noqa: E402
from negotiation import seeds as seedmod  # noqa: E402
from negotiation.runtime import ensure_hashseed  # noqa: E402

OUT = ROOT / "arena" / "ai"
PUB = ROOT / ".published" / "arena" / "ai"
REG = ROOT / ".coordinator" / "registry"


def _se(x) -> float:
    x = np.asarray(x, float)
    return float(x.std(ddof=1) / math.sqrt(x.size)) if x.size > 1 else float("nan")


def leader_rescore(g: int, processes: int = 4, seeds=None) -> dict:
    gdir = OUT / f"gen_{g:02d}"
    out = gdir / "leader_rescore.json"
    if out.exists():
        return json.loads(out.read_text())
    res = json.loads((gdir / "results.json").read_text())
    reg = json.loads((REG / f"gen_{g:02d}.json").read_text())
    by_name = {e["name"]: e for e in reg["entries"]}
    cands = [r for r in res["scores"] if r["candidate"] and r["role"] == "active"]
    if not cands:
        return {}
    top = max(r["S"] for r in cands)
    window = [r for r in cands if r["S"] >= top - dc.RESCORE_WINDOW]
    sd = seedmod.load_seeds(seeds)
    seed = sd.stop_rule_rescore(g)
    specs = [arena.entry_spec(arena.normalize_entry(dict(by_name[r["name"]]))) for r in window]
    t0 = time.time()
    sc = arena.score_against_pool(specs, n=dc.N_RESCORE, seed=seed, processes=processes)
    ser = np.asarray(sc["S_series"])
    li = int(np.argmax(sc["S"]))
    pid = {p["name"]: p for p in res["participants"]}
    rows = []
    for k, r in enumerate(window):
        d = ser[k] - ser[li]
        rows.append({"name": r["name"], "author": r["author"], "S_arena": r["S"], "S_rescore": sc["S"][k],
                     "S_rescore_se": sc["S_se"][k], "diff_vs_leader": float(d.mean()),
                     "diff_se": _se(d) if k != li else 0.0})
    rows.sort(key=lambda x: -x["S_rescore"])
    lname = window[li]["name"]
    leader = {"name": lname, "author": window[li]["author"], "S": sc["S"][li], "S_se": sc["S_se"][li],
              "identity": pid[lname]["identity"], "entry": pid[lname], "S_arena": window[li]["S"],
              "basis": f"S recomputed at n = {dc.N_RESCORE} (protocol 6.5)"}
    rec = {"generation": g, "rule": ("Protocol 6.5: the leader is rank 1 on S, with S recomputed at n = "
                                     f"{dc.N_RESCORE} for every candidate within {dc.RESCORE_WINDOW} points of "
                                     "the top arena S (Deviation 4: done by this coordinator step)."),
           "n": dc.N_RESCORE, "window": dc.RESCORE_WINDOW, "top_arena_S": top, "rows": rows,
           "leader": leader, "arena_leader": res["leader"]["name"] if res.get("leader") else None,
           "leader_changed": bool(res.get("leader") and res["leader"]["name"] != lname),
           "elapsed_seconds": round(time.time() - t0, 1)}
    out.write_text(json.dumps(rec, indent=1, default=float))
    PUB.joinpath(f"gen_{g:02d}").mkdir(parents=True, exist_ok=True)
    shutil.copy2(out, PUB / f"gen_{g:02d}" / "leader_rescore.json")
    # seed recorded privately only (never published)
    priv = ROOT / ".coordinator" / "arena_private" / "ai" / f"gen_{g:02d}"
    priv.mkdir(parents=True, exist_ok=True)
    (priv / "leader_rescore_seed.json").write_text(json.dumps({"seed": seed}))
    return rec


def previous_with_rescore_leader(g_prev: int) -> dict | None:
    """The previous generation's results with its leader replaced by the protocol-6.5 leader."""
    pdir = OUT / f"gen_{g_prev:02d}"
    if not (pdir / "results.json").exists():
        return None
    prev = arena.load_results(pdir)
    lr = pdir / "leader_rescore.json"
    if lr.exists():
        rec = json.loads(lr.read_text())
        if rec.get("leader"):
            L = dict(rec["leader"])
            prev["leader"] = {k: L[k] for k in ("name", "author", "S", "S_se", "identity", "entry")}
    return prev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True)
    ap.add_argument("--processes", type=int, default=4)
    a = ap.parse_args()
    rec = leader_rescore(a.gen, a.processes)
    print(json.dumps({k: v for k, v in rec.items() if k != "rule"}, indent=1, default=float))


if __name__ == "__main__":
    ensure_hashseed()
    main()
