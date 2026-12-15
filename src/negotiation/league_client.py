"""League client for an iteration-2 league agent (runs inside the agent's clone).

    ./submit main1 strategies/my_idea.py [--class Name] [--params '{"x": 1}'] [--check quick|full|static]
    ./submit explore strategies/odd_one.py          # the exploration slot (novelty rule, checked at close)
    ./submit attack1 strategies/bounty.py           # attacker slots attack1, attack2 (never candidates)
    ./submit notes NOTES.md                          # this generation's notes (required each generation)
    ./submit withdraw main2
    ./submit status

Slots per generation: main1, main2, explore, attack1, attack2. A submission copies the file (frozen at
that moment) into the league's entry directory for the open generation, outside this clone:
``<league_root>/gen_<GG>/entries/<agent>/<slot>.py`` plus ``<slot>.json`` (class, params, sha256, time).
Resubmitting a slot replaces it until the generation closes. Before writing, the client runs the E2
eligibility checks (default ``quick``; the coordinator runs ``full`` at the close).

Evaluations go through your ledgered harness only: ``from negotiation.league_client import harness;
h = harness()`` returns your DevHarness (pool F2, game E2, budget set by the coordinator each generation).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from negotiation import firewall, runtime

__all__ = ["SLOTS", "MAIN_SLOTS", "ATTACK_SLOTS", "GEN_DIR", "clone_root", "client_config", "state",
           "entries_dir", "harness", "submit", "main"]

SLOTS = ("main1", "main2", "explore", "attack1", "attack2")
MAIN_SLOTS = ("main1", "main2")
ATTACK_SLOTS = ("attack1", "attack2")
GEN_DIR = "gen_{g:02d}"          # league directory of generation g (shared with the coordinator's scripts)


def clone_root() -> Path:
    return Path(__file__).resolve().parents[2]


def client_config(root: Path | None = None) -> dict:
    p = (root or clone_root()) / ".league" / "client.json"
    if not p.exists():
        raise SystemExit(f"no league client config at {p}: this checkout is not a league clone")
    return json.loads(p.read_text())


def state(root: Path | None = None) -> dict:
    p = (root or clone_root()) / ".league" / "state.json"
    return json.loads(p.read_text()) if p.exists() else {"generation": 0}


def entries_dir(cfg: dict, g: int) -> Path:
    return Path(cfg["league_root"]) / GEN_DIR.format(g=g) / "entries" / cfg["agent"]


def harness(**kw):
    """This agent's ledgered DevHarness, as the coordinator configured it (pool F2, game E2)."""
    from negotiation.harness import DevHarness
    cfg = client_config()
    return DevHarness.for_worker(cfg["agent"], cfg["harness_config"], **kw)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _open_generation(cfg: dict) -> tuple:
    g = int(state().get("generation", 0))
    gdir = Path(cfg["league_root"]) / GEN_DIR.format(g=g)
    if (gdir / "CLOSED").exists():
        raise SystemExit(f"generation {g} is closed; wait for the next generation's sync")
    return g, entries_dir(cfg, g)


def submit(slot: str, path: str, class_name=None, params=None, check: str = "quick") -> dict:
    if slot not in SLOTS:
        raise SystemExit(f"unknown slot {slot!r}; slots: {', '.join(SLOTS)}")
    cfg = client_config()
    g, edir = _open_generation(cfg)
    src = Path(path).resolve()
    if not src.is_file():
        raise SystemExit(f"no such file: {src}")
    params = dict(params or {})
    scan = firewall.scan_file(src)
    if not scan.passed:
        raise SystemExit("rejected: the static scan fails:\n" + "\n".join(str(v) for v in scan.violations))
    spec = firewall.load_strategy(src, class_name, params)
    result = {"level": "static", "passed": True, "failed": []}
    if check != "static":
        from negotiation.firewall_e2 import check_strategy_e2, passed_required
        rep = check_strategy_e2(str(src), class_name, params, level=check)
        ok, failed = passed_required(rep, level=check)
        result = {"level": check, "passed": ok, "failed": failed}
        if not ok:
            raise SystemExit("rejected: E2 eligibility fails\n" + rep.format())
    edir.mkdir(parents=True, exist_ok=True)
    dst = edir / f"{slot}.py"
    shutil.copyfile(src, dst)
    meta = {"format": "iter2-league-entry/v1", "agent": cfg["agent"], "island": cfg["island"], "generation": g,
            "slot": slot, "kind": "attacker" if slot in ATTACK_SLOTS else ("exploration" if slot == "explore" else "main"),
            "class": spec.meta["class"], "params": params, "sha256": _sha(dst), "source_in_clone":
            src.relative_to(clone_root()).as_posix() if src.is_relative_to(clone_root()) else src.name,
            "eligibility": result, "submitted_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (edir / f"{slot}.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"generation {g}: {slot} <- {meta['source_in_clone']} ({meta['class']}, sha256 {meta['sha256'][:12]}); "
          f"eligibility {check}: pass")
    return meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="./submit", description=__doc__.split("\n\n")[0])
    ap.add_argument("what", help=f"a slot ({', '.join(SLOTS)}), or notes / withdraw / status")
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--class", dest="class_name")
    ap.add_argument("--params", default="{}")
    ap.add_argument("--check", choices=("quick", "full", "static"), default="quick")
    a = ap.parse_args(argv)
    cfg = client_config()
    if a.what == "status":
        g = int(state().get("generation", 0))
        edir = entries_dir(cfg, g)
        have = sorted(p.stem for p in edir.glob("*.json")) if edir.exists() else []
        notes = (edir / "NOTES.md").exists()
        print(f"agent {cfg['agent']} (island {cfg['island']}), generation {g} open; submitted: {have or 'nothing'}; "
              f"notes: {'yes' if notes else 'MISSING'}")
        try:
            st = harness().budget_status()
            print(f"budget: {st['used_games']:,} used of {st['budget_games']:,}; remaining {st['remaining_games']:,}")
        except Exception as e:  # noqa: BLE001
            print(f"budget: unavailable ({e})")
        return 0
    if a.what == "notes":
        g, edir = _open_generation(cfg)
        edir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(a.arg or "NOTES.md"), edir / "NOTES.md")
        print(f"generation {g}: NOTES.md submitted")
        return 0
    if a.what == "withdraw":
        g, edir = _open_generation(cfg)
        for ext in (".py", ".json"):
            (edir / f"{a.arg}{ext}").unlink(missing_ok=True)
        print(f"generation {g}: {a.arg} withdrawn")
        return 0
    if not a.arg:
        ap.error("give the strategy file")
    submit(a.what, a.arg, a.class_name, json.loads(a.params), a.check)
    return 0


if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())
