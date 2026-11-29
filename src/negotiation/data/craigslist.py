"""Text-free loader for CraigslistBargain (He, Chen, Balakrishnan & Liang 2018).

The raw JSON (``data/raw/craigslist/``, re-created by
``scripts/download_craigslist.py`` and checksum-verified on every read) is
mapped to the numeric schema below. Utterance text is read only to compute the
claim tags and is then dropped: no text, listing title, description or image
leaves this module.

Schema
------
``Dialogue`` (one per chat):

=====================  ======================================================
dialogue_id            raw ``uuid``
post_id                Craigslist post (``scenario.post_id``); the split unit
scenario_id            raw ``scenario_uuid`` (one post has several scenarios)
category               furniture, housing, bike, car, electronics, phone
listing_price          listing price in the listing's own units (dollars,
                       monthly rent for housing); every ratio below divides by it
buyer_target           buyer's private target (a fraction of the listing)
seller_target          seller's target (always the listing price)
orig_split             "train" | "dev" | "test" (the original release split)
partition              "DEV" | "HELDOUT" (our post-level split, ``split.py``)
events                 tuple of ``Event`` in chat order
deal                   True iff the final structured offer was accepted
final_price_ratio      deal price / listing (None without a deal)
end                    "deal" | "rejected" (final offer rejected) | "quit" |
                       "none" (no formal ending: chat abandoned)
=====================  ======================================================

``Event``:

=============  ==============================================================
role           "buyer" | "seller"
action         "message" | "offer" | "accept" | "reject" | "quit"
price_ratio    message: the rule-based parser's price / listing (None if the
               parser found none or left no metadata); offer: the structured
               offer price / listing; None otherwise
intent         the parser's dialogue act for messages (intro, init-price,
               counter-price, insist, vague-price, inquiry, inform, agree,
               disagree, unknown) or None (no metadata; the original test
               split has none). Machine-generated, not human labels.
claims         sorted tuple of claim tags matched in the message text by the
               scoping regular expressions (``CLAIM_PATTERNS``); () otherwise
=============  ==============================================================

HELDOUT guard
-------------
``load_dialogues("heldout")`` (and ``"all"``, which contains HELDOUT) raises
``HeldoutAccessError`` unless the caller passes ``allow_heldout=True`` AND the
freeze manifest ``freeze/manifest.json`` exists. Until the strategies are
frozen, only DEV can be loaded. The one exception is
``import_check_descriptives``, which recomputes over the full corpus exactly
the aggregates that the scoping report (``research/data_scoping.md`` 3.1)
already published, and returns nothing else; it exists to verify the import.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, median

import numpy as np

from negotiation.data import split as _split
from negotiation.data.raw import RAW_DIR, RAW_FILES, ROOT, read_raw

FREEZE_MANIFEST = ROOT / "freeze" / "manifest.json"
PROCESSED_DIR = ROOT / "data" / "processed"
PROCESSED_FINGERPRINTS = ROOT / "data" / "checksums" / "processed.json"

OFFER_INTENTS = ("init-price", "counter-price", "insist")  # acts that propose a price

# Claim keyword patterns, copied from the scoping appendix (case-insensitive).
CLAIM_PATTERNS = {
    "final": re.compile(r"\bfinal\b", re.I),
    "lowest": re.compile(r"\b(lowest|highest|bottom|best i can|best i could)\b", re.I),
    "firm": re.compile(r"\bfirm\b", re.I),
    "outside_broad": re.compile(
        r"\b(an?other|other|second|more) (buyers?|offers?|people|person|interested)\b"
        r"|\bsomeone else\b|\b(other|another) (one|place|seller|listing)\b", re.I),
    "outside_strict": re.compile(
        r"\b(i|we)('ve| have|'ve got| got| already have)( got)? (an?other|other|\d+|two|three|"
        r"several|more) (other )?(buyers?|offers?|people|person|interested|listing|deal)\b"
        r"|\bsomeone else (is |who is |that is |who's |that's )?(interested|looking|offer|"
        r"willing|coming)"
        r"|\bbetter (deal|offer|price) (for|at|on|from|elsewhere)\b", re.I),
    "cash": re.compile(r"\bcash\b", re.I),
    "budget": re.compile(r"\b(budget|afford)\b", re.I),
    "walkaway": re.compile(r"\b(walk away|no deal|take it or leave it|deal breaker)\b", re.I),
}
CLAIM_TAGS = tuple(CLAIM_PATTERNS)


class HeldoutAccessError(PermissionError):
    """Raised on any attempt to load HELDOUT dialogues before the freeze."""


@dataclass(frozen=True)
class Event:
    role: str
    action: str
    price_ratio: float | None
    intent: str | None
    claims: tuple = ()

    @property
    def is_price_proposal(self) -> bool:
        """A message the parser tagged as proposing a price, with a parsed price > 0
        (a parsed price of 0 is treated as parser noise, as in the scoping code)."""
        return (self.action == "message" and self.intent in OFFER_INTENTS
                and self.price_ratio is not None and self.price_ratio > 0)


@dataclass(frozen=True)
class Dialogue:
    dialogue_id: str
    post_id: str
    scenario_id: str
    category: str
    listing_price: float
    buyer_target: float
    seller_target: float
    orig_split: str
    partition: str
    events: tuple
    deal: bool
    final_price_ratio: float | None
    end: str

    @property
    def buyer_target_ratio(self) -> float | None:
        return self.buyer_target / self.listing_price if self.listing_price > 0 else None

    @property
    def n_messages(self) -> int:
        return sum(e.action == "message" for e in self.events)

    @property
    def has_parser_metadata(self) -> bool:
        return self.orig_split in ("train", "dev")

    def proposals(self) -> list:
        """(role, price_ratio) of the parser's price proposals, in order."""
        return [(e.role, e.price_ratio) for e in self.events if e.is_price_proposal]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["events"] = [asdict(e) for e in self.events]
        return d

    @staticmethod
    def from_dict(d: dict) -> "Dialogue":
        ev = tuple(Event(e["role"], e["action"], e["price_ratio"], e["intent"],
                         tuple(e["claims"])) for e in d["events"])
        return Dialogue(**{**d, "events": ev})


# ---------------------------------------------------------------------------
# Raw -> schema
# ---------------------------------------------------------------------------
def claim_tags(text) -> tuple:
    if not isinstance(text, str):
        return ()
    return tuple(sorted(k for k, rx in CLAIM_PATTERNS.items() if rx.search(text)))


def _ratio(price, listing):
    if price is None or listing is None or listing <= 0:
        return None
    try:
        p = float(price)
    except (TypeError, ValueError):
        return None
    return p / listing if np.isfinite(p) else None


def convert(d: dict, orig_split: str, assignment: dict) -> Dialogue:
    """Map one raw dialogue to the text-free schema."""
    sc = d["scenario"]
    kbs = sc["kbs"]
    role = {i: kb["personal"]["Role"] for i, kb in enumerate(kbs)}
    target = {kb["personal"]["Role"]: kb["personal"]["Target"] for kb in kbs}
    listing = float(kbs[0]["item"]["Price"])
    events = []
    for e in d["events"]:
        act = e["action"]
        r = role[e["agent"]]
        if act == "message":
            m = e.get("metadata") or {}
            events.append(Event(r, act, _ratio(m.get("price"), listing), m.get("intent"),
                                claim_tags(e.get("data"))))
        elif act == "offer":
            price = (e.get("data") or {}).get("price")
            events.append(Event(r, act, _ratio(price, listing), None, ()))
        else:
            events.append(Event(r, act, None, None, ()))
    o = d.get("outcome") or {}
    deal = o.get("reward") == 1 and o.get("offer") is not None
    acts = {e.action for e in events}
    end = "deal" if deal else "rejected" if "reject" in acts else "quit" if "quit" in acts else "none"
    pid = str(sc["post_id"])
    return Dialogue(
        dialogue_id=str(d["uuid"]), post_id=pid, scenario_id=str(d["scenario_uuid"]),
        category=str(sc["category"]), listing_price=listing,
        buyer_target=float(target["buyer"]), seller_target=float(target["seller"]),
        orig_split=orig_split, partition=assignment[pid], events=tuple(events),
        deal=bool(deal),
        final_price_ratio=_ratio(o["offer"].get("price"), listing) if deal else None,
        end=end)


def _dialogues_unguarded(raw_dir: Path = RAW_DIR) -> list:
    """ALL dialogues, both partitions. Private: only for the guarded loader and the
    import check. Never call it from fitting or analysis code."""
    assignment = _split.load_assignment()
    out = []
    for orig, name in RAW_FILES.items():
        out += [convert(d, orig, assignment) for d in read_raw(Path(raw_dir) / name)]
    return out


def _check_heldout_access(allow_heldout: bool) -> None:
    if not allow_heldout:
        raise HeldoutAccessError(
            "HELDOUT CraigslistBargain posts are reserved for the final evaluation; "
            "pass allow_heldout=True only after the freeze.")
    if not FREEZE_MANIFEST.exists():
        raise HeldoutAccessError(
            f"allow_heldout=True but no freeze manifest at {FREEZE_MANIFEST}; "
            "HELDOUT stays closed until the strategies are frozen.")
    json.loads(FREEZE_MANIFEST.read_text())  # must at least be valid JSON


def load_dialogues(partition: str = "dev", *, allow_heldout: bool = False,
                   raw_dir: Path = RAW_DIR) -> list:
    """Dialogues of one partition: "dev", "heldout" (guarded) or "all" (guarded)."""
    part = partition.upper()
    if part not in (_split.DEV, _split.HELDOUT, "ALL"):
        raise ValueError(f"unknown partition {partition!r}")
    if part != _split.DEV:
        _check_heldout_access(allow_heldout)
    ds = _dialogues_unguarded(raw_dir)
    return ds if part == "ALL" else [d for d in ds if d.partition == part]


# ---------------------------------------------------------------------------
# Processed cache (gitignored) with committed fingerprints
# ---------------------------------------------------------------------------
def write_processed(partition: str = "dev", *, allow_heldout: bool = False,
                    raw_dir: Path = RAW_DIR) -> Path:
    """Write the text-free schema of one partition to data/processed/ (JSON lines,
    gitignored) and record its SHA-256 in data/checksums/processed.json."""
    ds = load_dialogues(partition, allow_heldout=allow_heldout, raw_dir=raw_dir)
    ds = sorted(ds, key=lambda d: d.dialogue_id)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    path = PROCESSED_DIR / f"craigslist_{partition.lower()}.jsonl"
    text = "".join(json.dumps(d.to_dict(), sort_keys=True) + "\n" for d in ds)
    path.write_text(text)
    rec = (json.loads(PROCESSED_FINGERPRINTS.read_text())
           if PROCESSED_FINGERPRINTS.exists() else {})
    rec[path.name] = {"sha256": hashlib.sha256(text.encode()).hexdigest(),
                      "dialogues": len(ds), "schema": "negotiation.data.craigslist.Dialogue"}
    PROCESSED_FINGERPRINTS.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n")
    return path


def read_processed(partition: str = "dev", *, allow_heldout: bool = False) -> list:
    """Read a processed partition after checking its committed fingerprint."""
    if partition.upper() != _split.DEV:
        _check_heldout_access(allow_heldout)
    path = PROCESSED_DIR / f"craigslist_{partition.lower()}.jsonl"
    text = path.read_text()
    want = json.loads(PROCESSED_FINGERPRINTS.read_text())[path.name]["sha256"]
    if hashlib.sha256(text.encode()).hexdigest() != want:
        raise ValueError(f"{path} does not match its committed fingerprint")
    return [Dialogue.from_dict(json.loads(line)) for line in text.splitlines()]


# ---------------------------------------------------------------------------
# Import check: the scoping descriptives, full corpus, aggregates only
# ---------------------------------------------------------------------------
def first_offer_stats(dialogues) -> tuple:
    """Scoping definition (data_scoping.md appendix): among dialogues with parser
    metadata, the buyer's first price proposal / listing in buyer-opened
    dialogues, and the seller's first counter after it."""
    b_first, s_counter = [], []
    for d in dialogues:
        if not d.has_parser_metadata or d.listing_price <= 0:
            continue
        props = d.proposals()
        if not props or props[0][0] != "buyer":
            continue
        b_first.append(props[0][1])
        nxt = [p for r, p in props[1:] if r == "seller"]
        if nxt:
            s_counter.append(nxt[0])
    return b_first, s_counter


def import_check_descriptives(raw_dir: Path = RAW_DIR) -> dict:
    """Recompute the scoping report's full-corpus descriptives (aggregates only)."""
    ds = _dialogues_unguarded(raw_dir)
    b_first, s_counter = first_offer_stats(ds)
    finals = [d.final_price_ratio for d in ds if d.deal and d.final_price_ratio is not None]
    return {
        "dialogues": len(ds),
        "by_orig_split": {s: sum(d.orig_split == s for d in ds) for s in RAW_FILES},
        "scenarios": len({d.scenario_id for d in ds}),
        "posts": len({d.post_id for d in ds}),
        "deal_share": mean(d.deal for d in ds),
        "end_counts": {k: sum(d.end == k for d in ds) for k in ("deal", "rejected", "quit", "none")},
        "buyer_first_offer_median": float(np.median(b_first)),
        "buyer_first_offer_n": len(b_first),
        "seller_counter_median": float(np.median(s_counter)),
        "seller_counter_n": len(s_counter),
        "final_price_median": float(np.median(finals)),
        "final_price_n": len(finals),
        "messages_median": median(d.n_messages for d in ds),
    }


if __name__ == "__main__":  # python -m negotiation.data.craigslist
    import sys
    if "--write-processed" in sys.argv:
        print("wrote", write_processed("dev"))
    print(json.dumps(import_check_descriptives(), indent=1))
