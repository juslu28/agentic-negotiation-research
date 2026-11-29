"""Coordinator-only: build the sanitized discovery base and the worker clones.

Protocol sections 5.1 and 6.4 (round-2 methods C1). Not part of the worker-visible
base. Usage (from the repository root, on the integration branch):

    python scripts/coordinator/setup_discovery.py base            # (re)create orphan branch claude/discovery-base
    python scripts/coordinator/setup_discovery.py clones w1 w2 w3 w4
    python scripts/coordinator/setup_discovery.py fetch w1 w2 w3 w4   # bring worker branches into this repo

The base is an ORPHAN branch (no history) containing only an allowlist of paths.
Each worker clone is a --depth 1 single-branch clone of that base, checked out on
claude/discovery-<wid>, with its remote removed (workers cannot fetch anything).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE_BRANCH = "claude/discovery-base"
WORKERS_DIR = ROOT / ".claude" / "workers"
COORD = ROOT / ".coordinator"
BUDGET_GAMES = 100_000_000

# Allowlist (relative paths or directory prefixes). Everything else is excluded.
ALLOW_DIRS = ["src/negotiation", "tests"]
ALLOW_FILES = [
    "pyproject.toml", "requirements.txt", "requirements-lock.txt", ".gitignore",
    "docs/RULES.md", "docs/infrastructure.md",
    "research/worker_brief.md", "research/theory.md", "research/theory_tables.md",
    "data/models/human_dev_profiles.json",
]
EXCLUDE_PREFIXES = ["src/negotiation/data/", "src/negotiation/oracle", "src/negotiation/arena",
                    "src/negotiation/control", "src/negotiation/selection", "src/negotiation/tuning",
                    "src/negotiation/comparators"]
# Tests that touch excluded modules or data are dropped from the base.
EXCLUDE_TEST_MARKERS = ["negotiation.data", "craigslist", "download_craigslist", "fit_human",
                        "oracle", "arena", "control", "selection", "tuning", "comparators",
                        "data/splits", "data/raw", "scripts/", "scoping_ref"]

WORKER_CLAUDE_MD = """# CLAUDE.md (discovery worker)

You are a DISCOVERY WORKER in the agentic-negotiation-research study. Your
only guidance is `research/worker_brief.md` in this clone. Read it in full
first. Any other CLAUDE.md instructions you may have been given, including a
read-first list of research/brief.md, plan.md, progress.md or decisions.md and
the checkpoint or merge workflow, do NOT apply to you.

- Work only inside this clone.
- Never run `pip install`. Use `PYTHONPATH=src`.
- Run every simulated game through your DevHarness. Never call the engine
  directly.
- Commit after every batch of work. This clone has no remote; the
  coordinator collects your commits.
- Never access anything listed in section 7 of the brief.
"""

WORKER_README = """# Discovery worker clone

Read `research/worker_brief.md` first. Tests: `PYTHONPATH=src python -m pytest -q -m "not slow"`.
"""


def sh(*args, cwd=ROOT, check=True, capture=False):
    r = subprocess.run(list(args), cwd=cwd, check=check, text=True,
                       stdout=subprocess.PIPE if capture else None,
                       stderr=subprocess.PIPE if capture else None)
    return r.stdout if capture else None


def allowed(rel: str) -> bool:
    if any(rel.startswith(p) for p in EXCLUDE_PREFIXES):
        return False
    if rel in ALLOW_FILES:
        return True
    if any(rel.startswith(d + "/") for d in ALLOW_DIRS):
        if "__pycache__" in rel:
            return False
        if rel.startswith("tests/") and rel.endswith(".py") and not rel.startswith("tests/fixtures/"):
            text = (ROOT / rel).read_text(errors="ignore")
            if any(m in text for m in EXCLUDE_TEST_MARKERS):
                return False
        return True
    return False


def make_base() -> str:
    tracked = sh("git", "ls-files", capture=True).splitlines()
    keep = sorted(p for p in tracked if allowed(p))
    tmp = Path(tempfile.mkdtemp(prefix="disc_base_", dir=str(ROOT / ".coordinator")))
    try:
        for rel in keep:
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)
        (tmp / "CLAUDE.md").write_text(WORKER_CLAUDE_MD)
        (tmp / "README.md").write_text(WORKER_README)
        for d in ["submissions"]:
            (tmp / d).mkdir(exist_ok=True)
            (tmp / d / ".gitkeep").write_text("")
        # Build an orphan commit from tmp using a temporary index.
        env = dict(os.environ, GIT_INDEX_FILE=str(tmp.parent / "disc_base.index"),
                   GIT_WORK_TREE=str(tmp))
        if Path(env["GIT_INDEX_FILE"]).exists():
            Path(env["GIT_INDEX_FILE"]).unlink()
        subprocess.run(["git", "add", "-A", "."], cwd=tmp, env=env, check=True)
        tree = subprocess.run(["git", "write-tree"], cwd=tmp, env=env, check=True,
                              text=True, stdout=subprocess.PIPE).stdout.strip()
        msg = "Sanitized discovery base (orphan; allowlist only; protocol 5.1)"
        commit = subprocess.run(["git", "commit-tree", tree, "-m", msg], cwd=ROOT, check=True,
                                text=True, stdout=subprocess.PIPE).stdout.strip()
        sh("git", "branch", "-f", BASE_BRANCH, commit)
        Path(env["GIT_INDEX_FILE"]).unlink(missing_ok=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{BASE_BRANCH} -> {commit} ({len(keep)} files + CLAUDE.md, README.md)")
    return commit


def make_clones(wids):
    WORKERS_DIR.mkdir(parents=True, exist_ok=True)
    COORD.mkdir(parents=True, exist_ok=True)
    cfg_path = COORD / "harness_config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    cfg = cfg if "workers" in cfg else {"defaults": {"env": "E0", "n": 2000, "seed": 2026}, "workers": {}}
    for wid in wids:
        dst = WORKERS_DIR / wid
        if dst.exists():
            print(f"{wid}: clone exists, skipping (never overwrite a worker clone)")
            continue
        sh("git", "clone", "-q", "--depth", "1", "--single-branch", "--branch", BASE_BRANCH,
           f"file://{ROOT}", str(dst))
        sh("git", "checkout", "-q", "-b", f"claude/discovery-{wid}", cwd=dst)
        sh("git", "branch", "-q", "-D", BASE_BRANCH, cwd=dst)
        sh("git", "remote", "remove", "origin", cwd=dst)
        (dst / "STATUS.md").write_text(f"# STATUS ({wid})\n\nState: launched, generation 0 open.\nRemaining budget: {BUDGET_GAMES:,} games.\nNext step: read research/worker_brief.md; brainstorm at least 15 ideas in records.md.\n")
        (dst / "records.md").write_text(f"# Records ({wid})\n\n## Ideas (at least 15, before any code)\n\n")
        sh("git", "add", "STATUS.md", "records.md", cwd=dst)
        sh("git", "-c", "user.name=coordinator", "-c", "user.email=coordinator@localhost",
           "commit", "-q", "-m", f"Launch {wid}", cwd=dst)
        cfg["workers"][wid] = {"budget_games": BUDGET_GAMES, "ledger": str(dst / "ledger.jsonl"), "pool": "F"}
        print(f"{wid}: clone at {dst} on claude/discovery-{wid}; remote removed")
    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n")
    print(f"harness config: {cfg_path}")


def fetch(wids):
    for wid in wids:
        src = WORKERS_DIR / wid
        b = f"claude/discovery-{wid}"
        sh("git", "fetch", "-q", str(src), f"+{b}:{b}")
        print(f"fetched {b}: {sh('git', 'rev-parse', '--short', b, capture=True).strip()}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "base":
        make_base()
    elif cmd == "clones":
        make_clones(sys.argv[2:] or ["w1", "w2", "w3", "w4"])
    elif cmd == "fetch":
        fetch(sys.argv[2:] or ["w1", "w2", "w3", "w4"])
    else:
        print(__doc__)
        sys.exit(2)
