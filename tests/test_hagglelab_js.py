"""Runs the HaggleLab logic self-test (scripts/site/hagglelab_selftest.mjs) under Node, when Node is installed:
E2 rules, every bot against every bot in both roles (valid and individually rational), hand-checked moves, the
recommender's 10% rule and the practice simulator. Also the cross-language equivalence test: every JS port in
app/js/hagglelab/bots.js takes the same action as its canonical Python strategy at every decision of 2,000 random
E2 games per role (scripts/site/hagglelab_equivalence.py + .mjs)."""
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "scripts" / "site"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _mod(name):
    spec = importlib.util.spec_from_file_location(name, SITE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@needs_node
def test_hagglelab_logic():
    r = subprocess.run(["node", str(SITE / "hagglelab_selftest.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("ok")


@needs_node
def test_hagglelab_logic_on_mock_real_build(tmp_path):
    """The self-test also passes on a real-format file (built from the dry-run mock outputs, never committed)."""
    mock = ROOT / "tmp" / "final2_dry" / "out"
    if not (mock / "results.json").exists():
        pytest.skip("no dry-run mock outputs")
    out = tmp_path / "h.json"
    assert _mod("build_hagglelab").main(["--mock", str(mock), "--out", str(out)]) == 0
    r = subprocess.run(["node", str(SITE / "hagglelab_selftest.mjs"), str(out)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


@needs_node
def test_js_ports_match_python(tmp_path):
    eq = _mod("hagglelab_equivalence")
    data = eq.build(n=2000)
    ids = {p["id"] for p in data["ports"]}
    names = json.loads((ROOT / "app" / "data" / "strategy_names_v2.json").read_text())["strategies"]
    for n in names:                                   # every member with a JS port is checked
        if n.get("js_impl"):
            assert "member:" + n["code_name"] in ids
    for need in ("g02/a5/main1", "derived/a_star_distilled", "g02/a2/main1", "pocket_pocket_seed_3", "holdout(20)",
                 "tft_dev2", "D_E2", "g02/a4/main2", "g02/a6/main1"):
        assert "member:" + need in ids, need
    assert all(len(p["games"]) >= 2000 for p in data["ports"])
    f = tmp_path / "eq.json"
    f.write_text(json.dumps(data, separators=(",", ":")))
    r = subprocess.run(["node", str(SITE / "hagglelab_equivalence.mjs"), str(f)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr
    assert r.stdout.startswith("ok")
