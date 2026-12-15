"""Coordinator-only: prepare the iteration-2 held-out pool R2 (protocol v2 sections 4 and 8; design section 2).

This file holds NO sealed content. It reads the sealed inputs at run time from ``.sealed/iter2/`` (the salt, the
L split, the authors' personas and prompt templates, the specifications of the new L families, and
``d017_rescale.json``, the coordinator's list of D-017 rescalings) and writes everything under
``.sealed/iter2/heldout/`` (not committed). Run from the repository root with ``PYTHONPATH=src``::

    python scripts/coordinator/iter2_setup_heldout.py c_draws                 # 1. C_heldout_variants.json
    python scripts/coordinator/iter2_setup_heldout.py l_existing --processes 4  # 2. iteration-1 L families in R2
    python scripts/coordinator/iter2_setup_heldout.py sandboxes               # 2-3. implementer_L, author_q01..q10
    python scripts/coordinator/iter2_setup_heldout.py precheck --processes 4  # C_R and H_R in E2 (cached for 4.)
    python scripts/coordinator/iter2_setup_heldout.py assemble --processes 4  # 4. after the agents deliver
    python scripts/coordinator/iter2_setup_heldout.py assemble --processes 4 --final   # drop what still fails

Outputs (``OUT`` = ``.sealed/iter2/heldout``):
- ``OUT/C_heldout_variants.json``: 12 families x 2 held-out draws, ``tactics.variants(family, "heldout", salt)``;
  a draw behaviourally identical (``pools.behavior_hash`` in E2) to an F2 dev variant is redrawn from the stream
  of ``salt + ":C:" + family + ":k"``, k = 2, 3, ... (protocol 4), variant by variant.
- ``OUT/r2/``: the mirror of ``iter2/heldout/`` (copied there at the reveal): ``L_R/<family>/`` (iteration-1
  families, D-017 applied; the new families after ``assemble``), ``A_R/qNN/``, ``manifest_r2.json``
  (``heldout2-manifest-r2/v1``; entry paths are repository-relative as they will be after the copy) and
  ``eligibility_r2.json``.
- ``OUT/L_existing.json``: the iteration-1 L families in R2, their D-017 checks and their E2 eligibility.
- ``OUT/implementer_L/`` and ``OUT/author_qNN/``: the isolated sandboxes, and ``OUT/sandboxes.json`` (file hashes,
  prompt hashes). ``--work DIR`` builds the sandboxes elsewhere (recommended: outside the repository, so that the
  agents inherit neither the repository's CLAUDE.md nor its git history).

Nothing here commits, pushes or launches agents.
"""
from __future__ import annotations

import argparse
import ast
import dataclasses
import hashlib
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import setup_heldout as S1                      # noqa: E402  (iteration 1's kit builder: firewall edits, scans)

KIT_ID = "author-kit/e2-v1"
AUTHOR_BUDGET = 5_000_000
N_AUTHORS = 10
N_PER_AUTHOR = 4
FORMAT_MANIFEST_R2 = "heldout2-manifest-r2/v1"
MIN_CLUSTERS = {"C_R": 10, "L_R": 8, "A_R": 8, "H_R": 10}        # protocol v2 4
REQ_FILE = ("static_scan", "opponent_value_independence", "seed_independence", "validity_ir", "determinism",
            "subprocess_isolation", "speed")
REQ_PACKAGE = ("validity_ir", "determinism", "seed_independence", "speed")
PKG_COPIED = ("core.py", "strategy_utils.py", "baselines.py", "engine.py", "runtime.py")
TOP_LINKS = ("core.py", "strategy_utils.py", "baselines.py")
# Words that would tell an author or implementer about the project's pools or league (generated text only).
FORBIDDEN = S1.KIT_FORBIDDEN + ("league", "f2", "r2", "island", "attacker", "held out", "iteration")
ISOLATION = S1.ISOLATION_SENTENCES
TOOL_BAN = ("Do not use web fetch or web search, `gh`, `git clone`, `git fetch`, `git pull` or any other git "
            "command that contacts a remote, or any GitHub tool, and do not read anything outside your working "
            "directory.")


class SetupError(RuntimeError):
    pass


def default_sealed() -> Path:
    """``.sealed/iter2`` of this checkout, else of the main checkout (when run from a git worktree)."""
    here = ROOT / ".sealed" / "iter2"
    if here.is_dir():
        return here
    import subprocess
    try:
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT,
                                capture_output=True, text=True, check=True).stdout.strip()
        return Path(common).parent / ".sealed" / "iter2"
    except (OSError, subprocess.CalledProcessError):
        return here


# ---------------------------------------------------------------------------
# Paths, hashes, sealed inputs
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class Paths:
    root: Path = ROOT
    sealed: Path | None = None
    out: Path | None = None
    work: Path | None = None
    strict: bool = True          # verify the sealed inputs against protocol v2 section 10

    def __post_init__(self):
        self.root = Path(self.root).resolve()
        self.sealed = Path(self.sealed).resolve() if self.sealed else default_sealed()
        self.out = Path(self.out).resolve() if self.out else self.sealed / "heldout"
        self.work = Path(self.work).resolve() if self.work else self.out

    @property
    def r2(self) -> Path:
        return self.out / "r2"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p) -> str:
    return sha256_bytes(Path(p).read_bytes())


def canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path, obj) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str) + "\n")
    os.replace(tmp, path)
    return path


def protocol_hashes(root: Path) -> dict:
    """The SHA-256 values of protocol v2 section 10, by item."""
    text = (root / "research" / "protocol_v2.md").read_text()
    sec = S1.md_section(text, "Sealed materials", level=2)
    out = {}
    for label, h in re.findall(r"^\|\s*([^|]+?)\s*\|\s*`([0-9a-f]{64})`\s*\|", sec, re.M):
        low = label.lower()
        key = ("salt" if "salt" in low else "families" if "family list" in low else
               "authors" if "authors" in low else "specs" if "specifications" in low else
               "seeds" if "seeds" in low else None)
        if key:
            out[key] = h
    return out


def _check(P: Paths, key: str, got: str, what: str) -> None:
    if not P.strict:
        return
    exp = protocol_hashes(P.root).get(key)
    if exp is None or got != exp:
        raise SetupError(f"{what}: SHA-256 {got[:12]}... does not match protocol v2 section 10 ({(exp or '?')[:12]}...)")


def load_salt(P: Paths) -> str:
    salt = (P.sealed / "split_salt.txt").read_text().strip()
    if not salt:
        raise SetupError("empty salt")
    _check(P, "salt", sha256_bytes(salt.encode()), "split_salt.txt")
    return salt


def load_split(P: Paths) -> dict:
    """L_split.json, verified (strict): the family list hash and the split recomputed from the salt."""
    split = json.loads((P.sealed / "L_split.json").read_text())
    if P.strict:
        fams = json.loads((P.sealed / "L_families.json").read_text())["families"]
        _check(P, "families", sha256_bytes(json.dumps(sorted(fams)).encode()), "L_families.json")
        salt = load_salt(P)
        order = sorted(fams, key=lambda f: hashlib.sha256((salt + ":" + f).encode()).hexdigest())
        if order != split["order"] or split["R2"] != order[1::2] or sorted(split["F2"]) != sorted(order[0::2]):
            raise SetupError("L_split.json does not match the split recomputed from the salt")
    if len(split["R2"]) != 12:
        raise SetupError(f"expected 12 R2 families, found {len(split['R2'])}")
    return split


def load_text(P: Paths, name: str, key: str) -> str:
    raw = (P.sealed / name).read_bytes()
    _check(P, key, sha256_bytes(raw), name)
    return raw.decode("utf-8")


# ---------------------------------------------------------------------------
# Eligibility (E2), run in parallel
# ---------------------------------------------------------------------------
def default_checker(target: dict, level: str = "full") -> dict:
    """``negotiation.firewall_e2`` on one target: ``{"kind": "file", "path", "class", "params"}`` or
    ``{"kind": "entry", "entry", "name"}`` (factory/file entry built as the final evaluation builds it).
    ``package`` True: the required set of trusted and package code (validity_ir, determinism,
    seed_independence, speed)."""
    from negotiation import firewall_e2
    from negotiation.core import StrategySpec
    pkg = bool(target.get("package"))
    if target["kind"] == "file":
        tgt, cls, params = target["path"], target.get("class"), target.get("params") or {}
    else:
        from negotiation import final as F1
        spec = F1.build_spec(target["name"], target["entry"], "heldout-r2", ROOT)
        if pkg:
            spec = StrategySpec(spec.name, spec.factory, spec.family,
                                {k: v for k, v in (spec.meta or {}).items() if k != "source"})
        tgt, cls, params = spec, None, None
    rep = firewall_e2.check_strategy_e2(tgt, cls, params, level=level)
    ok, failed = firewall_e2.passed_required(rep, package_code=pkg, level=level)
    return {"passed": bool(ok), "failed": list(failed),
            "checks": {c.name: {"passed": c.passed, "skipped": c.skipped,
                                "summary": c.details[0] if c.details else ""} for c in rep.checks}}


def _check_task(i):
    from negotiation.parallel import context
    c = context()
    name, target = c["targets"][i]
    t0 = time.time()
    try:
        r = c["checker"](target, c["level"])
    except Exception as e:                       # a crash is a failure, reported
        r = {"passed": False, "failed": ["load"], "checks": {}, "error": f"{type(e).__name__}: {e}"}
    r.update(name=name, seconds=round(time.time() - t0, 1))
    return r


def target_key(target: dict, level: str) -> str:
    t = dict(target)
    if t["kind"] == "file":
        t["sha256"] = sha256_file(t["path"])
        t.pop("path")
    return sha256_bytes(canon({"t": t, "level": level}).encode())


def run_checks(targets: list, level: str, processes: int, checker=None, cache_path: Path | None = None) -> dict:
    """{name: result} for [(name, target)], reusing cached results of identical targets (same file hash)."""
    from negotiation.parallel import fork_map
    cache = json.loads(cache_path.read_text()) if cache_path and cache_path.exists() else {}
    keys = {name: target_key(t, level) for name, t in targets}
    todo = [i for i, (name, _) in enumerate(targets) if keys[name] not in cache]
    print(f"eligibility ({level}): {len(targets) - len(todo)} cached, {len(todo)} to check", flush=True)

    def keep(r):
        cache[keys[r["name"]]] = r
        if cache_path:
            write_json(cache_path, cache)
        print(f"  {r['name']}: {'PASS' if r['passed'] else 'FAIL ' + ','.join(r['failed'])} ({r['seconds']} s)",
              flush=True)
    fork_map(_check_task, todo, {"targets": targets, "level": level, "checker": checker or default_checker},
             processes, chunksize=1, consume=keep)
    return {name: dict(cache[keys[name]], name=name) for name, _ in targets}


# ---------------------------------------------------------------------------
# Step 1: C held-out draws
# ---------------------------------------------------------------------------
def draw_with_key(family: str, key: str) -> list:
    """The draws of ``negotiation.tactics.variants`` from the stream of ``key`` (that function's rule)."""
    import math
    from negotiation import tactics
    cls = tactics.CLASSES[family]
    rng = np.random.default_rng(int(hashlib.sha256(key.encode()).hexdigest(), 16) % 2 ** 63)
    out = []
    for _ in range(tactics.N_VARIANTS):
        params = {}
        for name, lo, hi, kind in cls.PARAMS:
            if kind == "int":
                params[name] = int(rng.integers(lo, hi + 1))
            elif kind == "float":
                params[name] = round(float(rng.uniform(lo, hi)), 3)
            elif kind == "log":
                params[name] = round(float(math.exp(rng.uniform(math.log(lo), math.log(hi)))), 3)
            elif kind == "choice":
                params[name] = lo[int(rng.integers(len(lo)))]
            else:
                raise SetupError(f"unknown parameter kind {kind}")
        out.append(params)
    return out


def c_hash(family: str, params: dict) -> str:
    from negotiation import pools, tactics
    from negotiation.e2 import E2
    return pools.behavior_hash(tactics.tactic_spec(family, "probe", **params), configs=[E2])


def c_draws(P: Paths, families=None, hasher=c_hash, max_redraws: int = 50) -> dict:
    from negotiation import tactics
    salt = load_salt(P)
    fams = list(families or tactics.FAMILIES)
    dev = {f: [p for _, p in tactics.variants(f, "dev")] for f in fams}
    dev_hashes = {hasher(f, p): f"{f}_dev{i + 1}" for f in fams for i, p in enumerate(dev[f])}
    out = {}
    for f in fams:
        base = salt + ":C:" + f
        first = draw_with_key(f, base)
        if first != [p for _, p in tactics.variants(f, "heldout", salt)]:
            raise SetupError(f"{f}: the draw rule differs from negotiation.tactics.variants")
        vs = []
        for i in range(tactics.N_VARIANTS):
            tried, k, params = [], 1, first[i]
            while True:
                h = hasher(f, params)
                if h not in dev_hashes:
                    break
                tried.append({"suffix": "" if k == 1 else f":{k}", "params": params, "identical_to": dev_hashes[h]})
                k += 1
                if k > max_redraws:
                    raise SetupError(f"{f} variant {i + 1}: no distinct draw in {max_redraws} streams")
                params = draw_with_key(f, f"{base}:{k}")[i]
            vs.append({"name": f"{f}_heldout{i + 1}", "params": params, "stream_suffix": "" if k == 1 else f":{k}",
                       "behavior_hash_E2": h, "redrawn": tried})
        out[f] = {"plain_name": tactics.PLAIN_NAMES[f], "variants": vs}
    src = Path(tactics.__file__).with_name("families.py")
    doc = {"format": "iter2-C-heldout/v1", "created_utc": utc(),
           "rule": "tactics.variants(family, 'heldout', salt); a draw behaviourally identical (pools.behavior_hash, "
                   "E2 probe battery) to an F2 dev variant is replaced by the same variant of the stream of "
                   "salt + ':C:' + family + ':k', k = 2, 3, ... (protocol v2 section 4)",
           "source": "src/negotiation/tactics/families.py", "source_sha256": sha256_file(src),
           "families": out, "n_redrawn": sum(len(v["redrawn"]) > 0 for d in out.values() for v in d["variants"])}
    write_json(P.out / "C_heldout_variants.json", doc)
    return doc


# ---------------------------------------------------------------------------
# Step 2: iteration-1 L families in R2 (D-017 applied), and which are new
# ---------------------------------------------------------------------------
def iteration1_l_sources(root: Path) -> dict:
    """{family id: [(variant, entry with a repository-relative path)]} of iteration 1's 17 families."""
    from negotiation import literature
    src = {}
    for _fam, (mod, cls, p1, p2) in literature.DEV_FAMILIES.items():
        path = f"src/negotiation/literature/{mod}.py"
        src[mod] = [("1", {"kind": "file", "path": path, "class": cls, "params": dict(p1)}),
                    ("2", {"kind": "file", "path": path, "class": cls, "params": dict(p2)})]
    man = json.loads((root / "heldout" / "manifest_r.json").read_text())
    for m in man["members"]:
        if m["stratum"] == "L_R":
            e = m["entry"]
            src.setdefault(m["cluster"], []).append(
                (str(m["variant"]), {"kind": "file", "path": e["path"], "class": e.get("class"),
                                     "params": dict(e.get("params") or {})}))
    return {k: sorted(v, key=lambda x: x[0]) for k, v in src.items()}


def _find_family(fam: str, sources: dict):
    for k in (fam, fam.replace("-", "_"), fam.replace("_", "-")):
        if k in sources:
            return sources[k]
    return None


def apply_patches(text: str, patches: list, what: str) -> str:
    for old, new in patches:
        c = text.count(old)
        if c != 1:
            raise SetupError(f"{what}: D-017 patch text occurs {c} times (need exactly 1): {old.strip()[:60]!r}")
        text = text.replace(old, new)
    return text


def _logs_hash(path, cls, params, cfg) -> str:
    from negotiation import firewall, pools
    spec = firewall.load_strategy(str(path), cls, params)
    return pools.behavior_hash(spec, configs=[cfg])


def l_existing(P: Paths, processes: int = 1, level: str = "full", checker=None) -> dict:
    from negotiation.discovery_config import e0_config
    from negotiation.e2 import E2
    split = load_split(P)
    sources = iteration1_l_sources(P.root)
    d017 = json.loads((P.sealed / "d017_rescale.json").read_text())["families"] \
        if (P.sealed / "d017_rescale.json").exists() else {}
    fams, new, targets = {}, [], []
    for fam in split["R2"]:
        members = _find_family(fam, sources)
        if members is None:
            new.append(fam)
            continue
        patches = (d017.get(fam) or {}).get("patches") or {}
        dest_dir = P.r2 / "L_R" / fam
        dest_dir.mkdir(parents=True, exist_ok=True)
        rec = {"rescaled": bool(patches), "reason": (d017.get(fam) or {}).get("reason"), "members": [],
               "d017_checks": []}
        written = {}
        for variant, e in members:
            src = P.root / e["path"]
            dest = dest_dir / src.name
            if e["path"] not in written:
                text = src.read_text()
                if e["path"] in patches:
                    text = apply_patches(text, patches[e["path"]], e["path"])
                dest.write_text(text)
                written[e["path"]] = dest
            rel = "iter2/heldout/" + dest.relative_to(P.r2).as_posix()
            entry = {"kind": "file", "path": rel, "class": e["class"], "params": e["params"],
                     "source_sha256": sha256_file(dest)}
            name = f"lr2-{fam}-{variant}"
            rec["members"].append({"name": name, "variant": variant, "entry": entry, "source": e["path"],
                                   "source_sha256_iteration1": sha256_file(src)})
            targets.append((name, {"kind": "file", "path": str(dest), "class": e["class"], "params": e["params"]}))
            if e["path"] in patches:      # D-017: E0 action logs unchanged, E2 changed
                h0 = (_logs_hash(src, e["class"], e["params"], e0_config()),
                      _logs_hash(dest, e["class"], e["params"], e0_config()))
                h2 = (_logs_hash(src, e["class"], e["params"], E2), _logs_hash(dest, e["class"], e["params"], E2))
                chk = {"member": name, "E0_unchanged": h0[0] == h0[1], "E2_changed": h2[0] != h2[1]}
                rec["d017_checks"].append(chk)
                if not chk["E0_unchanged"]:
                    raise SetupError(f"{name}: the D-017 patch changes E0 behaviour")
        unused = set(patches) - set(written)
        if unused:
            raise SetupError(f"{fam}: D-017 patches for files that are not members: {sorted(unused)}")
        fams[fam] = rec
    if len(new) != 3:
        print(f"note: {len(new)} new families (expected 3)", flush=True)
    elig = run_checks(targets, level, processes, checker, P.out / "eligibility_cache.json")
    for rec in fams.values():
        for m in rec["members"]:
            r = elig[m["name"]]
            m["eligibility"] = {"level": level, "passed": r["passed"], "failed": r["failed"]}
    doc = {"format": "iter2-L-existing/v1", "created_utc": utc(), "families": fams, "new_families": new,
           "rescaled": sorted(f for f, r in fams.items() if r["rescaled"]),
           "all_passed": all(m["eligibility"]["passed"] for r in fams.values() for m in r["members"])}
    write_json(P.out / "L_existing.json", doc)
    return doc


# ---------------------------------------------------------------------------
# Step 3: sandboxes (author kit for E2; implementer kit)
# ---------------------------------------------------------------------------
_E2_CONFIGS = '''def production_configs() -> list:
    """The game E2, the only environment of this kit."""
    from negotiation.e2 import E2
    return [E2]
'''
E2_KW = dict(T=10, q=0.0, K=1, claims_enabled=False, value_mode="ordered", name="E2")
KIT_E2 = '''"""The game E2 (see RULES.md): two distinct values on the grid 0.5, 1.5, ..., 99.5 (the buyer gets the higher
one), five rounds (T = 10 offer turns), no breakdown risk, one game per match, no claims."""
from .core import EnvConfig

__all__ = ["E2"]

E2 = EnvConfig(T=10, q=0.0, K=1, claims_enabled=False, value_mode="ordered", name="E2")
'''
KIT_INIT = '''"""A minimal, self-contained copy of the ``negotiation`` package for this directory: the game contract
(``core.py``), the strategy helpers (``strategy_utils.py``), the engine, the classic baselines, the game E2
(``e2.py``), the eligibility checker (``firewall.py``, ``firewall_e2.py``){HARNESS}. See RULES.md."""
__version__ = "0.2.0"
KIT = "{KIT_ID}"
'''
KIT_FIREWALL_E2 = '''"""Eligibility check in the game E2 (RULES.md): every check of ``negotiation.firewall`` (static scan,
opponent-value independence, seed independence, validity and individual rationality, determinism, clean
subprocesses, speed), with E2 as the only game, against the probes and the 9 classic baselines, plus self-play.

    python -m negotiation.firewall_e2 submit/my_strategy.py [--class NAME] [--params JSON] [--level full|quick]

``full``: n = 2,000 per opponent per role, speed and determinism at n = 10,000, subprocess check on (about a
minute). ``quick``: n = 256, no production size, no subprocess check. The check plays games but reports no
payoffs; it is not an evaluation.
"""
from __future__ import annotations

import argparse
import json
import sys

from negotiation import firewall, runtime
from negotiation.e2 import E2

REQUIRED = ("static_scan", "opponent_value_independence", "seed_independence", "validity_ir",
            "determinism", "subprocess_isolation", "speed")


def check_strategy_e2(target, class_name=None, params=None, *, level: str = "full", **kw):
    if level not in ("full", "quick"):
        raise ValueError("level must be 'full' or 'quick'")
    base = firewall.dev_pool_specs()
    battery = firewall.default_opponents(include_baselines=False) + base
    args = dict(configs=[E2], opponents=battery, production_config=E2, speed_opponent=base[0])
    if level == "full":
        args.update(n=2000, production_sizes=(10_000,), production_opponents=base)
    else:
        args.update(n=256, production_sizes=(), subprocess_check=False)
    args.update(kw)
    return firewall.check_strategy(target, class_name, params, **args)


def passed_required(report, level: str = "full") -> tuple:
    if any(c.name == "load" for c in report.checks):
        return False, ["load"]
    req = set(REQUIRED) - ({"subprocess_isolation"} if level == "quick" else set())
    failed = [c.name for c in report.checks if c.name in req and (not c.passed or c.skipped)]
    return not failed, failed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.firewall_e2")
    ap.add_argument("path")
    ap.add_argument("--class", dest="class_name")
    ap.add_argument("--params", default="{}")
    ap.add_argument("--level", choices=("full", "quick"), default="full")
    a = ap.parse_args(argv)
    rep = check_strategy_e2(a.path, a.class_name, json.loads(a.params), level=a.level)
    ok, failed = passed_required(rep, level=a.level)
    print(rep.format())
    print(f"E2 eligibility ({a.level}): {'PASS' if ok else 'FAIL ' + ', '.join(failed)}")
    return 0 if ok else 1


if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())
'''
HARNESS_EDITS = (     # (iteration-1 kit text, E2 kit text); no E0 or old budget may remain
    ("2,000,000", "5,000,000"), ("2_000_000", "5_000_000"), ("2000000", "5000000"),
    ('"E0"', '"E2"'), ("environment E0", "game E2"), ("default E0", "default E2"),
    ("--env E0", "--env E2"),
    ("'E0', 'S1_q0', 'S2_q10' or 'S3_double_scale' ('S1'... also work)", "'E2' (the only game of this kit)"),
    ("E0 (default), S1_q0, S2_q10 or S3_double_scale", "E2 (the only game)"),
    ("with ``PYTHONPATH=src``", "with ``PYTHONPATH=src`` (see RULES.md)"),
)
CLAUDE_MD = """# CLAUDE.md ({role})

You are a {ROLE} in a study of haggling strategies. Your only guidance is `PROMPT.md` and `RULES.md` in this
directory. Any other CLAUDE.md instructions you may have been given (for example a read-first list of
research files, or a checkpoint, commit or merge workflow) do NOT apply to you.

- Work only inside this directory, and read nothing outside it. Keep every file you create, including
  temporary scripts and outputs, here (for example in `tmp/`); do not use a shared scratch directory.
- {TOOLS}
- Never run `pip install`. Run Python from this directory with `PYTHONPATH=src`.
{EXTRA}"""


def _rules_core(root: Path) -> list:
    """Sections 1, 2 and 5 of docs/RULES_E2.md (the game, the observations, writing a strategy)."""
    text = (root / "docs" / "RULES_E2.md").read_text()
    out = []
    for kw, title in (("The game E2", "The game E2"), ("What a strategy sees", "What a strategy sees"),
                      ("Writing a strategy", "Writing a strategy")):
        sec = S1.md_section(text, kw, level=2)
        out.append((title, S1.section_body(sec).strip()))
    return out


def rules_md(root: Path, kind: str, family_ids=()) -> str:
    secs = _rules_core(root)
    if kind == "author":
        secs.append(("Your files and tools", f"""- `core.py`, `strategy_utils.py` and `baselines.py` (links into `src/negotiation/`): the strategy
  contract, its helpers and the classic baseline strategies, which you may study and test against.
- `src/negotiation/`: the package: also the engine, the game E2 (`e2.py`), the eligibility checker
  (`firewall.py`, `firewall_e2.py`) and your harness (`harness.py`). Do not edit `src/`,
  `harness_config.json` or `ledger.jsonl`.
- `submit/`: your 4 strategy files go here. Without `submit/submission.json`, every `.py` file in
  `submit/` is one strategy, in file-name order. To use a class with parameters, list them:
  `{{"strategies": [{{"file": "a.py", "class": "Name", "params": {{"k": 1}}}}]}}`.
- `tmp/`: your scratch files.

Run every command from this directory with `PYTHONPATH=src`:

```bash
PYTHONPATH=src python -m negotiation.firewall_e2 submit/my_strategy.py --level full   # eligibility (about a minute)
PYTHONPATH=src python -m negotiation.harness evaluate submit/my_strategy.py            # the 9 baselines, both roles
PYTHONPATH=src python -m negotiation.harness evaluate submit/my_strategy.py --opponents boulware,hardliner --n 5000 --seed 7
PYTHONPATH=src python -m negotiation.harness status                                    # games used and remaining
```

From Python (a script in this directory or in `tmp/`, run with `PYTHONPATH=src`):

```python
from negotiation.harness import author_harness, Candidate
h = author_harness()
r = h.evaluate("submit/my_strategy.py")             # or Candidate(path, "ClassName", {{"k": 1}})
r.results["overall"]["mean"]                        # mean own surplus per game (price points), both roles
r.results["per_opponent"]["boulware"]["as_buyer"]   # mean, se, deal_rate, opp_mean, ...
```

**The harness.** It plays only the 9 behaviorally distinct classic baselines (boulware, linear, conceder,
hardliner, split_difference, tft_absolute, tft_relative, naive_acceptor, bluffer_limit), in game E2. One
evaluation plays `n` matches per opponent in each role (default 2,000) on one seed and costs
`n` x opponents x 2 games. Your budget is **{AUTHOR_BUDGET:,} games** in total, recorded in `ledger.jsonl`; an
exact repeat is free, and an evaluation that would exceed the budget is refused before it runs. A strategy that
fails the static scan is refused; one that makes an invalid or individually irrational move has its games
charged and its results withheld. Run simulated games only through this harness (the eligibility check is the
one exception; it reports no payoffs)."""))
    else:
        ids = "\n".join(f"  - `{f}`" for f in family_ids)
        secs.append(("Your files and tools", f"""- `core.py` and `strategy_utils.py` (links into `src/negotiation/`): the strategy contract and its helpers.
- `SPECS.md`: the families you implement.
- `src/negotiation/`: the package: also the engine, classic baselines used by the checker, the game E2
  (`e2.py`) and the eligibility checker (`firewall.py`, `firewall_e2.py`). Do not edit `src/`.
- `submit/`: your files, one directory per family of SPECS.md, named by these ids (in the order of SPECS.md):
{ids}
  with exactly two files each, `<id>_1.py` (instance 1) and `<id>_2.py` (instance 2). Each file defines one
  `Strategy` subclass whose constructor defaults are that instance's parameters.
- `tmp/`: your scratch files.

Run the eligibility check on every file, from this directory:

```bash
PYTHONPATH=src python -m negotiation.firewall_e2 submit/<id>/<id>_1.py --level full
```

There is no evaluation harness: do not simulate games other than through the eligibility check."""))
    secs.append(("Conduct", "- Work only inside this directory; never read, list or search anything outside it.\n"
                            "- " + TOOL_BAN + "\n- Never try to infer or use an opponent's private value, identity "
                            "or code; a strategy sees only what section 2 lists."))
    head = "# Rules (game E2)\n\nThese rules bind every strategy you write.\n"
    return head + "".join(f"\n## {i}. {t}\n\n{b}\n" for i, (t, b) in enumerate(secs, 1))


def parse_authors(text: str) -> tuple:
    """(personas {n: text}, author template, implementer template) from the sealed authors file."""
    psec = S1.md_section(text, "Personas", level=2)
    personas, cur, buf = {}, None, []
    for line in S1.section_body(psec).splitlines():
        m = re.match(r'^Q(\d+)\.\s*[^:"]+:\s*"(.*)$', line.strip())
        if m:
            if cur is not None:
                personas[cur] = " ".join(buf)
            cur, buf = int(m.group(1)), [m.group(2).strip()]
        elif cur is not None and line.strip():
            buf.append(line.strip())
    if cur is not None:
        personas[cur] = " ".join(buf)
    for k, v in personas.items():
        if not v.endswith('"'):
            raise SetupError(f"persona Q{k}: unterminated quote")
        personas[k] = v[:-1].strip()

    def tmpl(kw):
        return S1.section_body(S1.md_section(text, kw, level=2)).strip("\n")
    return personas, tmpl("Author prompt"), tmpl("implementer prompt")


def render(template: str, values: dict) -> str:
    out = template
    for k, v in values.items():
        if "{" + k + "}" not in out:
            raise SetupError(f"placeholder {{{k}}} missing from the template")
        out = out.replace("{" + k + "}", v)
    left = re.findall(r"\{[A-Z][A-Z0-9_]*\}", out)
    if left:
        raise SetupError(f"unfilled placeholders {left}")
    return out


def kit_firewall_e2_source(root: Path) -> str:
    """The kit's firewall: iteration 1's kit edits, with E2 as the only production config; AST-identical to
    the project's firewall outside the four replaced hooks."""
    edits = [(o, _E2_CONFIGS if o == S1._OLD_CONFIGS else n) for o, n in S1.FIREWALL_EDITS]
    frozen = (root / "src" / "negotiation" / "firewall.py").read_text()
    out = frozen
    for old, new in edits:
        if out.count(old) != 1:
            raise SetupError(f"firewall.py: kit edit not applicable: {old.strip()[:60]!r}")
        out = out.replace(old, new)
    out = S1.KIT_FIREWALL_HEADER + out
    d0, o0 = S1._top_level(frozen)
    d1, o1 = S1._top_level(out)
    changed = sorted(n for n in d0 if d0.get(n) != d1.get(n))
    if set(d0) != set(d1) or set(changed) != set(S1.KIT_REPLACED) or o0 != o1:
        raise SetupError(f"the kit firewall differs beyond {S1.KIT_REPLACED}: {changed}")
    return out


def kit_harness_source() -> str:
    src = (S1.KIT_TEMPLATE / "src" / "negotiation" / "harness.py").read_text()
    for old, new in HARNESS_EDITS:
        src = src.replace(old, new)
    if re.search(r"\bE0\b|2,000,000|S1_q0", src):
        raise SetupError("kit harness still mentions E0 or the old budget")
    return src


def forbidden(text: str, extra=()) -> list:
    low = text.lower()
    hits = []
    for w in FORBIDDEN + tuple(extra):
        w = w.lower()
        tail = r"(?![a-z0-9_])" if ("_" in w or len(w) <= 5) else ""
        if re.search(rf"(?<![a-z0-9_]){re.escape(w)}{tail}", low):
            hits.append(w)
    return hits


def r2_names(split: dict, specs_text: str | None = None) -> tuple:
    """Spellings of every R2 family name (ids with - / _ / space), plus the spec headings of new families."""
    out = set()
    for f in split["R2"]:
        for s in (f, f.replace("-", "_"), f.replace("_", "-"), f.replace("-", " ").replace("_", " ")):
            out.add(s.lower())
    if specs_text:
        out.update(h.strip().lower() for h in re.findall(r"^###\s+(.+)$", specs_text, re.M))
    return tuple(sorted(out))


def build_sandbox(P: Paths, dest: Path, kind: str, prompt: str, spec_text: str | None = None,
                  family_ids=(), scan_names=()) -> dict:
    """One sandbox (``kind`` 'author' or 'implementer') at ``dest``, which must not exist."""
    from negotiation import e2 as E2mod
    from negotiation import firewall as fw
    from negotiation.core import EnvConfig
    if dest.exists():
        raise SetupError(f"{dest} exists; a sandbox is never overwritten (remove it by hand to rebuild)")
    if dataclasses.asdict(EnvConfig(**E2_KW)) != dataclasses.asdict(E2mod.E2):
        raise SetupError("the kit's E2 differs from negotiation.e2.E2")
    tmp = dest.with_name(f".{dest.name}.building")
    if tmp.exists():
        shutil.rmtree(tmp)
    pkg = tmp / "src" / "negotiation"
    pkg.mkdir(parents=True)
    srcpkg = P.root / "src" / "negotiation"
    for f in PKG_COPIED:
        shutil.copyfile(srcpkg / f, pkg / f)
    gen = {"src/negotiation/e2.py": KIT_E2,
           "src/negotiation/firewall.py": kit_firewall_e2_source(P.root),
           "src/negotiation/firewall_e2.py": KIT_FIREWALL_E2,
           "src/negotiation/__init__.py": KIT_INIT.replace("{KIT_ID}", KIT_ID).replace(
               "{HARNESS}", " and the development harness (``harness.py``)" if kind == "author" else ""),
           "RULES.md": rules_md(P.root, kind, family_ids)}
    role = "strategy author" if kind == "author" else "strategy implementer"
    tools = ("Do not use web fetch or web search, `gh`, `git clone`, `git fetch`, `git pull` or any other git "
             "command that contacts a remote, or any GitHub tool.")
    extra = ("- Run every simulated game through your harness (`python -m negotiation.harness`); never call the "
             "engine directly.\n" if kind == "author" else "")
    gen["CLAUDE.md"] = CLAUDE_MD.format(role=role, ROLE=role.upper(), TOOLS=tools, EXTRA=extra)
    if kind == "author":
        gen["src/negotiation/harness.py"] = kit_harness_source()
        gen["harness_config.json"] = json.dumps(
            {"defaults": {"env": "E2", "n": 2000, "seed": 1},
             "workers": {dest.name: {"budget_games": AUTHOR_BUDGET, "ledger": "ledger.jsonl", "pool": "baselines"}}},
            indent=1) + "\n"
    for rel, text in gen.items():
        bad = forbidden(text) if rel != "src/negotiation/firewall.py" else S1.forbidden_words(text)
        if bad:
            raise SetupError(f"{dest.name}/{rel} mentions {bad}")
        (tmp / rel).write_text(text, encoding="utf-8")
    if spec_text is not None:
        (tmp / "SPECS.md").write_text(spec_text, encoding="utf-8")
    (tmp / "PROMPT.md").write_text(prompt, encoding="utf-8")
    for f in (TOP_LINKS if kind == "author" else TOP_LINKS[:2]):
        (tmp / f).symlink_to(f"src/negotiation/{f}")
    (tmp / "submit").mkdir()
    (tmp / "tmp").mkdir()
    for link, target in S1.KIT_LINKS.items():
        (tmp / link).symlink_to(target, target_is_directory=True)
    if fw.ALLOWED_ROOTS is None:          # pragma: no cover
        raise SetupError("firewall has no ALLOWED_ROOTS")
    files = {p.relative_to(tmp).as_posix(): sha256_file(p) for p in sorted(tmp.rglob("*"))
             if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts}
    if scan_names:                       # no R2 family name anywhere in an author's sandbox
        for rel in files:
            hits = [n for n in scan_names if re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])",
                                                       (tmp / rel).read_text(errors="ignore").lower())]
            if hits:
                raise SetupError(f"{dest.name}/{rel} names a held-out family")
    os.rename(tmp, dest)
    return {"kind": kind, "kit_id": KIT_ID, "path": str(dest), "files": files,
            "budget_games": AUTHOR_BUDGET if kind == "author" else 0}


def sandboxes(P: Paths, only=None) -> dict:
    split = load_split(P)
    authors_text = load_text(P, "heldout_authors_iter2.md", "authors")
    specs = load_text(P, "SPECS_R2_new.md", "specs")
    personas, t_author, t_impl = parse_authors(authors_text)
    if sorted(personas) != list(range(1, N_AUTHORS + 1)):
        raise SetupError(f"expected personas Q1..Q{N_AUTHORS}, found {sorted(personas)}")
    state_path = P.out / "sandboxes.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {"format": "iter2-sandboxes/v1",
                                                                             "agents": {}}
    state["authors_file_sha256"] = sha256_bytes(authors_text.encode())
    names = r2_names(split, specs)
    jobs = [("implementer_L", "implementer", None)] + [(f"author_q{i:02d}", "author", i) for i in range(1, 11)]
    new_ids = None
    for agent, kind, q in jobs:
        if only and agent not in only:
            continue
        dest = P.work / agent
        if not only and agent in state["agents"] and Path(state["agents"][agent]["path"]) == dest and dest.exists():
            print(f"{agent}: exists, kept ({dest})", flush=True)       # resume after an interrupted run
            continue
        if kind == "implementer":
            if new_ids is None:
                lx = json.loads((P.out / "L_existing.json").read_text()) if (P.out / "L_existing.json").exists() \
                    else None
                new_ids = lx["new_families"] if lx else [f for f in split["R2"] if
                                                         _find_family(f, iteration1_l_sources(P.root)) is None]
                heads = re.findall(r"^###\s+(.+)$", specs, re.M)
                order = []
                for h in heads:                    # ids in the order of SPECS.md
                    hn = re.sub(r"[^a-z0-9]", "", h.lower())
                    m = [f for f in new_ids if hn.startswith(re.sub(r"[^a-z0-9]", "", f.lower()))]
                    if len(m) != 1:
                        raise SetupError(f"cannot match spec heading {h!r} to one new family id")
                    order.append(m[0])
                if sorted(order) != sorted(new_ids):
                    raise SetupError("the spec headings do not cover the new families")
                new_ids = order
            verbatim = render(t_impl, {"WORKDIR": str(dest)})
        else:
            verbatim = render(t_author, {"PERSONA": personas[q], "AUTHOR_ID": f"q{q:02d}", "WORKDIR": str(dest)})
        prompt = verbatim + "\n\n" + ISOLATION + "\n\n" + TOOL_BAN + "\n"
        rec = build_sandbox(P, dest, kind, prompt, spec_text=specs if kind == "implementer" else None,
                            family_ids=new_ids or (), scan_names=names if kind == "author" else ())
        rec.update(verbatim_prompt_sha256=sha256_bytes(verbatim.encode()), prompt_md_sha256=sha256_bytes(prompt.encode()),
                   created_utc=utc(), family_ids=list(new_ids) if kind == "implementer" else None)
        state["agents"][agent] = rec
        write_json(state_path, state)
        print(f"{agent}: {dest}", flush=True)
    return state


# ---------------------------------------------------------------------------
# Step 4: assemble R2 (after the agents finish)
# ---------------------------------------------------------------------------
def read_submission(submit: Path) -> list:
    """[(file Path, class, params)] of a submit directory (submission.json, else *.py in name order)."""
    sj = submit / "submission.json"
    if sj.exists():
        rows = json.loads(sj.read_text())["strategies"]
        return [(submit / r["file"], r.get("class"), dict(r.get("params") or {})) for r in rows]
    return [(p, None, {}) for p in sorted(submit.glob("*.py"))]


def ledger_used(path: Path) -> int:
    if not path.exists():
        return 0
    used = 0
    for line in path.read_text().splitlines():
        try:
            used += int(json.loads(line).get("games_charged", 0))
        except (ValueError, AttributeError):
            pass
    return used


def integrity(rec: dict) -> list:
    """Kit files changed since the build (src/, configs, rules, prompt)."""
    base = Path(rec["path"])
    return sorted(rel for rel, h in rec["files"].items()
                  if (rel.startswith("src/") or rel.endswith(".json") or rel.endswith(".md"))
                  and (not (base / rel).is_file() or sha256_file(base / rel) != h))


def _copy_member(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and sha256_file(dest) != sha256_file(src):
        raise SetupError(f"{dest} exists with other content; remove it to re-collect")
    shutil.copyfile(src, dest)
    return dest


def c_members(cvar: dict) -> list:
    """(name, stratum, cluster, variant, entry, target, package) rows of C_R (trusted tactics code)."""
    rows = []
    for fam, d in cvar["families"].items():
        for i, v in enumerate(d["variants"], 1):
            e = {"kind": "factory", "module": "negotiation.tactics", "qualname": "tactic_spec",
                 "kwargs": {"family": fam, "name": v["name"], **v["params"]}}
            rows.append((f"cr-{fam}-{i}", "C_R", fam, i, e, {"kind": "entry", "entry": e, "name": f"cr-{fam}-{i}"},
                         True))
    return rows


def h_members(manifest_r1: Path) -> list:
    """Rows of H_R: iteration 1's heldout/H_R members, entries unchanged (package code: v1 policy for H)."""
    man1 = json.loads(Path(manifest_r1).read_text())
    return [(m["name"], "H_R", m["cluster"], m["variant"], m["entry"],
             {"kind": "entry", "entry": m["entry"], "name": m["name"]}, True)
            for m in man1["members"] if m["stratum"] == "H_R"]


def precheck(P: Paths, processes: int = 1, level: str = "full", checker=None) -> dict:
    """E2 eligibility of the members that exist before the agents deliver (C_R and H_R); the results are cached
    for ``assemble``."""
    cvar = json.loads((P.out / "C_heldout_variants.json").read_text())
    rows = c_members(cvar) + h_members(P.root / "heldout" / "manifest_r.json")
    res = run_checks([(r[0], dict(r[5], package=r[6])) for r in rows], level, processes, checker,
                     P.out / "eligibility_cache.json")
    return {"n": len(res), "failing": sorted(n for n, r in res.items() if not r["passed"])}


def assemble(P: Paths, processes: int = 1, level: str = "full", final: bool = False, checker=None,
             h_source: Path | None = None) -> dict:
    split = load_split(P)
    state = json.loads((P.out / "sandboxes.json").read_text())
    cvar = json.loads((P.out / "C_heldout_variants.json").read_text())
    lx = json.loads((P.out / "L_existing.json").read_text())
    members, problems, targets = [], [], []

    def add(name, stratum, cluster, variant, entry, target, package=False):
        members.append({"name": name, "stratum": stratum, "cluster": cluster, "variant": str(variant),
                        "entry": entry})
        targets.append((name, dict(target, package=package)))

    for row in c_members(cvar):                             # C_R
        add(*row)
    impl = state["agents"].get("implementer_L")
    for fam in split["R2"]:                                 # L_R
        if fam in lx["families"]:
            for m in lx["families"][fam]["members"]:
                e = m["entry"]
                add(m["name"], "L_R", fam, m["variant"], e,
                    {"kind": "file", "path": str(P.r2 / e["path"][len("iter2/heldout/"):]), "class": e["class"],
                     "params": e["params"]})
            continue
        sub = Path(impl["path"]) / "submit" / fam if impl else None
        files = sorted(sub.glob("*.py")) if sub and sub.is_dir() else []
        want = [f"{fam}_1.py", f"{fam}_2.py"]
        if [p.name for p in files] != want:
            problems.append({"cluster": fam, "stratum": "L_R", "problem": f"expected {want}, found "
                                                                         f"{[p.name for p in files]}"})
            continue
        for i, src in enumerate(files, 1):
            dest = _copy_member(src, P.r2 / "L_R" / fam / src.name)
            e = {"kind": "file", "path": f"iter2/heldout/L_R/{fam}/{src.name}", "class": None, "params": {},
                 "source_sha256": sha256_file(dest)}
            add(f"lr2-{fam}-{i}", "L_R", fam, i, e, {"kind": "file", "path": str(dest), "class": None, "params": {}})
    for q in range(1, N_AUTHORS + 1):                       # A_R
        agent, cl = f"author_q{q:02d}", f"q{q:02d}"
        rec = state["agents"].get(agent)
        if rec is None:
            problems.append({"cluster": cl, "stratum": "A_R", "problem": "no sandbox"})
            continue
        base = Path(rec["path"])
        changed = integrity(rec)
        used = ledger_used(base / "ledger.jsonl")
        if changed:
            problems.append({"cluster": cl, "stratum": "A_R", "problem": f"kit files changed: {changed}"})
        if used > rec["budget_games"]:
            problems.append({"cluster": cl, "stratum": "A_R", "problem": f"ledger {used:,} > budget"})
        subs = read_submission(base / "submit") if (base / "submit").is_dir() else []
        if len(subs) != N_PER_AUTHOR or not all(p.is_file() for p, _, _ in subs):
            problems.append({"cluster": cl, "stratum": "A_R",
                             "problem": f"expected {N_PER_AUTHOR} strategy files, found {len(subs)}"})
            continue
        for i, (src, cls, params) in enumerate(subs, 1):
            dest = _copy_member(src, P.r2 / "A_R" / cl / src.name)
            e = {"kind": "file", "path": f"iter2/heldout/A_R/{cl}/{src.name}", "class": cls, "params": params,
                 "source_sha256": sha256_file(dest)}
            add(f"ar-{cl}-{i}", "A_R", cl, i, e, {"kind": "file", "path": str(dest), "class": cls, "params": params})
    for row in h_members(h_source or P.root / "heldout" / "manifest_r.json"):   # H_R
        add(*row)
    elig = run_checks(targets, level, processes, checker, P.out / "eligibility_cache.json")
    failing = [n for n, r in elig.items() if not r["passed"]]
    dropped = []
    if final:
        dropped = [{"name": n, "reason": "E2 eligibility failed: " + ", ".join(elig[n]["failed"])} for n in failing]
        members = [m for m in members if m["name"] not in failing]
    clusters = {s: sorted({m["cluster"] for m in members if m["stratum"] == s}) for s in MIN_CLUSTERS}
    under = {s: len(c) for s, c in clusters.items() if len(c) < MIN_CLUSTERS[s]}
    report = {"created_utc": utc(), "level": level, "final": final, "n_members": len(members),
              "clusters": {s: len(c) for s, c in clusters.items()}, "underpowered": under,
              "failing": failing, "problems": problems, "dropped": dropped}
    P.r2.mkdir(parents=True, exist_ok=True)
    write_json(P.r2 / "eligibility_r2.json", {"level": level, "results": elig})
    shutil.copyfile(P.out / "C_heldout_variants.json", P.r2 / "C_heldout_variants.json")
    if (failing or problems) and not final:
        write_json(P.out / "assemble_report.json", report)
        report["written"] = None
        return report
    man = {"format": FORMAT_MANIFEST_R2, "created_utc": utc(), "members": members, "dropped": dropped,
           "notes": "R2 of iteration 2 (protocol v2 4): C_R draws, L_R (iteration-1 families with D-017, and the "
                    "new families from the isolated implementer), A_R (10 isolated authors x 4), H_R (iteration 1's "
                    "heldout/H_R, synthetic, not people). Paths are repository-relative after copying r2/ to "
                    "iter2/heldout/." + (f" Problems logged: {problems}" if problems else "")}
    from negotiation import final2
    final2.parse_manifest_r2(man)                           # the final evaluation's own format check
    write_json(P.r2 / "manifest_r2.json", man)
    report["written"] = str(P.r2 / "manifest_r2.json")
    write_json(P.out / "assemble_report.json", report)
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="iter2_setup_heldout.py", description=__doc__.split("\n")[0])
    ap.add_argument("--sealed", default=None, help="default: .sealed/iter2 (of the main checkout from a worktree)")
    ap.add_argument("--out", default=None, help="default: <sealed>/heldout")
    ap.add_argument("--work", default=None, help="where sandboxes are built (default: --out)")
    ap.add_argument("--no-hash-check", action="store_true", help="skip the protocol-hash checks (tests only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("c_draws")
    for nm in ("l_existing", "precheck", "assemble"):
        p = sub.add_parser(nm)
        p.add_argument("--processes", type=int, default=4)
        p.add_argument("--level", choices=("full", "quick"), default="full")
        if nm == "assemble":
            p.add_argument("--final", action="store_true", help="drop failing members (after repairs)")
    sb = sub.add_parser("sandboxes")
    sb.add_argument("--only", default=None, help="comma-separated agent names")
    a = ap.parse_args(argv)
    os.environ.setdefault("PYTHONHASHSEED", "0")
    P = Paths(ROOT, a.sealed, a.out, a.work, strict=not a.no_hash_check)
    if a.cmd == "c_draws":
        d = c_draws(P)
        print(f"C_heldout_variants.json: {len(d['families'])} families; {d['n_redrawn']} variants redrawn")
    elif a.cmd == "l_existing":
        d = l_existing(P, a.processes, a.level)
        print(f"L_existing.json: {len(d['families'])} families; rescaled {d['rescaled']}; new {d['new_families']}; "
              f"all passed: {d['all_passed']}")
        return 0 if d["all_passed"] else 1
    elif a.cmd == "precheck":
        r = precheck(P, a.processes, a.level)
        print(f"C_R and H_R: {r['n']} members checked; failing {r['failing']}")
        return 0 if not r["failing"] else 1
    elif a.cmd == "sandboxes":
        sandboxes(P, a.only.split(",") if a.only else None)
    else:
        r = assemble(P, a.processes, a.level, a.final)
        print(json.dumps({k: r[k] for k in ("n_members", "clusters", "underpowered", "failing", "problems",
                                            "written")}, indent=1))
        return 0 if r["written"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
