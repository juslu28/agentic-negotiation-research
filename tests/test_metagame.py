"""Tests for negotiation.metagame on games with known answers."""
import numpy as np
import pytest

from negotiation import metagame as mg

RPS = np.array([[0, -1, 1], [1, 0, -1], [-1, 1, 0]], dtype=float)
PD = np.array([[3, 0], [5, 1]], dtype=float)                 # C, D
HD = np.array([[-1, 2], [0, 1]], dtype=float)                # hawk-dove, V=2, C=4
COORD = np.array([[2, 0], [0, 1]], dtype=float)
# theory_scoping.md section 4: Boulware / Linear / Conceder, averaged over roles
BLC0 = np.array([[8.53, 13.02, 15.49], [4.04, 8.53, 13.01], [1.58, 4.05, 8.53]])
BLC5 = np.array([[3.46, 5.68, 7.10], [1.77, 4.38, 7.99], [0.73, 2.52, 7.11]])
SKEW_RPS = np.array([[0, -1, 2], [1, 0, -3], [-2, 3, 0]], dtype=float)  # zero-sum, NE (1/2,1/3,1/6)


def dup(M, idx):
    idx = list(idx)
    return np.asarray(M)[np.ix_(idx, idx)]


# --------------------------------------------------------------------------- regret
def test_regret_and_exploitability():
    assert mg.exploitability(RPS, np.ones(3) / 3) < 1e-12
    assert mg.exploitability(RPS, [1, 0, 0]) == pytest.approx(1.0)
    assert np.allclose(mg.regret(PD, [1, 0]), [0, 2])
    assert mg.exploitability(PD, [0, 1]) == 0
    assert mg.exploitability(PD, [0, 1], challenger_rows=[[10, 10]]) == pytest.approx(9.0)


@pytest.mark.parametrize("bad", [np.ones((2, 3)), np.zeros((0, 0)), np.array([[np.nan]])])
def test_bad_matrix(bad):
    with pytest.raises(ValueError):
        mg.exploitability(bad, [1.0])


@pytest.mark.parametrize("sigma", [[0.5, 0.6], [-0.1, 1.1], [1.0]])
def test_bad_mixture(sigma):
    with pytest.raises(ValueError):
        mg.regret(PD, sigma)


# --------------------------------------------------------------------------- replicator
@pytest.mark.parametrize("M", [BLC0, BLC5])
@pytest.mark.parametrize("method", ["exp", "euler", "maynard_smith"])
def test_replicator_blc_converges_to_boulware(M, method):
    r = mg.replicator_dynamics(M, method=method)
    assert r.converged and r.is_nash and not r.cycling
    assert r.x[0] > 1 - 1e-6


@pytest.mark.parametrize("method", ["exp", "euler", "maynard_smith"])
@pytest.mark.parametrize("x0", [[0.1, 0.9], [0.9, 0.1]])
def test_replicator_hawk_dove_mixed(method, x0):
    r = mg.replicator_dynamics(HD, x0, method=method)
    assert r.converged and r.is_nash
    assert np.allclose(r.x, [0.5, 0.5], atol=1e-6)


@pytest.mark.parametrize("M", [BLC0, BLC5])
def test_replicator_agrees_with_tournament_module(M):
    from negotiation import tournament
    simple = tournament.replicator_dynamics(M, step=0.01, iters=3000)
    ours = mg.replicator_dynamics(M, method="euler", step=0.01, max_iter=3000, tol=0.0)
    assert np.allclose(ours.x, simple, atol=1e-12)          # same Euler map, step by step
    assert np.allclose(tournament.replicator_dynamics(M), mg.replicator_dynamics(M).x, atol=1e-6)
    assert np.argmax(simple) == 0                            # all-Boulware


def test_replicator_pd_defects():
    r = mg.replicator_dynamics(PD, [0.99, 0.01])
    assert r.converged and r.x[1] > 1 - 1e-6


def test_replicator_rps_cycles_time_average_is_nash():
    r = mg.replicator_dynamics(RPS, [0.5, 0.3, 0.2], step=0.01, max_iter=40_000)
    assert not r.converged and r.cycling and r.amplitude > 0.1
    assert np.allclose(r.time_average, 1 / 3, atol=0.05)
    assert r.time_average_exploitability < 0.1 < r.exploitability


def test_replicator_rest_point_and_trajectory():
    r = mg.replicator_dynamics(RPS, record_every=1, max_iter=10)
    assert r.converged and r.n_iter == 1 and r.is_nash
    assert r.trajectory.shape == (2, 3)
    flat = mg.replicator_dynamics(np.ones((3, 3)), [0.2, 0.3, 0.5])
    assert flat.converged and np.allclose(flat.x, [0.2, 0.3, 0.5])


# --------------------------------------------------------------------------- basins
def test_basins_coordination_shares_exact():
    res = mg.replicator_basins(COORD, n_starts=300, seed=1)
    assert len(res.basins) == 2 and res.nonconverged_share == 0
    expected = int((res.starts[:, 0] > 1 / 3).sum())
    b0 = next(b for b in res.basins if b.state[0] > 0.5)
    assert b0.count == expected and b0.is_nash
    assert abs(b0.share - 2 / 3) < 4 * b0.se
    for s, lab in enumerate(res.labels):
        assert np.allclose(res.end_states[s], res.basins[lab].state, atol=1e-3)


def test_basins_merge_clones_and_flat_game():
    M = dup(BLC0, [0, 0, 1, 2])                      # Boulware twice
    res = mg.replicator_basins(M, n_starts=50, seed=2)
    assert res.clone_groups[0] == [0, 1]
    assert len(res.basins) == 1 and res.basins[0].share == 1.0
    assert np.allclose(res.basins[0].class_state, [1, 0, 0], atol=1e-6)
    flat = mg.replicator_basins(np.ones((3, 3)), n_starts=20)
    assert len(flat.basins) == 1 and flat.basins[0].count == 20


def test_basins_rps_nonconverged():
    res = mg.replicator_basins(RPS, n_starts=10, max_iter=2000)
    assert res.nonconverged_share == 1.0 and res.basins == []
    assert (res.labels == -1).all()


# --------------------------------------------------------------------------- alpha-rank
def test_alpharank_neutral_and_symmetric():
    assert np.allclose(mg.alpharank(BLC0, alpha=0.0).pi, 1 / 3)
    for a in (0.1, 1.0, 10.0, 100.0):
        assert np.allclose(mg.alpharank(RPS, alpha=a).pi, 1 / 3, atol=1e-12)


def test_alpharank_fixation_m2_closed_form():
    r = mg.alpharank(BLC5, alpha=0.7, m=2)
    for s in range(3):
        for t in range(3):
            if s != t:
                want = 1 / (1 + np.exp(-0.7 * (BLC5[t, s] - BLC5[s, t])))
                assert r.fixation[s, t] == pytest.approx(want, rel=1e-12)


@pytest.mark.parametrize("M,top", [(PD, 1), (BLC0, 0), (BLC5, 0)])
def test_alpharank_dominant(M, top):
    r = mg.alpharank(M, alpha=100.0)
    assert r.ranking[0] == top and r.pi[top] > 0.99
    huge = mg.alpharank(M, alpha=1e5)
    assert np.isfinite(huge.pi).all() and huge.pi[top] == pytest.approx(1.0)


def test_alpharank_matches_eigenvector():
    rng = np.random.default_rng(0)
    M = rng.normal(size=(5, 5))
    r = mg.alpharank(M, alpha=1.0, m=20)
    w, V = np.linalg.eig(r.transition.T)
    v = np.real(V[:, np.argmin(np.abs(w - 1))])
    assert np.allclose(r.pi, v / v.sum(), atol=1e-10)
    assert np.allclose(r.transition.sum(axis=1), 1.0)


def test_alpharank_clones_equal_and_sweep():
    r = mg.alpharank(dup(BLC5, [0, 1, 1, 2]), alpha=3.0)
    assert r.pi[1] == pytest.approx(r.pi[2], rel=1e-9)
    sw = mg.alpharank_sweep(BLC0)
    assert sw.pis.shape == (25, 3) and np.allclose(sw.pis.sum(axis=1), 1)
    assert sw.stable_from is not None and sw.rankings[-1][0] == 0
    assert np.allclose(sw.pis[0], 1 / 3, atol=0.01)       # tiny alpha: nearly neutral


# --------------------------------------------------------------------------- Nash averaging
def test_nash_average_rps_and_pd():
    r = mg.nash_average(RPS, antisymmetric_input=True)
    assert np.allclose(r.p, 1 / 3) and np.allclose(r.ratings, 0) and r.unique
    r = mg.nash_average(PD)
    assert np.allclose(r.p, [0, 1]) and np.allclose(r.ratings, [-5, 0]) and r.unique


def _generic_game(seed=3, n=7):
    rng = np.random.default_rng(seed)
    return rng.normal(size=(n, n)) + rng.normal(size=(n, 1))   # general-sum


def test_nash_average_clone_invariance_generic():
    M = _generic_game()
    base = mg.nash_average(M)
    assert base.unique and base.ratings_unique
    assert 0 < len(base.support) < M.shape[0]
    assert np.all(base.ratings <= 1e-9) and np.allclose(base.ratings[base.support], 0)
    s_in = int(base.support[0])
    s_out = int(np.setdiff1d(np.arange(M.shape[0]), base.support)[0])
    idx = list(range(M.shape[0])) + [s_in, s_in, s_out]
    ext = mg.nash_average(dup(M, idx))
    assert np.allclose(ext.ratings[:M.shape[0]], base.ratings, atol=1e-8)
    assert np.allclose(ext.ratings[M.shape[0]:], base.ratings[[s_in, s_in, s_out]], atol=1e-8)
    # max entropy splits the mass of a strategy evenly among its copies
    n = M.shape[0]
    assert np.allclose(ext.p[[s_in, n, n + 1]], base.p[s_in] / 3, atol=1e-8)


def test_nash_average_maxent_on_continuum():
    r = mg.nash_average(np.zeros((3, 3)))
    assert np.allclose(r.p, 1 / 3) and not r.unique and r.ratings_unique


def test_nash_average_clone_caveat_when_ratings_not_unique():
    # A = M - M' has Nash set {(a, 1-a, 0)}; strategy 2's rating ranges over [-2, -1].
    M = np.array([[0, 0, 1], [0, 0, 2], [0, 0, 0]], dtype=float)
    r = mg.nash_average(M)
    assert np.allclose(r.p, [0.5, 0.5, 0]) and not r.unique and not r.ratings_unique
    assert r.ratings[2] == pytest.approx(-1.5)
    assert np.allclose(r.rating_bounds[2], [-2, -1], atol=1e-8)
    ext = mg.nash_average(dup(M, [0, 0, 1, 2]))
    assert np.allclose(ext.p, [1 / 3, 1 / 3, 1 / 3, 0], atol=1e-8)
    assert ext.ratings[3] == pytest.approx(-4 / 3)           # shifted by the clone...
    assert np.allclose(ext.rating_bounds[3], [-2, -1], atol=1e-8)  # ...the bounds are not


def test_maxent_zero_sum_general_and_active_inequality():
    s = mg.maxent_nash_zero_sum(np.array([[2.0, -1.0], [-1.0, 1.0]]))
    assert s.value == pytest.approx(0.2)
    assert np.allclose(s.row, [0.4, 0.6]) and np.allclose(s.col, [0.4, 0.6])
    # Optimal set {p3 <= 1/4}: the max-entropy point sits on that facet.
    s = mg.maxent_nash_zero_sum(np.array([[0.0, 1.0], [0.0, 1.0], [0.0, -3.0]]))
    assert s.value == pytest.approx(0.0, abs=1e-12)
    assert np.allclose(s.row, [3 / 8, 3 / 8, 1 / 4], atol=1e-7)
    assert np.allclose(s.col, [1, 0])


def test_nash_average_rejects_non_antisymmetric():
    with pytest.raises(ValueError):
        mg.nash_average(PD, antisymmetric_input=True)


# --------------------------------------------------------------------------- symmetric Nash
def _xs(eqs):
    return sorted([tuple(np.round(e.x, 8)) for e in eqs])


def test_support_enumeration_known_games():
    assert _xs(mg.symmetric_nash_support_enumeration(RPS)) == [(1 / 3,) * 3] or np.allclose(
        mg.symmetric_nash_support_enumeration(RPS)[0].x, 1 / 3)
    assert len(mg.symmetric_nash_support_enumeration(RPS)) == 1
    for M, x in [(PD, [0, 1]), (HD, [0.5, 0.5]), (BLC0, [1, 0, 0]), (BLC5, [1, 0, 0])]:
        eqs = mg.symmetric_nash_support_enumeration(M)
        assert len(eqs) == 1 and np.allclose(eqs[0].x, x) and eqs[0].epsilon < 1e-12
    eqs = mg.symmetric_nash_support_enumeration(COORD)
    assert len(eqs) == 3
    got = sorted(tuple(np.round(e.x, 9)) for e in eqs)
    assert np.allclose(got, sorted([(0, 1), (1 / 3, 2 / 3), (1, 0)]))


def test_support_enumeration_degenerate_and_limits():
    eqs = mg.symmetric_nash_support_enumeration(np.ones((2, 2)))
    assert len(eqs) == 3 and all(e.epsilon < 1e-12 for e in eqs)
    assert [e.degenerate for e in eqs] == [False, False, True]
    with pytest.raises(ValueError):
        mg.symmetric_nash_support_enumeration(np.zeros((15, 15)))


def test_support_enumeration_random_games_valid_and_complete_vs_approx():
    rng = np.random.default_rng(11)
    for _ in range(5):
        M = rng.normal(size=(5, 5))
        eqs = mg.symmetric_nash_support_enumeration(M)
        assert eqs and all(e.epsilon < 1e-9 for e in eqs)
        for a in mg.symmetric_nash_approx(M, n_starts=16, max_iter=5000):
            if a.epsilon < 1e-9:
                assert min(np.abs(e.x - a.x).sum() for e in eqs) < 1e-6


def test_symmetric_nash_approx():
    best = mg.symmetric_nash_approx(BLC0, n_starts=8)[0]
    assert np.allclose(best.x, [1, 0, 0]) and best.epsilon < 1e-12 and best.count == 8
    best = mg.symmetric_nash_approx(SKEW_RPS, n_starts=4, step=0.005, max_iter=20_000)[0]
    assert np.allclose(best.x, [1 / 2, 1 / 3, 1 / 6]) and best.epsilon < 1e-9
    assert best.source == "polished"
    found = mg.symmetric_nash_approx(COORD, n_starts=16)
    stable = [e for e in found if e.epsilon < 1e-9]
    assert sorted(tuple(np.round(e.x)) for e in stable) == [(0, 1), (1, 0)]


# --------------------------------------------------------------------------- ESS
def test_ess_known_games():
    assert mg.ess_check(PD, 1).is_ess and mg.ess_check(PD, 1).is_strict_nash
    c = mg.ess_check(PD, 0)
    assert not c.is_ess and c.mutants[0].status == "invades" and c.invasion_barrier == 0
    assert not mg.ess_check(HD, 0).is_ess and not mg.ess_check(HD, 1).is_ess
    assert mg.ess_check(HD, [0.5, 0.5]).is_ess
    for M in (BLC0, BLC5):
        assert [mg.ess_check(M, i).is_ess for i in range(3)] == [True, False, False]
    rps = mg.ess_check(RPS, np.ones(3) / 3)
    assert rps.is_nash and rps.is_ess is False
    assert mg.ess_check(COORD, 0).is_ess and mg.ess_check(COORD, 1).is_ess
    assert mg.ess_check(COORD, [1 / 3, 2 / 3]).is_ess is False


def test_ess_barriers():
    r = mg.ess_check(np.array([[2.0, 0.0], [1.0, 3.0]]), 0)
    assert r.is_ess and r.invasion_barrier_pure == pytest.approx(0.25)
    assert r.invasion_barrier == pytest.approx(0.25, abs=1e-9)
    # Each mutant alone is resisted at any share; together they invade above 20%.
    M = np.array([[1, 1, 1], [0, 0, 10], [0, 10, 0]], dtype=float)
    r = mg.ess_check(M, 0)
    assert r.is_ess and r.resists_pure_mutants and r.invasion_barrier_pure == 1.0
    assert r.invasion_barrier == pytest.approx(0.2, abs=1e-9)


def test_ess_second_order_ties():
    r = mg.ess_check(np.array([[1.0, 2.0], [1.0, 0.0]]), 0)
    assert r.is_ess and not r.is_strict_nash
    assert r.mutants[0].status == "resists_second_order" and r.invasion_barrier_pure == 1.0
    r = mg.ess_check(np.ones((2, 2)), 0)
    assert r.is_ess is False and r.mutants[0].status == "neutral"
    # Resists every pure mutant, but the 50/50 mixture of the two tied mutants is neutral-plus.
    M = np.array([[1, 1, 1], [1, 0, 3], [1, 3, 0]], dtype=float)
    r = mg.ess_check(M, 0)
    assert r.resists_pure_mutants and r.is_ess is False and r.invasion_barrier == 0.0


# --------------------------------------------------------------------------- bootstrap
def test_bootstrap_mean_se_and_methods():
    x = np.random.default_rng(5).normal(size=400)
    for method in ("percentile", "basic", "bca"):
        r = mg.bootstrap(np.mean, x, n_boot=1000, seed=1, method=method)
        assert r.estimate == pytest.approx(x.mean())
        assert r.se == pytest.approx(1 / 20, rel=0.15)
        assert r.ci_low < x.mean() < r.ci_high
    a = mg.bootstrap(np.mean, x, n_boot=200, seed=9)
    b = mg.bootstrap(np.mean, x, n_boot=200, seed=9)
    assert np.array_equal(a.replicates, b.replicates)


def test_bootstrap_paired_strata_axis_and_errors():
    rng = np.random.default_rng(6)
    a, b = rng.normal(size=50), rng.normal(size=50)
    r1 = mg.bootstrap(lambda u, v: np.mean(u - v), a, b, n_boot=300, seed=2)
    r2 = mg.bootstrap(np.mean, a - b, n_boot=300, seed=2)
    assert np.allclose(r1.replicates, r2.replicates)
    lab = np.array([0] * 10 + [1] * 30)
    r = mg.bootstrap(lambda u: np.mean(u == 0), lab, strata=lab, n_boot=100)
    assert np.allclose(r.replicates, 0.25) and r.se == 0
    per_match = rng.normal(size=(3, 3, 40))
    r = mg.bootstrap(lambda d: d.mean(axis=2), per_match, axis=2, n_boot=50)
    assert r.replicates.shape == (50, 3, 3) and r.estimate.shape == (3, 3)

    def picky(u):
        if u.max() != 19:
            raise RuntimeError("unit 19 missing")
        return u.mean()

    r = mg.bootstrap(picky, np.arange(20.0), n_boot=200, on_error="nan")
    assert 0 < r.n_invalid < 200 and np.isfinite(r.se)
    with pytest.raises(RuntimeError):
        mg.bootstrap(picky, np.arange(20.0), n_boot=50)
    with pytest.raises(ValueError):
        mg.bootstrap(np.mean, np.ones(3), np.ones(4))
