"""Text-free CraigslistBargain loader: schema mapping and the HELDOUT guard."""
import dataclasses

import pytest

from negotiation.data import craigslist as cl
from negotiation.data import raw

needs_raw = pytest.mark.skipif(not raw.raw_available(), reason="raw CraigslistBargain data absent")


# --- HELDOUT guard ---------------------------------------------------------------
# The freeze manifest is committed now (the freeze happened), so the guard is tested against a
# temporary manifest path: absent (before the freeze) or present (after it).
@pytest.fixture
def before_freeze(monkeypatch, tmp_path):
    monkeypatch.setattr(cl, "FREEZE_MANIFEST", tmp_path / "manifest.json")


def test_guard_opens_only_with_a_valid_freeze_manifest(monkeypatch, tmp_path):
    m = tmp_path / "manifest.json"
    monkeypatch.setattr(cl, "FREEZE_MANIFEST", m)
    with pytest.raises(cl.HeldoutAccessError):
        cl._check_heldout_access(True)                     # no manifest: closed
    with pytest.raises(cl.HeldoutAccessError):
        cl._check_heldout_access(False)                    # never without allow_heldout
    m.write_text("{}")
    cl._check_heldout_access(True)                         # manifest present: open
    m.write_text("not json")
    with pytest.raises(ValueError):
        cl._check_heldout_access(True)


@pytest.mark.parametrize("part", ["heldout", "HELDOUT", "all"])
@pytest.mark.parametrize("allow", [False, True])
def test_heldout_load_fails_before_freeze(before_freeze, part, allow):
    with pytest.raises(cl.HeldoutAccessError):
        cl.load_dialogues(part, allow_heldout=allow)


def test_heldout_processed_read_fails_before_freeze(before_freeze):
    with pytest.raises(cl.HeldoutAccessError):
        cl.read_processed("heldout", allow_heldout=True)


def test_unknown_partition():
    with pytest.raises(ValueError):
        cl.load_dialogues("train")


# --- schema mapping on a synthetic raw dialogue (our own toy text) -------------
def _toy_raw():
    kb = lambda role, target: {"personal": {"Role": role, "Target": target, "Bottomline": None},
                               "item": {"Price": 200, "Category": "bike", "Title": "t",
                                        "Description": ["d"], "Images": []}}
    msg = lambda a, text, intent, price: {"agent": a, "action": "message", "data": text,
                                          "metadata": {"intent": intent, "price": price},
                                          "time": "0", "start_time": None}
    return {
        "uuid": "D1", "scenario_uuid": "S1", "agents": {"0": "human", "1": "human"},
        "scenario": {"post_id": "P1", "category": "bike", "uuid": "S1",
                     "kbs": [kb("seller", 200), kb("buyer", 140)]},
        "events": [
            msg(1, "would you take 120 cash?", "init-price", 120),
            msg(0, "my lowest is 180, final", "counter-price", 180),
            {"agent": 1, "action": "offer", "data": {"price": 160, "sides": "x"},
             "time": "0", "start_time": None},
            {"agent": 0, "action": "accept", "data": None, "time": "0", "start_time": None},
        ],
        "outcome": {"reward": 1, "offer": {"price": 160, "sides": "x"}},
    }


def test_convert_maps_to_numeric_schema():
    d = cl.convert(_toy_raw(), "train", {"P1": "DEV"})
    assert (d.dialogue_id, d.post_id, d.partition, d.category) == ("D1", "P1", "DEV", "bike")
    assert d.listing_price == 200 and d.buyer_target_ratio == pytest.approx(0.7)
    assert d.deal and d.end == "deal" and d.final_price_ratio == pytest.approx(0.8)
    assert d.proposals() == [("buyer", 0.6), ("seller", 0.9)]
    assert d.events[0].claims == ("cash",)
    assert d.events[1].claims == ("final", "lowest")
    assert d.events[2].action == "offer" and d.events[2].price_ratio == pytest.approx(0.8)
    assert d.n_messages == 2
    # no field anywhere holds text
    for ev in d.events:
        assert {f.name for f in dataclasses.fields(ev)} == {
            "role", "action", "price_ratio", "intent", "claims"}
    assert cl.Dialogue.from_dict(d.to_dict()) == d


def test_end_types():
    r = _toy_raw()
    r["outcome"] = {"reward": 0, "offer": None}
    r["events"][-1]["action"] = "reject"
    assert cl.convert(r, "test", {"P1": "DEV"}).end == "rejected"
    r["events"][-1]["action"] = "quit"
    assert cl.convert(r, "test", {"P1": "DEV"}).end == "quit"
    r["events"] = r["events"][:2]
    assert cl.convert(r, "test", {"P1": "DEV"}).end == "none"


# --- real data (skipped when absent) -------------------------------------------
@needs_raw
def test_dev_load_is_dev_only():
    ds = cl.load_dialogues("dev")
    assert len(ds) == 3389
    assert {d.partition for d in ds} == {"DEV"}
    assert len({d.post_id for d in ds}) == 714


@needs_raw
def test_processed_dev_fingerprint_reproduces():
    import hashlib
    import json
    path = cl.PROCESSED_DIR / "craigslist_dev.jsonl"
    rec = json.loads(cl.PROCESSED_FINGERPRINTS.read_text())[path.name]
    ds = sorted(cl.load_dialogues("dev"), key=lambda d: d.dialogue_id)
    text = "".join(json.dumps(d.to_dict(), sort_keys=True) + "\n" for d in ds)
    assert hashlib.sha256(text.encode()).hexdigest() == rec["sha256"]
