"""Coordinator-only: generate the held-out opponent pool R after the freeze (protocol 4.2; 8 steps 6-7).

Run from the repository root (the main checkout), after Manifest 1 (``freeze/manifest.json``) and
the ablations (protocol 8 steps 4-5), in this order::

    python scripts/coordinator/setup_heldout.py reveal                  # verify sealed files, copy to heldout/sealed/
    git add heldout/sealed heldout/reveal_report.json && git commit     # the reveal commit (8 step 6)
    python scripts/coordinator/setup_heldout.py authors                 # a01..a10 + verbatim prompts
    python scripts/coordinator/setup_heldout.py implementers            # one directory per held-out family
    python scripts/coordinator/setup_heldout.py hr_fit --seeds PATH     # HELDOUT fits of A, B and K
    python scripts/coordinator/setup_heldout.py status                  # while the agents work
    python scripts/coordinator/setup_heldout.py collect --processes 4   # eligibility; manifest_r if all pass
    python scripts/coordinator/setup_heldout.py collect --final         # after repairs: drop what still fails
    python scripts/coordinator/setup_heldout.py audit --transcripts agents.json
    python scripts/coordinator/setup_heldout.py manifest2               # freeze/manifest2.json (8 step 7)

Every step refuses to run before ``freeze/manifest.json`` exists, and every step that writes under
``heldout/`` refuses once ``freeze/manifest2.json`` exists. Nothing here commits, pushes or launches
agents: the coordinator launches each agent with the prompt file this script writes, and commits.

reveal
    Verifies every sealed input against protocol section 13 and aborts on a mismatch, naming the file:
    ``.sealed/heldout_authors.md`` and ``.sealed/literature_library_full.md`` (SHA-256 of the file),
    sha256(salt) and the literature split (the order recomputed from the salt in the library's Split
    section; ranks, halves and table hashes must match), and the K folder
    (``/home/user/sealed/human_k``; its own ``hash_folder.py`` run on a snapshot, never on the folder
    itself; the last 64-hex token it prints must equal the committed hash). It also checks the
    committed development half (``research/literature_library.md``) against the sealed sections.
    Copies the verified files to ``heldout/sealed/`` and re-verifies the copies; writes
    ``heldout/reveal_report.json``. The salt is never printed or written outside the sealed file
    itself (the protocol commits that file at the reveal). The seed file is not revealed here.
authors / implementers
    Build one isolated directory per agent OUTSIDE the repository (default
    ``/home/user/heldout_work/authors/aNN`` and ``/home/user/heldout_work/lr/<family-slug>``), never
    overwriting one, holding only the author kit (below) and, for implementers, ``spec.md`` (the
    library's Conventions section, then the family's section, both verbatim). The prompt is the sealed
    template rendered by placeholder substitution: {PHILOSOPHY} (the quoted text of philosophy Pn,
    lines joined), {AUTHOR_ID} (aNN) and {WORKDIR}; author n gets philosophy Pn; the implementer
    template has {WORKDIR} only. Each prompt is written to ``.coordinator/heldout_prompts/<agent>.txt``
    and appended verbatim (fenced, with its SHA-256) to ``research/heldout_messages.md``. A
    replacement agent (protocol 8 step 6: a violator, or an agent that died) gets a fresh directory
    ``<name>-rK`` and the same template and philosophy (``--replace aNN --reason TEXT``).
    ``--append-isolation`` appends Deviation 3's two isolation sentences after the verbatim template
    (the sealed templates predate Deviation 3; log it as a deviation); ``--philosophy-field
    title_text`` renders {PHILOSOPHY} as "Title: text".
hr_fit
    A and B: ``negotiation.data.fit_human.fit_heldout_profiles(allow_heldout=True, write=False)``
    (the H_F model code refitted on HELDOUT posts), written to
    ``heldout/H_R/human_heldout_profiles.json`` (never to ``data/models/``). K: the sealed
    ``fit_k.fit(partition="heldout", allow_heldout=True)`` run in a scratch copy of the revealed K
    folder, cwd = repository root (``seed`` = the production seed ``heldout_fit`` if ``fit`` takes a
    ``seed`` argument); its ``profiles/human_k_heldout.json`` is copied to
    ``heldout/H_R/human_k_heldout.json``. Writes ``heldout/H_R/members.json`` (36 members) and
    ``heldout/H_R/fit_report.json``.
collect
    Copies each active agent's strategies (``submit/*.py`` in file-name order, or the list in
    ``submit/submission.json``) to ``heldout/A_R/aNN/`` and ``heldout/L_R/<slug>/``, checks the kit's
    integrity and the games each agent charged (all kit ledgers in its directory; budget 2,000,000),
    runs ``negotiation.firewall.check_strategy`` on every R member at the production settings
    (``n=2000, speed_limit=0.5, speed_n=10000``, the other arguments at their defaults, as in
    ``run_generation.py``) and writes ``heldout/eligibility.json``. A_R and L_R files must pass every
    check (protocol 3; ``--policy core`` requires only validity/IR, determinism and speed, protocol 8
    step 6). H_R members are trusted project code (no single file): they must pass validity/IR,
    determinism, seed independence and speed (protocol 3, trusted families). Failures are listed per
    agent for repair by the same agent (protocol 4.2) and no ``manifest_r.json`` is written; after the
    repairs, ``--final`` drops what still fails, applies the minimum cluster counts (H_R 10 cells,
    A_R 8 authors, L_R 8 families; below: "underpowered") and writes ``heldout/manifest_r.json`` in
    the ``heldout-manifest-r/v1`` format of ``docs/final_evaluation.md``. A failing K member drops K
    in its cell (``--k-rule cell``, default) or in every cell (``--k-rule all``); cells use mean(A, B)
    without K. Unchanged members that already passed are not re-checked (``--no-reuse`` re-checks).
audit
    Appendix B's regexes (``scripts/coordinator/audit_transcripts.py``), plus ``workspace/`` (the
    worker clones; ``freeze/`` is already in Appendix B), plus the repository path (supplementary),
    over every tool-call input of the post-freeze agents (a JSON map agent -> transcript path, or
    agent -> {"transcript", "workdir"}). The agent's own directory is masked first. Writes
    ``.coordinator/heldout_audit.json`` and ``research/audits/transcript_audit_heldout.md``.
manifest2
    SHA-256 of every file under ``heldout/`` (no ``__pycache__``) to ``freeze/manifest2.json``
    (``final-manifest-2/v1``); refuses if an R file entry lies outside ``heldout/``.

How each H_R member becomes a StrategySpec (12 cells x variants A, B, K; cluster = cell)
    A, B: ``{"kind": "factory", "module": "negotiation.final", "qualname": "human_profile_spec",
    "kwargs": {"path": "heldout/H_R/human_heldout_profiles.json", "profile": "heldout-<cell>",
    "variant": "A" | "B"}}``: ``negotiation.opponents.human.HumanCalibrated`` with the HELDOUT fit of
    the cell (the H_F code). K: ``{"kind": "file", "path": "heldout/H_R/human_k_member.py", "class":
    "HumanKMember", "params": {"profile": <K profile>, "profiles": "heldout/H_R/human_k_heldout.json",
    "code": "heldout/sealed/human_k"}}``: the adapter imports the revealed ``human_k.py`` and builds the
    profile's spec with the K module's ``k_profile_specs(path)`` loader (``heldout/human_k_member.py``
    here). Names ``hr-<cell>-<variant>``.

The author kit (``scripts/coordinator/heldout/kit``)
    ``src/negotiation/``: ``core.py``, ``strategy_utils.py``, ``baselines.py`` (the classic baselines'
    source), ``engine.py`` and ``runtime.py`` byte-identical to the frozen package; ``firewall.py`` =
    the frozen firewall with four hooks replaced (``_local_dev_pool``, ``dev_pool_specs``,
    ``production_configs``, ``_production_members``) so that its battery is the 8 probes plus the 9
    classic baselines, and its prose sanitized (no mention of the project's pools); every other
    function and class is AST-identical to the frozen one apart from docstrings and the message
    strings of ``_speed_opponent`` and ``main`` (checked at build time), and the kit's production
    configs must equal the project's; ``harness.py``: ``DevHarness`` limited to the 9 baselines,
    budget capped at 2,000,000 games, ledgered (exact repeats free), refusing any other opponent;
    ``__init__.py``. Files listed in Manifest 1 must still have their Manifest 1 hashes. Plus
    ``docs/RULES.md``, ``KIT.md`` (usage), ``CLAUDE.md`` (process rules: this directory only, no
    shared scratch directory, no pip; ``--no-claude-md`` omits it), ``harness_config.json``,
    ``submit/``, ``tmp/``, and relative links ``negotiation`` -> ``src/negotiation`` in the directory,
    ``submit/`` and ``tmp/``, so that Python started there imports the kit even without
    ``PYTHONPATH=src`` (the editable install would otherwise supply the full package). The kit contains
    no development-pool member other than the 9 baselines and imports nothing outside itself.
"""
from __future__ import annotations

import argparse
import ast
import copy
import dataclasses
import hashlib
import importlib.util
import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / "heldout"
KIT_TEMPLATE = TEMPLATES / "kit"
K_ADAPTER = TEMPLATES / "human_k_member.py"
DEFAULT_WORK = Path("/home/user/heldout_work")
DEFAULT_K_DIR = Path("/home/user/sealed/human_k")

KIT_ID = "author-kit/v1"
KIT_BUDGET = 2_000_000
KIT_VERBATIM = ("core.py", "strategy_utils.py", "baselines.py", "engine.py", "runtime.py")
KIT_REPLACED = ("_local_dev_pool", "dev_pool_specs", "production_configs", "_production_members")
KIT_LINKS = {"negotiation": "src/negotiation", "submit/negotiation": "../src/negotiation",
             "tmp/negotiation": "../src/negotiation"}
N_AUTHORS, N_PER_AUTHOR, N_PER_FAMILY = 10, 4, 2
STRATA = ("H_R", "A_R", "L_R")
MIN_CLUSTERS = {"H_R": 10, "A_R": 8, "L_R": 8}          # protocol 8 step 6
FORMAT_MANIFEST_R = "heldout-manifest-r/v1"            # docs/final_evaluation.md 3.3 (claude/final)
FORMAT_MANIFEST2 = "final-manifest-2/v1"               # docs/final_evaluation.md 3.5 (claude/final)
PRODUCTION_FW = {"n": 2_000, "speed_limit": 0.5, "speed_n": 10_000}   # = run_generation.FW (protocol 3)
TRUSTED_REQUIRED = ("validity_ir", "determinism", "seed_independence", "speed")   # protocol 3, trusted code
CORE_REQUIRED = ("validity_ir", "determinism", "speed")                          # protocol 8 step 6
AB_FACTORY = ("negotiation.final", "human_profile_spec")


class HeldoutError(RuntimeError):
    """A refusal or a failed verification; the message names the file or the agent."""


# ---------------------------------------------------------------------------
# Paths and small utilities
# ---------------------------------------------------------------------------
@dataclass
class Paths:
    root: Path = ROOT                 # repository root: freeze/, heldout/, research/, .coordinator/
    src_root: Path = ROOT             # code root: src/negotiation and docs/RULES.md (copied into kits)
    work: Path = DEFAULT_WORK         # post-freeze agents' directories (outside the repository)
    sealed: Path = None               # .sealed/
    k_dir: Path = DEFAULT_K_DIR       # the sealed K folder
    k_backup: Path = None             # its backup (.sealed/backup/human_k)
    protocol: Path = None             # research/protocol.md

    def __post_init__(self):          # absolute paths throughout (prompts name {WORKDIR} absolutely)
        ab = lambda p: Path(p).expanduser().resolve()  # noqa: E731
        self.root, self.src_root, self.work = ab(self.root), ab(self.src_root), ab(self.work)
        self.sealed = ab(self.sealed) if self.sealed else self.root / ".sealed"
        self.k_dir = ab(self.k_dir)
        self.k_backup = ab(self.k_backup) if self.k_backup else self.sealed / "backup" / "human_k"
        self.protocol = ab(self.protocol) if self.protocol else self.root / "research" / "protocol.md"

    heldout = property(lambda self: self.root / "heldout")
    revealed = property(lambda self: self.root / "heldout" / "sealed")
    hr = property(lambda self: self.root / "heldout" / "H_R")
    coord = property(lambda self: self.root / ".coordinator")
    state_path = property(lambda self: self.root / ".coordinator" / "heldout_state.json")
    prompts = property(lambda self: self.root / ".coordinator" / "heldout_prompts")
    scratch = property(lambda self: self.root / ".coordinator" / "heldout_scratch")
    messages = property(lambda self: self.root / "research" / "heldout_messages.md")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p) -> str:
    return sha256_bytes(Path(p).read_bytes())


def canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_text_atomic(path, text: str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


def write_json(path, obj) -> Path:
    return write_text_atomic(path, json.dumps(obj, indent=1) + "\n")


def rel(path, root) -> str:
    return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not s:
        raise HeldoutError(f"cannot make a directory name from {name!r}")
    return s


_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def copy_tree(src, dst) -> None:
    shutil.copytree(src, dst, ignore=_IGNORE)


def tree_files(base) -> list:
    base = Path(base)
    if not base.exists():
        return []
    return [p for p in sorted(base.rglob("*")) if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]


def tree_digest(base) -> str:
    h = hashlib.sha256()
    for p in tree_files(base):
        h.update(p.relative_to(base).as_posix().encode() + b"\0" + sha256_file(p).encode() + b"\n")
    return h.hexdigest()


def require_freeze(P: Paths) -> None:
    m = P.root / "freeze" / "manifest.json"
    if not m.is_file():
        raise HeldoutError(f"{m} does not exist: R is generated only after the freeze (Manifest 1, protocol 8 "
                           "step 4)")
    json.loads(m.read_text())


def require_open_r(P: Paths) -> None:
    m2 = P.root / "freeze" / "manifest2.json"
    if m2.exists():
        raise HeldoutError(f"{m2} exists: R is frozen (Manifest 2); heldout/ is not modified")


def _env():
    from negotiation import runtime
    return runtime.subprocess_env(0)


# ---------------------------------------------------------------------------
# Markdown parsing (sealed files)
# ---------------------------------------------------------------------------
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def md_sections(text: str, level: int) -> list:
    """(heading, start, end) of every heading of exactly ``level``; a section ends at the next heading
    of level <= ``level``. Lines inside fenced blocks are never headings."""
    heads, pos, fence = [], 0, None
    for line in text.splitlines(keepends=True):
        f = _FENCE.match(line)
        if f:
            ch = f.group(1)[0]
            fence = ch if fence is None else (None if fence == ch else fence)
        elif fence is None:
            h = _HEADING.match(line.rstrip("\n"))
            if h:
                heads.append((len(h.group(1)), h.group(2), pos))
        pos += len(line)
    out = []
    for j, (lv, title, off) in enumerate(heads):
        if lv == level:
            end = next((o for (l2, _, o) in heads[j + 1:] if l2 <= level), len(text))
            out.append((title, off, end))
    return out


def md_section(text: str, keyword: str, level: int = 2) -> str:
    """The level-``level`` section whose heading (numbering such as "2." removed) starts with ``keyword``,
    else the one whose heading contains it (case-insensitive; it must be unique), heading line included."""
    secs = md_sections(text, level)
    kw = keyword.lower()
    hits = [s for s in secs if re.sub(r"^\d+(\.\d+)*\.?\s*", "", s[0]).lower().startswith(kw)]
    if len(hits) != 1:
        hits = [s for s in secs if kw in s[0].lower()]
    if len(hits) != 1:
        raise HeldoutError(f"expected one level-{level} section whose heading names {keyword!r}, found {len(hits)}")
    return text[hits[0][1]:hits[0][2]]


def section_body(section: str) -> str:
    return section.split("\n", 1)[1] if "\n" in section else ""


@dataclass(frozen=True)
class Philosophy:
    number: int
    title: str
    text: str


_P_START = re.compile(r"^\s*(?:[-*+]\s+)?(?:\*\*)?P(\d+)\.")
_P_ENTRY = re.compile(r'^(?:[-*+]\s+)?P(\d+)\.\s*(.*?)\s*:\s*$')
_OPEN_Q, _CLOSE_Q = '"“', '"”'


def _quotes_closed(lines) -> bool:
    s = " ".join(x.strip() for x in lines)
    q = sum(s.count(c) for c in '"“”')
    return q >= 2 and q % 2 == 0


def parse_philosophies(section: str) -> list:
    """Entries ``P<n>. <Title>: "<text>"`` (the quoted text may span several indented lines; lines are
    joined with single spaces). Returns the Philosophy list sorted by number (1..N, each once)."""
    entries, cur = [], None
    for line in section_body(section).splitlines():
        if _P_START.match(line):
            if cur:
                entries.append(cur)
            cur = [line]
        elif cur is not None:
            if not line.strip():
                if _quotes_closed(cur):
                    entries.append(cur)
                    cur = None
                continue
            cur.append(line)
    if cur:
        entries.append(cur)
    out = []
    for lines in entries:
        joined = " ".join(x.strip() for x in lines if x.strip())
        qi = min((joined.find(c) for c in _OPEN_Q if c in joined), default=-1)
        qj = max(joined.rfind(c) for c in _CLOSE_Q)
        head = joined[:qi].replace("**", "") if qi >= 0 else ""
        m = _P_ENTRY.match(head)
        tail = joined[qj + 1:].strip() if qj > qi else "?"
        if qi < 0 or qj <= qi or not m or tail not in ("", ".", ";", ","):
            raise HeldoutError(f"cannot parse philosophy entry beginning {lines[0].strip()[:24]!r}")
        out.append(Philosophy(int(m.group(1)), m.group(2).strip(), joined[qi + 1:qj].strip()))
    nums = sorted(p.number for p in out)
    if not out or nums != list(range(1, len(out) + 1)):
        raise HeldoutError(f"philosophies must be numbered P1..P{len(out)} once each, found {nums}")
    return sorted(out, key=lambda p: p.number)


def extract_template(section: str) -> tuple:
    """The verbatim template in a section body: the first fenced block, else the blockquote (``>``
    prefixes removed), else the whole body. Returns (template, mode)."""
    body = section_body(section)
    m = re.search(r"^[ \t]*(`{3,}|~{3,})[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", body, re.M | re.S)
    if m:
        return m.group(2).rstrip("\n"), "fenced"
    lines = body.splitlines()
    quoted = [i for i, x in enumerate(lines) if x.lstrip().startswith(">")]
    if quoted:
        block = lines[quoted[0]:quoted[-1] + 1]
        if any(x.strip() and not x.lstrip().startswith(">") for x in block):
            raise HeldoutError("ambiguous template: unquoted text inside the blockquote")
        return "\n".join(re.sub(r"^\s*>\s?", "", x) if x.strip() else "" for x in block).strip("\n"), "blockquote"
    return body.strip("\n"), "plain"


_PH = re.compile(r"\{([A-Z][A-Z0-9_]*)\}")


def render(template: str, values: dict, required=()) -> str:
    """Placeholder substitution in one pass; every placeholder of the template needs a value, and
    ``required`` placeholders must occur."""
    names = set(_PH.findall(template))
    unknown = sorted(names - set(values))
    if unknown:
        raise HeldoutError(f"the template has placeholders without a value: {unknown}")
    missing = [k for k in required if k not in names]
    if missing:
        raise HeldoutError(f"the template lacks the placeholders {missing}")
    out = _PH.sub(lambda m: values[m.group(1)], template)
    left = [k for k in values if "{" + k + "}" in out]
    if left:
        raise HeldoutError(f"placeholders left after rendering: {left}")
    return out


@dataclass
class AuthorsFile:
    philosophies: list
    author_template: str
    author_mode: str
    implementer_template: str
    implementer_mode: str


def parse_authors_md(text: str) -> AuthorsFile:
    phil = parse_philosophies(md_section(text, "Philosophies"))
    at, am = extract_template(md_section(text, "Author prompt"))
    it, im = extract_template(md_section(text, "implementer prompt"))
    return AuthorsFile(phil, at, am, it, im)


_FAM_BEGIN = re.compile(r"^<!--\s*family-begin:\s*(.*?)\s*-->[ \t]*$", re.M)
_FAM_END = re.compile(r"^<!--\s*family-end\s*-->[ \t]*$", re.M)


def family_blocks(text: str) -> dict:
    """name -> the text between ``<!-- family-begin: name -->`` and ``<!-- family-end -->``."""
    out = {}
    for m in _FAM_BEGIN.finditer(text):
        e = _FAM_END.search(text, m.end())
        if not e:
            raise HeldoutError(f"family {m.group(1)!r}: no family-end marker")
        name = m.group(1).strip()
        if name in out:
            raise HeldoutError(f"family {name!r} appears twice")
        out[name] = text[m.end():e.start()].strip("\n")
    return out


@dataclass
class Library:
    conventions: str
    families: dict                 # name -> verbatim section (### heading and spec)
    table: list                    # [{"rank", "family", "hash", "half"}]
    salt: str = field(repr=False)


def _table_rows(section: str) -> list:
    rows = []
    for line in section.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                rows.append(cells)
    return rows


def parse_library(text: str) -> Library:
    conventions = md_section(text, "Conventions").rstrip("\n")
    fam = md_section(text, "Families")
    blocks = family_blocks(fam) or {t: fam[a:b].strip("\n") for t, a, b in md_sections(fam, 3)}
    for name, block in blocks.items():
        first = block.strip("\n").split("\n", 1)[0]
        h = re.match(r"^###\s+(.*?)\s*$", first)
        if not h or h.group(1).strip() != name:
            raise HeldoutError(f"the section of family {name!r} does not start with '### {name}'")
    split = md_section(text, "Split")
    rows = _table_rows(split)
    if len(rows) < 2:
        raise HeldoutError("the Split section has no table")
    head = [c.lower() for c in rows[0]]
    col = {k: next((i for i, c in enumerate(head) if key in c), None)
           for k, key in (("rank", "rank"), ("family", "family"), ("hash", "sha256"), ("half", "half"))}
    if None in col.values():
        raise HeldoutError(f"the Split table needs rank, family, sha256 and half columns, found {rows[0]}")
    table = [{"rank": int(r[col["rank"]]), "family": r[col["family"]], "hash": r[col["hash"]].strip("`").lower(),
              "half": r[col["half"]].strip().lower()} for r in rows[1:]]
    lines = split.splitlines()
    i = next((k for k, x in enumerate(lines) if "secret salt" in x.lower()), None)
    item = []
    if i is not None:          # the list item, with its wrapped continuation lines
        item = [lines[i]] + list(itertools.takewhile(
            lambda x: x.strip() and not re.match(r"^\s*([-*+]\s|\|)", x), lines[i + 1:]))
    found = re.findall(r"`([0-9A-Fa-f]{16,})`", " ".join(x.strip() for x in item))
    if not found:
        raise HeldoutError("the Split section has no '**Secret salt** ...: `<hex>`' line")
    return Library(conventions, blocks, table, found[-1])


@dataclass
class SplitCheck:
    ok: bool
    problems: list
    n_families: int
    development: list              # in split (rank) order
    heldout: list                  # in split (rank) order
    salt_convention: str | None    # how sha256(salt) was computed ("utf-8 string" or "hex-decoded bytes")


def _half(s: str) -> str:
    s = s.lower().replace("_", "-").replace(" ", "-")
    return {"heldout": "held-out", "dev": "development"}.get(s, s)


def verify_split(lib: Library, salt_sha256: str, expect_heldout: int | None = 8) -> SplitCheck:
    """Recompute the split: families ordered by sha256(salt + ":" + name) (hex of the UTF-8 string,
    ascending); the first ceil(n/2) are development, the rest held out. Messages never contain the salt."""
    problems, salt = [], lib.salt
    conv = None
    if sha256_bytes(salt.encode()) == salt_sha256:
        conv = "utf-8 string"
    else:
        try:
            if sha256_bytes(bytes.fromhex(salt)) == salt_sha256:
                conv = "hex-decoded bytes"
        except ValueError:
            pass
    if conv is None:
        problems.append("sha256(salt) does not match the committed hash")
    names = [r["family"] for r in lib.table]
    if len(set(names)) != len(names):
        problems.append("the split table names a family twice")
    if set(names) != set(lib.families):
        problems.append(f"split table and family sections differ (table only: {sorted(set(names) - set(lib.families))}; "
                        f"sections only: {sorted(set(lib.families) - set(names))})")
    h = {nm: sha256_bytes((salt + ":" + nm).encode("utf-8")) for nm in names}
    order = sorted(set(names), key=lambda nm: h[nm])
    n_dev = (len(order) + 1) // 2
    for r in lib.table:
        if r["hash"] != h[r["family"]]:
            problems.append(f"{r['family']}: the table's sha256(salt + ':' + name) differs from the recomputed one")
        rank = order.index(r["family"]) + 1
        if r["rank"] != rank:
            problems.append(f"{r['family']}: rank {r['rank']} in the table, {rank} recomputed")
        want = "development" if rank <= n_dev else "held-out"
        if _half(r["half"]) != want:
            problems.append(f"{r['family']}: half {r['half']!r} in the table, {want!r} recomputed")
    heldout = order[n_dev:]
    if expect_heldout is not None and len(heldout) != expect_heldout:
        problems.append(f"{len(heldout)} held-out families, expected {expect_heldout} (protocol 4.3)")
    return SplitCheck(not problems, problems, len(order), order[:n_dev], heldout, conv)


def check_dev_sections(lib: Library, split: SplitCheck, committed_text: str) -> dict:
    """The committed development half (research/literature_library.md) against the sealed library:
    each development section verbatim between its markers, and the development table rows."""
    blocks = family_blocks(committed_text)
    problems = []
    for name in split.development:
        if name not in blocks:
            problems.append(f"{name}: no section in the committed development library")
        elif blocks[name] != lib.families.get(name):
            problems.append(f"{name}: the committed section differs from the sealed one")
    extra = sorted(set(blocks) - set(split.development))
    if extra:
        problems.append(f"the committed library has sections of non-development families: {extra}")
    sealed_rows = {r["family"]: (r["rank"], r["hash"]) for r in lib.table}
    n_rows = 0
    for cells in _table_rows(committed_text):
        if len(cells) >= 3 and cells[0].isdigit():
            n_rows += 1
            got = (int(cells[0]), cells[2].strip("`").lower())
            if sealed_rows.get(cells[1]) != got:
                problems.append(f"{cells[1]}: the committed development table row differs from the sealed table")
    return {"sections_checked": len(split.development), "table_rows_checked": n_rows, "problems": problems,
            "ok": not problems}


_HEX64 = re.compile(r"`([0-9a-f]{64})`")


def protocol_section(text: str, number: int) -> str:
    m = re.search(rf"^## {number}\.\s.*$", text, re.M)
    if not m:
        raise HeldoutError(f"the protocol has no section {number}")
    nxt = re.search(r"^## ", text[m.end():], re.M)
    return text[m.start(): m.end() + nxt.start() if nxt else len(text)]


SEALED_ANCHORS = {"literature_library_full.md": "literature_library_full.md", "salt": "sha256(salt)",
                  "heldout_authors.md": ".sealed/heldout_authors.md", "human_k": "/home/user/sealed/human_k"}


def sealed_hashes(protocol_text: str) -> dict:
    """The committed SHA-256 of each sealed input, from protocol section 13: the first backticked
    64-hex string after each anchor."""
    sec = protocol_section(protocol_text, 13)
    out = {}
    for key, anchor in SEALED_ANCHORS.items():
        i = sec.find(anchor)
        if i < 0:
            raise HeldoutError(f"protocol section 13 does not mention {anchor}")
        m = _HEX64.search(sec, i)
        if not m:
            raise HeldoutError(f"protocol section 13: no SHA-256 after {anchor}")
        out[key] = m.group(1)
    return out


def expected_hashes(P: Paths, overrides=None) -> dict:
    exp = sealed_hashes(P.protocol.read_text(encoding="utf-8"))
    for k, v in (overrides or {}).items():
        if k not in exp or not re.fullmatch(r"[0-9a-f]{64}", v):
            raise HeldoutError(f"--expect {k}={v}: unknown key or not a SHA-256")
        exp[k] = v
    return exp


# ---------------------------------------------------------------------------
# The K folder's hash (its own hash_folder.py, on a snapshot)
# ---------------------------------------------------------------------------
_HEX64_TOKEN = re.compile(r"\b[0-9a-f]{64}\b")


def run_k_hasher(folder: Path, hash_cmd: str | None = None, timeout: float = 600) -> tuple:
    """Run the folder's ``hash_folder.py`` (default ``python hash_folder.py <folder>``, cwd = folder;
    ``hash_cmd`` may name {python}, {script} and {folder}). Returns (last 64-hex token printed on stdout
    or None, output tail)."""
    folder = Path(folder).resolve()
    script = folder / "hash_folder.py"
    if hash_cmd:
        argv = [a.format(python=sys.executable, script=str(script), folder=str(folder)) for a in shlex.split(hash_cmd)]
    elif not script.is_file():
        return None, f"{script} is missing"
    else:
        argv = [sys.executable, str(script), str(folder)]
    try:
        proc = subprocess.run(argv, cwd=folder, capture_output=True, text=True, timeout=timeout, env=_env())
    except subprocess.TimeoutExpired:
        return None, f"timed out after {timeout} s"
    tail = (proc.stdout + proc.stderr)[-3000:]
    tokens = _HEX64_TOKEN.findall(proc.stdout.lower())
    if proc.returncode != 0 or not tokens:
        return None, f"exit code {proc.returncode}: {tail}"
    return tokens[-1], tail


def k_digest(src: Path, P: Paths, hash_cmd: str | None = None) -> tuple:
    """(digest or None, output) of a snapshot of ``src``; the sealed folder itself is never run in."""
    if not Path(src).is_dir():
        return None, f"{src} is missing"
    P.scratch.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="khash_", dir=P.scratch))
    try:
        snap = tmp / Path(src).name
        copy_tree(src, snap)
        return run_k_hasher(snap, hash_cmd)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def k_manifest_check(folder: Path) -> dict:
    """Informational: the folder's MANIFEST.sha256 (sha256sum format) against its files."""
    mf = Path(folder) / "MANIFEST.sha256"
    if not mf.is_file():
        return {"present": False}
    bad, n = [], 0
    for line in mf.read_text().splitlines():
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$", line)
        if not m:
            continue
        n += 1
        f = Path(folder) / m.group(2)
        if not f.is_file() or sha256_file(f) != m.group(1).lower():
            bad.append(m.group(2))
    return {"present": True, "entries": n, "mismatches": bad}


# ---------------------------------------------------------------------------
# reveal
# ---------------------------------------------------------------------------
SEALED_MD = ("heldout_authors.md", "literature_library_full.md")


def _verify_md(path: Path, expected: str) -> str:
    if not path.is_file():
        raise HeldoutError(f"{path}: missing")
    got = sha256_file(path)
    if got != expected:
        raise HeldoutError(f"{path}: SHA-256 {got} does not match protocol section 13 ({expected})")
    return got


def revealed_text(P: Paths, name: str, exp: dict | None = None) -> str:
    """A revealed sealed file, re-verified against its committed hash."""
    exp = exp or expected_hashes(P)
    p = P.revealed / name
    if not p.is_file():
        raise HeldoutError(f"{p} does not exist: run 'reveal' first")
    _verify_md(p, exp[name])
    return p.read_text(encoding="utf-8")


def _split_record(split: SplitCheck) -> dict:
    return {"ok": split.ok, "problems": split.problems, "families": split.n_families,
            "development": split.development, "held_out": split.heldout, "salt_sha256_convention": split.salt_convention}


def cmd_reveal(P: Paths, hash_cmd: str | None = None, k_source: str = "primary", expect=None) -> dict:
    require_freeze(P)
    require_open_r(P)
    exp = expected_hashes(P, expect)
    report = {"format": "heldout-reveal/v1", "created_utc": utc(), "protocol": str(P.protocol),
              "expected_sha256": dict(exp), "files": {}}
    texts = {}
    for name in SEALED_MD:
        src = P.sealed / name
        report["files"][name] = {"source": str(src), "sha256": _verify_md(src, exp[name]), "ok": True}
        texts[name] = src.read_text(encoding="utf-8")
    lib = parse_library(texts["literature_library_full.md"])
    split = verify_split(lib, exp["salt"])
    report["salt"] = {"sha256": exp["salt"], "ok": split.salt_convention is not None,
                      "convention": split.salt_convention}
    report["split"] = _split_record(split)
    if not split.ok:
        raise HeldoutError(f"{P.sealed / 'literature_library_full.md'}: split verification failed: "
                           + "; ".join(split.problems))
    af = parse_authors_md(texts["heldout_authors.md"])
    report["authors_file"] = {"philosophies": len(af.philosophies), "author_template": af.author_mode,
                              "implementer_template": af.implementer_mode}
    committed = P.root / "research" / "literature_library.md"
    report["committed_development_half"] = (check_dev_sections(lib, split, committed.read_text(encoding="utf-8"))
                                            if committed.is_file() else {"skipped": f"no {committed}"})
    kp = k_digest(P.k_dir, P, hash_cmd)
    kb = k_digest(P.k_backup, P, hash_cmd)
    report["human_k"] = {"expected": exp["human_k"], "source": k_source,
                         "primary": {"path": str(P.k_dir), "sha256": kp[0], "ok": kp[0] == exp["human_k"], "output": kp[1]},
                         "backup": {"path": str(P.k_backup), "sha256": kb[0], "ok": kb[0] == exp["human_k"], "output": kb[1]}}
    src_k, got_k = (P.k_dir, kp[0]) if k_source == "primary" else (P.k_backup, kb[0])
    if got_k != exp["human_k"]:
        hint = "; the backup matches: rerun with --k-source backup" if (k_source == "primary" and kb[0] == exp["human_k"]) else ""
        raise HeldoutError(f"{src_k}: deterministic-tar SHA-256 {got_k} (its hash_folder.py) does not match protocol "
                           f"section 13 ({exp['human_k']}){hint}\n{(kp if k_source == 'primary' else kb)[1][-600:]}")
    report["human_k"]["manifest_sha256"] = k_manifest_check(src_k)
    dest = P.revealed
    if dest.exists():
        for name in SEALED_MD:
            _verify_md(dest / name, exp[name])
        d, out = k_digest(dest / "human_k", P, hash_cmd)
        if d != exp["human_k"]:
            raise HeldoutError(f"{dest / 'human_k'} exists and does not match the sealed hash; it is never overwritten")
        report["already_revealed"] = True
        return report
    tmp = dest.with_name(dest.name + ".partial")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    for name in SEALED_MD:
        shutil.copy2(P.sealed / name, tmp / name)
        _verify_md(tmp / name, exp[name])
    copy_tree(src_k, tmp / "human_k")
    d, out = k_digest(tmp / "human_k", P, hash_cmd)
    if d != exp["human_k"]:
        shutil.rmtree(tmp, ignore_errors=True)
        raise HeldoutError(f"the copy of {src_k} does not reproduce the sealed hash ({d}); nothing was revealed")
    os.replace(tmp, dest)
    report["copied_to"] = rel(dest, P.root)
    report["copied_files"] = {rel(p, P.root): sha256_file(p) for p in tree_files(dest)}
    write_json(P.heldout / "reveal_report.json", report)
    return report


# ---------------------------------------------------------------------------
# The author kit
# ---------------------------------------------------------------------------
_OLD_POOL = '''def _local_dev_pool() -> list:
    from negotiation import baselines, theory_delegates
    from negotiation.opponents import human
    by_name = {s.name: s for s in baselines.baseline_specs()}
    return ([by_name[nm] for nm in DEV_POOL_BASELINES] + list(theory_delegates.theory_specs())
            + human.profile_specs(variant="A") + human.profile_specs(variant="B"))


def dev_pool_specs() -> list:
    """The development pool F: ``negotiation.pools.dev_pool()`` when that module exists, else the 9
    behaviorally distinct baselines, the 4 theory delegates and the 24 human-calibrated profiles
    (the 12 DEV cells under value mappings A and B)."""
    try:
        from negotiation import pools
    except ImportError:
        return _local_dev_pool()
    return list(pools.dev_pool()[0])
'''
_NEW_POOL = '''def _local_dev_pool() -> list:
    from negotiation import baselines
    by_name = {s.name: s for s in baselines.baseline_specs()}
    return [by_name[nm] for nm in DEV_POOL_BASELINES]


def dev_pool_specs() -> list:
    """The 9 behaviorally distinct classic baselines: the only opponents in this kit."""
    return _local_dev_pool()
'''
_OLD_CONFIGS = '''def production_configs() -> list:
    """E0 and the sensitivity environments S1, S2, S3 exactly as production builds them, names
    included (from ``negotiation.discovery_config`` when that module exists)."""
    try:
        from negotiation import discovery_config as dc
    except ImportError:
        return _local_production_configs()
    return [dc.e0_config(), *dc.sensitivity_configs().values()]
'''
_NEW_CONFIGS = '''def production_configs() -> list:
    """E0 and the sensitivity environments S1, S2, S3 exactly as production builds them, names
    included."""
    return _local_production_configs()
'''
_OLD_MEMBERS = '''def _production_members(prod_opps) -> list:
    """Development-pool members for the repeated-run checks: the first member and the first
    human-calibrated (randomized) one."""
    out = list(prod_opps[:1])
    out += [s for s in prod_opps if getattr(s, "family", "") == "human-calibrated" and s not in out][:1]
    return out
'''
_NEW_MEMBERS = '''def _production_members(prod_opps) -> list:
    """Opponents for the repeated-run checks: the first one."""
    return list(prod_opps[:1])
'''
FIREWALL_EDITS = (     # (frozen text, kit text): each frozen text must occur exactly once
    ("    E0, against a development-pool member), median of three runs per role, at most\n",
     "    E0, against a classic baseline), median of three runs per role, at most\n"),
    ("    The eligibility battery itself uses :func:`battery_opponents` (probes plus the development\n"
     "    pool F); this list is kept for other callers (e.g. behavioral-identity probes).\"\"\"\n",
     "    The eligibility battery itself uses :func:`battery_opponents` (the probes plus the 9\n"
     "    classic baselines).\"\"\"\n"),
    ("# The 13 default baselines minus clones with claims off (protocol 4.1): `linear` stands for\n",
     "# The 13 default baselines minus clones with claims off: `linear` stands for\n"),
    (_OLD_POOL, _NEW_POOL),
    ("    \"\"\"The eligibility battery's opponents: the eight probes plus the development pool F.\"\"\"\n",
     "    \"\"\"The eligibility battery's opponents: the eight probes plus the 9 classic baselines.\"\"\"\n"),
    (_OLD_CONFIGS, _NEW_CONFIGS),
    (_OLD_MEMBERS, _NEW_MEMBERS),
    ("    entry (default: the probes plus the development pool F) at batch size\n"
     "    ``n``, and E0 (``production_config``) against every development-pool\n"
     "    member (``production_opponents``) at each of the ``production_sizes``. Both\n",
     "    entry (default: the probes plus the 9 classic baselines) at batch size\n"
     "    ``n``, and E0 (``production_config``) against every classic baseline\n"
     "    (``production_opponents``) at each of the ``production_sizes``. Both\n"),
    ('                       "probe or development-pool member")\n',
     '                       "probe or classic baseline")\n'),
    ("    \"\"\"Check (e), usable on its own for any strategy file (a candidate, or an opponent such as a\n"
     "    held-out pool member): the process time (``time.process_time``) of one pairing, i.e. one\n",
     "    \"\"\"Check (e), usable on its own for any strategy file (a candidate or an opponent): the\n"
     "    process time (``time.process_time``) of one pairing, i.e. one\n"),
    ("    a StrategySpec, a strategy file, or the name of a probe or development-pool member (default:\n"
     "    the first development-pool member).\"\"\"\n",
     "    a StrategySpec, a strategy file, or the name of a probe or classic baseline (default:\n"
     "    boulware).\"\"\"\n"),
    ("help=\"comma-separated production batch sizes (E0 vs the development pool); '' for none\")",
     "help=\"comma-separated production batch sizes (E0 vs the 9 baselines); '' for none\")"),
)
KIT_FIREWALL_HEADER = ("# Author-kit copy of negotiation.firewall: the same checks. Only the opponent and config hooks\n"
                       "# (_local_dev_pool, dev_pool_specs, production_configs, _production_members) differ: the\n"
                       "# battery plays the 9 classic baselines, the only opponents in this kit.\n")
# Words that would tell a strategy author about the project's other pools (checked in kit text).
KIT_FORBIDDEN = ("human", "theory", "literature", "held-out", "heldout", "oracle", "arena", "pools", "discovery",
                 "development pool", "development-pool", "pool f", "calibrated", "protocol", "craigslist",
                 "sealed", "h_f", "l_f")


def _strip_docstrings(tree):
    tree = copy.deepcopy(tree)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body and \
                isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant) and \
                isinstance(n.body[0].value.value, str):
            n.body = n.body[1:] or [ast.Pass()]
    return tree


MESSAGE_ONLY = ("_speed_opponent", "main")     # FIREWALL_EDITS change only message strings in these


def _blank_strings(node):
    node = copy.deepcopy(node)
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            n.value = ""
    return node


def _top_level(src: str) -> tuple:
    defs, other = {}, []
    for node in _strip_docstrings(ast.parse(src)).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defs[node.name] = ast.dump(_blank_strings(node) if node.name in MESSAGE_ONLY else node)
        else:
            other.append(ast.dump(node))
    return defs, other


def kit_firewall_source(frozen: str) -> str:
    """The kit's firewall: the frozen source with ``FIREWALL_EDITS`` applied, checked to be
    AST-identical to it except in the four replaced hooks (docstrings aside, and message strings in
    ``MESSAGE_ONLY``), and free of ``KIT_FORBIDDEN`` words."""
    out = frozen
    for old, new in FIREWALL_EDITS:
        c = out.count(old)
        if c != 1:
            raise HeldoutError(f"firewall.py: expected exactly one occurrence of {old.strip()[:70]!r}, found {c}; "
                               "update FIREWALL_EDITS for the frozen firewall")
        out = out.replace(old, new)
    out = KIT_FIREWALL_HEADER + out
    d0, o0 = _top_level(frozen)
    d1, o1 = _top_level(out)
    changed = sorted(n for n in d0 if d0.get(n) != d1.get(n))
    if set(d0) != set(d1) or set(changed) != set(KIT_REPLACED) or o0 != o1:
        raise HeldoutError(f"the kit firewall differs from the frozen one beyond {KIT_REPLACED}: {changed}")
    bad = forbidden_words(out)
    if bad:
        raise HeldoutError(f"the kit firewall still mentions {bad}")
    return out


def forbidden_words(text: str) -> list:
    """The ``KIT_FORBIDDEN`` words in ``text`` (case-insensitive; a word starts at an identifier
    boundary, and the short tokens h_f and l_f must also end at one)."""
    low = text.lower()
    out = []
    for w in KIT_FORBIDDEN:
        tail = r"(?![a-z0-9_])" if "_" in w else ""
        if re.search(rf"(?<![a-z0-9_]){re.escape(w)}{tail}", low):
            out.append(w)
    return out


def check_kit_configs() -> None:
    """The kit's production configs (the firewall's local ones) must equal the project's."""
    from negotiation import firewall as fw
    local = [dataclasses.asdict(c) for c in fw._local_production_configs()]
    prod = [dataclasses.asdict(c) for c in fw.production_configs()]
    if local != prod:
        raise HeldoutError("the kit's production configs differ from negotiation.discovery_config's")


ROLES = {"author": ("strategy author", "STRATEGY AUTHOR"),
         "implementer": ("strategy implementer", "STRATEGY IMPLEMENTER")}
SPEC_LINE = ("- `spec.md`: the specification you implement (the shared conventions, then the family's\n"
             "  specification).\n")


def check_against_manifest1(P: Paths, rels) -> list:
    """Every file of ``rels`` (repository-relative, under ``P.src_root``) that Manifest 1 lists must
    still have its Manifest 1 hash. Returns the ones checked."""
    m = P.root / "freeze" / "manifest.json"
    files = (json.loads(m.read_text()).get("files") or {}) if m.is_file() else {}
    checked = []
    for r in rels:
        if r in files:
            if sha256_file(P.src_root / r) != files[r]:
                raise HeldoutError(f"{P.src_root / r} differs from its Manifest 1 hash; the kit is built from the "
                                   "frozen code only")
            checked.append(r)
    return checked


def build_kit(dest: Path, agent_id: str, role: str, P: Paths, budget: int = KIT_BUDGET, spec_text: str | None = None,
              claude_md: bool = True) -> dict:
    """Build an author kit at ``dest`` (which must not exist). Returns its manifest."""
    dest = Path(dest).resolve()
    if dest.exists():
        raise HeldoutError(f"{dest} exists; an agent directory is never overwritten")
    if dest.is_relative_to(P.root) or dest.is_relative_to(P.src_root):
        raise HeldoutError(f"{dest} is inside the repository; agent directories live outside it (protocol 4.2)")
    if not 0 < int(budget) <= KIT_BUDGET:
        raise HeldoutError(f"budget must be in (0, {KIT_BUDGET:,}]")
    checked = check_against_manifest1(P, [f"src/negotiation/{f}" for f in KIT_VERBATIM + ("firewall.py",)])
    check_kit_configs()
    frozen_fw = P.src_root / "src" / "negotiation" / "firewall.py"
    fw_src = kit_firewall_source(frozen_fw.read_text(encoding="utf-8"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.building")
    if tmp.exists():
        shutil.rmtree(tmp)
    pkg = tmp / "src" / "negotiation"
    pkg.mkdir(parents=True)
    for f in KIT_VERBATIM:
        shutil.copyfile(P.src_root / "src" / "negotiation" / f, pkg / f)
    for f in ("__init__.py", "harness.py"):
        shutil.copyfile(KIT_TEMPLATE / "src" / "negotiation" / f, pkg / f)
    (pkg / "firewall.py").write_text(fw_src, encoding="utf-8")
    (tmp / "docs").mkdir()
    shutil.copyfile(P.src_root / "docs" / "RULES.md", tmp / "docs" / "RULES.md")
    from negotiation import firewall as fw
    std = sorted(fw.ALLOWED_ROOTS - {"numpy", "math"})
    kit_md = (KIT_TEMPLATE / "KIT.md").read_text().replace("{AGENT_ID}", agent_id).replace(
        "{ALLOWED_STD}", ", ".join(f"`{m}`" for m in std[:-1]) + f" and `{std[-1]}`")
    (tmp / "KIT.md").write_text(kit_md.replace("{SPEC_LINE}", SPEC_LINE if spec_text is not None else ""))
    if claude_md:
        r, ru = ROLES[role]
        (tmp / "CLAUDE.md").write_text((KIT_TEMPLATE / "CLAUDE.md").read_text().replace("{ROLE_UPPER}", ru)
                                       .replace("{ROLE}", r))
    if spec_text is not None:
        (tmp / "spec.md").write_text(spec_text, encoding="utf-8")
    config = {"defaults": {"env": "E0", "n": 2000, "seed": 1},
              "workers": {agent_id: {"budget_games": int(budget), "ledger": "ledger.jsonl", "pool": "baselines"}}}
    (tmp / "harness_config.json").write_text(json.dumps(config, indent=1) + "\n")
    (tmp / "submit").mkdir()
    (tmp / "tmp").mkdir()
    # With these links, Python started in the directory, in submit/ or in tmp/ (or running a script there)
    # imports the kit even without PYTHONPATH=src; the project's editable install would otherwise supply
    # the full package.
    for link, target in KIT_LINKS.items():
        (tmp / link).symlink_to(target, target_is_directory=True)
    files = {p.relative_to(tmp).as_posix(): sha256_file(p) for p in tree_files(tmp)}
    os.rename(tmp, dest)
    return {"kit_id": KIT_ID, "budget_games": int(budget), "files": files, "links": dict(KIT_LINKS),
            "frozen_firewall_sha256": sha256_file(frozen_fw), "replaced_in_firewall": list(KIT_REPLACED),
            "manifest1_checked": checked}


# ---------------------------------------------------------------------------
# State and the verbatim message log
# ---------------------------------------------------------------------------
def load_state(P: Paths) -> dict:
    if P.state_path.is_file():
        return json.loads(P.state_path.read_text())
    return {"format": "heldout-state/v1", "agents": {}}


def save_state(P: Paths, st: dict) -> None:
    write_json(P.state_path, st)


def active_agents(st: dict, kind: str | None = None) -> list:
    """(key, record) of the active agent of each slot, by slot."""
    out = [(k, r) for k, r in st["agents"].items() if r.get("active", True) and (kind is None or r["kind"] == kind)]
    return sorted(out, key=lambda kr: (kr[1].get("rank", 0), kr[1]["slot"]))


MESSAGES_HEADER = """# Held-out pool: verbatim messages to post-freeze agents (protocol 8 step 6)

Every prompt sent to a held-out author (A_R) or held-out literature implementer (L_R)
is appended here verbatim, between fences, with its SHA-256, by
`scripts/coordinator/setup_heldout.py`. The templates are the sealed ones (protocol
section 13), revealed in `heldout/sealed/heldout_authors.md`.
"""


def append_message(P: Paths, heading: str, meta: dict, prompt: str) -> None:
    if not P.messages.exists():
        write_text_atomic(P.messages, MESSAGES_HEADER)
    run = max((len(x) for x in re.findall(r"`+", prompt)), default=0)
    fence = "`" * max(3, run + 1)
    lines = ["", f"## {heading}", ""] + [f"- {k}: {v}" for k, v in meta.items()] + ["", fence + "text", prompt, fence, ""]
    with P.messages.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


# The two isolation sentences that Deviation 3 (protocol 13) added to T2 and T6/T7. The sealed templates were
# hashed before it; --append-isolation appends them after the verbatim template (a deviation to log).
ISOLATION_SENTENCES = (
    "Keep every file you create, including temporary scripts and outputs, inside your own working directory "
    "(for example in a tmp/ folder there); do not use the session's shared scratch directory. "
    "If you were given the project's main CLAUDE.md (its read-first list of research/brief.md, plan.md, "
    "progress.md and decisions.md, and its checkpoint or merge workflow), it does NOT apply to you; this "
    "prompt is your only guidance.")


def _finish_prompt(prompt: str, append_isolation: bool) -> str:
    return prompt + "\n\n" + ISOLATION_SENTENCES if append_isolation else prompt


def _write_prompt(P: Paths, key: str, prompt: str) -> Path:
    path = P.prompts / f"{key}.txt"
    if path.exists():
        raise HeldoutError(f"{path} exists although its agent directory does not; resolve it by hand")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(prompt, encoding="utf-8")
    return path


def _new_key(st: dict, slot: str, replace: bool) -> str:
    existing = [k for k, r in st["agents"].items() if r["slot"] == slot]
    if replace:
        if not existing:
            raise HeldoutError(f"{slot}: nothing to replace")
        return f"{slot}-r{len(existing)}"
    return slot if not existing else ""


def _retire(st: dict, slot: str, new_key: str, reason: str) -> str | None:
    old = [k for k, r in st["agents"].items() if r["slot"] == slot and r.get("active", True)]
    for k in old:
        st["agents"][k].update(active=False, replaced_by=new_key, replaced_utc=utc(), replace_reason=reason)
    return old[-1] if old else None


# ---------------------------------------------------------------------------
# authors / implementers
# ---------------------------------------------------------------------------
def cmd_authors(P: Paths, only=None, replace: str | None = None, reason: str | None = None,
                philosophy_field: str = "text", claude_md: bool = True, budget: int = KIT_BUDGET,
                append_isolation: bool = False) -> list:
    require_freeze(P)
    if replace and not reason:
        raise HeldoutError("--replace needs --reason")
    af = parse_authors_md(revealed_text(P, "heldout_authors.md"))
    if len(af.philosophies) != N_AUTHORS:
        raise HeldoutError(f"{len(af.philosophies)} philosophies, expected {N_AUTHORS} (protocol 4.2)")
    st = load_state(P)
    created = []
    for p in af.philosophies:
        slot = f"a{p.number:02d}"
        if (only and slot not in only) or (replace and slot != replace):
            continue
        key = _new_key(st, slot, bool(replace))
        if not key:
            print(f"{slot}: already created ({st['agents'][slot]['workdir']}); skipped")
            continue
        wd = P.work / "authors" / key
        if wd.exists():
            print(f"{key}: {wd} exists without a state record; skipped (never overwritten)")
            continue
        kit = build_kit(wd, slot, "author", P, budget, None, claude_md)
        phil = p.text if philosophy_field == "text" else f"{p.title}: {p.text}"
        prompt = _finish_prompt(render(af.author_template, {"PHILOSOPHY": phil, "AUTHOR_ID": slot, "WORKDIR": str(wd)},
                                       required=("PHILOSOPHY", "WORKDIR")), append_isolation)
        ppath = _write_prompt(P, key, prompt)
        rec = {"kind": "author", "slot": slot, "cluster": f"author{p.number:02d}", "stratum": "A_R",
               "philosophy": p.number, "philosophy_title": p.title, "workdir": str(wd), "created_utc": utc(),
               "prompt": rel(ppath, P.root), "prompt_sha256": sha256_bytes(prompt.encode()),
               "template_sha256": sha256_bytes(af.author_template.encode()), "philosophy_field": philosophy_field,
               "appended_isolation_sentences": append_isolation, "claude_md": claude_md,
               "expected": N_PER_AUTHOR, "kit": kit, "active": True}
        if replace:
            rec.update(replaces=_retire(st, slot, key, reason), reason=reason)
        st["agents"][key] = rec
        save_state(P, st)
        head = f"Author {slot}" + (f" (replacement {key}: {reason})" if replace else "") + f", philosophy P{p.number}"
        append_message(P, head, {"sent": rec["created_utc"], "workdir": f"`{wd}`", "prompt sha256": f"`{rec['prompt_sha256']}`",
                                 "template sha256": f"`{rec['template_sha256']}`",
                                 "Deviation-3 isolation sentences appended": "yes" if append_isolation else "no"}, prompt)
        created.append(rec)
        print(f"{key}: {wd}\n  prompt: {ppath}")
    return created


def cmd_implementers(P: Paths, only=None, replace: str | None = None, reason: str | None = None,
                     claude_md: bool = True, budget: int = KIT_BUDGET, append_isolation: bool = False) -> list:
    require_freeze(P)
    if replace and not reason:
        raise HeldoutError("--replace needs --reason")
    exp = expected_hashes(P)
    lib = parse_library(revealed_text(P, "literature_library_full.md", exp))
    split = verify_split(lib, exp["salt"])
    if not split.ok:
        raise HeldoutError("literature split verification failed: " + "; ".join(split.problems))
    af = parse_authors_md(revealed_text(P, "heldout_authors.md", exp))
    slugs = {name: slugify(name) for name in split.heldout}
    if len(set(slugs.values())) != len(slugs):
        raise HeldoutError(f"two held-out families share a directory name: {slugs}")
    st = load_state(P)
    created = []
    for rank, name in enumerate(split.heldout, start=len(split.development) + 1):
        slug = slugs[name]
        slot = f"lr-{slug}"
        if (only and slug not in only and slot not in only) or (replace and replace not in (slug, slot)):
            continue
        key = _new_key(st, slot, bool(replace))
        if not key:
            print(f"{slot}: already created ({st['agents'][slot]['workdir']}); skipped")
            continue
        wd = P.work / "lr" / (slug if key == slot else f"{slug}{key[len(slot):]}")
        if wd.exists():
            print(f"{key}: {wd} exists without a state record; skipped (never overwritten)")
            continue
        spec_text = lib.conventions + "\n\n" + lib.families[name] + "\n"
        kit = build_kit(wd, slot, "implementer", P, budget, spec_text, claude_md)
        prompt = _finish_prompt(render(af.implementer_template, {"WORKDIR": str(wd)}, required=("WORKDIR",)),
                                append_isolation)
        ppath = _write_prompt(P, key, prompt)
        rec = {"kind": "implementer", "slot": slot, "cluster": slug, "stratum": "L_R", "family": name, "rank": rank,
               "workdir": str(wd), "created_utc": utc(), "prompt": rel(ppath, P.root),
               "prompt_sha256": sha256_bytes(prompt.encode()),
               "template_sha256": sha256_bytes(af.implementer_template.encode()),
               "spec_sha256": sha256_bytes(spec_text.encode()), "appended_isolation_sentences": append_isolation,
               "claude_md": claude_md, "expected": N_PER_FAMILY, "kit": kit, "active": True}
        if replace:
            rec.update(replaces=_retire(st, slot, key, reason), reason=reason)
        st["agents"][key] = rec
        save_state(P, st)
        head = f"Implementer {slot}: {name}" + (f" (replacement {key}: {reason})" if replace else "")
        append_message(P, head, {"sent": rec["created_utc"], "workdir": f"`{wd}`", "prompt sha256": f"`{rec['prompt_sha256']}`",
                                 "template sha256": f"`{rec['template_sha256']}`", "spec.md sha256": f"`{rec['spec_sha256']}`",
                                 "Deviation-3 isolation sentences appended": "yes" if append_isolation else "no"},
                       prompt)
        created.append(rec)
        print(f"{key}: {wd}\n  prompt: {ppath}")
    return created


# ---------------------------------------------------------------------------
# Registry entries -> StrategySpecs (mirrors negotiation.final.build_spec)
# ---------------------------------------------------------------------------
def _human_profile_spec_local(path, profile, variant="A"):
    """``negotiation.final.human_profile_spec`` (claude/final) for checkouts that lack final.py."""
    from negotiation.opponents import human
    for s in human.profile_specs(path=Path(path), variant=variant):
        if (s.meta or {}).get("profile") == profile:
            return s
    raise KeyError(f"profile {profile!r} not in {path}")


def load_entry_spec(entry: dict, name: str, root, author: str = "heldout"):
    """The StrategySpec of a registry entry (repository-relative paths resolved against ``root``)."""
    from negotiation.arena import entry_spec, normalize_entry
    from negotiation.core import StrategySpec
    root = Path(root)
    e = dict(entry, name=name, author=entry.get("author") or author)
    kind = e.get("kind") or ("file" if "path" in e else None)
    if kind == "file" and not Path(e["path"]).is_absolute():
        e["path"] = str(root / e["path"])
    if kind == "factory":
        kw = dict(e.get("kwargs") or {})
        if isinstance(kw.get("path"), str) and not Path(kw["path"]).is_absolute():
            kw["path"] = str(root / kw["path"])
        e["kwargs"] = kw
        if (e.get("module"), e.get("qualname")) == AB_FACTORY and importlib.util.find_spec(AB_FACTORY[0]) is None:
            s = _human_profile_spec_local(**kw)
            return StrategySpec(name, s.factory, e["author"], dict(s.meta or {}))
    for k in ("candidate", "challenger"):
        e.pop(k, None)
    return entry_spec(normalize_entry(e))


def _referenced(entry: dict, root: Path) -> dict:
    """sha256 of every existing file or folder an entry names (path, params and kwargs values)."""
    vals = [entry.get("path")] + list((entry.get("params") or {}).values()) + list((entry.get("kwargs") or {}).values())
    out = {}
    for v in vals:
        if isinstance(v, str) and v:
            p = Path(v) if Path(v).is_absolute() else Path(root) / v
            if p.is_file():
                out[v] = sha256_file(p)
            elif p.is_dir():
                out[v] = tree_digest(p)
    return out


def smoke_play(spec, n: int = 20) -> dict:
    """A few E0 games against boulware in both roles (do the entries build and play validly?)."""
    from negotiation.baselines import boulware_spec
    from negotiation.discovery_config import e0_config
    from negotiation.engine import play_matches
    cfg = e0_config()
    rs = play_matches(spec, boulware_spec(), cfg, n, 20261130)
    rb = play_matches(boulware_spec(), spec, cfg, n, 20261130)
    return {"invalid": int(rs.invalid_seller + rb.invalid_buyer),
            "ir_violations": int(rs.ir_violations_seller + rb.ir_violations_buyer),
            "deal_rate": float((rs.deal.mean() + rb.deal.mean()) / 2)}


# ---------------------------------------------------------------------------
# hr_fit
# ---------------------------------------------------------------------------
def heldout_fit_seed(path=None) -> int:
    """The production seed ``heldout_fit`` (the claude/final accessor when present, else read here)."""
    from negotiation import seeds as S
    s = S.load_seeds(path)
    try:
        v = s.heldout_fit
    except AttributeError:            # this checkout's Seeds has no accessor: read the key directly
        src = Path(s.source)
        v = json.loads(src.read_text()).get("heldout_fit") if src.is_file() else None
    except KeyError as e:
        raise HeldoutError(str(e)) from None
    if v is None:
        raise HeldoutError(f"seed file {s.source} has no 'heldout_fit' key")
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise HeldoutError("the seed 'heldout_fit' must be a non-negative integer")
    return v


def default_ab_fitter() -> dict:
    from negotiation.data import fit_human
    return fit_human.fit_heldout_profiles(allow_heldout=True, write=False)


K_FIT_RUNNER = r'''
import inspect, json, os, sys
kdir = sys.argv[1]
sys.path.insert(0, kdir)
import fit_k
kw = {"partition": "heldout", "allow_heldout": True}
seed = os.environ.get("HELDOUT_FIT_SEED")
if seed is not None and "seed" in inspect.signature(fit_k.fit).parameters:
    kw["seed"] = int(seed)
ret = fit_k.fit(**kw)
info = {"seed_passed": "seed" in kw, "return_type": type(ret).__name__}
if isinstance(ret, (str, os.PathLike)):
    info["return_path"] = os.fspath(ret)
print("K_FIT_INFO " + json.dumps(info))
if isinstance(ret, dict):
    print("K_FIT_DICT " + json.dumps(ret))
'''
K_OUTPUT = Path("profiles") / "human_k_heldout.json"


def run_k_fit(kdir: Path, root: Path, seed: int, timeout: float = 4 * 3600) -> tuple:
    """Run ``fit_k.fit(partition="heldout", allow_heldout=True[, seed=...])`` in ``kdir`` (a scratch
    copy) with cwd = ``root``; returns (path of the fitted K profile file, info)."""
    stray = Path(root) / K_OUTPUT
    stray_before = stray.exists()
    env = dict(_env(), HELDOUT_FIT_SEED=str(seed))
    proc = subprocess.run([sys.executable, "-c", K_FIT_RUNNER, str(kdir)], cwd=root, env=env, capture_output=True,
                          text=True, timeout=timeout)
    if proc.returncode != 0:
        raise HeldoutError(f"the K fit failed (exit {proc.returncode}):\n{proc.stderr[-3000:]}")
    info, ret_dict = {}, None
    for line in proc.stdout.splitlines():
        if line.startswith("K_FIT_INFO "):
            info = json.loads(line[len("K_FIT_INFO "):])
        elif line.startswith("K_FIT_DICT "):
            ret_dict = json.loads(line[len("K_FIT_DICT "):])
    cands = []
    if info.get("return_path"):
        rp = Path(info["return_path"])
        cands.append(rp if rp.is_absolute() else Path(root) / rp)
    cands += [Path(kdir) / K_OUTPUT, stray]
    found = next((c for c in cands if c.is_file()), None)
    if found is None and ret_dict is not None:
        found = Path(kdir) / K_OUTPUT
        write_json(found, ret_dict)
    if found is None:
        raise HeldoutError(f"the K fit wrote no {K_OUTPUT} (looked in {[str(c) for c in cands]})")
    if found == stray and not stray_before:          # keep the repository root clean
        moved = Path(kdir) / "fit_output_from_root.json"
        shutil.move(str(stray), moved)
        found = moved
        if not any(stray.parent.iterdir()):
            stray.parent.rmdir()
    info["stdout_tail"] = proc.stdout[-1500:]
    return found, info


def _load_adapter(path: Path):
    name = "_heldout_k_adapter_" + sha256_bytes(str(Path(path).resolve()).encode())[:12]
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _k_cell(spec, cells) -> str | None:
    meta = spec.meta or {}
    c = meta.get("cell")
    if isinstance(c, dict) and {"category", "buyer_target_band"} <= set(c):
        c = f"{c['category']}-{c['buyer_target_band']}"
    if isinstance(c, str):
        c = c[len("heldout-"):] if c.startswith("heldout-") else c
        return c if c in cells else None
    for text in (str(meta.get("profile") or ""), spec.name):
        hits = [x for x in cells if re.search(rf"(?<![a-z]){re.escape(x)}(?![a-z])", text)]
        if len(hits) == 1:
            return hits[0]
    return None


def cmd_hr_fit(P: Paths, seeds=None, ab_fitter=None, hash_cmd: str | None = None, force: bool = False) -> dict:
    require_freeze(P)
    require_open_r(P)
    out = P.hr
    if (out / "members.json").exists() and not force:
        raise HeldoutError(f"{out / 'members.json'} exists: H_R is fitted (--force refits)")
    seed = heldout_fit_seed(seeds)
    exp = expected_hashes(P)
    t0 = time.time()
    # Variants A and B: the H_F model code, refitted on HELDOUT posts (protocol 4.2)
    rec = (ab_fitter or default_ab_fitter)()
    names = list((rec.get("profiles") or {}))
    cells = sorted(nm[len("heldout-"):] if nm.startswith("heldout-") else nm for nm in names)
    key_of = {(nm[len("heldout-"):] if nm.startswith("heldout-") else nm): nm for nm in names}
    if len(cells) != 12:
        print(f"warning: {len(cells)} A/B cells, the protocol has 12", file=sys.stderr)
    out.mkdir(parents=True, exist_ok=True)
    ab_path = out / "human_heldout_profiles.json"
    write_text_atomic(ab_path, json.dumps(rec, indent=1, sort_keys=True) + "\n")
    # Variant K: the sealed model class, fitted on HELDOUT posts in a scratch copy
    kdir = P.revealed / "human_k"
    d, kout = k_digest(kdir, P, hash_cmd)
    if d != exp["human_k"]:
        raise HeldoutError(f"{kdir}: deterministic-tar SHA-256 {d} does not match protocol section 13 "
                           f"({exp['human_k']}): run 'reveal' first\n{kout[-600:]}")
    P.scratch.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="k_fit_", dir=P.scratch)) / "human_k"
    copy_tree(kdir, work)
    kfile, kinfo = run_k_fit(work, P.root, seed)
    k_path = out / "human_k_heldout.json"
    shutil.copyfile(kfile, k_path)
    adapter_path = out / "human_k_member.py"
    shutil.copyfile(K_ADAPTER, adapter_path)
    adapter = _load_adapter(adapter_path)
    code_rel, prof_rel = rel(kdir, P.root), rel(k_path, P.root)
    kspecs = adapter.k_specs(code_rel, prof_rel)
    kmap, problems = {}, []
    for s in kspecs:
        c = _k_cell(s, cells)
        if c is None:
            problems.append(f"K profile {adapter.profile_id(s)!r}: no cell")
        elif c in kmap:
            problems.append(f"two K profiles for cell {c}")
        else:
            kmap[c] = adapter.profile_id(s)
    if problems:
        raise HeldoutError("cannot map the K profiles to the A/B cells: " + "; ".join(problems))
    members = []
    for cell in cells:
        for v in ("A", "B"):
            members.append({"name": f"hr-{cell}-{v}", "stratum": "H_R", "cluster": cell, "variant": v,
                            "entry": {"kind": "factory", "module": AB_FACTORY[0], "qualname": AB_FACTORY[1],
                                      "kwargs": {"path": rel(ab_path, P.root), "profile": key_of[cell], "variant": v}}})
        if cell in kmap:
            members.append({"name": f"hr-{cell}-K", "stratum": "H_R", "cluster": cell, "variant": "K",
                            "entry": {"kind": "file", "path": rel(adapter_path, P.root), "class": "HumanKMember",
                                      "params": {"profile": kmap[cell], "profiles": prof_rel, "code": code_rel},
                                      "source_sha256": sha256_file(adapter_path)}})
    smoke = {}
    for m in members:
        smoke[m["name"]] = smoke_play(load_entry_spec(m["entry"], m["name"], P.root))
    missing_k = [c for c in cells if c not in kmap]
    write_json(out / "members.json", {"format": "heldout-hr-members/v1", "created_utc": utc(), "members": members,
                                      "missing_k": missing_k})
    report = {"format": "heldout-hr-fit/v1", "created_utc": utc(), "seconds": round(time.time() - t0, 1),
              "seed_key": "heldout_fit", "seed_passed_to_k_fit": bool(kinfo.get("seed_passed")),
              "ab": {"file": rel(ab_path, P.root), "sha256": sha256_file(ab_path), "fitted_on": (rec.get("meta") or {}).get("fitted_on"),
                     "cells": cells, "n_dialogues": {c: (rec["profiles"][key_of[c]].get("n_dialogues")) for c in cells},
                     "model_code": "negotiation.opponents.human (the H_F code), fitted by negotiation.data.fit_human"},
              "k": {"file": prof_rel, "sha256": sha256_file(k_path), "code": code_rel, "code_sha256": exp["human_k"],
                    "fit_return": {k: v for k, v in kinfo.items() if k != "stdout_tail"}, "profiles": kmap,
                    "missing_cells": missing_k, "adapter": rel(adapter_path, P.root)},
              "members": len(members), "smoke_play_vs_boulware_n20": smoke,
              "note": "Human-calibrated members are synthetic stand-ins for humans."}
    write_json(out / "fit_report.json", report)
    print(f"H_R: {len(members)} members ({len(cells)} cells; K for {len(kmap)}) -> {rel(out / 'members.json', P.root)}")
    return report


# ---------------------------------------------------------------------------
# collect
# ---------------------------------------------------------------------------
def read_submission(wd: Path, submit_dir: str = "submit") -> tuple:
    """The strategies in ``<wd>/<submit_dir>``: ``submission.json`` if present, else every ``*.py``
    file in name order (one strategy each). Returns (strategies, problems)."""
    sub = Path(wd) / submit_dir
    if not sub.is_dir():
        return [], [f"{sub} does not exist"]
    sj = sub / "submission.json"
    if sj.is_file():
        try:
            items = json.loads(sj.read_text())["strategies"]
            out = [{"file": str(it["file"]), "class": it.get("class"), "params": dict(it.get("params") or {})}
                   for it in items]
        except (ValueError, KeyError, TypeError) as e:
            return [], [f"{sj} is not valid ({e!r})"]
    else:
        out = [{"file": p.name, "class": None, "params": {}} for p in sorted(sub.glob("*.py"))]
    problems = [f"{it['file']}: not a file in {sub}" for it in out
                if not (sub / it["file"]).is_file() or Path(it["file"]).name != it["file"]]
    return out, problems


def kit_integrity(wd: Path, rec: dict) -> dict:
    """Kit files changed, missing or added (in src/) since the directory was built, and the games
    charged in every kit ledger in the directory."""
    wd = Path(wd)
    files = (rec.get("kit") or {}).get("files") or {}
    changed = sorted(r for r, h in files.items() if (wd / r).is_file() and sha256_file(wd / r) != h)
    missing = sorted(r for r in files if not (wd / r).is_file())
    added = sorted(p.relative_to(wd).as_posix() for p in tree_files(wd / "src") if p.relative_to(wd).as_posix() not in files)
    ledgers, total = {}, 0
    for lp in sorted(wd.rglob("*.jsonl")):
        try:
            entries = [json.loads(x) for x in lp.read_text().splitlines() if x.strip()]
        except (ValueError, OSError):
            ledgers[lp.relative_to(wd).as_posix()] = {"error": "unreadable"}
            continue
        kit_e = [e for e in entries if isinstance(e, dict) and e.get("kit")]
        if kit_e:
            g = int(sum(int(e.get("games_charged", 0)) for e in kit_e))
            ledgers[lp.relative_to(wd).as_posix()] = {"entries": len(kit_e), "games": g}
            total += g
    budget = int((rec.get("kit") or {}).get("budget_games", KIT_BUDGET))
    links = (rec.get("kit") or {}).get("links") or {}
    bad_links = sorted(k for k, t in links.items() if not (wd / k).is_symlink() or os.readlink(wd / k) != t)
    return {"kit_files_changed": changed, "kit_files_missing": missing, "src_files_added": added,
            "links_changed": bad_links, "ledgers": ledgers, "games_used": total, "budget_games": budget,
            "over_budget": total > budget, "clean": not (changed or missing or added or bad_links) and total <= budget}


def settings_record(settings: dict) -> dict:
    out = {}
    for k, v in sorted(settings.items()):
        if isinstance(v, (list, tuple)):
            out[k] = [getattr(x, "name", x) for x in v]
        else:
            out[k] = getattr(v, "name", v)
    return out


def summarize_report(rep, required, disabled=()) -> dict:
    """Pass/fail of an EligibilityReport over the ``required`` checks (None: every check of the report).
    A skipped required check fails, except one the caller disabled on purpose (``disabled``; never in
    production)."""
    checks = {c.name: {"passed": bool(c.passed), "skipped": bool(c.skipped),
                       "summary": c.details[0] if c.details else "", "details": list(c.details[1:20])}
              for c in rep.checks}
    req = [n for n in (list(checks) if required is None else list(required)) if n not in disabled]
    failed = [n for n in req if n not in checks or not checks[n]["passed"] or checks[n]["skipped"]]
    return {"passed": not failed, "required": req, "failed": failed, "checks": checks, "report": rep.format()}


def _elig_task(i: int) -> dict:
    from negotiation import firewall as fw
    from negotiation.core import StrategySpec
    from negotiation.parallel import context
    c = context()
    m, root, settings = c["members"][i], c["root"], c["settings"]
    disabled = ("subprocess_isolation",) if settings.get("subprocess_check") is False else ()
    t0 = time.time()
    try:
        if m["stratum"] == "H_R":       # trusted project code: no single file to scan or re-import
            s = load_entry_spec(m["entry"], m["name"], root)
            s = StrategySpec(s.name, s.factory, s.family, {k: v for k, v in (s.meta or {}).items() if k != "source"})
            out = summarize_report(fw.check_strategy(s, **settings), TRUSTED_REQUIRED)
        else:
            e = m["entry"]
            rep = fw.check_strategy(str(Path(root) / e["path"]), e.get("class"), e.get("params") or {}, **settings)
            out = summarize_report(rep, None if c["policy"] == "full" else CORE_REQUIRED, disabled)
    except Exception as ex:  # noqa: BLE001 - recorded as a failure of this member
        out = {"passed": False, "required": [], "failed": ["error"], "checks": {}, "report": "",
               "error": repr(ex), "traceback": traceback.format_exc()[-2500:]}
    out["seconds"] = round(time.time() - t0, 1)
    return out


def run_eligibility(members: list, root: Path, settings: dict, policy: str, processes: int = 1, consume=None):
    """Check every member; with ``consume``, each result is handed over in member order as it arrives."""
    from negotiation.parallel import fork_map
    return fork_map(_elig_task, range(len(members)), {"members": members, "root": Path(root), "settings": settings,
                                                       "policy": policy}, processes, chunksize=1, consume=consume)


def validate_manifest_r(data: dict, root=None) -> None:
    """The checks of ``negotiation.final.parse_manifest_r`` (claude/final), plus: H_R names a cell, A_R/L_R
    variants are indices, and file entries exist under ``heldout/``."""
    if data.get("format") != FORMAT_MANIFEST_R:
        raise HeldoutError(f"manifest_r: format must be {FORMAT_MANIFEST_R!r}")
    mem = list(data.get("members") or [])
    names = [m.get("name") for m in mem]
    if len(set(names)) != len(names) or not all(isinstance(n, str) and n for n in names):
        raise HeldoutError("manifest_r: member names must be unique non-empty strings")
    for m in mem:
        if m.get("stratum") not in STRATA:
            raise HeldoutError(f"manifest_r member {m['name']!r}: stratum must be one of {STRATA}")
        v = str(m.get("variant", ""))
        if m["stratum"] == "H_R" and v not in ("A", "B", "K"):
            raise HeldoutError(f"manifest_r member {m['name']!r}: H_R variant must be A, B or K")
        if m["stratum"] != "H_R" and not v.isdigit():
            raise HeldoutError(f"manifest_r member {m['name']!r}: variant must be the strategy or instance index")
        if not isinstance(m.get("cluster"), str) or not m["cluster"]:
            raise HeldoutError(f"manifest_r member {m['name']!r} needs a cluster")
        e = m.get("entry")
        if not isinstance(e, dict):
            raise HeldoutError(f"manifest_r member {m['name']!r} needs an 'entry'")
        if root is not None and (e.get("kind") or ("file" if "path" in e else None)) == "file":
            p = Path(root) / e["path"]
            if Path(e["path"]).is_absolute() or not p.is_file() or not e["path"].startswith("heldout/"):
                raise HeldoutError(f"manifest_r member {m['name']!r}: {e['path']} must be a file under heldout/")
            if e.get("source_sha256") and sha256_file(p) != e["source_sha256"]:
                raise HeldoutError(f"manifest_r member {m['name']!r}: {e['path']} changed since it was collected")
    for d in data.get("dropped") or []:
        if not d.get("name") or d.get("stratum") not in STRATA or not d.get("reason"):
            raise HeldoutError(f"manifest_r: dropped entries need name, stratum and reason: {d}")


def cluster_counts(members: list) -> dict:
    out = {}
    for s in STRATA:
        cl = sorted({m["cluster"] for m in members if m["stratum"] == s})
        out[s] = {"clusters": len(cl), "minimum": MIN_CLUSTERS[s], "underpowered": len(cl) < MIN_CLUSTERS[s],
                  "members": sum(m["stratum"] == s for m in members)}
    return out


def gather(P: Paths, submit_dir: str = "submit") -> tuple:
    """Copy every active agent's submission into heldout/ and build the A_R and L_R members.
    Returns (members, agents report)."""
    st = load_state(P)
    members, agents = [], {}
    for key, rec in active_agents(st, "author") + active_agents(st, "implementer"):
        wd = Path(rec["workdir"])
        strategies, problems = read_submission(wd, submit_dir)
        if len(strategies) != rec["expected"]:
            problems.append(f"{len(strategies)} strategies, expected {rec['expected']}")
        a = {"slot": rec["slot"], "kind": rec["kind"], "workdir": str(wd), "submitted": len(strategies),
             "expected": rec["expected"], "problems": problems,
             "integrity": kit_integrity(wd, rec) if wd.is_dir() else {"error": "missing directory"}}
        agents[key] = a
        sub_dir = "A_R" if rec["kind"] == "author" else "L_R"
        dest = P.heldout / sub_dir / (rec["slot"] if rec["kind"] == "author" else rec["cluster"])
        keep = {it["file"] for it in strategies if (wd / submit_dir / it["file"]).is_file()}
        if dest.exists():
            for old in dest.iterdir():
                if old.is_file() and old.name not in keep:
                    old.unlink()
        dest.mkdir(parents=True, exist_ok=True)
        for f in sorted(keep):
            shutil.copyfile(wd / submit_dir / f, dest / f)
        for i, it in enumerate(strategies, start=1):
            if it["file"] not in keep:
                continue
            path = dest / it["file"]
            if rec["kind"] == "author":
                nn = rec["slot"][1:]
                name, cluster = f"ar-{nn}-{i}", f"author{nn}"
            else:
                name, cluster = f"lr-{rec['cluster']}-{i}", rec["cluster"]
            members.append({"name": name, "stratum": rec["stratum"], "cluster": cluster, "variant": str(i),
                            "entry": {"kind": "file", "path": rel(path, P.root), "class": it["class"],
                                      "params": it["params"], "source_sha256": sha256_file(path)},
                            "agent": key, "source": {"workdir": str(wd), "file": f"{submit_dir}/{it['file']}"}})
    return members, agents


def cmd_collect(P: Paths, final: bool = False, processes: int = 1, settings: dict | None = None, policy: str = "full",
                submit_dir: str = "submit", reuse: bool = True, k_rule: str = "cell", resume: bool = False) -> int:
    """Collect, check and (when everything passes, or with ``final``) write manifest_r.json. ``k_rule``:
    a failing K member is dropped in its cell only ("cell"), or K is dropped from every cell ("all");
    protocol 4.2: "If a HELDOUT fit of K fails eligibility, K is dropped"."""
    require_freeze(P)
    require_open_r(P)
    if k_rule not in ("cell", "all"):
        raise HeldoutError("k_rule must be 'cell' or 'all'")
    from negotiation.harness import engine_fingerprint
    settings = dict(PRODUCTION_FW if settings is None else settings)
    srec = settings_record(settings)
    hr_file = P.hr / "members.json"
    hr_rec = json.loads(hr_file.read_text()) if hr_file.is_file() else {}
    hr = hr_rec.get("members") or []
    if not hr:
        if final:
            raise HeldoutError(f"no H_R members ({hr_file}): run hr_fit before 'collect --final'")
        print(f"warning: no H_R members ({hr_file} missing): run hr_fit", file=sys.stderr)
    members, agents = gather(P, submit_dir)
    members = [dict(m) for m in hr] + members
    efp = engine_fingerprint()
    for m in members:
        m["fingerprint"] = sha256_bytes(canon({"entry": m["entry"], "files": _referenced(m["entry"], P.root),
                                               "settings": srec, "policy": "trusted" if m["stratum"] == "H_R" else policy,
                                               "engine": efp}).encode())
    elig_path = P.heldout / "eligibility.json"
    prev = {}
    if reuse and elig_path.is_file():
        prev = {r["name"]: r for r in json.loads(elig_path.read_text()).get("members", [])
                if r.get("passed") and r.get("fingerprint")}
    todo = [m for m in members if not (m["name"] in prev and prev[m["name"]]["fingerprint"] == m["fingerprint"])]
    print(f"eligibility: {len(todo)} of {len(members)} members to check ({len(members) - len(todo)} unchanged and "
          f"passed before); settings {srec}")
    # Crash safety: every result is appended to a cache as it arrives. ``resume`` serves the cached results of
    # an interrupted run (same fingerprints); the cache is deleted once eligibility.json is written, so a later
    # collect re-checks failures as before.
    cache_path = P.root / ".coordinator" / "eligibility_cache.jsonl"
    cached = {}
    if resume and cache_path.is_file():
        for ln in cache_path.read_text().splitlines():
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            cached[rec["fingerprint"]] = rec["result"]
    elif cache_path.exists():
        cache_path.unlink()
    run = [m for m in todo if m["fingerprint"] not in cached]
    if cached:
        print(f"resume: {len(todo) - len(run)} results served from {cache_path}")
    got = {}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with cache_path.open("a") as fh:
        order = iter(run)

        def keep(res):
            m = next(order)
            got[m["name"]] = res
            fh.write(json.dumps({"fingerprint": m["fingerprint"], "name": m["name"], "result": res}) + "\n")
            fh.flush()

        if run:
            run_eligibility(run, P.root, settings, policy, processes, consume=keep)
    fresh = {m["name"]: (got[m["name"]] if m["name"] in got else cached[m["fingerprint"]]) for m in todo}
    rows = []
    for m in members:
        r = dict(prev[m["name"]], reused=True) if m["name"] not in fresh else dict(fresh[m["name"]], reused=False,
                                                                                  checked_utc=utc())
        rows.append({**{k: m[k] for k in ("name", "stratum", "cluster", "variant", "entry", "fingerprint")},
                     "agent": m.get("agent"), "source": m.get("source"),
                     **{k: r.get(k) for k in ("passed", "required", "failed", "checks", "report", "error", "traceback",
                                              "seconds", "reused", "checked_utc")}})
    repairs = {}
    for r in rows:
        if not r["passed"] and r["stratum"] != "H_R":
            repairs.setdefault(r["agent"], []).append({"name": r["name"], "file": (r["source"] or {}).get("file"),
                                                       "failed": r["failed"], "report": r["report"] or r.get("error")})
    for key, a in agents.items():
        if a["problems"]:
            repairs.setdefault(key, []).insert(0, {"submission": a["problems"]})
    kept = [r for r in rows if r["passed"]]
    hr_failed = [r["name"] for r in rows if r["stratum"] == "H_R" and not r["passed"]]
    summary = {"members": len(rows), "passed": len(kept), "failed": len(rows) - len(kept),
               "by_stratum": {s: {"members": sum(r["stratum"] == s for r in rows),
                                  "passed": sum(r["stratum"] == s and r["passed"] for r in rows)} for s in STRATA}}
    elig = {"format": "heldout-eligibility/v1", "created_utc": utc(), "settings": srec, "policy": policy,
            "required": {"A_R/L_R": "every check" if policy == "full" else list(CORE_REQUIRED),
                         "H_R": list(TRUSTED_REQUIRED)},
            "engine_fingerprint": efp, "summary": summary, "clusters_if_final": cluster_counts(kept),
            "agents": agents, "repairs": repairs, "h_r_failed": hr_failed, "members": rows}
    write_json(elig_path, elig)
    if cache_path.exists():
        cache_path.unlink()
    print(json.dumps(summary))
    for key, items in repairs.items():
        print(f"repair {key}: " + "; ".join(str(it.get("submission") or f"{it['name']} ({it['file']}): {it['failed']}")
                                           for it in items))
    if hr_failed:
        print("H_R members failing eligibility (K is dropped per cell; A/B failures are dropped and logged): "
              + ", ".join(hr_failed))
    if (repairs or hr_failed) and not final:
        print(f"{elig_path}: send each agent its failures for repair (protocol 4.2), then re-run collect; "
              "'collect --final' drops what still fails and writes manifest_r.json")
        return 2
    over = [k for k, a in agents.items() if a["submitted"] > a["expected"]]
    if over:
        raise HeldoutError(f"agents with more strategies than expected (resolve by hand): {over}")
    dropped = [{"name": r["name"], "stratum": r["stratum"], "cluster": r["cluster"], "variant": r["variant"],
                "reason": "failed eligibility after repair: " + ", ".join(r["failed"] or ["error"])}
               for r in rows if not r["passed"]]
    k_failed = [r["name"] for r in rows if r["stratum"] == "H_R" and r["variant"] == "K" and not r["passed"]]
    if k_rule == "all" and k_failed:
        for r in kept:
            if r["stratum"] == "H_R" and r["variant"] == "K":
                dropped.append({"name": r["name"], "stratum": "H_R", "cluster": r["cluster"], "variant": "K",
                                "reason": f"K dropped from H_R (protocol 4.2): a HELDOUT fit of K failed ({k_failed[0]})"})
        kept = [r for r in kept if not (r["stratum"] == "H_R" and r["variant"] == "K")]
    for cell in hr_rec.get("missing_k") or []:
        dropped.append({"name": f"hr-{cell}-K", "stratum": "H_R", "cluster": cell, "variant": "K",
                        "reason": "the K fit produced no profile for this cell"})
    st = load_state(P)
    for key, a in agents.items():
        if a["submitted"] < a["expected"]:
            rec = st["agents"][key]
            nn = rec["slot"][1:] if rec["kind"] == "author" else None
            dropped.append({"name": f"ar-{nn}-missing" if nn else f"lr-{rec['cluster']}-missing", "stratum": rec["stratum"],
                            "cluster": f"author{nn}" if nn else rec["cluster"], "variant": "*",
                            "reason": f"{a['expected'] - a['submitted']} of {a['expected']} strategies not submitted"})
    counts = cluster_counts(kept)
    k_out = sorted({d["cluster"] for d in dropped if d["stratum"] == "H_R" and d["variant"] == "K"})
    notes = [f"{s}: {c['clusters']} clusters, {c['members']} members (minimum {c['minimum']} clusters)"
             + (" UNDERPOWERED" if c["underpowered"] else "") for s, c in counts.items()]
    if k_out:
        notes.append(f"K dropped in {len(k_out)} cells (rule '{k_rule}'; those cells use mean(A, B)): {', '.join(k_out)}")
    notes.append(f"eligibility: heldout/eligibility.json ({srec}); human-calibrated members are synthetic stand-ins")
    manifest = {"format": FORMAT_MANIFEST_R, "created_utc": utc(),
                "members": [{k: r[k] for k in ("name", "stratum", "cluster", "variant", "entry")} for r in kept],
                "dropped": dropped, "notes": "; ".join(notes)}
    validate_manifest_r(manifest, P.root)
    write_json(P.heldout / "manifest_r.json", manifest)
    print(f"{rel(P.heldout / 'manifest_r.json', P.root)}: {len(kept)} members; {len(dropped)} dropped; " + "; ".join(notes))
    return 0


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
_ABS_PATH = re.compile(r"(?<![\w.~/-])(/(?:[\w.@+-]+/)*[\w.@+-]+)")
ALLOWED_PATHS = ("/usr/", "/bin/", "/lib/", "/lib64/", "/etc/", "/dev/", "/proc/", "/sys/", "/opt/")
OWN = "OWN_WORKDIR"


def audit_agent(tpath: Path, workdir: str | None, patterns: list, at) -> dict:
    """Every tool-call input of one transcript, with the agent's own directory masked, against
    ``patterns`` [(class, regex, source)]."""
    own_spill = set()
    hits, benign, outside = [], [], Counter()
    masks = sorted({str(workdir), str(Path(workdir).resolve())} if workdir else set(), key=len, reverse=True)
    n = 0
    for tool, inp in at.tool_inputs(tpath, None, own_spill):
        n += 1
        masked = inp
        for mk in masks:
            masked = masked.replace(mk, OWN)
        for cls, rx, src in patterns:
            for mt in re.finditer(rx, masked, flags=re.I):
                ctx = masked[max(0, mt.start() - 80): mt.end() + 80]
                if cls == "H" and rx == r"/root/\.claude" and tool == "Read":
                    fp = json.loads(inp).get("file_path", "")
                    if fp in own_spill:
                        benign.append({"reason": "own persisted tool output", "path": fp})
                        continue
                hits.append({"class": cls, "pattern": rx, "source": src, "tool": tool, "context": ctx})
        for p in _ABS_PATH.findall(masked):
            if not p.startswith(ALLOWED_PATHS):
                outside[p] += 1
    return {"transcript": str(tpath), "transcript_sha256": sha256_file(tpath), "workdir": workdir, "tool_calls": n,
            "n_hits": len(hits), "by_class": dict(Counter(h["class"] for h in hits)), "hits": hits[:60],
            "benign_own_spilled_outputs": len(benign), "benign": benign[:20],
            "paths_outside_workdir": dict(outside.most_common(40))}


def cmd_audit(P: Paths, transcripts, out_json=None, out_md=None) -> dict:
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import audit_transcripts as at
    amap = json.loads(Path(transcripts).read_text())
    st = load_state(P)
    patterns = [(c, rx, "Appendix B") for c, rx in at.PATTERNS]
    patterns += [("P", r"workspace/", "protocol 8 step 6: the worker clones (freeze/ is already in Appendix B)"),
                 ("X", re.escape(str(P.root.resolve())), "supplementary: the repository, outside every post-freeze "
                                                         "path allowlist")]
    report = {"format": "heldout-transcript-audit/v1", "created_utc": utc(),
              "patterns": [{"class": c, "regex": rx, "source": s} for c, rx, s in patterns],
              "masked": "each agent's own working directory", "agents": {}}
    for agent, v in amap.items():
        tp = Path(v if isinstance(v, str) else v["transcript"])
        wd = (v.get("workdir") if isinstance(v, dict) else None) or (st["agents"].get(agent) or {}).get("workdir")
        if not tp.is_file():
            report["agents"][agent] = {"error": f"transcript missing: {tp}", "workdir": wd}
            continue
        report["agents"][agent] = audit_agent(tp, wd, patterns, at)
    flagged = sorted(a for a, r in report["agents"].items() if r.get("n_hits") or r.get("error"))
    report["review"] = flagged
    out_json = Path(out_json) if out_json else P.coord / "heldout_audit.json"
    write_json(out_json, report)
    classes = [c for c in dict.fromkeys(c for c, _, _ in patterns)]
    L = ["# Transcript audit of the post-freeze agents (protocol 8 step 6, Appendix B)", "",
         f"Run: {report['created_utc']}, with `scripts/coordinator/setup_heldout.py audit`. Patterns: Appendix B; "
         "`workspace/` (the worker clones; `freeze/` is already in Appendix B); and, supplementary, the repository "
         "path (class X). Each agent's own working directory is masked before matching. Full contexts: "
         f"`{rel(out_json, P.root) if out_json.resolve().is_relative_to(P.root.resolve()) else out_json}`.", "",
         "| Agent | Transcript SHA-256 (at audit) | Tool calls | " + " | ".join(classes)
         + " | Own spilled outputs (benign) | Distinct paths outside its directory |",
         "|---|---|---|" + "---|" * len(classes) + "---|---|"]
    for a, r in sorted(report["agents"].items()):
        if r.get("error"):
            L.append(f"| {a} | {r['error']} | | " + " | ".join("" for _ in classes) + " | | |")
            continue
        L.append(f"| {a} | `{r['transcript_sha256']}` | {r['tool_calls']} | "
                 + " | ".join(str(r["by_class"].get(c, 0)) for c in classes)
                 + f" | {r['benign_own_spilled_outputs']} | {len(r['paths_outside_workdir'])} |")
    L += ["", ("**Review:** no matches in any class." if not flagged else
               f"**Review needed:** {', '.join(flagged)}. A real access means replacement by a fresh agent on the same "
               "sealed prompt (protocol 8 step 6); a false positive is logged with its reason."), ""]
    out_md = Path(out_md) if out_md else P.root / "research" / "audits" / "transcript_audit_heldout.md"
    write_text_atomic(out_md, "\n".join(L))
    print("\n".join(L))
    return report


# ---------------------------------------------------------------------------
# manifest2 and status
# ---------------------------------------------------------------------------
def cmd_manifest2(P: Paths, force: bool = False) -> dict:
    require_freeze(P)
    out = P.root / "freeze" / "manifest2.json"
    if out.exists() and not force:
        raise HeldoutError(f"{out} exists: Manifest 2 is written once")
    mr = P.heldout / "manifest_r.json"
    if not mr.is_file():
        raise HeldoutError(f"{mr} does not exist: run collect first")
    validate_manifest_r(json.loads(mr.read_text()), P.root)
    exp = expected_hashes(P)
    for name in SEALED_MD:
        if (P.revealed / name).exists():
            _verify_md(P.revealed / name, exp[name])
    files = {rel(p, P.root): sha256_file(p) for p in tree_files(P.heldout)}
    m2 = {"format": FORMAT_MANIFEST2, "created_utc": utc(), "heldout_dir": rel(P.heldout, P.root),
          "manifest_r": rel(mr, P.root), "files": files}
    write_json(out, m2)
    print(f"{rel(out, P.root)}: {len(files)} files under heldout/")
    return m2


def cmd_status(P: Paths, submit_dir: str = "submit") -> list:
    st = load_state(P)
    rows = []
    for key, rec in sorted(st["agents"].items(), key=lambda kr: (kr[1]["kind"], kr[1]["slot"], kr[0])):
        wd = Path(rec["workdir"])
        strategies, problems = read_submission(wd, submit_dir) if wd.is_dir() else ([], ["missing directory"])
        integ = kit_integrity(wd, rec) if wd.is_dir() else {}
        rows.append({"agent": key, "kind": rec["kind"], "active": rec.get("active", True), "workdir": str(wd),
                     "submitted": len(strategies), "expected": rec["expected"], "games_used": integ.get("games_used"),
                     "kit_clean": integ.get("clean"), "problems": problems})
        print(f"{key:<28} {rec['kind']:<11} {'active' if rec.get('active', True) else 'retired':<8} "
              f"{len(strategies)}/{rec['expected']} files  games {integ.get('games_used', 0):>10,}  "
              f"kit {'ok' if integ.get('clean') else 'CHANGED or over budget'}  {wd}")
    return rows


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _paths(a) -> Paths:
    return Paths(root=Path(a.root), src_root=Path(a.src_root or a.root), work=Path(a.work), sealed=a.sealed,
                 k_dir=Path(a.k_dir), k_backup=a.k_backup, protocol=a.protocol)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="setup_heldout.py", description="Build and collect the held-out pool R "
                                 "(protocol 4.2, 8 steps 6-7). See the module docstring.")
    ap.add_argument("--root", default=str(ROOT), help="repository root (default: this checkout)")
    ap.add_argument("--src-root", default=None, help="code root copied into the kits (default: --root)")
    ap.add_argument("--work", default=str(DEFAULT_WORK), help="parent of the agent directories")
    ap.add_argument("--sealed", default=None, help="sealed folder (default: <root>/.sealed)")
    ap.add_argument("--k-dir", default=str(DEFAULT_K_DIR), help="the sealed K folder")
    ap.add_argument("--k-backup", default=None, help="its backup (default: <sealed>/backup/human_k)")
    ap.add_argument("--protocol", default=None, help="protocol file (default: <root>/research/protocol.md)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reveal", help="verify the sealed files and copy them to heldout/sealed/")
    r.add_argument("--k-source", choices=("primary", "backup"), default="primary")
    r.add_argument("--k-hash-cmd", default=None, help="command printing the K folder's hash ({python} {script} {folder})")
    r.add_argument("--expect", action="append", default=[], help="NAME=SHA256 override of a section-13 hash")
    for name, hlp in (("authors", "build the 10 author directories"),
                      ("implementers", "build one directory per held-out literature family")):
        s = sub.add_parser(name, help=hlp)
        s.add_argument("--only", default=None, help="comma-separated agents (a01,... or family slugs)")
        s.add_argument("--replace", default=None, help="replace this agent by a fresh one (protocol 8 step 6)")
        s.add_argument("--reason", default=None)
        s.add_argument("--no-claude-md", action="store_true", help="do not write the directory's CLAUDE.md")
        s.add_argument("--append-isolation", action="store_true",
                       help="append Deviation 3's two isolation sentences after the verbatim template (log it)")
        if name == "authors":
            s.add_argument("--philosophy-field", choices=("text", "title_text"), default="text",
                           help="{PHILOSOPHY} = the quoted text (default) or 'Title: text'")
    h = sub.add_parser("hr_fit", help="HELDOUT fits of H_R (A, B and K)")
    h.add_argument("--seeds", default=None, help="production seed file (default: $NEGOTIATION_SEEDS)")
    h.add_argument("--k-hash-cmd", default=None)
    h.add_argument("--force", action="store_true")
    c = sub.add_parser("collect", help="copy the strategies, check eligibility, write manifest_r.json")
    c.add_argument("--final", action="store_true", help="drop what still fails and write manifest_r.json")
    c.add_argument("--processes", type=int, default=1)
    c.add_argument("--policy", choices=("full", "core"), default="full")
    c.add_argument("--n", type=int, default=PRODUCTION_FW["n"], help="battery size of check_strategy")
    c.add_argument("--production-sizes", default="2000,10000")
    c.add_argument("--speed-limit", type=float, default=PRODUCTION_FW["speed_limit"])
    c.add_argument("--speed-n", type=int, default=PRODUCTION_FW["speed_n"])
    c.add_argument("--no-subprocess", action="store_true",
                   help="skip the clean-subprocess check (then not required; dry runs only, never production)")
    c.add_argument("--no-reuse", action="store_true", help="re-check members that passed before")
    c.add_argument("--resume", action="store_true",
                   help="serve the results an interrupted collect cached in .coordinator/eligibility_cache.jsonl")
    c.add_argument("--submit-dir", default="submit")
    c.add_argument("--k-rule", choices=("cell", "all"), default="cell",
                   help="a failing K member drops K in its cell (default) or in every cell (protocol 4.2)")
    u = sub.add_parser("audit", help="transcript audit of the post-freeze agents")
    u.add_argument("--transcripts", required=True, help="JSON map agent -> transcript path (or {transcript, workdir})")
    u.add_argument("--out-json", default=None)
    u.add_argument("--out-md", default=None)
    m = sub.add_parser("manifest2", help="freeze/manifest2.json")
    m.add_argument("--force", action="store_true")
    sub.add_parser("status", help="the agents, their submissions and budgets")
    a = ap.parse_args(argv)
    P = _paths(a)
    try:
        if a.cmd == "reveal":
            rep = cmd_reveal(P, a.k_hash_cmd, a.k_source, dict(x.split("=", 1) for x in a.expect))
            print(json.dumps({k: rep[k] for k in ("files", "salt", "split", "human_k") if k in rep}, indent=1)[:6000])
            print("already revealed (verified)" if rep.get("already_revealed") else f"revealed to {rep['copied_to']}")
        elif a.cmd == "authors":
            cmd_authors(P, a.only.split(",") if a.only else None, a.replace, a.reason, a.philosophy_field,
                        not a.no_claude_md, append_isolation=a.append_isolation)
        elif a.cmd == "implementers":
            cmd_implementers(P, a.only.split(",") if a.only else None, a.replace, a.reason, not a.no_claude_md,
                             append_isolation=a.append_isolation)
        elif a.cmd == "hr_fit":
            cmd_hr_fit(P, a.seeds, None, a.k_hash_cmd, a.force)
        elif a.cmd == "collect":
            settings = {"n": a.n, "speed_limit": a.speed_limit, "speed_n": a.speed_n,
                        "production_sizes": tuple(int(x) for x in a.production_sizes.split(",") if x.strip())}
            if a.no_subprocess:
                settings["subprocess_check"] = False
            return cmd_collect(P, a.final, a.processes, settings, a.policy, a.submit_dir, not a.no_reuse, a.k_rule,
                               a.resume)
        elif a.cmd == "audit":
            cmd_audit(P, a.transcripts, a.out_json, a.out_md)
        elif a.cmd == "manifest2":
            cmd_manifest2(P, a.force)
        elif a.cmd == "status":
            cmd_status(P)
    except HeldoutError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    from negotiation import runtime as _runtime
    _runtime.ensure_hashseed()
    sys.exit(main())
