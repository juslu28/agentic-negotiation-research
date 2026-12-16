"""Tests of the iteration-2 environment E2: ordered values (a deal is always possible), five rounds, no
breakdown, the share-of-pie scale, and that iteration 1's E0 draws are unchanged."""
import numpy as np
import pytest

from negotiation.core import EnvConfig, NO_PRICE
from negotiation.e2 import E2, expected_pie, make_e2, points_from_share, share_pct
from negotiation.engine import draw_match_randomness, play_matches
from negotiation.baselines import hardliner_spec, linear_spec


def test_e2_parameters():
    assert (E2.T, E2.q, E2.K, E2.claims_enabled, E2.value_mode, E2.name) == (10, 0.0, 1, False, "ordered", "E2")
    with pytest.raises(ValueError):
        EnvConfig(value_mode="sorted")
    with pytest.raises(ValueError):
        EnvConfig(value_mode="ordered", buyer_value_grid=(1.0, 2.0))


def test_ordered_draws_always_allow_a_deal_and_are_uniform_over_pairs():
    c, v, _ = draw_match_randomness(E2, 200_000, seed=7)
    assert (v > c).all()
    g = E2.cost_grid
    assert set(np.unique(c)) <= set(g) and set(np.unique(v)) <= set(g)
    # marginals of the min and max of two distinct uniform points: P(min = g_i) = 2(n-1-i)/(n(n-1))
    n = g.size
    i = np.searchsorted(g, c[:, 0])
    p_min = np.bincount(i, minlength=n) / i.size
    expect = 2 * (n - 1 - np.arange(n)) / (n * (n - 1))
    assert np.abs(p_min - expect).max() < 0.002
    assert abs((v - c).mean() - expected_pie(E2)) < 0.15


def test_ordered_draws_are_deterministic():
    a = draw_match_randomness(E2, 1000, seed=11)
    b = draw_match_randomness(E2, 1000, seed=11)
    assert all(np.array_equal(x, y) for x, y in zip(a, b))


def test_e0_draws_are_unchanged():
    """The independent mode (iteration 1) must draw exactly as before the ordered mode existed."""
    e0 = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0")
    c, v, u = draw_match_randomness(e0, 5, seed=123)
    rc = np.random.default_rng(np.random.SeedSequence([123, 0]).spawn(3)[0])
    rv = np.random.default_rng(np.random.SeedSequence([123, 0]).spawn(3)[1])
    g = e0.cost_grid
    assert np.array_equal(c[:, 0], g[rc.integers(0, g.size, size=5)])
    assert np.array_equal(v[:, 0], g[rv.integers(0, g.size, size=5)])


def test_expected_pie_and_share_scale():
    assert expected_pie(E2) == pytest.approx(101 / 3, abs=1e-9)
    e0 = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0")
    assert expected_pie(e0) == pytest.approx(16.665, abs=1e-3)
    assert share_pct(expected_pie(E2) / 2) == pytest.approx(50.0)
    assert points_from_share(share_pct(7.5)) == pytest.approx(7.5)


def test_five_rounds_and_final_response_in_e2():
    """Two hardliners never agree; time-dependent strategies close by the final response; E2 games end by
    turn 10 and never by breakdown (q = 0)."""
    hard = hardliner_spec()                       # demands own value +/- 25: trade only if the pie is >= 50
    r = play_matches(hard, hard, E2, 2000, seed=3)
    c, v, _ = draw_match_randomness(E2, 2000, seed=3)
    assert r.deal.any() and ((v - c)[r.deal] >= 50).all()
    lin = linear_spec()
    r = play_matches(lin, lin, E2, 2000, seed=4)
    assert r.deal.mean() > 0.9 and (r.end_turn <= E2.T).all()
    assert (r.price[r.deal] >= 0).all()
    small = make_e2(T=4)
    assert small.T == 4 and small.value_mode == "ordered"
