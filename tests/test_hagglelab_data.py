"""HaggleLab's data file (app/data/hagglelab.json) follows its contract (docs/hagglelab_data.md), is exactly what
scripts/site/build_hagglelab.py writes, and, while it is a placeholder, says so everywhere."""
import importlib.util
import json
import re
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
            # the best plan against it is chosen among the strategies shown on the site
            shown = {x["member"] for x in d["strategies"]}
            best = max((m for m in row if m != "never_trade" and m in shown), key=lambda m: row[m])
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
    # Family 1, the pre-specified 10% rule and the held-out island leaders (stage files)
    assert [(f["code"], f["delta"], f["ci"]) for f in F["family1"]] == [
        (x["name"], round(x["estimate"], 1), [round(c, 1) for c in x["ci"]]) for x in res["family1"]]
    tp = res["ten_percent_rule"]
    assert F["prespec_rule10"]["ratio"] == round(100 * tp["ratio"], 1) and F["prespec_rule10"]["T_code"] == tp["T_star"]
    s4 = json.loads((ROOT / "iter2" / "final2" / "stage4_learning.json").read_text())["islands"]
    assert F["league"]["heldout_leaders"] == {k: [round(g["U_R2"], 1) for g in sorted(v, key=lambda g: g["generation"])]
                                              for k, v in s4.items()}
    # the code-reading attacker (stage 3) and the population view (final_report.json + stage 6)
    s3 = json.loads((ROOT / "iter2" / "final2" / "stage3_exploitability.json").read_text())["per_target"]
    rs = {m["name"]: m["class"] for m in json.loads((ROOT / "iter2" / "freeze" / "ranking_set.json").read_text())["members"]}
    wb = {k: v["S_adv_whitebox"] for k, v in s3.items() if v.get("S_adv_whitebox") is not None}
    W = F["whitebox"]
    assert W["A"] == round(wb[res["A_star"]], 1) and W["C"] == round(wb[res["C_star"]], 1)
    assert W["ai_min"] == round(min(v for k, v in wb.items() if rs[k] == "ai"), 1)
    assert W["control_max"] == round(max(v for k, v in wb.items() if rs[k] == "control"), 1)
    pop = fr["population"]
    s6 = json.loads((ROOT / "iter2" / "final2" / "stage6_sensitivity.json").read_text())["method_level"]
    PO = F["population"]
    assert PO["med_U"] == [round(pop["median_U"]["agents"], 1), round(pop["median_U"]["controls"], 1)]
    assert PO["ctrl_Sadv"] == [round(x, 1) for x in pop["other_four_controls_S_adv_range"]]
    assert PO["method_mean"] == round(s6["centre"], 1) and PO["method_ci"] == [round(x, 1) for x in s6["ci"]]
    # the after-the-fact sense check (EXPLORATORY)
    sc = json.loads((ROOT / "iter2" / "analysis" / "sense_check.json").read_text())
    FS = F["fair_shot"]
    assert "EXPLORATORY" in FS["label"]
    assert FS["control_evals"] == sc["A1_budget"]["totals"]["control_evals_total"]
    assert FS["agent_candidates"] == sum(g["distinct_candidates"] for a in sc["A2_agent_search"]["per_agent"].values()
                                         for g in a["generations"])
    assert FS["games_ratio"] == round(sc["A1_budget"]["totals"]["control_over_agents"], 1)
    assert FS["control_seeds"] == len(sc["A5_ai_vs_control_winners"]["control_winners"])
    assert FS["gen_minutes"] == bh.GEN_OPEN_MINUTES and len(FS["gen_minutes"]) == F["league"]["generations"]
    sm = (ROOT / "iter2" / "analysis" / "sense_check.md").read_text()
    assert "about 12 minutes" in sm and "about 7 minutes" in sm and "about 15 minutes" in sm and "2 minutes after" in sm
    assert FS["A_sadv_final"] == round(res["S_adv"][res["A_star"]], 1)


def test_static_pages_hold_no_result_numbers():
    """index.html and study.html carry no result numbers of their own: every number shown is rendered from
    hagglelab.json by ui.js. Allowed in the static text: the rule's 10%, the even split's 50%, the no-deal convention's 0%, the
    game's 5 rounds, step badges 1-3 and 0 to 100 scale, and the example situations' money amounts."""
    import re
    for page in ("index.html", "study.html"):
        html = (ROOT / "app" / page).read_text()
        text = re.sub(r"<(script|svg)[\s\S]*?</\1>", " ", html)
        text = re.sub(r"<[^>]+>", " ", text)
        assert not re.findall(r"\d+\.\d", text), (page, re.findall(r".{20}\d+\.\d.{10}", text))
        pcts = set(re.findall(r"(\d+)\s*%", text))
        assert pcts <= {"0", "10", "50"}, (page, pcts)
        bare = {int(x) for x in re.findall(r"(?<![\d$,.])(\d+)(?![\d,%])", text)}
        assert bare <= {0, 1, 2, 3, 5, 26, 100}, (page, sorted(bare))       # 1-3: the step badges; 26: the finalists


BRITISH = re.compile(r"\b(practis\w*|behaviour\w*|colour\w*|favour\w*|analys(e|ed|ing)\b|centre\w*|judgement\w*|learnt|"
                     r"whilst|programme\w*|signall\w*|labell\w*|organis\w*|recognis\w*|optimis\w*|minimis\w*|maximis\w*)",
                     re.I)
JARGON = re.compile(r"\b(held-out|exploit\w*|strat(um|a)|generation|island|white-box|S_adv|automated search|"
                    r"Search Champion|Search Winner)\b", re.I)


CODE_KEYS = {"id", "code", "code_name", "opponent_id", "attacker", "member", "best_member", "js_impl", "stratum",
             "pools", "unit", "plan_template"}


def _texts(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in CODE_KEYS:
                yield from _texts(v)
    elif isinstance(x, list):
        for v in x:
            yield from _texts(v)


USER_FIELDS = ("name", "description", "why", "seller", "buyer", "cheat_sheet", "idea", "motivation", "steps_note",
               "not_in_simulator", "roles", "after_test")


def test_site_strategies_explain_themselves_per_role():
    """Every site strategy has its idea and, for each role, 2 to 4 paragraphs of reasoning (data contract, brief E)."""
    names = json.loads((ROOT / "app" / "data" / "strategy_names_v2.json").read_text())["strategies"]
    by = {s["id"]: s for s in DATA["strategies"]}
    for n in names:
        if not n.get("site"):
            continue
        for d in (n, by[n["id"]]):
            idea = d.get("idea")                     # one idea, or one per role when the roles differ
            if isinstance(idea, dict):
                assert set(idea) == {"seller", "buyer"} and all(isinstance(x, str) and x.strip() for x in idea.values()), n["id"]
            else:
                assert isinstance(idea, str) and idea.strip(), n["id"]
            for role in ("seller", "buyer"):
                m = d["motivation"][role]
                assert isinstance(m, list) and 2 <= len(m) <= 4 and all(isinstance(x, str) and x.strip() for x in m), (n["id"], role)
                assert role in d["steps_note"] and (d["steps_note"][role] is None or d["steps_note"][role].strip())
        o = by[n["id"]]["origin"]
        assert isinstance(o, dict) and o.get("label"), n["id"]
    # the uneven thresholds that look like a typo are explained on both sides
    gate = next(n for n in names if n["id"] == "island_one")
    assert "not a typo" in gate["steps_note"]["seller"] and "not a typo" in gate["steps_note"]["buyer"]


def test_role_keyed_provenance_is_well_formed():
    """provenance_v2.json: detail, statement and a closest idea's differs are a string or {seller, buyer}; an entry
    marked with a role is shown for that role only, and every role keeps at least the label."""
    prov = json.loads((ROOT / "app" / "data" / "provenance_v2.json").read_text())
    entries = prov["strategies"] if isinstance(prov, dict) and "strategies" in prov else prov
    items = entries.items() if isinstance(entries, dict) else ((e.get("id"), e) for e in entries)
    seen = 0
    for sid, o in items:
        if not isinstance(o, dict):
            continue
        for k in ("detail", "statement"):
            v = o.get(k)
            assert v is None or (isinstance(v, str) and v.strip()) or (isinstance(v, dict) and set(v) == {"seller", "buyer"}), (sid, k)
        for c in o.get("closest_published", []):
            assert c.get("role") in (None, "seller", "buyer"), (sid, c.get("name"))
            dv = c.get("differs")
            assert dv is None or isinstance(dv, str) or (isinstance(dv, dict) and set(dv) == {"seller", "buyer"}), (sid, c.get("name"))
        seen += 1
    assert seen >= 10


def test_decoy_gate_seller_note_uses_the_tables_round_numbers():
    """The seller's plan table puts each yes-limit in the round where the buyer made the bid (simulate.js planRows);
    the steps note names the same rounds: 75% for round 1, 45% for round 2, 55% for round 3, 90% for round 4."""
    gate = next(s for s in DATA["strategies"] if s["id"] == "island_one")
    note = gate["steps_note"]["seller"]
    for pct, rnd in ((75, 1), (45, 2), (55, 3), (90, 4)):
        assert re.search(rf"{pct}%( of your room)? for their round-{rnd} bid", note) or (
            pct == 90 and re.search(r"round-4 bid[^.]*90%", note)), (pct, rnd, note)
    sa = gate["js_impl"]["params"]["sa"] if "params" in gate.get("js_impl", {}) else None
    if sa:                                                     # the note's numbers are the strategy's own
        assert [round(100 * x) for x in sa[1:]] == [75, 45, 55, 90], sa


def test_renamed_plain_names():
    names = {n["code_name"]: n["name"] for n in json.loads((ROOT / "app" / "data" / "strategy_names_v2.json").read_text())["strategies"]}
    assert names["c2_control_seed_5_s2_g02_1"] == "Computer-Tuned Champion"
    for k, code in ((1, "c2_control_seed_1_s2_g02_1"), (2, "c2_control_seed_2_s1_g02_1"), (3, "c2_control_seed_3_s4_g02_1"),
                    (4, "c2_control_seed_4_s1_g02_1")):
        assert names[code] == f"Computer-Tuned Run {k}"


def test_user_facing_text_is_plain_american_english():
    names = json.loads((ROOT / "app" / "data" / "strategy_names_v2.json").read_text())["strategies"]
    texts = [t for n in names for f in USER_FIELDS for t in _texts(n.get(f))]
    texts += [t for s in DATA["strategies"] for f in USER_FIELDS + ("weaknesses", "counters") for t in _texts(s.get(f))]
    texts += list(_texts(DATA["bots"])) + list(_texts(DATA["groups"])) + list(_texts(DATA["tiers"]))
    texts += list(_texts(DATA["headline"])) + [DATA["note"]]
    texts += [(ROOT / "report" / "strategies_v2.md").read_text()]
    for t in texts:
        assert not BRITISH.search(t), BRITISH.search(t).group(0) + ": " + t[:120]
    for t in texts[:-1]:                                        # the guide keeps the research's code names
        assert not JARGON.search(t), JARGON.search(t).group(0) + ": " + t[:160]
