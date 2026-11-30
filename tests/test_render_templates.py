"""Render templates: coverage, slots, and no verbatim copy of DEV utterances."""
import json
import re
from pathlib import Path

import pytest

from negotiation.data import raw, split

PATH = Path(__file__).resolve().parents[1] / "src" / "negotiation" / "render_templates.json"
T = json.loads(PATH.read_text())
SLOT = {"claim_limit": "{value}", "claim_outside": "{value}"}


def _norm(s: str) -> str:
    s = s.lower().replace("{price}", "0").replace("{value}", "0")
    s = re.sub(r"\$?\d[\d,.]*", "<num>", s)
    return " ".join(re.findall(r"[a-z']+|<num>", s))


@pytest.mark.parametrize("role", ["seller", "buyer"])
def test_coverage_and_slots(role):
    for move in T["meta"]["move_types"]:
        ts = T[role][move]
        assert len(ts) >= 6 and len(set(ts)) == len(ts)
        for t in ts:
            assert SLOT.get(move, "{price}") in t
            t.format(price=42, value=42)          # no stray braces


@pytest.mark.skipif(not raw.raw_available(), reason="raw CraigslistBargain data absent")
def test_no_template_equals_a_dev_utterance():
    templates = {_norm(t) for role in ("seller", "buyer") for m in T["meta"]["move_types"]
                 for t in T[role][m]}
    assign = split.load_assignment()
    hits = 0
    for name in raw.RAW_FILES.values():
        for d in raw.read_raw(raw.RAW_DIR / name):
            if assign[str(d["scenario"]["post_id"])] != split.DEV:
                continue
            for e in d["events"]:
                if e["action"] == "message" and isinstance(e["data"], str):
                    hits += _norm(e["data"]) in templates
    assert hits == 0
