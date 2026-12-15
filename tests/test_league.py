"""League engine (negotiation.league): fingerprints, kin test, a small end-to-end close (determinism,
exclusions, outputs, island firewall, black boxes, schedule)."""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pytest

from negotiation import league
from negotiation.baselines import baseline_specs
from negotiation.e2 import E2, make_e2
from negotiation.engine import play_matches
from negotiation.firewall import action_log_hash

TPL = Path(league.__file__).with_name("league_mock_strategy.py")
KIN_CHEAT = '''
import numpy as np
from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions, reservation_price


class Shared(Strategy):
    seen = []          # shared by every instance of THIS module (a covert channel between same-module copies)

    def reset_match(self, info):
        super().reset_match(info)
        self.seen.append(1)

    def act(self, obs):
        res = reservation_price(self.role, self.value)
        k = len(self.seen) % 2
        if self.role == SELLER:
            p = np.clip(res + 30 + 10 * k, 0, 100)
            acc = (obs.standing != NO_PRICE) & (obs.standing >= p)
        else:
            p = np.clip(res - 30 - 10 * k, 0, 100)
            acc = (obs.standing != NO_PRICE) & (obs.standing <= p)
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        return make_actions(p, accept=acc)
'''


def _probes():
    by = {s.name: s for s in baseline_specs()}
    return [by["boulware"], by["conceder"], by["hardliner"]]


def _pool():
    by = {s.name: s for s in baseline_specs()}
    return [("C", "boulware", by["boulware"]), ("C", "linear", by["linear"]),
            ("L", "split", by["split_difference"]), ("H", "tft", by["tft_absolute"])]


SMALL = dict(n_pool=200, n_league=200, n_screen=200, n_top=400, n_hof=200, odev_budget=40_000, processes=1)


def test_fingerprint_distance_properties():
    probes = _probes()
    fps = [league.fingerprint(p, probes, E2, n=50) for p in probes]
    D = league.distance_matrix(fps)
    assert np.allclose(np.diag(D), 0) and np.allclose(D, D.T) and (D[np.triu_indices(3, 1)] > 0).all()
    cal = league.calibrate_dmin(probes, E2, n=50, fps=fps)
    assert cal["pairs"] == 3 and cal["D_min"] == pytest.approx(np.percentile(D[np.triu_indices(3, 1)], 25))
    assert league.clusters(D, cal["D_min"]).count(0) >= 1
    nov = league.novelty_check(fps[0], {"a": fps[0], "b": fps[1]}, cal["D_min"])
    assert not nov["passed"] and nov["nearest"] == "a"


def _entry(tmp, name, src, cls, params=None):
    d = tmp / name
    d.mkdir()
    (d / "s.py").write_text(src)
    import hashlib
    e = {"name": name, "path": str(d / "s.py"), "class": cls, "params": params or {},
         "source_sha256": hashlib.sha256(src.encode()).hexdigest()}
    e["identity"] = league._identity(e)
    return e


def test_kin_check_detects_same_module_channel(tmp_path):
    ok = _entry(tmp_path, "ok", TPL.read_text(), "MockConcession", {"psi": 0.5})
    assert league.kin_check(ok, [ok], E2, n=50, seed=3)["passed"]
    cheat = _entry(tmp_path, "cheat", KIN_CHEAT, "Shared")
    r = league.kin_check(cheat, [cheat], E2, n=50, seed=3)
    assert not r["passed"] and r["problems"]


def test_fallback_suite_valid_and_ir():
    for s in league._fallback_suite():
        for opp in _probes():
            for a, b, role in ((s, opp, "seller"), (opp, s, "buyer")):
                r = play_matches(a, b, E2, 300, 5)
                assert getattr(r, f"invalid_{role}") == 0 and getattr(r, f"ir_violations_{role}") == 0


def _small_league(root: Path):
    league.init_league(root, {"I": ["a1"], "II": ["a2"]}, ledgers={"a1": "a1.jsonl", "a2": "a2.jsonl"})
    for agent, psi in (("a1", 0.5), ("a2", 2.0)):
        league.add_entry(root, 0, agent, "main", TPL, "MockConcession", {"psi": psi, "margin": 3}, "m0")
        league.add_entry(root, 0, agent, "explore", TPL, "MockConcession",
                         {"psi": 6.0, "opening": 0.2, "margin": 1}, "x0")
        league.add_entry(root, 0, agent, "attack", TPL, "MockConcession",
                         {"psi": 0.3, "hold": 4, "margin": 20}, "k0")
    with pytest.raises(ValueError):
        league.add_entry(root, 0, "a1", "explore", TPL, "MockConcession", {}, "x1")     # slot full


def test_small_close_end_to_end(tmp_path):
    warnings.simplefilter("ignore")
    root = tmp_path / "lg"
    _small_league(root)
    kw = dict(SMALL, pool=_pool(), probes=_probes(), suite=league._fallback_suite()[:3])
    res = league.close_generation(root, 0, seed=123, odev_seed=7, **kw)
    names = {r["name"] for r in res["scores"]}
    assert {"g00/a1/m0", "g00/a2/m0"} <= names and len(res["attacker_entries"]) == 2
    for r in res["scores"]:                     # own-agent attackers never count
        assert all(f"/{r['agent']}/" not in a for a in r["top_attackers"])
        assert r["S2"] == pytest.approx(0.5 * r["U"] + 0.5 * r["S_adv"])
        assert r["S_adv_no_tie"] is not None
    # determinism: same seeds reproduce the digest; another seed does not
    v = league.verify_close(root, 0, 123, 7, **{k: kw[k] for k in ("pool", "probes", "suite", "processes")})
    assert v["match"], v
    other = league.close_generation(root, 0, seed=124, odev_seed=7, write=False, **kw)
    assert other["digest"] != res["digest"]
    # outputs and the island firewall
    out = root / "gen_00" / "close"
    for f in ("results.json", "leaderboard.md", "leaderboard.json", "league_matrix.json", "replays/league_pairings.json"):
        assert (out / f).exists()
    code_I = {p.parts[-3] for p in (out / "island_I" / "code").rglob("*.py")}
    assert code_I == {"a1"}
    lb = json.loads((out / "leaderboard.json").read_text())
    assert set(lb["odev_island_leaders"]["I"]) == {"S_adv_odev", "S_adv_odev_se"}
    assert res["close_games"]["total"] > 0 and (root / "learning.json").exists()
    # black box: island I gets a2's attacker as bytecode only; it plays like the source
    bb = league.load_black_box(out / "island_I" / "black_box")
    assert [s.name for s in bb] == ["g00/a2/k0"]
    assert not list((out / "island_I" / "black_box").glob("*.py"))
    src = league.entry_spec(league._entry_from_public(root, res["attacker_entries"][1]))
    opp = _probes()[0]
    assert (action_log_hash(play_matches(bb[0], opp, E2, 100, 9, record=True), "seller")
            == action_log_hash(play_matches(src, opp, E2, 100, 9, record=True), "seller"))
    pub = league.publish_island(root, 0, "II", tmp_path / "pubII")
    assert {p.parts[-3] for p in (pub / "code").rglob("*.py")} == {"a2"}
    # schedule: per-agent spend from ledgers, close games, control budget (A3 + review)
    (root / "a1.jsonl").write_text(json.dumps({"timestamp": "2026-01-01T00:00:00+00:00", "games_charged": 100}) + "\n")
    sch = league.write_schedule(root, {"a1": "a1.jsonl", "a2": "a2.jsonl"})
    g0 = sch["generations"][0]
    assert g0["per_agent"] == {"a1": 100, "a2": 0} and g0["close_games"] == res["close_games"]["total"]
    assert g0["control_lineage_budget"] == max(100, 25) + -(-g0["close_games"] // 4)
    with pytest.raises(FileExistsError):
        league.close_generation(root, 0, seed=123, **kw)
