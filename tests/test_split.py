"""The committed post-level split must follow the fixed salted-hash rule."""
import json

import pytest

from negotiation.data import raw, split


def test_salt_is_fixed():
    assert split.SALT == "anr-craigslist-split-v1"


def test_committed_assignment_matches_rule():
    rec = json.loads(split.SPLIT_FILE.read_text())
    a = rec["assignment"]
    assert len(a) == 1402
    assert all(split.assign(pid) == part for pid, part in a.items())
    sizes = rec["sizes"]
    assert sum(sizes["posts"].values()) == 1402
    assert sum(sizes["dialogues"].values()) == 6682
    assert sizes["posts"][split.DEV] == sum(v == split.DEV for v in a.values())


def test_rule_is_balanced_and_deterministic():
    ids = [str(10**9 + i) for i in range(20000)]
    share = sum(split.assign(i) == split.DEV for i in ids) / len(ids)
    assert abs(share - 0.5) < 0.015
    assert split.assign("6089737083") == split.assign(6089737083)


@pytest.mark.skipif(not raw.raw_available(), reason="raw CraigslistBargain data absent")
def test_fresh_draw_reproduces_committed_file():
    assert split.main(["--check"]) == 0
