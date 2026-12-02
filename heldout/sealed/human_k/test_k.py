"""Tests for variant K (SEALED). Run from this folder:

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<repo>/src:. python -m pytest -q -p no:cacheprovider test_k.py
"""
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fit_k  # noqa: E402
import human_k  # noqa: E402
import kdata  # noqa: E402
from negotiation import core  # noqa: E402
from negotiation.core import (ACCEPT, BUYER, CLAIM_NONE, NO_PRICE, OFFER, SELLER, WALK,  # noqa: E402
                              EnvConfig, GameStart, MatchInfo, TurnObs)

CELLS = list(kdata.CELLS)


def _strategy(role, values, cell, seed=0, cfg=None, level="value"):
    cfg = cfg or EnvConfig(claims_enabled=False)
    s = human_k.HumanK(human_k.DEV_FILE, cell, "k", level)
    s.reset_match(MatchInfo(role, len(values), cfg, np.random.default_rng(seed)))
    s.start_game(GameStart(0, np.asarray(values, float)))
    return s


def _history(rng, n, t, cfg, role, lim):
    offers = np.full((n, cfg.T), NO_PRICE, np.int64)
    par = 0 if role == SELLER else 1
    for s in range(t):
        if s % 2 == par:
            if role == SELLER:
                hi = 100 if s < 2 else offers[:, s - 2]
                offers[:, s] = rng.integers(np.minimum(lim, hi), hi + 1)
            else:
                lo = 0 if s < 2 else offers[:, s - 2]
                offers[:, s] = rng.integers(lo, np.maximum(lim, lo) + 1)
        else:
            offers[:, s] = rng.integers(0, 101, n)
    claims = rng.integers(0, core.N_CLAIMS, (n, cfg.T)).astype(np.int8)
    claims[offers == NO_PRICE] = 0
    return offers, claims


def _obs(t, offers, claims, cfg):
    n = offers.shape[0]
    st = offers[:, t - 1] if t >= 1 else np.full(n, NO_PRICE)
    own = offers[:, t - 2] if t >= 2 else np.full(n, NO_PRICE)
    return TurnObs(t, 0, t == cfg.T, np.ones(n, bool), st.copy(), own.copy(), offers.copy(),
                   claims.copy(), np.zeros_like(offers))


def test_profile_file():
    _, rec = human_k.load_file(human_k.DEV_FILE)
    assert rec["meta"]["fitted_on"] == "DEV" and rec["cells"] == CELLS
    assert rec["meta"]["n_decisions"] == {"seller": 2700, "buyer": 1651}
    assert len(human_k.k_profile_specs()) == 12


@pytest.mark.parametrize("level", ["value", "listing"])
@pytest.mark.parametrize("cell", CELLS)
@pytest.mark.parametrize("role", [SELLER, BUYER])
def test_valid_and_individually_rational(role, cell, level):
    cfg = EnvConfig(claims_enabled=False)
    rng = np.random.default_rng(7)
    n = 300
    values = rng.integers(0, 100, n) + 0.5
    s = _strategy(role, values, cell, 3, cfg, level)
    lim = np.ceil(values).astype(int) if role == SELLER else np.floor(values).astype(int)
    for t in (range(0, cfg.T + 1, 2) if role == SELLER else range(1, cfg.T, 2)):
        offers, claims = _history(rng, n, t, cfg, role, lim)
        o = _obs(t, offers, claims, cfg)
        a = s.act(o)
        k, p = a.kind, a.price
        assert set(np.unique(k)) <= {OFFER, ACCEPT, WALK}
        if t == 0:
            assert not np.any(k == ACCEPT)
        if t == cfg.T:
            assert np.all(k != OFFER)
        off, acc = k == OFFER, k == ACCEPT
        assert np.all((p[off] >= 0) & (p[off] <= 100))
        assert np.all(a.claim == CLAIM_NONE)
        if role == SELLER:
            assert np.all(p[off] >= lim[off]) and np.all(o.standing[acc] >= lim[acc])
            if t >= 2:
                assert np.all(p[off] > o.standing[off])
        else:
            assert np.all(p[off] <= lim[off]) and np.all(o.standing[acc] <= lim[acc])
            assert np.all(p[off] < o.standing[off])


@pytest.mark.parametrize("role", [SELLER, BUYER])
def test_deterministic_and_claims_ignored(role):
    rng = np.random.default_rng(1)
    n = 500
    values = rng.integers(0, 100, n) + 0.5
    lim = np.ceil(values).astype(int) if role == SELLER else np.floor(values).astype(int)
    for t in (0, 2, 6) if role == SELLER else (1, 3, 7):
        for cfg in (EnvConfig(claims_enabled=False), EnvConfig(claims_enabled=True)):
            offers, claims = _history(rng, n, t, cfg, role, lim)
            outs = []
            for g, cl in ((1, claims), (2, np.zeros_like(claims))):
                np.random.seed(g)                    # global RNG must not matter
                a = _strategy(role, values, CELLS[3], 9, cfg).act(_obs(t, offers, cl, cfg))
                outs.append((a.kind.copy(), a.price.copy()))
            assert np.array_equal(outs[0][0], outs[1][0]) and np.array_equal(outs[0][1], outs[1][1])


def test_seller_opening_is_randomized_markup_on_cost():
    cfg = EnvConfig(claims_enabled=False)
    n = 5000
    empty = (np.full((n, cfg.T), NO_PRICE), np.zeros((n, cfg.T), np.int8))
    a = _strategy(SELLER, np.full(n, 40.5), CELLS[0], 2, cfg).act(_obs(0, *empty, cfg))
    assert a.price.min() >= 41 and 50 <= np.median(a.price) <= 75
    assert np.std(a.price) > 3                      # markup varies from game to game


def test_heldout_fit_refused_before_freeze():
    for allow in (False, True):
        with pytest.raises(PermissionError):
            fit_k.fit("heldout", allow_heldout=allow, write=False)


def test_engine_valid_ir_deterministic():
    from negotiation import baselines, engine
    from negotiation.theory_delegates import theory_specs
    cfg = EnvConfig(q=0.05, claims_enabled=False)
    opps = baselines.baseline_specs()[:4] + list(theory_specs())
    for h in human_k.k_profile_specs()[::3]:
        for o in opps:
            for s_, b_, side in ((h, o, "seller"), (o, h, "buyer")):
                r1 = engine.play_matches(s_, b_, cfg, n=300, seed=4)
                r2 = engine.play_matches(s_, b_, cfg, n=300, seed=4)
                assert getattr(r1, f"invalid_{side}") == 0
                assert getattr(r1, f"ir_violations_{side}") == 0
                assert np.array_equal(r1.price, r2.price) and np.array_equal(r1.end_reason, r2.end_reason)
