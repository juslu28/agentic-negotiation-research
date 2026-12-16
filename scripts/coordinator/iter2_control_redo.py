"""Protocol v2, Deviation 2: redo control generations >= 1.

Control generations 1 and 2 ran before `iter2/league/attackers.json` existed, so they trained against the
fixed attacker suite only, not against A_{g-1} (suite + league attackers) as section 5.2 requires. Generation 0
is unaffected (A_{-1} is the fixed suite). This script moves every generation >= 1 file of every seed, and
the matching ledger lines, to `iter2/control/superseded_no_league_attackers/` (kept, never deleted), so that
`control2 run` recomputes those generations from the generation-0 state with the same seeds and budgets.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "iter2" / "control" / "matched"
DST = ROOT / "iter2" / "control" / "superseded_no_league_attackers"


def main():
    log = []
    for kd in sorted(SRC.glob("control_seed_*")):
        out = DST / kd.name
        for gd in sorted(kd.glob("gen_*")):
            if int(gd.name[4:]) >= 1:
                out.mkdir(parents=True, exist_ok=True)
                shutil.move(str(gd), str(out / gd.name))
                log.append(f"{kd.name}/{gd.name}")
        for ld in sorted(p for p in kd.iterdir() if p.is_dir() and (p / "ledger.jsonl").exists()):
            (out / ld.name).mkdir(parents=True, exist_ok=True)
            for st in sorted(ld.glob("state_gen_*.json")):
                if int(st.stem[-2:]) >= 1:
                    shutil.move(str(st), str(out / ld.name / st.name))
            lines = (ld / "ledger.jsonl").read_text().splitlines()
            keep, moved = [], []
            for ln in lines:
                (keep if int(json.loads(ln)["tags"]["generation"]) == 0 else moved).append(ln)
            if moved:
                assert lines[:len(keep)] == keep, f"{ld}: generation-0 lines are not a prefix"
                with open(out / ld.name / "ledger_generations_ge1.jsonl", "a") as f:
                    f.write("\n".join(moved) + "\n")
                (ld / "ledger.jsonl").write_text("\n".join(keep) + "\n")
            log.append(f"{kd.name}/{ld.name}: kept {len(keep)} ledger lines, moved {len(moved)}")
    print("\n".join(log))


if __name__ == "__main__":
    main()
