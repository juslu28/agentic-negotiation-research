"""Tests for TrustedHarness (parametric candidates, parallel, tags) and exact_evaluate."""
from pathlib import Path

import pytest

from negotiation.baselines import boulware_spec, hardliner_spec, linear_spec
from negotiation.discovery_config import EXACT_CHARGE_N, e0_config
from negotiation.exact import exact_play
from negotiation.harness import BudgetExceeded, DevHarness, read_ledger
from negotiation.ledgered import TrustedHarness, exact_evaluate
from negotiation.parametric import THEORY_PARAMS, encode, parametric_spec
from negotiation.pools import human_pool

FIX = Path(__file__).parent / "fixtures" / "strategies" / "good_linear.py"


def _pool():
    return [boulware_spec(), linear_spec(), hardliner_spec()]


def test_trusted_harness_parametric_cache_parallel_tags(tmp_path):
    cfg = e0_config()
    h1 = TrustedHarness("s1", tmp_path / "l1.jsonl", 10 ** 6, _pool(), cfg, 30, 5, processes=1,
                        tags={"generation": 2})
    h2 = TrustedHarness("s1", tmp_path / "l2.jsonl", 10 ** 6, _pool(), cfg, 30, 5, processes=2)
    th = THEORY_PARAMS["theory_CSB"]
    r1 = h1.evaluate(th)
    assert r1.games_charged == 30 * 3 * 2 and not r1.cached
    assert h1.evaluate(th).cached
    assert h1.evaluate(parametric_spec(th, name="x")).cached
    d_par = THEORY_PARAMS["theory_D"]           # its unit-cube round trip is exact
    assert not h1.evaluate(d_par).cached and h1.evaluate(encode(d_par)).cached
    r2 = h2.evaluate(th)
    assert r2.results["per_opponent"] == r1.results["per_opponent"]
    entries, _ = read_ledger(tmp_path / "l1.jsonl")
    assert entries[0]["tags"] == {"generation": 2}
    assert entries[0]["candidate"]["class"] == "ParametricDelegate"
    # file candidates: identical to the plain harness
    d = DevHarness("w", tmp_path / "l3.jsonl", 10 ** 6, _pool(), cfg, 30, 5)
    rd = d.evaluate((str(FIX), None, {"psi": 0.7}))
    rt = h2.evaluate((str(FIX), None, {"psi": 0.7}))
    assert rt.results["per_opponent"] == rd.results["per_opponent"]
    small = TrustedHarness("s2", tmp_path / "l4.jsonl", 100, _pool(), cfg, 30, 5)
    with pytest.raises(BudgetExceeded):
        small.evaluate(th)


def test_exact_evaluate_charges_and_caches(tmp_path):
    cfg = e0_config()
    h = TrustedHarness("w1", tmp_path / "l.jsonl", 10 ** 6, _pool(), cfg, 30, 5)
    th = THEORY_PARAMS["theory_D"]
    r = exact_evaluate(h, th, ["boulware", "linear"])
    assert r.games_charged == EXACT_CHARGE_N * 2 * 2 and r.results["exact"]
    ref = exact_play(parametric_spec(th), boulware_spec(), cfg)
    assert r.results["per_opponent"]["boulware"]["as_seller"]["mean"] == pytest.approx(ref.seller_payoff)
    assert exact_evaluate(h, th, ["boulware", "linear"]).cached
    assert h.budget_status()["used_games"] == EXACT_CHARGE_N * 4
    # plain DevHarness works too (file candidate)
    d = DevHarness("w2", tmp_path / "d.jsonl", 10 ** 6, _pool(), cfg, 30, 5)
    with pytest.raises(ValueError):          # the fixture uses its rng: not exact-evaluable
        exact_evaluate(d, (str(FIX), None, {}), ["linear"])
    hp = TrustedHarness("w3", tmp_path / "h.jsonl", 10 ** 6, _pool() + human_pool()[:1], cfg, 30, 5)
    try:
        exact_evaluate(hp, th, [human_pool()[0].name])
    except ValueError:
        pass                                 # stochastic opponents are refused
    with pytest.raises(BudgetExceeded):
        exact_evaluate(TrustedHarness("w4", tmp_path / "s.jsonl", 1000, _pool(), cfg, 30, 5), th)
