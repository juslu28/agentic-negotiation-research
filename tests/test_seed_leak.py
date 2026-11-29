"""Regression tests for the match-seed leak found by the 2026-11-29 code audit.

The engine used to give each strategy ``default_rng(SeedSequence([seed, 1 | 2]))``, so
``rng.bit_generator.seed_seq.entropy[0]`` was the match seed, from which a strategy could
recompute both sides' private values and the breakdown draws (``bad_seed_peeker.py``, the
auditor's probe) while passing every firewall check.
"""
import contextlib
from pathlib import Path

import numpy as np
import pytest

from engine_helpers import Script, const_actions
from negotiation import baselines as bl, core, engine, firewall as fw
from negotiation.core import BUYER, SELLER, WALK

FIX = Path(__file__).resolve().parent / "fixtures" / "strategies"
PEEKER = FIX / "bad_seed_peeker.py"
FRAME_PEEKER = FIX / "bad_seed_frame_peeker.py"
E0 = core.EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0")
M32 = 0xFFFFFFFF


def _words(x: int) -> list:
    out = []
    while True:
        out.append(x & M32)
        x >>= 32
        if not x:
            return out


def invert_seeded_pcg64(state: dict) -> list:
    """Recover the first four 32-bit entropy words of the SeedSequence that seeded a PCG64 from its
    ``bit_generator.state`` (SeedSequence mixing and PCG64 seeding are bijective step by step).
    Documents why strategies must never reach ``rng.bit_generator``."""
    A, MA, B, MB, L, R = 0x43B0D7E5, 0x931E8875, 0x8B51F9DD, 0x58F38DED, 0xCA01F9DD, 0x4973F715
    mult = (2549297995355413924 << 64) + 4865540595714422341
    unxs = lambda y: (y ^ (y >> 16)) & M32
    inv = lambda a: pow(a, -1, 1 << 32)
    st, inc = state["state"]["state"], state["state"]["inc"]
    init = ((st - inc) * pow(mult, -1, 1 << 128) - inc) % (1 << 128)
    words = [(init >> 64) & M32, init >> 96, init & M32, (init >> 32) & M32]
    hb = [B]
    for _ in range(4):
        hb.append(hb[-1] * MB & M32)
    pool = [((unxs(w) * inv(hb[i + 1])) & M32) ^ hb[i] for i, w in enumerate(words)]
    ha = [A]
    for _ in range(16):
        ha.append(ha[-1] * MA & M32)
    hashmix = lambda v, j: (lambda x: x ^ (x >> 16))(((v ^ ha[j]) * ha[j + 1]) & M32)
    cross = [(s, d) for s in range(4) for d in range(4) if s != d]
    for j in reversed(range(len(cross))):
        s, d = cross[j]
        pool[d] = ((unxs(pool[d]) + R * hashmix(pool[s], 4 + j)) * inv(L)) & M32
    return [((unxs(pool[i]) * inv(ha[i + 1])) & M32) ^ ha[i] for i in range(4)]


def _capture_rngs(seed, **kw):
    seen = {}

    class RngProbe(Script):
        def reset_match(self, info):
            super().reset_match(info)
            seen[info.role] = info.rng

    engine.play_matches(RngProbe(lambda o, s: const_actions(s.n, WALK)), RngProbe(lambda o, s: None),
                        E0, 3, seed, **kw)
    return seen


@pytest.mark.parametrize("seed", [101, 2**31 - 5, 2**127 + 12345])
def test_strategy_rng_exposes_no_seed(seed):
    seen = _capture_rngs(seed)
    for role, idx in ((SELLER, 1), (BUYER, 2)):
        rng = seen[role]
        bg = rng.bit_generator
        forbidden = set(_words(seed))
        ss = bg.seed_seq
        assert not isinstance(ss.entropy, (list, tuple)) and ss.entropy != seed
        assert not forbidden & set(_words(int(ss.entropy)))
        for child in rng.spawn(2) + bg.spawn(1):
            cs = child.seed_seq if hasattr(child, "seed_seq") else child.bit_generator.seed_seq
            assert cs.entropy == ss.entropy and seed not in cs.spawn_key
        jumped = bg.jumped()
        assert not forbidden & set(_words(int(jumped.seed_seq.entropy)))
        # ... while the stream itself is unchanged from earlier engine versions
        ref = np.random.default_rng(np.random.SeedSequence([seed, idx]))
        np.testing.assert_array_equal(rng.random(5), ref.random(5))


def test_auditor_peeker_cannot_predict_values_any_more():
    spec = fw.load_strategy(PEEKER)
    for role in (SELLER, BUYER):
        s = spec.build()
        r = (engine.play_matches(s, bl.boulware_spec(), E0, 2000, 101) if role == SELLER else
             engine.play_matches(bl.boulware_spec(), s, E0, 2000, 101))
        assert not s.peek
        assert not np.array_equal(s.pv, r.values) and not np.array_equal(s.pc, r.costs)


def test_peekers_fail_the_static_scan():
    assert "rng-internals" in {v.rule for v in fw.scan_file(PEEKER).violations}
    assert {"frame", "import"} <= {v.rule for v in fw.scan_file(FRAME_PEEKER).violations}


@pytest.mark.parametrize("src", [
    "def f(self):\n    return self.rng.bit_generator.state",
    "def f(self):\n    return self.info.rng.bit_generator.seed_seq.entropy",
    "def f(rng):\n    return getattr(rng, 'bit_generator')",
    "def f(rng):\n    return hasattr(rng, 'seed_seq')",
    "def f(g):\n    return g.jumped()",
    "def f(g):\n    return g.random_raw(3)",
    "def f(g):\n    return g.cffi",
])
def test_scan_rejects_rng_internals(src):
    rules = {v.rule for v in fw.scan_source(src).violations}
    assert rules & {"rng-internals", "unsafe-attr"}, src


@pytest.mark.parametrize("src", [
    "def f(rng):\n    return '{0.bit_generator.state}'.format(rng)",
    "def f(rng):\n    return '{.bit_generator}'.format(rng)",
    "def f(d):\n    return '{x[k]}'.format_map(d)",
    "def f(r):\n    return '{:{0.bit_generator}}'.format(r)",
])
def test_scan_rejects_attribute_access_in_format_strings(src):
    assert "dynamic-attr" in {v.rule for v in fw.scan_source(src).violations}


def test_scan_still_allows_drawing_from_the_own_stream():
    src = ("import numpy as np\n"
           "def f(self):\n"
           "    g: np.random.Generator = self.rng\n"
           "    kids = self.rng.spawn(2)\n"
           "    return g.integers(0, 3, size=4), self.rng.random(2), kids[0].normal(), '{0:.2f}'.format(1.0)\n")
    assert fw.scan_source(src).passed, fw.scan_source(src).violations


def test_default_state_inverts_to_seed_but_strategy_seeds_decouple_it():
    """Why the scan must keep strategies away from rng internals, and why production runs use large
    secret seeds: the DEFAULT stream state is an invertible function of [match seed, role]."""
    seed = 987654321
    seen = _capture_rngs(seed)
    assert invert_seeded_pcg64(seen[SELLER].bit_generator.state)[:2] == [seed, 1]
    assert invert_seeded_pcg64(seen[BUYER].bit_generator.state)[:2] == [seed, 2]
    seen = _capture_rngs(seed, strategy_seeds=(11, 22))
    assert invert_seeded_pcg64(seen[SELLER].bit_generator.state)[:2] == [11, 1]
    assert invert_seeded_pcg64(seen[BUYER].bit_generator.state)[:2] == [22, 2]


def test_strategy_seeds_and_breakdown_uniforms_options():
    cfg = core.EnvConfig(T=8, q=0.3, K=2)
    a = engine.play_matches(fw.ProbeRandomized(), fw.ProbeRandomized(), cfg, 300, 5, record=True)
    b = engine.play_matches(fw.ProbeRandomized(), fw.ProbeRandomized(), cfg, 300, 5, record=True,
                            strategy_seeds=(5, 5))
    np.testing.assert_array_equal(a.seller_log.price, b.seller_log.price)
    assert a.strategy_seeds == b.strategy_seeds == (5, 5)
    c = engine.play_matches(fw.ProbeRandomized(), fw.ProbeRandomized(), cfg, 300, 5, record=True,
                            strategy_seeds=(6, 7))
    np.testing.assert_array_equal(c.values, a.values)                  # CRN draws unchanged
    np.testing.assert_array_equal(c.uniforms, a.uniforms)
    assert not np.array_equal(c.seller_log.price, a.seller_log.price)  # only the streams changed
    # breakdown uniforms override: identical play under another match seed
    d = engine.play_matches(fw.ProbeRandomized(), fw.ProbeRandomized(), cfg, 300, 99, record=True,
                            seller_values=a.costs, buyer_values=a.values, strategy_seeds=(5, 5),
                            breakdown_uniforms=a.uniforms)
    for f in ("deal", "price", "end_turn", "end_reason"):
        np.testing.assert_array_equal(getattr(d, f), getattr(a, f))
    zero = engine.play_matches(fw.ProbeConcession(), fw.ProbeConcession(), cfg, 50, 1,
                               breakdown_uniforms=np.zeros((50, 2, 8)))
    assert (zero.end_reason == core.END_BREAKDOWN).all() and (zero.end_turn == 1).all()
    for bad in (np.zeros((50, 2, 7)), np.ones((50, 2, 8))):
        with pytest.raises(ValueError):
            engine.play_matches(fw.ProbeConcession(), fw.ProbeConcession(), cfg, 50, 1, breakdown_uniforms=bad)
    with pytest.raises(ValueError):
        engine.play_matches(fw.ProbeConcession(), fw.ProbeConcession(), cfg, 5, 1, strategy_seeds=(1,))
    with pytest.raises(ValueError):
        engine.play_matches(fw.ProbeConcession(), fw.ProbeConcession(), cfg, 5, 1, strategy_seeds=(1, -2))


def _leaky_play(seller, buyer, config, n, seed, **kw):
    """The old leak, re-created on top of the new engine: streams honour ``strategy_seeds`` but each
    generator's ``seed_seq`` is ``SeedSequence([match_seed, role])`` again."""
    honest = engine.strategy_rng

    def leaky(stream_seed, role):
        bg = np.random.PCG64(np.random.SeedSequence([seed, 1 if role == SELLER else 2]))
        bg.state = honest(stream_seed, role).bit_generator.state
        return np.random.Generator(bg)

    with _patched(engine, "strategy_rng", leaky):
        return engine.play_matches(seller, buyer, config, n, seed, **kw)


@contextlib.contextmanager
def _patched(obj, name, value):
    old = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, old)


def _dyn_check(path, play=engine.play_matches, **kw):
    kw.setdefault("n", 24)
    kw.setdefault("configs", [E0])
    kw.setdefault("opponents", [bl.boulware_spec(), bl.linear_spec(), fw.default_opponents(False)[3]])
    kw.setdefault("production_sizes", ())
    return fw.check_strategy(path, play=play, subprocess_check=False, **kw)


def test_seed_independence_catches_the_old_leak():
    leaky = _dyn_check(PEEKER, play=_leaky_play)
    assert not leaky.check("seed_independence").passed, leaky.format()
    # the peeker hid from the other dynamic checks
    for c in ("opponent_value_independence", "validity_ir", "determinism"):
        assert leaky.check(c).passed, leaky.format()
    fixed = _dyn_check(PEEKER)
    assert fixed.check("seed_independence").passed and not fixed.check("static_scan").passed
    assert not fixed.passed


def test_seed_independence_catches_a_frame_reader_on_the_real_engine():
    rep = _dyn_check(FRAME_PEEKER)
    assert not rep.check("seed_independence").passed, rep.format()
    assert rep.check("validity_ir").passed and rep.check("opponent_value_independence").passed


def test_randomized_clean_strategy_passes_seed_independence():
    rep = _dyn_check(FIX / "good_linear.py", configs=[E0, core.EnvConfig(T=6, K=2, q=0.1)])
    assert rep.check("seed_independence").passed, rep.format()
    assert "re-run under a different match seed" in rep.check("seed_independence").details[0]


def test_seed_independence_skips_engines_without_the_options():
    def old_play(seller, buyer, config, n, seed, record=False, seller_values=None, buyer_values=None):
        return engine.play_matches(seller, buyer, config, n, seed, record=record,
                                   seller_values=seller_values, buyer_values=buyer_values)

    rep = _dyn_check(FIX / "good_linear.py", play=old_play)
    assert rep.check("seed_independence").skipped and not rep.passed
