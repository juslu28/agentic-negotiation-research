"""Development half of the literature library (``negotiation.literature``):
eligibility (firewall), validity / IR / determinism in E0 and the sensitivity
configs, a round robin with the distinct baselines and theory delegates, and a
few spot checks of the specs in ``research/literature_library.md``."""
import json
from pathlib import Path

import numpy as np
import pytest

from negotiation import baselines as bl
from negotiation import firewall as fw
from negotiation import theory_delegates as td
from negotiation.core import EnvConfig
from negotiation.engine import play_matches
from negotiation.literature import DEV_FAMILIES, literature_dev_specs
from negotiation.tournament import round_robin

PLAY = "negotiation.engine:play_matches"
E0 = EnvConfig(q=0.05, claims_enabled=False)
CONFIGS = [E0, EnvConfig(q=0.0, claims_enabled=False), EnvConfig(q=0.10, claims_enabled=False),
           EnvConfig(T=10, q=0.05, claims_enabled=False)]
DUPLICATES = {"truthful_linear", "credulous", "bluffer_final", "bluffer_outside"}   # protocol 4.1
SPECS1 = literature_dev_specs(1)
SPECS2 = literature_dev_specs(2)
LOGF = ("moved", "kind", "price")


def pool():
    """The 9 distinct baselines and the 4 theory delegates."""
    return [s for s in bl.baseline_specs() if s.name not in DUPLICATES] + td.theory_specs()


def test_registry():
    assert len(SPECS1) == len(SPECS2) == len(DEV_FAMILIES) == 9
    names = [s.name for s in SPECS1 + SPECS2]
    assert len(set(names)) == len(names)
    for a, b in zip(SPECS1, SPECS2):
        assert Path(a.meta["source"]).is_file() and a.meta["source"] == b.meta["source"]
        assert a.meta["params"] != b.meta["params"] and a.family == "literature-dev"
        json.dumps(a.meta["params"]), json.dumps(b.meta["params"])
        assert a.build().name == a.name
    with pytest.raises(ValueError):
        literature_dev_specs(3)


def test_distinct_pool_size():
    assert len(pool()) == 13


@pytest.mark.parametrize("spec", SPECS1, ids=lambda s: s.name)
def test_firewall_eligibility(spec):
    """All six checks of protocol section 3, speed at the protocol's n = 10,000 and 1.0 s."""
    opps = fw.default_opponents(include_baselines=False)
    rep = fw.check_strategy(spec, play=PLAY, n=16, opponents=opps, speed_n=10_000, speed_limit=1.0)
    assert rep.passed, rep.format()


@pytest.mark.parametrize("spec", SPECS1 + SPECS2, ids=lambda s: s.name)
def test_valid_ir_deterministic(spec):
    for ci, cfg in enumerate(CONFIGS):
        for o in pool() + [spec]:
            for seller, buyer, side in ((spec, o, "seller"), (o, spec, "buyer")):
                r = play_matches(seller, buyer, cfg, 120, 7 + ci, record=True)
                assert getattr(r, f"invalid_{side}") == 0 and getattr(r, f"ir_violations_{side}") == 0, \
                    (cfg, o.name, side)
                assert (getattr(r, f"{side}_payoff") >= 0).all()
                if o.name in ("linear", "theory_AGD"):
                    r2 = play_matches(seller, buyer, cfg, 120, 7 + ci, record=True)
                    la, lb = getattr(r, f"{side}_log"), getattr(r2, f"{side}_log")
                    assert all(np.array_equal(getattr(la, f), getattr(lb, f)) for f in LOGF)


def test_round_robin_with_pool():
    specs = SPECS1 + pool()
    res = round_robin(specs, E0, n=150, seed=20261129, processes=1)
    k = len(SPECS1)
    assert res.M.shape == (len(specs), len(specs)) and np.isfinite(res.M).all()
    assert (res.M[:k] >= 0).all()


def test_gjerstad_dickhaut_opens_at_posted_price():
    """With no history the belief equals the prior, so the opening ask is the optimal posted price."""
    spec = next(s for s in SPECS1 if "gjerstad" in s.name)
    c = np.arange(100) + 0.5
    r = play_matches(spec, bl.hardliner_spec(), E0, 100, 0, record=True,
                     seller_values=c[:, None], buyer_values=np.full((100, 1), 99.5))
    np.testing.assert_array_equal(r.seller_log.price[:, 0, 0], td.optimal_posted_price("seller", c, E0))


def test_focal_point_self_play_meets_at_50():
    spec = next(s for s in SPECS1 if "focal" in s.name)
    r = play_matches(spec, spec, EnvConfig(q=0.0, claims_enabled=False), 1, 0, record=True,
                     seller_values=np.array([[30.5]]), buyer_values=np.array([[70.5]]))
    assert r.deal[0, 0] and r.price[0, 0] == 50
