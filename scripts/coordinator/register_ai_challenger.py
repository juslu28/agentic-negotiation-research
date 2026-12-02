"""Coordinator-only: admit an AI challenger's submissions to an arena (protocol 6.5).

    python scripts/coordinator/register_ai_challenger.py --gen G --into H

Takes the files in workspace/challengers/gen_GG/submit/ (at most 3, protocol 6.5),
copies each into .coordinator/challengers/ (the copy is what is played and
archived), runs the eligibility check at production settings (the same settings as
worker submissions: n = 2,000, speed 0.5 s per pairing at n = 10,000), and adds every
passing file to .coordinator/registry/challengers_gen_HH.json as an active
challenger (kind "file", challenger true, candidate false; author "ai_cGG").
Challengers are opponents only, never candidates. Results go to
.coordinator/challengers/ai_c{GG}_eligibility.json and are logged.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation import firewall  # noqa: E402
from negotiation.runtime import ensure_hashseed  # noqa: E402

COORD = ROOT / ".coordinator"
REG = COORD / "registry"
CHAL_DIR = COORD / "challengers"
LOG = ROOT / "research" / "discovery_messages.md"
FW = dict(n=2_000, speed_limit=0.5, speed_n=10_000)   # production eligibility settings (protocol 3)
MAX_FILES = 3


def strategy_classes(path: Path) -> list:
    """The most-derived top-level Strategy subclasses of a file.

    A class counts if it derives from Strategy directly or through other classes of the same
    file; classes that another class of the file derives from (private bases such as a
    copied planner) are dropped, so a file with a base class and one concrete strategy
    yields exactly that strategy."""
    tree = ast.parse(path.read_text())
    bases = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            bases[node.name] = [b.id if isinstance(b, ast.Name) else b.attr if isinstance(b, ast.Attribute) else ""
                                for b in node.bases]

    def is_strategy(name, seen=()):
        if name in seen:
            return False
        return any(b == "Strategy" or (b in bases and is_strategy(b, seen + (name,))) for b in bases.get(name, []))

    strat = [n for n in bases if is_strategy(n)]
    used_as_base = {b for n in strat for b in bases[n]}
    out = [n for n in strat if n not in used_as_base]
    public = [n for n in out if not n.startswith("_")]   # private helper classes (e.g. a copied planner)
    return public if len(public) == 1 else out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True, help="the challenger's generation (its directory gen_GG)")
    ap.add_argument("--into", type=int, required=True, help="the arena generation it joins")
    ap.add_argument("--files", nargs="*", help="only these file names from submit/ (re-checks)")
    ap.add_argument("--class", dest="classes", nargs="*", default=[],
                    help="explicit FILE=CLASS pairs (from the challenger's report) when detection is ambiguous")
    a = ap.parse_args()
    gg, hh = f"{a.gen:02d}", f"{a.into:02d}"
    sub = ROOT / "workspace" / "challengers" / f"gen_{gg}" / "submit"
    files = sorted(p for p in sub.glob("*.py"))
    if a.files:
        files = [p for p in files if p.name in set(a.files)]
    report = {"challenger": f"c{gg}", "into_generation": a.into, "files": []}
    if len(files) > MAX_FILES:
        report["note"] = f"{len(files)} files submitted; only the first {MAX_FILES} by name are considered"
        files = files[:MAX_FILES]
    CHAL_DIR.mkdir(parents=True, exist_ok=True)
    reg_path = REG / f"challengers_gen_{hh}.json"
    chal = json.loads(reg_path.read_text()) if reg_path.exists() else []
    for f in files:
        dst = CHAL_DIR / f"ai_c{gg}_{f.name}"
        if dst.exists() and dst.read_bytes() != f.read_bytes():
            raise SystemExit(f"{dst} exists with different content")
        shutil.copy2(f, dst)
        explicit = dict(x.split("=", 1) for x in a.classes)
        classes = [explicit[f.name]] if f.name in explicit else strategy_classes(dst)
        rec = {"file": f.name, "copy": str(dst), "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
               "classes": classes}
        if len(classes) != 1:
            rec.update(eligible=False, reason=f"expected exactly one Strategy subclass, found {classes}")
            report["files"].append(rec)
            continue
        rep = firewall.check_strategy(str(dst), class_name=classes[0], **FW)
        fails = [c.name for c in rep.checks if (not c.passed) or c.skipped]
        rec.update(eligible=bool(rep.passed), failed_checks=fails)
        report["files"].append(rec)
        if rep.passed:
            name = f"ai_c{gg}:{f.stem}"
            chal = [c for c in chal if c.get("name") != name]
            chal.append({"author": f"ai_c{gg}", "name": name, "kind": "file", "path": str(dst),
                         "class": classes[0], "challenger": True, "candidate": False})
    reg_path.write_text(json.dumps(chal, indent=1))
    (CHAL_DIR / f"ai_c{gg}_eligibility.json").write_text(json.dumps(report, indent=1))
    with LOG.open("a") as fh:
        ok = [r["file"] for r in report["files"] if r.get("eligible")]
        bad = [(r["file"], r.get("reason") or r.get("failed_checks")) for r in report["files"] if not r.get("eligible")]
        fh.write(f"\n## AI challenger c{gg}: submissions admitted to generation {hh}\n\n"
                 f"- eligible: {ok}\n- not eligible: {bad}\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    ensure_hashseed()
    main()
