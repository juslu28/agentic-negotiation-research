"""Tests of negotiation.final (protocol 8 step 8): seed accessors, manifests (a mismatch aborts and
names the file), the guard (refuses a second run, never overwrites, resume skips completed stages),
the evaluation (common random numbers per opponent, invalid play refused), the mock R built from F,
and a dry run end to end on a tiny mock R (deterministic across a crash and resume)."""
import copy
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import numpy as np
import pytest

from negotiation import analysis as an
from negotiation import discovery_config as dc
from negotiation import final as F
from negotiation.core import Strategy, StrategySpec
from negotiation.engine import InvalidPlay
from negotiation.seeds import FINAL_KEYS, KEYS, Seeds, derive
from negotiation.strategy_utils import make_actions

ROOT = Path(__file__).resolve().parents[1]
TINY = F.dry_run_budget(30, oracle_whitebox=False, checks=False)
PROTOCOL_COMMIT = "4adad52eb21900f07d3a537393ed753766aa9157"


def seed_dict(base: int = 1) -> dict:
    rng = np.random.default_rng(base)

    def draw(n):
        return int(rng.integers(1, 2 ** 31)) if n is None else [int(x) for x in rng.integers(1, 2 ** 31, size=n)]
    d = {k: draw(n) for k, n in KEYS.items()}
    d.update({k: draw(n) for k, n in FINAL_KEYS.items()})
    return d


def _scratch() -> Path:
    """A scratch folder inside the repository (manifest paths are repository-relative)."""
    d = ROOT / "tmp" / f"pytest_final_{uuid.uuid4().hex[:10]}"
    d.mkdir(parents=True)
    return d


def _remove(d: Path) -> None:
    shutil.rmtree(d, ignore_errors=True)
    try:
        (ROOT / "tmp").rmdir()          # only if empty (it was created for the test)
    except OSError:
        pass


@pytest.fixture
def workdir():
    d = _scratch()
    yield d
    _remove(d)


@pytest.fixture
def mock_inputs(workdir):
    seeds = Seeds(seed_dict(7))
    paths = F.write_mock_inputs(ROOT, workdir / "inputs", seeds, "tiny")
    return paths, seeds, workdir


# ---------------------------------------------------------------------------
# Seeds
# ---------------------------------------------------------------------------
def test_seed_accessors():
    d = seed_dict()
    s = Seeds(d)
    assert s.has_final_keys()
    assert s.final_opponent("E0", 3) == derive(d["final_E0"], 3)
    assert s.final_opponent("S2", 0) == derive(d["final_S2"], 0)
    assert s.power_projection == derive(d["bootstrap"], 1) and s.skew_projection == derive(d["bootstrap"], 2)
    assert s.oracle == d["oracle_runs"][0] and s.oracle_runs(2) == d["oracle_runs"][2]
    assert (s.x200, s.dirichlet, s.oracle_reeval, s.heldout_fit, s.bootstrap) == (
        d["x200"], d["dirichlet"], d["oracle_reeval"], d["heldout_fit"], d["bootstrap"])
    old = Seeds({k: d[k] for k in KEYS})          # files without the final keys still load
    assert not old.has_final_keys()
    with pytest.raises(KeyError):
        old.final("E0")
    with pytest.raises(ValueError):
        Seeds({**d, "oracle_runs": [1, 2]})
    with pytest.raises(ValueError):
        s.final("S4")
    assert F.seeds_digest(Seeds(dict(d, final_S3=d["final_S3"] + 1))) != F.seeds_digest(s)
    assert F.seeds_digest(Seeds(dict(d, selection_S=d["selection_S"] + 1))) != F.seeds_digest(s)


def test_add_final_test_keys(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({k: seed_dict()[k] for k in KEYS}))
    assert F.add_final_test_keys(p) == list(FINAL_KEYS)
    assert Seeds(json.loads(p.read_text())).has_final_keys()
    assert F.add_final_test_keys(p) == []


# ---------------------------------------------------------------------------
# Writing, git
# ---------------------------------------------------------------------------
def test_write_new_never_overwrites(tmp_path):
    p = F.write_new(tmp_path / "a.json", "one")
    with pytest.raises(FileExistsError):
        F.write_new(p, "two")
    assert p.read_text() == "one"
    assert not list(tmp_path.glob(F.PARTIAL_PREFIX + "*"))


def test_production_git_commits_and_pushes(tmp_path):
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.com")

    def git(*a, cwd=repo):
        return subprocess.run(["git", *a], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout

    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    repo.mkdir()
    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", str(remote))
    (repo / "x.txt").write_text("x")
    git("add", "x.txt")
    git("commit", "-q", "-m", "init")
    git("push", "-q", "-u", "origin", "main")
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        ops = F.production_git(repo)
        (repo / "final").mkdir()
        f = F.write_new(repo / "final" / "started.json", "{}")
        ops([f], "Final evaluation: started")
        ops([f], "again: nothing to commit, push only")          # a resume after a crash
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    log = git("log", "--oneline", "main", cwd=remote)
    assert "Final evaluation: started" in log and "nothing to commit" not in log


# ---------------------------------------------------------------------------
# Mock R and ranking set
# ---------------------------------------------------------------------------
def test_mock_r_is_built_from_f():
    full = F.mock_r_members("full")
    f_names = set(F._f_by_name())
    assert all(m["mock_source"] in f_names for m in full)
    design, _, _ = F.parse_manifest_r({"format": F.FORMAT_MANIFEST_R, "members": full})
    sizes = F.realized_sizes(design)
    assert len(sizes[an.H_R]) == 12
    assert sizes[an.A_R] == [4, 4, 4, 1] and sizes[an.L_R] == [2, 2, 2, 2, 1]
    cells = {}
    for m in full:
        if m["stratum"] == an.H_R:
            cells.setdefault(m["cluster"], {})[m["variant"]] = m["mock_source"]
    assert all(set(v) == {"A", "B", "K"} for v in cells.values())
    assert cells["bike-hi"] == {"A": "human-bike-hi", "B": "human-B-bike-hi", "K": "human-B-bike-lo"}
    rs = F.parse_ranking_set(F.mock_ranking_set("full"))
    assert rs.A_star == "mock_w1_a" and rs.class_of(rs.C_star) == "a"
    targets = rs.oracle_targets()
    assert "mock_w1_a_H1" not in targets and "mock_w1_a_accept_ir" in targets and "human-pooled-A" in targets
    assert rs.ablation("H2") == (None, "MOCK: no separate end-game component")


def test_human_profile_spec_factory():
    s = F.human_profile_spec("data/models/human_dev_profiles.json", "bike-hi", "B")
    assert s.name == "human-B-bike-hi" and s.meta["variant"] == "B"
    e = F._norm({"kind": "factory", "module": "negotiation.final", "qualname": "human_profile_spec",
                 "kwargs": {"path": "data/models/human_dev_profiles.json", "profile": "car-lo"}}, "hr-car-lo-A",
                "heldout-H_R", ROOT)
    assert F.entry_spec(e).name == "hr-car-lo-A"
    with pytest.raises(KeyError):
        F.human_profile_spec("data/models/human_dev_profiles.json", "boat-hi")


def test_ranking_set_validation():
    good = F.mock_ranking_set("tiny")
    F.parse_ranking_set(good)

    def bad(fn, match):
        d = copy.deepcopy(good)
        fn(d)
        with pytest.raises(ValueError, match=match):
            F.parse_ranking_set(d)

    bad(lambda d: d["roles"].__setitem__("A_star", "nobody"), "A_star")
    bad(lambda d: d["roles"]["comparator_classes"].__setitem__("a", []), "C\\* must belong")
    bad(lambda d: d["members"].append({"name": "orphan", "entry": {"kind": "parametric", "params": {}}}),
        "without a role")
    bad(lambda d: d["members"].append(dict(d["members"][0])), "duplicate")
    bad(lambda d: d["roles"]["comparator_classes"].__setitem__("f", ["hardliner"]), "unknown comparator class")
    bad(lambda d: d.__setitem__("format", "v0"), "format")
    bad(lambda d: d["candidates"]["ai"].append({"name": "ghost", "author": "w2", "S": 1.0}), "no entry")
    bad(lambda d: d["roles"]["ablations"].__setitem__("H2", {"why": "x"}), "not_applicable")


# ---------------------------------------------------------------------------
# Manifests: verification; a mismatch aborts before anything runs and names the file
# ---------------------------------------------------------------------------
def test_manifests_verify(mock_inputs):
    paths, seeds, _ = mock_inputs
    inp = F.load_inputs(ROOT, paths)
    assert F.verify_manifest1(inp.manifest1, inp, seeds)["files"] > 40
    assert F.verify_manifest2(inp.manifest2, inp)["files"] == 1
    m1 = inp.manifest1
    assert m1["margin"] == 0.5 and m1["protocol_fixed_commit"] == PROTOCOL_COMMIT
    for f in F.CODE_FILES + ("data/models/human_dev_profiles.json", "src/negotiation/engine.py"):
        assert f in m1["files"]
    assert F._rel(paths["ranking_set"], ROOT) in m1["files"]


def _edit_json(path, fn):
    d = json.loads(Path(path).read_text())
    fn(d)
    Path(path).write_text(json.dumps(d))


def test_manifest_mismatch_aborts_naming_the_file(mock_inputs):
    paths, seeds, work = mock_inputs
    out = work / "out"

    def run(s=seeds):
        return F.run_final(paths, root=ROOT, seeds=s, budget=TINY, out_dir=out)

    def expect(match, s=seeds):
        with pytest.raises(F.ManifestError, match=match):
            run(s)
        assert not out.exists()                                      # nothing ran, nothing was written

    m1, mr, rsf = Path(paths["manifest1"]), Path(paths["manifest_r"]), Path(paths["ranking_set"])
    orig = {p: p.read_text() for p in (m1, mr, rsf)}
    mr.write_text(orig[mr].replace('"dropped": []', '"dropped": [], "edited": true'))   # an R file changed
    expect(r"Manifest 2: .*heldout/manifest_r.json does not match")
    mr.write_text(orig[mr])
    _edit_json(rsf, lambda d: d["members"][0].__setitem__("S", 9.9))                    # the ranking set changed
    expect(r"Manifest 1: .*ranking_set.json does not match")
    rsf.write_text(orig[rsf])
    _edit_json(m1, lambda d: d["files"].__setitem__("src/negotiation/final.py", "0" * 64))
    expect(r"Manifest 1: src/negotiation/final.py does not match")
    m1.write_text(orig[m1])
    _edit_json(m1, lambda d: d["files"].pop("src/negotiation/analysis.py"))
    expect(r"Manifest 1: src/negotiation/analysis.py is not hashed")
    m1.write_text(orig[m1])
    _edit_json(m1, lambda d: d["files"].__setitem__("src/negotiation/ghost.py", "0" * 64))
    expect(r"Manifest 1: src/negotiation/ghost.py is listed but missing")
    m1.write_text(orig[m1])
    _edit_json(m1, lambda d: d.__setitem__("margin", 0.6))
    expect("margin")
    m1.write_text(orig[m1])
    _edit_json(m1, lambda d: d.__setitem__("protocol_fixed_commit", "0" * 40))
    expect("protocol commit")
    m1.write_text(orig[m1])
    expect("does not match the hashed seeds", s=Seeds(seed_dict(8)))
    with pytest.raises(F.FinalRefused, match="final-evaluation keys"):
        run(Seeds({k: seed_dict()[k] for k in KEYS}))


# ---------------------------------------------------------------------------
# Guard (stage functions replaced by cheap fakes)
# ---------------------------------------------------------------------------
def _fake_stages(monkeypatch, calls, fail_at=None):
    def make(name):
        def fn(run, prev):
            calls.append(name)
            if name == fail_at:
                raise RuntimeError(f"simulated crash in {name}")
            return {"stage": name, "seen": sorted(prev)}
        return fn
    monkeypatch.setattr(F, "STAGE_FUNCS", {s: make(s) for s in F.STAGES})
    monkeypatch.setattr(F, "assemble_results", lambda run, stages, started, out: {"stages": sorted(stages)})
    monkeypatch.setattr(F, "summary_md", lambda res: "fake\n")


def test_guard_refuses_a_second_run_and_never_overwrites(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    calls, gitlog = [], []
    _fake_stages(monkeypatch, calls)
    out = work / "out"
    kw = dict(root=ROOT, seeds=seeds, budget=TINY, out_dir=out,
              git=lambda ps, msg: gitlog.append(([Path(p).name for p in ps], msg)))
    F.run_final(paths, **kw)
    assert calls == list(F.STAGES)
    assert [g[0] for g in gitlog] == [[F.STARTED]] + [[F.STAGE_FILES[s]] for s in F.STAGES] + [[F.SUMMARY, F.RESULTS]]
    assert gitlog[0][1].startswith("Final evaluation: started")
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    for resume in (False, True):
        with pytest.raises(F.FinalRefused, match="already run"):
            F.run_final(paths, resume=resume, **kw)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert calls == list(F.STAGES)
    assert len(gitlog) == len(F.STAGES) + 2


def test_resume_skips_completed_stages_and_logs_the_crash(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    out = work / "out"
    calls = []
    _fake_stages(monkeypatch, calls, fail_at="family2")
    kw = dict(root=ROOT, seeds=seeds, budget=TINY, out_dir=out)
    with pytest.raises(RuntimeError, match="simulated crash"):
        F.run_final(paths, **kw)
    assert calls == ["primary", "family1", "family2"]
    assert (out / F.STAGE_FILES["family1"]).exists() and not (out / F.STAGE_FILES["family2"]).exists()
    kept = {s: (out / F.STAGE_FILES[s]).read_bytes() for s in ("primary", "family1")}
    with pytest.raises(F.FinalRefused, match="has started"):
        F.run_final(paths, **kw)                                    # a fresh start is refused
    (out / (F.PARTIAL_PREFIX + "stale.tmp")).write_text("partial")
    calls.clear()
    gitlog = []
    _fake_stages(monkeypatch, calls)
    F.run_final(paths, resume=True, reason="simulated crash", git=lambda ps, m: gitlog.append(
        ([Path(p).name for p in ps], m)), **kw)
    assert calls == ["family2", "sensitivity", "oracle", "x200"]    # completed stages are never recomputed
    assert {s: (out / F.STAGE_FILES[s]).read_bytes() for s in kept} == kept
    log = (out / F.CRASH_LOG).read_text()
    assert "First incomplete stage: family2" in log and "Reason: simulated crash" in log and "stale.tmp" in log
    assert not (out / (F.PARTIAL_PREFIX + "stale.tmp")).exists()
    assert json.loads((out / F.STAGE_FILES["family2"]).read_text())["seen"] == ["family1", "primary"]
    assert gitlog[0][0] == [F.STARTED, F.STAGE_FILES["primary"], F.STAGE_FILES["family1"], F.CRASH_LOG]
    assert "resume at stage family2" in gitlog[0][1]


def test_resume_requires_the_same_seeds_budget_and_inputs(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    out = work / "out"
    calls = []
    _fake_stages(monkeypatch, calls, fail_at="family1")
    kw = dict(root=ROOT, out_dir=out)
    with pytest.raises(RuntimeError):
        F.run_final(paths, seeds=seeds, budget=TINY, **kw)
    with pytest.raises(F.FinalRefused, match="budget"):
        F.run_final(paths, seeds=seeds, budget=F.dry_run_budget(31, False, False), resume=True, **kw)
    with pytest.raises(F.ManifestError, match="hashed seeds"):
        F.run_final(paths, seeds=Seeds(seed_dict(9)), budget=TINY, resume=True, **kw)
    _edit_json(paths["manifest1"], lambda d: d.__setitem__("note", "regenerated after a code fix"))
    with pytest.raises(F.FinalRefused, match="deviation"):
        F.run_final(paths, seeds=seeds, budget=TINY, resume=True, **kw)
    _fake_stages(monkeypatch, calls)
    F.run_final(paths, seeds=seeds, budget=TINY, resume=True, deviation="Deviation 99 (test)", **kw)
    log = (out / F.CRASH_LOG).read_text()
    assert "Deviation accepted: Deviation 99 (test)" in log and "inputs" in log
    assert (out / F.RESULTS).exists()


def test_resume_needs_a_started_run_and_a_stage_prefix(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    out = work / "out"
    kw = dict(root=ROOT, seeds=seeds, budget=TINY, out_dir=out)
    with pytest.raises(F.FinalRefused, match="nothing to resume"):
        F.run_final(paths, resume=True, **kw)
    calls = []
    _fake_stages(monkeypatch, calls, fail_at="primary")
    with pytest.raises(RuntimeError):
        F.run_final(paths, **kw)
    F.write_new(out / F.STAGE_FILES["family2"], "{}")
    with pytest.raises(F.FinalRefused, match="not a prefix"):
        F.run_final(paths, resume=True, **kw)


def test_dry_run_cli_refuses_production_locations(monkeypatch, tmp_path):
    for where in ("final", "final/x", "freeze", "heldout/y"):
        with pytest.raises(SystemExit, match="dry run refused"):
            F.main(["dry-run", "--work", where])
    sf = tmp_path / "prod.json"
    sf.write_text("{}")
    monkeypatch.setenv("NEGOTIATION_SEEDS", str(sf))
    with pytest.raises(SystemExit, match="production file"):
        F.main(["dry-run", "--work", str(tmp_path / "w"), "--seeds", str(sf)])


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
class _Invalid(Strategy):
    """Offers a price below the price range: every action is invalid."""

    def act(self, obs):
        return make_actions(np.full(self.n, -5, np.int64))


def test_evaluate_common_random_numbers_and_invalid_play():
    by = F._f_by_name()
    a, b = by["boulware"], by["theory_AGD"]
    opps = [by["hardliner"], by["human-bike-hi"]]
    cfg, seeds = dc.e0_config(), [11, 12]
    t2 = F.evaluate([a, b], opps, config=cfg, n=50, seeds=seeds)
    t1 = F.evaluate([b], opps, config=cfg, n=50, seeds=seeds)
    assert [row[1] for row in t2["u"]] == [row[0] for row in t1["u"]]     # a member's values ignore the others
    assert t2["seeds"] == seeds and t2["members"] == ["boulware", "theory_AGD"]
    tt = F.evaluate([a, a], opps, config=cfg, n=50, seeds=seeds)
    for row, cov in zip(tt["u"], tt["cov"]):
        assert row[0] == row[1] and cov[0][0] == pytest.approx(cov[0][1])
    t3 = F.evaluate([a], opps, config=cfg, n=50, seeds=[11, 13])
    assert t3["u"][0][0] == t2["u"][0][0] and t3["u"][1][0] != t2["u"][1][0]   # own seed per opponent
    bad = StrategySpec("bad", _Invalid)
    with pytest.raises(InvalidPlay, match="'bad'"):
        F.evaluate([a, bad], opps, config=cfg, n=20, seeds=seeds)
    r = F.evaluate([a], [bad], config=cfg, n=20, seeds=[5])               # an R member's violations are recorded
    assert r["r_member_violations"] and r["r_member_violations"][0]["opponent"] == "bad"


def _oracle_defect(mp, target="hardliner"):
    """Make O_B raise for one target, as the fixed oracle code does for some delegates."""
    from negotiation import oracle as O
    real = O.final_oracle

    def fake(spec, **kw):
        if spec.name == target:
            raise KeyError("comp_kind")
        return real(spec, **kw)
    mp.setattr(O, "final_oracle", fake)


def test_oracle_task_records_a_failing_target(monkeypatch):
    from negotiation.baselines import hardliner_spec, linear_spec
    from negotiation.parallel import fork_map
    _oracle_defect(monkeypatch)
    specs = {"hardliner": hardliner_spec(), "linear": linear_spec()}
    res = fork_map(F._oracle_task, range(2), dict(targets=list(specs), specs=specs, budget=TINY, seed=5), 1)
    assert res[0]["failed"] and res[0]["error"].startswith("KeyError('comp_kind')")
    assert res[1]["failed"] is False and res[1]["summary"]["attackers"]["best"]["S_adv"] is not None
    out = {"errors": {}}

    def oom():
        raise MemoryError
    with pytest.raises(MemoryError):
        F._guarded(out, "x", oom)                                   # not deterministic: stops the run


# ---------------------------------------------------------------------------
# Dry run end to end (tiny mock R, tiny n): real stages, deterministic across a crash and resume.
# O_B raises for one target (hardliner), as the fixed oracle code does for never-trade.
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def tiny_run():
    work = _scratch()
    seeds = Seeds(seed_dict(3))
    paths = F.write_mock_inputs(ROOT, work / "inputs", seeds, "tiny")
    with pytest.MonkeyPatch.context() as mp:
        _oracle_defect(mp)
        res = F.run_final(paths, root=ROOT, seeds=seeds, budget=TINY, out_dir=work / "out")
    yield work / "out", res, seeds, paths
    _remove(work)


def _strip(x):
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k not in ("meta", "timings")}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


def test_dry_run_end_to_end(tiny_run):
    out, res, seeds, paths = tiny_run
    assert sorted(p.name for p in out.iterdir()) == sorted([F.STARTED, F.RESULTS, F.SUMMARY, *F.STAGE_FILES.values()])
    st = {s: json.loads((out / f).read_text()) for s, f in F.STAGE_FILES.items()}
    p1 = st["primary"]
    assert json.loads((out / F.STARTED).read_text())["mode"] == "dry-run"
    assert p1["table_E0"]["seeds"] == [derive(seeds.final("E0"), r) for r in range(17)]
    assert p1["decision"]["verdict"] in ("Superior", "no meaningful advantage", "inconclusive")
    assert p1["design"]["strata"][an.H_R]["underpowered"] is True
    pr = p1["primary"]
    assert pr["weights"] == pytest.approx({an.H_R: 1 / 3, an.A_R: 1 / 3, an.L_R: 1 / 3})
    m = p1["members"]
    assert pr["estimate"] == pytest.approx(m["mock_w1_a"]["U_R"] - m["mock_ctrl_1"]["U_R"])
    # the simulation SE footnote equals the stored per-opponent covariances
    t = F.Table(p1["table_E0"])
    a = np.zeros(len(t.mi))
    a[t.mi["mock_w1_a"]], a[t.mi["mock_ctrl_1"]] = 1, -1
    design = F.load_inputs(ROOT, paths).design
    assert pr["simulation_se"] == pytest.approx(an.simulation_se(an.opponent_weights(design), t.cov(), a, TINY.n_e0))
    assert {r["name"] for r in st["family1"]["holm"]["contrasts"]} == {"mock_tuned_static", "theory_PP"}
    assert {r["ablation"] for r in st["family2"]["holm"]["contrasts"]} == {"H1", "H3"}
    assert set(st["family2"]["not_applicable"]) == {"H2"}
    s4 = st["sensitivity"]
    assert s4["method_level"]["n_seeds"] == 2 and set(s4["environments"]) == {"S1", "S2", "S3"}
    assert "ratio_to_2x_E0" in s4["environments"]["S3"]
    assert s4["A_star_without_violators"]["name"] == "mock_w2_x"
    assert s4["carried_by"]["checked"] == (p1["decision"]["verdict"] == "Superior")
    assert set(st["oracle"]["per_target"]) == set(F.parse_ranking_set(F.mock_ranking_set("tiny")).oracle_targets())
    assert set(st["oracle"]["failures"]) == {"hardliner"} and res["S_adv"]["hardliner"] is None
    assert "hardliner" not in st["oracle"]["frontier"] and "O_B failed" in (out / F.SUMMARY).read_text()
    for nm, v in st["oracle"]["per_target"].items():
        if nm != "hardliner":
            assert v["X"] == pytest.approx(v["U_R"] - v["S_adv"])
    assert st["x200"]["label"] == F.X200_LABEL and set(st["x200"]["per_target"]) == set(st["oracle"]["per_target"])
    assert "Delta_clean" in res["headline"] and res["verdict"]["label"] in res["headline"]


def test_dry_run_is_deterministic_across_a_crash_and_resume(tiny_run, monkeypatch):
    out0, _, seeds, _ = tiny_run
    work = _scratch()
    try:
        paths = F.write_mock_inputs(ROOT, work / "inputs", seeds, "tiny")
        real = F.STAGE_FUNCS["sensitivity"]
        _oracle_defect(monkeypatch)

        def crash(run, prev):
            raise RuntimeError("simulated crash in the sensitivity stage")
        monkeypatch.setitem(F.STAGE_FUNCS, "sensitivity", crash)
        kw = dict(root=ROOT, seeds=seeds, budget=TINY, out_dir=work / "out")
        with pytest.raises(RuntimeError, match="simulated crash"):
            F.run_final(paths, **kw)
        monkeypatch.setitem(F.STAGE_FUNCS, "sensitivity", real)
        F.run_final(paths, resume=True, reason="test", **kw)
        for f in F.STAGE_FILES.values():
            a = json.loads((out0 / f).read_text())
            b = json.loads((work / "out" / f).read_text())
            assert _strip(a) == _strip(b), f
    finally:
        _remove(work)


def test_checkpoint_keeps_finished_targets_across_a_crash_in_stage5(tiny_run, monkeypatch):
    """Deviation 10: a crash inside stage 5 keeps the finished targets (A* and C* run first); a torn last line
    is dropped; a second crash after one more target keeps it too; each resume runs only the missing targets
    and logs the served ones; every stage file equals the uninterrupted run's."""
    out0, _, seeds, _ = tiny_run
    work = _scratch()
    try:
        paths = F.write_mock_inputs(ROOT, work / "inputs", seeds, "tiny")
        _oracle_defect(monkeypatch)
        real_map, ran = F._map_unordered, []
        crash_after = {1: 2, 2: 1}                  # oracle call -> crash after this many fresh targets

        def crashing(fn, tasks, ctx, processes, consume, before_fork=None):
            tasks = list(tasks)
            if fn is F._oracle_task:
                ran.append([ctx["targets"][i] for i in tasks])
                k, limit = [0], crash_after.get(len(ran))

                def c(r):
                    consume(r)
                    k[0] += 1
                    if limit and k[0] == limit:
                        raise RuntimeError(f"simulated crash in oracle call {len(ran)}")
                return real_map(fn, tasks, ctx, processes, c, before_fork=before_fork)
            return real_map(fn, tasks, ctx, processes, consume, before_fork=before_fork)
        monkeypatch.setattr(F, "_map_unordered", crashing)
        kw = dict(root=ROOT, seeds=seeds, budget=TINY, out_dir=work / "out")
        with pytest.raises(RuntimeError, match="simulated crash in oracle call 1"):
            F.run_final(paths, **kw)
        ck = F._checkpoint_path(work / "out", "oracle")
        lines = ck.read_text().splitlines()
        rs = F.parse_ranking_set(F.mock_ranking_set("tiny"))
        assert [json.loads(x)["name"] for x in lines[1:]] == [rs.A_star, rs.C_star]
        with open(ck, "a") as fh:
            fh.write(lines[1][: len(lines[1]) // 2])                  # a torn last line (crash mid-write)
        with pytest.raises(RuntimeError, match="simulated crash in oracle call 2"):
            F.run_final(paths, resume=True, reason="test", **kw)
        rest = [nm for nm in rs.oracle_targets() if nm not in (rs.A_star, rs.C_star)]
        assert ran[1] == rest
        stored = [json.loads(x)["name"] for x in ck.read_text().splitlines()[1:]]
        assert stored == [rs.A_star, rs.C_star, rest[0]]
        F.run_final(paths, resume=True, reason="test", **kw)
        assert ran[2] == rest[1:]
        log = (work / "out" / F.CRASH_LOG).read_text()
        assert log.count("stage5_oracle.targets.jsonl (Deviation 10)") == 2 and "torn or unreadable" in log
        assert not ck.exists() and not F._checkpoint_path(work / "out", "x200").exists()
        for f in F.STAGE_FILES.values():
            a = json.loads((out0 / f).read_text())
            b = json.loads((work / "out" / f).read_text())
            assert _strip(a) == _strip(b), f
        raw = json.loads((work / "out" / F.STAGE_FILES["oracle"]).read_text())["raw"]
        h = __import__("hashlib").sha256(json.dumps(raw[rs.A_star], separators=(",", ":")).encode()).hexdigest()
        assert f"{rs.A_star} ({h[:16]})" in log                     # the crash log pins the served lines
    finally:
        _remove(work)


def test_checkpoint_loading_rules(tmp_path):
    p = tmp_path / "stage5_oracle.targets.jsonl"
    head = {"format": F.CHECKPOINT_FORMAT, "stage": "oracle", "seeds_digest": "d", "budget": {"n": 1},
            "code_digest": "c", "targets": ["a", "b", "c"]}
    hl = json.dumps(head, separators=(",", ":"), sort_keys=True)
    p.write_text("")                                                   # empty: treated as absent
    assert F._load_checkpoint(p, head) == {} and p.read_text() == hl + "\n"
    a, b = json.dumps({"name": "a", "v": 1}), json.dumps({"name": "b", "v": 2})
    p.write_text(hl + "\n" + a + "\n" + b[:7])                         # torn tail: dropped, file rewritten
    assert F._load_checkpoint(p, head) == {"a": {"name": "a", "v": 1}}
    assert p.read_text() == hl + "\n" + a + "\n"
    with open(p, "a") as fh:
        fh.write(b + "\n")
    assert set(F._load_checkpoint(p, head)) == {"a", "b"}
    p.write_text(hl + "\n" + a + "\n" + "{corrupt" + "\n")             # unreadable LAST line: dropped
    assert F._load_checkpoint(p, head) == {"a": {"name": "a", "v": 1}} and p.read_text() == hl + "\n" + a + "\n"
    for bad, msg in (("{corrupt", "corrupt"), ("123", "corrupt"), (json.dumps({"name": "zz"}), "not a target"),
                     (json.dumps({"name": "a", "v": 9}), "stored twice")):
        p.write_text(hl + "\n" + a + "\n" + bad + "\n" + b + "\n")
        with pytest.raises(F.FinalRefused, match=msg):
            F._load_checkpoint(p, head)
    p.write_text(hl + "\n" + a + "\n" + json.dumps({"name": "a", "v": 1, "timings": {"t": 5}}) + "\n")
    assert F._load_checkpoint(p, head) == {"a": {"name": "a", "v": 1}}  # a duplicate equal apart from timings
    for k in ("code_digest", "seeds_digest", "targets"):
        with pytest.raises(F.FinalRefused, match="header"):
            F._load_checkpoint(p, {**head, k: "other"})


def _slow_task(t):
    import time as _t
    _t.sleep({0: 1.5}.get(t, 0.05))
    if t == 3 and F.context().get("kill"):
        os.kill(os.getpid(), 9)                                        # a worker killed mid-task (OOM)
    return {"name": f"t{t}", "ctx": F.context().get("tag")}


def test_map_unordered_takes_results_in_completion_order_and_fails_fast():
    import time as _t
    got = []
    F._map_unordered(_slow_task, range(5), {"tag": "x"}, 2, got.append)
    assert [g["name"] for g in got][-1] == "t0" and {g["ctx"] for g in got} == {"x"}   # the slow one last
    got = []
    t0 = _t.time()
    with pytest.raises(RuntimeError, match="died without a result"):
        F._map_unordered(_slow_task, range(5), {"kill": True}, 2, got.append)
    names = [g["name"] for g in got]
    assert _t.time() - t0 < 30 and {"t0", "t1"} <= set(names)      # no hang; running tasks drained and kept
    got = []
    with pytest.raises(RuntimeError, match="consumer"):
        def bad(r):
            got.append(r)
            raise RuntimeError("consumer failed")
        F._map_unordered(_slow_task, range(5), {}, 2, bad)
    assert len(got) == 1
    got = []
    F._map_unordered(_slow_task, [2, 1], {}, 1, got.append)              # one process at a time: task order
    assert [g["name"] for g in got] == ["t2", "t1"]

    def changed():
        raise F.ManifestError("a hashed file changed")
    got = []
    with pytest.raises(F.ManifestError):
        F._map_unordered(_slow_task, range(3), {}, 2, got.append, before_fork=changed)
    assert got == []


def test_lock_output_admits_one_holder(tmp_path):
    fd = F._lock_output(tmp_path)
    try:
        with pytest.raises(F.FinalRefused, match="locked"):
            F._lock_output(tmp_path)
    finally:
        os.close(fd)
    os.close(F._lock_output(tmp_path))
    assert F._lock_output(tmp_path / "missing") is None


def test_oracle_and_x200_results_do_not_depend_on_order_or_process():
    """Deviation 10 runs A* and C* first, in fresh processes: a target's result must not depend on either."""
    from negotiation.baselines import boulware_spec, conceder_spec, hardliner_spec, linear_spec
    specs = {s.name: s for s in (hardliner_spec(), linear_spec(), boulware_spec(), conceder_spec())}
    names = list(specs)
    for task, seed in ((F._oracle_task, 5), (F._x200_task, 6)):
        runs = []
        for order, procs in ((range(4), 1), ([3, 1, 0, 2], 2), ([2, 0, 3, 1], 3)):
            got = {}
            F._map_unordered(task, order, dict(targets=names, specs=specs, budget=TINY, seed=seed), procs,
                             lambda r: got.__setitem__(r["name"], json.loads(json.dumps(F._clean(r)))))
            runs.append({k: _strip(v) for k, v in got.items()})
        assert runs[0] == runs[1] == runs[2], task.__name__


# ---------------------------------------------------------------------------
# Pre-flight before the started marker (M2), amendments (M1), crash-window fixes (minor findings)
# ---------------------------------------------------------------------------
def test_preflight_runs_before_the_marker_and_is_recorded(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    out, order = work / "out", []
    _fake_stages(monkeypatch, [])

    def git(ps, msg):
        order.append(("commit", [Path(p).name for p in ps]))
    git.preflight = lambda: order.append(("push-dry-run",)) or {"push_dry_run": "ok"}
    F.run_final(paths, root=ROOT, seeds=seeds, budget=TINY, out_dir=out, git=git)
    assert order[0] == ("push-dry-run",) and order[1] == ("commit", [F.STARTED])
    pf = json.loads((out / F.STARTED).read_text())["preflight"]
    assert pf["git"] == {"push_dry_run": "ok"} and pf["screen"]["passed"] is True
    assert set(pf["screen"]["environments"]) == {"E0", "S1", "S2", "S3"}
    assert pf["screen"]["seed"] == F.PREFLIGHT_SEED
    assert F.PREFLIGHT_SEED not in seeds.final_values().values()


def test_preflight_failures_leave_no_marker(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    _fake_stages(monkeypatch, [])
    out = work / "out"

    def git(ps, msg):
        raise AssertionError("nothing may be committed")

    def bad_push():
        raise RuntimeError("git push failed: rejected")
    git.preflight = bad_push
    with pytest.raises(RuntimeError, match="rejected"):
        F.run_final(paths, root=ROOT, seeds=seeds, budget=TINY, out_dir=out, git=git)
    assert not (out / F.STARTED).exists()
    real = F.evaluate

    def refusing(*a, **kw):
        raise InvalidPlay("member made invalid actions")
    monkeypatch.setattr(F, "evaluate", refusing)
    with pytest.raises(InvalidPlay):
        F.run_final(paths, root=ROOT, seeds=seeds, budget=TINY, out_dir=out)
    assert not (out / F.STARTED).exists() and not out.exists()
    monkeypatch.setattr(F, "evaluate", real)
    broken = json.loads(Path(paths["manifest_r"]).read_text())
    assert broken["members"]
    monkeypatch.setattr(F, "build_spec", lambda *a, **k: (_ for _ in ()).throw(KeyError("unbuildable entry")))
    with pytest.raises(KeyError, match="unbuildable"):
        F.run_final(paths, root=ROOT, seeds=seeds, budget=TINY, out_dir=out)
    assert not out.exists()


def test_production_git_preflight(tmp_path):
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.com")

    def git(*a):
        return subprocess.run(["git", *a], cwd=repo, env=env, check=True, capture_output=True, text=True).stdout
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    repo.mkdir()
    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", str(remote))
    (repo / "x").write_text("x")
    git("add", "x")
    git("commit", "-q", "-m", "i")
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        ops = F.production_git(repo)
        with pytest.raises(RuntimeError, match="rev-parse"):          # no upstream yet
            ops.preflight()
        git("push", "-q", "-u", "origin", "main")
        assert ops.preflight()["push_dry_run"] == "ok"
    finally:
        for k, v in old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def test_amendment_allows_resume_after_a_code_fix(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    out = work / "out"
    hashed = work / "hashed_code.txt"
    hashed.write_text("v1")
    rel = F._rel(hashed, ROOT)
    _edit_json(paths["manifest1"], lambda d: d["files"].__setitem__(rel, F.sha256_file(hashed)))
    calls = []
    _fake_stages(monkeypatch, calls, fail_at="family1")
    kw = dict(root=ROOT, seeds=seeds, budget=TINY, out_dir=out)
    with pytest.raises(RuntimeError, match="simulated"):
        F.run_final(paths, **kw)
    hashed.write_text("v2 (the fix)")
    with pytest.raises(F.ManifestError, match="amend"):                   # without an amendment: refused
        F.run_final(paths, resume=True, deviation=None, **kw)
    with pytest.raises(F.ManifestError, match="does not match"):          # amendment not recorded yet
        F.run_final(paths, resume=True, deviation="Deviation 98", **kw)
    m1_before = Path(paths["manifest1"]).read_bytes()
    with pytest.raises(F.FinalRefused, match="deviation"):
        F.amend_file(ROOT, out, hashed, "")
    e = F.amend_file(ROOT, out, hashed, "Deviation 98 (fix)", manifest1=paths["manifest1"])
    assert e["old_sha256"] != e["new_sha256"] == F.sha256_file(hashed)
    with pytest.raises(F.FinalRefused, match="nothing to amend"):
        F.amend_file(ROOT, out, hashed, "again", manifest1=paths["manifest1"])
    with pytest.raises(F.ManifestError, match="not hashed"):
        F.amend_file(ROOT, out, ROOT / "README.md", "x", manifest1=paths["manifest1"])
    # amendments cover exactly the listed file: another changed file still fails
    other = work / "other.txt"
    other.write_text("a")
    _edit_json(paths["manifest1"], lambda d: d["files"].__setitem__(F._rel(other, ROOT), F.sha256_file(other)))
    other.write_text("b")
    with pytest.raises(F.ManifestError, match="other.txt does not match"):
        F.run_final(paths, resume=True, deviation="Deviation 98 (fix)", **kw)
    other.write_text("a")
    _fake_stages(monkeypatch, calls)
    F.run_final(paths, resume=True, deviation="Deviation 98 (fix)", reason="bug", **kw)
    log = (out / F.CRASH_LOG).read_text()
    assert "Deviation accepted: Deviation 98 (fix)" in log and "amendments.json applied to" in log
    assert json.loads((out / F.AMENDMENTS).read_text())[0]["deviation"] == "Deviation 98 (fix)"
    assert Path(paths["manifest1"]).read_bytes() != m1_before          # (only our test edit of `other`)
    assert (out / F.RESULTS).exists()
    with pytest.raises(F.FinalRefused, match="only after the run has started"):
        F.amend_file(ROOT, out, hashed, "late", manifest1=paths["manifest1"])


def test_amendment_chain_is_validated(tmp_path):
    m1 = {"files": {"a.py": "1" * 64}}
    p = tmp_path / "amendments.json"
    p.write_text(json.dumps([{"file": "a.py", "old_sha256": "1" * 64, "new_sha256": "2" * 64},
                             {"file": "a.py", "old_sha256": "2" * 64, "new_sha256": "3" * 64}]))
    assert F.load_amendments(p, m1) == {"a.py": "3" * 64}
    p.write_text(json.dumps([{"file": "a.py", "old_sha256": "9" * 64, "new_sha256": "2" * 64}]))
    with pytest.raises(F.ManifestError, match="chain"):
        F.load_amendments(p, m1)
    assert F.load_amendments(tmp_path / "none.json", m1) == {}


def test_resume_finishes_a_crash_between_results_and_summary(mock_inputs, monkeypatch):
    paths, seeds, work = mock_inputs
    out = work / "out"
    calls = []
    _fake_stages(monkeypatch, calls)
    real_write = F.write_new

    def crashing(path, text):
        if Path(path).name == F.SUMMARY:
            raise RuntimeError("simulated crash before summary.md")
        return real_write(path, text)
    monkeypatch.setattr(F, "write_new", crashing)
    kw = dict(root=ROOT, seeds=seeds, budget=TINY, out_dir=out)
    with pytest.raises(RuntimeError, match="before summary"):
        F.run_final(paths, **kw)
    assert (out / F.RESULTS).exists() and not (out / F.SUMMARY).exists()
    monkeypatch.setattr(F, "write_new", real_write)
    with pytest.raises(F.FinalRefused, match="already run"):
        F.run_final(paths, **kw)                                          # a fresh start is still refused
    kept, n = (out / F.RESULTS).read_bytes(), len(calls)
    F.run_final(paths, resume=True, **kw)
    assert (out / F.SUMMARY).exists() and (out / F.RESULTS).read_bytes() == kept and len(calls) == n


def test_stage4_tolerates_a_null_confidence_interval(tiny_run, monkeypatch):
    out, _, seeds, paths = tiny_run
    inp = F.load_inputs(ROOT, paths)
    prev = {"primary": json.loads((out / F.STAGE_FILES["primary"]).read_text())}
    prev["primary"]["primary"]["ci"] = [None, None]
    run = F.Run(inp, seeds, TINY, 1)
    # stop after the bootstrap block: the rest of stage 4 is covered by the dry run
    monkeypatch.setattr(an, "dirichlet_reweighting", lambda *a, **k: (_ for _ in ()).throw(StopIteration("after")))
    with pytest.raises(StopIteration):
        F.stage_sensitivity(run, prev)


def test_production_refuses_a_non_production_budget(mock_inputs):
    paths, seeds, work = mock_inputs
    with pytest.raises(F.FinalRefused, match="budget"):
        F.run_final(paths, root=ROOT, seeds=seeds, budget=TINY, out_dir=work / "o", mode="production")
