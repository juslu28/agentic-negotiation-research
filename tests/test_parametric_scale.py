"""Point-valued parametric parameters rescale with the price range (S3, doubled scale)."""
import numpy as np
import pytest

from negotiation import baselines as bl
from negotiation import parametric as pm
from negotiation.discovery_config import double_scale_config
from negotiation.engine import play_matches
from negotiation.theory_delegates import theory_specs

TH = {s.name: s for s in theory_specs()}


def _same(a, b, x, y, cfg, opps):
    for o in opps:
        for s_, b_, side in ((a, o, "seller"), (o, a, "buyer")):
            r1 = play_matches(s_, b_, cfg, 200, 3, record=True)
            r2 = play_matches(b if s_ is a else o, b if b_ is a else o, cfg, 200, 3, record=True)
            log1, log2 = getattr(r1, f"{side}_log"), getattr(r2, f"{side}_log")
            assert np.array_equal(log1.kind, log2.kind) and np.array_equal(log1.price, log2.price), (x, y, o.name)
            assert np.array_equal(r1.price, r2.price)


@pytest.mark.parametrize("name", ["theory_D", "theory_PP", "theory_CSB", "theory_AGD"])
def test_theory_twins_at_double_scale(name):
    cfg = double_scale_config()
    opps = [bl.boulware_spec(), bl.conceder_spec(), bl.hardliner_spec(),
            pm.parametric_spec(np.random.default_rng(1).random(pm.DIM), name="rnd")]
    _same(pm.parametric_spec(pm.THEORY_PARAMS[name], name="par"), TH[name], "par", name, cfg, opps)


def test_static_shade_scales_with_price_range():
    cfg = double_scale_config()
    assert pm.point_scale(cfg) == 2.0
    par = pm.parametric_spec(pm.ParametricParams(psi=0.2, shade=7.0), name="par")
    _same(par, bl.time_dependent_spec(psi=0.2, shading=14), "par", "td14", cfg, [bl.linear_spec(), bl.hardliner_spec()])
    assert pm.scaled_point_params(pm.ParametricParams(shade=7.0), cfg)["shade"] == 14.0
