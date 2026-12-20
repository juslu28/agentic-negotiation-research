"""The eligibility battery looks like production (fix 2 of the 2026-11-29 audit): production
config names, development-pool opponents, production batch sizes, several hash seeds."""
from pathlib import Path

import pytest

from negotiation import baselines as bl, core, firewall as fw, theory_delegates as td
from negotiation.opponents import human

FIX = Path(__file__).resolve().parent / "fixtures" / "strategies"
PLAY = "negotiation.engine:play_matches"
SMALL_POOL = [bl.boulware_spec(), human.profile_specs(variant="B")[0]]
OLD_FW_CONFIGS = [core.EnvConfig(K=1, q=0.0, claims_enabled=True, name="fw_K1_q0_claims"),
                  core.EnvConfig(K=1, q=0.05, claims_enabled=False, name="fw_K1_q05_noclaims")]


def _check(name, **kw):
    kw.setdefault("n", 24)
    kw.setdefault("production_opponents", SMALL_POOL)
    kw.setdefault("subprocess_check", False)
    return fw.check_strategy(FIX / f"{name}.py", play=PLAY, **kw)


def test_battery_configs_are_the_production_configs():
    cfgs = fw.default_configs()
    assert [c.name for c in cfgs] == ["E0", "S1_q0", "S2_q10", "S3_double_scale"]
    e0, s1, s2, s3 = cfgs
    assert (e0.T, e0.q, e0.K, e0.claims_enabled, e0.price_max) == (20, 0.05, 1, False, 100)
    assert s1.q == 0.0 and s2.q == 0.10 and (s3.q, s3.price_max) == (0.05, 200)
    assert s3.cost_grid[[0, -1]].tolist() == s3.value_grid[[0, -1]].tolist() == [1.0, 199.0]
    assert all(c.K == 1 and not c.claims_enabled and c.T == 20 for c in cfgs)


def test_production_configs_match_discovery_config():
    dc = pytest.importorskip("negotiation.discovery_config")
    assert fw._local_production_configs() == [dc.e0_config(), *dc.sensitivity_configs().values()]


def test_battery_opponents_are_probes_plus_the_development_pool():
    pool = [s.name for s in fw._local_dev_pool()]
    assert len(pool) == len(set(pool)) == 37
    assert pool[:9] == list(fw.DEV_POOL_BASELINES) and pool[9:13] == [s.name for s in td.theory_specs()]
    assert sum(n.startswith("human-B-") for n in pool) == 12 and sum(n.startswith("human-") for n in pool) == 24
    battery = [s.name for s in fw.battery_opponents()]
    assert battery == [s.name for s in fw.default_opponents(False)] + [s.name for s in fw.dev_pool_specs()]


def test_dev_pool_matches_the_pools_module():
    pools = pytest.importorskip("negotiation.pools")
    assert [s.name for s in fw._local_dev_pool()] == [s.name for s in pools.dev_pool(include_literature=False)[0]]


def test_config_name_switch_is_caught_by_production_names():
    old = _check("bad_config_name_switch", configs=OLD_FW_CONFIGS, production_sizes=())
    assert old.check("validity_ir").passed           # what the old fw_* battery saw
    new = _check("bad_config_name_switch", production_sizes=())
    assert not new.check("validity_ir").passed and "E0 vs" in "\n".join(new.check("validity_ir").details)


def test_large_batch_switch_is_caught_at_production_sizes():
    small = _check("bad_large_batch", configs=fw.default_configs()[:1], production_sizes=())
    assert small.check("validity_ir").passed
    big = _check("bad_large_batch", configs=fw.default_configs()[:1], production_sizes=(1000,))
    assert not big.check("validity_ir").passed
    assert "(n=1000)" in "\n".join(big.check("validity_ir").details)


def test_string_set_order_is_caught_by_the_hash_seed_runs():
    rep = _check("bad_string_set_order", configs=fw.default_configs()[:1], production_sizes=(200,),
                 subprocess_check=True)
    sub = rep.check("subprocess_isolation")
    assert rep.check("static_scan").passed and rep.check("determinism").passed
    assert not sub.passed and any("between hash seeds" in d for d in sub.details), rep.format()


def test_clean_strategy_passes_with_subprocesses_at_production_size():
    rep = _check("good_linear", configs=fw.default_configs(), production_sizes=(2000,), subprocess_check=True)
    assert rep.passed, rep.format()
    assert "PYTHONHASHSEED=0, 1729" in rep.check("subprocess_isolation").details[0]


@pytest.mark.slow
def test_full_default_battery():
    rep = fw.check_strategy(FIX / "good_linear.py")
    assert rep.passed, rep.format()
    assert f"E0 x {len(fw.dev_pool_specs())} pool members at n=[2000, 10000]" in rep.check("validity_ir").details[0]


# --------------------------------------------------------------------------- speed (fix 7)
def test_speed_check_defaults_and_any_opponent_file():
    c = fw.check_speed(FIX / "good_linear.py")
    assert c.passed, c.details
    head = c.details[0]
    assert "n=10000" in head and "E0 vs boulware" in head and "median of 3 runs" in head and "limit 0.500 s" in head
    # any opponent: a strategy file, a pool member by name; and any strategy file as the target
    from_file = fw.check_speed(FIX / "good_linear.py", FIX / "bad_large_batch.py", n=500)
    assert from_file.passed and "E0 vs LargeBatchSwitch" in from_file.details[0]
    assert "vs human-B-" in fw.check_speed(FIX / "bad_large_batch.py", fw.dev_pool_specs()[-1].name, n=500).details[0]
    bad = fw.check_speed(FIX / "good_linear.py", "no_such_member", n=500)
    assert not bad.passed and "unknown opponent" in bad.details[0]


def test_speed_check_uses_process_time_and_the_median(monkeypatch):
    durations = iter([0.1, 5.0, 0.2, 0.3, 0.3, 9.0])     # seller runs, then buyer runs
    clock = {"t": 0.0, "start": True}

    def fake_process_time():
        if not clock["start"]:
            clock["t"] += next(durations)
        clock["start"] = not clock["start"]
        return clock["t"]

    monkeypatch.setattr(fw.time, "process_time", fake_process_time)
    c = fw.check_speed(FIX / "good_linear.py", n=50)
    assert c.passed and "seller 0.200 s, buyer 0.300 s" in c.details[0]      # medians, not maxima
    durations = iter([0.6, 0.6, 0.6, 0.1, 0.1, 0.1])
    assert not fw.check_speed(FIX / "good_linear.py", n=50).passed


def test_speed_only_cli(capsys):
    assert fw.main([str(FIX / "good_linear.py"), "--speed-only", "--speed-n", "2000"]) == 0
    assert "PASS  speed" in capsys.readouterr().out
    assert fw.main([str(FIX / "good_linear.py"), "--speed-only", "--speed-limit", "1e-9"]) == 1
