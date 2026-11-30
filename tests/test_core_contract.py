"""Smoke tests for the shared strategy contract in negotiation.core."""
import numpy as np
import pytest

from negotiation import core


def test_default_config_matches_e0():
    cfg = core.EnvConfig()
    assert cfg.T == 20 and cfg.K == 1
    assert cfg.price_min == 0 and cfg.price_max == 100
    grid = cfg.value_grid
    assert grid.shape == (100,) and grid[0] == 0.5 and grid[-1] == 99.5
    assert cfg.mover(0) == core.SELLER and cfg.mover(1) == core.BUYER
    assert cfg.mover(cfg.T) == core.SELLER  # final response


@pytest.mark.parametrize("bad", [dict(T=19), dict(T=0), dict(q=1.0), dict(K=0)])
def test_config_validation(bad):
    with pytest.raises(ValueError):
        core.EnvConfig(**bad)


def test_actions_defaults():
    a = core.Actions.offers(np.array([10, 20]))
    assert a.kind.tolist() == [core.OFFER, core.OFFER]
    assert a.claim.tolist() == [0, 0] and a.claim_value.tolist() == [0, 0]
