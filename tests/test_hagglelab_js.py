"""Runs the HaggleLab logic self-test (scripts/site/hagglelab_selftest.mjs) under Node, when Node is installed:
E2 rules, every bot against every bot in both roles (valid and individually rational), hand-checked moves, the
recommender's 10% rule on the chosen role's own numbers (by_role; the pooled both-roles mode reproduces the study's
10%-rule finding), the one-role plan table (S.planRows: never past the user's walk-away price) and the practice
simulator. Also checks the by-role recommendation and the plan rows on the real data directly, and that the pages'
own user-visible text uses American spelling. Also the cross-language equivalence test: every JS port in
app/js/hagglelab/bots.js takes the same action as its canonical Python strategy at every decision of 2,000 random
E2 games per role (scripts/site/hagglelab_equivalence.py + .mjs)."""
import importlib.util
import json
import re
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


_BY_ROLE_JS = r"""
const path = require("path"), root = process.argv[1];
const R = require(path.join(root, "app/js/hagglelab/recommend.js")), S = require(path.join(root, "app/js/hagglelab/simulate.js"));
const M = require(path.join(root, "app/js/hagglelab/model.js"));
const data = require(path.join(root, "app/data/hagglelab.json"));
const out = [];
for (const group of ["all", "people", "pro", "ai"]) for (const role of ["seller", "buyer"]) for (const mode of ["rule", "simple", "max"]) {
  const r = R.recommend(data.strategies, { group, role, w: 0.5, mode });
  const play = r.hand || r.pick, br = play.strategy.scores[group].by_role;
  const rows = S.planRows(play.strategy, role, 37.5);
  out.push({ group, role, mode, id: play.strategy.id, U: play.U, roleU: br ? br[role].U : null, byRole: r.byRole,
    tableRole: rows.role, offers: rows.rows.map((x) => x.offer), accepts: rows.rows.map((x) => x.accept === undefined ? "var" : x.accept),
    limit: M.reservation(role, 37.5) });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_recommendation_uses_the_chosen_roles_numbers():
    r = subprocess.run(["node", "-e", _BY_ROLE_JS, str(ROOT)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    rows = json.loads(r.stdout)
    assert len(rows) == 24
    for x in rows:
        assert x["byRole"] and x["roleU"] is not None and abs(x["U"] - x["roleU"]) < 1e-9, x
        assert x["tableRole"] == x["role"], x                      # the table is for the chosen role only
        for p in x["offers"] + [a for a in x["accepts"] if isinstance(a, (int, float))]:
            assert (p >= x["limit"]) if x["role"] == "seller" else (p <= x["limit"]), x


_TIE_JS = r"""
const path = require("path"), root = process.argv[1];
const S = require(path.join(root, "app/js/hagglelab/simulate.js"));
const data = require(path.join(root, "app/data/hagglelab.json"));
const out = [];
for (const id of ["posted_price", "last_offer"]) {
  const s = data.strategies.find((x) => x.id === id);
  for (let k = 1; k < 1000; k++) {
    const v = k / 10;
    for (const role of ["seller", "buyer"]) out.push({ id, role, v, p: S.planRows(s, role, v).rows[0].offer });
  }
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_posted_price_sheet_tie_rule_matches_the_site():
    """The cheat sheets' P (seller: halfway between cost and 100; buyer: half the value) with their stated tie rule
    (exactly halfway between two whole numbers: the seller takes the lower one, the buyer the higher one) is the
    price the site's bots and plan tables use, at every value a user can type to one decimal (including the odd whole
    values, where the tie occurs)."""
    import math
    r = subprocess.run(["node", "-e", _TIE_JS, str(ROOT)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    rows = json.loads(r.stdout)
    assert len(rows) == 2 * 2 * 999
    for x in rows:
        if x["id"] == "last_offer" and x["role"] == "buyer":
            continue                                   # Last Word's buyer bids the bottom of the range in round 1
        v = x["v"]
        want = math.ceil((100 + v) / 2 - 0.5) if x["role"] == "seller" else math.floor(v / 2 + 0.5)
        assert x["p"] == want, x


def test_site_text_is_american_and_plain():
    """The pages' own text and the UI scripts (not the data file) use American spelling and no internal jargon."""
    files = [ROOT / "app" / f for f in ("index.html", "plan.html", "guide.html")] + [ROOT / "app/js/hagglelab/ui.js"]
    bad = [r"\bpractis", r"\bcolour", r"\blabelled\b", r"\bbehaviour", r"\bfavour", r"held-out", r"\bthe owner", r"automated search",
           r"\bislands?\b", r"rounds of discovery"]
    for f in files:
        text = f.read_text()
        if f.suffix == ".js":                                       # user-visible strings only, not comments
            text = " ".join(re.findall(r'"((?:[^"\\]|\\.)*)"', text))
        for b in bad:
            assert not re.search(b, text, re.I), (f.name, b)
    rec = (ROOT / "app/js/hagglelab/recommend.js").read_text()
    assert "the owner" not in rec and "10% rule" in rec and "by_role" in rec
