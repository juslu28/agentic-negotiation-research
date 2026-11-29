"""The DEV / HELDOUT partition of CraigslistBargain, drawn by Craigslist post.

Rule (fixed before any statistic beyond the scoping report was computed)
------------------------------------------------------------------------
Every Craigslist post (``scenario.post_id``; 1,402 posts across the three
original splits) goes to DEV or HELDOUT with probability 1/2 each:

    digest = SHA-256( UTF-8( SALT + "|" + str(post_id) ) )
    u      = int.from_bytes(digest[:8], "big") / 2**64        # uniform on [0, 1)
    partition = "DEV" if u < 0.5 else "HELDOUT"

with the fixed salt ``SALT = "anr-craigslist-split-v1"``. All dialogues of a
post share its partition (a grouped split: never by random rows). The salt is
hard-coded here and was committed before the assignment was computed, so the
split could not be tuned to the data. Changing it is a protocol deviation.

DEV is for fitting and development. HELDOUT is reserved for the final
evaluation and is guarded in code (see ``negotiation.data.craigslist``).

CLI (reads post IDs only, prints partition sizes only)::

    python -m negotiation.data.split            # writes data/splits/craigslist_posts.json
    python -m negotiation.data.split --check    # verifies the committed file
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SALT = "anr-craigslist-split-v1"
DEV = "DEV"
HELDOUT = "HELDOUT"
PARTITIONS = (DEV, HELDOUT)

ROOT = Path(__file__).resolve().parents[3]
SPLIT_FILE = ROOT / "data" / "splits" / "craigslist_posts.json"
RULE = ('u = int.from_bytes(sha256((SALT + "|" + str(post_id)).encode("utf-8"))'
        '.digest()[:8], "big") / 2**64; DEV if u < 0.5 else HELDOUT')


def post_uniform(post_id, salt: str = SALT) -> float:
    """The salted hash of a post ID mapped to [0, 1)."""
    digest = hashlib.sha256((salt + "|" + str(post_id)).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") / 2.0 ** 64


def assign(post_id, salt: str = SALT) -> str:
    return DEV if post_uniform(post_id, salt) < 0.5 else HELDOUT


def load_assignment(path: Path = SPLIT_FILE) -> dict:
    """post_id (str) -> "DEV" | "HELDOUT", from the committed split file."""
    rec = json.loads(Path(path).read_text())
    if rec.get("salt") != SALT:
        raise ValueError("split file was made with a different salt")
    return rec["assignment"]


def build(raw_dir: Path) -> dict:
    """Assign every post in the raw files; return the record (IDs and counts only)."""
    from negotiation.data.raw import RAW_FILES, read_raw

    posts, dialogues = {}, {DEV: 0, HELDOUT: 0}
    for name in RAW_FILES.values():
        for d in read_raw(Path(raw_dir) / name):
            pid = str(d["scenario"]["post_id"])
            part = posts.setdefault(pid, assign(pid))
            dialogues[part] += 1
    counts = {p: sum(v == p for v in posts.values()) for p in PARTITIONS}
    return {
        "dataset": "CraigslistBargain (He et al. 2018), all three original splits",
        "unit": "Craigslist post (scenario.post_id)",
        "salt": SALT,
        "rule": RULE,
        "sizes": {"posts": counts, "dialogues": dialogues},
        "assignment": dict(sorted(posts.items())),
    }


def main(argv=None) -> int:
    from negotiation.data.raw import RAW_DIR

    ap = argparse.ArgumentParser(description="Draw or check the post-level split.")
    ap.add_argument("--raw-dir", default=str(RAW_DIR))
    ap.add_argument("--check", action="store_true",
                    help="verify the committed split file instead of writing it")
    args = ap.parse_args(argv)
    rec = build(Path(args.raw_dir))
    if args.check:
        old = json.loads(SPLIT_FILE.read_text())
        if old["assignment"] != rec["assignment"] or old["sizes"] != rec["sizes"]:
            print("ERROR: committed split differs from a fresh draw", file=sys.stderr)
            return 1
        print("split file verified")
    else:
        SPLIT_FILE.parent.mkdir(parents=True, exist_ok=True)
        SPLIT_FILE.write_text(json.dumps(rec, indent=1) + "\n")
        print(f"wrote {SPLIT_FILE.relative_to(ROOT)}")
    print("sizes:", json.dumps(rec["sizes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
