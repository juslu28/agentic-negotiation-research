"""Tests for the control arm (tiny pool, tiny n, tiny budgets)."""
import json

import pytest

from negotiation import control, pools
from negotiation import discovery_config as dc
from negotiation.baselines import boulware_spec, hardliner_spec
from negotiation.harness import read_ledger
from negotiation.pools import human_pool
from discovery_seeds import TEST_SEEDS


@pytest.fixture()
def tiny(monkeypatch):
    specs = [boulware_spec(), hardliner_spec(), human_pool()[0]]
    strata = {specs[0].name: dc.STRATUM_L, specs[1].name: dc.STRATUM_L, specs[2].name: dc.STRATUM_H}
    monkeypatch.setattr(dc, "CONTROL_EVAL_N", 10)
    battery = pools.probe_battery()[:3]
    monkeypatch.setattr(control, "behavior_hash", lambda spec: pools.behavior_hash(spec, battery=battery, n=4))
    cost = 10 * 3 * 2
    return (specs, strata), cost


def _write_ledger(path, rows):
    with open(path, "w") as fh:
        for ts, games, tags in rows:
            e = {"key": f"k{ts}{games}", "timestamp": ts, "games_charged": games}
            if tags:
                e["tags"] = tags
            fh.write(json.dumps(e) + "\n")


def test_schedule_from_ai_ledgers(tmp_path):
    for g, t in enumerate(["2026-11-29T12:00:00+00:00", "2026-11-29T14:00:00+00:00"]):
        d = tmp_path / "arena" / "ai" / f"gen_{g:02d}"
        d.mkdir(parents=True)
        (d / "results.json").write_text(json.dumps({"started_utc": t}))
    _write_ledger(tmp_path / "w1.jsonl", [("2026-11-29T11:00:00+00:00", 100, None),
                                          ("2026-11-29T12:30:00+00:00", 70, None),
                                          ("2026-11-29T15:00:00+00:00", 999, None)])   # after the last arena
    _write_ledger(tmp_path / "w2.jsonl", [("2026-11-29T11:59:59+00:00", 40, None),
                                          ("2026-11-29T11:00:00+00:00", 300, {"generation": 1})])
    s = control.ai_budget_schedule({"w1": tmp_path / "w1.jsonl", "w2": tmp_path / "w2.jsonl"},
                                   tmp_path / "arena")
    assert s["schedule"] == [100, 300] and s["G"] == 2
    assert s["per_worker"]["w1"]["unassigned_games"] == 999


def test_control_generations_budget_resume_and_refusals(tmp_path, tiny):
    pool, cost = tiny
    sched = [cost * 20, cost * 17 + 5]
    root = tmp_path / "control"
    out = control.run_to(1, 2, sched, root=root, pool=pool, seeds=TEST_SEEDS, processes=1)
    assert [s["generation"] for s in out] == [0, 1]
    for g in (0, 1):
        for lid in dc.CONTROL_LINEAGES:
            rec = json.loads((root / "seed-1" / f"gen_{g:02d}" / f"{lid}.json").read_text())
            assert rec["n_evals"] == sched[g] // cost and len(rec["evaluations"]) == rec["n_evals"]
            assert rec["games_charged"] <= sched[g]
            assert 1 <= len(rec["submissions"]) <= dc.MAX_ACTIVE
            hs = [s["behavior_hash"] for s in rec["submissions"]]
            assert len(set(hs)) == len(hs)
            assert [s["S_eval"] for s in rec["submissions"]] == sorted((s["S_eval"] for s in rec["submissions"]),
                                                                       reverse=True)
            if g == 1:   # the previous submissions are re-evaluated first under the new seed
                prev = json.loads((root / "seed-1" / "gen_00" / f"{lid}.json").read_text())["submissions"]
                assert [e["theta"] for e in rec["evaluations"][:len(prev)]] == [s["theta"] for s in prev]
    led = root / "seed-1" / "s1" / "ledger.jsonl"
    entries, _ = read_ledger(led)
    assert {e["tags"]["generation"] for e in entries} == {0, 1}
    assert sum(e["games_charged"] for e in entries) <= sum(sched)
    # a completed generation is never re-run
    size = led.stat().st_size
    again = control.run_generation(1, 1, sched, root=root, pool=pool, seeds=TEST_SEEDS, processes=1)
    assert again == out[1] and led.stat().st_size == size
    with pytest.raises(ValueError):
        control.run_generation(1, 2, sched, root=root, pool=pool, seeds=TEST_SEEDS, processes=1)     # beyond the schedule
    with pytest.raises(ValueError):
        control.run_generation(1, 2, [1, 2, 3], root=root, pool=pool, seeds=TEST_SEEDS, processes=1)  # schedule conflict
    with pytest.raises(RuntimeError):
        control.run_generation(2, 1, sched, root=root, pool=pool, seeds=TEST_SEEDS, processes=1)     # gen 0 missing
    st = control.status(root, 1)
    assert st["completed_generations"] == [0, 1]


def test_control_resume_after_crash_and_parallel_determinism(tmp_path, tiny):
    pool, cost = tiny
    sched = [cost * 18]
    a, b = tmp_path / "a", tmp_path / "b"
    sa = control.run_generation(3, 0, sched, root=a, pool=pool, seeds=TEST_SEEDS, processes=1)
    sb = control.run_generation(3, 0, sched, root=b, pool=pool, seeds=TEST_SEEDS, processes=2)
    assert sa["leader"] == sb["leader"]
    ra = json.loads((a / "seed-3" / "gen_00" / "s2.json").read_text())
    rb = json.loads((b / "seed-3" / "gen_00" / "s2.json").read_text())
    assert ra["evaluations"] == rb["evaluations"] and ra["submissions"] == rb["submissions"]
    # crash before the record was written: the re-run is served from the ledger at no cost
    (b / "seed-3" / "gen_00" / "s2.json").unlink()
    (b / "seed-3" / "gen_00" / "summary.json").unlink()
    led = b / "seed-3" / "s2" / "ledger.jsonl"
    used = sum(e["games_charged"] for e in read_ledger(led)[0])
    control.run_generation(3, 0, sched, root=b, pool=pool, seeds=TEST_SEEDS, processes=1)
    rc = json.loads((b / "seed-3" / "gen_00" / "s2.json").read_text())
    assert rc["evaluations"] == ra["evaluations"] and rc["games_charged"] == 0
    assert rc["cached_evals"] == rc["n_evals"]
    assert sum(e["games_charged"] for e in read_ledger(led)[0]) == used
    # distinct lineages start from distinct points
    s1 = json.loads((a / "seed-3" / "gen_00" / "s1.json").read_text())
    assert s1["evaluations"][0]["theta"] != ra["evaluations"][0]["theta"]


def test_odev_report_skips_without_oracle(tmp_path, tiny):
    import importlib.util
    if importlib.util.find_spec("negotiation.oracle") is not None:
        pytest.skip("oracle present")
    with pytest.warns(RuntimeWarning, match="O_dev skipped"):
        r = control.odev_report(1, 0, {"name": "x", "theta": [0.5] * 26, "S_eval": 1.0}, root=tmp_path,
                                 seeds=TEST_SEEDS)
    assert "skipped" in r


def test_final_generation_candidates_and_seed_mismatch(tmp_path, tiny):
    pool, cost = tiny
    root = tmp_path / "c"
    control.run_generation(1, 0, [cost * 16], root=root, pool=pool, seeds=TEST_SEEDS, processes=1)
    cands = control.final_generation_candidates(1, 0, root)
    assert {c["lineage"] for c in cands} == set(dc.CONTROL_LINEAGES)
    assert all(c["candidate"] and c["kind"] == "parametric" and "S_eval" in c for c in cands)
    other = dict(TEST_SEEDS, control_seeds=[9, 9, 9, 9, 9])
    with pytest.raises(RuntimeError, match="seed file differs"):
        control.run_generation(1, 1, [cost * 16, cost * 16], root=root, pool=pool, seeds=other, processes=1)
