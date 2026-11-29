"""Tests for the tuned baselines and the selection rules (tiny pool, tiny n, tiny budgets)."""
import json
from pathlib import Path

import numpy as np
import pytest

from negotiation import arena, control, pools, selection, tuning
from negotiation import discovery_config as dc
from negotiation.baselines import boulware_spec, hardliner_spec, time_dependent_spec
from negotiation.harness import read_ledger
from negotiation.parametric import PARAM_NAMES, THEORY_PARAMS, ParametricParams, encode, parametric_spec
from negotiation.pools import human_pool
from discovery_seeds import TEST_SEEDS

FIX = Path(__file__).parent / "fixtures" / "strategies" / "good_linear.py"
NOW = "2026-11-29T12:00:00+00:00"


@pytest.fixture()
def tiny(monkeypatch):
    specs = [boulware_spec(), hardliner_spec(), human_pool()[0]]
    strata = {specs[0].name: dc.STRATUM_L, specs[1].name: dc.STRATUM_L, specs[2].name: dc.STRATUM_H}
    monkeypatch.setattr(dc, "CONTROL_EVAL_N", 10)
    battery = pools.probe_battery()[:3]
    monkeypatch.setattr(control, "behavior_hash", lambda spec: pools.behavior_hash(spec, battery=battery, n=4))
    return specs, strata


def test_static_family_is_the_time_dependent_subspace():
    u = encode(ParametricParams(psi=0.2, shade=7, final_margin=0.0))[[PARAM_NAMES.index(c)
                                                                      for c in dc.TUNE_STATIC_COORDS]]
    cand = tuning.to_candidate("static", u)
    td = time_dependent_spec(psi=0.2, shading=7)
    assert pools.behavior_hash(parametric_spec(cand), n=16) == pools.behavior_hash(td, n=16)
    e = tuning.to_entry("adaptive", [0.5, 0.5, 0.0, 0.0])
    assert e["params"] == {"initial": 0.5, "reciprocity": 1.0, "shading": 0.0, "floor": 0.0}


def test_tuning_budget_resume_and_output(tmp_path, tiny):
    pool = tiny
    cost = 10 * 3 * 2
    for fam in ("static", "adaptive"):
        r = tuning.tune(fam, root=tmp_path / "t", pool=pool, budget_games=cost * 40, n=10, processes=1, seeds=TEST_SEEDS)
        assert r["games_used"] <= cost * 40 and r["evaluations"] <= 40
        assert tuning.tuned_entry(fam, tmp_path / "t")["name"] == f"tuned_{fam}"
        assert r == tuning.tune(fam, root=tmp_path / "t", pool=pool, budget_games=cost * 40, n=10, seeds=TEST_SEEDS)
    # resume after losing the last phase and the result: no extra games, same answer
    fdir = tmp_path / "t" / "static"
    before = json.loads((fdir / "best.json").read_text())
    used = sum(e["games_charged"] for e in read_ledger(fdir / "ledger.jsonl")[0])
    (fdir / "best.json").unlink()
    (fdir / f"state_phase_{dc.TUNE_SEED_PHASES - 1:02d}.json").unlink()
    again = tuning.tune("static", root=tmp_path / "t", pool=pool, budget_games=cost * 40, n=10, processes=1, seeds=TEST_SEEDS)
    assert again["u"] == before["u"] and again["S_final_seed"] == before["S_final_seed"]
    assert sum(e["games_charged"] for e in read_ledger(fdir / "ledger.jsonl")[0]) == used


def test_select_by_rule_ties_and_oracle(monkeypatch):
    rng = np.random.default_rng(0)
    base = rng.normal(5, 3, 400)
    alt = 0.5 * np.where(np.arange(400) % 2, 1.0, -1.0)      # mean 0, paired SE 0.025 > gap/2
    ser = np.array([base + 0.30, base + 0.29 + alt, base - 1.0])
    scores = {"names": ["a", "b", "c"], "S": ser.mean(axis=1).tolist(), "S_series": ser}
    r = selection.select_by_rule(["a", "b", "c"], scores, None, use_oracle=False)
    assert r["top"] == "a" and {t["name"] for t in r["tied"]} == {"a", "b"} and r["winner"] == "a"
    monkeypatch.setattr(selection, "dev_exploitability",
                        lambda spec, S, **kw: {"x_dev": {"a": 2.0, "b": 0.5}[spec], "u_target": 1.0})
    r = selection.select_by_rule(["a", "b", "c"], scores, {"a": "a", "b": "b", "c": "c"})
    assert r["winner"] == "b" and r["tie_break"] == "lowest X_dev among tied"
    monkeypatch.setattr(selection, "dev_exploitability", lambda spec, S, **kw: None)
    r = selection.select_by_rule(["a", "b"], scores, {"a": "a", "b": "b"})
    assert r["winner"] == "a" and "unavailable" in r["tie_break"]


def test_run_selection_end_to_end(tmp_path, tiny, monkeypatch):
    pool = tiny
    monkeypatch.setattr(selection, "dev_exploitability", lambda *a, **k: None)
    entries = [{"author": "w1", "name": "w1_a", "path": str(FIX), "params": {"psi": 0.6}},
               {"author": "w1", "name": "w1_b", "path": str(FIX), "params": {"psi": 3.0}},
               {"author": "w2", "name": "w2_pp", "kind": "parametric", "params": THEORY_PARAMS["theory_PP"].as_dict()},
               {"author": "chal", "name": "chal0", "kind": "parametric", "challenger": True,
                "params": THEORY_PARAMS["theory_D"].as_dict()}]
    arena.run_arena("ai", 0, entries, pool=pool, out_root=tmp_path / "arena", n=20, processes=1, traces=False,
                    now=NOW, seeds=TEST_SEEDS)
    control.run_to(1, 1, [60 * 12], root=tmp_path / "control", pool=pool, processes=1,
                    seeds=TEST_SEEDS)
    for fam in ("static", "adaptive"):
        tuning.tune(fam, root=tmp_path / "tuning", pool=pool, budget_games=60 * 20, n=10, processes=1, seeds=TEST_SEEDS)
    res = selection.run_selection(ai_final_gen=0, control_final_gen=0, out=tmp_path / "sel",
                                  arena_archive=tmp_path / "arena_private", control_root=tmp_path / "control",
                                  tuning_root=tmp_path / "tuning", replicates=(1,), pool=pool, n=20, processes=1, seeds=TEST_SEEDS,
                                  dedup_configs=[dc.e0_config()])
    S = {r["name"]: r["S"] for r in res["scores"]}
    ai = ["w1_a", "w1_b", "w2_pp"]
    assert res["A_star"]["top"] == max(ai, key=S.get)          # challengers are never candidates
    assert "chal0" not in S
    assert set(res["best_per_worker"]) == {"w1", "w2"}
    cw = res["control_winners"]["1"]["winner"]
    c_pool = [cw, "tuned_static", "tuned_adaptive", "theory_D", "theory_PP", "theory_CSB", "theory_AGD"]
    assert res["C_star"]["top"] == max(c_pool, key=S.get)
    names = [m["name"] for m in res["ranking_set"]]
    # w2_pp plays exactly like theory_PP: the comparator copy is deduplicated
    assert res["ranking_set_aliases"].get("theory_PP") == "w2_pp" and "theory_PP" not in names
    assert "human-pooled-A" in names and "never_trade" in names
    cc = res["control_candidates"]["1"]
    assert len(cc) >= 4 and all("S_eval" in c and "S_select" in c for c in cc)
    assert res["seeds_used"] == {"selection_S": TEST_SEEDS["selection_S"], "tie_break_odev": TEST_SEEDS["tie_break_odev"]}
    for f in ("selection.json", "ranking_set.json", "summary.md"):
        assert (tmp_path / "sel" / f).exists()
    with pytest.raises(FileExistsError):
        selection.run_selection(ai_final_gen=0, control_final_gen=None, out=tmp_path / "sel",
                                arena_archive=tmp_path / "arena_private", pool=pool, n=20,
                                seeds=TEST_SEEDS)
