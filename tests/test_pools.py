"""Tests for the development pool F and behavioral identity (negotiation.pools)."""
import importlib.util
import warnings

import pytest

from negotiation import pools
from negotiation.baselines import baseline_specs
from negotiation.discovery_config import STRATUM_H, STRATUM_L, e0_config
from negotiation.harness import spec_fingerprint
from negotiation.parametric import THEORY_PARAMS, parametric_spec
from negotiation.theory_delegates import theory_specs

HAS_LIT = importlib.util.find_spec("negotiation.literature") is not None


def test_dev_pool_strata_and_names():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        specs, strata = pools.dev_pool()
    names = [s.name for s in specs]
    assert len(set(names)) == len(names)
    lf = [n for n in names if strata[n] == STRATUM_L]
    hf = [n for n in names if strata[n] == STRATUM_H]
    assert lf[:13] == list(pools.L_F_BASELINES) + [s.name for s in theory_specs()]
    assert len(hf) == 24
    assert sum(n.startswith("human-B-") for n in hf) == 12
    # every opponent can be fingerprinted from any working directory
    assert all(len(spec_fingerprint(s)) == 64 for s in specs)


def test_pool_fingerprint_stable_and_sensitive():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        s1, t1 = pools.dev_pool()
        s2, t2 = pools.dev_pool()
    assert pools.pool_fingerprint(s1, t1) == pools.pool_fingerprint(s2, t2)
    t3 = dict(t1)
    t3[s1[0].name] = STRATUM_H
    assert pools.pool_fingerprint(s1, t3) != pools.pool_fingerprint(s1, t1)
    assert pools.pool_fingerprint(s1[1:], t1) != pools.pool_fingerprint(s1, t1)


@pytest.mark.skipif(HAS_LIT, reason="negotiation.literature exists")
def test_literature_hook_absent_warns():
    with pytest.warns(RuntimeWarning, match="literature"):
        assert pools.literature_pool() == []
    with pytest.raises(ImportError):
        pools.literature_pool(strict=True)


def test_baseline_aliases_behave_identically_with_claims_off():
    by = {s.name: s for s in baseline_specs()}
    for rep, group in pools.BASELINE_ALIASES.items():
        hs = {pools.behavior_hash(by[n], n=16) for n in group}
        assert len(hs) == 1, (rep, group)
    assert pools.behavior_hash(by["linear"], n=16) != pools.behavior_hash(by["boulware"], n=16)


def test_behavior_hash_identifies_parametric_twins():
    th = {s.name: s for s in theory_specs()}
    for k in ("theory_D", "theory_PP"):
        twin = parametric_spec(THEORY_PARAMS[k], name=f"p_{k}")
        assert pools.behavior_hash(twin, n=16) == pools.behavior_hash(th[k], n=16)
    hs = pools.behavior_hashes([th["theory_D"], th["theory_PP"]], n=16, processes=2)
    assert hs[0] != hs[1]
    assert hs == pools.behavior_hashes([th["theory_D"], th["theory_PP"]], n=16, processes=1)


def test_e0_config():
    cfg = e0_config()
    assert (cfg.T, cfg.q, cfg.K, cfg.claims_enabled) == (20, 0.05, 1, False)
