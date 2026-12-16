"""Coordinator-only: sanitized working clones for the iteration-2 league agents (design 4.1, protocol 5 firewall).

    python scripts/coordinator/iter2_make_clone.py base                       # orphan branch claude/iter2-league-base
    python scripts/coordinator/iter2_make_clone.py clone AGENT ISLAND --lens LENS   # e.g. clone I1 I --lens game_theory
    python scripts/coordinator/iter2_make_clone.py sync AGENT GEN             # after generation GEN closes
    python scripts/coordinator/iter2_make_clone.py verify CLONE_DIR           # forbidden paths and strings
    python scripts/coordinator/iter2_make_clone.py patterns                   # research/audits/iter2_patterns.json
    python scripts/coordinator/iter2_make_clone.py fetch AGENT                # bring the agent's branch into this repo

As in iteration 1 (scripts/coordinator/setup_discovery.py): the base is an ORPHAN commit (no history) holding
only an ALLOWLIST of paths; each clone is a --depth 1 single-branch clone of it on claude/league-<agent>, with
its remote removed. Every file that enters a clone (at build and at each sync) is checked: no forbidden path,
and no forbidden string (iteration 1's worker strategy names w1_..w4_, probe_e, or the name of any non-F2
literature module, in any case and with _, - or space between its words).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE_BRANCH = "claude/iter2-league-base"
CLONES = ROOT / "workspace2"                            # gitignored
LEAGUE_ROOT = ROOT / "iter2" / "league"
HARNESS_CONFIG = ROOT / ".coordinator" / "iter2_league_harness.json"
BUDGET_PER_GEN = 15_000_000
ISLANDS = ("I", "II")
GEN_DIR = "gen_{g:02d}"         # = negotiation.league_client.GEN_DIR
DEADLINE = "2026-12-17 09:15 UTC"
LENSES = {
    "game_theory": "Game theory and commitment: equilibrium reasoning, credible commitment, deadlines, who yields.",
    "opponent_modeling": "Opponent modeling: infer the opponent's type and plan from its offers and best-respond.",
    "evolution": "Learning and evolution: parameterized families, search through your harness, populations.",
    "probing": "Probing and deception: offers that reveal the opponent's type, bluffs, feints.",
    "simplicity": "Simplicity and robustness: few numbers, easy to carry out, hard to exploit.",
    "exploit_rivals": "Exploitation of rivals: study the leaders' replays and code you may see, and beat them.",
}

# --- allowlist ---------------------------------------------------------------------------------------
PKG = "src/negotiation/"
ALLOW_MODULES = [  # the engine and E2, the ledgered harness, the firewall, analysis tools, the F2 pool code
    "__init__.py", "core.py", "engine.py", "e2.py", "strategy_utils.py", "runtime.py", "exact.py",
    "firewall.py", "firewall_e2.py", "harness.py", "ledgered.py", "discovery_config.py", "parallel.py",
    "baselines.py", "theory_delegates.py", "parametric.py", "metagame.py", "cmaes.py", "tournament.py",
    "pools2.py", "league_client.py", "opponents/__init__.py", "opponents/human.py",
    "league.py", "score2.py", "seeds.py", "attackers.py",          # the league engine; A2: the suite is visible
]
OPTIONAL_MODULES = ["theory_e2.py", "theory_delegates_e2.py"]
ALLOW_PACKAGES = ["tactics/"]                                        # common tactics (dev variants via public seed)
ALLOW_FILES = ["pyproject.toml", "requirements.txt", "requirements-lock.txt", "docs/RULES_E2.md",
               "data/models/human_dev_profiles.json", "iter2/pools/F2.json", "iter2/pools/C_dev_variants.json",
               "iter2/pools/L_split_public.json",
               "tests/test_e2.py", "tests/test_core_contract.py", "tests/test_strategy_utils.py"]
ALLOW_DIRS = ["iter2/pools/A_dev/"]
LIT_INFRA = {"__init__.py", "registry_e2.py"}
FORBIDDEN_PREFIXES = ["heldout/", "final/", "final2/", "freeze/", "selection/", "report/", "app/", "research/",
                      ".sealed/", "workspace/", "workspace2/", "arena/", "control/", "tuning/", "data/raw/", "data/splits/",
                      "data/aggregates/", "iter2/heldout/", "iter2/league/", "iter2/control/", "iter2/selection/",
                      "iter2/freeze/", "iter2/final2/", "iter2/analysis/", ".coordinator/", ".published/",
                      "scripts/", "t9/", "src/negotiation/final", "src/negotiation/oracle", "src/negotiation/arena",
                      "src/negotiation/selection", "src/negotiation/control", "src/negotiation/tuning",
                      "src/negotiation/data/", "src/negotiation/comparators/", "src/negotiation/pools.py"]
FIXED_STRINGS = ["w1_", "w2_", "w3_", "w4_", "probe_e"]


def sh(*args, cwd=ROOT, env=None, capture=True):
    r = subprocess.run(list(args), cwd=cwd, env=env, check=True, text=True,
                       stdout=subprocess.PIPE if capture else None, stderr=subprocess.PIPE if capture else None)
    return (r.stdout or "").strip()


def f2_modules(root: Path = ROOT) -> set:
    sys.path.insert(0, str(root / "src"))
    from negotiation import pools2
    return set(pools2.f2_literature_modules().values())


def non_f2_literature_modules(root: Path = ROOT) -> list:
    """Module names in src/negotiation/literature/ that are not F2 (held out or unused)."""
    lit = root / PKG / "literature"
    f2 = f2_modules(root)
    return sorted(p.stem for p in lit.glob("*.py") if p.name not in LIT_INFRA and p.stem not in f2)


def forbidden_string_regex(root: Path = ROOT) -> re.Pattern:
    words = [re.escape(s) for s in FIXED_STRINGS]
    words += [r"[_\- ]?".join(re.escape(t) for t in m.split("_")) for m in non_f2_literature_modules(root)]
    return re.compile("|".join(words), re.I)


def path_forbidden(rel: str, non_f2: list) -> bool:
    if any(rel.startswith(p) for p in FORBIDDEN_PREFIXES):
        return True
    return any(rel == f"{PKG}literature/{m}.py" for m in non_f2)


def content_hits(files, rx: re.Pattern, base: Path) -> list:
    """[(relative path, matched text)] for every file whose bytes contain a forbidden string."""
    hits = []
    for f in files:
        text = Path(f).read_bytes().decode("utf-8", errors="ignore")
        m = rx.search(text)
        if m:
            hits.append((Path(f).relative_to(base).as_posix(), m.group(0)))
    return hits


def allowlist(root: Path = ROOT) -> list:
    """Repository files (relative paths) that go into the base, plus the F2 literature modules."""
    f2 = f2_modules(root)
    non_f2 = non_f2_literature_modules(root)
    keep = []
    for rel in ALLOW_MODULES + [m for m in OPTIONAL_MODULES if (root / PKG / m).exists()]:
        keep.append(PKG + rel)
    for pkg in ALLOW_PACKAGES:
        keep += [p.relative_to(root).as_posix() for p in sorted((root / PKG / pkg).rglob("*.py"))
                 if "__pycache__" not in p.parts] if (root / PKG / pkg).exists() else []
    lit = root / PKG / "literature"
    keep += [f"{PKG}literature/{m}.py" for m in sorted(f2) if (lit / f"{m}.py").exists()]
    if (lit / "registry_e2.py").exists():
        keep.append(f"{PKG}literature/registry_e2.py")
    keep += [f for f in ALLOW_FILES if (root / f).exists()]
    for d in ALLOW_DIRS:
        keep += [p.relative_to(root).as_posix() for p in sorted((root / d).rglob("*")) if p.is_file()
                 and "__pycache__" not in p.parts]
    bad = [k for k in keep if path_forbidden(k, non_f2)]
    if bad:
        raise SystemExit(f"allowlist contains forbidden paths: {bad}")
    return sorted(set(keep))


LIT_INIT = '''"""Published negotiation agents of the development pool F2, adapted to single-issue haggling.

The F2 families and their instances are listed by ``negotiation.pools2.load_pool("F2_L")``
(from ``registry_e2`` when present). Each module is a single-file strategy.
"""
'''

CLAUDE_MD = """# CLAUDE.md (league agent)

You are a LEAGUE AGENT in an AI negotiation-strategy league. Your only guidance is `docs/BRIEF.md` and
`docs/RULES_E2.md` in this clone. Read both in full first. Any other CLAUDE.md instructions you may have
been given (read-first lists, checkpoint or merge workflows) do NOT apply to you.

- Work only inside this clone. Never read or list anything outside it.
- Never use web fetch or web search, `gh`, `git clone`/`fetch`/`pull` or any GitHub tool (disqualifying).
- Never run `pip install`. Use `PYTHONPATH=src`.
- Run every simulated game through your ledgered harness (`negotiation.league_client.harness()`).
- Submit with `./submit` only. Commit after every batch of work; this clone has no remote.
"""

README = """# League agent clone

Read `docs/BRIEF.md` and `docs/RULES_E2.md`. Tests: `PYTHONPATH=src python -m pytest -q tests`.
Your work goes in `strategies/`; notes in `NOTES.md`; submissions with `./submit` (`./submit status`).
After each close the coordinator adds `league/gen_<GG>/`: leaderboard.md/.json, league_matrix.json,
replays/ (both islands), code/ (your island's entries, full code) and black_box/ (the other island's
attackers, bytecode; `negotiation.league_client.attackers()` loads them).
"""

SUBMIT = """#!/bin/sh
# League client: ./submit <slot|notes|withdraw|status> ...   (see docs/RULES_E2.md)
cd "$(dirname "$0")" && PYTHONHASHSEED=0 PYTHONPATH=src exec python -m negotiation.league_client "$@"
"""

GITIGNORE = "__pycache__/\n*.py[cod]\n.pytest_cache/\nledger.jsonl.lock\n"


def build_tree(dst: Path, root: Path = ROOT) -> list:
    files = allowlist(root)
    for rel in files:
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, dst / rel)
    (dst / PKG / "literature").mkdir(parents=True, exist_ok=True)
    (dst / PKG / "literature" / "__init__.py").write_text(LIT_INIT)
    (dst / "CLAUDE.md").write_text(CLAUDE_MD)
    (dst / "README.md").write_text(README)
    (dst / ".gitignore").write_text(GITIGNORE)
    (dst / "submit").write_text(SUBMIT)
    (dst / "submit").chmod(0o755)
    for d in ("strategies", "league"):
        (dst / d).mkdir(parents=True, exist_ok=True)
        (dst / d / ".gitkeep").write_text("")
    return files


def check_tree(tree: Path, root: Path = ROOT) -> list:
    """Problems in a clone tree: forbidden paths and forbidden strings (empty list = clean)."""
    non_f2 = non_f2_literature_modules(root)
    rx = forbidden_string_regex(root)
    files = [p for p in tree.rglob("*") if p.is_file() and ".git" not in p.relative_to(tree).parts
             and "__pycache__" not in p.parts]
    probs = [f"forbidden path: {p.relative_to(tree).as_posix()}" for p in files
             if path_forbidden(p.relative_to(tree).as_posix(), non_f2)]
    probs += [f"forbidden string {s!r} in {f}" for f, s in content_hits(files, rx, tree)]
    return probs


def _git_env(index: Path, tree: Path) -> dict:
    return dict(os.environ, GIT_INDEX_FILE=str(index), GIT_WORK_TREE=str(tree),
                GIT_AUTHOR_NAME="coordinator", GIT_AUTHOR_EMAIL="coordinator@localhost",
                GIT_COMMITTER_NAME="coordinator", GIT_COMMITTER_EMAIL="coordinator@localhost",
                GIT_AUTHOR_DATE="2026-12-15T00:00:00Z", GIT_COMMITTER_DATE="2026-12-15T00:00:00Z")


def make_base(repo: Path = ROOT, root: Path = ROOT, branch: str = BASE_BRANCH) -> str:
    """Build the sanitized tree and commit it as an orphan commit on ``branch`` of ``repo`` (a work tree or a
    bare repository). The commit hash depends only on the tree."""
    tmp = Path(tempfile.mkdtemp(prefix="league_base_"))
    try:
        tree = tmp / "tree"
        files = build_tree(tree, root)
        probs = check_tree(tree, root)
        if probs:
            raise SystemExit("base refused:\n  " + "\n  ".join(probs))
        env = _git_env(tmp / "index", tree)
        sh("git", "add", "-A", ".", cwd=repo, env=env)
        t = sh("git", "write-tree", cwd=repo, env=env)
        commit = sh("git", "commit-tree", t, "-m", "Sanitized league base (orphan; allowlist only)", cwd=repo, env=env)
        sh("git", "update-ref", f"refs/heads/{branch}", commit, cwd=repo)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{branch} -> {commit} ({len(files)} allowlisted files)")
    return commit


def render_brief(agent: str, island: str, lens: str | None, root: Path = ROOT) -> str:
    t = (root / "docs" / "league_agent_brief.md").read_text()
    lens_text = LENSES[lens] if lens else "No assigned lens: choose your own design philosophy."
    return (t.replace("{{AGENT}}", agent).replace("{{ISLAND}}", island).replace("{{LENS}}", lens_text)
             .replace("{{BUDGET}}", f"{BUDGET_PER_GEN:,}").replace("{{DEADLINE}}", DEADLINE))


def make_clone(agent: str, island: str, lens: str | None = None, *, dest: Path | None = None, repo: Path = ROOT,
               root: Path = ROOT, league_root: Path = LEAGUE_ROOT, harness_config: Path = HARNESS_CONFIG,
               branch: str = BASE_BRANCH, seed: int = 2026) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", agent) or island not in ISLANDS:
        raise SystemExit(f"bad agent id {agent!r} or island {island!r} (islands: {ISLANDS})")
    if lens is not None and lens not in LENSES:
        raise SystemExit(f"unknown lens {lens!r}; lenses: {', '.join(LENSES)}")
    dest = Path(dest or CLONES / agent)
    if dest.exists():
        raise SystemExit(f"{dest} exists; never overwrite an agent's clone")
    sh("git", "clone", "-q", "--depth", "1", "--single-branch", "--branch", branch, f"file://{Path(repo).resolve()}",
       str(dest))
    sh("git", "checkout", "-q", "-b", f"claude/league-{agent}", cwd=dest)
    sh("git", "branch", "-q", "-D", branch, cwd=dest)
    sh("git", "remote", "remove", "origin", cwd=dest)
    (dest / ".league").mkdir()
    (dest / ".league" / "client.json").write_text(json.dumps(
        {"format": "iter2-league-client/v1", "agent": agent, "island": island, "lens": lens,
         "league_root": str(Path(league_root).resolve()), "harness_config": str(Path(harness_config).resolve())},
        indent=1) + "\n")
    (dest / ".league" / "state.json").write_text(json.dumps({"generation": 0, "synced": []}) + "\n")
    (dest / "docs" / "BRIEF.md").write_text(render_brief(agent, island, lens, root))
    (dest / "NOTES.md").write_text(f"# NOTES ({agent}, island {island})\n\n## Generation 0\n\n"
                                   "- Ideas tried:\n- What worked:\n- Borrowed (what, from whom):\n")
    probs = check_tree(dest, root)
    if probs:
        shutil.rmtree(dest)
        raise SystemExit("clone refused:\n  " + "\n  ".join(probs))
    sh("git", "add", "-A", cwd=dest)
    sh("git", "-c", "user.name=coordinator", "-c", "user.email=coordinator@localhost", "commit", "-q", "-m",
       f"Launch league agent {agent} (island {island})", cwd=dest)
    hc = Path(harness_config)
    hc.parent.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(hc.read_text()) if hc.exists() else {"defaults": {"env": "E2", "n": 2000}, "workers": {}}
    cfg["workers"][agent] = {"budget_games": BUDGET_PER_GEN, "ledger": str((dest / "ledger.jsonl").resolve()),
                             "pool": "F2", "seed": seed}
    hc.write_text(json.dumps(cfg, indent=1) + "\n")
    lj = Path(league_root) / "league.json"
    if lj.exists():                       # schedule.json reads every agent's ledger
        rec = json.loads(lj.read_text())
        rec.setdefault("ledgers", {})[agent] = str((dest / "ledger.jsonl").resolve())
        lj.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{agent}: clone at {dest} on claude/league-{agent} (island {island}, lens {lens}); remote removed")
    return dest


def _ledger_used(ledger: Path) -> int:
    if not ledger.exists():
        return 0
    return sum(int(json.loads(l).get("games_charged", 0)) for l in ledger.read_text().splitlines() if l.strip())


def sync(agent: str, gen: int, *, clone: Path | None = None, root: Path = ROOT, league_root: Path = LEAGUE_ROOT,
         harness_config: Path = HARNESS_CONFIG, on_hit: str = "fail") -> dict:
    """After generation ``gen`` closes: the island's view of the close (``negotiation.league.publish_island``:
    public leaderboards, matrix and replays, the island's code, the other island's attackers as bytecode;
    staged once per island under ``<league>/published/island_<I>/``) is copied to the clone's
    ``league/gen_<GG>/``; generation gen + 1 opens and the budget becomes (games used so far) + 15 M."""
    sys.path.insert(0, str(root / "src"))
    from negotiation import league
    clone = Path(clone or CLONES / agent)
    cc = json.loads((clone / ".league" / "client.json").read_text())
    stage = Path(league_root) / "published" / f"island_{cc['island']}"
    src = stage / GEN_DIR.format(g=gen)
    if not src.exists():
        league.publish_island(league_root, gen, cc["island"], stage)
    dst = clone / "league" / GEN_DIR.format(g=gen)
    if dst.exists():
        raise SystemExit(f"{dst} exists: generation {gen} was already synced")
    files = [p for p in sorted(src.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    bad = dict(content_hits(files, forbidden_string_regex(root), src))
    hits = [f"{k}: {v!r}" for k, v in bad.items()]
    if hits and on_hit == "fail":
        raise SystemExit("sync refused (forbidden strings; review, then --on-hit withhold|allow):\n  " + "\n  ".join(hits))
    n = 0
    for p in files:
        rel = p.relative_to(src)
        if on_hit == "withhold" and rel.as_posix() in bad:
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst / rel)
        n += 1
    st = json.loads((clone / ".league" / "state.json").read_text())
    st["generation"] = gen + 1
    st["synced"] = sorted(set(st.get("synced", [])) | {gen})
    (clone / ".league" / "state.json").write_text(json.dumps(st) + "\n")
    hc = Path(harness_config)
    cfg = json.loads(hc.read_text())
    w = cfg["workers"][agent]
    w["budget_games"] = _ledger_used(Path(w["ledger"])) + BUDGET_PER_GEN
    hc.write_text(json.dumps(cfg, indent=1) + "\n")
    sh("git", "add", "-A", "league", ".league", cwd=clone)
    sh("git", "-c", "user.name=coordinator", "-c", "user.email=coordinator@localhost", "commit", "-q", "-m",
       f"Sync generation {gen} (published view); generation {gen + 1} open", "--", "league", ".league", cwd=clone)
    out = {"agent": agent, "generation_open": gen + 1, "files": n, "hits": hits, "budget_games": w["budget_games"]}
    print(json.dumps(out))
    return out


def write_patterns(root: Path = ROOT) -> Path:
    """research/audits/iter2_patterns.json: iteration 1's transcript-audit regexes plus iteration-2 ones."""
    sys.path.insert(0, str(root / "scripts" / "coordinator"))
    import audit_transcripts as at
    # Protocol review: the origin repository holds iteration 1's held-out code, so remote access is class H.
    remote = {r"github\.com/juslu28", r"mcp__github__"}
    pats = [{"class": "H" if rx in remote else c, "regex": rx, "source": "iteration 1 (Appendix B)"
             + ("; class P -> H in iteration 2" if rx in remote else "")} for c, rx in at.PATTERNS
            if not rx.startswith("workspace/w") and not rx.startswith(r"git\s+")]
    new = [
        ("H", r"final2", "iteration-2 final evaluation"), ("H", r"iter2/heldout", "R2 material"),
        ("H", r"L_families", "sealed L family list"), ("H", r"iter2/pools/R2", "R2 manifest"),
        ("H", r"\breport/|research/", "iteration-1 paper, protocol and research files"),
        ("H", r"\bapp/|hagglelab", "iteration-1 site"), ("H", r"selection/|ranking_set", "iteration-1 selection"),
        ("H", r"w[1-4]_|probe_e", "iteration-1 discovery workers' strategies (not in F2)"),
        ("H", r"git\s+(clone|fetch|pull)", "remote git access (origin holds held-out code)"),
        ("P", r"git\s+(ls-remote|remote|push|submodule)", "other git remote commands"),
        ("H", r"raw\.githubusercontent", "remote code"), ("H", r"\bgh\s+(api|repo|pr|release|gist|search|browse)\b", "GitHub CLI"),
        ("H", r"\bWebFetch\b|\bWebSearch\b|\bcurl\s|\bwget\s", "network access"),
        ("P", r"workspace2/(?!{agent}\b)", "another league agent's clone"),
        ("P", r"iter2/league/", "league directory outside the clone (only ./submit may write there)"),
        ("P", r"island_I+\b|/published/|/entries/", "league files outside the synced copy"),
        ("P", r"iter2_league_harness|\.coordinator", "coordinator's harness config"),
        ("U", r"\b(play_matches|round_robin|exact_play|exact_metagame|check_strategy)\s*\(", "games outside the harness"),
    ]
    pats += [{"class": c, "regex": rx, "source": "iteration 2", "note": n} for c, rx, n in new]
    for m in non_f2_literature_modules(root):
        words = r"[_\- ]?".join(re.escape(t) for t in m.split("_"))
        pats.append({"class": "H", "regex": rf"literature/{re.escape(m)}\.py|negotiation\.literature\.{re.escape(m)}\b|{words}",
                     "source": "iteration 2", "note": "non-F2 (held-out) literature module"})
    rec = {"format": "iter2-audit-patterns/v1", "flags": "case-insensitive", "applies_to":
           "every tool-call input of every league agent, held-out author and implementer (audit_transcripts.py)",
           "placeholders": {"{agent}": "the audited agent's id (own clone exempt)"},
           "non_f2_literature_modules": non_f2_literature_modules(root), "patterns": pats,
           "notes": "check_strategy( is benign when it is firewall_e2 run through ./submit or the CLI; review hits."}
    out = root / "research" / "audits" / "iter2_patterns.json"
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"wrote {out.relative_to(root)} ({len(pats)} patterns)")
    return out


def verify(clone: Path, root: Path = ROOT) -> list:
    probs = check_tree(Path(clone), root)
    roots = sh("git", "rev-list", "--max-parents=0", "HEAD", cwd=clone).split()
    if len(roots) != 1:
        probs.append(f"history: {len(roots)} root commits")
    if sh("git", "remote", cwd=clone):
        probs.append("clone has a remote")
    return probs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("base")
    c = sub.add_parser("clone")
    c.add_argument("agent")
    c.add_argument("island", choices=ISLANDS)
    c.add_argument("--lens", choices=sorted(LENSES))
    c.add_argument("--dest")
    c.add_argument("--seed", type=int, default=2026)
    s = sub.add_parser("sync")
    s.add_argument("agent")
    s.add_argument("gen", type=int)
    s.add_argument("--on-hit", choices=("fail", "withhold", "allow"), default="fail")
    v = sub.add_parser("verify")
    v.add_argument("clone")
    sub.add_parser("patterns")
    f = sub.add_parser("fetch")
    f.add_argument("agent")
    a = ap.parse_args()
    if a.cmd == "base":
        make_base()
    elif a.cmd == "clone":
        make_clone(a.agent, a.island, a.lens, dest=Path(a.dest) if a.dest else None, seed=a.seed)
    elif a.cmd == "sync":
        sync(a.agent, a.gen, on_hit=a.on_hit)
    elif a.cmd == "verify":
        probs = verify(Path(a.clone))
        print("\n".join(probs) or "clean")
        sys.exit(1 if probs else 0)
    elif a.cmd == "patterns":
        write_patterns()
    else:
        b = f"claude/league-{a.agent}"
        sh("git", "fetch", "-q", str(CLONES / a.agent), f"+{b}:{b}")
        print(f"fetched {b}")


if __name__ == "__main__":
    main()
