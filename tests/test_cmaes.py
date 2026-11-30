"""Tests for the numpy CMA-ES + random search."""
import json

import numpy as np

from negotiation import discovery_config as dc
from negotiation.cmaes import CMAES, mirror, run_search


def _sphere(xstar):
    return lambda X: -np.sum((np.asarray(X) - xstar) ** 2, axis=1)


def test_mirror():
    x = np.array([-0.2, 0.3, 1.2, 2.5, -1.4])
    assert np.allclose(mirror(x), [0.2, 0.3, 0.8, 0.5, 0.6])


def test_defaults_match_hansen_table():
    p = dc.cma_defaults(26)
    assert (p["lam"], p["mu"]) == (13, 6)
    assert abs(sum(p["weights"]) - 1) < 1e-12 and p["n_random"] == 3
    assert 0 < p["c1"] < p["cmu"] + p["c1"] <= 1


def test_converges_on_sphere_and_spends_exact_budget():
    xstar = np.array([0.2, 0.7, 0.9, 0.4, 0.05])
    es = CMAES(5, seed=1)
    hist = run_search(es, _sphere(xstar), 803, search_rng=np.random.default_rng(2))
    assert len(hist) == 803
    assert sum(s == "random" for _, _, s in hist) / len(hist) > 0.15
    best = max(hist, key=lambda r: r[1])
    assert np.linalg.norm(best[0] - xstar) < 0.02
    assert all(np.all((x >= 0) & (x <= 1)) for x, _, _ in hist)


def test_state_round_trip_resumes_exactly():
    xstar = np.full(4, 0.3)
    a = CMAES(4, seed=7)
    ra = np.random.default_rng(3)
    h1 = run_search(a, _sphere(xstar), 70, search_rng=ra)
    state = json.loads(json.dumps(a.to_dict()))
    rstate = json.loads(json.dumps(ra.bit_generator.state))
    h2 = run_search(a, _sphere(xstar), 70, search_rng=ra)
    b = CMAES.from_dict(state)
    rb = np.random.Generator(np.random.PCG64())
    rb.bit_generator.state = rstate
    h2b = run_search(b, _sphere(xstar), 70, search_rng=rb)
    assert all(np.array_equal(x, y) and f == g for (x, f, _), (y, g, _) in zip(h2, h2b))
    assert len(h1) == 70


def test_initial_points_evaluated_first():
    es = CMAES(3, seed=0)
    init = [np.array([0.1, 0.2, 0.3])]
    hist = run_search(es, _sphere(np.zeros(3)), 5, search_rng=np.random.default_rng(0), initial=init)
    assert hist[0][2] == "initial" and np.array_equal(hist[0][0], init[0])
    assert [s for _, _, s in hist[1:]] == ["cma-partial"] * 4
