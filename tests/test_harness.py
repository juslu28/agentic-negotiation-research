"""Tests for negotiation.harness (ledgered, budgeted development evaluations)."""
import json
from pathlib import Path

import numpy as np
import pytest

from negotiation import baselines as bl, core, engine, firewall as fw, harness as hz

FIX = Path(__file__).resolve().parent / "fixtures" / "strategies"
GOOD = FIX / "good_linear.py"
CFG = core.EnvConfig(K=2, q=0.05)
N, SEED = 20, 7
POOL = [bl.boulware_spec(), bl.linear_spec(), bl.hardliner_spec()]
COST = N * CFG.K * len(POOL) * 2


def make(tmp_path, budget=10 * COST, **kw):
    return hz.DevHarness("w1", tmp_path / "ledger.jsonl", budget, POOL, CFG, N, SEED, **kw)


def lines(h):
    return h.ledger_path.read_text().splitlines()


def test_evaluate_records_entry_and_matches_engine(tmp_path):
    h = make(tmp_path)
    r = h.evaluate(GOOD)
    assert not r.cached and r.games_charged == COST and r.cumulative_games == COST
    assert r.remaining_games == 9 * COST and len(lines(h)) == 1
    e = json.loads(lines(h)[0])
    for k in ("key", "worker", "timestamp", "candidate", "opponents", "config", "n", "seed",
              "games_charged", "cumulative_games", "engine_fingerprint", "results"):
        assert k in e
    assert [o["name"] for o in e["opponents"]] == sorted(s.name for s in POOL)
    assert e["candidate"]["class"] == "GoodLinear" and len(e["candidate"]["source_sha256"]) == 64
    cand = fw.load_strategy(GOOD).build()
    direct = engine.play_matches(cand, bl.boulware_spec(), CFG, N, SEED)
    got = r.results["per_opponent"]["boulware"]["as_seller"]
    assert got["mean"] == pytest.approx(direct.seller_payoff.mean())
    assert got["deal_rate"] == pytest.approx(direct.deal.mean())
    assert got["se"] > 0 and got["invalid"] == 0 and r.results["overall"]["n_opponents"] == 3


def test_exact_repeat_served_without_charge_even_in_new_process(tmp_path, monkeypatch):
    h = make(tmp_path)
    first = h.evaluate(GOOD)
    again = h.evaluate(hz.Candidate(str(GOOD), "GoodLinear", {}))   # same identity, other form
    assert again.cached and again.games_charged == 0 and again.key == first.key
    h2 = make(tmp_path)
    monkeypatch.setattr(h2, "_run", lambda *a, **k: pytest.fail("must not re-run"))
    third = h2.evaluate(fw.load_strategy(GOOD))
    assert third.cached and third.results == first.results
    assert len(lines(h2)) == 1 and h2.budget_status()["used_games"] == COST


def test_key_changes_with_inputs(tmp_path):
    h = make(tmp_path)
    keys = {h.evaluate(GOOD).key,
            h.evaluate((str(GOOD), None, {"psi": 0.5})).key,
            h.evaluate(GOOD, seed=SEED + 1).key,
            h.evaluate(GOOD, opponents=["boulware"]).key,
            h.evaluate(GOOD, config=core.EnvConfig(K=2, q=0.0)).key,
            h.evaluate(GOOD, n=N + 1).key}
    assert len(keys) == 6 and len(lines(h)) == 6
    assert h.budget_status()["used_games"] == 4 * COST + COST // 3 + (N + 1) * CFG.K * 3 * 2


def test_budget_exactly_exhausted_then_refused(tmp_path):
    h = make(tmp_path, budget=COST)
    r = h.evaluate(GOOD)
    assert r.remaining_games == 0
    with pytest.raises(hz.BudgetExceeded):
        h.evaluate(GOOD, seed=SEED + 1)
    assert len(lines(h)) == 1
    assert h.evaluate(GOOD).cached                     # repeats stay free when exhausted
    with pytest.raises(hz.BudgetExceeded):
        make(tmp_path / "b", budget=COST - 1).evaluate(GOOD)
    assert not (tmp_path / "b" / "ledger.jsonl").exists()


def test_empty_ledger_status_and_cli(tmp_path, capsys):
    h = make(tmp_path, budget=500)
    st = h.budget_status()
    assert st["entries"] == 0 and st["used_games"] == 0 and st["remaining_games"] == 500
    assert hz.main(["status", str(tmp_path / "none.jsonl")]) == 0
    assert "no ledger" in capsys.readouterr().out
    h.evaluate(GOOD, opponents=["linear"])
    assert hz.main(["status", str(h.ledger_path), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["used_games"] == N * CFG.K * 2 and out["budget_games"] == 500 and out["entries"] == 1
    assert hz.main(["status", str(h.ledger_path)]) == 0
    assert "remaining 420" in capsys.readouterr().out


def test_crash_between_run_and_write_leaves_no_trace(tmp_path, monkeypatch):
    h = make(tmp_path)

    def crash(entry):
        raise RuntimeError("simulated crash before the ledger write")

    monkeypatch.setattr(h, "_write", crash)
    with pytest.raises(RuntimeError):
        h.evaluate(GOOD)
    assert not h.ledger_path.exists() or h.ledger_path.read_text() == ""
    h2 = make(tmp_path)
    r = h2.evaluate(GOOD)
    assert not r.cached and r.cumulative_games == COST and len(lines(h2)) == 1


def test_torn_last_line_is_moved_aside_and_not_counted(tmp_path):
    h = make(tmp_path)
    h.evaluate(GOOD)
    with open(h.ledger_path, "ab") as fh:
        fh.write(b'{"key": "abc", "games_charged": 99999, "resu')      # crash mid-write
    assert hz.ledger_status(h.ledger_path)["partial_tail_bytes"] > 0
    h2 = make(tmp_path)
    assert h2.repaired_partial and h2.budget_status()["used_games"] == COST
    assert list(tmp_path.glob("ledger.jsonl.partial-*"))
    h2.evaluate(GOOD, seed=SEED + 1)
    assert [json.loads(x)["cumulative_games"] for x in lines(h2)] == [COST, 2 * COST]


def test_corrupt_middle_line_raises(tmp_path):
    p = tmp_path / "ledger.jsonl"
    p.write_text('{"key": "a", "games_charged": 1}\nnot json\n{"key": "b", "games_charged": 1}\n')
    with pytest.raises(hz.LedgerCorrupt):
        make(tmp_path)


def test_engine_fingerprint_change(tmp_path):
    fp_files = [tmp_path / "engine.py", tmp_path / "core.py"]
    for f in fp_files:
        f.write_text("# v1\n")
    h = make(tmp_path, fingerprint_files=fp_files)
    first = h.evaluate(GOOD)
    fp_files[0].write_text("# v2: engine bug fix\n")
    with pytest.raises(hz.EngineChanged):
        h.evaluate(GOOD)                               # loaded code no longer matches the files
    h2 = make(tmp_path, fingerprint_files=fp_files)
    second = h2.evaluate(GOOD)
    assert not second.cached and second.key != first.key and second.stale_matches == 1
    st = h2.budget_status()
    assert st["stale_entries"] == 1 and st["entries_current_fingerprint"] == 1
    assert st["used_games"] == 2 * COST                # stale runs still count against the budget
    assert hz.engine_fingerprint(fp_files[:1] + [tmp_path / "missing.py"]) != hz.engine_fingerprint(fp_files[:1])


def test_candidate_rejections(tmp_path):
    h = make(tmp_path)
    with pytest.raises(hz.CandidateRejected, match="static scan"):
        h.evaluate(FIX / "bad_global_random.py")
    with pytest.raises(hz.CandidateRejected):
        h.evaluate((str(GOOD), None, {"psi": object()}))
    with pytest.raises(hz.CandidateRejected):
        h.evaluate(tmp_path / "nope.py")
    with pytest.raises(hz.CandidateRejected):
        h.evaluate(core.StrategySpec("x", fw.ProbeAcceptor))
    with pytest.raises(KeyError):
        h.evaluate(GOOD, opponents=["no_such_opponent"])
    assert not h.ledger_path.exists() or h.ledger_path.read_text() == ""


def test_spec_fingerprints():
    a, b = bl.boulware_spec(), bl.boulware_spec()
    assert hz.spec_fingerprint(a) == hz.spec_fingerprint(b)
    assert hz.spec_fingerprint(a) != hz.spec_fingerprint(bl.conceder_spec())
    assert hz.spec_fingerprint(fw.load_strategy(GOOD, params={"psi": 0.5})) != \
        hz.spec_fingerprint(fw.load_strategy(GOOD))
    with pytest.raises(ValueError):
        hz.spec_fingerprint(core.StrategySpec("builtin", dict))
    extra = core.StrategySpec("probe", fw.ProbeHardliner)
    h_opps = [s.name for s in POOL] + ["probe"]
    assert len(set(h_opps)) == 4 and hz.spec_fingerprint(extra)


def test_extra_opponent_specs_and_duplicate_names(tmp_path):
    h = make(tmp_path)
    r = h.evaluate(GOOD, opponents=["linear", core.StrategySpec("probe_hard", fw.ProbeHardliner)])
    assert set(r.results["per_opponent"]) == {"linear", "probe_hard"}
    with pytest.raises(ValueError):
        h.evaluate(GOOD, opponents=["linear", "linear"])
    with pytest.raises(ValueError):
        hz.DevHarness("w", tmp_path / "x.jsonl", 10, POOL + [bl.boulware_spec()], CFG, N, SEED)


def test_invalid_or_ir_violating_candidate_is_refused_and_charged(tmp_path):
    h = make(tmp_path)
    bad = FIX / "bad_loss_acceptor.py"
    with pytest.raises(hz.InvalidPlay, match="refused"):
        h.evaluate(bad)
    e = json.loads(lines(h)[0])
    assert e["refused"] and e["results"] is None and e["games_charged"] == COST and e["violations"]
    with pytest.raises(hz.InvalidPlay):
        h.evaluate(bad)                     # exact repeat: refused again, not re-run, not re-charged
    st = h.budget_status()
    assert len(lines(h)) == 1 and st["used_games"] == COST and st["refused_entries"] == 1
    assert h.evaluate(GOOD).results["overall"]["invalid"] == 0    # a valid candidate still runs


# --------------------------------------------------------------------------- fingerprints (fix 4)
REPO = Path(__file__).resolve().parents[1]


def test_full_development_pool_runs_from_any_directory(tmp_path, monkeypatch):
    """9 distinct baselines + 4 theory delegates + 24 human profiles (variants A and B). The human
    profiles used to record a bare file name as meta['source'] (FileNotFoundError, and one shared
    fingerprint for all 24)."""
    from negotiation.opponents import human  # noqa: F401  (imported before the chdir)
    pool = fw._local_dev_pool()
    assert len(pool) == 37 and len({hz.spec_fingerprint(s) for s in pool}) == 37
    e0 = fw.production_configs()[0]
    monkeypatch.chdir(tmp_path)
    h = hz.DevHarness("w1", tmp_path / "ledger.jsonl", 10**6, pool, e0, 3, 11)
    r = h.evaluate(GOOD)
    assert set(r.results["per_opponent"]) == {s.name for s in pool} and r.games_charged == 3 * 37 * 2
    assert all(Path(o["path"]).is_absolute() for o in json.loads(lines(h)[0])["opponents"])
    again = hz.DevHarness("w1", tmp_path / "ledger.jsonl", 10**6, fw._local_dev_pool(), e0, 3, 11)
    assert again.evaluate(GOOD).cached


def test_human_profile_fingerprints_distinguish_profile_and_variant():
    from negotiation.opponents import human
    a, b = human.profile_specs(variant="A"), human.profile_specs(variant="B")
    assert Path(a[0].meta["source"]).is_absolute() and a[0].meta["profile"] == b[0].meta["profile"]
    assert hz.spec_fingerprint(a[0]) != hz.spec_fingerprint(b[0])
    assert hz.spec_fingerprint(a[0]) != hz.spec_fingerprint(a[1])
    assert hz.spec_fingerprint(a[0]) == hz.spec_fingerprint(human.profile_specs(variant="A")[0])
    ident = hz.spec_identity(a[0])
    assert ident["module"] == "negotiation.opponents.human" and ident["variant"] == "A"


def test_engine_fingerprint_covers_the_whole_package_and_models():
    rel = {f.relative_to(REPO).as_posix() for f in hz.fingerprint_files()}
    pkg = REPO / "src" / "negotiation"
    assert {f.relative_to(REPO).as_posix() for f in pkg.rglob("*.py") if "__pycache__" not in f.parts} <= rel
    for must in ("src/negotiation/opponents/human.py", "src/negotiation/metagame.py",
                 "src/negotiation/data/fit_human.py", "data/models/human_dev_profiles.json"):
        assert must in rel
    assert hz.engine_fingerprint() == hz.engine_fingerprint()


# --------------------------------------------------------------------------- parametric candidates (fix 5)
def test_parametric_candidates_have_per_lineage_ledgers(tmp_path, monkeypatch):
    from negotiation import parametric as pm
    rng = np.random.default_rng(3)
    u1, u2 = rng.random(pm.DIM), rng.random(pm.DIM)
    lin_a = hz.DevHarness("lineage-a", tmp_path / "a.jsonl", 10 * COST, POOL, CFG, N, SEED)
    lin_b = hz.DevHarness("lineage-b", tmp_path / "b.jsonl", COST, POOL, CFG, N, SEED)
    r1 = lin_a.evaluate(hz.ParametricCandidate(u1))
    assert not r1.cached and r1.games_charged == COST
    e = json.loads(lines(lin_a)[0])
    assert e["candidate"]["kind"] == "parametric" and len(e["candidate"]["params"]["vector"]) == pm.DIM
    assert e["candidate"]["source_sha256"] == hz._sha256_bytes(Path(pm.__file__).read_bytes())
    # the same parameters, given as ParametricParams or as a dict, hit the same ledger entry
    pp = pm.decode(u1)
    assert lin_a.evaluate(hz.ParametricCandidate(pp)).cached
    assert lin_a.evaluate(hz.ParametricCandidate(pp.as_dict(), name="other")).key == r1.key
    # results equal direct play of parametric_spec
    direct = engine.play_matches(pm.parametric_spec(pp), bl.boulware_spec(), CFG, N, SEED)
    assert r1.results["per_opponent"]["boulware"]["as_seller"]["mean"] == pytest.approx(direct.seller_payoff.mean())
    assert lin_a.evaluate(hz.ParametricCandidate(u2)).key != r1.key
    # lineages keep separate ledgers and budgets
    assert not lin_b.evaluate(hz.ParametricCandidate(u1)).cached
    with pytest.raises(hz.BudgetExceeded):
        lin_b.evaluate(hz.ParametricCandidate(u2))
    assert lin_a.budget_status()["used_games"] == 2 * COST and lin_b.budget_status()["used_games"] == COST
    # the key depends on parametric.py's content
    monkeypatch.setattr(hz, "_parametric_source", lambda: (Path(pm.__file__), "0" * 64))
    assert not lin_a.evaluate(hz.ParametricCandidate(u1)).cached
    with pytest.raises(hz.CandidateRejected):
        lin_a.evaluate(hz.ParametricCandidate({"psi": 1000.0}))
    with pytest.raises(hz.CandidateRejected):
        lin_a.evaluate(hz.ParametricCandidate(np.zeros(3)))


# --------------------------------------------------------------------------- coordinator config, exact (fix 6)
def _write_config(tmp_path, **worker):
    conf = {"defaults": {"env": "E0", "n": 4, "seed": 9},
            "workers": {"w1": {"budget_games": 10_000, "ledger": "w1/ledger.jsonl", "pool": "L_F", **worker},
                        "w2": {"budget_games": 50, "ledger": str(tmp_path / "w2.jsonl"), "pool": "H_F", "n": 2}}}
    path = tmp_path / "coordinator" / "budgets.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(conf))
    return path


def test_for_worker_reads_the_coordinators_config(tmp_path):
    path = _write_config(tmp_path)
    h = hz.DevHarness.for_worker("w1", path)
    assert h.budget_games == 10_000 and h.ledger_path == path.parent / "w1" / "ledger.jsonl"
    assert h.config.name == "E0" and not h.config.claims_enabled and (h.n, h.seed) == (4, 9)
    from negotiation.pools import dev_pool
    specs, strata = dev_pool()
    n_lf = sum(1 for s in specs if strata[s.name] == "L_F")   # baselines + theory + dev literature
    assert len(h.pool) == n_lf and h.pool_id == "L_F"
    r = h.evaluate(GOOD)
    assert r.games_charged == 4 * n_lf * 2
    e = json.loads(lines(h)[0])
    assert e["pool_id"] == "L_F" and e["budget_config"]["sha256"] == hz._sha256_bytes(path.read_bytes())
    w2 = hz.DevHarness.for_worker("w2", path)
    assert len(w2.pool) == 24 and w2.n == 2 and w2.budget_games == 50
    with pytest.raises(hz.BudgetExceeded):
        w2.evaluate(GOOD)                                   # 2 * 24 * 2 = 96 > 50
    # a ledger governed by the coordinator's config cannot be reused with a self-chosen budget
    with pytest.raises(hz.BudgetExceeded, match="for_worker"):
        hz.DevHarness("w1", h.ledger_path, 10**9, POOL, CFG, N, SEED).evaluate(GOOD)
    with pytest.raises(KeyError):
        hz.DevHarness.for_worker("w9", path)
    with pytest.raises(ValueError):
        hz.DevHarness.for_worker("w1", _write_config(tmp_path, budget=5))
    with pytest.raises(KeyError):
        hz.DevHarness.for_worker("w1", _write_config(tmp_path, pool="nope"))
    assert hz.named_config("S2").name == "S2_q10" and hz.named_config("E0").q == 0.05


def test_exact_evaluations_are_charged_as_n_10000_per_opponent_and_role(tmp_path):
    from negotiation import parametric as pm
    from negotiation.exact import exact_play
    e0 = fw.production_configs()[0]
    pool = [bl.boulware_spec(), bl.linear_spec(), bl.hardliner_spec()]
    h = hz.DevHarness("w1", tmp_path / "ledger.jsonl", 100_000, pool, e0, 100, 1)
    cand = hz.ParametricCandidate({"psi": 0.5, "shade": 3.0})
    r = h.evaluate_exact(cand, opponents=["boulware", "linear"])
    assert r.games_charged == hz.exact_cost(2) == 40_000 and not r.cached
    spec = pm.parametric_spec(pm.ParametricParams(psi=0.5, shade=3.0))
    direct = exact_play(spec, bl.boulware_spec(), e0)
    got = r.results["per_opponent"]["boulware"]["as_seller"]
    assert got["mean"] == pytest.approx(direct.seller_payoff, abs=1e-12) and got["se"] == 0.0
    assert r.results["overall"]["exact"] and json.loads(lines(h)[0])["kind"] == "exact"
    assert h.evaluate_exact(cand, opponents=["linear", "boulware"]).cached          # free repeat
    assert h.evaluate(cand, opponents=["boulware", "linear"]).key != r.key           # simulation: another key
    with pytest.raises(hz.BudgetExceeded):
        h.evaluate_exact(cand, opponents=["boulware", "linear", "hardliner"])         # 60,000 > remaining
    with pytest.raises(hz.CandidateRejected, match="deterministic"):
        h.evaluate_exact(GOOD, opponents=["linear"])                                 # randomized candidate
    with pytest.raises(hz.InvalidPlay):
        h.evaluate_exact(FIX / "bad_large_batch.py", opponents=["linear"])            # IR violations: refused
    with pytest.raises(ValueError):
        h.evaluate_exact(cand, config=core.EnvConfig(K=2))
