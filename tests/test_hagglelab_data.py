"""HaggleLab's data file (app/data/hagglelab.json) follows its contract (docs/hagglelab_data.md), is exactly what
scripts/site/build_hagglelab.py writes, and, while it is a placeholder, says so everywhere."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "site"))
from hagglelab_schema import js_families, validate  # noqa: E402

spec = importlib.util.spec_from_file_location("build_hagglelab", ROOT / "scripts" / "site" / "build_hagglelab.py")
bh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bh)
DATA = json.loads((ROOT / "app" / "data" / "hagglelab.json").read_text())


def test_valid():
    assert validate(DATA) == []


def test_committed_file_matches_builder(tmp_path):
    if DATA["status"] != "placeholder":
        return
    out = tmp_path / "h.json"
    assert bh.main(["--placeholder", "--out", str(out)]) == 0
    assert json.loads(out.read_text()) == DATA


def test_placeholder_is_marked():
    if DATA["status"] == "placeholder":
        assert "PLACEHOLDER" in DATA["note"] and all(s["placeholder"] for s in DATA["strategies"])
        assert all(it["value"] is None for it in DATA["headline"]["items"])


def test_all_common_tactics_are_ported_and_named():
    fams = js_families()
    common = {"holdout", "anchor_split", "split", "steady", "boulware", "conceder", "tft", "nibbler", "hardliner",
              "fair", "rusher", "pushover"}
    assert common <= fams and {"commit", "mimic_holdout", "plan"} <= fams
    codes = {s["code_name"] for s in DATA["strategies"]}
    assert common <= codes                                  # every tactic is in the strategy guide


def test_validator_catches_errors():
    bad = json.loads(json.dumps(DATA))
    bad["strategies"][0]["tier"] = 4
    bad["strategies"][1]["plan_template"]["seller"]["targets"] = [0.5]
    bad["bots"][0]["js_impl"] = {"family": "nope"}
    errs = validate(bad)
    assert len(errs) >= 3
