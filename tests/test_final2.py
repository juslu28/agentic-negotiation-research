"""Tests of negotiation.final2 (the iteration-2 guarded final evaluation): the guard, manifest mismatches,
resume after a crash inside stages 3 and 4 (per-target checkpoints), checkpoint loading, a tiny dry run end to
end, determinism, the oracle_lite and pools2 adapters, and that no analysis call silently uses iteration 1's
defaults (three strata at 1/3, margin 0.5)."""
import json
import shutil
import sys
import types
import uuid
from pathlib import Path

import numpy as np
import pytest

from negotiation import analysis as an
from negotiation import analysis2 as an2
from negotiation import final as F1
from negotiation import final2 as F

ROOT = Path(__file__).resolve().parents[1]
TINY = F.dry_run_budget(30)
KW = dict(oracle_source="mock", f2_source="iter1", f2_scale="tiny")


def seeds(base=1):
    rng = np.random.default_rng(base)
    return F.Seeds2({k: int(rng.integers(1, 2 ** 31)) for k in F.SEED_KEYS})


def _scratch() -> Path:
    d = ROOT / "tmp" / f"pytest_final2_{uuid.uuid4().hex[:10]}"
    d.mkdir(parents=True)
    return d


def _remove(d):
    shutil.rmtree(d, ignore_errors=True)
    try:
        (ROOT / "tmp").rmdir()
    except OSError:
        pass


def _inputs(work, sd):
    return F.write_mock_inputs(ROOT, work / "inputs", sd, "tiny", f2_source="iter1")


def _strip(x):
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k not in ("meta", "timings")}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


@pytest.fixture
def mock(tmp_path):
    work = _scratch()
    sd = seeds(7)
    yield _inputs(work, sd), sd, work
    _remove(work)


@pytest.fixture(scope="module")
def tiny_run():
    work = _scratch()
    sd = seeds(3)
    paths = _inputs(work, sd)
    res = F.run_final2(paths, root=ROOT, seeds=sd, budget=TINY, out_dir=work / "out", **KW)
    yield work / "out", res, sd, paths
    _remove(work)


# -- guard ---------------------------------------------------------------------
def _fake(monkeypatch, calls, fail_at=None):
    def make(name):
        def fn(run, prev):
            calls.append(name)
            if name == fail_at:
                raise RuntimeError(f"simulated crash in {name}")
            return {"stage": name, "seen": sorted(prev)}
        return fn
    monkeypatch.setattr(F, "STAGE_FUNCS", {s: make(s) for s in F.STAGES})
    monkeypatch.setattr(F, "assemble_results", lambda run, st, started, out: {"stages": sorted(st)})
    monkeypatch.setattr(F, "summary_md", lambda res: "fake\n")
    monkeypatch.setattr(F, "preflight", lambda run, git, log=None: {"fake": True})


def test_guard_refuses_a_second_run_and_never_overwrites(mock, monkeypatch):
    paths, sd, work = mock
    calls, gitlog = [], []
    _fake(monkeypatch, calls)
    out = work / "out"
    kw = dict(root=ROOT, seeds=sd, budget=TINY, out_dir=out, git=lambda ps, m: gitlog.append([Path(p).name for p in ps]), **KW)
    F.run_final2(paths, **kw)
    assert calls == list(F.STAGES)
    assert gitlog == [[F.STARTED]] + [[F.STAGE_FILES[s]] for s in F.STAGES] + [[F.SUMMARY, F.RESULTS]]
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    for resume in (False, True):
        with pytest.raises(F.FinalRefused, match="already run"):
            F.run_final2(paths, resume=resume, **kw)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before and calls == list(F.STAGES)


def test_resume_rules(mock, monkeypatch):
    paths, sd, work = mock
    out = work / "out"
    calls = []
    _fake(monkeypatch, calls, fail_at="learning")
    kw = dict(root=ROOT, out_dir=out, **KW)
    with pytest.raises(F.FinalRefused, match="nothing to resume"):
        F.run_final2(paths, seeds=sd, budget=TINY, resume=True, **kw)
    with pytest.raises(RuntimeError, match="simulated crash"):
        F.run_final2(paths, seeds=sd, budget=TINY, **kw)
    with pytest.raises(F.FinalRefused, match="has started"):
        F.run_final2(paths, seeds=sd, budget=TINY, **kw)
    with pytest.raises(F.FinalRefused, match="budget"):
        F.run_final2(paths, seeds=sd, budget=F.dry_run_budget(31), resume=True, **kw)
    with pytest.raises(F.FinalRefused, match="sources"):
        F.run_final2(paths, seeds=sd, budget=TINY, resume=True, root=ROOT, out_dir=out, oracle_source="lite",
                     f2_source="iter1", f2_scale="tiny")
    with pytest.raises(F.ManifestError, match="hashed seeds"):
        F.run_final2(paths, seeds=seeds(9), budget=TINY, resume=True, **kw)
    calls.clear()
    _fake(monkeypatch, calls)
    F.run_final2(paths, seeds=sd, budget=TINY, resume=True, reason="test", **kw)
    assert calls == ["learning", "population", "sensitivity"]
    assert "First incomplete stage: learning" in (out / F.CRASH_LOG).read_text()


def test_production_refuses_other_budgets_and_sources(mock):
    paths, sd, work = mock
    with pytest.raises(F.FinalRefused, match="production"):
        F.run_final2(paths, root=ROOT, seeds=sd, budget=TINY, out_dir=work / "out", mode="production", **KW)


# -- manifests -----------------------------------------------------------------
def _edit(path, fn):
    d = json.loads(Path(path).read_text())
    fn(d)
    Path(path).write_text(json.dumps(d))


def test_manifest_mismatches_abort_naming_the_file(mock):
    paths, sd, work = mock
    out = work / "out"

    def expect(match, s=sd, mode="dry-run"):
        with pytest.raises(F.ManifestError, match=match):
            F.run_final2(paths, root=ROOT, seeds=s, budget=TINY if mode == "dry-run" else F.PRODUCTION, out_dir=out,
                         mode=mode, **({} if mode == "production" else KW))
        assert not out.exists()

    m1, mr, rsf = Path(paths["manifest1"]), Path(paths["manifest_r2"]), Path(paths["ranking_set"])
    orig = {p: p.read_text() for p in (m1, mr, rsf)}
    inp = F.load_inputs(ROOT, paths)
    assert F.verify_manifest1(inp.manifest1, inp, sd, require_protocol=False)["files"] > 50
    assert inp.manifest1["margin"] == 3.0 and "src/negotiation/final2.py" in inp.manifest1["files"]
    mr.write_text(orig[mr].replace('"dropped": []', '"dropped": [], "x": 1'))
    expect(r"Manifest 2: .*manifest_r2.json does not match")
    mr.write_text(orig[mr])
    _edit(rsf, lambda d: d["members"][0].__setitem__("S2", 99.0))
    expect(r"Manifest 1: .*ranking_set.json does not match")
    rsf.write_text(orig[rsf])
    _edit(m1, lambda d: d["files"].__setitem__("src/negotiation/final2.py", "0" * 64))
    expect("Manifest 1: src/negotiation/final2.py does not match")
    m1.write_text(orig[m1])
    _edit(m1, lambda d: d["files"].pop("src/negotiation/analysis.py"))
    expect("Manifest 1: src/negotiation/analysis.py is not hashed")
    m1.write_text(orig[m1])
    lp = Path(paths["ranking_set"]).parent / "learning.json"
    lo = lp.read_text()
    lp.write_text(lo.replace('"S2": 38', '"S2": 39', 1))
    expect("learning.json does not match")
    lp.write_text(lo)
    for key, val, match in (("margin", 1.5, "margin"), ("margin", 0.5, "margin"),
                            ("protocol_fixed_commit", "0" * 40, "protocol commit")):
        _edit(m1, lambda d: d.__setitem__(key, val))
        expect(match)
        m1.write_text(orig[m1])
    _edit(m1, lambda d: d["game"].__setitem__("T", 20))
    expect("game E2")
    m1.write_text(orig[m1])
    expect("does not match the hashed seeds", s=seeds(8))
    if F.protocol_fixed_commit(ROOT) is None:
        expect("protocol commit", mode="production")      # production needs protocol v2 fixed


# -- v2 statistics: no call can silently use iteration 1's defaults --------------
def _x4(seed=0, k=(5, 4, 6, 5)):
    rng = np.random.default_rng(seed)
    return {s: rng.normal(1.0, 2.0, n) for s, n in zip(an2.STRATA, k)}


def test_analysis2_fixes_v2_weights_margin_and_flags():
    x = _x4()
    assert an2.MARGIN == 3.0 and an2.STRATUM_WEIGHTS == {s: 0.25 for s in ("C_R", "L_R", "A_R", "H_R")}
    r = an2.stratified_contrast(x)
    assert r["weights"] == pytest.approx(an2.STRATUM_WEIGHTS) and r["margin"] == 3.0
    assert r["estimate"] == pytest.approx(sum(0.25 * v.mean() for v in x.values()))
    v1 = an.stratified_contrast({an.H_R: x["H_R"], an.A_R: x["A_R"], an.L_R: x["L_R"]})
    assert v1["margin"] == 0.5 and v1["weights"][an.H_R] == pytest.approx(1 / 3)        # what v2 must never get
    assert an2.decide([-0.5, 2.9])["verdict"] == "no meaningful advantage" and an2.decide([-0.5, 2.9])["margin"] == 3.0
    assert an.decide([-0.5, 2.9])["verdict"] == "inconclusive"                           # v1 margin 0.5 differs
    sd = {s: 2.0 for s in an2.STRATA}
    pp = an2.power_projection(sd, {s: [1] * 10 for s in an2.STRATA}, seed=1, runs=500)
    assert pp["margin"] == 3.0 and set(pp["correlations"].values()) == {1.0}
    sk = an2.skew_projection({s: list(np.arange(5.0)) for s in an2.STRATA}, {s: [1] * 10 for s in an2.STRATA}, seed=1, runs=500)
    assert sk["rates_at_delta_0"] is not None
    assert an2.cluster_bootstrap(x, B=200, seed=1)["weights"] == pytest.approx(an2.STRATUM_WEIGHTS)
    assert an2.dirichlet_reweighting(x, draws=100, seed=1)["weights"] == pytest.approx(an2.STRATUM_WEIGHTS)
    xc = {s: {f"c{i}": float(v) for i, v in enumerate(a)} for s, a in x.items()}
    lo = an2.leave_one_cluster_out(xc, "C_R")
    keep = dict(xc, C_R={k: v for k, v in xc["C_R"].items() if k != "c0"})
    assert lo["rows"][0]["estimate"] == pytest.approx(sum(0.25 * np.mean(list(v.values())) for v in keep.values()))
    big = {s: np.linspace(-1.0, 1.0, 6) for s in an2.STRATA}
    big["A_R"] = big["A_R"] + 40
    cb = an2.carried_by(big, "Superior")
    assert set(cb["strata"]) == set(an2.STRATA) and "home advantage" in cb["flags"]
    assert an2.CARRIED_FLAG_NAMES["C_R"] == "in-distribution only" and set(an2.CARRIED_FLAG_NAMES) == set(an2.STRATA)
    assert an2.robust_positive("Superior", {s: 1.0 for s in an2.STRATA})
    assert not an2.robust_positive("Superior", {"C_R": 1.0, "L_R": 1.0, "A_R": 1.0})       # four strata needed
    design = [an.Opponent(f"{s}{i}", s, f"k{i % 2}", "A" if s == "H_R" else str(i)) for s in an2.STRATA for i in range(4)]
    om = an2.opponent_weights(design)
    assert sum(om.values()) == pytest.approx(1.0)
    for s in an2.STRATA:
        assert sum(w for nm, w in om.items() if nm.startswith(s)) == pytest.approx(0.25)
    with pytest.raises(ValueError):
        an.opponent_weights(design)                                                    # v1 refuses v2 strata
    assert an2.delta_clean([1.0, 2.0], [3.0, 5.0])["estimate"] == pytest.approx(0.5 * 1.5 + 0.5 * 4.0)


def test_h_cell_value_is_half_mean_ab_plus_half_k():
    d = [an.Opponent("a", "H_R", "bike-hi", "A"), an.Opponent("b", "H_R", "bike-hi", "B"),
         an.Opponent("k", "H_R", "bike-hi", "K"), an.Opponent("c1", "C_R", "steady", "1"), an.Opponent("c2", "C_R", "steady", "2")]
    u = {"a": 40.0, "b": 50.0, "k": 70.0, "c1": 10.0, "c2": 20.0}
    cv = an2.cluster_values(u, d)
    assert cv["H_R"]["bike-hi"] == pytest.approx(0.5 * 45.0 + 0.5 * 70.0) and cv["C_R"]["steady"] == pytest.approx(15.0)
    assert an2.cluster_values(u, d[:2])["H_R"]["bike-hi"] == pytest.approx(45.0)              # without K: mean(A, B)
    assert an2.cluster_values(u, d, exclude=("c1",))["C_R"]["steady"] == pytest.approx(20.0)  # leave-self-out


def test_no_v1_defaults_in_final2_analysis_calls(tiny_run, monkeypatch):
    """Every call into negotiation.analysis made by final2 or analysis2 passes v2's weights and m = 3.0."""
    out, _, sd, paths = tiny_run
    seen = []
    for name, has_w, has_m in (("stratified_contrast", True, True), ("decide", False, True), ("power_projection", True, True),
                               ("skew_projection", True, True), ("cluster_bootstrap", True, False),
                               ("dirichlet_reweighting", True, False), ("method_level", True, False)):
        real = getattr(an, name)

        def spy(*a, _real=real, _name=name, _w=has_w, _m=has_m, **kw):
            if sys._getframe(1).f_globals.get("__name__") in ("negotiation.final2", "negotiation.analysis2"):
                seen.append(_name)
                if _w:
                    w = kw.get("weights")
                    assert w is not None and set(w) <= set(an2.STRATA) | {"K"}, (_name, w)
                    assert all(abs(v - 1 / 3) > 1e-12 for v in w.values()) or set(w) == {"C_R", "L_R", "A_R"}, (_name, w)
                if _m:
                    assert kw.get("margin") == 3.0, (_name, kw.get("margin"))
            return _real(*a, **kw)
        monkeypatch.setattr(an, name, spy)
    inp = F.load_inputs(ROOT, paths)
    run = F.Run(inp, sd, TINY, 1, None, "mock", "iter1", "tiny")
    st = {}
    for s in F.STAGES:
        st[s] = json.loads(json.dumps(F._clean(F.STAGE_FUNCS[s](run, st))))
    assert {"stratified_contrast", "decide", "power_projection", "cluster_bootstrap", "dirichlet_reweighting"} <= set(seen)
    assert st["primary"]["primary"]["weights"] == pytest.approx(an2.STRATUM_WEIGHTS)
    assert st["primary"]["primary"]["margin"] == 3.0 and st["primary"]["decision"]["margin"] == 3.0


# -- dry run end to end --------------------------------------------------------
def test_dry_run_end_to_end(tiny_run):
    out, res, sd, paths = tiny_run
    assert sorted(p.name for p in out.iterdir()) == sorted([F.STARTED, F.RESULTS, F.SUMMARY, *F.STAGE_FILES.values()])
    st = {s: json.loads((out / f).read_text()) for s, f in F.STAGE_FILES.items()}
    p1 = st["primary"]
    tab = p1["table"]
    assert tab["seeds"] == [F.derive(sd["final_primary"], r) for r in range(len(tab["opponents"]))]
    for k in ("walk_self_seller", "walk_self_buyer", "walk_opp_seller", "walk_opp_buyer", "deal_seller", "eff"):
        assert len(tab[k]) == len(tab["opponents"])                    # A1: walk rates beside deal rates
    m = p1["members"]
    assert p1["primary"]["estimate"] == pytest.approx(m["mock_ai_I"]["U_R2"] - m["mock_control"]["U_R2"])
    assert 0 < m["mock_ai_I"]["U_R2"] < 100 and 1 <= m["mock_ai_I"]["mean_agreement_round"] <= 5
    assert m["mock_ai_I"]["consistency"] == min(m["mock_ai_I"]["U_stratum"].values())
    assert set(p1["primary"]["weights"]) == set(an2.STRATA) and p1["decision"]["margin"] == 3.0
    lso = tab["leave_self_out"]
    assert lso == {"boulware": ["mockR2:C_R:boulware:1"]} and "boulware" not in m["boulware"]["clusters"]["C_R"]
    assert "boulware" in m["mock_ai_I"]["clusters"]["C_R"]
    t = F.Table(tab)
    design = F.load_inputs(ROOT, paths).design
    v = np.zeros(len(t.mi))
    v[t.mi["mock_ai_I"]], v[t.mi["mock_control"]] = 1, -1
    assert p1["primary"]["simulation_se"] == pytest.approx(an.simulation_se(F.opponent_weights(design), t.cov(), v, TINY.n_primary))
    f1 = st["family1"]
    holm = {r["class"]: r for r in f1["holm"]["contrasts"]}
    assert set(holm) == {"pocket", "theory", "tactics", "10% rule (L10)"}       # C*'s class (control) is excluded
    ten = f1["ten_percent_rule"]
    assert ten["T_star"] == "mock_pocket" and ten["label"] in F.TEN_LABELS.values()
    r = ten["ratio"]
    assert r["ci"][0] <= r["ratio"] <= r["ci"][1] and r["shape"].startswith("interval")
    ex = st["exploitability"]
    assert ex["targets"][:4] == ["mock_ai_I", "mock_control", "mock_ai_II", "mock_pocket"]
    assert set(ex["per_target"]) == set(F.parse_ranking_set(F.mock_ranking_set("tiny")).members)
    for nm, x in ex["per_target"].items():
        assert x["X"] == pytest.approx(x["U_R2"] - x["S_adv"]) and x["S_adv_no_tie"] is not None
    assert ex["frontier"] and st["learning"]["summary"]["I"]["last_minus_generation0"]["ci"][0] is not None
    pop = st["population"]
    assert len(pop["meta_matrix"]) == 8 and pop["nash"]["equilibria"] and len(pop["lowest_median_R2_opponents"]) == 10
    assert pop["hardest_clusters"][0]["mean"] <= pop["hardest_clusters"][-1]["mean"]
    s6 = st["sensitivity"]
    assert set(s6["leave_one_cluster_out"]) == set(an2.STRATA) and "delta_without_H" in s6 and "derivatives" in s6
    assert s6["islands"]["A_star_II"] == "mock_ai_II"
    assert "share points" in res["headline"] and "10% rule" in res["headline"]


def test_verify_checks_stage_files(tiny_run, monkeypatch):
    out, _, sd, paths = tiny_run
    monkeypatch.setattr(F, "protocol_fixed_commit", lambda root: None)
    real = F.verify_manifest1
    monkeypatch.setattr(F, "verify_manifest1", lambda *a, **k: real(*a, **{**k, "require_protocol": False}))
    rep = F.verify(ROOT, {**paths, "out": out})
    assert set(rep["stage_files"]) == set(F.STAGES) and rep["seeds"].startswith("not checked")


# -- crash inside stages 3 and 4, checkpoints, determinism ----------------------
def _crash_after(monkeypatch, stage_targets_before_crash):
    """Make the per-target map raise after ``k`` results of the next checkpointed stage that runs."""
    real = F1._map_unordered
    state = {"k": stage_targets_before_crash}

    def fake(fn, tasks, ctx, processes, consume, before_fork=None):
        if fn not in (F._oracle_task, F._learning_task) or state["k"] is None:
            return real(fn, tasks, ctx, processes, consume, before_fork)
        n = {"c": 0}

        def take(r):
            consume(r)
            n["c"] += 1
            if n["c"] == state["k"]:
                state["k"] = None
                raise RuntimeError("simulated crash inside the stage")
        return real(fn, tasks, ctx, processes, take, before_fork)
    monkeypatch.setattr(F1, "_map_unordered", fake)


@pytest.mark.parametrize("stage", ["exploitability", "learning"])
def test_resume_after_a_crash_inside_stage(tiny_run, monkeypatch, stage):
    out0, _, sd, _ = tiny_run
    work = _scratch()
    try:
        paths = _inputs(work, sd)
        kw = dict(root=ROOT, seeds=sd, budget=TINY, out_dir=work / "out", **KW)
        if stage == "learning":
            real = F.STAGE_FUNCS["learning"]
            ran = []

            def wrapped(run, prev):
                if not ran:
                    _crash_after(monkeypatch, 2)
                ran.append(1)
                return real(run, prev)
            monkeypatch.setitem(F.STAGE_FUNCS, "learning", wrapped)
        else:
            _crash_after(monkeypatch, 2)
        with pytest.raises(RuntimeError, match="simulated crash"):
            F.run_final2(paths, **kw)
        out = work / "out"
        ck = F._ckpt_path(out, stage)
        lines = ck.read_text().splitlines()
        assert len(lines) == 3 and not (out / F.STAGE_FILES[stage]).exists()          # header + 2 stored targets
        with open(ck, "a") as fh:
            fh.write('{"name": "torn')                                               # a torn last line
        F.run_final2(paths, resume=True, reason="test", **kw)
        log = (out / F.CRASH_LOG).read_text()
        assert f"First incomplete stage: {stage}" in log and "2 stored targets served" in log and "dropped" in log
        assert not ck.exists()
        for f in F.STAGE_FILES.values():
            assert _strip(json.loads((out0 / f).read_text())) == _strip(json.loads((out / f).read_text())), f
    finally:
        _remove(work)


def test_checkpoint_header_must_match(tiny_run, monkeypatch):
    out0, _, sd, paths = tiny_run
    work = _scratch()
    try:
        paths = _inputs(work, sd)
        _crash_after(monkeypatch, 1)
        kw = dict(root=ROOT, seeds=sd, budget=TINY, out_dir=work / "out", **KW)
        with pytest.raises(RuntimeError):
            F.run_final2(paths, **kw)
        ck = F._ckpt_path(work / "out", "exploitability")
        head = json.loads(ck.read_text().splitlines()[0])
        assert head["format"] == F.CHECKPOINT_FORMAT and head["targets"][0] == "mock_ai_I"
        txt = ck.read_text()
        ck.write_text(txt.replace('"stage":"exploitability"', '"stage":"other"', 1))
        with pytest.raises(F.FinalRefused, match="header does not match"):
            F.run_final2(paths, resume=True, **kw)
        ck.write_text(txt)
        bad = txt.splitlines()
        ck.write_text("\n".join([bad[0], "{not json", bad[1]]) + "\n")
        with pytest.raises(F.FinalRefused, match="corrupt"):
            F.run_final2(paths, resume=True, **kw)
    finally:
        _remove(work)


# -- adapters ------------------------------------------------------------------
def test_oracle_result_normalization_and_call(monkeypatch):
    flat = F._normalize_oracle({"s_adv": 41.0, "se": 0.1, "best": {"name": "x"}, "timings": {"t": 1}})
    assert flat["common"]["S_adv"] == 41.0 and flat["common"]["cstar"] == {"name": "x"} and flat["with_league"] is None
    two = F._normalize_oracle({"versions": {"i": {"S_adv": 40.0}, "ii": {"S_adv": 38.0}}, "timings": {}})
    assert two["common"]["S_adv"] == 40.0 and two["with_league"]["S_adv"] == 38.0
    with pytest.raises(ValueError, match="finite S_adv"):
        F._normalize_oracle({"common": {"S_adv": None}})
    got = {}
    mod = types.ModuleType("negotiation.oracle_lite")

    def run_target(spec, *, config, reeval_seed, league_attackers):
        got.update(spec=spec, reeval=reeval_seed, att=league_attackers)
        return {"common": {"S_adv": 1.0}, "with_league": {"S_adv": 0.5}}
    mod.run_target = run_target
    monkeypatch.setitem(sys.modules, "negotiation.oracle_lite", mod)
    r = F._call_oracle_lite("spec", config=F.E2, select_seed=1, reeval_seed=2, budget=TINY.oracle(), attackers=["a"])
    assert got == {"spec": "spec", "reeval": 2, "att": ["a"]} and r["with_league"]["S_adv"] == 0.5


def test_own_agent_attackers_are_excluded():
    from negotiation.baselines import boulware_spec, hardliner_spec, linear_spec
    from negotiation.parallel import fork_map
    specs = {"d": linear_spec("d"), "e": linear_spec("e")}
    att = [("agent1", hardliner_spec("att_own")), ("agent2", boulware_spec("att_other"))]
    ctx = dict(targets=["d", "e"], specs=specs, budget=TINY.oracle(), source="mock", select=1, reeval=2, attackers=att,
               authors={"d": "agent1", "e": None}, deadline=None, protected=set())
    r = fork_map(F._oracle_task, range(2), ctx, 1)
    assert r[0]["league_attackers"] == {"used": 1, "excluded_own_agent": 1}
    assert {a["name"] for a in r[0]["result"]["with_league"]["attackers"]} >= {"att_other"}
    assert "att_own" not in {a["name"] for a in r[0]["result"]["with_league"]["attackers"]}
    assert r[1]["league_attackers"] == {"used": 2, "excluded_own_agent": 0}
    assert r[0]["result"]["common"]["S_adv_no_tie"] is not None


def test_pools2_adapter(monkeypatch):
    from negotiation.baselines import linear_spec
    mod = types.ModuleType("negotiation.pools2")
    mod.load_pool = lambda name: [("C_R", "steady", linear_spec("steady_1")),
                                  types.SimpleNamespace(stratum="H_R", cluster="bike-hi", spec=linear_spec("h"))]
    monkeypatch.setitem(sys.modules, "negotiation.pools2", mod)
    F.f2_pool.cache_clear()
    try:
        pool = F.f2_pool("pools2", "tiny")
        assert [(s, c, sp.name) for s, c, sp in pool] == [("C_R", "steady", "steady_1"), ("H_R", "bike-hi", "h")]
        assert F.f2_member_spec("h", "pools2", "tiny").name == "h"
    finally:
        F.f2_pool.cache_clear()


def test_ratio_interval_inverts_the_l10_test(tiny_run):
    out, _, _, paths = tiny_run
    t = F.Table(json.loads((out / F.STAGE_FILES["primary"]).read_text())["table"])
    design = F.load_inputs(ROOT, paths).design
    r = F.ratio_interval(t, "mock_ai_I", "mock_pocket", design)
    for b, cens in zip(r["ci"], (r["censored"]["lower"], r["censored"]["upper"])):
        if not cens:
            c = an.stratified_contrast(F._sorted_x(F._lin_clusters(t, "mock_ai_I", "mock_pocket", design, 1 + b)),
                                       weights=F.WEIGHTS, margin=F.MARGIN)
            assert abs(c["estimate"]) / c["se"] == pytest.approx(float(an.t_ppf(0.975, c["df"])), rel=1e-6)


def test_oracle_deadline_skips_only_unprotected_targets(tiny_run):
    out0, _, sd, _ = tiny_run
    work = _scratch()
    try:
        paths = _inputs(work, sd)
        F.run_final2(paths, root=ROOT, seeds=sd, budget=TINY, out_dir=work / "out", oracle_deadline="2000-01-01T00:00:00+00:00",
                     **KW)
        ex = json.loads((work / "out" / F.STAGE_FILES["exploitability"]).read_text())["per_target"]
        rs = F.parse_ranking_set(F.mock_ranking_set("tiny"))
        skipped = {nm for nm, v in ex.items() if v.get("not_run")}
        assert skipped == set(rs.members) - set(F.protected_targets(rs)) and "mock_ai_I_distilled" in skipped
    finally:
        _remove(work)


def test_dry_run_cli_refuses_production_locations(tmp_path):
    for where in ("iter2/final2", "iter2/freeze/x", "iter2/heldout", "final", ".sealed/x"):
        with pytest.raises(SystemExit, match="dry run refused"):
            F.main(["dry-run", "--work", where])
    with pytest.raises(SystemExit, match="dry run refused"):
        F.main(["dry-run", "--work", str(tmp_path / "w"), "--seeds", ".sealed/iter2/seeds.json"])
