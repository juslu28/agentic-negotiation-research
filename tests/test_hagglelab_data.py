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
    codes = {s["code_name"] for s in DATA["strategies"]} | {g["code_name"] for g in DATA.get("opponent_glossary", [])}
    assert common <= codes                                  # every tactic is in the strategy guide or the glossary


def test_validator_catches_errors():
    bad = json.loads(json.dumps(DATA))
    bad["strategies"][0]["tier"] = 4
    bad["strategies"][1]["plan_template"]["seller"]["targets"] = [0.5]
    bad["bots"][0]["js_impl"] = {"family": "nope"}
    errs = validate(bad)
    assert len(errs) >= 3


MOCK = ROOT / "tmp" / "final2_dry" / "out"


def test_real_build_refuses_without_results(tmp_path):
    out = tmp_path / "h.json"
    assert bh.main(["--final-dir", str(tmp_path), "--out", str(out)]) == 2
    assert not out.exists()


def test_mock_build_follows_the_contract(tmp_path):
    import pytest
    if not (MOCK / "results.json").exists():
        pytest.skip("no dry-run mock outputs")
    out = tmp_path / "h.json"
    assert bh.main(["--mock", str(MOCK), "--out", str(out)]) == 0
    d = json.loads(out.read_text())
    assert validate(d) == [] and d["status"] == "placeholder" and "MOCK" in d["note"]
    s1 = json.loads((MOCK / "stage1_primary.json").read_text())
    started = json.loads((MOCK / "started.json").read_text())
    opps = bh.opponents_of(json.loads((ROOT / started["inputs"]["manifest_r2"]["path"]).read_text()))
    for s in d["strategies"]:
        m = s1["members"][s["member"]]
        assert abs(s["scores"]["all"]["U"] - m["U_R2"]) < 0.01
        # the by-role strata average back to the evaluation's own stratum values
        st, _ = bh._strata_values(s1["table"], s["member"], "u", opps)
        for k, v in m["U_stratum"].items():
            assert abs(st[k] - v) < 1e-9
        for w in s["weaknesses"]:
            assert "person" not in w["opponent_name"] or "not a person" in w["opponent_name"]
            # "what the best ranked strategy kept against it" comes from stage 1's table
            row = dict(zip(s1["table"]["members"], s1["table"]["u"][s1["table"]["opponents"].index(w["opponent_id"])]))
            best = max((m for m in row if m != "never_trade"), key=lambda m: row[m])
            assert w["best_member"] == best and abs(w["best_share"] - row[best]) < 1e-3
            assert abs(w["share"] - row[s["member"]]) < 1e-3
            assert best == s["member"] or w["best_name"] in w["counter"]


def test_guide_lists_every_ranking_set_member():
    rs = json.loads((ROOT / "iter2" / "freeze" / "ranking_set.json").read_text())
    names = json.loads((ROOT / "app" / "data" / "strategy_names_v2.json").read_text())["strategies"]
    by = {n["code_name"]: n for n in names}
    assert {m["name"] for m in rs["members"]} == set(by)
    for m in rs["members"]:
        n = by[m["name"]]
        assert n["tier"] == m["tier"] and n["class"] == m["class"]
        if n["tier"] <= 2:
            assert n["cheat_sheet"] and n["cheat_sheet"]["seller"] and n["cheat_sheet"]["buyer"]
        assert n.get("js_impl") or n.get("not_in_simulator")
    assert (ROOT / "report" / "strategies_v2.md").read_text() == bh.guide_md()


def test_findings_come_from_the_result_files():
    """The home page's and study.html's numbers (research.findings) equal the result files, rounded."""
    F = DATA["research"].get("findings")
    if DATA["status"] != "final":
        return
    res = json.loads((ROOT / "iter2" / "final2" / "results.json").read_text())
    P = F["primary"]
    assert P["U_A"] == round(res["U_A_star"], 1) and P["U_C"] == round(res["U_C_star"], 1)
    assert P["delta"] == round(res["primary"]["estimate"], 1)
    assert P["ci"] == [round(x, 1) for x in res["primary"]["ci"]]
    fr = json.loads((ROOT / "iter2" / "analysis" / "final_report.json").read_text())
    td = fr["ten_percent_descriptive"]
    Q = F["rule10"]
    assert Q["best"]["code"] == td["overall_best_by_U"] and Q["pick"]["code"] == td["plain_answer"]["tier2_by_S2"]
    r = [x for x in td["ratios"] if x["denominator"] == Q["pick"]["code"]][0]
    assert Q["ratio"] == round(100 * r["ratio"], 1) and Q["ci"] == [round(100 * x, 1) for x in r["ci"]]
    assert "EXPLORATORY" in Q["label"]
    lr = json.loads((ROOT / "iter2" / "analysis" / "league_report.json").read_text())
    lc = lr["learning_curves"]
    assert F["league"]["robust_median"] == [round(lc[g]["overall"]["S2_robust"]["median"], 1) for g in sorted(lc, key=int)]
    by_id = {s["id"]: s for s in DATA["strategies"]}
    for k in ("best", "pick", "pocket"):                # the strategies named by the findings are on the site
        s = by_id[Q[k]["id"]]
        assert s["code_name"] == Q[k]["code"] and round(s["U_R2"], 1) == Q[k]["U"]
    assert by_id[Q["pick"]["id"]]["coach"] and by_id[Q["pocket"]["id"]]["tier"] == 1
    assert by_id[Q["best"]["id"]]["exploitability"]["S_adv_whitebox"] is not None


def test_static_pages_hold_no_result_numbers():
    """index.html and study.html carry no result numbers of their own: every number shown is rendered from
    hagglelab.json by ui.js. Allowed in the static text: the rule's 10%, the even split's 50%, the game's 5 rounds, step badges 1-3
    and 0 to 100 scale, and the example situations' money amounts."""
    import re
    for page in ("index.html", "study.html"):
        html = (ROOT / "app" / page).read_text()
        text = re.sub(r"<(script|svg)[\s\S]*?</\1>", " ", html)
        text = re.sub(r"<[^>]+>", " ", text)
        assert not re.findall(r"\d+\.\d", text), (page, re.findall(r".{20}\d+\.\d.{10}", text))
        pcts = set(re.findall(r"(\d+)\s*%", text))
        assert pcts <= {"10", "50"}, (page, pcts)
        bare = {int(x) for x in re.findall(r"(?<![\d$,.])(\d+)(?![\d,%])", text)}
        assert bare <= {0, 1, 2, 3, 5, 100}, (page, sorted(bare))           # 1-3: the step badges
