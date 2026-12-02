#!/usr/bin/env python
"""Verify the final evaluation's inputs and outputs with the recorded amendments applied.

``scripts/final.py verify`` checks Manifest 1 against the hashes fixed before the run. Deviation 10 changed
one hashed file (``src/negotiation/final.py``) after the start, and ``final/amendments.json`` records its new
hash. The guarded run applies that record when it resumes (``--resume --deviation``), but ``verify`` does not,
so it reports the amended file as a mismatch. The hashed ``final.py`` cannot change after the run, so this
separate script, which is not hashed, makes the check instead:

1. Manifest 1 with the amendment chain applied (``final.load_amendments``: each entry must continue the
   previous hash), using the frozen ``final.verify_manifest1``. The seed digest is checked when the sealed seed
   file is given (``--seeds`` or ``NEGOTIATION_SEEDS``); without it, everything else is checked;
2. Manifest 2 (``final.verify_manifest2``);
3. once ``final/results.json`` exists, every stage file against the sha256 recorded there.

    python scripts/verify_final.py [--seeds .sealed/seeds.json]

Exit status 0 when everything matches, 1 on the first mismatch (the message names the file).
"""
import argparse
import contextlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from negotiation import final as F  # noqa: E402
from negotiation.seeds import load_seeds  # noqa: E402


@contextlib.contextmanager
def _seed_digest_not_checked(manifest1: dict):
    """Without the sealed seed file, let the frozen ``verify_manifest1`` run every other check: its seed-digest
    comparison is made to pass by returning the recorded digest. The report says the digest was not checked."""
    recorded = (manifest1.get("seeds") or {}).get("digest_sha256")
    original = F.seeds_digest
    F.seeds_digest = lambda seeds: recorded
    try:
        yield
    finally:
        F.seeds_digest = original


def verify(root, paths: dict, seed_file=None) -> dict:
    """Make the three checks and return a summary; raise ``final.ManifestError`` on the first mismatch."""
    root = Path(root).resolve()
    out = Path(paths["out"])
    out = out if out.is_absolute() else root / out
    inp = F.load_inputs(root, paths)
    amended = F.load_amendments(out / F.AMENDMENTS, inp.manifest1)
    rep = {"amended": dict(amended)}
    if seed_file is not None:
        v1 = F.verify_manifest1(inp.manifest1, inp, load_seeds(seed_file), seed_file, amended=amended)
        rep["seeds"] = "checked"
    else:
        with _seed_digest_not_checked(inp.manifest1):
            v1 = F.verify_manifest1(inp.manifest1, inp, None, None, amended=amended)
        rep["seeds"] = "not checked (no sealed seed file given)"
    rep["manifest1_files"] = v1["files"]
    rep["manifest2_files"] = F.verify_manifest2(inp.manifest2, inp)["files"]
    rep["stage_files"] = {}
    results = out / F.RESULTS
    if results.exists():
        recorded = json.loads(results.read_text()).get("stage_files") or {}
        if set(recorded) != set(F.STAGES):
            raise F.ManifestError(f"{F.RESULTS}: stage_files lists {sorted(recorded)}, not every stage")
        for stage in F.STAGES:
            entry = recorded[stage]
            got = F.sha256_file(out / entry["file"])
            if got != entry["sha256"]:
                raise F.ManifestError(f"stage file {entry['file']} does not match the hash in {F.RESULTS} "
                                      f"({got[:12]}... != {entry['sha256'][:12]}...)")
            rep["stage_files"][stage] = entry["file"]
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", default=os.environ.get("NEGOTIATION_SEEDS"),
                    help="the sealed seed file (default: $NEGOTIATION_SEEDS); without it the seed digest is not checked")
    a = ap.parse_args(argv)
    try:
        rep = verify(ROOT, F.PROD_PATHS, a.seeds or None)
    except F.ManifestError as e:
        print(f"MISMATCH: {e}")
        return 1
    am = ", ".join(f"{f} ({h[:12]})" for f, h in sorted(rep["amended"].items())) or "none"
    print(f"Manifest 1: {rep['manifest1_files']} files verified; amendments applied: {am}; seed digest: {rep['seeds']}")
    print(f"Manifest 2: {rep['manifest2_files']} files verified")
    if rep["stage_files"]:
        print(f"Stage files: {len(rep['stage_files'])} match final/{F.RESULTS}")
    else:
        print(f"Stage files: not checked (final/{F.RESULTS} does not exist yet)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
