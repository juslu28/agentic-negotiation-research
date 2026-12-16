#!/usr/bin/env python
"""Fresh automated attacker (O_dev) for EVERY main entry of a closed league generation (protocol v2, Deviation 1).

The close computes O_dev only for the two island leaders. From generation 1 on, the coordinator also runs
the same O_dev (same code, n, budget and re-evaluation as the close: ``league._odev_task``'s settings) for
every main entry, and publishes the values to all agents. Reason: several agents reported that they could
raise S_adv by steering WHICH attacker of the visible set earns the most; a fresh search per entry is the
robustness measure that selection uses (protocol section 5.4).

    PYTHONPATH=src python scripts/coordinator/iter2_odev_all.py --gen G --seeds-file .sealed/iter2/seeds.json

Writes ``iter2/league/gen_GG/close/odev_all.json`` and ``odev_all.md`` and copies the .md into every clone's
``league/gen_GG/``. The seed is derived from the sealed ``odev_g<G>`` key and the entry's index, with a tag
that differs from the close's own O_dev stream.
"""
import argparse
import json
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation import league as L  # noqa: E402
from negotiation.e2 import E2, share_pct  # noqa: E402
from negotiation.oracle import dev_challenger  # noqa: E402
from negotiation.seeds import derive  # noqa: E402

TAG_ALL = 77   # distinct from the close's own O_dev tag


def _one(args):
    entry, seed = args
    spec = L.entry_spec(L._entry_from_public(ROOT / "iter2" / "league", entry))
    r = dev_challenger(spec, config=E2, n=L.ODEV_N, budget_games=L.ODEV_BUDGET, seed=seed,
                       reeval_n=L.ODEV_REEVAL_N, processes=1)
    fr = r.fresh
    return {"name": entry["name"], "agent": entry["agent"], "island": entry["island"],
            "S_adv_odev": float(share_pct(fr.u_d, E2)), "S_adv_odev_se": float(share_pct(fr.se_d, E2)),
            "odev_own": float(share_pct(fr.u_c, E2))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True)
    ap.add_argument("--seeds-file", required=True)
    ap.add_argument("--processes", type=int, default=2)
    ap.add_argument("--reps", type=int, default=3, help="independent attacker searches per entry; the lowest counts")
    a = ap.parse_args()
    close = ROOT / "iter2" / "league" / f"gen_{a.gen:02d}" / "close"
    res = json.loads((close / "results.json").read_text())
    mains = [e for e in res["candidates"] if e["slot"] == "main"]
    base = derive(int(json.loads(Path(a.seeds_file).read_text())[f"odev_g{a.gen}"]), TAG_ALL)
    scores = {s["name"]: s for s in res["scores"]} if isinstance(res["scores"], list) else res["scores"]
    t0 = time.time()
    with ProcessPoolExecutor(a.processes) as ex:
        raw = list(ex.map(_one, [(e, derive(base, i * 100 + k)) for i, e in enumerate(mains) for k in range(a.reps)]))
    rows = []
    for i in range(len(mains)):
        grp = raw[i * a.reps:(i + 1) * a.reps]
        best = dict(min(grp, key=lambda r: r["S_adv_odev"]))
        best["S_adv_odev_all"] = [r["S_adv_odev"] for r in grp]
        rows.append(best)
    lead = {v["name"]: res["odev"][isl]["S_adv_odev"] for isl, v in res.get("island_leaders", {}).items()
            if isl in (res.get("odev") or {})}
    for r in rows:   # the close's own search against an island leader counts as one more search
        if r["name"] in lead:
            r["S_adv_odev_all"].append(lead[r["name"]])
            r["S_adv_odev"] = min(r["S_adv_odev"], lead[r["name"]])
    for r in rows:
        s = scores.get(r["name"], {})
        r["U"] = s.get("U")
        r["S_adv_close"] = s.get("S_adv")
        r["S2_close"] = s.get("S2")
        r["S2_odev"] = None if r["U"] is None else 0.5 * r["U"] + 0.5 * min(r["S_adv_odev"], r["S_adv_close"])
    rows.sort(key=lambda r: -(r["S2_odev"] or 0))
    out = {"format": "iter2-odev-all/v1", "generation": a.gen, "n": L.ODEV_N, "budget_games": L.ODEV_BUDGET,
           "reeval_n": L.ODEV_REEVAL_N, "reps": a.reps, "seconds": time.time() - t0, "rows": rows}
    (close / "odev_all.json").write_text(json.dumps(out, indent=1))
    md = [f"# Generation {a.gen}: every main entry against a fresh automated attacker (O_dev)", "",
          f"The coordinator ran {a.reps} independent fresh attacker searches against EVERY main entry (the same search",
          "the leaderboard reports for island leaders; the searches vary a lot from seed to seed). `S_adv (fresh)` is",
          "the LOWEST share the entry keeps against any of them. `S2 (robust)` uses the lower of the close's S_adv",
          "and the fresh one. (An island leader has one more search: the close's own.) Final selection re-scores the top entries against a fresh",
          "attacker search per entry, so an S_adv that depends on WHICH visible attacker earns the most will not",
          "survive. All numbers are shares of the pie (%).", "",
          "| entry | island | U | S_adv (close) | S_adv (fresh) | S2 (close) | S2 (robust) |", "|---|---|---|---|---|---|---|"]
    f = lambda x: "n/a" if x is None else f"{x:.1f}"
    for r in rows:
        md.append(f"| {r['name']} | {r['island']} | {f(r['U'])} | {f(r['S_adv_close'])} | {f(r['S_adv_odev'])} | "
                  f"{f(r['S2_close'])} | {f(r['S2_odev'])} |")
    (close / "odev_all.md").write_text("\n".join(md) + "\n")
    for ag in ("a1", "a2", "a3", "a4", "a5", "a6"):
        dst = ROOT / "workspace2" / ag / "league" / f"gen_{a.gen:02d}"
        if dst.is_dir():
            shutil.copy(close / "odev_all.md", dst / "odev_all.md")
    print("\n".join(md[9:]))
    print(f"done in {out['seconds']:.0f} s")


if __name__ == "__main__":
    main()
