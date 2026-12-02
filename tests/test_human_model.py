"""HumanCalibrated: act() on synthetic observations, profile file, engine integration."""
import importlib.util
import json

import numpy as np
import pytest

from negotiation import core
from negotiation.core import (ACCEPT, BUYER, CLAIM_NONE, NO_PRICE, OFFER, SELLER, WALK,
                              EnvConfig, GameStart, MatchInfo, TurnObs)
from negotiation.data import fit_human as fh
from negotiation.data.raw import raw_available
from negotiation.opponents import human

PROFILES = human.load_profiles()
NAMES = sorted(PROFILES)


def _strategy(role, values, params=None, seed=0, cfg=None, variant="A"):
    cfg = cfg or EnvConfig()
    s = human.HumanCalibrated(params or PROFILES[NAMES[0]], variant=variant)
    s.reset_match(MatchInfo(role, len(values), cfg, np.random.default_rng(seed)))
    s.start_game(GameStart(0, np.asarray(values, float)))
    return s


def _random_history(rng, n, t, cfg, own_role, lim):
    """Random alternating offers for turns < t; the model's own past offers are
    individually rational and never retreat; the opponent's are arbitrary."""
    offers = np.full((n, cfg.T), NO_PRICE, np.int64)
    own_par = 0 if own_role == SELLER else 1
    for s in range(t):
        if s % 2 == own_par:
            if own_role == SELLER:
                lo = lim if s < 2 else lim
                hi = 100 if s < 2 else offers[:, s - 2]
                offers[:, s] = rng.integers(np.minimum(lo, hi), hi + 1)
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
    standing = offers[:, t - 1] if t >= 1 else np.full(n, NO_PRICE)
    own = offers[:, t - 2] if t >= 2 else np.full(n, NO_PRICE)
    return TurnObs(t, 0, t == cfg.T, np.ones(n, bool), standing.copy(), own.copy(),
                   offers.copy(), claims.copy(), np.zeros_like(offers))


def test_profile_file_is_well_formed():
    rec = json.loads(human.DEV_PROFILES_PATH.read_text())
    assert rec["meta"]["fitted_on"] == "DEV"
    assert len(rec["profiles"]) >= 12
    for name, p in rec["profiles"].items():
        for role in ("seller", "buyer"):
            par = p["params"][role]
            assert np.all(np.diff(par["kappa_q"]) >= -1e-12)
            assert 0 <= min(par["kappa_q"]) and max(par["kappa_q"]) <= 1
            for pos in ("first", "later"):
                ps = list(par[f"claim_{pos}"].values())
                assert all(0 <= x <= 1 for x in ps) and sum(ps) < 1
        assert np.all(np.diff(p["params"]["buyer"]["rho1_q"]) >= -1e-12)
        assert 0 <= p["params"]["buyer"]["open_accept"] < 1


@pytest.mark.parametrize("variant", ["A", "B"])
@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("role", [SELLER, BUYER])
def test_act_valid_and_individually_rational(name, role, variant):
    cfg = EnvConfig()
    rng = np.random.default_rng(123)
    n = 400
    values = rng.integers(0, 100, n) + 0.5
    s = _strategy(role, values, PROFILES[name], seed=5, cfg=cfg, variant=variant)
    lim = np.ceil(values).astype(int) if role == SELLER else np.floor(values).astype(int)
    turns = range(0, cfg.T + 1, 2) if role == SELLER else range(1, cfg.T, 2)
    for t in turns:
        offers, claims = _random_history(rng, n, t, cfg, role, lim)
        obs = _obs(t, offers, claims, cfg)
        a = s.act(obs)
        k, p = a.kind, a.price
        assert set(np.unique(k)) <= {OFFER, ACCEPT, WALK}
        if t == 0:
            assert not np.any(k == ACCEPT)
        if t == cfg.T:
            assert np.all((k == ACCEPT) | (k == WALK))
        off = k == OFFER
        assert np.all((p[off] >= cfg.price_min) & (p[off] <= cfg.price_max))
        acc = k == ACCEPT
        if role == SELLER:
            assert np.all(p[off] >= lim[off]) and np.all(obs.standing[acc] >= lim[acc])
            if t >= 2:   # a counter never crosses the standing offer
                assert np.all(p[off] > obs.standing[off])
        else:
            assert np.all(p[off] <= lim[off]) and np.all(obs.standing[acc] <= lim[acc])
            assert np.all(p[off] < obs.standing[off])
        assert np.all(a.claim[~off] == CLAIM_NONE)


def test_act_deterministic_given_rng_and_ignores_global_rng():
    cfg = EnvConfig()
    rng = np.random.default_rng(9)
    n = 300
    values = rng.integers(0, 100, n) + 0.5
    lim = np.floor(values).astype(int)
    offers, claims = _random_history(rng, n, 5, cfg, BUYER, lim)
    out = []
    for g in (1, 2):
        np.random.seed(g)       # the global RNG must not matter
        s = _strategy(BUYER, values, seed=42, cfg=cfg)
        a = s.act(_obs(5, offers, claims, cfg))
        out.append((a.kind.copy(), a.price.copy(), a.claim.copy()))
    for x, y in zip(*out):
        assert np.array_equal(x, y)


def test_seller_opening_and_lowball_response():
    cfg = EnvConfig()
    n = 2000
    s = _strategy(SELLER, np.full(n, 20.5), seed=1, cfg=cfg)
    a = s.act(_obs(0, np.full((n, cfg.T), NO_PRICE), np.zeros((n, cfg.T), np.int8), cfg))
    assert np.all(a.kind == OFFER) and np.median(a.price) == 100 and a.price.min() >= 21
    # a seller with cost above the price range must walk
    s2 = _strategy(SELLER, np.full(3, 100.5), seed=1, cfg=cfg)
    a2 = s2.act(_obs(0, np.full((3, cfg.T), NO_PRICE), np.zeros((3, cfg.T), np.int8), cfg))
    assert np.all(a2.kind == WALK)


def test_buyer_opening_scales_with_ask_and_value():
    cfg = EnvConfig()
    n = 4000
    for ask, v, lo, hi in ((100, 100.5, 55, 85), (60, 100.5, 33, 51), (100, 40.5, 20, 40)):
        s = _strategy(BUYER, np.full(n, v), seed=3, cfg=cfg)
        offers = np.full((n, cfg.T), NO_PRICE)
        offers[:, 0] = ask
        a = s.act(_obs(1, offers, np.zeros((n, cfg.T), np.int8), cfg))
        med = np.median(a.price[a.kind == OFFER])
        assert lo <= med <= hi, (ask, v, med)
        assert np.mean(a.kind == ACCEPT) < 0.2


def test_claims_disabled():
    cfg = EnvConfig(claims_enabled=False)
    n = 3000
    s = _strategy(SELLER, np.full(n, 0.5), seed=4, cfg=cfg)
    a = s.act(_obs(0, np.full((n, cfg.T), NO_PRICE), np.zeros((n, cfg.T), np.int8), cfg))
    assert np.all(a.claim == CLAIM_NONE)


def test_self_play_matches_cb_situation():
    """The pooled profile playing itself in the CB situation (no binding
    limits) reproduces DEV medians (in-sample check; CV is in the audit)."""
    rec = json.loads(human.DEV_PROFILES_PATH.read_text())
    par = rec["pooled"]["params"]
    st = fh.moves_stats(fh.simulate(par, par, n=3000, seed=11))
    assert 0.66 <= st["rho1_median"] <= 0.76
    assert 0.84 <= st["seller_counter_median"] <= 0.92
    assert 0.80 <= st["final_ratio_median"] <= 0.90
    assert 0.85 <= st["deal_rate"] <= 0.97


def test_e0_play_respects_ir():
    rec = json.loads(human.DEV_PROFILES_PATH.read_text())
    par = rec["profiles"][NAMES[0]]["params"]
    rng = np.random.default_rng(2)
    n = 3000
    c, v = rng.integers(0, 100, n) + 0.5, rng.integers(0, 100, n) + 0.5
    mvs = fh.simulate(par, par, n=n, seed=3, costs=c, values=v)
    for i, mv in enumerate(mvs):
        if mv[-1].kind == "accept":
            p = round(mv[-1].ratio * 100)
            assert c[i] <= p <= v[i]


# --- integration with the engine (built in parallel; skipped if absent) --------
HAS_ENGINE = importlib.util.find_spec("negotiation.engine") is not None
needs_engine = pytest.mark.skipif(not HAS_ENGINE, reason="negotiation.engine not available")


@needs_engine
def test_engine_profiles_play_validly_and_deterministically():
    from negotiation import engine
    specs = human.profile_specs()
    cfg = EnvConfig(q=0.05)
    for s_spec, b_spec in zip(specs, specs[1:] + specs[:1]):
        r1 = engine.play_matches(s_spec, b_spec, cfg, n=500, seed=17)
        r2 = engine.play_matches(s_spec, b_spec, cfg, n=500, seed=17)
        assert r1.invalid_seller == r1.invalid_buyer == 0
        assert r1.ir_violations_seller == r1.ir_violations_buyer == 0
        assert np.array_equal(r1.price, r2.price) and np.array_equal(r1.deal, r2.deal)
        assert 0.15 < r1.deal.mean() < 0.5     # gains from trade exist in ~half the pairs


@pytest.mark.skipif(not raw_available(),
                    reason="raw CraigslistBargain data absent")
def test_refit_reproduces_committed_dev_profiles():
    rec = fh.fit_dev_profiles(write=False)
    committed = json.loads(fh.DEV_PROFILES.read_text())
    assert json.loads(json.dumps(rec, sort_keys=True)) == committed


def test_heldout_fit_is_guarded_before_freeze(monkeypatch, tmp_path):
    from negotiation.data import craigslist as cl
    monkeypatch.setattr(cl, "FREEZE_MANIFEST", tmp_path / "manifest.json")   # simulate "before the freeze"
    with pytest.raises(cl.HeldoutAccessError):
        fh.fit_heldout_profiles(allow_heldout=True, write=False)


@needs_engine
@pytest.mark.parametrize("cfg", [EnvConfig(q=0.05), EnvConfig(q=0.0, K=3),
                                 EnvConfig(q=0.05, claims_enabled=False)],
                         ids=["E0", "K3_q0", "no_claims"])
@pytest.mark.parametrize("variant", ["A", "B"])
def test_engine_profiles_vs_baselines_valid_ir_deterministic(cfg, variant):
    """Every profile against every baseline, in both roles, on the real engine."""
    from negotiation import baselines, engine
    for h in human.profile_specs(variant=variant):
        for b in baselines.baseline_specs():
            for s_spec, b_spec, side in ((h, b, "seller"), (b, h, "buyer")):
                r1 = engine.play_matches(s_spec, b_spec, cfg, n=200, seed=31)
                assert getattr(r1, f"invalid_{side}") == 0, (h.name, b.name, side)
                assert getattr(r1, f"ir_violations_{side}") == 0, (h.name, b.name, side)
                r2 = engine.play_matches(s_spec, b_spec, cfg, n=200, seed=31)
                assert np.array_equal(r1.price, r2.price) and np.array_equal(r1.end_reason, r2.end_reason)


@needs_engine
def test_round_robin_accepts_profiles():
    from negotiation import baselines, tournament
    specs = human.profile_specs()[:3] + baselines.baseline_specs()[:3]
    res = tournament.round_robin(specs, EnvConfig(q=0.05), n=200, seed=5, processes=1)
    assert res.M.shape == (6, 6) and np.all(np.isfinite(res.M))
    assert res.stats["invalid_rate"][:3, :3].max() == 0 if "invalid_rate" in res.stats else True



# --- variants and claims off ----------------------------------------------------
def _act_all(s, t, offers, claims, cfg):
    a = s.act(_obs(t, offers, claims, cfg))
    return a.kind.copy(), a.price.copy(), a.claim.copy(), a.claim_value.copy()


def test_variant_a_is_default_and_names():
    a_specs, b_specs = human.profile_specs(), human.profile_specs(variant="B")
    assert [s.name for s in a_specs] == ["human-" + n for n in NAMES]
    assert [s.name for s in b_specs] == ["human-B-" + n for n in NAMES]
    assert a_specs[0].build().variant == "A" and b_specs[0].build().variant == "B"
    with pytest.raises(ValueError):
        human.HumanCalibrated(PROFILES[NAMES[0]], variant="C")
    cfg = EnvConfig()
    rng = np.random.default_rng(3)
    n = 500
    values = rng.integers(0, 100, n) + 0.5
    lim = np.floor(values).astype(int)
    offers, claims = _random_history(rng, n, 7, cfg, BUYER, lim)
    x = _act_all(_strategy(BUYER, values, seed=8, cfg=cfg), 7, offers, claims, cfg)
    s = human.HumanCalibrated(PROFILES[NAMES[0]])          # default = A
    s.reset_match(MatchInfo(BUYER, n, cfg, np.random.default_rng(8)))
    s.start_game(GameStart(0, values))
    y = _act_all(s, 7, offers, claims, cfg)
    assert all(np.array_equal(u, v) for u, v in zip(x, y))


def test_variant_b_opening_is_anchored_to_cost():
    cfg = EnvConfig(claims_enabled=False)
    n = 4000
    par = PROFILES[NAMES[0]]
    theta = par["seller"]["variant_B"]["reservation_ratio"]
    empty = (np.full((n, cfg.T), NO_PRICE), np.zeros((n, cfg.T), np.int8))
    for cost in (10.5, 30.5, 90.5):
        a_open = _act_all(_strategy(SELLER, np.full(n, cost), par, 2, cfg, "A"), 0, *empty, cfg)[1]
        b_open = _act_all(_strategy(SELLER, np.full(n, cost), par, 2, cfg, "B"), 0, *empty, cfg)[1]
        assert np.median(a_open) == 100
        target = min(100, cost / theta)
        assert abs(np.median(b_open) - target) <= 2, (cost, np.median(b_open), target)
        assert b_open.min() >= np.ceil(cost)


@pytest.mark.parametrize("role", [SELLER, BUYER])
def test_variant_b_caps_late_walk_hazard(role):
    """At round >= 3 against a stubborn opponent (large gap), B walks at most at
    its cap; A walks more often."""
    cfg = EnvConfig(claims_enabled=False)
    n = 20000
    par = PROFILES[NAMES[0]]
    cap = par[role]["variant_B"]["walk_cap"]
    offers = np.full((n, cfg.T), NO_PRICE)
    if role == SELLER:     # seller asked 100, 90, 85; buyer stuck at 10; seller moves at t=6
        offers[:, :6] = [100, 10, 90, 10, 85, 10]
        t, values = 6, np.full(n, 0.5)
    else:                  # seller stuck at 100; buyer offered 10, 15, 20; buyer moves at t=7
        offers[:, :7] = [100, 10, 100, 15, 100, 20, 100]
        t, values = 7, np.full(n, 100.5)
    claims = np.zeros((n, cfg.T), np.int8)
    walk = {}
    for v in ("A", "B"):
        k = _act_all(_strategy(role, values, par, 4, cfg, v), t, offers, claims, cfg)[0]
        walk[v] = np.mean(k == WALK)
    assert walk["B"] <= cap + 0.02
    assert walk["A"] > walk["B"] + 0.05


@pytest.mark.parametrize("variant", ["A", "B"])
@pytest.mark.parametrize("role", [SELLER, BUYER])
def test_claims_off_attaches_none_and_ignores_claim_record(variant, role):
    cfg = EnvConfig(claims_enabled=False)
    rng = np.random.default_rng(11)
    n = 600
    values = rng.integers(0, 100, n) + 0.5
    lim = np.ceil(values).astype(int) if role == SELLER else np.floor(values).astype(int)
    turns = range(0, cfg.T + 1, 2) if role == SELLER else range(1, cfg.T, 2)
    for t in turns:
        offers, claims = _random_history(rng, n, t, cfg, role, lim)
        x = _act_all(_strategy(role, values, seed=6, cfg=cfg, variant=variant), t, offers, claims, cfg)
        y = _act_all(_strategy(role, values, seed=6, cfg=cfg, variant=variant), t, offers,
                     np.zeros_like(claims), cfg)
        assert all(np.array_equal(u, w) for u, w in zip(x, y)), t
        assert np.all(x[2] == CLAIM_NONE) and np.all(x[3] == 0)
