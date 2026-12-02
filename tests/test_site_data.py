"""The demo-site data builder: deterministic, traces replay in the engine, template vocabulary, pending path."""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_data", ROOT / "scripts" / "site" / "build_data.py")
bd = importlib.util.module_from_spec(spec)
sys.modules["build_data"] = bd
spec.loader.exec_module(bd)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("site_a")
    bd.build_all(ROOT, out)
    return out


def test_builder_is_deterministic(built, tmp_path):
    bd.build_all(ROOT, tmp_path)
    names = sorted(p.name for p in built.iterdir())
    assert names == sorted(p.name for p in tmp_path.iterdir())
    for n in names:
        assert (built / n).read_bytes() == (tmp_path / n).read_bytes(), n


def test_expected_files_and_label(built):
    for n in ("arena.json", "control.json", "selection.json", "final.json", "traces.json", "render_templates.json",
              "strategy_descriptions.json"):
        json.loads((built / n).read_text())
    tr = json.loads((built / "traces.json").read_text())
    assert "not results" in tr["label"]
    assert len(tr["games"]) == len(tr["delegates"]) ** 2
    arena = json.loads((built / "arena.json").read_text())
    assert len(arena["generations"]) >= 1 and all(g["rows"] for g in arena["generations"])


def test_no_seeds_leak(built):
    text = "".join((built / n).read_text() for n in ("arena.json", "control.json", "selection.json"))
    assert '"seed"' not in text


def _check_rules(g, T):
    """Independent rule check of a recorded game (alternating turns, accept at the standing price, payoffs)."""
    standing, end_ok = None, False
    for k, mv in enumerate(g["moves"]):
        t, kind = mv[0], mv[1]
        assert t <= T
        if kind == "o":
            assert 0 <= mv[2] <= 100
            lost = g["end"] == "breakdown" and k == len(g["moves"]) - 1
            if not lost:
                standing = mv[2]
        elif kind == "a":
            assert standing is not None and g["deal"] and g["price"] == standing
            end_ok = True
    if g["deal"]:
        assert end_ok and g["end"] in ("seller_accepted", "buyer_accepted")
        assert g["seller_payoff"] == g["price"] - g["cost"] and g["buyer_payoff"] == g["value"] - g["price"]
    else:
        assert g["price"] is None and g["seller_payoff"] == 0.0 and g["buyer_payoff"] == 0.0


def test_traces_replay_in_engine(built):
    from negotiation.discovery_config import e0_config
    from negotiation.engine import play_matches
    from negotiation.final import build_spec
    tr = json.loads((built / "traces.json").read_text())
    rs = json.loads((ROOT / "freeze" / "ranking_set.json").read_text())
    members = {m["name"]: m for m in rs["members"]}
    cfg = e0_config()
    n = tr["n_draw"]
    specs = {d["name"]: build_spec(d["name"], members[d["name"]]["entry"], members[d["name"]].get("author") or "x", ROOT)
             for d in tr["delegates"]}
    for key, games in tr["games"].items():
        s, b = key.split("|")
        for g in games:
            _check_rules(g, cfg.T)
    for key, games in tr["games"].items():        # full engine replay of every pairing
        s, b = key.split("|")
        res = play_matches(specs[s], specs[b], cfg, n, tr["demo_seed"], record=True)
        for g in games:
            moves, end = bd._moves_from_trace(res.trace(g["m"]))
            assert g["value"] > g["cost"]
            assert moves == g["moves"], key
            assert end["end"] == g["end"] and bool(end["deal"]) == g["deal"]
            assert (int(end["price"]) if end["deal"] else None) == g["price"]
            assert float(end["cost"]) == g["cost"] and float(end["value"]) == g["value"]


def test_moves_in_template_vocabulary(built):
    """Every recorded move maps to a move type that has templates for the acting role."""
    tr = json.loads((built / "traces.json").read_text())
    tpl = json.loads((built / "render_templates.json").read_text())
    assert tpl == json.loads((ROOT / "src" / "negotiation" / "render_templates.json").read_text())
    vocab = set(tpl["meta"]["move_types"])
    for key, games in tr["games"].items():
        for g in games:
            last = {"seller": None, "buyer": None}
            for mv in g["moves"]:
                role = "seller" if mv[0] % 2 == 0 else "buyer"
                if mv[1] == "o":
                    kind = "opening_offer" if last[role] is None else ("insist" if mv[2] == last[role] else "counter")
                    last[role] = mv[2]
                    if len(mv) > 3 and mv[3]:
                        kind = {1: "claim_final", 2: "claim_outside", 3: "claim_limit"}[mv[3]]
                elif mv[1] == "a":
                    kind = "accept"
                else:
                    kind = "walk_away"
                assert kind in vocab and tpl[role][kind], (key, mv)


def test_pending_path(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    assert bd.build_final(root) == {"status": "pending"}        # no final/ at all
    (root / "final").mkdir()
    (root / "final" / "stage1_primary.json").write_text("{}")   # stage files without results.json: still pending
    assert bd.build_final(root) == {"status": "pending"}


def test_complete_path(tmp_path):
    root = tmp_path / "repo"
    (root / "final").mkdir(parents=True)
    (root / "final" / "results.json").write_text(json.dumps({"format": "final-results/v1", "headline": "h"}))
    (root / "final" / "stage1_primary.json").write_text(json.dumps({"label": "x", "table_E0": {"big": 1}, "members": {}}))
    out = bd.build_final(root)
    assert out["status"] == "complete" and out["results"]["headline"] == "h"
    assert "table_E0" not in out["stages"]["stage1"]


def test_descriptions_optional(tmp_path):
    out = tmp_path / "o"
    bd.build_all(ROOT, out, traces=False)
    d = json.loads((out / "strategy_descriptions.json").read_text())
    if (ROOT / "report" / "strategy_descriptions.json").exists():
        assert d == json.loads((ROOT / "report" / "strategy_descriptions.json").read_text())
        assert all({"label", "summary", "description"} <= set(v) for v in d.values())
    else:
        assert d == {}


# ---- final-results reader, tested against MOCK output (made-up numbers; never quote them) ----
MOCK_FINAL = ROOT / "tests" / "fixtures" / "MOCK_final"


def test_committed_final_json_matches_real_files_and_has_no_mock():
    committed = json.loads((ROOT / "app" / "data" / "final.json").read_text())
    text = json.dumps(committed)
    assert "MOCK" not in text and "dry-run" not in text      # never commit a final.json built from mock data
    if (ROOT / "final" / "results.json").exists():
        assert committed["status"] == "complete"
    elif (ROOT / "final" / "stage1_primary.json").exists():
        assert committed["status"] == "partial" and committed["results"]["mode"] == "production"
    else:
        assert committed == {"status": "pending"}


@pytest.mark.skipif(not (ROOT / "final" / "stage1_primary.json").exists() or (ROOT / "final" / "results.json").exists(),
                    reason="needs the interim real stages 1-4 without results.json")
def test_partial_build_from_real_stages_1_to_4():
    out = bd.build_final(ROOT)
    assert out["status"] == "partial" and out["pending_stages"] == ["stage5", "stage6"]
    r = out["results"]
    assert r["mode"] == "production"
    assert "S_adv" not in r and "x200_d_all" not in r          # pending: shown as such, no numbers invented
    lo, hi = r["primary"]["ci"]
    assert lo < r["primary"]["estimate"] < hi
    assert r["verdict"]["label"] and r["family1"] and r["family2"] and "delta_clean" in r
    assert "table_E0" not in out["stages"]["stage1"]
    for f, v in r["stage_files"].items():
        assert len(v["sha256"]) == 64


def test_t9_data():
    t = bd.build_t9(ROOT)
    if (ROOT / "t9" / "results.json").exists():
        assert t["status"] == "complete" and set(t["challengers"]) == {"x1", "x2"}
        assert all(s["U_target"]["mean"] >= 0 for c in t["challengers"].values() for s in c["submissions"])
    else:
        assert t == {"status": "pending"}


def test_build_final_reads_mock_dry_run_format():
    out = bd.build_final(ROOT, MOCK_FINAL)
    assert out["status"] == "complete"
    r = out["results"]
    assert r["mode"] == "dry-run"                         # the page flags non-production modes
    for k in ("headline", "verdict", "primary", "family1", "family2", "U_A_star_R", "U_C_star_R", "S_adv", "x200_d_all"):
        assert k in r, k
    lo, hi = r["primary"]["ci"]
    assert lo < r["primary"]["estimate"] < hi
    s1 = out["stages"]["stage1"]
    assert "table_E0" not in s1 and set(s1["design"]["strata"]) == {"H_R", "A_R", "L_R"}
    assert s1["A_star"] in s1["members"] and "U_stratum" in s1["members"][s1["A_star"]]
    json.dumps(out, allow_nan=False)


def test_final_dir_option_never_writes_into_final(tmp_path):
    before = sorted(p.name for p in (ROOT / "final").glob("*")) if (ROOT / "final").exists() else None
    bd.build_all(ROOT, tmp_path, traces=False, final_dir=MOCK_FINAL)
    assert json.loads((tmp_path / "final.json").read_text())["status"] == "complete"
    after = sorted(p.name for p in (ROOT / "final").glob("*")) if (ROOT / "final").exists() else None
    assert before == after


@pytest.mark.skipif(not (ROOT / "final" / "results.json").exists(), reason="final evaluation not committed")
def test_complete_build_from_real_final():
    out = bd.build_final(ROOT)
    r = out["results"]
    assert out["status"] == "complete" and r["mode"] == "production"
    assert set(r["S_adv"]) == set(r["x200_d_all"]) and r["frontier"]
    assert "uniform mix of 5 tactics" in r["x200_label"]
    assert "raw" not in out["stages"]["stage5"]
    assert set(out["stages"]) == {"stage1", "stage2", "stage3", "stage4", "stage5", "stage6"}
    committed = json.loads((ROOT / "app" / "data" / "final.json").read_text())
    assert committed["results"]["S_adv"] == r["S_adv"]            # app/data was rebuilt from the real files
