"""The iteration-2 guarded final evaluation (research/iteration2_design.md section 7; protocol v2).

One guarded process, run once (``scripts/final2.py run --seeds PATH``), reusing iteration 1's machinery
(:mod:`negotiation.final`: atomic never-overwrite writes, the started marker and guard, git per stage, the
per-target checkpoints and fork-per-target map of Deviation 10, the output lock, the crash log, amendments):

* **Inputs** (formats in ``docs/final2_evaluation.md``): ``iter2/freeze/manifest.json``,
  ``iter2/freeze/ranking_set.json``, ``iter2/heldout/manifest_r2.json``, ``iter2/freeze/manifest2.json`` and
  the sealed iteration-2 seed file (by argument). Output: ``iter2/final2/``.
* **Game and unit.** E2 (``negotiation.e2``); every payoff is a share of the pie (%), 100 x U / E[v - c].
* **Stages** (each a file plus a commit; stages 1, 3, 4 and 5 checkpoint per target):
  1. ``primary``: U(d; R2) of every ranking-set member (both roles, n = 20,000 per role per R2 member,
     common random numbers per R2 member), deal, walk, efficiency and agreement-round statistics; Delta =
     U(A*) - U(C*) by the stratified cluster-level t (strata C_R, L_R, A_R, H_R at 1/4; negotiation.analysis2); the decision with m = 3.0;
     the power and skew projections from F2 stand-ins.
  2. ``family1``: Holm over A* against the best member of each non-AI class other than C*'s; the 10%-rule
     ratio with delta-method and Fieller intervals.
  3. ``exploitability``: ``oracle_lite`` per target; S_adv, X, companion metrics, the (U, S_adv) frontier.
  4. ``learning``: every generation's island leaders on R2 (U only, n = 5,000; descriptive).
  5. ``population``: the meta-game over the ranking set (Nash, replicator), the hardest-opponents table, the
     A*/C* stratum and cluster tables, and stratum variation against exploitability.
  6. ``sensitivity``: bootstrap, leave-one-cluster-out, Dirichlet, Delta without H, A*_I vs A*_II, the
     ablations and the distilled A* against A*.
* ``results.json``, ``summary.md`` and the headline close the run.

Dry runs (``scripts/final2.py dry-run``) use MOCK inputs: a mock R2 built from F2 members (``pools2`` when
it exists, else iteration 1's development pool mapped onto the four strata), a mock ranking set, a MOCK
oracle when ``oracle_lite`` is absent, and a TEST seed file. They never touch production paths.
"""
from __future__ import annotations

import argparse
import dataclasses
import functools
import hashlib
import inspect
import json
import math
import os
import platform
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import analysis as an
from . import analysis2 as an2
from . import final as F1
from . import metagame as mg
from . import runtime
from .arena import _clean
from .core import BUYER, SELLER, StrategySpec
from .e2 import E2, expected_pie, points_from_share
from .engine import END_WALK_BUYER, END_WALK_SELLER, InvalidPlay, play_matches
from .parallel import context, fork_map
from .seeds import derive

ManifestError, FinalRefused, write_new, sha256_file = F1.ManifestError, F1.FinalRefused, F1.write_new, F1.sha256_file

FORMAT_RANKING_SET = "final2-ranking-set/v1"
FORMAT_MANIFEST_R2 = "heldout2-manifest-r2/v1"
FORMAT_MANIFEST1 = "final2-manifest-1/v1"
FORMAT_MANIFEST2 = "final2-manifest-2/v1"
FORMAT_STARTED = "final2-started/v1"
FORMAT_RESULTS = "final2-results/v1"
PROD_PATHS = {"manifest1": "iter2/freeze/manifest.json", "manifest2": "iter2/freeze/manifest2.json",
              "ranking_set": "iter2/freeze/ranking_set.json", "manifest_r2": "iter2/heldout/manifest_r2.json",
              "out": "iter2/final2"}
FORBIDDEN_DRY = ("iter2/final2", "iter2/freeze", "iter2/heldout", "final", "freeze", "heldout", ".sealed")
STAGES = ("primary", "family1", "exploitability", "learning", "population", "sensitivity")
STAGE_FILES = {s: f"stage{i}_{s}.json" for i, s in enumerate(STAGES, 1)}
CHECKPOINTED = ("primary", "exploitability", "learning", "population")
STARTED, RESULTS, SUMMARY, CRASH_LOG, AMENDMENTS = ("started.json", "results.json", "summary.md", "crash_log.md",
                                                     "amendments.json")
CHECKPOINT_FORMAT = "final2-target-checkpoint/v1"

STRATA, WEIGHTS, WEIGHTS_NO_H, MARGIN = an2.STRATA, an2.STRATUM_WEIGHTS, an2.WEIGHTS_NO_H, an2.MARGIN   # m = 3.0
TEN_PCT = 0.10
RATIO_BRACKET = (-0.5, 2.0)        # root-finding bracket of the 10%-rule ratio interval (protocol v2 6.3)
RATIO_GRID_STEP = 0.001
TEN_LABELS = {1: "AI adds >= 10%", -1: "AI adds < 10%: use the simple strategy, and the AI strategy only online "
              "or for important deals", 0: "inconclusive"}
NON_AI_CLASSES = ("control", "pocket", "theory", "published", "tactics")
CLASSES = ("ai",) + NON_AI_CLASSES + ("derived",)
MIN_CLUSTERS = {"C_R": 10, "L_R": 10, "A_R": 8, "H_R": 10}    # flag only ("underpowered"); about 80% of the plan
SEED_KEYS = ("final_primary", "final_family1", "final_oracle_select", "final_oracle_reeval", "final_learning",
             "final_population", "final_sensitivity", "final_bootstrap")
ALL_SEED_KEYS = tuple(json.loads((Path(__file__).resolve().parents[2] / "iter2/seeds_public.json").read_text())["keys"]) \
    if (Path(__file__).resolve().parents[2] / "iter2/seeds_public.json").exists() else SEED_KEYS
PROTOCOL_FILE = "research/protocol_v2.md"
HASHED_DIRS = ("src/negotiation", "data/models", "iter2/pools")
CONFIG_FILES = ("pyproject.toml", "requirements.txt", "requirements-lock.txt")
CODE_FILES = ("scripts/final2.py", "docs/final2_evaluation.md")
PREFLIGHT_SEED = 20_261_217        # fixed, NOT a hashed seed: the pre-flight screen's results are discarded
F2_TAG, META_TAG = 900_001, 0      # derive(final_primary, F2_TAG, j); derive(final_population, META_TAG, i, j)
LABEL = ("Delta = U(A*; R2) - U(C*; R2) in share points of the pie: strategy level, paired per R2 member with "
         "common random numbers; conditional on one league run and one control run")


# ---------------------------------------------------------------------------
# Budget and seeds
# ---------------------------------------------------------------------------
@dataclasses.dataclass(frozen=True)
class Budget:
    n_primary: int = 20_000          # per role per R2 member (stage 1)
    n_f2: int = 20_000               # A*, C* against F2 (projection stand-ins)
    n_learning: int = 5_000          # stage 4
    n_meta: int = 10_000             # per ordered pair (stage 5)
    preflight_n: int = 200
    behaviour_n: int = 200           # leave-self-out probe: matches per role per F2 probe
    search_runs: int = 3             # oracle_lite (design 6)
    search_evals: int = 1_500
    search_n: int = 2_000
    reeval_n: int = 50_000
    time_cap_s: int = 2_700
    whitebox: bool = True
    bootstrap_B: int = an.BOOTSTRAP_REPLICATES
    dirichlet_draws: int = an.DIRICHLET_DRAWS
    power_runs: int = an.POWER_RUNS
    nash_starts: int = 64
    basin_starts: int = 200

    def as_dict(self) -> dict:
        return dataclasses.asdict(self)

    def oracle(self) -> dict:
        return {k: getattr(self, k) for k in ("search_runs", "search_evals", "search_n", "reeval_n", "time_cap_s",
                                               "whitebox")}


PRODUCTION = Budget()


def dry_run_budget(n: int = 200) -> Budget:
    n = int(n)
    return Budget(n_primary=n, n_f2=n, n_learning=max(20, n // 4), n_meta=max(20, n // 2), preflight_n=min(50, n),
                  behaviour_n=min(50, n),
                  search_runs=2, search_evals=8, search_n=max(20, n // 4), reeval_n=n, time_cap_s=600,
                  bootstrap_B=2_000, dirichlet_draws=500, power_runs=4_000, nash_starts=16, basin_starts=50)


class Seeds2:
    """The iteration-2 seed file (``iter2/seeds_public.json`` lists its keys); final2 needs ``SEED_KEYS``."""

    def __init__(self, data: dict, source: str = "<memory>"):
        missing = [k for k in SEED_KEYS if k not in data]
        if missing:
            raise KeyError(f"seed file {source} lacks {missing}")
        for k in SEED_KEYS:
            v = data[k]
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                raise ValueError(f"seed {k!r} must be a non-negative integer")
        self.data, self.source = dict(data), source

    def __getitem__(self, k: str) -> int:
        return int(self.data[k])


def load_seeds2(path) -> Seeds2:
    if isinstance(path, Seeds2):
        return path
    if not path:
        raise FinalRefused("the sealed iteration-2 seed file must be passed with --seeds PATH")
    return Seeds2(json.loads(Path(path).read_text()), str(path))


def seeds_digest(seeds: Seeds2) -> str:
    """One SHA-256 over the canonical JSON of the final2 seeds (a single 32-bit seed could be brute-forced)."""
    return hashlib.sha256(F1._canon({k: seeds[k] for k in SEED_KEYS}).encode()).hexdigest()


def public_hash_check(seed_file, root) -> dict:
    """Does the seed file match ``iter2/seeds_public.json``'s ``sha256_of_sorted_json``? Recorded, never refused
    (the committed hash's exact canonical form is not documented, so three common forms are tried)."""
    pub = Path(root) / "iter2/seeds_public.json"
    if seed_file is None or not pub.exists():
        return {"checked": False}
    want = json.loads(pub.read_text()).get("sha256_of_sorted_json")
    data = json.loads(Path(seed_file).read_text())
    forms = {"compact": json.dumps(data, sort_keys=True, separators=(",", ":")), "default": json.dumps(data, sort_keys=True),
             "indent1": json.dumps(data, sort_keys=True, indent=1)}
    hit = [k for k, s in forms.items() if hashlib.sha256(s.encode()).hexdigest() == want]
    return {"checked": True, "matched": bool(hit), "form": hit[0] if hit else None}


def write_test_seed_file(path) -> dict:
    """A TEST seed file with every iteration-2 key from OS entropy (dry runs only; refuses to overwrite)."""
    p = Path(path)
    if p.exists():
        raise FileExistsError(f"{p} exists")
    data = {k: secrets.randbits(32) for k in ALL_SEED_KEYS}
    data["TEST"] = "TEST seeds for dry runs; not the sealed production seeds"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1))
    os.chmod(p, 0o600)
    return data


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class RankingSet:
    raw: dict
    members: dict
    roles: dict

    A_star = property(lambda self: self.roles["A_star"])
    C_star = property(lambda self: self.roles["C_star"])

    def cls(self, nm):
        return self.members[nm]["class"]

    def S2(self, nm):
        return self.members[nm].get("S2")

    def ablations(self) -> dict:
        return dict(self.roles.get("ablations") or {})

    def derivatives(self) -> set:
        return set(self.ablations().values()) | ({self.roles["distilled"]} if self.roles.get("distilled") else set())

    def class_best(self, cls: str):
        """The pre-specified best member of a class (``roles.class_best``), else its top S2 (listed order on ties);
        C*'s own class is represented by C*."""
        given = (self.roles.get("class_best") or {}).get(cls)
        if given:
            return given
        names = [nm for nm, m in self.members.items() if m["class"] == cls]
        if not names:
            return None
        if self.C_star in names:
            return self.C_star
        scored = [nm for nm in names if self.S2(nm) is not None] or names
        best = scored[0]
        for nm in scored[1:]:
            if self.S2(best) is not None and self.S2(nm) > self.S2(best):
                best = nm
        return best

    def T_star(self):
        """T* (protocol v2 5.4): ``roles.T_star``, else the top-S2 member of tier 1 or 2 other than A* (the distilled
        A* is a candidate); None if there is none."""
        if self.roles.get("T_star"):
            return self.roles["T_star"]
        best = None
        for nm, m in self.members.items():
            if m["tier"] <= 2 and nm != self.A_star and m.get("S2") is not None and (best is None or m["S2"] > self.S2(best)):
                best = nm
        return best

def parse_ranking_set(d: dict) -> RankingSet:
    if d.get("format") != FORMAT_RANKING_SET:
        raise ValueError(f"ranking set: format must be {FORMAT_RANKING_SET!r}")
    mem = {}
    for m in d.get("members") or []:
        nm = m.get("name")
        if not isinstance(nm, str) or not nm or nm in mem:
            raise ValueError(f"ranking set: member names must be unique non-empty strings ({nm!r})")
        if not isinstance(m.get("entry"), dict):
            raise ValueError(f"ranking set member {nm!r} needs an 'entry'")
        if m.get("class") not in CLASSES:
            raise ValueError(f"ranking set member {nm!r}: class must be one of {CLASSES}")
        if m.get("tier") not in (1, 2, 3):
            raise ValueError(f"ranking set member {nm!r}: tier must be 1, 2 or 3")
        mem[nm] = dict(m)
    r = dict(d.get("roles") or {})
    named = [r.get("A_star"), r.get("C_star")] + list((r.get("island_champions") or {}).values())
    named += list((r.get("class_best") or {}).values()) + list((r.get("ablations") or {}).values())
    named += [x for x in (r.get("distilled"), r.get("T_star")) if x]
    named += list((r.get("control_winners") or {}).values())
    bad = [x for x in named if x not in mem]
    if bad:
        raise ValueError(f"ranking set: roles name unknown members {bad}")
    if set((r.get("island_champions") or {})) != {"I", "II"}:
        raise ValueError("ranking set: roles.island_champions must name the champions of islands I and II")
    if mem[r["A_star"]]["class"] != "ai" or any(mem[x]["class"] != "ai" for x in r["island_champions"].values()):
        raise ValueError("ranking set: A* and the island champions must be of class 'ai'")
    if mem[r["C_star"]]["class"] not in NON_AI_CLASSES:
        raise ValueError("ranking set: C* must belong to a non-AI class")
    for c, nm in (r.get("class_best") or {}).items():
        if c not in NON_AI_CLASSES or mem[nm]["class"] != c:
            raise ValueError(f"ranking set: class_best[{c!r}] = {nm!r} is not a member of that class")
    cc = mem[r["C_star"]]["class"]
    if (r.get("class_best") or {}).get(cc, r["C_star"]) != r["C_star"]:
        raise ValueError("ranking set: C*'s own class is represented by C*")
    return RankingSet(raw=d, members=mem, roles=r)


def parse_manifest_r2(d: dict) -> tuple:
    """(design [analysis.Opponent], members, dropped) of ``manifest_r2.json``."""
    if d.get("format") != FORMAT_MANIFEST_R2:
        raise ValueError(f"manifest_r2: format must be {FORMAT_MANIFEST_R2!r}")
    mem = list(d.get("members") or [])
    names = [m.get("name") for m in mem]
    if len(set(names)) != len(names) or not all(isinstance(n, str) and n for n in names):
        raise ValueError("manifest_r2: member names must be unique non-empty strings")
    design = []
    for m in mem:
        s, v = m.get("stratum"), str(m.get("variant", ""))
        if s not in STRATA:
            raise ValueError(f"manifest_r2 member {m['name']!r}: stratum must be one of {STRATA}")
        if s == "H_R" and v not in ("A", "B", "K"):
            raise ValueError(f"manifest_r2 member {m['name']!r}: H_R variant must be A, B or K")
        if not isinstance(m.get("entry"), dict) or m.get("cluster") in (None, ""):
            raise ValueError(f"manifest_r2 member {m['name']!r} needs a cluster and an entry")
        design.append(an.Opponent(m["name"], s, str(m["cluster"]), v))
    return design, mem, list(d.get("dropped") or [])


def parse_learning(d) -> list:
    """Rows (generation, island, name, entry, extra) of the learning file: ``{"generations": [{"generation": g,
    "leaders": {"I": {name, entry, ...}, "II": {...}}}]}``, or a hall of fame (``{"hall_of_fame": [rows]}`` or a
    list) of ``{name, entry, generation, island, ...}``. A name always denotes the same entry."""
    rows = []
    if isinstance(d, dict) and "generations" in d:
        for g in d["generations"]:
            for isl, m in sorted((g.get("leaders") or {}).items()):
                rows.append(dict(m, generation=int(g["generation"]), island=str(isl)))
    else:
        for m in (d.get("hall_of_fame") if isinstance(d, dict) else d) or []:
            rows.append(dict(m, generation=int(m["generation"]), island=str(m["island"])))
    seen = {}
    for m in rows:
        if not isinstance(m.get("name"), str) or not isinstance(m.get("entry"), dict):
            raise ValueError(f"learning file: every leader needs a name and an entry ({m.get('name')!r})")
        if m["name"] in seen and F1._canon(seen[m["name"]]) != F1._canon(m["entry"]):
            raise ValueError(f"learning file: {m['name']!r} names two different entries")
        seen[m["name"]] = m["entry"]
    return sorted(rows, key=lambda m: (m["generation"], m["island"]))


@dataclasses.dataclass
class Inputs:
    root: Path
    paths: dict
    hashes: dict
    manifest1: dict
    manifest2: dict
    rs: RankingSet
    design: list
    r_members: list
    r_dropped: list
    learning: list
    attackers: list


def _abs(root: Path, p) -> Path:
    p = Path(p)
    return p if p.is_absolute() else root / p


def _side_inputs(rs: RankingSet, root: Path) -> dict:
    """Paths of the learning and attackers files named by the ranking set."""
    return {k: _abs(root, rs.raw[k]) for k in ("learning", "attackers") if rs.raw.get(k)}


def load_inputs(root, paths: dict) -> Inputs:
    root = Path(root).resolve()
    p = {k: _abs(root, v) for k, v in paths.items() if k != "out"}
    for k, v in p.items():
        if not v.exists():
            raise FileNotFoundError(f"{k}: {v} does not exist")
    rs = parse_ranking_set(json.loads(p["ranking_set"].read_text()))
    design, rmem, dropped = parse_manifest_r2(json.loads(p["manifest_r2"].read_text()))
    side = _side_inputs(rs, root)
    learning = parse_learning(json.loads(side["learning"].read_text())) if "learning" in side else []
    att = json.loads(side["attackers"].read_text()) if "attackers" in side else []
    att = att.get("attackers", []) if isinstance(att, dict) else att
    return Inputs(root=root, paths=p, hashes={k: sha256_file(v) for k, v in p.items()},
                  manifest1=json.loads(p["manifest1"].read_text()), manifest2=json.loads(p["manifest2"].read_text()),
                  rs=rs, design=design, r_members=rmem, r_dropped=dropped, learning=learning, attackers=list(att))


# ---------------------------------------------------------------------------
# Manifests
# ---------------------------------------------------------------------------
def _entry_files(entries, root: Path) -> list:
    """Repository-relative paths of every file an entry reads: file entries, and factory kwargs naming a file
    (``path`` or any ``*_path`` / ``file`` kwarg that resolves to an existing file)."""
    out = []
    for e in entries:
        kind = e.get("kind") or ("file" if "path" in e else None)
        if kind == "file":
            out.append(F1._rel(_abs(root, e["path"]), root))
        elif kind == "factory":
            for k, v in (e.get("kwargs") or {}).items():
                if isinstance(v, str) and (k in ("path", "file") or k.endswith("_path")) and _abs(root, v).is_file():
                    out.append(F1._rel(_abs(root, v), root))
    return out


def _m1_required(root: Path, rs_path: Path, rs: RankingSet) -> set:
    files = set()
    for d in HASHED_DIRS:
        files.update(F1._tree_files(root, d))
    files.update(f for f in CONFIG_FILES + CODE_FILES if (root / f).exists())
    files.add(F1._rel(rs_path, root))
    files.update(_entry_files([m["entry"] for m in rs.members.values()], root))
    for k, p in _side_inputs(rs, root).items():
        files.add(F1._rel(p, root))
        d = json.loads(p.read_text())
        ents = [m["entry"] for m in parse_learning(d)] if k == "learning" else \
            [a["entry"] for a in (d.get("attackers", []) if isinstance(d, dict) else d) if isinstance(a.get("entry"), dict)]
        files.update(_entry_files(ents, root))
    return files


def protocol_fixed_commit(root):
    f = Path(root) / PROTOCOL_FILE
    m = F1._FIXED_RE.search(f.read_text()) if f.exists() else None
    return m.group(1) if m else None


def build_manifest1(root, ranking_set_path, seeds: Seeds2, *, seed_file=None, extra_files=(), projection=None) -> dict:
    """Manifest 1: SHA-256 of the code (``src/negotiation``, ``data/models``, ``iter2/pools``, the configs,
    ``scripts/final2.py``, this procedure's doc), the ranking set and every file its members, its learning file
    and its attackers file read; the protocol v2 commit; one digest of the final2 seeds; m = 3.0; E2."""
    root = Path(root).resolve()
    rsp = _abs(root, ranking_set_path)
    files = _m1_required(root, rsp, parse_ranking_set(json.loads(rsp.read_text())))
    files.update(F1._rel(_abs(root, f), root) for f in extra_files)
    out = {"format": FORMAT_MANIFEST1, "created_utc": _utc(), "files": {f: sha256_file(root / f) for f in sorted(files)},
           "ranking_set": F1._rel(rsp, root), "protocol_fixed_commit": protocol_fixed_commit(root),
           "seeds": {"keys": list(SEED_KEYS), "digest_sha256": seeds_digest(seeds)}, "margin": MARGIN,
           "unit": "share of the pie (%)", "expected_pie": expected_pie(E2), "game": dataclasses.asdict(E2)}
    if seed_file is not None:
        out["seeds"]["seed_file_sha256"] = sha256_file(seed_file)
    if projection is not None:        # the freeze-time projection (protocol v2 6.2, 8.3 step 4)
        out["freeze_projection"] = projection
    return out


def build_manifest2(root, heldout_dir, manifest_r2_path) -> dict:
    """Manifest 2: SHA-256 of every file under the held-out folder, the R2 manifest and every file an R2 entry reads."""
    root = Path(root).resolve()
    hd, mr = _abs(root, heldout_dir), _abs(root, manifest_r2_path)
    _, mem, _ = parse_manifest_r2(json.loads(mr.read_text()))
    files = set(F1._tree_files(root, F1._rel(hd, root))) | {F1._rel(mr, root)}
    files.update(_entry_files([m["entry"] for m in mem], root))
    return {"format": FORMAT_MANIFEST2, "created_utc": _utc(), "heldout_dir": F1._rel(hd, root),
            "manifest_r2": F1._rel(mr, root), "files": {f: sha256_file(root / f) for f in sorted(files)}}


def verify_manifest1(m1: dict, inp: Inputs, seeds: Seeds2 | None, seed_file=None, amended=None,
                     require_protocol: bool = True) -> dict:
    """Every hash (amendments applied), every required file hashed, the ranking set, the protocol commit (may be
    absent only when ``require_protocol`` is False: dry runs before protocol v2 is fixed), the seed digest (not
    checked when ``seeds`` is None), m and E2."""
    root = inp.root
    if m1.get("format") != FORMAT_MANIFEST1:
        raise ManifestError(f"Manifest 1: format must be {FORMAT_MANIFEST1!r}")
    files = m1.get("files") or {}
    F1._check_hashes({**files, **{f: h for f, h in (amended or {}).items() if f in files}}, root, "Manifest 1")
    missing = sorted(_m1_required(root, inp.paths["ranking_set"], inp.rs) - set(files))
    if missing:
        raise ManifestError(f"Manifest 1: {missing[0]} is not hashed" + (f" (and {len(missing) - 1} more)" if len(missing) > 1 else ""))
    if m1.get("ranking_set") != F1._rel(inp.paths["ranking_set"], root):
        raise ManifestError(f"Manifest 1: it names ranking set {m1.get('ranking_set')!r}")
    pc = protocol_fixed_commit(root)
    if (pc is None and require_protocol) or m1.get("protocol_fixed_commit") != pc:
        raise ManifestError(f"Manifest 1: protocol commit {m1.get('protocol_fixed_commit')!r} differs from {PROTOCOL_FILE} ({pc!r})")
    sd = m1.get("seeds") or {}
    if seeds is not None and (sd.get("keys") != list(SEED_KEYS) or sd.get("digest_sha256") != seeds_digest(seeds)):
        raise ManifestError(f"Manifest 1: the seed file {seeds.source} does not match the hashed seeds")
    if seed_file is not None and sd.get("seed_file_sha256") and sha256_file(seed_file) != sd["seed_file_sha256"]:
        raise ManifestError(f"Manifest 1: the seed file {seed_file} does not match its hash")
    if m1.get("margin") != MARGIN:
        raise ManifestError(f"Manifest 1: margin {m1.get('margin')!r} != {MARGIN} (m cannot change)")
    if m1.get("game") != _clean(dataclasses.asdict(E2)):
        raise ManifestError("Manifest 1: the game E2 differs from the hashed one")
    return {"files": len(files), "protocol_fixed_commit": pc}


def verify_manifest2(m2: dict, inp: Inputs) -> dict:
    root = inp.root
    if m2.get("format") != FORMAT_MANIFEST2:
        raise ManifestError(f"Manifest 2: format must be {FORMAT_MANIFEST2!r}")
    files = m2.get("files") or {}
    F1._check_hashes(files, root, "Manifest 2")
    need = set(F1._tree_files(root, m2.get("heldout_dir") or "iter2/heldout")) | {F1._rel(inp.paths["manifest_r2"], root)}
    need.update(_entry_files([m["entry"] for m in inp.r_members], root))
    missing = sorted(need - set(files))
    if missing:
        raise ManifestError(f"Manifest 2: {missing[0]} is not hashed")
    if m2.get("manifest_r2") != F1._rel(inp.paths["manifest_r2"], root):
        raise ManifestError(f"Manifest 2: it names {m2.get('manifest_r2')!r}")
    return {"files": len(files)}


def amend_file(root, out_dir, file, deviation: str, *, manifest1, git=None) -> dict:
    """Record that a hashed file changed after the start (a labeled protocol deviation): appends {file, old, new,
    deviation, utc} to ``amendments.json`` in the output folder; Manifest 1 is never edited."""
    root, out = Path(root).resolve(), _abs(Path(root).resolve(), out_dir)
    if not deviation:
        raise FinalRefused("amend: --deviation LABEL is required")
    if not (out / STARTED).exists() or (out / RESULTS).exists():
        raise FinalRefused("amend: only after the run has started and before it has finished")
    m1 = json.loads(Path(manifest1).read_text())
    rel = F1._rel(_abs(root, file), root)
    if rel not in (m1.get("files") or {}):
        raise ManifestError(f"amend: {rel} is not hashed in Manifest 1")
    ap = out / AMENDMENTS
    entries = json.loads(ap.read_text()) if ap.exists() else []
    old, new = F1.load_amendments(ap, m1).get(rel, m1["files"][rel]), sha256_file(root / rel)
    if new == old:
        raise FinalRefused(f"amend: {rel} already has the recorded hash")
    entry = {"file": rel, "old_sha256": old, "new_sha256": new, "deviation": deviation, "utc": _utc()}
    F1._replace_text(ap, json.dumps(entries + [entry], indent=1))
    if git:
        git([ap], f"Final evaluation 2: amendment of {rel} ({deviation})")
    return entry


# ---------------------------------------------------------------------------
# Cluster values on v2's strata (negotiation.analysis2), with leave-self-out on R2
# ---------------------------------------------------------------------------
_clusters = an2._clusters
cluster_values = an2.cluster_values
opponent_weights = an2.opponent_weights


def _sorted_x(x_cl: dict) -> dict:
    return {s: [v[c] for c in sorted(v)] for s, v in x_cl.items()}


def _diffs(cv1: dict, cv2: dict) -> dict:
    """Paired cluster differences over the clusters both delegates have (leave-self-out can empty a cluster)."""
    return {s: {c: cv1[s][c] - cv2[s][c] for c in cv1[s] if c in cv2.get(s, {})} for s in cv1 if s in cv2}


class Table:
    """Read access to an evaluation table (rows = R2 members, columns = members)."""

    def __init__(self, d: dict):
        self.d, self.mi, self.opponents = d, {m: i for i, m in enumerate(d["members"])}, list(d["opponents"])

    def __contains__(self, nm):
        return nm in self.mi

    def u(self, nm: str, key: str = "u") -> dict:
        i = self.mi[nm]
        return {o: float(row[i]) for o, row in zip(self.opponents, self.d[key])}

    def excl(self, nm: str) -> tuple:
        """R2 members left out for ``nm`` (behaviourally identical to it: leave-self-out, protocol v2 1)."""
        return tuple((self.d.get("leave_self_out") or {}).get(nm, ()))

    def cov(self) -> dict:
        return {o: np.asarray(c, dtype=np.float64) for o, c in zip(self.opponents, self.d["cov"])}


def cv(t: Table, nm: str, design, key: str = "u", h_variants=None, strata=None) -> dict:
    """Cluster values of member ``nm`` with its leave-self-out exclusions."""
    return cluster_values(t.u(nm, key), design, h_variants, strata, exclude=t.excl(nm))


def u_of(t: Table, nm: str, design, key: str = "u") -> float:
    return an2.pool_value(t.u(nm, key), design, exclude=t.excl(nm))


def contrast(t: Table, d1: str, d2: str, design, key: str = "u", weights=None, sim_se: bool = True) -> dict:
    """Delta(d1, d2) on R2: the stratified cluster-level t (Satterthwaite df), m = 3.0, simulation SE (footnote;
    computed with the full design's opponent weights)."""
    x_cl = _diffs(cv(t, d1, design, key), cv(t, d2, design, key))
    w = dict(WEIGHTS if weights is None else weights)
    res = an2.stratified_contrast({s: v for s, v in _sorted_x(x_cl).items() if w.get(s) and v}, weights=w)
    res["clusters"] = x_cl
    res["delegates"] = [d1, d2]
    if sim_se and key == "u":
        a = np.zeros(len(t.mi))
        a[t.mi[d1]] += 1.0
        a[t.mi[d2]] -= 1.0
        res["simulation_se"] = an.simulation_se(opponent_weights(design, w), t.cov(), a, t.d["n"])
    return res


def _lin_clusters(t: Table, a: str, b: str, design, factor: float) -> dict:
    """Cluster values of U(a) - factor x U(b): {stratum: {cluster: value}}."""
    xa, xb = cv(t, a, design), cv(t, b, design)
    return {s: {c: xa[s][c] - factor * xb[s][c] for c in xa[s] if c in xb.get(s, {})} for s in xa if s in xb}


def l10_contrast(t: Table, a: str, b: str, design, factor: float = 1.0 + TEN_PCT) -> dict:
    """L10 = U(a; R2) - 1.10 U(b; R2) with the primary interval method (protocol v2 6.3)."""
    res = an2.stratified_contrast(_sorted_x(_lin_clusters(t, a, b, design, factor)))
    v = np.zeros(len(t.mi))
    v[t.mi[a]] += 1.0
    v[t.mi[b]] -= factor
    res["simulation_se"] = an.simulation_se(opponent_weights(design, WEIGHTS), t.cov(), v, t.d["n"])
    res["definition"] = f"U({a}; R2) - {factor:.2f} x U({b}; R2)"
    return res


def ratio_interval(t: Table, a: str, b: str, design, bracket=RATIO_BRACKET, alpha: float = an.ALPHA) -> dict:
    """r = U(a)/U(b) - 1 and its Fieller-type 95% interval (protocol v2 6.3, descriptive): the set of r' for which
    U(a) - (1 + r') U(b) is not rejected by the primary interval method, found by root-finding on ``bracket``;
    a bound that does not lie inside the bracket is reported as the bracket end with ``censored``."""
    from scipy.optimize import brentq
    om = opponent_weights(design, WEIGHTS)
    ua = float(sum(w * t.u(a)[o] for o, w in om.items()))
    ub = float(sum(w * t.u(b)[o] for o, w in om.items()))
    out = {"numerator": a, "denominator": b, "U_numerator": ua, "U_denominator": ub, "bracket": list(bracket)}
    if ub <= 0:
        return {**out, "ratio": None, "ci": [None, None], "note": "U of the denominator <= 0"}
    r = ua / ub - 1.0

    def g(rr):
        res = an2.stratified_contrast(_sorted_x(_lin_clusters(t, a, b, design, 1.0 + rr)))
        if not math.isfinite(res["se"]):
            return float("nan")
        if res["se"] == 0:
            return math.inf if res["estimate"] != 0 else -math.inf
        return abs(res["estimate"]) / res["se"] - float(an.t_ppf(1 - alpha / 2, res["df"]))
    out["ratio"] = r
    if not math.isfinite(g(r)):
        return {**out, "ci": [None, None], "note": "a stratum has fewer than 2 clusters"}
    lo_b, hi_b = bracket
    grid = np.round(np.arange(lo_b, hi_b + 1e-9, RATIO_GRID_STEP), 6)
    acc = np.array([g(x) <= 0 for x in grid])
    segs, k = [], 0
    while k < grid.size:                                  # contiguous accepted runs on the grid
        if acc[k]:
            e = k
            while e + 1 < grid.size and acc[e + 1]:
                e += 1
            segs.append((k, e))
            k = e + 1
        else:
            k += 1

    def edge(a_idx, b_idx):                               # refine a sign change between two grid points
        return float(brentq(g, grid[a_idx], grid[b_idx])) if g(grid[a_idx]) * g(grid[b_idx]) < 0 else float(grid[b_idx])
    sets = [[edge(a - 1, a) if a > 0 else float(lo_b), edge(e + 1, e) if e + 1 < grid.size else float(hi_b)]
            for a, e in segs]
    out["accepted_sets"] = sets
    out["shape"] = "empty" if not sets else "disjoint" if len(sets) > 1 else "interval"
    out["ci"] = [sets[0][0], sets[-1][1]] if sets else [None, None]
    out["censored"] = {"lower": bool(segs and segs[0][0] == 0), "upper": bool(segs and segs[-1][1] == grid.size - 1)}
    if out["censored"]["lower"] or out["censored"]["upper"]:
        out["shape"] += " (unbounded within the bracket: an end of the set is a bracket end)"
    out["method"] = "Fieller-type inversion of U(a) - (1 + r') U(b) = 0 (primary interval method), unadjusted"
    return out


# ---------------------------------------------------------------------------
# Playing
# ---------------------------------------------------------------------------
PIE = expected_pie(E2)


def _share(x) -> np.ndarray:
    return 100.0 * np.asarray(x, dtype=np.float64) / PIE


def _rounds(res) -> list:
    """Histogram of the agreement round (round of the accepted price, 1..5) over deals."""
    t = res.end_turn[:, 0][res.deal[:, 0]]
    return np.bincount((t - 1) // 2, minlength=E2.T // 2)[: E2.T // 2].tolist()


def play_both(m, opp, n: int, seed: int) -> dict:
    """``m`` against ``opp`` in both roles at engine seed ``seed`` (strategy streams derive(seed, 1), derive(seed, 2))."""
    ss = (derive(seed, 1), derive(seed, 2))
    rs = play_matches(m, opp, E2, n, seed, strategy_seeds=ss)          # m sells
    rb = play_matches(opp, m, E2, n, seed, strategy_seeds=ss)          # m buys
    s, b = _share(rs.seller_payoff[:, 0]), _share(rb.buyer_payoff[:, 0])
    eff = lambda r: float(_share((r.values - r.costs)[:, 0] * r.deal[:, 0]).mean())  # noqa: E731
    return {"x": 0.5 * (s + b), "u_seller": float(s.mean()), "u_buyer": float(b.mean()),
            "opp_u_seller": float(_share(rs.buyer_payoff[:, 0]).mean()),    # opponent's share when the member sells
            "opp_u_buyer": float(_share(rb.seller_payoff[:, 0]).mean()),
            "deal_seller": float(rs.deal.mean()), "deal_buyer": float(rb.deal.mean()),
            # A1 (design 11): walking away is legal; walk rates by the member and by the opponent, per role
            "walk_self_seller": float((rs.end_reason == END_WALK_SELLER).mean()),
            "walk_self_buyer": float((rb.end_reason == END_WALK_BUYER).mean()),
            "walk_opp_seller": float((rs.end_reason == END_WALK_BUYER).mean()),
            "walk_opp_buyer": float((rb.end_reason == END_WALK_SELLER).mean()),
            "eff": 0.5 * (eff(rs) + eff(rb)), "rounds_seller": _rounds(rs), "rounds_buyer": _rounds(rb),
            "invalid": int(rs.invalid_seller) + int(rb.invalid_buyer),
            "ir": int(rs.ir_violations_seller) + int(rb.ir_violations_buyer),
            "opp_invalid": int(rs.invalid_buyer) + int(rb.invalid_seller),
            "opp_ir": int(rs.ir_violations_buyer) + int(rb.ir_violations_seller)}


ROW_KEYS = ("u", "u_seller", "u_buyer", "opp_u_seller", "opp_u_buyer", "deal_seller", "deal_buyer", "walk_self_seller", "walk_self_buyer",
            "walk_opp_seller", "walk_opp_buyer", "eff", "rounds_seller", "rounds_buyer", "invalid", "ir",
            "opp_invalid", "opp_ir")


def _opp_row(members, opp, n: int, seed: int, strict: bool = True) -> dict:
    """Every member against one opponent (common random numbers); the covariance over matches of the members'
    role-averaged per-match shares. ``strict``: a member's invalid action or IR violation raises InvalidPlay."""
    row = {k: [] for k in ROW_KEYS}
    X = np.empty((len(members), n))
    for i, m in enumerate(members):
        r = play_both(m, opp, n, seed)
        X[i] = r.pop("x")
        row["u"].append(float(X[i].mean()))
        for k, v in r.items():
            row[k].append(v)
        if strict and (r["invalid"] or r["ir"]):
            raise InvalidPlay(f"final evaluation 2 refused: {m.name!r} vs {opp.name!r}: {r['invalid']} invalid actions, "
                              f"{r['ir']} IR violations (protocol 3)")
    row["cov"] = np.atleast_2d(np.cov(X)).tolist() if n > 1 else [[0.0] * len(members)] * len(members)
    return row


def _primary_task(r: int) -> dict:
    c = context()
    row = _opp_row(c["members"], c["opponents"][r], c["n"], c["seeds"][r])
    return _clean(dict(row, name=c["opponents"][r].name, index=r))


def _assemble(rows: list, members: list, opponents: list, n: int, seeds: list) -> dict:
    out = {"members": members, "opponents": opponents, "n": int(n), "seeds": list(seeds), "unit": "share of the pie (%)"}
    for k in ROW_KEYS + ("cov",):
        out[k] = [r[k] for r in rows]
    out["r_member_violations"] = [{"opponent": opponents[j], "member": members[i], "invalid": r["opp_invalid"][i],
                                   "ir": r["opp_ir"][i]} for j, r in enumerate(rows) for i in range(len(members))
                                  if r["opp_invalid"][i] or r["opp_ir"][i]]
    return out


def member_summary(t: Table, nm: str, design) -> dict:
    """U(d; R2) (share and points), per role, per stratum and cluster; deal, walk, efficiency, agreement round,
    consistency (worst stratum share). Rates are opponent-weighted like U."""
    om = opponent_weights(design, exclude=t.excl(nm))
    agg = lambda key: float(sum(w * t.u(nm, key)[o] for o, w in om.items()))  # noqa: E731
    i = t.mi[nm]
    out = {k: agg(k) for k in ("u", "u_seller", "u_buyer", "deal_seller", "deal_buyer", "walk_self_seller",
                                "walk_self_buyer", "walk_opp_seller", "walk_opp_buyer", "eff")}
    out["U_R2"] = out.pop("u")
    out["U_R2_points"] = float(points_from_share(out["U_R2"]))
    hist = np.zeros(E2.T // 2)
    for o, row_s, row_b in zip(t.opponents, t.d["rounds_seller"], t.d["rounds_buyer"]):
        if o in om:
            h = np.asarray(row_s[i], float) + np.asarray(row_b[i], float)
            hist += om[o] * (h / h.sum() if h.sum() else h)
    out["agreement_round_dist"] = (hist / hist.sum()).tolist() if hist.sum() else None
    out["mean_agreement_round"] = float(np.arange(1, hist.size + 1) @ hist / hist.sum()) if hist.sum() else None
    cvals = cv(t, nm, design)
    out["U_stratum"] = {s: float(np.mean(list(v.values()))) for s, v in cvals.items()}
    out["consistency"] = min(out["U_stratum"].values()) if cvals else None
    out["clusters"] = cvals
    out["leave_self_out"] = list(t.excl(nm))
    return out


def design_summary(design, dropped) -> dict:
    cl = _clusters(design)
    out = {"opponents": len(design), "dropped": dropped, "strata": {}}
    for s in STRATA:
        d = cl.get(s, {})
        out["strata"][s] = {"clusters": len(d), "members": sum(len(v) for v in d.values()),
                            "sizes": {c: len(v) for c, v in sorted(d.items())}, "minimum": MIN_CLUSTERS[s],
                            "underpowered": len(d) < MIN_CLUSTERS[s]}
    return out


# ---------------------------------------------------------------------------
# F2 (pools2) and the projection stand-ins
# ---------------------------------------------------------------------------
def _norm_pool(items) -> list:
    out = []
    for it in items:
        if isinstance(it, (tuple, list)):
            s, c, spec = it[0], it[1], it[-1]   # pools2 rows are (stratum, cluster, name, spec)
        else:
            s, c, spec = it.stratum, it.cluster, it.spec
        s = str(s)
        out.append((s if s.endswith("_R") else f"{s}_R", str(c), spec))   # pools2 strata are C, L, A, H
    return out


def _iter1_f2(scale: str = "full") -> list:
    """MOCK F2 for dry runs while ``negotiation.pools2`` is absent: iteration 1's development pool on the four
    strata (C: the baselines; L: the literature dev families, instances 1 and 2; A: parametric pseudo-authors;
    H: the H_F cells, mappings A and B). Synthetic stand-ins, not the real F2."""
    from .baselines import baseline_specs
    from .literature import literature_dev_specs
    from .opponents import human
    from .parametric import ParametricParams, parametric_spec
    base = {s.name: s for s in baseline_specs()}
    cnames = ["boulware", "linear", "conceder", "hardliner", "split_difference", "tft_absolute", "tft_relative",
              "naive_acceptor", "bluffer_limit"]
    fam = lambda s: s.name.removesuffix("_i2")  # noqa: E731
    lit = [s for s in literature_dev_specs(1) + literature_dev_specs(2)
           if fam(s) not in ("lit_gjerstad_dickhaut", "lit_zeuthen")]          # slow; not needed for a mock
    authors = {f"pa{k + 1}": [dict(psi=p, shade=sh, final_margin=fm) for p, sh, fm in v] for k, v in enumerate(
        [[(0.3, 6.0, 0.05), (0.5, 4.0, 0.0)], [(2.0, 2.0, 0.0), (0.2, 10.0, 0.1)],
         [(1.0, 8.0, 0.05), (0.8, 0.0, 0.0)], [(0.15, 12.0, 0.0), (3.0, 5.0, 0.05)]])}
    cells = sorted({s.name.split("human-")[-1] for s in human.profile_specs(variant="A")})
    if scale == "tiny":
        cnames, cells, authors = ["boulware", "hardliner", "split_difference"], ["bike-hi", "car-lo"], \
            {k: authors[k] for k in ("pa1", "pa2")}
        lit = [s for s in lit if fam(s) in ("lit_aspiration_adaptation", "lit_nash_seeker")]
    out = [("C_R", nm, base[nm]) for nm in cnames]
    out += [("L_R", fam(s), s) for s in lit]
    out += [("A_R", a, parametric_spec(ParametricParams(**kw), name=f"{a}_s{j + 1}", family=a))
            for a, v in authors.items() for j, kw in enumerate(v)]
    hs = {s.name: s for v in ("A", "B") for s in human.profile_specs(variant=v)}
    out += [("H_R", c, hs[f"human-{c}"]) for c in cells] + [("H_R", c, hs[f"human-B-{c}"]) for c in cells]
    return out


@functools.lru_cache(maxsize=4)
def f2_pool(source: str = "auto", scale: str = "full") -> tuple:
    """F2 as ``[(stratum, cluster, StrategySpec)]``: ``pools2.load_pool("F2")`` ("pools2"), the MOCK of
    :func:`_iter1_f2` ("iter1"), or pools2 when importable ("auto")."""
    if source in ("auto", "pools2"):
        try:
            from . import pools2
        except ImportError:
            if source == "pools2":
                raise
        else:
            return tuple(_norm_pool(pools2.load_pool("F2")))
    return tuple(_iter1_f2(scale))


def f2_member_spec(name: str, source: str = "auto", scale: str = "full") -> StrategySpec:
    """Factory for mock R2 entries: the F2 member named ``name``."""
    for _s, _c, spec in f2_pool(source, scale):
        if spec.name == name:
            return spec
    raise KeyError(f"{name!r} is not an F2 member")


def _f2_task(j: int) -> dict:
    c = context()
    s, cl, spec = c["pool"][j]
    r = [play_both(m, spec, c["n"], c["seeds"][j]) for m in c["members"]]
    return {"stratum": s, "cluster": cl, "u": [float(x["x"].mean()) for x in r]}


def f2_standins(run: "Run", a: str, b: str) -> dict:
    """A* - C* on F2 for the projections: cluster-level differences per stratum (F2 clusters stand in for R2
    clusters; cluster values drawn directly, correlation 1). Seeds derive(final_primary, F2_TAG, j)."""
    pool = list(f2_pool(run.f2_source, run.f2_scale))
    seeds = [derive(run.seeds["final_primary"], F2_TAG, j) for j in range(len(pool))]
    rows = fork_map(_f2_task, range(len(pool)), dict(pool=pool, members=[run.specs[a], run.specs[b]],
                                                     n=run.budget.n_f2, seeds=seeds), min(run.processes, 2))
    cl = {}
    for r in rows:
        cl.setdefault(r["stratum"], {}).setdefault(r["cluster"], []).append(r["u"][0] - r["u"][1])
    d = {s: np.array([np.mean(v[c]) for c in sorted(v)]) for s, v in cl.items()}
    return {"n": run.budget.n_f2, "source": run.f2_source, "members": len(pool),
            "cluster_differences": {s: v.tolist() for s, v in d.items()},
            "plugin_sd": {s: float(v.std(ddof=1)) if v.size > 1 else None for s, v in d.items()},
            "centered": {s: (v - v.mean()).tolist() for s, v in d.items()},
            "note": "F2 cluster-level A* - C* differences stand in for the R2 cluster differences"}


# ---------------------------------------------------------------------------
# Checkpointed targets (Deviation 10 machinery of iteration 1)
# ---------------------------------------------------------------------------
def _ckpt_path(out, stage: str) -> Path:
    return Path(out) / (Path(STAGE_FILES[stage]).stem + F1.CHECKPOINT_SUFFIX)


def _ckpt_head(run: "Run", stage: str, targets) -> dict:
    from importlib.metadata import PackageNotFoundError, version
    try:
        sv = version("scipy")
    except PackageNotFoundError:
        sv = None
    return {"format": CHECKPOINT_FORMAT, "stage": stage, "seeds_digest": seeds_digest(run.seeds),
            "budget": run.budget.as_dict(), "code_digest": run.code_digest, "targets": list(targets),
            "sources": {"oracle": run.oracle_source, "f2": run.f2_source}, "python": platform.python_version(),
            "numpy": np.__version__, "scipy": sv}


def _checkpointed(run: "Run", stage: str, task, targets: list, ctx: dict, note=None, first=None) -> list:
    """``task(i)`` for every target, each in a fresh forked process, every result appended to the stage's
    checkpoint as one fsynced line as soon as it returns; a resume serves stored targets (iteration 1's
    Deviation 10: ``final._load_checkpoint``, ``final._map_unordered``). A* and C* run first where they are targets."""
    targets = list(targets)
    path = None if run.out is None else _ckpt_path(run.out, stage)
    done = F1._load_checkpoint(path, _ckpt_head(run, stage, targets)) if path is not None else {}
    if done:
        run.log(f"checkpoint: {len(done)} of {len(targets)} targets served from {path.name}")
    first = [nm for nm in dict.fromkeys(first or (run.rs.A_star, run.rs.C_star)) if nm in targets]
    order = [targets.index(nm) for nm in first] + [i for i, nm in enumerate(targets) if nm not in first]

    def take(r):
        line = json.dumps(_clean(r), separators=(",", ":"), allow_nan=False)
        if path is not None:
            with open(path, "a") as fh:
                fh.write(line + "\n")
                fh.flush()
                os.fsync(fh.fileno())
        done[r["name"]] = json.loads(line)
        if note:
            note(done[r["name"]], len(done))
    todo = [i for i in order if targets[i] not in done]
    if todo:
        F1._map_unordered(task, todo, ctx, run.processes, take, before_fork=run.verify_code)
    missing = [nm for nm in targets if nm not in done]
    if missing:
        raise RuntimeError(f"stage {stage}: no result for {missing}")
    return [done[nm] for nm in targets]


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------
class Run:
    def __init__(self, inp: Inputs, seeds: Seeds2, budget: Budget, processes: int = 1, log=None,
                 oracle_source: str = "lite", f2_source: str = "pools2", f2_scale: str = "full",
                 oracle_deadline: float | None = None):
        self.oracle_deadline = oracle_deadline
        self.inp, self.seeds, self.budget, self.processes = inp, seeds, budget, int(processes)
        self.log = log or (lambda *a: None)
        self.rs, self.design = inp.rs, inp.design
        self.oracle_source, self.f2_source, self.f2_scale = oracle_source, f2_source, f2_scale
        root = inp.root
        self.specs = {nm: F1.build_spec(nm, m["entry"], m.get("author") or "ranking-set", root)
                      for nm, m in inp.rs.members.items()}
        self.r_specs = [F1.build_spec(m["name"], m["entry"], f"heldout-{m['stratum']}", root) for m in inp.r_members]
        uniq = {}
        for m in inp.learning:
            uniq.setdefault(m["name"], m)
        self.leaders = {nm: F1.build_spec(nm, m["entry"], m.get("author") or f"island-{m['island']}", root)
                        for nm, m in uniq.items()}
        self.attackers = [(a.get("author"), F1.build_spec(a["name"], a["entry"], a.get("author") or "league-attacker", root))
                          for a in inp.attackers]     # (author, spec): an agent's own attackers never count against its entries
        self.out = None
        self.code_digest = None
        self.expected_hashes = {}

    def verify_code(self) -> None:
        if self.expected_hashes:
            F1._check_hashes(self.expected_hashes, self.inp.root, "Manifest 1 (re-checked before a fork)")

    def r_seeds(self, key: str) -> list:
        return [derive(self.seeds[key], r) for r in range(len(self.r_specs))]

    def targets(self, stage: str) -> list:
        return {"primary": [s.name for s in self.r_specs], "exploitability": oracle_order(self.rs),
                "learning": list(self.leaders), "population": list(self.rs.members)}[stage]


# -- stage 1 ------------------------------------------------------------------
BEHAVIOUR_TAG = 900_002


def _behaviour_task(i: int) -> str:
    """SHA-256 of a strategy's own actions against every F2 probe in both roles (behavioural identity)."""
    c = context()
    spec, h = c["specs"][i], hashlib.sha256()
    for j, (_s, _c, probe) in enumerate(c["probe"]):
        seed = derive(c["seed"], j)
        ss = (derive(seed, 1), derive(seed, 2))
        for sells in (True, False):
            r = play_matches(spec, probe, E2, c["n"], seed, record=True, strategy_seeds=ss) if sells else \
                play_matches(probe, spec, E2, c["n"], seed, record=True, strategy_seeds=ss)
            log = r.seller_log if sells else r.buyer_log
            for a in (log.moved, log.kind, log.price):
                h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def leave_self_out(run: Run) -> dict:
    """Protocol v2 1: a ranking-set member behaviourally identical to an R2 member (identical own actions against
    the F2 pool, both roles, at the selection seed when the seed file has it) has that R2 member left out of its
    cluster values (the cluster is renormalized; an emptied cluster is dropped from its contrasts)."""
    names = list(run.rs.members)
    specs = [run.specs[nm] for nm in names] + list(run.r_specs)
    sel = run.seeds.data.get("selection_rescore")
    seed = int(sel) if isinstance(sel, int) else derive(run.seeds["final_primary"], BEHAVIOUR_TAG)
    hs = fork_map(_behaviour_task, range(len(specs)), dict(specs=specs, probe=list(f2_pool(run.f2_source, run.f2_scale)),
                                                           n=run.budget.behaviour_n, seed=seed), min(run.processes, 2))
    mh, rh = dict(zip(names, hs[:len(names)])), {s.name: h for s, h in zip(run.r_specs, hs[len(names):])}
    pairs = {nm: [r for r, h in rh.items() if h == mh[nm]] for nm in names}
    return {"seed": "selection_rescore" if isinstance(sel, int) else f"derive(final_primary, {BEHAVIOUR_TAG})",
            "n_per_role_per_probe": run.budget.behaviour_n, "pairs": {k: v for k, v in pairs.items() if v}}


def stage_primary(run: Run, prev: dict) -> dict:
    rs, design, b = run.rs, run.design, run.budget
    names = list(rs.members)
    seeds = run.r_seeds("final_primary")
    run.log(f"stage 1: {len(names)} members x {len(run.r_specs)} R2 members, n = {b.n_primary} per role")
    rows = _checkpointed(run, "primary", _primary_task, run.targets("primary"),
                         dict(members=[run.specs[nm] for nm in names], opponents=run.r_specs, n=b.n_primary, seeds=seeds))
    lso = leave_self_out(run)
    table = _assemble(rows, names, run.targets("primary"), b.n_primary, seeds)
    table["leave_self_out"] = lso["pairs"]
    t = Table(table)
    A, C = rs.A_star, rs.C_star
    prim = contrast(t, A, C, design)
    fst = f2_standins(run, A, C)
    k = {s: len(v) for s, v in prim["clusters"].items()}
    sizes, corr = {s: [1] * k[s] for s in k}, {s: 1.0 for s in k}
    ok = all(fst["plugin_sd"].get(s) is not None and len(fst["centered"].get(s, [])) >= 2 for s in k)
    if ok:
        power = an2.power_projection(fst["plugin_sd"], sizes, seed=derive(run.seeds["final_bootstrap"], 1),
                                    runs=b.power_runs, correlations=corr)
        skew = an2.skew_projection(fst["centered"], sizes, seed=derive(run.seeds["final_bootstrap"], 2),
                                  runs=b.power_runs, correlations=corr)
    else:
        power = skew = {"not_computed": "an F2 stratum has fewer than 2 clusters"}
    frozen = run.inp.manifest1.get("freeze_projection") or {}
    p0 = frozen.get("p_no_meaningful_advantage_at_0", power.get("p_no_meaningful_advantage_at_0"))
    fsr = frozen.get("false_superior_rate", skew.get("false_superior_rate"))
    dec = an2.decide(prim["ci"], p_no_advantage_at_0=p0, false_superior_rate=fsr)
    dec["projection_source"] = "Manifest 1 (freeze time)" if frozen else "recomputed in stage 1 (no freeze-time record)"
    members = {nm: member_summary(t, nm, design) for nm in names}
    return {"stage": "primary", "label": LABEL, "A_star": A, "C_star": C, "C_star_class": rs.cls(C),
            "design": design_summary(design, run.inp.r_dropped), "leave_self_out": lso, "table": t.d, "members": members, "primary": prim,
            "decision": dec, "U_A_star": members[A]["U_R2"], "U_C_star": members[C]["U_R2"], "power_projection": power,
            "skew_projection": skew, "F2_standins": fst,
            "skewness_R2_cluster_differences": {s: an.skewness(list(v.values())) for s, v in prim["clusters"].items()},
            "seeds_used": {"final_primary": run.seeds["final_primary"], "power": derive(run.seeds["final_bootstrap"], 1),
                           "skew": derive(run.seeds["final_bootstrap"], 2)},
            "footnote": f"Simulation SE of Delta: {prim['simulation_se']:.4f} share points"}


# -- stage 2 ------------------------------------------------------------------
def stage_family1(run: Run, prev: dict) -> dict:
    """Protocol v2 6.3: A* against the best member (by S2) of each class (b)-(f) other than C*'s, and the 10% rule's
    L10 = U(A*) - 1.10 U(T*); Holm at 0.05 over the family (k = 5 at most). The ratio's interval is descriptive."""
    t, rs = Table(prev["primary"]["table"]), run.rs
    cc = rs.cls(rs.C_star)
    items, absent = [], []
    for cls in NON_AI_CLASSES:
        if cls == cc:
            continue
        best = rs.class_best(cls)
        if best is None:
            absent.append(cls)
            continue
        r = contrast(t, rs.A_star, best, run.design)
        items.append({"name": best, "class": cls, "tier": rs.members[best]["tier"], "S2": rs.S2(best),
                      "estimate": r["estimate"], "ci": r["ci"], "se": r["se"], "df": r["df"], "p": r["p_two_sided"],
                      "simulation_se": r["simulation_se"], "note": r["note"]})
    T = rs.T_star()
    a_tier = rs.members[rs.A_star]["tier"]
    ten = {"T_star": T, "A_star_tier": a_tier}
    if T is None:
        ten["label"] = "not computable (no tier-1 or tier-2 member other than A*)"
    else:
        l10 = l10_contrast(t, rs.A_star, T, run.design)
        ten.update(T_star_tier=rs.members[T]["tier"], chosen_by="roles.T_star" if rs.roles.get("T_star") else
                   "top S2 among tier 1-2 members other than A*", ratio=ratio_interval(t, rs.A_star, T, run.design),
                   L10={k: l10[k] for k in ("estimate", "ci", "se", "df", "p_two_sided", "simulation_se", "definition")})
        row = {"name": T, "class": "10% rule (L10)", "tier": rs.members[T]["tier"], "S2": rs.S2(T),
               "estimate": l10["estimate"], "ci": l10["ci"], "se": l10["se"], "df": l10["df"], "p": l10["p_two_sided"],
               "simulation_se": l10["simulation_se"], "note": l10["note"], "ten_percent_rule": True}
        if a_tier <= 2:
            ten["label"] = "not needed: A* is executable without a computer"
            ten["descriptive"] = True
        else:
            items.append(row)
    holm = an.holm(items)
    for r in holm["contrasts"]:
        if r.get("ten_percent_rule"):
            ten["label"] = TEN_LABELS[(1 if r["estimate"] > 0 else -1) if r["rejected"] else 0]
            ten["p_adjusted"] = r["p_adjusted"]
    return {"stage": "family1", "C_star_class": cc, "excluded_class": cc, "absent_classes": absent, "holm": holm,
            "confirmatory": True, "ten_percent_rule": ten,
            "seeds_used": {"final_family1": "not used: every Family-1 member is in the stage-1 table (paired, CRN)"}}


# -- stage 3 ------------------------------------------------------------------
ORACLE_ENTRY = "run_target"
VERSIONS = ("common", "with_league")      # protocol v2 6.4: (i) common attackers only; (ii) (i) plus the league attackers
_ALIASES = {"S_adv": ("s_adv", "share"), "S_adv_se": ("s_adv_se", "se"), "cstar": ("c_star", "best"),
            "attackers": ("per_attacker", "table")}


def _norm_version(d) -> dict:
    d = dict(d)
    for k, al in _ALIASES.items():
        if k not in d:
            for a in al:
                if a in d:
                    d[k] = d[a]
                    break
    if not isinstance(d.get("S_adv"), (int, float)) or not math.isfinite(float(d["S_adv"])):
        raise ValueError(f"oracle_lite returned no finite S_adv (keys {sorted(d)})")
    return d


def _normalize_oracle(res) -> dict:
    """oracle_lite's per-target result as {"common": {...}, "with_league": {...} or None, ...}. A version holds
    S_adv (d's role-averaged share against c*, chosen per role), S_adv_se and optionally S_adv_seller,
    S_adv_buyer, U_cstar, efficiency, deal_rate, cstar, attackers, search_runs, capped. Accepted shapes: the two
    versions under "common"/"with_league" (or "i"/"ii", or inside "versions"), or one flat version (= common)."""
    if hasattr(res, "summary") and callable(res.summary):
        res = res.summary()
    elif hasattr(res, "as_dict"):
        res = res.as_dict()
    elif dataclasses.is_dataclass(res):
        res = dataclasses.asdict(res)
    d = dict(res)
    v = d.pop("versions", None) or d
    common = v.get("common", v.get("i"))
    league = v.get("with_league", v.get("ii"))
    out = {k: x for k, x in d.items() if k not in ("common", "with_league", "i", "ii")}
    if common is None:
        out = {"timings": d.get("timings")}
        common = d
    out["common"] = _norm_version(common)
    out["with_league"] = _norm_version(league) if league is not None else None
    return _clean(_protocol_versions(out))


def _protocol_versions(out: dict) -> dict:
    """Protocol v2 6.4 and 7: version (i) is the fixed suite plus the per-target search WITHOUT the white-box
    attacker; version (ii) adds the league attackers; the white-box is reported separately. oracle_lite's
    ``run_target`` returns its groups "nonleague" and "all" as the two versions, and both include the white-box.
    They are rebuilt here from the per-group, per-role records of its summary (groups "common" and "league",
    each already re-evaluated at the final n). Across groups, c* per attacker role is the group winner with the
    higher own share; winners within the tie band (score2.TIE_SHARE share points) go to the lower share of d.
    The versions as oracle_lite returned them are kept under "with_whitebox". Results without group records
    (the mock oracle of dry runs) are returned unchanged."""
    from .score2 import TIE_SHARE
    summ = out.get("summary") or {}
    att = summ.get("attackers") or {}
    if not isinstance(att.get("common"), dict) or "seller" not in att["common"]:
        return out

    def names(g):
        s, b = att[g]["name"].split(":", 1)[1].split("|")
        return {"seller": s, "buyer": b}

    def version(groups):
        groups = [g for g in groups if isinstance(att.get(g), dict) and "seller" in att[g]]
        pick, plain = {}, {}
        for r in ("seller", "buyer"):                         # r = the attacker's role
            cands = [dict(att[g][r], group=g, name=names(g)[r]) for g in groups]
            top = max(c["attacker"] for c in cands)
            pick[r] = min((c for c in cands if c["attacker"] >= top - TIE_SHARE), key=lambda c: c["d"])
            plain[r] = max(cands, key=lambda c: c["attacker"])
        n = sum(pick[r]["n"] for r in pick)
        return {"S_adv": 0.5 * (pick["seller"]["d"] + pick["buyer"]["d"]),
                "S_adv_se": 0.5 * math.sqrt(pick["seller"]["d_se"] ** 2 + pick["buyer"]["d_se"] ** 2),
                "S_adv_seller": pick["buyer"]["d"], "S_adv_buyer": pick["seller"]["d"],   # d sells when c* buys
                "U_cstar": 0.5 * (pick["seller"]["attacker"] + pick["buyer"]["attacker"]),
                "efficiency": sum(pick[r]["efficiency"] * pick[r]["n"] for r in pick) / n,
                "deal_rate": 0.5 * (pick["seller"]["deal_rate"] + pick["buyer"]["deal_rate"]),
                "cstar": {"vs_d_seller": pick["buyer"]["name"], "vs_d_buyer": pick["seller"]["name"]},
                "cstar_groups": {"vs_d_seller": pick["buyer"]["group"], "vs_d_buyer": pick["seller"]["group"]},
                "S_adv_no_tie": 0.5 * (plain["seller"]["d"] + plain["buyer"]["d"]),
                "groups": groups, "capped": bool(out.get("capped"))}

    search = summ.get("search") or {}
    k = min((len(search.get(r) or []) for r in ("seller", "buyer")), default=0)
    runs = [{"S_adv": 0.5 * (search["seller"][i]["best_d"] + search["buyer"][i]["best_d"])} for i in range(k)
            if search["seller"][i].get("best_d") is not None and search["buyer"][i].get("best_d") is not None]
    res = dict(out)
    res["with_whitebox"] = {"common": out["common"], "with_league": out.get("with_league")}
    res["common"] = dict(version(["common"]), search_runs=runs)
    res["with_league"] = version(["common", "league"]) if isinstance(att.get("league"), dict) else None
    wb = (summ.get("groups") or {}).get("whitebox")
    res["whitebox"] = None if not wb else {k2: wb.get(k2) for k2 in ("S_adv", "S_adv_se", "attacker", "cstar", "S_adv_no_tie")}
    res["all_candidates"] = {"S_adv": summ.get("S_adv"), "S_adv_se": summ.get("S_adv_se"), "cstar": summ.get("cstar")}
    return res


def _call_oracle_lite(spec, *, config, select_seed, reeval_seed, budget: dict, attackers):
    """``oracle_lite.run_target(spec, **kw)``, passing only the keywords its signature accepts (config,
    select_seed, reeval_seed, budget, league_attackers, time_cap_s)."""
    import importlib
    oracle_lite = importlib.import_module(__package__ + ".oracle_lite")   # via sys.modules (tests may substitute it)
    fn = getattr(oracle_lite, ORACLE_ENTRY)
    kw = dict(config=config, select_seed=select_seed, reeval_seed=reeval_seed, budget=budget, league_attackers=attackers,
              time_cap_s=budget["time_cap_s"])
    sig = inspect.signature(fn)
    if not any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values()):
        kw = {k: v for k, v in kw.items() if k in sig.parameters}
    return fn(spec, **kw)


TIE_SHARE = 0.5          # protocol v2 1: attackers within 0.5 share points of the best own payoff are tied


def _mock_version(spec, menu, budget, select_seed, reeval_seed) -> dict:
    rows = []
    for a in menu:
        r = play_both(spec, a, budget["search_n"], select_seed)
        rows.append({"name": a.name, "d_seller": r["u_seller"], "d_buyer": r["u_buyer"],
                     "U_c_vs_d_seller": r["opp_u_seller"], "U_c_vs_d_buyer": r["opp_u_buyer"]})

    def pick(role, tie):
        own = [x[f"U_c_vs_d_{role}"] for x in rows]
        if not tie:
            return int(np.argmax(own))
        tied = [k for k, v in enumerate(own) if v >= max(own) - TIE_SHARE]
        return min(tied, key=lambda k: (rows[k][f"d_{role}"], k))       # ties go to the lower U(d; c)
    out = {}
    for tie in (True, False):
        ks, kb = pick("seller", tie), pick("buyer", tie)
        fs, fb = play_both(spec, menu[ks], budget["reeval_n"], reeval_seed), play_both(spec, menu[kb], budget["reeval_n"], reeval_seed)
        se = lambda x: float(x.std(ddof=1) / math.sqrt(x.size))  # noqa: E731
        out[tie] = {"S_adv": 0.5 * (fs["u_seller"] + fb["u_buyer"]), "S_adv_se": 0.5 * math.hypot(se(fs["x"]), se(fb["x"])),
                    "S_adv_seller": fs["u_seller"], "S_adv_buyer": fb["u_buyer"],
                    "U_cstar": 0.5 * (fs["opp_u_seller"] + fb["opp_u_buyer"]),
                    "cstar": {"vs_d_seller": rows[ks]["name"], "vs_d_buyer": rows[kb]["name"]}}
    return dict(out[True], S_adv_no_tie=out[False]["S_adv"], cstar_no_tie=out[False]["cstar"], attackers=rows, capped=False)


def mock_oracle(spec, *, config, select_seed, reeval_seed, budget: dict, attackers=None):
    """MOCK oracle for dry runs (not oracle_lite): a small common menu (hardliners, time-dependent tactics, PP, D,
    d's clone); version (ii) adds the given league attackers. c* is chosen per role by its own payoff at
    n = search_n, then re-evaluated at n = reeval_n on the re-evaluation seed."""
    from .baselines import boulware_spec, conceder_spec, hardliner_spec, linear_spec
    from .theory_delegates import d_spec, pp_spec
    t0 = time.perf_counter()
    menu = [hardliner_spec(f"mock_hard{m}", margin=m) for m in (10, 25, 40)] + \
        [boulware_spec("mock_boulware"), conceder_spec("mock_conceder"), linear_spec("mock_linear"), pp_spec("mock_PP"),
         d_spec("mock_D"), StrategySpec("clone", spec.factory)]
    out = {"common": _mock_version(spec, menu, budget, select_seed, reeval_seed),
           "with_league": _mock_version(spec, menu + list(attackers or []), budget, select_seed, reeval_seed)
           if attackers else None, "mock": "MOCK oracle (dry run only)"}
    out["timings"] = {"total": time.perf_counter() - t0}
    return out


def _oracle_task(i: int) -> dict:
    c = context()
    name = c["targets"][i]
    fn = mock_oracle if c["source"] == "mock" else _call_oracle_lite
    t0 = time.perf_counter()
    out = {"name": name, "errors": {}}
    own = c["authors"].get(name)
    attackers = [sp for au, sp in c["attackers"] if own is None or au != own]     # own-agent exclusion (protocol v2 1)
    out["league_attackers"] = {"used": len(attackers), "excluded_own_agent": len(c["attackers"]) - len(attackers)}
    if c.get("deadline") and name not in c["protected"] and time.time() > c["deadline"]:
        return {"name": name, "errors": {}, "failed": False, "not_run": "time", "result": None,
                "timings": {"task_total": 0.0}}
    F1._guarded(out, "result", lambda: _normalize_oracle(fn(
        c["specs"][name], config=E2, select_seed=c["select"], reeval_seed=c["reeval"], budget=c["budget"],
        attackers=attackers)))
    out["failed"] = out["result"] is None
    if out["failed"]:
        out["error"] = out["errors"]["result"]
    out["timings"] = {"task_total": time.perf_counter() - t0}
    return _clean(out)


def protected_targets(rs: RankingSet) -> list:
    """Targets that always run: A*, C*, the island champions and the class bests (protocol v2 7)."""
    head = [rs.A_star, rs.C_star, rs.roles["island_champions"]["I"], rs.roles["island_champions"]["II"]]
    return [nm for nm in dict.fromkeys(head + [rs.class_best(c) for c in NON_AI_CLASSES]) if nm]


def oracle_order(rs: RankingSet) -> list:
    """Protocol v2 7: A*, C*, the island champions, the class bests, the distilled A*, then the rest."""
    head = [rs.A_star, rs.C_star, rs.roles["island_champions"]["I"], rs.roles["island_champions"]["II"]]
    head += [rs.class_best(c) for c in NON_AI_CLASSES] + [rs.roles.get("distilled")]
    head = [nm for nm in dict.fromkeys(head) if nm]
    return head + [nm for nm in rs.members if nm not in head]


def stage_exploitability(run: Run, prev: dict) -> dict:
    p1, rs = prev["primary"], run.rs
    targets = run.targets("exploitability")

    def note(r, k):
        what = (f"FAILED: {r['error']}" if r["failed"] else "not run (time)" if r.get("not_run") else
                f"S_adv {r['result']['common']['S_adv']:.2f}")
        run.log(f"  oracle {k}/{len(targets)}: {r['name']} {what} ({r['timings']['task_total']:.0f} s)")
    res = _checkpointed(run, "exploitability", _oracle_task, targets,
                        dict(targets=targets, specs=run.specs, budget=run.budget.oracle(), source=run.oracle_source,
                             select=run.seeds["final_oracle_select"], reeval=run.seeds["final_oracle_reeval"],
                             attackers=run.attackers, authors={nm: m.get("author") for nm, m in rs.members.items()},
                             deadline=run.oracle_deadline, protected=set(protected_targets(rs))),
                        note, first=targets)
    per, failures = {}, {}
    for r in res:
        nm, mem = r["name"], p1["members"][r["name"]]
        base = {"U_R2": mem["U_R2"], "tier": rs.members[nm]["tier"], "class": rs.cls(nm),
                "deal_rate_R2": {"seller": mem["deal_seller"], "buyer": mem["deal_buyer"]},
                "walk_rate_R2": {"seller": mem["walk_self_seller"], "buyer": mem["walk_self_buyer"]},
                "mean_agreement_round_R2": mem["mean_agreement_round"]}
        if r.get("not_run"):
            per[nm] = dict(base, failed=True, not_run="time", S_adv=None, X=None,
                           oracle_weakness=["not run (time): the stage passed its pre-specified deadline (protocol v2 7)"])
            continue
        if r["failed"]:
            failures[nm] = r["error"]
            per[nm] = dict(base, failed=True, S_adv=None, X=None, oracle_weakness=[f"oracle raised {r['error']}"])
            continue
        o, lg = r["result"]["common"], r["result"]["with_league"]
        sr = o.get("search_runs")
        runs = [x.get("S_adv") for x in (sr if isinstance(sr, list) else []) if isinstance(x, dict)]
        per[nm] = dict(base, failed=False, S_adv=o["S_adv"], S_adv_se=o.get("S_adv_se"), X=mem["U_R2"] - o["S_adv"],
                       S_adv_no_tie=o.get("S_adv_no_tie"), league_attackers=r.get("league_attackers"),
                       S_adv_seller=o.get("S_adv_seller"), S_adv_buyer=o.get("S_adv_buyer"), U_cstar=o.get("U_cstar"),
                       efficiency_vs_cstar=o.get("efficiency"), cstar=o.get("cstar"), capped=bool(o.get("capped")),
                       search_run_spread=(max(runs) - min(runs)) if len(runs) > 1 else None,
                       S_adv_with_league=lg["S_adv"] if lg else None, X_with_league=(mem["U_R2"] - lg["S_adv"]) if lg else None,
                       cstar_with_league=lg.get("cstar") if lg else None,
                       S_adv_whitebox=(r["result"].get("whitebox") or {}).get("S_adv"),
                       S_adv_all_candidates=(r["result"].get("all_candidates") or {}).get("S_adv"),
                       oracle_weakness=(["capped (time cap reached)"] if o.get("capped") else []))
    ok = {nm: v for nm, v in per.items() if not v["failed"]}
    roles = {"A_star": rs.A_star, "C_star": rs.C_star, "A_star_I": rs.roles["island_champions"]["I"],
             "A_star_II": rs.roles["island_champions"]["II"], "distilled": rs.roles.get("distilled")}
    keys = ("U_R2", "S_adv", "S_adv_se", "X", "search_run_spread", "S_adv_with_league")
    cmp_ = {k: ({"name": v, **{kk: ok[v][kk] for kk in keys}} if v in ok else {"name": v}) for k, v in roles.items() if v}
    if rs.A_star in ok and rs.C_star in ok:
        cmp_["difference_S_adv_A_minus_C"] = ok[rs.A_star]["S_adv"] - ok[rs.C_star]["S_adv"]
    return {"stage": "exploitability", "label": "key secondary, descriptive: S_adv is d's share against the attacker "
            "that earns the most for itself, chosen per role; version (i) common attackers, (ii) plus the league "
            "attackers; X = U(d; R2) - S_adv(d) is never used alone; robustness is the pair (U, S_adv) (protocol v2 6.4)",
            "oracle_source": run.oracle_source, "budget": run.budget.oracle(),
            "seeds_used": {"final_oracle_select": run.seeds["final_oracle_select"],
                           "final_oracle_reeval": run.seeds["final_oracle_reeval"]},
            "targets": targets, "per_target": per, "failures": failures, "roles": cmp_,
            "frontier": F1._frontier({nm: (v["U_R2"], v["S_adv"]) for nm, v in ok.items()}),
            "frontier_version": "common", "raw": {r["name"]: r for r in res}}


# -- stage 4 ------------------------------------------------------------------
def _learning_task(i: int) -> dict:
    c = context()
    name = c["targets"][i]
    out = {"name": name, "errors": {}}

    def go():
        rows = [play_both(c["specs"][name], o, c["n"], s) for o, s in zip(c["opponents"], c["seeds"])]
        return {k: [float(r["x"].mean()) if k == "u" else r[k] for r in rows]
                for k in ("u", "u_seller", "u_buyer", "deal_seller", "deal_buyer", "invalid", "ir")}
    F1._guarded(out, "per_opponent", go)
    out["failed"] = out["per_opponent"] is None
    return _clean(out)


def _trend(gs, us) -> float | None:
    g, u = np.asarray(gs, float), np.asarray(us, float)
    return float(np.polyfit(g, u, 1)[0]) if g.size >= 2 and np.ptp(g) > 0 else None


def stage_learning(run: Run, prev: dict) -> dict:
    targets, design = run.targets("learning"), run.design
    if not targets:
        return {"stage": "learning", "note": "no learning file in the ranking set", "per_leader": {}, "islands": {}}
    seeds = run.r_seeds("final_learning")
    res = _checkpointed(run, "learning", _learning_task, targets,
                        dict(targets=targets, specs=run.leaders, opponents=run.r_specs, n=run.budget.n_learning, seeds=seeds))
    opp = [s.name for s in run.r_specs]
    per = {}
    for r in res:
        if r["failed"]:
            per[r["name"]] = {"failed": True, "error": r["errors"]["per_opponent"]}
            continue
        u = dict(zip(opp, r["per_opponent"]["u"]))
        cv = cluster_values(u, design)
        om = opponent_weights(design)
        per[r["name"]] = {"failed": False, "U_R2": float(sum(w * u[o] for o, w in om.items())),
                          "U_stratum": {s: float(np.mean(list(v.values()))) for s, v in cv.items()},
                          "violations": int(sum(r["per_opponent"]["invalid"]) + sum(r["per_opponent"]["ir"]))}
    islands = {}
    for m in run.inp.learning:
        v = per[m["name"]]
        extra = {k: m[k] for k in ("S2", "U_F2", "S_adv", "S_adv_fixed_suite", "S_adv_odev") if k in m}
        islands.setdefault(m["island"], []).append({"generation": m["generation"], "leader": m["name"],
                                                    "U_R2": v.get("U_R2"), "U_stratum": v.get("U_stratum"), **extra})
    summary = {}
    for isl, rows in islands.items():
        okr = [r for r in rows if r["U_R2"] is not None]
        if okr:
            best = max(okr, key=lambda r: r["U_R2"])
            summary[isl] = {"first": okr[0]["U_R2"], "last": okr[-1]["U_R2"], "last_minus_first": okr[-1]["U_R2"] - okr[0]["U_R2"],
                            "slope_per_generation": _trend([r["generation"] for r in okr], [r["U_R2"] for r in okr]),
                            "best_generation": best["generation"], "best_leader": best["leader"],
                            "final_leader_is_best_on_R2": best["leader"] == okr[-1]["leader"]}
    ou = {r["name"]: dict(zip(opp, r["per_opponent"]["u"])) for r in res if not r["failed"]}
    for isl, rows in islands.items():
        okr = [r for r in rows if r["leader"] in ou]
        if len(okr) >= 2 and okr[0]["leader"] != okr[-1]["leader"]:
            x = _diffs(cluster_values(ou[okr[-1]["leader"]], design), cluster_values(ou[okr[0]["leader"]], design))   # leaders: no leave-self-out
            c = an2.stratified_contrast(_sorted_x(x))
            summary[isl]["last_minus_generation0"] = {k: c[k] for k in ("estimate", "ci", "df", "se")}
    return {"stage": "learning", "label": "descriptive: every generation's island leaders on R2 (U only)",
            "n": run.budget.n_learning, "seeds_used": {"final_learning": run.seeds["final_learning"]},
            "per_leader": per, "islands": islands, "summary": summary,
            "failures": {nm: v["error"] for nm, v in per.items() if v["failed"]}}


# -- stage 5 ------------------------------------------------------------------
def _meta_task(i: int) -> dict:
    """Member i sells to every member j (common random numbers within each unordered pair)."""
    c = context()
    me, specs, n, base = c["targets"][i], c["specs"], c["n"], c["seed"]
    sell, buy, bad = [], [], []
    for j, nm in enumerate(c["targets"]):
        seed = derive(base, META_TAG, min(i, j), max(i, j))
        r = play_matches(specs[me], specs[nm], E2, n, seed, strategy_seeds=(derive(seed, 1), derive(seed, 2)))
        sell.append(float(_share(r.seller_payoff[:, 0]).mean()))
        if j == i:
            self_eff = float(_share((r.values - r.costs)[:, 0] * r.deal[:, 0]).mean())
        buy.append(float(_share(r.buyer_payoff[:, 0]).mean()))
        if r.invalid_seller or r.ir_violations_seller or r.invalid_buyer or r.ir_violations_buyer:
            bad.append(f"{me!r} sells to {nm!r}")
    if bad:
        raise InvalidPlay("final evaluation 2 refused: invalid or individually irrational actions in the meta-game: "
                          + "; ".join(bad))
    return {"name": me, "sell": sell, "buy_of_opponent": buy, "self_efficiency": self_eff}


def _spearman(x, y):
    from scipy.stats import spearmanr
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.size < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    return float(spearmanr(x, y)[0])


def stage_population(run: Run, prev: dict) -> dict:
    p1, rs, design = prev["primary"], run.rs, run.design
    names = run.targets("population")
    rows = {r["name"]: r for r in _checkpointed(run, "population", _meta_task, names,
                                                dict(targets=names, specs=run.specs, n=run.budget.n_meta,
                                                     seed=run.seeds["final_population"]))}
    k = len(names)
    M = np.array([[0.5 * (rows[names[i]]["sell"][j] + rows[names[j]]["buy_of_opponent"][i]) for j in range(k)]
                  for i in range(k)])
    if k <= 14:
        eqs, how = mg.symmetric_nash_support_enumeration(M), "support enumeration (exact)"
    else:
        eqs, how = mg.symmetric_nash_approx(M, n_starts=run.budget.nash_starts,
                                            seed=derive(run.seeds["final_population"], 1)), "replicator + polishing (approximate)"
    nz = lambda x: {names[i]: float(x[i]) for i in np.flatnonzero(np.asarray(x) > 1e-6)}  # noqa: E731
    eq = [{"mixture": nz(e.x), "payoff": e.payoff, "epsilon": e.epsilon} for e in eqs[:10]]
    rep = mg.replicator_dynamics(M)
    try:
        na = mg.nash_average(M)
        nash_avg = {"ratings": dict(zip(names, na.ratings.tolist())), "mixture": nz(na.p), "unique": na.unique,
                    "rating_bounds": dict(zip(names, na.rating_bounds.tolist())) if na.rating_bounds is not None else None}
    except (RuntimeError, ValueError) as e:      # an LP failure is reported, not fatal (descriptive)
        nash_avg = {"error": repr(e)}
    self_play = {nm: {"share": float(M[i, i]), "efficiency": rows[nm]["self_efficiency"]} for i, nm in enumerate(names)}
    bas = mg.replicator_basins(M, n_starts=run.budget.basin_starts, seed=derive(run.seeds["final_population"], 2))
    vs_nash = None
    if eqs:
        f = M @ eqs[0].x
        vs_nash = {nm: {"payoff_vs_nash": float(f[i]), "regret": float(f[i] - eqs[0].payoff)} for i, nm in enumerate(names)}
    # hardest opponents: per R2 cluster, the ranking set's shares against it
    t = Table(p1["table"])
    cvs = {nm: cv(t, nm, design) for nm in names}
    hard = []
    for s, cl in _clusters(design).items():
        for c in cl:
            got = [nm for nm in names if c in cvs[nm].get(s, {})]          # leave-self-out can drop a cluster
            v = np.array([cvs[nm][s][c] for nm in got])
            below = np.mean([cvs[nm][s][c] < p1["members"][nm]["U_R2"] for nm in got])
            hard.append({"stratum": s, "cluster": c, "mean": float(v.mean()), "sd": float(v.std(ddof=1)) if v.size > 1 else None,
                         "min": float(v.min()), "max": float(v.max()), "best_member": got[int(v.argmax())],
                         "worst_member": got[int(v.argmin())], "share_of_members_below_own_U": float(below),
                         "A_star": cvs[rs.A_star].get(s, {}).get(c), "C_star": cvs[rs.C_star].get(s, {}).get(c)})
    hard.sort(key=lambda r: r["mean"])
    opp_u = {nm: t.u(nm) for nm in names}
    lowest5 = {nm: sorted(opp_u[nm], key=opp_u[nm].get)[:5] for nm in names}
    med = {o: float(np.median([opp_u[nm][o] for nm in names])) for o in t.opponents}
    lowest_median = [{"opponent": o, "median_share": med[o]} for o in sorted(med, key=med.get)[:10]]
    ac = {}
    for nm, key in ((rs.A_star, "A_star"), (rs.C_star, "C_star")):
        ac[key] = {"name": nm, "U_stratum": p1["members"][nm]["U_stratum"], "clusters": cvs[nm]}
    ac["difference_clusters"] = p1["primary"]["clusters"]
    ex = prev.get("exploitability", {}).get("per_target", {})
    pts = [(nm, p1["members"][nm]) for nm in names if ex.get(nm, {}).get("S_adv") is not None]
    spread = [max(m["U_stratum"].values()) - min(m["U_stratum"].values()) for _, m in pts]
    sd = [float(np.std(list(m["U_stratum"].values()), ddof=1)) if len(m["U_stratum"]) > 1 else 0.0 for _, m in pts]
    sadv, xx = [ex[nm]["S_adv"] for nm, _ in pts], [ex[nm]["X"] for nm, _ in pts]
    var_vs = {"n_members": len(pts), "spearman": {"range_vs_S_adv": _spearman(spread, sadv), "range_vs_X": _spearman(spread, xx),
                                                  "sd_vs_S_adv": _spearman(sd, sadv), "sd_vs_X": _spearman(sd, xx)},
              "rows": {nm: {"stratum_range": sp, "stratum_sd": d, "consistency": m["consistency"], "S_adv": s, "X": x}
                       for (nm, m), sp, d, s, x in zip(pts, spread, sd, sadv, xx)},
              "definition": "range and SD of the four stratum shares; Spearman across the ranking set (protocol v2 6.4)"}
    return {"stage": "population", "label": "descriptive", "members": names, "meta_matrix": M.tolist(),
            "meta_n": run.budget.n_meta, "nash": {"method": how, "equilibria": eq, "members_vs_nash": vs_nash},
            "replicator": {"end_state": nz(rep.x), "converged": rep.converged, "time_average": nz(rep.time_average),
                           "exploitability": rep.exploitability, "cycling": rep.cycling},
            "basins": [{"state": nz(bb.state), "share": bb.share, "is_nash": bb.is_nash} for bb in bas.basins[:10]],
            "basins_nonconverged_share": bas.nonconverged_share, "nash_averaging": nash_avg, "self_play": self_play,
            "hardest_clusters": hard, "lowest5_per_member": lowest5, "lowest_median_R2_opponents": lowest_median,
            "A_star_C_star": ac,
            "variation_vs_exploitability": var_vs, "seeds_used": {"final_population": run.seeds["final_population"]}}


# -- stage 6 ------------------------------------------------------------------
def stage_sensitivity(run: Run, prev: dict) -> dict:
    p1, rs, design, b = prev["primary"], run.rs, run.design, run.budget
    t = Table(p1["table"])
    A = rs.A_star
    x_cl = p1["primary"]["clusters"]
    x = _sorted_x(x_cl)
    out = {"stage": "sensitivity", "label": "descriptive sensitivity analyses: unadjusted, no verdict labels"}
    out["bootstrap"] = an2.cluster_bootstrap(x, B=b.bootstrap_B, seed=run.seeds["final_bootstrap"])
    pci, bci = p1["primary"]["ci"], out["bootstrap"]["ci"]
    out["bootstrap"]["disagrees_with_primary"] = (None if any(v is None for v in (*pci, *bci)) else
                                                  bool((bci[0] > 0) != (pci[0] > 0) or (bci[1] < MARGIN) != (pci[1] < MARGIN)))
    out["leave_one_cluster_out"] = {s: an2.leave_one_cluster_out(x_cl, s) for s in STRATA if s in x_cl}
    out["dirichlet"] = an2.dirichlet_reweighting(x, draws=b.dirichlet_draws, seed=run.seeds["final_sensitivity"])
    noh = {s: v for s, v in x.items() if s != "H_R"}
    if noh:
        r = an2.stratified_contrast(noh, weights=WEIGHTS_NO_H)
        out["delta_without_H"] = {k: r[k] for k in ("estimate", "se", "df", "ci", "weights", "note")}
        out["delta_without_H"]["label"] = an2.decide(r["ci"])["label"]
    out["per_stratum"] = an.stratum_deltas(x)
    out["per_role"] = {role: {k: v for k, v in contrast(t, A, rs.C_star, design, key=f"u_{role}").items()
                              if k in ("estimate", "ci", "df", "se")} for role in (SELLER, BUYER)}
    out["per_H_variant"] = {}
    H = an2.H_R
    for v in ("A", "B", "K"):
        d = _diffs(cv(t, A, design, h_variants=(v,), strata=(H,)), cv(t, rs.C_star, design, h_variants=(v,), strata=(H,)))
        if d.get(H):
            out["per_H_variant"][v] = an.linear_combination({H: [d[H][c] for c in sorted(d[H])]}, {H: 1.0})
    out["carried_by"] = an2.carried_by(x, p1["decision"]["verdict"])
    k = _diffs(cv(t, A, design, h_variants=("K",), strata=(H,)), cv(t, rs.C_star, design, h_variants=("K",), strata=(H,)))
    kd, ld = [k[H][c] for c in sorted(k.get(H, {}))], x.get(an2.L_R, [])
    if len(kd) or len(ld):
        r = an2.delta_clean(kd, ld)
        out["delta_clean"] = {kk: r[kk] for kk in ("estimate", "ci", "df", "se", "weights", "note", "definition")}
    winners = rs.roles.get("control_winners") or {}
    if winners:
        ks = sorted(winners, key=str)
        ml = an2.method_level(cluster_values(t.u(A), design), [cluster_values(t.u(winners[k]), design) for k in ks])
        out["method_level"] = {kk: ml[kk] for kk in ("centre", "deltas", "median", "min", "max", "ci", "df", "se",
                                                     "n_seeds", "note", "statement")}
        out["method_level"]["seeds"] = ks
    i1, i2 = rs.roles["island_champions"]["I"], rs.roles["island_champions"]["II"]
    out["islands"] = ({"A_star_I": i1, "A_star_II": i2, **{k: v for k, v in contrast(t, i1, i2, design).items()
                                                           if k in ("estimate", "ci", "df", "se", "p_two_sided", "simulation_se")}}
                      if i1 != i2 else {"note": "one strategy champions both islands"})
    der = {f"ablation:{k}": v for k, v in rs.ablations().items()}
    if rs.roles.get("distilled"):
        der["distilled"] = rs.roles["distilled"]
    out["derivatives"] = {}
    for k, nm in der.items():
        r = contrast(t, A, nm, design)
        out["derivatives"][k] = {"name": nm, "tier": rs.members[nm]["tier"], "A_star_minus": r["estimate"], "ci": r["ci"],
                                 "df": r["df"], "simulation_se": r["simulation_se"],
                                 "ratio": ratio_interval(t, A, nm, design)}
    out["S2_vs_U"] = {nm: {"S2": m.get("S2"), "U_R2": p1["members"][nm]["U_R2"],
                           "gap": None if m.get("S2") is None else p1["members"][nm]["U_R2"] - m["S2"]}
                      for nm, m in rs.members.items()}
    out["seeds_used"] = {"final_bootstrap": run.seeds["final_bootstrap"], "final_sensitivity": run.seeds["final_sensitivity"]}
    return out


STAGE_FUNCS = {"primary": stage_primary, "family1": stage_family1, "exploitability": stage_exploitability,
               "learning": stage_learning, "population": stage_population, "sensitivity": stage_sensitivity}


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
def _f(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{d}f}"


def _pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def flags(stages: dict) -> list:
    out = [f"underpowered stratum {s} ({v['clusters']} clusters < {v['minimum']})"
           for s, v in stages["primary"]["design"]["strata"].items() if v["underpowered"]]
    if stages.get("sensitivity"):
        out += stages["sensitivity"]["carried_by"].get("flags", [])
    return out


def headline(stages: dict) -> str:
    p1 = stages["primary"]
    pr, dec = p1["primary"], p1["decision"]
    s = (f"Delta = U(A*; R2) - U(C*; R2) = {_f(pr['estimate'])} share points of the pie (95% CI {_f(pr['ci'][0])} to "
         f"{_f(pr['ci'][1])}; m = {MARGIN}): {dec['label_with_power']}.")
    nh = (stages.get("sensitivity") or {}).get("delta_without_H")
    if nh:
        s += f" Without H: {_f(nh['estimate'])} (95% CI {_f(nh['ci'][0])} to {_f(nh['ci'][1])})."
    ten = (stages.get("family1") or {}).get("ten_percent_rule") or {}
    rr = ten.get("ratio") or {}
    if rr.get("ratio") is not None:
        ci = rr.get("ci") or [None, None]
        s += (f" 10% rule (A* over T* = {ten['T_star']}, tier {ten.get('T_star_tier')}): U ratio - 1 = {_pct(rr['ratio'])} "
              f"(95% CI {_pct(ci[0])} to {_pct(ci[1])}): {ten.get('label')}.")
    fl = flags(stages)
    s += (" Flags: " + "; ".join(fl) + ".") if fl else " No flag fires."
    s += (f" U(A*; R2) = {_f(p1['U_A_star'], 1)}%, U(C*; R2) = {_f(p1['U_C_star'], 1)}% of the pie; strategy level, "
          "conditional on one league run.")
    return s


def assemble_results(run: Run, stages: dict, started: dict, out: Path) -> dict:
    p1, f1 = stages["primary"], stages["family1"]
    ex = stages.get("exploitability") or {}
    return {"format": FORMAT_RESULTS, "mode": started["mode"], "started_utc": started["started_utc"],
            "finished_utc": _utc(), "headline": headline(stages), "verdict": p1["decision"],
            "primary": {k: p1["primary"].get(k) for k in ("estimate", "se", "df", "ci", "p_two_sided", "p_one_sided",
                                                           "weights", "note", "simulation_se")},
            "unit": "share of the pie (%)", "expected_pie_points": PIE, "A_star": p1["A_star"], "C_star": p1["C_star"],
            "U_A_star": p1["U_A_star"], "U_C_star": p1["U_C_star"],
            "U_points": {"A_star": points_from_share(p1["U_A_star"]).item(), "C_star": points_from_share(p1["U_C_star"]).item()},
            "family1": [{k: r.get(k) for k in ("name", "class", "estimate", "ci", "p", "p_adjusted", "rejected", "conclusion")}
                        for r in f1["holm"]["contrasts"]],
            "ten_percent_rule": {"T_star": f1["ten_percent_rule"].get("T_star"), "label": f1["ten_percent_rule"].get("label"),
                                 "ratio": (f1["ten_percent_rule"].get("ratio") or {}).get("ratio"),
                                 "ci": (f1["ten_percent_rule"].get("ratio") or {}).get("ci"),
                                 "L10": f1["ten_percent_rule"].get("L10")},
            "delta_without_H": (stages["sensitivity"].get("delta_without_H") or {}),
            "S_adv_with_league": {nm: v.get("S_adv_with_league") for nm, v in ex.get("per_target", {}).items()},
            "flags": flags(stages), "S_adv": {nm: v.get("S_adv") for nm, v in ex.get("per_target", {}).items()},
            "X": {nm: v.get("X") for nm, v in ex.get("per_target", {}).items()}, "frontier": ex.get("frontier"),
            "oracle_failures": ex.get("failures"), "oracle_source": run.oracle_source,
            "stage_files": {s: {"file": STAGE_FILES[s], "sha256": sha256_file(out / STAGE_FILES[s])} for s in STAGES},
            "started": started}


def summary_md(res: dict) -> str:
    L = ["# Final evaluation, iteration 2", "", f"Mode: {res['mode']}. Started {res['started_utc']}, finished "
         f"{res['finished_utc']}. Payoffs are shares of the pie (%); E[v - c] = {res['expected_pie_points']:.4f} points.",
         "", "## Headline", "", res["headline"], "", "## Family 1 (Holm, 0.05, two-sided; directional)", ""]
    L += [f"- A* vs {r['name']} ({r['class']}): {_f(r['estimate'])} (95% CI {_f(r['ci'][0])} to {_f(r['ci'][1])}), "
          f"Holm-adjusted p = {_f(r['p_adjusted'], 4)}: {r['conclusion']}" for r in res["family1"]] or ["- (no contrasts)"]
    tp = res["ten_percent_rule"]
    L += ["", "## The 10% rule", "", f"- A* over T* = {tp.get('T_star')}: {_pct(tp.get('ratio'))} (95% CI "
          f"{', '.join(_pct(x) for x in (tp.get('ci') or [None, None]))}; Fieller-type, descriptive): {tp.get('label')}"]
    if res.get("S_adv"):
        L += ["", f"## Exploitability (descriptive; oracle: {res['oracle_source']})", ""]
        L += [f"- {nm}: S_adv {_f(v)} (with league attackers {_f(res['S_adv_with_league'].get(nm))}), X {_f(res['X'].get(nm))}" + (" (oracle failed)" if nm in (res.get("oracle_failures") or {}) else "")
              for nm, v in res["S_adv"].items()]
        L += ["", f"Frontier of (U, S_adv): {', '.join(res['frontier'] or [])}."]
    L += ["", "Stage files: " + ", ".join(f"{v['file']} ({v['sha256'][:12]})" for v in res["stage_files"].values()), ""]
    return "\n".join(L)


# ---------------------------------------------------------------------------
# Guard and orchestration
# ---------------------------------------------------------------------------
def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def started_record(inp: Inputs, seeds: Seeds2, budget: Budget, mode: str, sources: dict) -> dict:
    root = inp.root
    code = {f: sha256_file(root / f) for f in ("src/negotiation/final2.py", "src/negotiation/final.py",
                                                 "src/negotiation/analysis.py", "src/negotiation/metagame.py",
                                                 "src/negotiation/oracle_lite.py") + CODE_FILES if (root / f).exists()}
    return {"format": FORMAT_STARTED, "mode": mode, "started_utc": _utc(), "sources": sources,
            "inputs": {k: {"path": F1._rel(p, root), "sha256": inp.hashes[k]} for k, p in inp.paths.items()},
            "code": code, "seeds_digest": seeds_digest(seeds), "budget": budget.as_dict(), "stages": list(STAGES),
            "stage_files": dict(STAGE_FILES), "python": platform.python_version(), "numpy": np.__version__,
            "processes": None,
            "hashseed_active": runtime.hashseed_active()}


def preflight(run: Run, git, log=None) -> dict:
    """Before the started marker: specs built (done by Run); the oracle_lite entry point and F2 (production);
    ``git push --dry-run``; a throwaway screen of every member against every R2 member and every member, both
    roles, at ``preflight_n`` on a fixed seed that is not hashed. Results are discarded; counts are recorded."""
    log = log or (lambda *a: None)
    rec = {"specs_built": {"ranking_set": len(run.specs), "R2": len(run.r_specs), "leaders": len(run.leaders),
                           "attackers": len(run.attackers)}}
    if run.oracle_source == "lite":
        from . import oracle_lite
        if not callable(getattr(oracle_lite, ORACLE_ENTRY, None)):
            raise FinalRefused(f"negotiation.oracle_lite has no {ORACLE_ENTRY}()")
        rec["oracle_lite"] = str(inspect.signature(getattr(oracle_lite, ORACLE_ENTRY)))
    rec["F2_members"] = len(f2_pool(run.f2_source, run.f2_scale))
    chk = getattr(git, "preflight", None) if git else None
    rec["git"] = chk() if chk else "skipped"
    n = run.budget.preflight_n
    if n > 0:
        names = list(run.rs.members)
        log(f"pre-flight screen: {len(names)} members x {len(run.r_specs)} R2 members and x {len(names)} members, n = {n}")
        specs = [run.specs[nm] for nm in names]
        opps = run.r_specs + specs
        viol = fork_map(_screen_task, range(len(opps)), dict(members=specs, opponents=opps, n=n), run.processes)
        rec["screen"] = {"n_per_role": n, "seed": PREFLIGHT_SEED, "passed": True, "opponent_violations": int(sum(viol)),
                         "note": "throwaway: results discarded, seed independent of the hashed seeds"}
    return rec


def _screen_task(r: int) -> int:
    c = context()
    row = _opp_row(c["members"], c["opponents"][r], c["n"], derive(PREFLIGHT_SEED, r))
    return int(sum(row["opp_invalid"]) + sum(row["opp_ir"]))


_COMPARED = ("mode", "inputs", "code", "seeds_digest", "budget", "stages", "sources")


def run_final2(paths: dict, *, root, seeds: Seeds2, budget: Budget = PRODUCTION, out_dir, mode: str = "dry-run",
               processes: int = 1, git=None, resume: bool = False, reason: str | None = None,
               deviation: str | None = None, seed_file=None, log=None, oracle_source: str = "lite",
               f2_source: str = "pools2", f2_scale: str = "full", oracle_deadline: str | None = None) -> dict:
    """Verify both manifests, then run (or resume) the six stages into ``out_dir`` (see the module docstring)."""
    log = log or (lambda *a: None)
    root = Path(root).resolve()
    out = _abs(root, out_dir)
    if mode == "production" and (budget != PRODUCTION or oracle_source != "lite" or f2_source != "pools2"):
        raise FinalRefused("a production run uses the protocol's budget, oracle_lite and pools2's F2 only")
    inp = load_inputs(root, paths)
    amended = F1.load_amendments(out / AMENDMENTS, inp.manifest1) if (resume and deviation) else {}
    try:
        v1 = verify_manifest1(inp.manifest1, inp, seeds, seed_file, amended, require_protocol=(mode == "production"))
    except ManifestError as e:
        if resume and not deviation:
            raise ManifestError(f"{e}. After a deliberate fix: scripts/final2.py amend --file F --deviation LABEL, "
                                "then run --resume --deviation LABEL") from None
        raise
    v2 = verify_manifest2(inp.manifest2, inp)
    log(f"manifests verified: Manifest 1 ({v1['files']} files, {len(amended)} amended), Manifest 2 ({v2['files']} files)")
    if (out / RESULTS).exists() and ((out / SUMMARY).exists() or not resume):
        raise FinalRefused(f"{out / RESULTS} exists: the final evaluation has already run (it runs once)")
    sources = {"oracle": oracle_source, "f2": f2_source, "f2_scale": f2_scale, "oracle_deadline_utc": oracle_deadline}
    record = started_record(inp, seeds, budget, mode, sources)
    record["processes"] = int(processes)
    dl = datetime.fromisoformat(oracle_deadline).timestamp() if oracle_deadline else None
    run = Run(inp, seeds, budget, processes, log, oracle_source, f2_source, f2_scale, dl)
    run.out = out
    run.expected_hashes = {**(inp.manifest1.get("files") or {}), **amended}
    run.code_digest = hashlib.sha256(F1._canon({"files": run.expected_hashes, "inputs": record["inputs"]}).encode()).hexdigest()
    if not resume:
        if (out / STARTED).exists():
            raise FinalRefused(f"{out / STARTED} exists: the run has started; after a crash use --resume")
        if out.exists() and any(out.iterdir()):
            raise FinalRefused(f"{out} is not empty: refusing to start")
        record["preflight"] = preflight(run, git, log)
        record["seeds_public_hash"] = public_hash_check(seed_file, root)
        write_new(out / STARTED, json.dumps(_clean(record), indent=1, allow_nan=False))
        if git:
            git([out / STARTED], "Final evaluation 2: started (manifests verified)")
        started = record
    else:
        if not (out / STARTED).exists():
            raise FinalRefused(f"--resume: {out / STARTED} does not exist (nothing to resume)")
        started = json.loads((out / STARTED).read_text())
        changed = [k for k in _COMPARED if started.get(k) != _clean(record.get(k))]
        hard = [k for k in changed if k in ("mode", "seeds_digest", "budget", "stages", "sources")]
        if hard:
            raise FinalRefused(f"--resume: {hard} differ from the started run (the same seeds, budget and sources are required)")
        if changed and not deviation:
            raise FinalRefused(f"--resume: {changed} changed since the start; a code or input change after the start is "
                               "a protocol deviation: name it with --deviation")
        done = [s for s in STAGES if (out / STAGE_FILES[s]).exists()]
        first = next((s for s in STAGES if s not in done), None)
        if first is not None and any(STAGES.index(s) > STAGES.index(first) for s in done):
            raise FinalRefused(f"--resume: stage files are not a prefix of {STAGES}: {done}")
        stale = F1._stale_partials(out)
        for nm in stale:
            (out / nm).unlink()
        ck = _ckpt_path(out, first) if first in CHECKPOINTED else None
        served, dropped = None, []
        if ck is not None and ck.exists():
            served = F1._load_checkpoint(ck, _ckpt_head(run, first, run.targets(first)), dropped)
        entry = [f"## Resume {_utc()}", "", f"- First incomplete stage: {first}",
                 f"- Completed stages kept, never recomputed: {', '.join(done) or 'none'}",
                 f"- Reason: {reason or 'not given'}", f"- Same seeds (digest {record['seeds_digest'][:16]}...) and budget"]
        if stale:
            entry.append(f"- Removed partial files of the interrupted write: {', '.join(stale)}")
        if served is not None:
            entry.append(F1._checkpoint_note(ck.name, served, dropped))
        if changed:
            entry.append(f"- Deviation accepted: {deviation}")
            entry += [f"  - {k}: {F1._canon(started.get(k))[:300]} -> {F1._canon(_clean(record.get(k)))[:300]}" for k in changed]
        with open(out / CRASH_LOG, "a") as fh:
            fh.write("\n".join(entry) + "\n\n")
        if git:
            git([out / STARTED] + [out / STAGE_FILES[s] for s in done] + [out / CRASH_LOG] +
                ([out / AMENDMENTS] if (out / AMENDMENTS).exists() else []), f"Final evaluation 2: resume at stage {first}")
        log(f"resuming at stage {first}")
    stages = {}
    for i, name in enumerate(STAGES, start=1):
        f = out / STAGE_FILES[name]
        if f.exists():
            stages[name] = json.loads(f.read_text())
            _drop(out, name)
            log(f"stage {i} ({name}): complete, loaded")
            continue
        t0 = time.time()
        log(f"stage {i} ({name}): running")
        res = STAGE_FUNCS[name](run, stages)
        res["meta"] = {"finished_utc": _utc(), "elapsed_seconds": round(time.time() - t0, 3)}
        write_new(f, F1._dumps(res))
        if git:
            git([f], f"Final evaluation 2: stage {i} ({name}) complete")
        _drop(out, name)
        stages[name] = json.loads(f.read_text())
        log(f"stage {i} ({name}): done in {time.time() - t0:.1f} s")
    if (out / RESULTS).exists():
        results = json.loads((out / RESULTS).read_text())
    else:
        results = assemble_results(run, stages, started, out)
        write_new(out / RESULTS, json.dumps(_clean(results), indent=1, allow_nan=False))
    write_new(out / SUMMARY, summary_md(results))
    if git:
        git([out / SUMMARY, out / RESULTS], "Final evaluation 2: results")
    return results


def _drop(out, stage):
    p = _ckpt_path(out, stage)
    if stage in CHECKPOINTED and p.exists():
        p.unlink()


def verify(root, paths: dict, seed_file=None) -> dict:
    """Manifest 1 with the amendments applied (seed digest checked when the seed file is given), Manifest 2, and,
    once results.json exists, every stage file against its recorded SHA-256. Raises ManifestError on a mismatch."""
    root = Path(root).resolve()
    out = _abs(root, paths["out"])
    inp = load_inputs(root, paths)
    amended = F1.load_amendments(out / AMENDMENTS, inp.manifest1)
    seeds = load_seeds2(seed_file) if seed_file else None
    rep = {"amended": amended, "seeds": "checked" if seeds else "not checked (no seed file given)",
           "manifest1_files": verify_manifest1(inp.manifest1, inp, seeds, seed_file, amended)["files"],
           "manifest2_files": verify_manifest2(inp.manifest2, inp)["files"], "stage_files": {}}
    if (out / RESULTS).exists():
        rec = json.loads((out / RESULTS).read_text()).get("stage_files") or {}
        if set(rec) != set(STAGES):
            raise ManifestError(f"{RESULTS}: stage_files does not list every stage")
        for s in STAGES:
            if sha256_file(out / rec[s]["file"]) != rec[s]["sha256"]:
                raise ManifestError(f"stage file {rec[s]['file']} does not match the hash in {RESULTS}")
            rep["stage_files"][s] = rec[s]["file"]
    return rep


# ---------------------------------------------------------------------------
# Mock inputs (dry runs only)
# ---------------------------------------------------------------------------
def _factory(module: str, qualname: str, **kw) -> dict:
    return {"kind": "factory", "module": module, "qualname": qualname, "kwargs": kw}


def _param(**kw) -> dict:
    from .parametric import ParametricParams
    return {"kind": "parametric", "params": ParametricParams(**kw).as_dict()}


def mock_r2_members(source: str, scale: str) -> list:
    """MOCK R2 from F2 itself: every F2 member in its stratum and cluster; H cells get K = mapping B of the other
    band of the same category when it is in F2 (else the cell keeps A and B only)."""
    pool = f2_pool(source, scale)
    out, k = [], {}
    for s, c, spec in pool:
        k[(s, c)] = k.get((s, c), 0) + 1
        v = ("B" if "human-B-" in spec.name else "A") if s == "H_R" else str(k[(s, c)])
        out.append({"name": f"mockR2:{s}:{c}:{v}", "stratum": s, "cluster": c, "variant": v,
                    "entry": _factory("negotiation.final2", "f2_member_spec", name=spec.name, source=source, scale=scale),
                    "mock_source": spec.name})
    names = {spec.name for _, _, spec in pool}
    for s, c, spec in pool:
        if s == "H_R" and spec.name.startswith("human-B-"):
            cat, band = c.rsplit("-", 1)
            src = f"human-B-{cat}-{'lo' if band == 'hi' else 'hi'}"
            if src in names:
                out.append({"name": f"mockR2:H_R:{c}:K", "stratum": "H_R", "cluster": c, "variant": "K",
                            "entry": _factory("negotiation.final2", "f2_member_spec", name=src, source=source, scale=scale),
                            "mock_source": src})
    return out


def mock_ranking_set(scale: str = "full") -> dict:
    """A MOCK ranking set (made-up S2 values, not measured)."""
    M = []

    def add(name, entry, cls, tier, S2, **kw):
        M.append({"name": name, "plain_name": name.replace("_", " "), "entry": entry, "class": cls, "tier": tier,
                  "S2": S2, **kw})
    add("mock_ai_I", _param(psi=0.3, shade=6.0, final_margin=0.05, accept_tol=1.0), "ai", 3, 41.0, island="I")
    add("mock_ai_II", _param(psi=0.5, shade=4.0, final_margin=0.1), "ai", 3, 40.5, island="II")
    add("mock_control", _param(psi=0.25, shade=8.0), "control", 3, 40.8)
    add("mock_pocket", _param(psi=0.8, shade=3.0), "pocket", 1, 39.0)
    add("theory_PP", _factory("negotiation.theory_delegates", "pp_spec"), "theory", 1, 30.0)
    add("boulware", _factory("negotiation.baselines", "boulware_spec"), "tactics", 1, 36.0)    # also in the mock R2
    add("mock_ai_I_noshade", _param(psi=0.3, final_margin=0.05, accept_tol=1.0), "derived", 3, None)
    add("mock_ai_I_distilled", _param(psi=0.3, shade=6.0), "derived", 2, 38.5)
    roles = {"A_star": "mock_ai_I", "C_star": "mock_control", "island_champions": {"I": "mock_ai_I", "II": "mock_ai_II"},
             "ablations": {"no_shade": "mock_ai_I_noshade"}, "distilled": "mock_ai_I_distilled"}
    if scale == "full":
        add("theory_D", _factory("negotiation.theory_delegates", "d_spec"), "theory", 2, 33.0)
        add("lit_gahboninho", {"kind": "file", "path": "src/negotiation/literature/gahboninho.py", "class": "Gahboninho",
                               "params": {"tau_p": 0.2, "rho0": 0.02, "lam": 0.15}}, "published", 3, 35.0)
        add("mock_ai_I_noend", _param(psi=0.3, shade=6.0, accept_tol=1.0), "derived", 3, None)
        roles["ablations"]["no_end"] = "mock_ai_I_noend"
    return {"format": FORMAT_RANKING_SET, "mock": "MOCK ranking set for dry runs: made-up S2 values", "members": M,
            "roles": roles}


def mock_learning(scale: str = "full") -> dict:
    """MOCK learning file: generations of island leaders (parametric), ending with the mock champions."""
    g = []
    psis = [(1.0, 2.0), (0.6, 1.0), (0.3, 0.5)] if scale == "full" else [(1.0, 2.0), (0.3, 0.5)]
    for k, (a, b) in enumerate(psis):
        last = k == len(psis) - 1
        g.append({"generation": k, "leaders": {
            "I": {"name": "mock_ai_I" if last else f"lead_I_g{k}",
                  "entry": _param(psi=0.3, shade=6.0, final_margin=0.05, accept_tol=1.0) if last else _param(psi=a, shade=2.0 * k),
                  "S2": 38 + k},
            "II": {"name": "mock_ai_II" if last else f"lead_II_g{k}",
                   "entry": _param(psi=0.5, shade=4.0, final_margin=0.1) if last else _param(psi=b, shade=3.0), "S2": 37 + k}}})
    return {"format": "MOCK learning file", "generations": g}


def write_mock_inputs(root, inputs_dir, seeds: Seeds2, scale: str = "full", seed_file=None, f2_source: str = "auto") -> dict:
    root = Path(root).resolve()
    d = _abs(root, inputs_dir)
    if d.exists():
        raise FileExistsError(f"{d} exists")
    (d / "heldout").mkdir(parents=True)
    lp = d / "learning.json"
    lp.write_text(json.dumps(mock_learning(scale), indent=1))
    rs = mock_ranking_set(scale)
    rs["learning"] = F1._rel(lp, root)
    rsp, mrp = d / "ranking_set.json", d / "heldout" / "manifest_r2.json"
    rsp.write_text(json.dumps(rs, indent=1))
    mrp.write_text(json.dumps({"format": FORMAT_MANIFEST_R2, "mock": "MOCK R2 built from F2 (dry run); H members are "
                               "synthetic", "members": mock_r2_members(f2_source, scale), "dropped": []}, indent=1))
    (d / "manifest1.json").write_text(json.dumps(build_manifest1(root, rsp, seeds, seed_file=seed_file), indent=1))
    (d / "manifest2.json").write_text(json.dumps(build_manifest2(root, d / "heldout", mrp), indent=1))
    return {"manifest1": str(d / "manifest1.json"), "manifest2": str(d / "manifest2.json"), "ranking_set": str(rsp),
            "manifest_r2": str(mrp)}


def runtime_estimate(out_dir, prod: dict | None = None) -> dict:
    """Production run time from a dry run's stage times, scaled by games (stages 1, 4, 5); the oracle stage from
    its budget at the dry run's measured seconds per game, bounded by the 45-minute cap per target."""
    out = Path(out_dir)
    st = {s: json.loads((out / STAGE_FILES[s]).read_text()) for s in STAGES}
    started = json.loads((out / STARTED).read_text())
    b, procs = Budget(**started["budget"]), 3
    p = dict(members=24, R2=130, F2=130, leaders=18, targets=24, oracle_candidates=60, sec_per_game=None)
    p.update(prod or {})
    M, R = len(st["primary"]["members"]), len(st["primary"]["table"]["opponents"])
    F2n = st["primary"]["F2_standins"]["members"]
    g1 = 2 * b.n_primary * M * R + 2 * 2 * b.n_f2 * F2n
    spg = st["primary"]["meta"]["elapsed_seconds"] * (started.get("processes") or 1) / g1     # CPU seconds per game
    if p["sec_per_game"]:
        spg = p["sec_per_game"]
    P = PRODUCTION
    games = {"primary": 2 * P.n_primary * p["members"] * p["R2"] + 4 * P.n_f2 * p["F2"],
             "learning": 2 * P.n_learning * p["leaders"] * p["R2"], "population": P.n_meta * p["members"] ** 2,
             "exploitability": p["targets"] * (P.search_runs * P.search_evals * 2 * P.search_n + p["oracle_candidates"] *
                                               2 * P.search_n + 2 * P.reeval_n)}
    sec = {k: v * spg / procs for k, v in games.items()}
    cap = p["targets"] * P.time_cap_s / procs
    return {"cpu_seconds_per_game_measured": spg, "assumptions": p, "processes": procs, "games": games,
            "hours": {k: v / 3600 for k, v in sec.items()}, "total_hours": sum(sec.values()) / 3600,
            "oracle_cap_hours": cap / 3600, "dry_elapsed": {s: st[s]["meta"]["elapsed_seconds"] for s in STAGES}}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _inside(p: Path, root: Path, rel: str) -> bool:
    f = (root / rel).resolve()
    return p == f or f in p.parents


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="scripts/final2.py", description="The iteration-2 guarded final evaluation")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="PRODUCTION: verify, commit+push 'started', run the six stages (once)")
    r.add_argument("--seeds", required=True, help="the sealed iteration-2 seed file")
    r.add_argument("--resume", action="store_true")
    r.add_argument("--reason", default=None)
    r.add_argument("--deviation", default=None)
    r.add_argument("--processes", type=int, default=3)
    r.add_argument("--oracle-deadline", default=None, help="UTC ISO time after which stage 3 starts no target beyond "
                   "the class bests ('not run (time)', protocol v2 7); fixed at the start")
    d = sub.add_parser("dry-run", help="MOCK inputs and R2 from F2, TEST seeds, small n; never commits")
    d.add_argument("--work", default="tmp/final2_dry")
    d.add_argument("--seeds", default="tmp/test_seeds2.json")
    d.add_argument("--scale", choices=("full", "tiny"), default="full")
    d.add_argument("--n", type=int, default=200)
    d.add_argument("--processes", type=int, default=1)
    d.add_argument("--oracle", choices=("auto", "mock", "lite"), default="auto")
    d.add_argument("--f2", choices=("auto", "pools2", "iter1"), default="auto")
    d.add_argument("--resume", action="store_true")
    m1 = sub.add_parser("manifest1")
    m1.add_argument("--seeds", required=True)
    m1.add_argument("--ranking-set", default=PROD_PATHS["ranking_set"])
    m1.add_argument("--out", default=PROD_PATHS["manifest1"])
    m2 = sub.add_parser("manifest2")
    m2.add_argument("--heldout", default="iter2/heldout")
    m2.add_argument("--manifest-r2", default=PROD_PATHS["manifest_r2"])
    m2.add_argument("--out", default=PROD_PATHS["manifest2"])
    v = sub.add_parser("verify")
    v.add_argument("--seeds", default=None)
    am = sub.add_parser("amend")
    am.add_argument("--file", required=True)
    am.add_argument("--deviation", required=True)
    a = ap.parse_args(argv)
    root = _repo_root()
    say = (lambda *x: print(*x, file=sys.stderr, flush=True))
    if a.cmd == "dry-run":
        work = _abs(root, a.work).resolve()
        sf = _abs(root, a.seeds).resolve()
        for bad in FORBIDDEN_DRY:
            if _inside(work, root, bad) or _inside(sf, root, bad):
                raise SystemExit(f"dry run refused: {work if _inside(work, root, bad) else sf} is inside {bad}")
        if not sf.exists():
            write_test_seed_file(sf)
            say(f"wrote a TEST seed file {sf}")
        seeds = load_seeds2(sf)
        oracle = a.oracle
        if oracle == "auto":
            try:
                from . import oracle_lite  # noqa: F401
                oracle = "lite"
            except ImportError:
                oracle = "mock"
        f2 = a.f2
        if f2 == "auto":
            try:
                from . import pools2  # noqa: F401
                f2 = "pools2"
            except ImportError:
                f2 = "iter1"
        inputs = work / "inputs"
        if a.resume:
            paths = {"manifest1": inputs / "manifest1.json", "manifest2": inputs / "manifest2.json",
                     "ranking_set": inputs / "ranking_set.json", "manifest_r2": inputs / "heldout" / "manifest_r2.json"}
        else:
            if work.exists():
                raise SystemExit(f"dry run refused: {work} exists (delete it, or use --resume)")
            paths = write_mock_inputs(root, inputs, seeds, a.scale, seed_file=sf, f2_source=f2)
        res = run_final2(paths, root=root, seeds=seeds, budget=dry_run_budget(a.n), out_dir=work / "out", mode="dry-run",
                         processes=a.processes, resume=a.resume, seed_file=sf, log=say, oracle_source=oracle,
                         f2_source=f2, f2_scale=a.scale)
        print(res["headline"])
        print(json.dumps(runtime_estimate(work / "out"), indent=1))
        print(f"wrote {work / 'out'} (MOCK dry run: not results)")
        return 0
    if a.cmd == "manifest1":
        m = build_manifest1(root, a.ranking_set, load_seeds2(a.seeds), seed_file=a.seeds)
        write_new(root / a.out, json.dumps(m, indent=1))
        print(f"wrote {a.out} ({len(m['files'])} files)")
        return 0
    if a.cmd == "manifest2":
        m = build_manifest2(root, a.heldout, a.manifest_r2)
        write_new(root / a.out, json.dumps(m, indent=1))
        print(f"wrote {a.out} ({len(m['files'])} files)")
        return 0
    if a.cmd == "verify":
        try:
            rep = verify(root, PROD_PATHS, a.seeds)
        except ManifestError as e:
            print(f"MISMATCH: {e}")
            return 1
        print(f"Manifest 1: {rep['manifest1_files']} files ({len(rep['amended'])} amended; seeds {rep['seeds']}); "
              f"Manifest 2: {rep['manifest2_files']} files; stage files: {len(rep['stage_files'])} match")
        return 0
    if a.cmd == "amend":
        _lock = F1._lock_output(root / PROD_PATHS["out"])  # noqa: F841
        e = amend_file(root, PROD_PATHS["out"], a.file, a.deviation, manifest1=root / PROD_PATHS["manifest1"],
                       git=F1.production_git(root))
        print(f"amended {e['file']}: {e['old_sha256'][:12]} -> {e['new_sha256'][:12]} ({e['deviation']})")
        return 0
    if not runtime.hashseed_active():
        raise SystemExit("production run refused: PYTHONHASHSEED=0 is not active")
    _lock = F1._lock_output(root / PROD_PATHS["out"])  # noqa: F841
    res = run_final2(PROD_PATHS, root=root, seeds=load_seeds2(a.seeds), budget=PRODUCTION, out_dir=root / PROD_PATHS["out"],
                     mode="production", processes=a.processes, git=F1.production_git(root), resume=a.resume,
                     reason=a.reason, deviation=a.deviation, seed_file=a.seeds, log=say, oracle_deadline=a.oracle_deadline)
    print(res["headline"])
    return 0
