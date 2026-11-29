"""Coordinator-only: close generation g of the AI arm and publish its results.

Protocol sections 6.2-6.6. Usage (repository root, integration branch):

    NEGOTIATION_SEEDS=.sealed/seeds.json python scripts/coordinator/run_generation.py --gen G

Steps: fetch worker branches; read submissions/gen_GG.json from each (missing means
the previous active set carries over); materialize the files into the arena cache;
eligibility (firewall, production settings); add active challengers; run the arena
(refuses to overwrite a generation); run O_dev on the leader (challenger for
generation G+1); publish public results plus bytecode-only peers to .published/;
check that no clone modified src/; hash ledgers; commit the public results.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import py_compile
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation import arena, firewall  # noqa: E402
from negotiation import discovery_config as dc  # noqa: E402
from negotiation import oracle_hook, seeds as seedmod  # noqa: E402

WORKERS = ["w1", "w2", "w3", "w4"]
COORD = ROOT / ".coordinator"
PUB = ROOT / ".published" / "arena" / "ai"
OUT = ROOT / "arena"                      # committed public results (traces.json is gitignored)
PRIVATE = COORD / "arena_private"
CACHE = COORD / "arena_cache"
REG = COORD / "registry"
LOG = ROOT / "research" / "discovery_messages.md"
FW = dict(n=2_000, speed_limit=0.5, speed_n=10_000)   # production eligibility settings (protocol 3)


def git(*a, cwd=ROOT, check=True):
    return subprocess.run(["git", *a], cwd=cwd, check=check, text=True, capture_output=True).stdout


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fetch(w):
    git("fetch", "-q", str(ROOT / ".claude" / "workers" / w), f"+claude/discovery-{w}:claude/discovery-{w}")


def submission(w, g):
    out = subprocess.run(["git", "show", f"claude/discovery-{w}:submissions/gen_{g:02d}.json"], cwd=ROOT,
                         text=True, capture_output=True)
    if out.returncode != 0:
        return None
    try:
        items = json.loads(out.stdout)
        return items if isinstance(items, list) else items.get("strategies", [])
    except json.JSONDecodeError:
        return "invalid-json"


def materialize(w, g, items):
    out = CACHE / f"gen_{g:02d}" / w
    out.mkdir(parents=True, exist_ok=True)
    entries, rejected = [], []
    for it in items[: dc.MAX_ACTIVE]:
        rel, cls = it.get("file"), it.get("class")
        name = it.get("name") or Path(rel or "x").stem
        src = subprocess.run(["git", "show", f"claude/discovery-{w}:{rel}"], cwd=ROOT, text=True,
                             capture_output=True)
        if src.returncode != 0:
            rejected.append({"author": w, "name": name, "reason": f"file not found on branch: {rel}"})
            continue
        dst = out / Path(rel).name
        dst.write_text(src.stdout)
        rep = firewall.check_strategy(str(dst), class_name=cls, **FW)
        if not rep.passed:
            fails = [c.name for c in rep.checks if (not c.passed) or c.skipped]
            rejected.append({"author": w, "name": name, "reason": "eligibility failed: " + ", ".join(fails)})
            continue
        entries.append({"author": w, "name": f"{w}:{name}", "kind": "file", "path": str(dst),
                        "class": cls, "candidate": True})
    return entries, rejected


def publish_peers(g, entries):
    """Compile active strategies to bytecode (docstrings stripped) with opaque names."""
    pdir = PUB / f"gen_{g:02d}" / "peers"
    pdir.mkdir(parents=True, exist_ok=True)
    reg = []
    for e in entries:
        opaque = secrets.token_hex(8)
        if e["kind"] == "file":
            src = Path(e["path"])
            cls = e["class"]
        else:  # parametric challenger: wrap in a tiny module, then compile
            tmp = COORD / "peer_src"
            tmp.mkdir(parents=True, exist_ok=True)
            src = tmp / f"{opaque}.py"
            params = e.get("params") or {}
            src.write_text(
                "from negotiation.parametric import ParametricDelegate, decode\n"
                "import numpy as _np\n"
                f"_THETA = {json.dumps(e.get('theta'))}\n"
                "class Challenger(ParametricDelegate):\n"
                "    def __init__(self):\n"
                "        super().__init__(decode(_np.asarray(_THETA, float)))\n")
            cls = "Challenger"
        dst = pdir / f"{opaque}.pyc"
        py_compile.compile(str(src), cfile=str(dst), doraise=True, optimize=2)
        reg.append({"name": e["name"], "author": e["author"], "file": f"peers/{opaque}.pyc", "class": cls,
                    "challenger": bool(e.get("challenger", False))})
    (PUB / f"gen_{g:02d}" / "peers.json").write_text(json.dumps(reg, indent=1))
    return reg


def src_diff_clean(w) -> bool:
    clone = ROOT / ".claude" / "workers" / w
    first = git("rev-list", "--max-parents=0", "HEAD", cwd=clone).split()[-1]
    return git("diff", "--name-only", first, "HEAD", "--", "src", cwd=clone).strip() == ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True)
    ap.add_argument("--reason", default="all four workers submitted")
    ap.add_argument("--no-odev", action="store_true")
    a = ap.parse_args()
    g = a.gen
    seeds = seedmod.load_seeds()
    REG.mkdir(parents=True, exist_ok=True)

    # 1-3: submissions -> entries (carry over the previous active set if missing)
    prev_reg = json.loads((REG / f"gen_{g - 1:02d}.json").read_text()) if g > 0 and (REG / f"gen_{g - 1:02d}.json").exists() else {}
    entries, rejected, status = [], [], {}
    for w in WORKERS:
        fetch(w)
        items = submission(w, g)
        if items is None or items == "invalid-json":
            carried = [e for e in prev_reg.get("entries", []) if e["author"] == w]
            entries += carried
            status[w] = "carried over" if items is None else "invalid submission JSON; carried over"
            continue
        ents, rej = materialize(w, g, items)
        entries += ents
        rejected += rej
        status[w] = f"submitted {len(ents)} eligible, {len(rej)} rejected"
    # 4: active challengers (O_dev from the previous generation, AI challengers placed in the registry)
    chal = json.loads((REG / f"challengers_gen_{g:02d}.json").read_text()) if (REG / f"challengers_gen_{g:02d}.json").exists() else []
    entries += chal
    (REG / f"gen_{g:02d}.json").write_text(json.dumps({"entries": entries, "rejected": rejected, "status": status}, indent=1))

    # 5: arena (writes OUT/ai/gen_GG; refuses to overwrite)
    ledgers = {w: str(ROOT / ".claude" / "workers" / w / "ledger.jsonl") for w in WORKERS}
    budgets = arena._budgets_from_ledgers({w: p for w, p in ledgers.items() if Path(p).exists()}) or None
    res = arena.run_arena("ai", g, entries, out_root=str(OUT), archive_root=str(PRIVATE), seeds=seeds,
                          budgets_remaining=budgets)

    # 6: O_dev on the leader -> challenger for generation g+1
    leader = res.get("leader")
    odev = None
    if leader and not a.no_odev:
        le = next((e for e in entries if e["name"] == leader["name"]), None)
        if le is not None:
            spec = arena.entry_spec(arena.normalize_entry(le))
            odev = oracle_hook.run_dev_challenger(spec, seed=seeds.odev_ai(g), label=f"g{g:02d}")
            if odev and odev.get("theta") is not None:
                nxt = [{"author": f"odev_g{g:02d}", "name": f"odev_g{g:02d}", "kind": "parametric",
                        "theta": odev["theta"], "challenger": True}]
                (REG / f"challengers_gen_{g + 1:02d}.json").write_text(json.dumps(nxt, indent=1))

    # 7: publish public results + bytecode peers
    gdir = OUT / "ai" / f"gen_{g:02d}"
    pdir = PUB / f"gen_{g:02d}"
    pdir.mkdir(parents=True, exist_ok=True)
    for f in ("results.json", "leaderboard.md", "traces.json"):
        if (gdir / f).exists():
            shutil.copy2(gdir / f, pdir / f)
    publish_peers(g, entries)
    if odev is not None:
        (pdir / "challenger_round.json").write_text(json.dumps(
            {"leader": leader["name"], "odev_u_leader": odev.get("u_target"),
             "odev_u_challenger": odev.get("u_challenger")}, indent=1, default=str))

    # 8: integrity checks and log
    checks = {w: {"src_unmodified": src_diff_clean(w),
                  "ledger_sha256": sha256(Path(p)) if Path(p).exists() else None} for w, p in ledgers.items()}
    with LOG.open("a") as fh:
        fh.write(f"\n## Generation {g:02d} closed ({a.reason})\n\n")
        fh.write(f"- status: {json.dumps(status)}\n- rejected: {json.dumps(rejected)}\n")
        fh.write(f"- leader: {leader['name'] if leader else None}; beaten: {res.get('stopping', {}).get('beaten')}; "
                 f"stop: {res.get('stopping', {}).get('stop')}\n")
        fh.write(f"- integrity: {json.dumps(checks)}\n")
    git("add", str(gdir / "results.json"), str(gdir / "leaderboard.md"), str(LOG))
    git("commit", "-q", "-m", f"Arena generation {g:02d} (AI arm): public results\n\n"
        "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
        "Claude-Session: https://claude.ai/code/session_01UKa9ZQPVQqKbD7wnsqeGc6")
    print(json.dumps({"generation": g, "status": status, "rejected": rejected,
                      "leader": leader["name"] if leader else None,
                      "stopping": res.get("stopping"), "integrity": checks}, indent=1, default=str))


if __name__ == "__main__":
    from negotiation import runtime as _runtime
    _runtime.ensure_hashseed()
    main()
