"""The guarded final evaluation (protocol section 8 step 8; analyses of sections 9 and 10).

One guarded process, run once (``scripts/final.py run``):

1. **Inputs** (formats in ``docs/final_evaluation.md``): ``freeze/manifest.json`` (Manifest 1),
   ``freeze/manifest2.json`` (Manifest 2), ``freeze/ranking_set.json`` (the ranking set with roles,
   S on F, the final-generation candidates of both arms and the transcript-audit violators) and
   ``heldout/manifest_r.json`` (every R member with stratum, cluster and variant). Production seeds
   come from ``$NEGOTIATION_SEEDS`` (or ``--seeds``); see ``negotiation.seeds`` for the keys.
2. **Manifests.** Every hash of both manifests is verified before anything runs; any mismatch aborts
   and names the file (:class:`ManifestError`).
3. **Guard.** A ``started.json`` marker is written and (in production) committed and pushed before any
   game is played. The run refuses to start if ``results.json`` or ``started.json`` exists, and it
   never overwrites ``started.json``, a stage file, ``results.json`` or ``summary.md``
   (:func:`write_new`), and ``crash_log.md`` is append-only. The per-target checkpoints of stages 5
   and 6 (Deviation 10) are rewritten or removed only as :func:`_load_checkpoint` and
   :func:`_drop_checkpoint` describe. Git operations go through an
   injectable function (``git``), so tests and dry runs never commit or push.
4. **Stages**, in the fixed order of protocol 8, each deterministic, written to its own file and
   committed + pushed as it finishes: (1) primary, (2) Family 1, (3) Family 2, (4) sensitivity,
   (5) oracle O_B, (6) X_200. ``--resume`` continues at the first incomplete stage with the same seeds
   and inputs (it refuses if they changed, unless a deviation is named) and appends to
   ``crash_log.md``; a completed stage is never recomputed (its file is loaded).
5. ``results.json`` (summary, verdict and headline) and ``summary.md`` close the run.

Evaluation (protocol 10.1): every member d plays every R member r in both roles, n = 20,000 per role
per pairing in E0 (10,000 in S1-S3). Opponent r (index in ``manifest_r.json``) has its own engine seed
``derive(final_<env>, r)``, shared by every d (common random numbers within an opponent, independent
simulation error across opponents); the strategy streams use ``strategy_seeds = (derive(seed_r, 1),
derive(seed_r, 2))`` (defence in depth, ``docs/infrastructure.md`` section 5). A member that makes an
invalid action or an IR violation stops the run (``InvalidPlay``; protocol 3); violations by R members
are recorded and reported. Per-opponent results keep the covariance over matches of the members'
role-averaged per-match payoffs, from which the simulation SE of any contrast follows (footnotes).

Dry run (``scripts/final.py dry-run``): a mock R built from F itself (protocol 8; :func:`mock_r_members`),
a mock ranking set (:func:`mock_ranking_set`), a TEST seed file, small n and tiny oracle budgets, all
under ``tmp/final_dry/``; it never commits and never writes to ``final/``.
"""
from __future__ import annotations

import argparse
import dataclasses
import functools
import hashlib
import json
import math
import os
import platform
import re
import secrets
import subprocess
import sys
import tempfile
import time
import traceback
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import analysis as an
from . import discovery_config as dc
from . import oracle
from . import runtime
from .arena import _clean, entry_spec, normalize_entry, stratum_variance_shares
from .core import BUYER, SELLER, StrategySpec
from .engine import InvalidPlay, play_matches
from .parallel import context, fork_map
from .seeds import FINAL_KEYS, Seeds, derive, load_seeds

__all__ = [
    "FORMAT_RANKING_SET", "FORMAT_MANIFEST_R", "FORMAT_MANIFEST1", "FORMAT_MANIFEST2", "FORMAT_STARTED",
    "PROD_PATHS", "STAGES", "STAGE_FILES", "Budget", "PRODUCTION", "dry_run_budget", "ManifestError",
    "FinalRefused", "RankingSet", "Inputs", "load_inputs", "sha256_file", "seeds_digest", "build_manifest1",
    "build_manifest2", "verify_manifest1", "verify_manifest2", "write_new", "production_git", "evaluate",
    "run_final", "f_member_spec", "mock_r_members", "mock_ranking_set", "write_mock_inputs",
    "add_final_test_keys", "human_profile_spec", "main",
]

FORMAT_RANKING_SET = "final-ranking-set/v1"
FORMAT_MANIFEST_R = "heldout-manifest-r/v1"
FORMAT_MANIFEST1 = "final-manifest-1/v1"
FORMAT_MANIFEST2 = "final-manifest-2/v1"
FORMAT_STARTED = "final-started/v1"

PROD_PATHS = {"manifest1": "freeze/manifest.json", "manifest2": "freeze/manifest2.json",
              "ranking_set": "freeze/ranking_set.json", "manifest_r": "heldout/manifest_r.json", "out": "final"}
STAGES = ("primary", "family1", "family2", "sensitivity", "oracle", "x200")
STAGE_FILES = {s: f"stage{i}_{s}.json" for i, s in enumerate(STAGES, 1)}
STARTED, RESULTS, SUMMARY, CRASH_LOG = "started.json", "results.json", "summary.md", "crash_log.md"
AMENDMENTS = "amendments.json"
PREFLIGHT_SEED = 20_250_117        # fixed, NOT one of the hashed seeds: the pre-flight screen's results are discarded
PARTIAL_PREFIX = ".partial-"

# Manifest 1 (protocol 8 step 4): every file in these folders, the configs, and the final/analysis/
# oracle code; plus every ranking-set file and the ranking set itself.
HASHED_DIRS = ("src/negotiation", "data/models")
CONFIG_FILES = ("pyproject.toml", "requirements.txt", "requirements-lock.txt")
CODE_FILES = ("src/negotiation/final.py", "src/negotiation/analysis.py", "src/negotiation/oracle.py",
              "scripts/final.py", "docs/oracle_spec.md")
DIGEST_KEYS = tuple(FINAL_KEYS) + ("selection_S",)
PROTOCOL_FILE = "research/protocol.md"
_FIXED_RE = re.compile(r"Fixed at commit:\**\s*`([0-9a-f]{7,40})`")

MIN_CLUSTERS = {an.H_R: 10, an.A_R: 8, an.L_R: 8}          # protocol 8 step 6
CLASSES = ("a", "b", "c", "d", "e")
ABLATIONS = ("H1", "H2", "H3")
X200_LABEL = ('X_200, relabeled under protocol 9.3 (its power check failed before discovery): '
              '"payoff against a uniform mix of 5 tactics"')
PRIMARY_LABEL = ("Delta = U(A*; R) - U(C*; R): delegate level, paired per opponent with common random numbers; "
                 "conditional on one AI discovery run and on control seed 1 (protocol 1)")
PP_REFERENCE = 8.1489       # PP's S_adv at q = 0.05 (protocol 9.5): the "hard to exploit" reference


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------
@dataclasses.dataclass(frozen=True)
class Budget:
    """Every size of the final evaluation. ``PRODUCTION`` is the protocol's; a production run refuses
    any other. ``oracle_roots``: "F" = d's clone and every F member in the white-box menu (spec 4.2 c);
    "clone" = d's clone only (dry runs)."""

    n_e0: int = 20_000                 # protocol 10.1
    n_sens: int = 10_000               # S1-S3 (protocol 10.1)
    preflight_n: int = 200             # throwaway screen per role per pairing before the started marker
    n_f: int = dc.N_SELECT             # A*, C* on F for the power projection (selection seed, n of S)
    f_leave_self_out: bool = True      # F cells behaviorally identical to A* or C* are left out (as in S)
    oracle_n: int = 2_000              # O_B (protocol 9.1-9.2, oracle_spec 5)
    oracle_evals: int = 2_000
    oracle_runs: int = 3
    oracle_n_sel: int = 20_000
    oracle_n_final: int = 50_000
    oracle_whitebox: bool = True
    oracle_roots: str = "F"
    ms_n: int = 50_000                 # Myerson-Satterthwaite check (oracle_spec 7.3)
    doubling_check: bool = True        # stochastic targets (protocol 9.1; oracle_spec 4.6)
    doubling_n: int = 2_000
    t4_regret: bool = True             # deterministic targets, q = 0 and 0.05 (protocol 9.5 (i))
    x200_n: int = 2_000                # protocol 9.3, oracle_spec 6
    x200_K: int = 200
    bootstrap_B: int = an.BOOTSTRAP_REPLICATES
    dirichlet_draws: int = an.DIRICHLET_DRAWS
    power_runs: int = an.POWER_RUNS

    def as_dict(self) -> dict:
        return dataclasses.asdict(self)


PRODUCTION = Budget()


def dry_run_budget(n: int = 200, oracle_whitebox: bool = True, checks: bool = True) -> Budget:
    """Small sizes for dry runs (n <= 2,000; tiny oracle budgets)."""
    n = int(n)
    return Budget(preflight_n=max(20, min(200, n)), n_e0=n, n_sens=max(20, n // 2), n_f=n, f_leave_self_out=checks, oracle_n=max(20, n // 4),
                  oracle_evals=20, oracle_runs=3, oracle_n_sel=n, oracle_n_final=n, oracle_whitebox=oracle_whitebox,
                  oracle_roots="clone", ms_n=n, doubling_check=checks, doubling_n=max(20, n // 4), t4_regret=checks,
                  x200_n=max(10, n // 10), x200_K=200 if checks else 20, bootstrap_B=2_000, dirichlet_draws=500,
                  power_runs=4_000)


# ---------------------------------------------------------------------------
# Errors, hashing, writing
# ---------------------------------------------------------------------------
class ManifestError(RuntimeError):
    """A manifest does not match the files (the message names the file)."""


class FinalRefused(RuntimeError):
    """The guard refused to run (results exist, started marker exists, inputs changed, ...)."""


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def seeds_digest(seeds: Seeds) -> str:
    """sha256 of the canonical JSON of the seeds the final evaluation uses (FINAL_KEYS + selection_S).
    One digest over all of them: a hash of a single 32-bit seed could be brute-forced."""
    vals = seeds.final_values()
    vals["selection_S"] = seeds.selection
    return hashlib.sha256(_canon({k: vals[k] for k in DIGEST_KEYS}).encode()).hexdigest()


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dumps(obj) -> str:
    return json.dumps(_clean(obj), separators=(",", ":"), allow_nan=False)


def write_new(path, text: str) -> Path:
    """Write ``text`` to ``path`` atomically and never over an existing file (FileExistsError).

    The content goes to a hidden partial file in the same folder, is flushed to disk and then
    hard-linked to ``path`` (``os.link`` fails if ``path`` exists); the partial file is removed."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} exists: files in the output folder are never overwritten")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=PARTIAL_PREFIX, suffix=".tmp")
    try:
        os.chmod(tmp, 0o644)
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)
    finally:
        os.unlink(tmp)
    return path


def production_git(root):
    """The production git function: ``git add``, ``git commit`` (only the given paths) and ``git push``
    in ``root``. Any failure raises, which stops the run (a crash; ``--resume`` continues)."""
    root = Path(root).resolve()

    def git(*cmd) -> str:
        r = subprocess.run(["git", "-C", str(root), *cmd], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"git {cmd[0]} failed: {r.stderr.strip() or r.stdout.strip()}")
        return r.stdout

    def run(paths, message: str) -> None:
        rel = [str(Path(p).resolve().relative_to(root)) for p in paths]
        git("add", "--", *rel)
        if git("status", "--porcelain", "--", *rel).strip():       # nothing new after a crash: just push
            git("commit", "-q", "-m", message, "--", *rel)
        git("push", "-q")

    def preflight() -> dict:
        """Checks before the started marker: a committer identity, an upstream, and ``git push --dry-run``."""
        ident = git("var", "GIT_COMMITTER_IDENT").strip()
        upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}").strip()
        git("push", "--dry-run")
        return {"committer": ident, "upstream": upstream, "push_dry_run": "ok"}
    run.preflight = preflight
    return run


# ---------------------------------------------------------------------------
# Inputs: ranking set and held-out manifest
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class RankingSet:
    """``freeze/ranking_set.json`` (format in docs/final_evaluation.md)."""

    raw: dict
    members: dict                 # name -> member dict (entry, S, S_se, author, ...)
    roles: dict
    candidates: dict              # {"ai": [..], "control": {"1": [..], ...}}
    violators: list
    screened: dict

    @property
    def A_star(self) -> str:
        return self.roles["A_star"]

    @property
    def C_star(self) -> str:
        return self.roles["C_star"]

    def S(self, name: str):
        m = self.members.get(name)
        return None if m is None else m.get("S")

    def class_of(self, name: str):
        for cls, names in self.roles.get("comparator_classes", {}).items():
            if name in names:
                return cls
        return None

    def ablation(self, h: str):
        """(member name or None, not-applicable reason or None) of ablation ``h``."""
        v = self.roles.get("ablations", {}).get(h)
        if v is None:
            return None, "not provided"
        if isinstance(v, dict):
            return None, str(v.get("not_applicable") or "not applicable")
        return v, None

    def role_names(self, include_ablations: bool = True) -> list:
        r = self.roles
        out = [r["A_star"], r["C_star"]]
        for names in r.get("comparator_classes", {}).values():
            out += list(names)
        out += list(r.get("trivial", [])) + list(r.get("human_like", []))
        out += list(r.get("worker_best", {}).values()) + list(r.get("control_winners", {}).values())
        if r.get("theory_check"):
            out.append(r["theory_check"])
        if include_ablations:
            out += [self.ablation(h)[0] for h in ABLATIONS if self.ablation(h)[0]]
        return list(dict.fromkeys(out))

    def oracle_targets(self) -> list:
        """Members that get O_B and X_200: every ranking-set member and the theory-check variant, but
        not the ablations H1-H3 (members referenced only as ablations)."""
        keep = set(self.role_names(include_ablations=False))
        return [nm for nm in self.members if nm in keep]


def parse_ranking_set(data: dict) -> RankingSet:
    """Validate ``freeze/ranking_set.json``: every role names a member, A* and C* exist, C* is in a
    comparator class, every member has a role, names are unique, ablations are a member or
    ``{"not_applicable": reason}``."""
    if data.get("format") != FORMAT_RANKING_SET:
        raise ValueError(f"ranking set: format must be {FORMAT_RANKING_SET!r}")
    members = {}
    for m in data.get("members", []):
        nm = m.get("name")
        if not isinstance(nm, str) or not nm:
            raise ValueError(f"ranking set member without a name: {m}")
        if nm in members:
            raise ValueError(f"ranking set: duplicate member {nm!r}")
        if not isinstance(m.get("entry"), dict):
            raise ValueError(f"ranking set member {nm!r} needs an 'entry' (arena registry entry)")
        members[nm] = dict(m)
    roles = dict(data.get("roles") or {})
    for key in ("A_star", "C_star"):
        if roles.get(key) not in members:
            raise ValueError(f"ranking set: roles.{key} must name a member")
    for cls in roles.get("comparator_classes", {}):
        if cls not in CLASSES:
            raise ValueError(f"ranking set: unknown comparator class {cls!r}")
    for h in roles.get("ablations", {}):
        if h not in ABLATIONS:
            raise ValueError(f"ranking set: unknown ablation {h!r}")
        v = roles["ablations"][h]
        if isinstance(v, dict) and "not_applicable" not in v:
            raise ValueError(f"ranking set: ablation {h} must be a member name or {{'not_applicable': reason}}")
    rs = RankingSet(raw=data, members=members, roles=roles, candidates=dict(data.get("candidates") or {}),
                    violators=list(data.get("transcript_audit_violators") or []),
                    screened=dict(data.get("screened") or {}))
    names = rs.role_names()
    unknown = [n for n in names if n not in members]
    if unknown:
        raise ValueError(f"ranking set: roles name unknown members {unknown}")
    if rs.class_of(rs.C_star) is None:
        raise ValueError("ranking set: C* must belong to a comparator class")
    roleless = [n for n in members if n not in names]
    if roleless:
        raise ValueError(f"ranking set: members without a role {roleless}")
    for c in rs.candidates.get("ai", []) + [c for v in rs.candidates.get("control", {}).values() for c in v]:
        if c.get("name") not in members and not isinstance(c.get("entry"), dict):
            raise ValueError(f"candidate {c.get('name')!r} is not a member and has no entry")
    return rs


def parse_manifest_r(data: dict) -> tuple:
    """Validate ``heldout/manifest_r.json``: returns (design [analysis.Opponent], members, dropped)."""
    if data.get("format") != FORMAT_MANIFEST_R:
        raise ValueError(f"manifest_r: format must be {FORMAT_MANIFEST_R!r}")
    mem = list(data.get("members") or [])
    names = [m.get("name") for m in mem]
    if len(set(names)) != len(names) or not all(isinstance(n, str) and n for n in names):
        raise ValueError("manifest_r: member names must be unique non-empty strings")
    design = []
    for m in mem:
        s = m.get("stratum")
        if s not in an.STRATA:
            raise ValueError(f"manifest_r member {m['name']!r}: stratum must be one of {an.STRATA}")
        v = str(m.get("variant", ""))
        if s == an.H_R and v not in ("A", "B", "K"):
            raise ValueError(f"manifest_r member {m['name']!r}: H_R variant must be A, B or K")
        if not isinstance(m.get("entry"), dict):
            raise ValueError(f"manifest_r member {m['name']!r} needs an 'entry'")
        design.append(an.Opponent(m["name"], s, str(m["cluster"]), v))
    return design, mem, list(data.get("dropped") or [])


@dataclasses.dataclass
class Inputs:
    root: Path
    paths: dict                   # manifest1, manifest2, ranking_set, manifest_r -> Path
    hashes: dict                  # sha256 of those files
    manifest1: dict
    manifest2: dict
    rs: RankingSet
    design: list
    r_members: list
    r_dropped: list


def load_inputs(root, paths: dict) -> Inputs:
    root = Path(root).resolve()
    p = {k: (Path(v) if Path(v).is_absolute() else root / v) for k, v in paths.items() if k != "out"}
    for k, v in p.items():
        if not v.exists():
            raise FileNotFoundError(f"{k}: {v} does not exist")
    rs = parse_ranking_set(json.loads(p["ranking_set"].read_text()))
    design, rmem, dropped = parse_manifest_r(json.loads(p["manifest_r"].read_text()))
    return Inputs(root=root, paths=p, hashes={k: sha256_file(v) for k, v in p.items()},
                  manifest1=json.loads(p["manifest1"].read_text()), manifest2=json.loads(p["manifest2"].read_text()),
                  rs=rs, design=design, r_members=rmem, r_dropped=dropped)


def _rel(path, root: Path) -> str:
    p = Path(path).resolve()
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        raise ManifestError(f"{p} is outside the repository {root}: hashed files must live in it") from None


def _entry_files(entries, root: Path) -> list:
    """Repository-relative paths of the files of 'file' registry entries."""
    out = []
    for e in entries:
        if e.get("kind", "file" if "path" in e else None) == "file":
            p = Path(e["path"])
            out.append(_rel(p if p.is_absolute() else root / p, root))
    return out


def _all_rs_entries(rs: RankingSet) -> list:
    ents = [m["entry"] for m in rs.members.values()]
    for c in rs.candidates.get("ai", []) + [c for v in rs.candidates.get("control", {}).values() for c in v]:
        if isinstance(c.get("entry"), dict):
            ents.append(c["entry"])
    return ents


def _tree_files(root: Path, rel_dir: str) -> list:
    base = root / rel_dir
    if not base.exists():
        return []
    out = []
    for p in sorted(base.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            out.append(p.relative_to(root).as_posix())
    return out


def protocol_fixed_commit(root) -> str | None:
    """The commit named in research/protocol.md section 13 ("Fixed at commit: `...`")."""
    f = Path(root) / PROTOCOL_FILE
    if not f.exists():
        return None
    m = _FIXED_RE.search(f.read_text())
    return m.group(1) if m else None


# ---------------------------------------------------------------------------
# Manifests (protocol 8 steps 4, 5, 7)
# ---------------------------------------------------------------------------
def build_manifest1(root, ranking_set_path, seeds: Seeds, *, extra_files=(), seed_file=None) -> dict:
    """Manifest 1: SHA-256 of every ranking-set file (and every candidate file), every file in
    ``src/negotiation/`` and ``data/models/``, the configs, the ranking set itself, ``final.py``, the
    analysis and oracle code (with ``docs/oracle_spec.md``) and ``scripts/final.py``; the protocol's
    fixed commit; one digest of the hashed seeds; m = 0.5."""
    root = Path(root).resolve()
    rsp = Path(ranking_set_path)
    rsp = rsp if rsp.is_absolute() else root / rsp
    rs = parse_ranking_set(json.loads(rsp.read_text()))
    files = set()
    for d in HASHED_DIRS:
        files.update(_tree_files(root, d))
    files.update(f for f in CONFIG_FILES + CODE_FILES if (root / f).exists())
    files.add(_rel(rsp, root))
    files.update(_entry_files(_all_rs_entries(rs), root))
    files.update(_rel(Path(f) if Path(f).is_absolute() else root / f, root) for f in extra_files)
    out = {"format": FORMAT_MANIFEST1, "created_utc": _utc(),
           "files": {f: sha256_file(root / f) for f in sorted(files)},
           "ranking_set": _rel(rsp, root), "protocol_fixed_commit": protocol_fixed_commit(root),
           "seeds": {"digest_keys": list(DIGEST_KEYS), "digest_sha256": seeds_digest(seeds)},
           "margin": an.MARGIN}
    if seed_file is not None:
        out["seeds"]["seed_file_sha256"] = sha256_file(seed_file)
    return out


def build_manifest2(root, heldout_dir, manifest_r_path) -> dict:
    """Manifest 2: SHA-256 of every R file (every file under the held-out folder)."""
    root = Path(root).resolve()
    hd = Path(heldout_dir)
    hd = hd if hd.is_absolute() else root / hd
    mr = Path(manifest_r_path)
    mr = mr if mr.is_absolute() else root / mr
    files = _tree_files(root, _rel(hd, root))
    return {"format": FORMAT_MANIFEST2, "created_utc": _utc(), "heldout_dir": _rel(hd, root),
            "manifest_r": _rel(mr, root), "files": {f: sha256_file(root / f) for f in files}}


def _check_hashes(files: dict, root: Path, label: str) -> None:
    for rel, h in sorted(files.items()):
        f = root / rel
        if not f.is_file():
            raise ManifestError(f"{label}: {rel} is listed but missing")
        got = sha256_file(f)
        if got != h:
            raise ManifestError(f"{label}: {rel} does not match its hash ({got[:12]}... != {h[:12]}...)")


def load_amendments(path, m1: dict) -> dict:
    """Read ``final/amendments.json`` (an append-only list) and return {file: amended sha256}. Each entry's
    old hash must be the Manifest 1 hash of the file (first entry) or the previous amendment's new hash."""
    path = Path(path)
    if not path.exists():
        return {}
    cur = {}
    files = m1.get("files") or {}
    for a in json.loads(path.read_text()):
        f = a["file"]
        if f not in files:
            raise ManifestError(f"amendments: {f} is not in Manifest 1")
        if a["old_sha256"] != cur.get(f, files[f]):
            raise ManifestError(f"amendments: the old hash of {f} does not continue the chain")
        cur[f] = a["new_sha256"]
    return cur


def amend_file(root, out_dir, file, deviation: str, *, manifest1=None, git=None) -> dict:
    """Record an amendment of one hashed file after the run has started (protocol 8: any code fix after the
    start is a labeled deviation). Appends {file, old hash, new hash, deviation, UTC} to ``amendments.json``
    in the output folder (existing entries are kept as they are; Manifest 1 is never changed)."""
    root = Path(root).resolve()
    out = Path(out_dir)
    out = out if out.is_absolute() else root / out
    if not deviation:
        raise FinalRefused("amend: --deviation LABEL is required")
    if not (out / STARTED).exists() or (out / RESULTS).exists():
        raise FinalRefused("amend: only after the run has started and before it has finished")
    m1 = json.loads(Path(manifest1 if manifest1 is not None else root / PROD_PATHS["manifest1"]).read_text())
    f = Path(file)
    rel = _rel(f if f.is_absolute() else root / f, root)
    if rel not in (m1.get("files") or {}):
        raise ManifestError(f"amend: {rel} is not hashed in Manifest 1")
    ap = out / AMENDMENTS
    entries = json.loads(ap.read_text()) if ap.exists() else []
    old = load_amendments(ap, m1).get(rel, m1["files"][rel])
    new = sha256_file(root / rel)
    if new == old:
        raise FinalRefused(f"amend: {rel} already has the recorded hash; nothing to amend")
    entry = {"file": rel, "old_sha256": old, "new_sha256": new, "deviation": deviation, "utc": _utc()}
    tmp = ap.with_name(ap.name + ".tmp")
    tmp.write_text(json.dumps(entries + [entry], indent=1))
    os.replace(tmp, ap)
    if git:
        git([ap], f"Final evaluation: amendment of {rel} ({deviation})")
    return entry


def verify_manifest1(m1: dict, inp: Inputs, seeds: Seeds, seed_file=None, amended: dict | None = None) -> dict:
    """Verify Manifest 1 against the files, the ranking set, the protocol commit, the seeds and m.
    ``amended`` ({file: new sha256}, from :func:`load_amendments`) replaces the hash of exactly those files."""
    root = inp.root
    if m1.get("format") != FORMAT_MANIFEST1:
        raise ManifestError(f"Manifest 1: format must be {FORMAT_MANIFEST1!r}")
    files = m1.get("files") or {}
    _check_hashes({**files, **{f: h for f, h in (amended or {}).items() if f in files}}, root, "Manifest 1")
    need = set(CODE_FILES) | {f for f in CONFIG_FILES if (root / f).exists()}
    need.add(_rel(inp.paths["ranking_set"], root))
    need.update(_entry_files(_all_rs_entries(inp.rs), root))
    for d in HASHED_DIRS:
        need.update(_tree_files(root, d))       # every file now present must have been hashed
    missing = sorted(need - set(files))
    if missing:
        raise ManifestError(f"Manifest 1: {missing[0]} is not hashed" +
                            (f" (and {len(missing) - 1} more: {missing[1:6]})" if len(missing) > 1 else ""))
    if m1.get("ranking_set") != _rel(inp.paths["ranking_set"], root):
        raise ManifestError(f"Manifest 1: it names ranking set {m1.get('ranking_set')!r}, not "
                            f"{_rel(inp.paths['ranking_set'], root)}")
    pc = protocol_fixed_commit(root)
    if pc is None or m1.get("protocol_fixed_commit") != pc:
        raise ManifestError(f"Manifest 1: protocol commit {m1.get('protocol_fixed_commit')!r} differs from "
                            f"{PROTOCOL_FILE} ({pc!r})")
    sd = m1.get("seeds") or {}
    if sd.get("digest_keys") != list(DIGEST_KEYS) or sd.get("digest_sha256") != seeds_digest(seeds):
        raise ManifestError(f"Manifest 1: the seed file {seeds.source} does not match the hashed seeds")
    if sd.get("seed_file_sha256") and seed_file is not None and sha256_file(seed_file) != sd["seed_file_sha256"]:
        raise ManifestError(f"Manifest 1: the seed file {seed_file} does not match its hash")
    if m1.get("margin") != an.MARGIN:
        raise ManifestError(f"Manifest 1: margin {m1.get('margin')!r} != {an.MARGIN} (m cannot change)")
    return {"files": len(files), "protocol_fixed_commit": pc}


def verify_manifest2(m2: dict, inp: Inputs) -> dict:
    """Verify Manifest 2: every R file's hash, and that every file under the held-out folder, the
    R manifest and every R file entry are hashed."""
    root = inp.root
    if m2.get("format") != FORMAT_MANIFEST2:
        raise ManifestError(f"Manifest 2: format must be {FORMAT_MANIFEST2!r}")
    files = m2.get("files") or {}
    _check_hashes(files, root, "Manifest 2")
    need = set(_tree_files(root, m2.get("heldout_dir") or "heldout"))
    need.add(_rel(inp.paths["manifest_r"], root))
    need.update(_entry_files([m["entry"] for m in inp.r_members], root))
    missing = sorted(need - set(files))
    if missing:
        raise ManifestError(f"Manifest 2: {missing[0]} is not hashed")
    if m2.get("manifest_r") != _rel(inp.paths["manifest_r"], root):
        raise ManifestError(f"Manifest 2: it names {m2.get('manifest_r')!r}, not "
                            f"{_rel(inp.paths['manifest_r'], root)}")
    return {"files": len(files)}


# ---------------------------------------------------------------------------
# Specs
# ---------------------------------------------------------------------------
def _norm(entry: dict, name: str, author: str, root: Path) -> dict:
    e = dict(entry)
    e["name"] = name
    e["author"] = e.get("author") or author
    kind = e.get("kind") or ("file" if "path" in e else None)
    if kind == "file" and not Path(e["path"]).is_absolute():
        e["path"] = str(root / e["path"])
    e.pop("candidate", None)
    e.pop("challenger", None)
    return normalize_entry(e)


def build_spec(name: str, entry: dict, author: str, root) -> StrategySpec:
    return entry_spec(_norm(entry, name, author, Path(root)))


@functools.lru_cache(maxsize=1)
def _f_by_name() -> dict:
    from .pools import dev_pool
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        specs, _ = dev_pool()
    return {s.name: s for s in specs}


def f_member_spec(name: str) -> StrategySpec:
    """The development-pool member ``name`` (factory for the mock R of dry runs: protocol 8, 'dry runs
    of final.py use only a mock R (F itself)')."""
    return _f_by_name()[name]


def human_profile_spec(path: str, profile: str, variant: str = "A") -> StrategySpec:
    """Factory for H_R members: profile ``profile`` of a fitted profile file in the format of
    ``data/models/human_dev_profiles.json`` (e.g. the HELDOUT fits under ``heldout/``) under value
    mapping ``variant`` (A or B); ``path`` relative to the repository root. Synthetic stand-ins for
    humans."""
    from .opponents import human
    p = Path(path)
    p = p if p.is_absolute() else _repo_root() / p
    for s in human.profile_specs(path=p, variant=variant):
        if (s.meta or {}).get("profile") == profile:
            return s
    raise KeyError(f"profile {profile!r} not in {p}")


# ---------------------------------------------------------------------------
# Evaluation on R (protocol 10.1)
# ---------------------------------------------------------------------------
def _opp_task(r: int) -> dict:
    c = context()
    members, opp, cfg, n, seed = c["members"], c["opponents"][r], c["config"], c["n"], c["seeds"][r]
    ss = (derive(seed, 1), derive(seed, 2))
    M = len(members)
    X = np.empty((M, n))
    row = {k: [] for k in ("u", "u_seller", "u_buyer", "deal_seller", "deal_buyer", "invalid", "ir",
                           "opp_invalid", "opp_ir")}
    for i, m in enumerate(members):
        rs = play_matches(m, opp, cfg, n, seed, strategy_seeds=ss)          # m sells to r
        rb = play_matches(opp, m, cfg, n, seed, strategy_seeds=ss)          # m buys from r
        s = rs.seller_payoff.mean(axis=1)
        b = rb.buyer_payoff.mean(axis=1)
        X[i] = 0.5 * (s + b)
        row["u"].append(float(X[i].mean()))
        row["u_seller"].append(float(s.mean()))
        row["u_buyer"].append(float(b.mean()))
        row["deal_seller"].append(float(rs.deal.mean()))
        row["deal_buyer"].append(float(rb.deal.mean()))
        row["invalid"].append(int(rs.invalid_seller) + int(rb.invalid_buyer))
        row["ir"].append(int(rs.ir_violations_seller) + int(rb.ir_violations_buyer))
        row["opp_invalid"].append(int(rs.invalid_buyer) + int(rb.invalid_seller))
        row["opp_ir"].append(int(rs.ir_violations_buyer) + int(rb.ir_violations_seller))
    row["cov"] = np.atleast_2d(np.cov(X)).tolist() if n > 1 else [[0.0] * M for _ in range(M)]
    row["index"] = r
    return row


def evaluate(member_specs, opp_specs, *, config, n: int, seeds, processes: int = 1, env: str = "",
             log=None) -> dict:
    """Every member against every opponent, both roles, ``n`` matches per role; opponent r on engine
    seed ``seeds[r]`` shared by every member (CRN within an opponent). Refuses (InvalidPlay) if a
    member made an invalid action or an IR violation. Returns the per-opponent table (rows = opponents,
    columns = members) with role-averaged, per-role and deal-rate values and the covariance over
    matches of the members' role-averaged per-match payoffs."""
    member_specs, opp_specs = list(member_specs), list(opp_specs)
    seeds = [int(s) for s in seeds]
    if len(seeds) != len(opp_specs):
        raise ValueError("one seed per opponent")
    names = [s.name for s in member_specs]
    rows = [None] * len(opp_specs)
    bad = []
    step = max(1, len(opp_specs) // 5)

    def consume(row):
        r = row["index"]
        rows[r] = row
        for i, nm in enumerate(names):
            if row["invalid"][i] or row["ir"][i]:
                bad.append(f"{nm!r} vs {opp_specs[r].name!r}: {row['invalid'][i]} invalid actions, "
                           f"{row['ir'][i]} IR violations")
        if bad:
            raise InvalidPlay(f"final evaluation ({env}) refused: ranking-set members made invalid or individually "
                              "irrational actions\n  " + "\n  ".join(bad))
        done = sum(x is not None for x in rows)
        if log and (done % step == 0 or done == len(rows)):
            log(f"  {env}: {done}/{len(rows)} opponents")

    fork_map(_opp_task, range(len(opp_specs)), dict(members=member_specs, opponents=opp_specs, config=config,
                                                    n=int(n), seeds=seeds), processes, consume=consume)
    out = {"env": env, "config": dataclasses.asdict(config), "n": int(n), "members": names,
           "opponents": [s.name for s in opp_specs], "seeds": seeds}
    for k in ("u", "u_seller", "u_buyer", "deal_seller", "deal_buyer", "invalid", "ir", "opp_invalid", "opp_ir",
              "cov"):
        out[k] = [rows[r][k] for r in range(len(opp_specs))]
    out["r_member_violations"] = [
        {"opponent": opp_specs[r].name, "member": names[i], "invalid": rows[r]["opp_invalid"][i],
         "ir": rows[r]["opp_ir"][i]}
        for r in range(len(opp_specs)) for i in range(len(names)) if rows[r]["opp_invalid"][i] or rows[r]["opp_ir"][i]]
    return out


class Table:
    """Read access to an evaluation table (from :func:`evaluate` or a stage file)."""

    def __init__(self, d: dict):
        self.d = d
        self.mi = {m: i for i, m in enumerate(d["members"])}
        self.opponents = list(d["opponents"])

    def __contains__(self, name) -> bool:
        return name in self.mi

    def u(self, member: str, key: str = "u") -> dict:
        i = self.mi[member]
        return {o: float(row[i]) for o, row in zip(self.opponents, self.d[key])}

    def cov(self) -> dict:
        return {o: np.asarray(c, dtype=np.float64) for o, c in zip(self.opponents, self.d["cov"])}


# ---------------------------------------------------------------------------
# Contrasts on a table
# ---------------------------------------------------------------------------
def _cv(t: Table, member: str, design, key: str = "u", h_variants=None) -> dict:
    return an.cluster_values(t.u(member, key), design, h_variants=h_variants)


def _cluster_table(x_by_cluster: dict) -> dict:
    return {s: {c: float(v) for c, v in d.items()} for s, d in x_by_cluster.items()}


def _diffs_by_cluster(cv1: dict, cv2: dict) -> dict:
    return {s: {c: cv1[s][c] - cv2[s][c] for c in cv1[s]} for s in cv1}


def contrast(t1: Table, d1: str, d2: str, design, key: str = "u", t2: Table | None = None,
             sim_se: bool = True) -> dict:
    """Delta(d1, d2) on R with the primary interval method (and its simulation SE when both are in
    one table): the stratified cluster-level t with Satterthwaite df."""
    t2 = t1 if t2 is None else t2
    cv1, cv2 = _cv(t1, d1, design, key), _cv(t2, d2, design, key)
    res = an.stratified_contrast(an.cluster_differences(cv1, cv2))
    res["clusters"] = _cluster_table(_diffs_by_cluster(cv1, cv2))
    res["delegates"] = [d1, d2]
    if sim_se and key == "u" and t2 is t1:
        a = np.zeros(len(t1.mi))
        a[t1.mi[d1]] += 1.0
        a[t1.mi[d2]] -= 1.0
        res["simulation_se"] = an.simulation_se(an.opponent_weights(design), t1.cov(), a, t1.d["n"])
    return res


def member_summary(t: Table, name: str, design) -> dict:
    """U(d; R) overall (protocol 1), per stratum, per role, and the deal rate per role (weighted like U)."""
    om = an.opponent_weights(design)
    out = {}
    for key in ("u", "u_seller", "u_buyer", "deal_seller", "deal_buyer"):
        u = t.u(name, key)
        out[key] = float(sum(w * u[o] for o, w in om.items()))
    cv = _cv(t, name, design)
    out["U_R"] = out.pop("u")
    out["U_R_seller"], out["U_R_buyer"] = out.pop("u_seller"), out.pop("u_buyer")
    out["deal_rate_R_seller"], out["deal_rate_R_buyer"] = out.pop("deal_seller"), out.pop("deal_buyer")
    out["U_stratum"] = {s: float(np.mean(list(v.values()))) for s, v in cv.items()}
    out["clusters"] = _cluster_table(cv)
    return out


def design_summary(design, dropped) -> dict:
    cl = {}
    for o in design:
        cl.setdefault(o.stratum, {}).setdefault(o.cluster, []).append(o)
    out = {"opponents": len(design), "dropped": dropped, "strata": {}}
    for s in an.STRATA:
        d = cl.get(s, {})
        k = len(d)
        out["strata"][s] = {"clusters": k, "members": sum(len(v) for v in d.values()),
                            "sizes": {c: len(v) for c, v in sorted(d.items())},
                            "minimum": MIN_CLUSTERS[s], "underpowered": k < MIN_CLUSTERS[s]}
        if s == an.H_R:
            out["strata"][s]["cells_without_K"] = sorted(c for c, v in d.items() if not any(o.variant == "K" for o in v))
    missing = [s for s in an.STRATA if not cl.get(s)]
    if missing:
        out["note"] = f"strata {missing} have no clusters: the 1/3 weights are renormalized over the present strata"
    return out


def realized_sizes(design) -> dict:
    """Projection cluster sizes: one per H_R cell; strategies per author; instances per family."""
    cl = {}
    for o in design:
        cl.setdefault(o.stratum, {}).setdefault(o.cluster, []).append(o)
    out = {}
    for s in an.STRATA:
        if s in cl:
            out[s] = [1] * len(cl[s]) if s == an.H_R else [len(cl[s][c]) for c in sorted(cl[s])]
    return out


def f_standins(spec_a: StrategySpec, spec_c: StrategySpec, *, n: int, seed: int, leave_self_out: bool,
               processes: int = 1) -> dict:
    """A* - C* on F for the power projection (protocol 10.2): per-opponent values from
    ``score_against_pool`` at the selection seed and n (identical to the selection's own values).
    L_F opponents stand in for A_R and L_R; H_F cell means (mean of variants A and B per cell) for
    H_R. Cells left out of either S (leave-self-out) are left out here too."""
    from .arena import score_against_pool
    from .pools import dev_pool
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        specs, strata = dev_pool()
    sc = score_against_pool([spec_a, spec_c], (specs, strata), n=int(n), seed=int(seed), processes=processes,
                            keep_series=False, self_cells="auto" if leave_self_out else None)
    drop = set(sc["dropped_F_cells"][0]) | set(sc["dropped_F_cells"][1])
    pa, pc = sc["per_opponent"]
    lf = {o: pa[o] - pc[o] for o in sc["opponents"] if strata[o] == dc.STRATUM_L and o not in drop}
    cells = {}
    for s in specs:
        if strata[s.name] == dc.STRATUM_H and s.name not in drop:
            cells.setdefault(str((s.meta or {}).get("profile", s.name)), []).append(pa[s.name] - pc[s.name])
    hf = {c: float(np.mean(v)) for c, v in sorted(cells.items())}
    L, Hc = np.array(list(lf.values())), np.array(list(hf.values()))
    sd = {an.H_R: float(Hc.std(ddof=1)), an.A_R: float(L.std(ddof=1)), an.L_R: float(L.std(ddof=1))}
    return {"n": int(n), "seed_key": "selection_S", "leave_self_out": bool(leave_self_out), "dropped_F_cells": sorted(drop),
            "L_F_differences": lf, "H_F_cell_differences": hf, "plugin_sd": sd,
            "centered": {an.H_R: (Hc - Hc.mean()).tolist(), an.A_R: (L - L.mean()).tolist(),
                         an.L_R: (L - L.mean()).tolist()},
            "skewness": {"H_F_cell_means": an.skewness(Hc), "L_F": an.skewness(L)},
            "note": "L_F opponents stand in for A_R and L_R; H_F cell means for H_R (protocol 10.2)"}


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------
class Run:
    """Specs, seeds and budget of one final evaluation (inputs already verified)."""

    def __init__(self, inp: Inputs, seeds: Seeds, budget: Budget, processes: int = 1, log=None):
        self.inp, self.seeds, self.budget, self.processes = inp, seeds, budget, int(processes)
        self.log = log or (lambda *a: None)
        self.rs, self.design = inp.rs, inp.design
        self.specs = {nm: build_spec(nm, m["entry"], m.get("author") or "ranking-set", inp.root)
                      for nm, m in inp.rs.members.items()}
        self.r_specs = [build_spec(m["name"], m["entry"], f"heldout-{m['stratum']}", inp.root) for m in inp.r_members]
        self._cand_specs = {}
        self.out = None      # the output folder, set by run_final: per-target checkpoints of stages 5 and 6
        self.code_digest = None   # set by run_final; pinned in those checkpoints' headers
        self.expected_hashes = {}  # set by run_final: Manifest 1 hashes with amendments applied

    def verify_code(self) -> None:
        """Before each fork in stages 5 and 6 (Deviation 10): the hashed files on disk are still the ones
        verified at the start of this process, since a forked child may import a module from disk."""
        if self.expected_hashes:
            _check_hashes(self.expected_hashes, self.inp.root, "Manifest 1 (re-checked before a fork)")

    def configs(self) -> dict:
        return {"E0": dc.e0_config(), **dc.sensitivity_configs()}

    def opponent_seeds(self, env: str) -> list:
        return [self.seeds.final_opponent(env, r) for r in range(len(self.r_specs))]

    def evaluate(self, names, env: str, n: int) -> dict:
        self.log(f"evaluating {len(names)} delegates x {len(self.r_specs)} R members in {env} at n = {n}")
        specs = [self.specs[nm] if nm in self.specs else self._cand_specs[nm] for nm in names]
        return evaluate(specs, self.r_specs, config=self.configs()[env], n=n, seeds=self.opponent_seeds(env),
                        processes=self.processes, env=env, log=self.log)

    def candidate_spec(self, c: dict) -> str:
        nm = c["name"]
        if nm not in self.specs and nm not in self._cand_specs:
            self._cand_specs[nm] = build_spec(nm, c["entry"], c.get("author") or "candidate", self.inp.root)
        return nm


# -- stage 1: primary ----------------------------------------------------------
def stage_primary(run: Run, prev: dict) -> dict:
    """Protocol 10.1-10.2: the E0 evaluation of every member, Delta(A*, C*) with the primary interval,
    the decision partition, the power projection (printed beside the verdict) and the skew check."""
    rs, design, b = run.rs, run.design, run.budget
    t = Table(run.evaluate(list(rs.members), "E0", b.n_e0))
    A, C = rs.A_star, rs.C_star
    prim = contrast(t, A, C, design)
    run.log("F stand-ins for the power projection")
    fst = f_standins(run.specs[A], run.specs[C], n=b.n_f, seed=run.seeds.selection,
                     leave_self_out=b.f_leave_self_out, processes=run.processes)
    sizes = realized_sizes(design)
    power = an.power_projection(fst["plugin_sd"], sizes, seed=run.seeds.power_projection, runs=b.power_runs)
    skew = an.skew_projection(fst["centered"], sizes, seed=run.seeds.skew_projection, runs=b.power_runs)
    dec = an.decide(prim["ci"], p_no_advantage_at_0=power["p_no_meaningful_advantage_at_0"],
                    false_superior_rate=skew["false_superior_rate"])
    members = {nm: member_summary(t, nm, design) for nm in rs.members}
    return {"stage": "primary", "label": PRIMARY_LABEL, "A_star": A, "C_star": C, "C_star_class": rs.class_of(C),
            "design": design_summary(design, run.inp.r_dropped), "table_E0": t.d, "members": members,
            "primary": prim, "decision": dec, "U_A_star_R": members[A]["U_R"], "U_C_star_R": members[C]["U_R"],
            "power_projection": power, "skew_projection": skew,
            "skewness_R_cluster_means": {s: an.skewness(list(v.values())) for s, v in prim["clusters"].items()},
            "F_standins": fst,
            "seeds_used": {"final_E0": run.seeds.final("E0"), "power_projection": run.seeds.power_projection,
                           "skew_projection": run.seeds.skew_projection, "selection_S": run.seeds.selection},
            "footnote": f"Simulation SE of Delta (per-match stratified contrast): {prim['simulation_se']:.4f}"}


# -- stage 2: Family 1 ------------------------------------------------------------
def best_of_class(rs: RankingSet, cls: str) -> tuple:
    """(best member by S of a comparator class, note). C*'s own class is represented by C* (chosen with
    the tie rule). Otherwise members without S are skipped and ties in S keep the listed order."""
    names = list(rs.roles.get("comparator_classes", {}).get(cls, []))
    scored = [nm for nm in names if rs.S(nm) is not None]
    if not names:
        return None, "class absent"
    if rs.C_star in names:
        return rs.C_star, None
    if not scored:
        return names[0], "no member has S: the first listed member is used"
    best = scored[0]
    for nm in scored[1:]:
        if rs.S(nm) > rs.S(best):
            best = nm
    return best, None


def stage_family1(run: Run, prev: dict) -> dict:
    """Protocol 10.3 Family 1: A* against the best member (by S) of each comparator class other than
    C*'s own class (up to 4 contrasts); Holm at 0.05, two-sided, directional conclusions."""
    t = Table(prev["primary"]["table_E0"])
    rs = run.rs
    c_cls = rs.class_of(rs.C_star)
    items, notes = [], {}
    for cls in CLASSES:
        if cls == c_cls:
            continue
        best, note = best_of_class(rs, cls)
        if note:
            notes[cls] = note
        if best is None:
            continue
        r = contrast(t, rs.A_star, best, run.design)
        items.append({"name": best, "class": cls, "S": rs.S(best), "estimate": r["estimate"], "ci": r["ci"],
                      "se": r["se"], "df": r["df"], "p": r["p_two_sided"], "simulation_se": r["simulation_se"],
                      "note": r["note"]})
    return {"stage": "family1", "C_star_class": c_cls, "excluded_class": c_cls, "class_notes": notes,
            "holm": an.holm(items), "confirmatory": True}


# -- stage 3: Family 2 ------------------------------------------------------------
def stage_family2(run: Run, prev: dict) -> dict:
    """Protocol 10.4 Family 2: the full A* against each ablation H1-H3 (contrast = A* minus ablation),
    same interval method, Holm at 0.05 (two-sided, directional); "not applicable" ablations are skipped
    and the family shrinks. The H1 theory check (final response replaced by "accept any IR offer") is
    reported descriptively."""
    t = Table(prev["primary"]["table_E0"])
    rs = run.rs
    items, na = [], {}
    for h in ABLATIONS:
        nm, reason = rs.ablation(h)
        if nm is None:
            na[h] = reason
            continue
        r = contrast(t, rs.A_star, nm, run.design)
        items.append({"name": nm, "ablation": h, "estimate": r["estimate"], "ci": r["ci"], "se": r["se"],
                      "df": r["df"], "p": r["p_two_sided"], "simulation_se": r["simulation_se"], "note": r["note"]})
    theory = None
    tc = rs.roles.get("theory_check")
    if tc:
        r = contrast(t, tc, rs.A_star, run.design)
        theory = {"name": tc, "label": "H1 theory check (descriptive): final-response commitment replaced by "
                                       "'accept any IR offer'; change in U = U(variant; R) - U(A*; R)",
                  "change_in_U": r["estimate"], "ci": r["ci"], "df": r["df"],
                  "theory": "cannot be negative against a fixed opponent (theory.md section 7)"}
    return {"stage": "family2", "not_applicable": na, "holm": an.holm(items), "theory_check": theory,
            "contrast_direction": "A* minus ablation (positive: the component helps)", "confirmatory": True}


# -- stage 4: sensitivity -----------------------------------------------------------
def _env_contrasts(run: Run, t: Table) -> dict:
    rs = run.rs
    return {"delta": contrast(t, rs.A_star, rs.C_star, run.design),
            "U_R": {nm: member_summary(t, nm, run.design)["U_R"] for nm in t.mi}}


def stage_sensitivity(run: Run, prev: dict) -> dict:
    """Protocol 10.1 and 10.3, descriptive (no verdict labels): bootstrap, Dirichlet, Delta_clean, the
    carried-by flags, robust positive, leave-one-author-out, per-stratum / per-H_R-variant / per-role
    Delta, worst-stratum Delta, minimum Delta over the comparator classes, the method level, S1-S3
    (n = 10,000) with S3 ratios, selection regret, S-vs-U gaps, A* without transcript-audit
    violators and the stratum shares of the variance of S."""
    p1 = prev["primary"]
    rs, design, b, sd = run.rs, run.design, run.budget, run.seeds
    t = Table(p1["table_E0"])
    A, C = rs.A_star, rs.C_star
    x_cl = p1["primary"]["clusters"]
    x = {s: [v[c] for c in sorted(v)] for s, v in x_cl.items()}
    verdict = p1["decision"]["verdict"]
    out = {"stage": "sensitivity", "label": "descriptive sensitivity analyses: unadjusted, no verdict labels "
                                            "(protocol 10.3)"}
    out["bootstrap"] = an.cluster_bootstrap(x, B=b.bootstrap_B, seed=sd.bootstrap)
    prim_ci = p1["primary"]["ci"]
    bci = out["bootstrap"]["ci"]
    if any(v is None or v != v for v in (*prim_ci, *bci)):      # a reloaded NaN is null (stratum with < 2 clusters)
        out["bootstrap"]["disagrees_with_primary"] = None
    else:
        out["bootstrap"]["disagrees_with_primary"] = bool((bci[0] > 0) != (prim_ci[0] > 0) or
                                                          (bci[1] < an.MARGIN) != (prim_ci[1] < an.MARGIN))
    out["dirichlet"] = an.dirichlet_reweighting(x, draws=b.dirichlet_draws, seed=sd.dirichlet)
    kA, kC = _cv(t, A, design, h_variants=("K",)), _cv(t, C, design, h_variants=("K",))
    k_diffs = [kA[an.H_R][c] - kC[an.H_R][c] for c in sorted(kA.get(an.H_R, {}))]
    l_diffs = x.get(an.L_R, [])
    out["delta_clean"] = an.delta_clean(k_diffs, l_diffs)
    out["carried_by"] = an.carried_by(x, verdict)
    per_stratum = an.stratum_deltas(x)
    out["per_stratum"] = per_stratum
    est = {s: r["estimate"] for s, r in per_stratum.items()}
    out["robust_positive"] = an.robust_positive(verdict, est)
    ws = min(est, key=est.get) if est else None
    out["worst_stratum"] = {"stratum": ws, "estimate": est[ws], "ci": per_stratum[ws]["ci"]} if ws else None
    out["leave_one_author_out"] = an.leave_one_cluster_out(x_cl, an.A_R)
    out["per_H_R_variant"] = {}
    for v in ("A", "B", "K"):
        ca, cc = _cv(t, A, design, h_variants=(v,)), _cv(t, C, design, h_variants=(v,))
        if ca.get(an.H_R):
            d = [ca[an.H_R][c] - cc[an.H_R][c] for c in sorted(ca[an.H_R])]
            out["per_H_R_variant"][v] = an.linear_combination({an.H_R: d}, {an.H_R: 1.0})
    out["per_role"] = {role: contrast(t, A, C, design, key=f"u_{role}") for role in (SELLER, BUYER)}
    mins = []
    for cls in CLASSES:
        best, _ = best_of_class(rs, cls)
        if best is not None:
            r = contrast(t, A, best, design)
            mins.append({"class": cls, "name": best, "estimate": r["estimate"], "ci": r["ci"]})
    out["min_over_comparator_classes"] = {"contrasts": mins,
                                          "minimum": min(mins, key=lambda r: r["estimate"]) if mins else None}
    winners = rs.roles.get("control_winners", {})
    if winners:
        seeds_k = sorted(winners, key=lambda k: int(k))
        ml = an.method_level(_cv(t, A, design), [_cv(t, winners[k], design) for k in seeds_k])
        ml["seeds"] = seeds_k
        ml["winners"] = [winners[k] for k in seeds_k]
        out["method_level"] = ml
    # S1-S3 at n = 10,000 (seeds final_S1..S3, per opponent)
    e0_u = {nm: p1["members"][nm]["U_R"] for nm in rs.members}
    sens = {}
    for env in ("S1", "S2", "S3"):
        te = Table(run.evaluate(list(rs.members), env, b.n_sens))
        r = _env_contrasts(run, te)
        r["n"] = b.n_sens
        r["seed_key"] = f"final_{env}"
        if env == "S3":
            r["ratio_to_2x_E0"] = {nm: an.s3_ratio(r["U_R"][nm], e0_u[nm]) for nm in r["U_R"]}
            r["delta_ratio_to_2x_E0"] = an.s3_ratio(r["delta"]["estimate"], p1["primary"]["estimate"])
        sens[env] = r
    out["environments"] = sens
    # selection regret, A* without violators (E0, the same per-opponent seeds as stage 1)
    cand_ai = list(rs.candidates.get("ai", []))
    cand_ctrl = {k: list(v) for k, v in rs.candidates.get("control", {}).items()}
    alt = _a_star_without_violators(rs)
    extra = [c for c in cand_ai + [c for v in cand_ctrl.values() for c in v] if c["name"] not in t]
    extra = list({c["name"]: c for c in extra}.values())
    for c in extra:
        run.candidate_spec(c)
    tc = Table(run.evaluate([c["name"] for c in extra], "E0", b.n_e0)) if extra else None

    def u_of(nm):
        tt = t if nm in t else tc
        return member_summary(tt, nm, design)["U_R"]

    reg = {"note": "descriptive: each arm's selected strategy against its best final-generation candidate on R"}
    if cand_ai:
        us = {c["name"]: u_of(c["name"]) for c in cand_ai}
        best = max(us, key=us.get)
        reg["ai"] = {"selected": A, "U_selected": us.get(A, u_of(A)), "best_candidate": best, "U_best": us[best],
                     "regret": us[best] - us.get(A, u_of(A)), "candidates": us}
    if cand_ctrl:
        reg["control"] = {}
        for k in sorted(cand_ctrl, key=int):
            us = {c["name"]: u_of(c["name"]) for c in cand_ctrl[k]}
            best = max(us, key=us.get)
            w = winners.get(k)
            uw = us.get(w, u_of(w)) if w else None
            reg["control"][k] = {"selected": w, "U_selected": uw, "best_candidate": best, "U_best": us[best],
                                 "regret": None if uw is None else us[best] - uw, "candidates": us}
    out["selection_regret"] = reg
    out["S_vs_U"] = {"rows": {nm: {"S": m.get("S"), "U_R": p1["members"][nm]["U_R"],
                                   "gap_U_minus_S": None if m.get("S") is None else p1["members"][nm]["U_R"] - m["S"]}
                              for nm, m in rs.members.items()},
                     "screened": rs.screened}
    if alt.get("name") and alt["name"] != A:
        tt = t if alt["name"] in t else tc
        r = contrast(tt, alt["name"], C, design, t2=t, sim_se=False)
        alt["delta_vs_C_star"] = {"estimate": r["estimate"], "ci": r["ci"], "df": r["df"]}
        alt["U_R"] = u_of(alt["name"])
    out["A_star_without_violators"] = alt
    out["S_variance_shares_top10"] = _variance_shares(rs)
    out["seeds_used"] = {"bootstrap": sd.bootstrap, "dirichlet": sd.dirichlet,
                         **{f"final_{e}": sd.final(e) for e in ("S1", "S2", "S3")}}
    return out


def _a_star_without_violators(rs: RankingSet) -> dict:
    """Protocol 10.3 / Appendix B: A* chosen without any transcript-audit violator: the top S among the
    AI candidates whose author (or name) is not a violator (the X_dev tie rule is not re-applied)."""
    viol = set(rs.violators)
    if not viol:
        return {"applicable": False, "reason": "no transcript-audit violators"}
    cands = [c for c in rs.candidates.get("ai", []) if c.get("author") not in viol and c["name"] not in viol
             and c.get("S") is not None]
    if not cands:
        return {"applicable": True, "violators": sorted(viol), "name": None,
                "note": "no AI candidate with S outside the violators"}
    best = cands[0]
    for c in cands[1:]:
        if c["S"] > best["S"]:
            best = c
    return {"applicable": True, "violators": sorted(viol), "name": best["name"], "S": best["S"],
            "same_as_A_star": best["name"] == rs.A_star,
            "note": "top S among the non-violators' final-generation candidates; the X_dev tie rule is not re-applied"}


def _variance_shares(rs: RankingSet) -> dict:
    """10.3: each stratum's share of the variance of S among the top 10 candidates (from the candidates'
    U_L_F and U_H_F, when given); flags when H_F's share exceeds 2/3."""
    out = {}
    groups = {"ai": rs.candidates.get("ai", [])}
    groups.update({f"control_seed_{k}": v for k, v in rs.candidates.get("control", {}).items()})
    for g, rows in groups.items():
        rows = [r for r in rows if r.get("U_L_F") is not None and r.get("U_H_F") is not None and r.get("S") is not None]
        sh = stratum_variance_shares(rows) if len(rows) >= 2 else None
        if sh is not None:
            sh["selects_on_H_F"] = bool(sh.get(dc.STRATUM_H) is not None and sh[dc.STRATUM_H] > 2.0 / 3.0)
            if sh["selects_on_H_F"]:
                sh["statement"] = "S effectively selects on the human-calibrated stratum"
        out[g] = sh
    return out


# -- stage 5: oracle ------------------------------------------------------------------
def _error(e: BaseException) -> str:
    """A deterministic description of an exception raised by the (fixed) oracle code."""
    tb = traceback.extract_tb(e.__traceback__)
    where = f" at {Path(tb[-1].filename).name}:{tb[-1].lineno} in {tb[-1].name}" if tb else ""
    return f"{e!r}{where}"


def _guarded(out: dict, key: str, fn) -> None:
    """``out[key] = fn()``; an exception (other than MemoryError) is recorded in ``out['errors']``.
    The oracle code is fixed (protocol 13): a deterministic defect for one target is reported as oracle
    weakness instead of stopping the one-time run."""
    try:
        out[key] = fn()
    except MemoryError:
        raise
    except Exception as e:  # noqa: BLE001
        out[key] = None
        out["errors"][key] = _error(e)


CHECKPOINT_FORMAT = "final-target-checkpoint/v2"
CHECKPOINT_SUFFIX = ".targets.jsonl"
CHECKPOINTED = ("oracle", "x200")


def _checkpoint_path(out, stage: str) -> Path:
    """``stage5_oracle.targets.jsonl`` etc. in the output folder (never a PARTIAL_PREFIX name)."""
    return Path(out) / (Path(STAGE_FILES[stage]).stem + CHECKPOINT_SUFFIX)


def _replace_text(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _strip_timings(x):
    if isinstance(x, dict):
        return {k: _strip_timings(v) for k, v in x.items() if k != "timings"}
    if isinstance(x, list):
        return [_strip_timings(v) for v in x]
    return x


def _load_checkpoint(path: Path, head: dict, dropped: list | None = None) -> dict:
    """{target: stored result} from the checkpoint at ``path``; an absent or empty file gets the header.

    The first line is the header and must equal ``head`` (stage, seeds digest, budget, code digest, targets),
    or the stage refuses: the checkpoint belongs to another run or to other code. Every complete line ends
    with a newline and earlier lines were fsynced before a later one was written, so only the last line can
    be damaged by a crash: a last line that is torn (no newline) or unreadable is dropped (that target runs
    again) and the file is rewritten without it before anything is appended. An unreadable earlier line, a
    line naming a non-target, or a target stored twice with different results refuses. A dropped line is
    reported in ``dropped`` (a list), if given."""
    head_line = json.dumps(head, separators=(",", ":"), sort_keys=True, allow_nan=False)
    text = path.read_text() if path.exists() else ""
    if "\n" not in text:
        if not head_line.startswith(text):
            raise FinalRefused(f"{path.name}: its header does not match this run")
        _replace_text(path, head_line + "\n")              # absent, empty, or a header torn mid-write
        return {}
    lines = text.split("\n")
    if lines[0] != head_line:
        raise FinalRefused(f"{path.name}: its header does not match this run (stage, seeds, budget, code, "
                           "environment or targets); a checkpoint is never reused across such a change. To run "
                           "this stage's targets afresh, move the file aside (keep it), resume, and record the "
                           "reason in crash_log.md")
    complete, torn = lines[1:-1], lines[-1]
    parsed = []
    for k, ln in enumerate(complete):
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            r = None
        if not isinstance(r, dict) or not isinstance(r.get("name"), str):
            if k == len(complete) - 1 and not torn:          # only the last line can be crash-damaged
                torn, complete = ln, complete[:-1]
                break
            raise FinalRefused(f"{path.name}: line {k + 2} is corrupt")
        parsed.append(r)
    done = {}
    for k, r in enumerate(parsed):
        nm = r["name"]
        if nm not in head["targets"]:
            raise FinalRefused(f"{path.name}: line {k + 2} names {nm!r}, which is not a target")
        if nm in done:
            if _strip_timings(done[nm]) != _strip_timings(r):
                raise FinalRefused(f"{path.name}: {nm!r} is stored twice with different results")
            continue
        done[nm] = r
    if torn:
        _replace_text(path, "\n".join([lines[0]] + complete) + "\n")
        if dropped is not None:
            dropped.append(torn)
    return done


def _checkpoint_head(run: "Run", stage: str, targets) -> dict:
    """The checkpoint header of a stage: what a stored per-target result may depend on (Deviation 10)."""
    from importlib.metadata import PackageNotFoundError, version
    try:
        scipy_version = version("scipy")
    except PackageNotFoundError:
        scipy_version = None
    return {"format": CHECKPOINT_FORMAT, "stage": stage, "seeds_digest": seeds_digest(run.seeds),
            "budget": run.budget.as_dict(), "code_digest": run.code_digest, "targets": list(targets),
            "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy_version}


def _checkpoint_note(name: str, served: dict, dropped: list) -> str:
    """The crash-log line of a resume, written after the checkpoint is validated: every served target with
    the sha256 (first 16 hex) of its JSON line, which is also the exact text of its entry in the stage
    file's ``raw`` results, and any dropped torn or unreadable last line."""
    rows = [f"{nm} ({hashlib.sha256(json.dumps(r, separators=(',', ':'), allow_nan=False).encode()).hexdigest()[:16]})"
            for nm, r in served.items()]
    note = (f"- Checkpoint {name} (Deviation 10): {len(rows)} stored targets served on resume: "
            f"{', '.join(rows) or 'none'}")
    if dropped:
        note += f"; dropped: {len(dropped)} torn or unreadable last line (that target runs again)"
    return note


def _drop_checkpoint(out, stage: str) -> None:
    """Remove a stage's checkpoint once its stage file exists and is committed (it supersedes the file)."""
    p = _checkpoint_path(out, stage)
    if p.exists():
        p.unlink()


def _lock_output(out) -> int | None:
    """Hold an exclusive lock on the existing output folder for the life of this process, or refuse if
    another process holds it (Deviation 10: one final-evaluation process at a time). Returns the descriptor,
    which the caller keeps open; None if the folder does not exist yet (a first start)."""
    import fcntl
    out = Path(out)
    if not out.is_dir():
        return None
    fd = os.open(out, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise FinalRefused(f"{out} is locked by another final-evaluation process; stop it (its whole process "
                           "group) first") from None
    return fd


def _child_call(fn, task, conn) -> None:
    """Run ``fn(task)`` in a forked child and send (ok, result or error text) to the parent."""
    try:
        msg = (True, fn(task))
    except BaseException as e:  # noqa: BLE001 - reported to the parent, which stops the stage
        msg = (False, f"task {task!r} failed: {e!r}\n{traceback.format_exc()}")
    try:
        conn.send(msg)
    finally:
        conn.close()


def _map_unordered(fn, tasks, ctx: dict, processes: int, consume, before_fork=None) -> None:
    """``consume(fn(t))`` for every task, in completion order (Deviation 10).

    Every task runs in a fresh process forked from this one, at most ``max(1, processes)`` at a time, so each
    target's memory is returned when it ends and no state carries from one target to the next. A result is
    consumed as soon as it is received, before its process is joined. When a task fails or its process dies
    without a result (for example killed by the OOM killer), no new task starts, the tasks still running are
    waited for and their results consumed, and then RuntimeError names the failures; ``multiprocessing.Pool``
    would instead wait forever for a lost task. An exception from ``consume`` or ``before_fork`` (or an
    interrupt) kills the running processes at once. ``before_fork()``, if given, runs before every fork.
    ``context()`` is ``ctx`` inside the tasks, as in ``fork_map``. Without the fork start method the tasks
    run in this process, in task order."""
    import multiprocessing as mp
    from multiprocessing.connection import wait
    from . import parallel
    tasks = list(tasks)
    saved = dict(parallel._CONTEXT)
    parallel._CONTEXT.clear()
    parallel._CONTEXT.update(ctx)
    try:
        if "fork" not in mp.get_all_start_methods():
            for t in tasks:
                consume(parallel._call((fn, t)))
            return
        fctx = mp.get_context("fork")
        limit = max(1, int(processes or 1))
        pending, running, failures = list(tasks), {}, []
        try:
            while running or (pending and not failures):
                while pending and not failures and len(running) < limit:
                    if before_fork is not None:
                        before_fork()
                    t = pending.pop(0)
                    rd, wr = fctx.Pipe(duplex=False)
                    p = fctx.Process(target=_child_call, args=(fn, t, wr), daemon=True)
                    with warnings.catch_warnings():   # as fork_map: idle BLAS threads; the children do no BLAS
                        warnings.filterwarnings("ignore", message=r".*use of fork\(\) may lead to deadlocks.*",
                                                category=DeprecationWarning)
                        p.start()
                    wr.close()
                    running[rd] = (p, t)
                for rd in wait(list(running)):
                    p, t = running.pop(rd)
                    try:
                        msg = rd.recv()
                    except (EOFError, OSError):              # died before or while sending its result
                        msg = None
                    finally:
                        rd.close()
                    try:
                        if msg is not None and msg[0]:
                            consume(msg[1])                  # stored before the process is joined
                    finally:
                        p.join(timeout=60)
                        if p.is_alive():
                            p.kill()
                            p.join()
                    if msg is None:
                        failures.append(f"task {t!r}: its process died without a result (exit code {p.exitcode}; "
                                        "-9 is SIGKILL, for example the OOM killer)")
                    elif not msg[0]:
                        failures.append(msg[1])
        except BaseException:
            for rd, (p, _t) in running.items():
                p.kill()
                p.join()
                rd.close()
            raise
        if failures:
            raise RuntimeError("; ".join(failures) + (f" ({len(pending)} tasks not started)" if pending else ""))
    finally:
        parallel._CONTEXT.clear()
        parallel._CONTEXT.update(saved)


def _checkpointed_targets(run: "Run", stage: str, task, targets: list, ctx: dict, note) -> list:
    """``task(i)`` for every target of stage 5 (``oracle``) or 6 (``x200``); the results in target order.

    Deviation 10 (execution robustness; no computation changes). Results are taken in completion order
    (:func:`_map_unordered`) and each is appended to the stage's checkpoint in the output folder as soon as
    its process returns it (one fsynced line), so a crash or restart loses only the targets still running,
    and a resume serves the stored targets and runs only the rest. Each target's result depends only on the
    target, the code, the budget and the stage's seed, not on order or process; every result, fresh or
    stored, passes through the same JSON round trip. The header pins the stage, the seeds digest, the
    budget, the code digest, the interpreter and library versions and the target list. Before every fork the
    hashed code on disk is re-checked (``run.verify_code``), because a child may import a module from disk.
    A* and C* run first: execution order only. ``note(result, k)`` logs the k-th stored result. Without an
    output folder (``run.out`` None) nothing is stored."""
    targets = list(targets)
    path = None if run.out is None else _checkpoint_path(run.out, stage)
    done = {}
    if path is not None:
        done = _load_checkpoint(path, _checkpoint_head(run, stage, targets))
        if done:
            run.log(f"checkpoint: {len(done)} of {len(targets)} targets served from {path.name}")
    first = [nm for nm in dict.fromkeys((run.rs.A_star, run.rs.C_star)) if nm in targets]
    order = [targets.index(nm) for nm in first] + [i for i, nm in enumerate(targets) if nm not in first]
    todo = [i for i in order if targets[i] not in done]

    def take(r):
        line = json.dumps(_clean(r), separators=(",", ":"), allow_nan=False)
        if path is not None:
            with open(path, "a") as fh:
                fh.write(line + "\n")
                fh.flush()
                os.fsync(fh.fileno())
        done[r["name"]] = json.loads(line)
        note(done[r["name"]], len(done))
    if todo:
        _map_unordered(task, todo, ctx, run.processes, take, before_fork=run.verify_code)
    missing = [nm for nm in targets if nm not in done]
    if missing:
        raise RuntimeError(f"stage {stage}: no result for {missing}")
    return [done[nm] for nm in targets]


def _oracle_task(i: int) -> dict:
    c = context()
    name, b, seed = c["targets"][i], c["budget"], c["seed"]
    spec = c["specs"][name]
    cfg = oracle.E0
    roots = None if b.oracle_roots == "F" else [oracle.clone_spec(spec)]
    t0 = time.perf_counter()
    out = {"name": name, "errors": {}}
    _guarded(out, "deterministic_roles",
             lambda: {r: bool(oracle.is_deterministic(spec, r, cfg)) for r in oracle.ROLES})
    det = bool(out["deterministic_roles"]) and all(out["deterministic_roles"].values())
    out["deterministic"] = det
    holder = {"errors": {}}
    _guarded(holder, "res", lambda: oracle.final_oracle(
        spec, config=cfg, n=b.oracle_n, evals=b.oracle_evals, runs=b.oracle_runs, n_sel=b.oracle_n_sel,
        n_final=b.oracle_n_final, seed=seed, whitebox=b.oracle_whitebox, root_specs=roots))
    res = holder["res"]
    out["failed"] = res is None
    if res is None:
        out["error"] = holder["errors"]["res"]
        out["timings"] = {"task_total": time.perf_counter() - t0}
        return _clean(out)
    summ = res.summary()
    timings = summ.pop("timings")
    out["summary"] = summ
    _guarded(out, "ceiling", lambda: oracle.ceiling_check(res, det))
    _guarded(out, "ms_check", lambda: oracle.ms_check(spec, res.cstar_spec, cfg, b.ms_n, seed))
    out["doubling_check"] = None
    if not det and b.doubling_check and b.oracle_whitebox:
        extra = {role: [res.specs[f"family_run{r}"][role] for r in range(b.oracle_runs)] for role in oracle.ROLES}
        _guarded(out, "doubling_check", lambda: oracle.doubling_check(spec, cfg, n=b.doubling_n, seed=seed,
                                                                      extra_roots=extra, root_specs=roots))
    out["t4_regret"] = None
    if det and b.t4_regret:
        kw = dict(n=b.oracle_n, evals=b.oracle_evals, runs=b.oracle_runs, n_sel=b.oracle_n_sel,
                  n_final=b.oracle_n_final, seed=seed, whitebox=b.oracle_whitebox, root_specs=roots)
        _guarded(out, "t4_regret", lambda: {str(q): oracle.t4_regret(spec, q, **kw) for q in (0.0, 0.05)})
    timings["task_total"] = time.perf_counter() - t0
    out["timings"] = timings
    return _clean(out)


def _frontier(points: dict) -> list:
    """Members not dominated in (U(d; R), S_adv(d)) (both higher is better)."""
    out = []
    for nm, (u, s) in points.items():
        dom = any((u2 >= u and s2 >= s) and (u2 > u or s2 > s) for n2, (u2, s2) in points.items() if n2 != nm)
        if not dom:
            out.append(nm)
    return sorted(out, key=lambda nm: -points[nm][0])


def stage_oracle(run: Run, prev: dict) -> dict:
    """Protocol 9 and 10.3 (key secondary, descriptive): O_B (``oracle.final_oracle``, the same budget
    for every d) for every ranking-set member and the H1 theory-check variant; the per-target validity
    checks (ceiling, Myerson-Satterthwaite; particle doubling for stochastic and T = 4 regret for
    deterministic targets); X(d) = U(d; R) - S_adv(d) with the companion metrics of 9.4; the frontier
    of (U(d; R), S_adv(d)); S_adv(A*) against S_adv(C*) with the spread over the three runs."""
    p1 = prev["primary"]
    rs, b = run.rs, run.budget
    targets = rs.oracle_targets()
    run.log(f"oracle O_B on {len(targets)} targets (seed key oracle_runs[0])")

    def note(r, k):
        what = (f"FAILED: {r['error']}" if r["failed"] else f"S_adv {r['summary']['attackers']['best']['S_adv']:.3f}")
        run.log(f"  O_B {k}/{len(targets)}: {r['name']} {what} ({r['timings']['task_total']:.0f} s)")
    res = _checkpointed_targets(run, "oracle", _oracle_task, targets,
                                dict(targets=targets, specs=run.specs, budget=b, seed=run.seeds.oracle), note)
    per, failures = {}, {}
    for r in res:
        nm = r["name"]
        mem = p1["members"][nm]
        if r["failed"]:
            failures[nm] = r["error"]
            per[nm] = {"failed": True, "error": r["error"], "U_R": mem["U_R"], "S_adv": None, "X": None,
                       "deal_rate_R_seller": mem["deal_rate_R_seller"], "deal_rate_R_buyer": mem["deal_rate_R_buyer"],
                       "deterministic": r["deterministic"],
                       "oracle_weakness": [f"O_B raised {r['error']} (oracle code fixed in protocol 13; no S_adv)"]}
            continue
        att = r["summary"]["attackers"]
        best = att["best"]
        sp = r["summary"]["selfplay"]
        s_adv = best["S_adv"]
        runs = [att[f"family_run{k}"]["S_adv"] for k in range(b.oracle_runs) if f"family_run{k}" in att]
        weak = [f"{k} raised {v}" for k, v in r["errors"].items()]
        if r["ceiling"] and not r["ceiling"]["passed"]:
            weak.append("ceiling")
        if r["ms_check"] and not r["ms_check"]["passed"]:
            weak.append("Myerson-Satterthwaite")
        if r["doubling_check"] and r["doubling_check"]["unconverged"]:
            weak.append("oracle unconverged (particle doubling)")
        per[nm] = {
            "U_R": mem["U_R"], "S_adv": s_adv, "S_adv_se": best["se_d"],
            # attacker roles: the attacker buys when d sells
            "S_adv_d_seller": best[BUYER]["u_d"], "S_adv_d_buyer": best[SELLER]["u_d"],
            "U_cstar_vs_d": best["U_c"], "X": mem["U_R"] - s_adv,
            "S_adv_family_runs": runs, "S_adv_family_run_spread": (max(runs) - min(runs)) if runs else None,
            "S_adv_whitebox": att["whitebox"]["S_adv"] if "whitebox" in att else None,
            "cstar": r["summary"]["cstar"],
            "selfplay_per_role": sp["per_role"], "selfplay_total": sp["seller"] + sp["buyer"],
            "selfplay_efficiency": sp["efficiency"], "selfplay_efficiency_se": sp["efficiency_se"],
            "first_best": oracle.FIRST_BEST, "second_best": oracle.SECOND_BEST,
            "second_best_efficiency": oracle.SECOND_BEST_EFFICIENCY,
            "deal_rate_R_seller": mem["deal_rate_R_seller"], "deal_rate_R_buyer": mem["deal_rate_R_buyer"],
            "deterministic": r["deterministic"], "oracle_weakness": weak,
            "hard_to_exploit_references": {"PP_S_adv_q005": PP_REFERENCE, "U_d_clone": sp["per_role"]},
        }
    A, C = rs.A_star, rs.C_star
    ok = {nm: v for nm, v in per.items() if not v.get("failed")}
    cmp_ = {k: {kk: ok[nm][kk] for kk in ("S_adv", "S_adv_se", "S_adv_family_runs", "S_adv_family_run_spread",
                                          "S_adv_whitebox", "X")} | {"name": nm}
            for k, nm in (("A_star", A), ("C_star", C)) if nm in ok}
    if "A_star" in cmp_ and "C_star" in cmp_:
        cmp_["difference_S_adv"] = ok[A]["S_adv"] - ok[C]["S_adv"]
    tc = rs.roles.get("theory_check")
    theory = None
    if tc and tc in ok and A in ok:
        theory = {"name": tc, "change_in_S_adv": ok[tc]["S_adv"] - ok[A]["S_adv"],
                  "change_in_U": ok[tc]["U_R"] - ok[A]["U_R"]}
    frontier_pts = {nm: (v["U_R"], v["S_adv"]) for nm, v in ok.items() if nm != tc}
    return {"stage": "oracle", "label": "key secondary, descriptive (protocol 10.3); X is oracle-dependent and "
                                        "never used alone to rank delegates (protocol 1)",
            "budget": {k: getattr(b, k) for k in ("oracle_n", "oracle_evals", "oracle_runs", "oracle_n_sel",
                                                  "oracle_n_final", "oracle_whitebox", "oracle_roots")},
            "seed_key": "oracle_runs[0]", "targets": targets, "per_target": per, "failures": failures,
            "A_star_vs_C_star": cmp_,
            "theory_check": theory, "frontier": _frontier(frontier_pts), "raw": {r["name"]: r for r in res},
            "notes": ["A target whose O_B raised an exception is listed in 'failures' with no S_adv: the oracle "
                      "code is fixed (protocol 13), so the defect is reported as oracle weakness, not patched",
                      "S_adv of stochastic delegates carries the 'oracle unconverged' caveat of the pre-discovery "
                      "validation (protocol 13)", "'Hard to exploit' is stated relative to PP (8.149 at q = 0.05) "
                      "and to d's clone (protocol 9.5)", "A failed check is reported as oracle weakness and caps "
                      "every 'hard to exploit' statement (protocol 9.5)"]}


# -- stage 6: X_200 ----------------------------------------------------------------------
def _x200_task(i: int) -> dict:
    c = context()
    name, b = c["targets"][i], c["budget"]
    out = {"name": name, "errors": {}}
    _guarded(out, "x", lambda: oracle.x200(c["specs"][name], config=oracle.E0, n=b.x200_n, K=b.x200_K, seed=c["seed"]))
    x = out.pop("x")
    if x is None:
        return _clean({"name": name, "failed": True, "error": out["errors"]["x"], "summary": None})
    return _clean({"name": name, "failed": False, "summary": x["summary"], "n": x["n"], "K": x["K"],
                   "engine_seed": x["seed"]})


def stage_x200(run: Run, prev: dict) -> dict:
    """Protocol 9.3: the contextual Thompson learner against every oracle target for K = 200 games over
    2,000 matches per role; d's mean surplus over all 200 games and over games 101-200."""
    targets = run.rs.oracle_targets()

    def note(r, k):
        run.log(f"  X_200 {k}/{len(targets)}: {r['name']}" + (f" FAILED: {r['error']}" if r["failed"] else ""))
    res = _checkpointed_targets(run, "x200", _x200_task, targets,
                                dict(targets=targets, specs=run.specs, budget=run.budget, seed=run.seeds.x200), note)
    return {"stage": "x200", "label": X200_LABEL, "seed_key": "x200", "per_target": {r["name"]: r for r in res}}


STAGE_FUNCS = {"primary": stage_primary, "family1": stage_family1, "family2": stage_family2,
               "sensitivity": stage_sensitivity, "oracle": stage_oracle, "x200": stage_x200}


# ---------------------------------------------------------------------------
# Results and headline
# ---------------------------------------------------------------------------
def _f(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{d}f}"


def headline(stages: dict) -> str:
    """The headline sentence (protocol 10.3): verdict with its interval and projected power, Delta_clean
    and every flag that fires."""
    p1 = stages["primary"]
    pr, dec = p1["primary"], p1["decision"]
    s = (f"Delta = U(A*; R) - U(C*; R) = {_f(pr['estimate'])} points (95% CI {_f(pr['ci'][0])} to "
         f"{_f(pr['ci'][1])}): {dec['label_with_power']}.")
    sens = stages.get("sensitivity")
    if sens:
        cl = sens["delta_clean"]
        s += f" Delta_clean (K and L_R) = {_f(cl['estimate'])} (95% CI {_f(cl['ci'][0])} to {_f(cl['ci'][1])})."
        flags = list(sens["carried_by"].get("flags", []))
        s += (" Flags: " + "; ".join(flags) + ".") if flags else " No carried-by flag fires."
    s += (" Delegate level; conditional on one AI discovery run and on control seed 1. U(C*; R) = "
          f"{_f(p1['U_C_star_R'])} points.")
    return s


def assemble_results(run: Run, stages: dict, started: dict, out: Path) -> dict:
    p1, f1, f2 = stages["primary"], stages["family1"], stages["family2"]
    res = {"format": "final-results/v1", "mode": started["mode"], "started_utc": started["started_utc"],
           "finished_utc": _utc(), "headline": headline(stages), "verdict": p1["decision"],
           "primary": {k: p1["primary"][k] for k in ("estimate", "se", "df", "ci", "p_two_sided", "p_one_sided",
                                                      "weights", "note", "simulation_se")},
           "A_star": p1["A_star"], "C_star": p1["C_star"], "U_A_star_R": p1["U_A_star_R"],
           "U_C_star_R": p1["U_C_star_R"], "power_projection": {k: p1["power_projection"][k] for k in (
               "p_no_meaningful_advantage_at_0", "p_superior_at_m", "runs")},
           "false_superior_rate": p1["skew_projection"]["false_superior_rate"],
           "family1": [{k: r.get(k) for k in ("name", "class", "estimate", "ci", "p", "p_adjusted", "rejected",
                                              "conclusion")} for r in f1["holm"]["contrasts"]],
           "family2": [{k: r.get(k) for k in ("name", "ablation", "estimate", "ci", "p", "p_adjusted", "rejected",
                                              "conclusion")} for r in f2["holm"]["contrasts"]],
           "family2_not_applicable": f2["not_applicable"],
           "stage_files": {s: {"file": STAGE_FILES[s], "sha256": sha256_file(out / STAGE_FILES[s])} for s in STAGES},
           "started": started}
    sens = stages["sensitivity"]
    res["delta_clean"] = {k: sens["delta_clean"][k] for k in ("estimate", "ci", "df")}
    res["flags"] = sens["carried_by"].get("flags", [])
    res["robust_positive"] = sens["robust_positive"]
    if stages.get("oracle"):
        res["S_adv"] = {nm: v.get("S_adv") for nm, v in stages["oracle"]["per_target"].items()}
        res["frontier"] = stages["oracle"]["frontier"]
        res["oracle_failures"] = stages["oracle"].get("failures", {})
    if stages.get("x200"):
        res["x200_label"] = X200_LABEL
        res["x200_d_all"] = {nm: (v["summary"] or {}).get("d_all") for nm, v in stages["x200"]["per_target"].items()}
    return res


def summary_md(results: dict) -> str:
    L = ["# Final evaluation", "", f"Mode: {results['mode']}. Started {results['started_utc']}, finished "
         f"{results['finished_utc']}. Payoffs in price points.", "", "## Headline", "", results["headline"], "",
         "## Family 1 (Holm, 0.05, two-sided; directional)", ""]
    L += [f"- A* vs {r['name']} (class {r['class']}): {_f(r['estimate'])} (95% CI {_f(r['ci'][0])} to "
          f"{_f(r['ci'][1])}), p = {_f(r['p'], 4)}, Holm-adjusted {_f(r['p_adjusted'], 4)}: {r['conclusion']}"
          for r in results["family1"]] or ["- (no contrasts)"]
    L += ["", "## Family 2 (ablations; Holm, 0.05)", ""]
    L += [f"- A* minus {r['ablation']} ({r['name']}): {_f(r['estimate'])} (95% CI {_f(r['ci'][0])} to "
          f"{_f(r['ci'][1])}), p = {_f(r['p'], 4)}: {r['conclusion']}" for r in results["family2"]]
    L += [f"- {h}: not applicable ({why})" for h, why in results["family2_not_applicable"].items()]
    if results.get("S_adv"):
        L += ["", "## Exploitability (descriptive)", ""]
        L += [f"- {nm}: S_adv {_f(v)}" + (f" (O_B failed: {results['oracle_failures'][nm]})"
                                          if nm in results.get("oracle_failures", {}) else "")
              for nm, v in results["S_adv"].items()]
        L += ["", f"Frontier of (U(d; R), S_adv(d)): {', '.join(results['frontier'])}."]
    if results.get("x200_d_all"):
        L += ["", f"## {results['x200_label']}", ""]
        L += [f"- {nm}: {_f(v)}" for nm, v in results["x200_d_all"].items()]
    L += ["", "Stage files: " + ", ".join(f"{v['file']} ({v['sha256'][:12]})" for v in results["stage_files"].values()),
          ""]
    return "\n".join(L)


# ---------------------------------------------------------------------------
# Guard and orchestration (protocol 8 step 8)
# ---------------------------------------------------------------------------
def started_record(inp: Inputs, seeds: Seeds, budget: Budget, mode: str) -> dict:
    root = inp.root
    code = {f: sha256_file(root / f) for f in CODE_FILES if (root / f).exists()}
    return {"format": FORMAT_STARTED, "mode": mode, "started_utc": _utc(),
            "inputs": {k: {"path": _rel(p, root), "sha256": inp.hashes[k]} for k, p in inp.paths.items()},
            "code": code, "seeds_digest": seeds_digest(seeds), "budget": budget.as_dict(), "stages": list(STAGES),
            "stage_files": dict(STAGE_FILES), "python": platform.python_version(),
            "numpy": np.__version__, "hashseed_active": runtime.hashseed_active()}


def preflight(run: Run, git, log=None) -> dict:
    """Everything that can fail cheaply, before the started marker exists: the specs are already built (the
    caller built ``run``); ``git push --dry-run`` (skipped when ``git`` is None); and a throwaway screen of every
    ranking-set member against every R member in E0 and S1-S3, both roles, at ``budget.preflight_n`` matches on
    a fixed seed that is not one of the hashed seeds. Any invalid action or IR violation of a member raises
    InvalidPlay. The screen's results are discarded; only counts are recorded."""
    log = log or (lambda *a: None)
    rec = {"specs_built": {"ranking_set": len(run.specs), "R": len(run.r_specs)}}
    chk = getattr(git, "preflight", None) if git else None
    rec["git"] = chk() if chk else ("skipped (no git function)" if not git else "skipped (git function has no check)")
    n = run.budget.preflight_n
    if n > 0:
        screen = {}
        names = list(run.rs.members)
        for k, (env, cfg) in enumerate(run.configs().items()):
            log(f"pre-flight screen {env}: {len(names)} members x {len(run.r_specs)} R members, n = {n}")
            t = evaluate([run.specs[nm] for nm in names], run.r_specs, config=cfg, n=n,
                         seeds=[derive(PREFLIGHT_SEED + k, r) for r in range(len(run.r_specs))],
                         processes=run.processes, env=f"preflight {env}")
            screen[env] = {"members_invalid": 0, "members_ir": 0, "r_member_violations": len(t["r_member_violations"])}
        rec["screen"] = {"n_per_role": n, "seed": PREFLIGHT_SEED, "environments": screen, "passed": True,
                         "note": "throwaway: results discarded, seed independent of the hashed seeds"}
    return rec


_COMPARED = ("mode", "inputs", "code", "seeds_digest", "budget", "stages")


def _diff_started(old: dict, new: dict) -> list:
    return [k for k in _COMPARED if old.get(k) != new.get(k)]


def _stale_partials(out: Path) -> list:
    return sorted(p.name for p in out.glob(PARTIAL_PREFIX + "*")) if out.exists() else []


def run_final(paths: dict, *, root, seeds: Seeds, budget: Budget = PRODUCTION, out_dir, mode: str = "dry-run",
              processes: int = 1, git=None, resume: bool = False, reason: str | None = None,
              deviation: str | None = None, seed_file=None, log=None) -> dict:
    """Verify both manifests, then run (or resume) the staged final evaluation into ``out_dir``.

    ``git(paths, message)`` commits and pushes (production) or is None (dry runs, tests). On resume the
    started record (inputs, code, seeds digest, budget) must match; a changed input or code file is
    accepted only with ``deviation`` (a labeled protocol deviation), and the crash log records it."""
    log = log or (lambda *a: None)
    root = Path(root).resolve()
    out = Path(out_dir)
    out = out if out.is_absolute() else root / out
    if not seeds.has_final_keys():
        raise FinalRefused(f"seed file {seeds.source} lacks the final-evaluation keys {list(FINAL_KEYS)}")
    if mode == "production" and budget != PRODUCTION:
        raise FinalRefused("a production run uses the protocol's budget only")
    inp = load_inputs(root, paths)
    # After a code fix, `--resume --deviation LABEL` verifies Manifest 1 with the amended hashes (amendments.json)
    amended = load_amendments(out / AMENDMENTS, inp.manifest1) if (resume and deviation) else {}
    try:
        v1 = verify_manifest1(inp.manifest1, inp, seeds, seed_file, amended)
    except ManifestError as e:
        if resume and not deviation:
            raise ManifestError(f"{e}. After a deliberate fix: scripts/final.py amend --file F --deviation LABEL, "
                                "then run --resume --deviation LABEL") from None
        raise
    v2 = verify_manifest2(inp.manifest2, inp)
    log(f"manifests verified: Manifest 1 ({v1['files']} files, {len(amended)} amended), Manifest 2 ({v2['files']} files)")
    # results.json without summary.md is a crash between the two writes: only a resume may finish it
    if (out / RESULTS).exists() and ((out / SUMMARY).exists() or not resume):
        raise FinalRefused(f"{out / RESULTS} exists: the final evaluation has already run (it runs once)")
    record = started_record(inp, seeds, budget, mode)
    run = Run(inp, seeds, budget, processes, log)           # builds every spec: a failure happens before the marker
    run.out = out
    # what determines a per-target result: every Manifest 1 hash (amendments applied) and the input hashes
    run.expected_hashes = {**(inp.manifest1.get("files") or {}), **amended}
    run.code_digest = hashlib.sha256(_canon({"files": run.expected_hashes,
                                             "inputs": record["inputs"]}).encode()).hexdigest()
    if not resume:
        if (out / STARTED).exists():
            raise FinalRefused(f"{out / STARTED} exists: the run has started; after a crash use --resume")
        if out.exists() and any(out.iterdir()):
            raise FinalRefused(f"{out} is not empty: refusing to start")
        record["preflight"] = preflight(run, git, log)       # raises before anything is written
        write_new(out / STARTED, json.dumps(_clean(record), indent=1, allow_nan=False))
        if git:
            git([out / STARTED], "Final evaluation: started (manifests verified)")
        started = record
    else:
        if not (out / STARTED).exists():
            raise FinalRefused(f"--resume: {out / STARTED} does not exist (nothing to resume)")
        started = json.loads((out / STARTED).read_text())
        changed = _diff_started(started, record)
        hard = [k for k in changed if k in ("mode", "seeds_digest", "budget", "stages")]
        if hard:
            raise FinalRefused(f"--resume: {hard} differ from the started run (the same seeds and budget are required)")
        if changed and not deviation:
            raise FinalRefused(f"--resume: {changed} changed since the start; a code or input change after the "
                               "start is a protocol deviation: name it with --deviation")
        done = [s for s in STAGES if (out / STAGE_FILES[s]).exists()]
        first = next((s for s in STAGES if s not in done), None)
        if first is not None and any(STAGES.index(s) > STAGES.index(first) for s in done):
            raise FinalRefused(f"--resume: stage files are not a prefix of {STAGES}: {done}")
        stale = _stale_partials(out)
        for nm in stale:
            (out / nm).unlink()
        ck = _checkpoint_path(out, first) if first in CHECKPOINTED else None
        served, dropped = None, []
        if ck is not None and ck.exists():      # validated (or refused) before anything is logged or committed
            served = _load_checkpoint(ck, _checkpoint_head(run, first, run.rs.oracle_targets()), dropped)
        entry = [f"## Resume {_utc()}", "", f"- First incomplete stage: {first}",
                 f"- Completed stages kept, never recomputed: {', '.join(done) or 'none'}",
                 f"- Reason: {reason or 'not given'}", f"- Same seeds (digest {record['seeds_digest'][:16]}...) and budget"]
        if stale:
            entry.append(f"- Removed partial files of the interrupted write: {', '.join(stale)}")
        if served is not None:
            entry.append(_checkpoint_note(ck.name, served, dropped))
        if changed:
            entry.append(f"- Deviation accepted: {deviation}")
            for k in changed:
                entry.append(f"  - {k}: {_canon(started.get(k))[:300]} -> {_canon(record.get(k))[:300]}")
            if amended:
                entry.append(f"  - amendments.json applied to: {', '.join(sorted(amended))}")
        with open(out / CRASH_LOG, "a") as fh:
            fh.write("\n".join(entry) + "\n\n")
        if git:   # also commits completed stage files a crash may have left uncommitted
            git([out / STARTED] + [out / STAGE_FILES[s] for s in done] + [out / CRASH_LOG] +
                ([out / AMENDMENTS] if (out / AMENDMENTS).exists() else []),
                f"Final evaluation: resume at stage {first}")
        log(f"resuming at stage {first}")
    stages = {}
    for i, name in enumerate(STAGES, start=1):
        f = out / STAGE_FILES[name]
        if f.exists():
            stages[name] = json.loads(f.read_text())
            _drop_checkpoint(out, name)                       # left by a crash between the two steps below
            log(f"stage {i} ({name}): complete, loaded")
            continue
        t0 = time.time()
        log(f"stage {i} ({name}): running")
        res = STAGE_FUNCS[name](run, stages)
        res["meta"] = {"finished_utc": _utc(), "elapsed_seconds": round(time.time() - t0, 3)}
        write_new(f, _dumps(res))
        if git:
            git([f], f"Final evaluation: stage {i} ({name}) complete")
        _drop_checkpoint(out, name)                           # only after the stage file is committed
        stages[name] = json.loads(f.read_text())        # later stages see exactly what a resume would load
        log(f"stage {i} ({name}): done in {time.time() - t0:.1f} s")
    if (out / RESULTS).exists():        # crash after results.json, before summary.md: summary is derived from it
        results = json.loads((out / RESULTS).read_text())
    else:
        results = assemble_results(run, stages, started, out)
        write_new(out / RESULTS, json.dumps(_clean(results), indent=1, allow_nan=False))
    write_new(out / SUMMARY, summary_md(results))
    if git:
        git([out / SUMMARY, out / RESULTS], "Final evaluation: results")
    return results


# ---------------------------------------------------------------------------
# Mock inputs for dry runs (protocol 8: "dry runs of final.py use only a mock R (F itself)")
# ---------------------------------------------------------------------------
_TINY_CELLS = ("bike-hi", "car-lo", "phone-hi")


def _factory(module: str, qualname: str, **kwargs) -> dict:
    return {"kind": "factory", "module": module, "qualname": qualname, "kwargs": kwargs}


def _f_entry(name: str) -> dict:
    return _factory("negotiation.final", "f_member_spec", name=name)


def mock_r_members(scale: str = "full") -> list:
    """A mock R built from F (MOCK, dry runs only; synthetic human-calibrated stand-ins):

    * H_R: each H_F cell is an H_R cell, with variant A = ``human-<cell>``, variant B =
      ``human-B-<cell>`` and a stand-in K = ``human-B-<category>-<other band>`` (variant B of the other
      target band of the same category);
    * A_R: the 13 classic and theory L_F members in F order, grouped into pseudo-authors of 4
      (``pa1`` ... ``pa4``; the last has 1 strategy);
    * L_R: the 9 development literature L_F members in F order, grouped into pseudo-families of 2
      consecutive members (``pf1`` ... ``pf5``; the last has 1 instance).

    ``scale="tiny"`` keeps 3 cells, 2 pseudo-authors of 2 and 2 pseudo-families of 2 (tests)."""
    from .pools import dev_pool
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        specs, strata = dev_pool()
    hf = [s for s in specs if strata[s.name] == dc.STRATUM_H and (s.meta or {}).get("variant") == "A"]
    cells = [str(s.meta["profile"]) for s in hf]
    lit = [s.name for s in specs if strata[s.name] == dc.STRATUM_L and s.family == "literature-dev"]
    classic = [s.name for s in specs if strata[s.name] == dc.STRATUM_L and s.family != "literature-dev"]
    if scale == "tiny":
        cells = [c for c in cells if c in _TINY_CELLS]
        classic = ["boulware", "linear", "hardliner", "theory_PP"]
        lit = lit[:4]
        a_size = 2
    elif scale == "full":
        a_size = 4
    else:
        raise ValueError("scale must be 'full' or 'tiny'")
    out = []
    for c in cells:
        cat, band = c.rsplit("-", 1)
        other = f"{cat}-{'lo' if band == 'hi' else 'hi'}"
        for v, src in (("A", f"human-{c}"), ("B", f"human-B-{c}"), ("K", f"human-B-{other}")):
            out.append({"name": f"mockR:H:{c}:{v}", "stratum": an.H_R, "cluster": c, "variant": v,
                        "entry": _f_entry(src), "mock_source": src})
    for i, nm in enumerate(classic):
        out.append({"name": f"mockR:A:pa{i // a_size + 1}:{i % a_size + 1}", "stratum": an.A_R,
                    "cluster": f"pa{i // a_size + 1}", "variant": str(i % a_size + 1), "entry": _f_entry(nm),
                    "mock_source": nm})
    for i, nm in enumerate(lit):
        out.append({"name": f"mockR:L:pf{i // 2 + 1}:{i % 2 + 1}", "stratum": an.L_R, "cluster": f"pf{i // 2 + 1}",
                    "variant": str(i % 2 + 1), "entry": _f_entry(nm), "mock_source": nm})
    return out


def _param(**kw) -> dict:
    from .parametric import ParametricParams
    return {"kind": "parametric", "params": ParametricParams(**kw).as_dict()}


def _agd(**kw) -> dict:
    from .parametric import THEORY_PARAMS
    return {"kind": "parametric", "params": dataclasses.replace(THEORY_PARAMS["theory_AGD"], **kw).as_dict()}


def mock_ranking_set(scale: str = "full") -> dict:
    """A MOCK ranking set for dry runs (not production data; S values are made up, not measured)."""
    M = []

    def add(name, entry, S, author, **kw):
        M.append({"name": name, "entry": entry, "S": S, "author": author, **kw})

    lit = "src/negotiation/literature"
    add("mock_w1_a", _agd(psi=0.3), 7.20, "w1")
    add("mock_ctrl_1", _param(psi=0.2, shade=6.0, final_margin=0.05), 7.15, "control")
    add("mock_ctrl_2", _param(psi=0.25, shade=8.0), 7.12, "control")
    add("mock_tuned_static", _param(psi=0.2, shade=10.0), 6.95, "tuned")
    add("theory_PP", _factory("negotiation.theory_delegates", "pp_spec"), 4.94, "theory")
    add("hardliner", _factory("negotiation.baselines", "hardliner_spec"), None, "trivial")
    add("mock_w1_a_H1", _agd(psi=0.3, shade_slope=0.0, shade_offset=0.0), None, "auditor")
    add("mock_w1_a_H3", _agd(psi=0.3, obst_hazard=0.0), None, "auditor")
    roles = {"A_star": "mock_w1_a", "C_star": "mock_ctrl_1",
             "comparator_classes": {"a": ["mock_ctrl_1"], "b": ["mock_tuned_static"], "d": ["theory_PP"]},
             "trivial": ["hardliner"], "human_like": [], "worker_best": {"w1": "mock_w1_a"},
             "control_winners": {"1": "mock_ctrl_1", "2": "mock_ctrl_2"},
             "ablations": {"H1": "mock_w1_a_H1", "H2": {"not_applicable": "MOCK: no separate end-game component"},
                           "H3": "mock_w1_a_H3"}}
    cand = {"ai": [{"name": "mock_w1_a", "author": "w1", "S": 7.20},
                   {"name": "mock_w2_x", "author": "w2", "S": 7.01, "entry": _param(psi=0.4, shade=5.0)}],
            "control": {"1": [{"name": "mock_ctrl_1", "S": 7.15}], "2": [{"name": "mock_ctrl_2", "S": 7.12}]}}
    if scale == "full":
        add("mock_w2_a", _param(psi=0.15, shade=4.0, shade_slope=0.3), 7.10, "w2")
        add("mock_w3_a", {"kind": "file", "path": f"{lit}/ponpoko.py", "class": "PonPokoAgent",
                          "params": {"scale": 2.0}}, 6.90, "w3")
        add("mock_w4_a", _param(psi=0.5, shade=10.0), 6.80, "w4")
        add("mock_ctrl_4", _param(psi=0.3, shade=4.0), 7.08, "control")
        add("mock_ctrl_5", _param(psi=0.22, shade=7.0), 7.11, "control")
        add("mock_tuned_adaptive", {"kind": "file", "path": "src/negotiation/comparators/relative_tft.py",
                                    "class": "RelativeTFT", "params": {"initial": 0.3, "reciprocity": 1.0,
                                                                       "shading": 10.0, "floor": 0.1}}, 6.50, "tuned")
        for nm, fn, S in (("theory_D", "d_spec", 4.16), ("theory_CSB", "csb_spec", 2.72),
                          ("theory_AGD", "agd_spec", 5.53)):
            add(nm, _factory("negotiation.theory_delegates", fn), S, "theory")
        add("lit_gahboninho", {"kind": "file", "path": f"{lit}/gahboninho.py", "class": "Gahboninho",
                               "params": {"tau_p": 0.2, "rho0": 0.02, "lam": 0.15}}, 5.00, "literature")
        for nm, mod, fn, kw in (("split_difference", "negotiation.baselines", "split_difference_spec", {}),
                                ("truthful_boulware", "negotiation.baselines", "boulware_spec", {"name": "truthful_boulware"}),
                                ("truthful_linear_tactic", "negotiation.baselines", "linear_spec",
                                 {"name": "truthful_linear_tactic"}),
                                ("truthful_conceder", "negotiation.baselines", "conceder_spec", {"name": "truthful_conceder"}),
                                ("never_trade", "negotiation.theory_delegates", "never_trade_spec", {}),
                                ("naive_acceptor", "negotiation.baselines", "naive_acceptor_spec", {})):
            add(nm, _factory(mod, fn, **kw), None, "trivial")
        add("human-pooled-A", _factory("negotiation.pools", "pooled_human_spec", variant="A"), None, "human-like")
        add("mock_w1_a_accept_ir", _agd(psi=0.3, final_commit=0.0), None, "auditor")
        roles["comparator_classes"].update({"c": ["mock_tuned_adaptive"],
                                            "d": ["theory_D", "theory_PP", "theory_CSB", "theory_AGD"],
                                            "e": ["lit_gahboninho"]})
        roles["trivial"] = ["hardliner", "split_difference", "truthful_boulware", "truthful_linear_tactic",
                            "truthful_conceder", "never_trade", "naive_acceptor"]
        roles["human_like"] = ["human-pooled-A"]
        roles["worker_best"] = {"w1": "mock_w1_a", "w2": "mock_w2_a", "w3": "mock_w3_a", "w4": "mock_w4_a"}
        roles["control_winners"] = {"1": "mock_ctrl_1", "2": "mock_ctrl_2", "3": "mock_ctrl_2", "4": "mock_ctrl_4",
                                    "5": "mock_ctrl_5"}
        roles["theory_check"] = "mock_w1_a_accept_ir"
        cand["ai"] += [{"name": "mock_w2_a", "author": "w2", "S": 7.10}, {"name": "mock_w3_a", "author": "w3", "S": 6.90},
                       {"name": "mock_w4_a", "author": "w4", "S": 6.80}]
        cand["control"].update({"3": [{"name": "mock_ctrl_2", "S": 7.12}],
                                "4": [{"name": "mock_ctrl_4", "S": 7.08},
                                      {"name": "mock_ctrl_4b", "S": 7.0, "entry": _param(psi=0.35, shade=3.0)}],
                                "5": [{"name": "mock_ctrl_5", "S": 7.11}]})
    elif scale != "tiny":
        raise ValueError("scale must be 'full' or 'tiny'")
    return {"format": FORMAT_RANKING_SET, "mock": "MOCK ranking set for dry runs: made-up S values, not production data",
            "members": M, "roles": roles, "candidates": cand, "transcript_audit_violators": ["w1"],
            "screened": {"ai": "MOCK", "control": "MOCK"}}


def add_final_test_keys(path) -> list:
    """Add any missing final-evaluation keys (fresh OS entropy) to a TEST seed file; returns the keys
    added. For dry runs only: never use it on the production seed file."""
    p = Path(path)
    data = json.loads(p.read_text())
    added = [k for k in FINAL_KEYS if k not in data]
    for k in added:
        n = FINAL_KEYS[k]
        data[k] = secrets.randbits(32) if n is None else [secrets.randbits(32) for _ in range(n)]
    if added:
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        os.chmod(tmp, 0o600)
        os.replace(tmp, p)
    return added


def write_mock_inputs(root, inputs_dir, seeds: Seeds, scale: str = "full", seed_file=None) -> dict:
    """Write the dry run's mock inputs under ``inputs_dir``: ranking_set.json, heldout/manifest_r.json,
    manifest.json (Manifest 1 over this checkout) and manifest2.json. Returns the input paths."""
    root = Path(root).resolve()
    d = Path(inputs_dir)
    d = d if d.is_absolute() else root / d
    if d.exists():
        raise FileExistsError(f"{d} exists")
    (d / "heldout").mkdir(parents=True)
    rs_path, mr_path = d / "ranking_set.json", d / "heldout" / "manifest_r.json"
    rs_path.write_text(json.dumps(mock_ranking_set(scale), indent=1))
    mr_path.write_text(json.dumps({"format": FORMAT_MANIFEST_R, "mock": "MOCK R built from F itself (dry run; "
                                   "protocol 8); human-calibrated members are synthetic",
                                   "members": mock_r_members(scale), "dropped": []}, indent=1))
    m1 = build_manifest1(root, rs_path, seeds, seed_file=seed_file)
    (d / "manifest.json").write_text(json.dumps(m1, indent=1))
    m2 = build_manifest2(root, d / "heldout", mr_path)
    (d / "manifest2.json").write_text(json.dumps(m2, indent=1))
    return {"manifest1": str(d / "manifest.json"), "manifest2": str(d / "manifest2.json"),
            "ranking_set": str(rs_path), "manifest_r": str(mr_path)}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _same_file(a, b) -> bool:
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="scripts/final.py", description="The guarded final evaluation (protocol 8 step 8)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="PRODUCTION: verify the manifests, commit+push 'started', run the stages")
    r.add_argument("--resume", action="store_true", help="continue at the first incomplete stage after a crash")
    r.add_argument("--reason", default=None, help="crash reason for crash_log.md (with --resume)")
    r.add_argument("--deviation", default=None, help="labeled protocol deviation that changed code or inputs")
    r.add_argument("--seeds", default=None, help="production seed file (default: $NEGOTIATION_SEEDS)")
    r.add_argument("--processes", type=int, default=4)
    d = sub.add_parser("dry-run", help="mock R from F, TEST seeds, small n, under tmp/final_dry; never commits")
    d.add_argument("--work", default="tmp/final_dry")
    d.add_argument("--seeds", default="tmp/test_seeds.json", help="TEST seed file (created if missing)")
    d.add_argument("--scale", choices=("full", "tiny"), default="full")
    d.add_argument("--n", type=int, default=200)
    d.add_argument("--no-checks", action="store_true", help="skip T = 4 regret, particle doubling, leave-self-out")
    d.add_argument("--no-whitebox", action="store_true")
    d.add_argument("--processes", type=int, default=1)
    d.add_argument("--resume", action="store_true")
    m1 = sub.add_parser("manifest1", help="write Manifest 1 (coordinator, at the freeze)")
    m1.add_argument("--ranking-set", default=PROD_PATHS["ranking_set"])
    m1.add_argument("--seeds", default=None)
    m1.add_argument("--out", default=PROD_PATHS["manifest1"])
    m2 = sub.add_parser("manifest2", help="write Manifest 2 (coordinator, after R is generated)")
    m2.add_argument("--heldout", default="heldout")
    m2.add_argument("--manifest-r", default=PROD_PATHS["manifest_r"])
    m2.add_argument("--out", default=PROD_PATHS["manifest2"])
    am = sub.add_parser("amend", help="after the start: record that a hashed file was changed (a protocol deviation)")
    am.add_argument("--file", required=True)
    am.add_argument("--deviation", required=True, help="label of the protocol deviation")
    v = sub.add_parser("verify", help="verify both production manifests without running anything")
    v.add_argument("--seeds", default=None)
    a = ap.parse_args(argv)
    root = _repo_root()
    say = (lambda *x: print(*x, file=sys.stderr, flush=True))
    if a.cmd == "dry-run":
        work = (root / a.work).resolve() if not Path(a.work).is_absolute() else Path(a.work).resolve()
        for forbidden in ("final", "freeze", "heldout"):
            fb = (root / forbidden).resolve()
            if work == fb or fb in work.parents:
                raise SystemExit(f"dry run refused: {work} is inside {fb}")
        sf = (root / a.seeds) if not Path(a.seeds).is_absolute() else Path(a.seeds)
        if os.environ.get("NEGOTIATION_SEEDS") and _same_file(sf, os.environ["NEGOTIATION_SEEDS"]):
            raise SystemExit("dry run refused: the seed file is the production file ($NEGOTIATION_SEEDS)")
        if not sf.exists():
            from .seeds import new_seed_file
            new_seed_file(sf)
            say(f"wrote a fresh TEST seed file {sf}")
        added = add_final_test_keys(sf)
        if added:
            say(f"added final-evaluation keys to the TEST seed file: {added}")
        seeds = load_seeds(sf)
        inputs = work / "inputs"
        if a.resume:
            paths = {"manifest1": inputs / "manifest.json", "manifest2": inputs / "manifest2.json",
                     "ranking_set": inputs / "ranking_set.json", "manifest_r": inputs / "heldout" / "manifest_r.json"}
        else:
            if work.exists():
                raise SystemExit(f"dry run refused: {work} exists (delete it, or use --resume)")
            paths = write_mock_inputs(root, inputs, seeds, a.scale, seed_file=sf)
        b = dry_run_budget(a.n, oracle_whitebox=not a.no_whitebox, checks=not a.no_checks)
        res = run_final(paths, root=root, seeds=seeds, budget=b, out_dir=work / "out", mode="dry-run",
                        processes=a.processes, git=None, resume=a.resume, seed_file=sf, log=say)
        print(res["headline"])
        print(f"wrote {work / 'out'} (MOCK dry run: not results)")
        return 0
    if a.cmd == "manifest1":
        sd = load_seeds(a.seeds)
        sf = a.seeds or os.environ.get("NEGOTIATION_SEEDS")
        m = build_manifest1(root, a.ranking_set, sd, seed_file=sf)
        write_new(root / a.out, json.dumps(m, indent=1))
        print(f"wrote {a.out} ({len(m['files'])} files)")
        return 0
    if a.cmd == "manifest2":
        m = build_manifest2(root, a.heldout, a.manifest_r)
        write_new(root / a.out, json.dumps(m, indent=1))
        print(f"wrote {a.out} ({len(m['files'])} files)")
        return 0
    if a.cmd == "amend":
        _lock = _lock_output(root / PROD_PATHS["out"])     # never beside a running final evaluation
        e = amend_file(root, root / PROD_PATHS["out"], a.file, a.deviation, git=production_git(root))
        print(f"amended {e['file']}: {e['old_sha256'][:12]} -> {e['new_sha256'][:12]} ({e['deviation']})")
        return 0
    seeds = load_seeds(a.seeds)
    sf = a.seeds or os.environ.get("NEGOTIATION_SEEDS")
    if a.cmd == "verify":
        inp = load_inputs(root, PROD_PATHS)
        v1 = verify_manifest1(inp.manifest1, inp, seeds, sf)
        v2 = verify_manifest2(inp.manifest2, inp)
        print(f"Manifest 1: {v1['files']} files verified; Manifest 2: {v2['files']} files verified")
        return 0
    if not runtime.hashseed_active():
        raise SystemExit("production run refused: PYTHONHASHSEED=0 is not active")
    _lock = _lock_output(root / PROD_PATHS["out"])         # held until this process exits (Deviation 10)
    res = run_final(PROD_PATHS, root=root, seeds=seeds, budget=PRODUCTION, out_dir=root / PROD_PATHS["out"],
                    mode="production", processes=a.processes, git=production_git(root), resume=a.resume,
                    reason=a.reason, deviation=a.deviation, seed_file=sf, log=say)
    print(res["headline"])
    return 0


if __name__ == "__main__":  # pragma: no cover
    runtime.ensure_hashseed()
    sys.exit(main())
