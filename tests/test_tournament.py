import numpy as np
import pytest

from engine_helpers import Script
from negotiation import baselines as bl
from negotiation.core import EnvConfig, StrategySpec
from negotiation.engine import play_matches
from negotiation.tournament import InvalidPlay, TournamentResult, main, replicator_dynamics, round_robin

CFG = EnvConfig(T=10, q=0.05, K=2)
SPECS = [bl.boulware_spec(), bl.conceder_spec(), bl.hardliner_spec(), bl.tit_for_tat_spec(mode="relative")]


@pytest.fixture(scope="module")
def rr():
    return round_robin(SPECS, CFG, n=150, seed=3, processes=1)


def test_matrices_match_direct_play(rr):
    i, j = 0, 2
    a = play_matches(SPECS[i], SPECS[j], CFG, 150, 3)
    b = play_matches(SPECS[j], SPECS[i], CFG, 150, 3)
    assert rr.S[i, j] == pytest.approx(a.seller_payoff.mean(), abs=1e-12)
    assert rr.B[j, i] == pytest.approx(a.buyer_payoff.mean(), abs=1e-12)
    assert rr.B[i, j] == pytest.approx(b.buyer_payoff.mean(), abs=1e-12)
    np.testing.assert_allclose(rr.M, (rr.S + rr.B) / 2, atol=1e-12)
    m = (a.seller_payoff.mean(1) + b.buyer_payoff.mean(1)) / 2          # paired by match index
    assert rr.M_se[i, j] == pytest.approx(m.std(ddof=1) / np.sqrt(150), rel=1e-12)
    s = a.seller_payoff.mean(1)
    assert rr.S_se[i, j] == pytest.approx(s.std(ddof=1) / np.sqrt(150), rel=1e-12)
    assert rr.stats["deal_rate"][i, j] == a.deal.mean()
    eff = np.where(a.deal, a.values - a.costs, 0).sum() / np.maximum(a.values - a.costs, 0).sum()
    assert rr.stats["efficiency"][i, j] == pytest.approx(eff)
    assert np.isfinite(rr.M).all() and rr.N == 4


def test_parallel_equals_serial(rr):
    par = round_robin(SPECS, CFG, n=150, seed=3, processes=3)
    for k in ("S", "B", "M", "S_se", "B_se", "M_se", "M_row_se"):
        np.testing.assert_array_equal(getattr(par, k), getattr(rr, k))
    for k in rr.stats:
        np.testing.assert_array_equal(par.stats[k], rr.stats[k])


def test_json_round_trip(rr, tmp_path):
    back = TournamentResult.from_json(rr.to_json())
    for k in ("S", "B", "M", "S_se", "B_se", "M_se"):
        np.testing.assert_array_equal(getattr(back, k), getattr(rr, k))
    assert back.names == rr.names and back.config == rr.config and back.stats.keys() == rr.stats.keys()
    np.testing.assert_array_equal(back.M_row_se, rr.M_row_se)
    p = tmp_path / "rr.json"
    no_self = round_robin(SPECS[:2], CFG, n=40, seed=1, processes=1, include_self_play=False)
    no_self.to_json(p)
    back = TournamentResult.from_json(p)
    assert np.isnan(back.M[0, 0]) and np.isfinite(back.M[0, 1])
    assert np.isnan(back.stats["deal_rate"][1, 1])


def test_prototypes_built_once_and_deep_copied():
    calls = []

    def factory():
        calls.append(1)
        return bl.Hardliner(margin=10)

    specs = [StrategySpec("h", factory), bl.linear_spec()]
    round_robin(specs, CFG, n=20, seed=0, processes=1)
    assert len(calls) == 1


def test_errors_name_the_pairing_and_bad_inputs():
    bad = StrategySpec("broken", lambda: Script(lambda o, s: 1 / 0))
    with pytest.raises(RuntimeError, match="broken"):
        round_robin([bad, bl.linear_spec()], CFG, n=5, seed=0, processes=1)
    with pytest.raises(ValueError):
        round_robin([bl.linear_spec(), bl.linear_spec()], CFG, n=5, seed=0, processes=1)


def test_replicator_dynamics():
    pd = np.array([[3.0, 0.0], [5.0, 1.0]])       # prisoner's dilemma: defect dominates
    x = replicator_dynamics(pd)
    assert x[1] > 0.999
    with pytest.raises(ValueError):
        replicator_dynamics(np.array([[1.0, np.nan], [0.0, 1.0]]))


def test_leaderboard_and_format(rr):
    lb = rr.leaderboard()
    assert len(lb) == 4 and lb[0]["mean"] >= lb[-1]["mean"] and lb[0]["n_opponents"] == 4
    assert "boulware" in rr.format_matrix()
    # Match-level SE of row 0's mean, computed directly from the per-match paired payoffs.
    per_match = []
    for j in range(4):
        a = play_matches(SPECS[0], SPECS[j], CFG, 150, 3)
        b = a if j == 0 else play_matches(SPECS[j], SPECS[0], CFG, 150, 3)
        per_match.append((a.seller_payoff.mean(1) + b.buyer_payoff.mean(1)) / 2)
    row = np.mean(per_match, axis=0)
    assert rr.M_row_se[0] == pytest.approx(row.std(ddof=1) / np.sqrt(150), rel=1e-10)
    d, se = rr.row_difference("boulware", 1)
    assert d == pytest.approx(rr.M[0].mean() - rr.M[1].mean(), abs=1e-12)
    assert 0 < se < rr.M_row_se[0]                       # pairing under CRN removes common noise
    with pytest.raises(ValueError):
        TournamentResult.from_json(rr.to_json()).row_difference(0, 1)
    top = {r["name"]: r for r in lb}["boulware"]
    assert top["se_match"] == rr.M_row_se[0]
    assert top["se_opponent"] == pytest.approx(rr.M[0].std(ddof=1) / 2, rel=1e-12)


def test_cli_demo(capsys):
    assert main(["--demo", "--n", "30", "--processes", "1", "--T", "6"]) == 0
    out = capsys.readouterr().out
    assert "Leaderboard" in out and "boulware" in out


def test_spawn_start_method_with_picklable_specs():
    specs = [bl.boulware_spec(), bl.hardliner_spec()]
    a = round_robin(specs, CFG, n=30, seed=2, processes=2, start_method="spawn")
    b = round_robin(specs, CFG, n=30, seed=2, processes=1)
    np.testing.assert_array_equal(a.M, b.M)


def test_round_robin_refuses_invalid_or_irrational_play():
    from pathlib import Path
    from negotiation import firewall as fw
    bad = fw.load_strategy(Path(__file__).resolve().parent / "fixtures" / "strategies" / "bad_loss_acceptor.py")
    with pytest.raises(InvalidPlay, match=bad.name):
        round_robin([bad, bl.linear_spec()], CFG, n=30, seed=0, processes=1)
