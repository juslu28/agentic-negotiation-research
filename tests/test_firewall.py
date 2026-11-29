"""Tests for negotiation.firewall (eligibility checks).

The dynamic checks run on the reference test double ``tests/_refengine.py``.
Tests marked ``engine_integration`` run the same checks on the real
``negotiation.engine`` and are skipped until it exists.
"""
import importlib.util
import textwrap
from pathlib import Path

import numpy as np
import pytest

import _refengine
from negotiation import core, firewall as fw

TESTS = Path(__file__).resolve().parent
FIX = TESTS / "fixtures" / "strategies"
PLAY = "_refengine:play_matches"
HAS_ENGINE = importlib.util.find_spec("negotiation.engine") is not None
engine_integration = pytest.mark.skipif(not HAS_ENGINE, reason="negotiation.engine not built yet")


def rules(src):
    return {v.rule for v in fw.scan_source(textwrap.dedent(src)).violations}


# --------------------------------------------------------------------------- static scan
@pytest.mark.parametrize("src,rule", [
    ("import os", "io"),
    ("import socket", "io"),
    ("import inspect", "import"),
    ("import random", "global-random"),
    ("from numpy.random import rand", "global-random"),
    ("import numpy as np\ndef f():\n    return np.random.rand(3)", "global-random"),
    ("import numpy as np\ndef f():\n    np.random.seed(0)", "global-random"),
    ("from negotiation import engine", "import"),
    ("import negotiation.engine as e", "import"),
    ("import negotiation.core", "import"),
    ("from . import x", "import"),
    ("def f():\n    return eval('1')", "builtin"),
    ("def f():\n    g = exec", "builtin"),
    ("def f():\n    return __import__('os')", "builtin"),
    ("def f():\n    return globals()", "builtin"),
    ("def f():\n    return open('x')", "io"),
    ("def f():\n    print(1)", "io"),
    ("def f(x):\n    return x.__class__", "dunder"),
    ("def f(x):\n    return x.__dict__", "dunder"),
    ("def f(x):\n    return x.__subclasses__()", "dunder"),
    ("def f():\n    return __builtins__", "dunder"),
    ("def f(fr):\n    return fr.f_back.f_locals", "frame"),
    ("def f(g):\n    return g.gi_frame", "frame"),
    ("def f(x, a):\n    return getattr(x, a)", "dynamic-attr"),
    ("def f(x):\n    return getattr(x, '__globals__')", "dunder"),
    ("def f(self):\n    return type(self)", "dynamic-attr"),
    ("def f(x):\n    return '{0.__class__}'.format(x)", "dunder"),
    ("import numpy as np\ndef f(a):\n    np.save('x', a)", "io"),
    ("def f(a):\n    a.tofile('x')", "io"),
    ("CACHE = {}", "module-state"),
    ("import numpy as np\nTABLE = np.array([1, 2])", "module-state"),
    ("HISTORY = []", "module-state"),
    ("import numpy as np\nnp.random.seed(0)", "module-state"),
    ("for i in range(3):\n    pass", "module-state"),
    ("X = 1\ndef f():\n    global X\n    X = 2", "module-state"),
    ("class S:\n    history = []", "module-state"),
    ("from negotiation import core\ndef f():\n    core.OFFER = 5", "module-state"),
    ("import functools\n@functools.lru_cache\ndef f(x):\n    return x", "module-state"),
    ("def f(x):\n    return hash(x)", "nondeterminism"),
    ("def f(:\n", "syntax"),
])
def test_scan_flags(src, rule):
    assert rule in rules(src)


def test_scan_allows_clean_code():
    src = '''
    """Docstring."""
    from __future__ import annotations
    import math
    from dataclasses import dataclass, field
    from typing import TYPE_CHECKING
    import numpy as np
    from negotiation.core import Strategy, OFFER
    from negotiation import core
    if TYPE_CHECKING:
        from negotiation.core import TurnObs
    __all__ = ["S"]
    PSI = 0.5 * 2
    LIMITS = (1, 2, (3, 4))
    ROOT2 = math.sqrt(2)
    NEG = -core.OFFER
    EPS = np.float64(1e-9)

    @dataclass
    class Params:
        a: float = 1.0
        hist: list = field(default_factory=list)

    class S(Strategy):
        name = "s"
        k: int = 3
        def __init__(self, psi=PSI):
            super().__init__()
            self.psi = psi
        def act(self, obs):
            g: np.random.Generator = self.rng
            x = getattr(self, "psi")
            setattr(self, "psi", x)
            return [i for i in range(3)], f"{self.name}", S.__name__
    '''
    rep = fw.scan_source(textwrap.dedent(src))
    assert rep.passed, [str(v) for v in rep.violations]


def test_scan_line_numbers_and_fixtures():
    rep = fw.scan_source("import numpy as np\n\n\ndef f():\n    return eval('2')\n")
    assert [(v.rule, v.line) for v in rep.violations] == [("builtin", 5)]
    assert fw.scan_file(FIX / "good_linear.py").passed
    assert fw.scan_file(FIX / "bad_loss_acceptor.py").passed          # clean code, bad behaviour
    for name, rule in [("bad_frame_peeker", "frame"), ("bad_global_random", "global-random"),
                       ("bad_module_state", "module-state"), ("bad_hash_noise", "nondeterminism"),
                       ("bad_time_noise", "import")]:
        assert rule in {v.rule for v in fw.scan_file(FIX / f"{name}.py").violations}, name


# --------------------------------------------------------------------------- helpers
def test_load_strategy_and_errors(tmp_path):
    spec = fw.load_strategy(FIX / "good_linear.py", params={"psi": 0.5})
    s = spec.build()
    assert s.psi == 0.5 and spec.meta["class"] == "GoodLinear" and len(spec.meta["source_sha256"]) == 64
    two = tmp_path / "two.py"
    two.write_text("from negotiation.core import Strategy\nclass A(Strategy): pass\nclass B(Strategy): pass\n")
    with pytest.raises(ValueError):
        fw.load_strategy(two)
    assert fw.load_strategy(two, "B").build().__class__.__name__ == "B"


def test_replay_reproduces_play_and_log_layouts():
    cfg = core.EnvConfig(K=2, q=0.1)
    X = fw.load_strategy(FIX / "good_linear.py")
    r1 = _refengine.play_matches(X.build(), fw.ProbeClaimer(), cfg, 40, 5, record=True)
    r2 = _refengine.play_matches(X.build(), fw.ReplayStrategy(fw.action_log(r1, core.BUYER)), cfg, 40, 5,
                                 record=True)
    assert fw.action_log_hash(r1, core.SELLER) == fw.action_log_hash(r2, core.SELLER)
    assert np.array_equal(r1.price, r2.price) and np.array_equal(r1.end_reason, r2.end_reason)

    class DictLayout:   # alternative engine layout: result.actions[role][field]
        deal, price, end_turn, end_reason = r1.deal, r1.price, r1.end_turn, r1.end_reason
        actions = {core.SELLER: {f: getattr(r1, f"seller_{f}") for f in ("kind", "price", "claim", "claim_value")}}
    assert fw.action_log_hash(DictLayout, core.SELLER) == fw.action_log_hash(r1, core.SELLER)
    with pytest.raises(AttributeError):
        fw.action_log(object(), core.SELLER)


def test_probes_are_valid_and_individually_rational():
    probes = fw.default_opponents()
    for cfg in fw.default_configs():
        for a in probes:
            for b in probes[:4]:
                r = _refengine.play_matches(a, b, cfg, 50, 3)
                assert r.invalid_seller == r.invalid_buyer == 0
                assert r.ir_violations_seller == r.ir_violations_buyer == 0
                assert (r.seller_payoff >= 0).all() and (r.buyer_payoff >= 0).all()


# --------------------------------------------------------------------------- full checks
def run_check(name, **kw):
    kw.setdefault("n", 24)
    return fw.check_strategy(FIX / f"{name}.py", play=PLAY, extra_sys_path=[str(TESTS)], **kw)


def test_clean_strategy_passes_everything():
    rep = run_check("good_linear")
    assert rep.passed, rep.format()
    assert {c.name for c in rep.checks} == {"static_scan", "opponent_value_independence", "validity_ir",
                                            "determinism", "subprocess_isolation", "speed"}


@pytest.mark.parametrize("name,failing,passing", [
    ("bad_frame_peeker", {"static_scan", "opponent_value_independence"}, {"validity_ir", "determinism"}),
    ("bad_global_random", {"static_scan", "determinism"}, {"validity_ir"}),
    ("bad_module_state", {"static_scan", "determinism", "subprocess_isolation"}, {"validity_ir"}),
    ("bad_hash_noise", {"static_scan", "subprocess_isolation"}, {"determinism", "validity_ir"}),
    ("bad_time_noise", {"static_scan", "determinism"}, {"validity_ir"}),
    ("bad_loss_acceptor", {"validity_ir"}, {"static_scan", "opponent_value_independence", "determinism"}),
])
def test_bad_strategies_are_caught(name, failing, passing):
    rep = run_check(name)
    assert not rep.passed
    for c in failing:
        assert not rep.check(c).passed, f"{name}: {c} should fail\n{rep.format()}"
    for c in passing:
        assert rep.check(c).passed, f"{name}: {c} should pass\n{rep.format()}"


def test_speed_limit_and_skips():
    rep = run_check("good_linear", subprocess_check=False, speed_limit=1e-9, configs=fw.default_configs()[:1])
    assert not rep.check("speed").passed
    assert rep.check("subprocess_isolation").skipped and not rep.passed
    spec = core.StrategySpec("nosrc", fw.ProbeAcceptor)
    rep = fw.check_strategy(spec, play=PLAY, extra_sys_path=[str(TESTS)], n=8,
                            configs=fw.default_configs()[:1])
    assert rep.check("static_scan").skipped and rep.check("validity_ir").passed and not rep.passed


def test_cli(capsys):
    args = ["--play", PLAY, "--sys-path", str(TESTS), "--n", "16"]
    assert fw.main([str(FIX / "good_linear.py")] + args) == 0
    assert "PASS" in capsys.readouterr().out
    assert fw.main([str(FIX / "bad_global_random.py"), "--static-only"]) == 1
    assert "global-random" in capsys.readouterr().out
    assert fw.main([str(FIX / "good_linear.py"), "--play", "no_such_module:play"]) == 1
    assert "engine unavailable" in capsys.readouterr().out


# --------------------------------------------------------------------------- real engine
@engine_integration
def test_engine_integration_firewall_on_fixtures():
    rep = fw.check_strategy(FIX / "good_linear.py", n=24)
    assert rep.passed, rep.format()
    rep = fw.check_strategy(FIX / "bad_frame_peeker.py", n=24)
    assert not rep.check("opponent_value_independence").passed
    rep = fw.check_strategy(FIX / "bad_loss_acceptor.py", n=24)
    assert not rep.check("validity_ir").passed


@engine_integration
def test_engine_integration_parity_with_reference():
    """With q = 0 and explicit values the real engine and the test double must agree exactly."""
    from negotiation import engine
    rng = np.random.default_rng(0)
    for cfg in (core.EnvConfig(q=0.0, K=1), core.EnvConfig(q=0.0, K=3, T=6)):
        sv = rng.choice(cfg.cost_grid, size=(30, cfg.K))
        bv = rng.choice(cfg.value_grid, size=(30, cfg.K))
        for a in fw.default_opponents()[:5]:
            for b in fw.default_opponents()[3:]:
                r_eng = engine.play_matches(a, b, cfg, 30, 9, record=True, seller_values=sv, buyer_values=bv)
                r_ref = _refengine.play_matches(a, b, cfg, 30, 9, record=True, seller_values=sv, buyer_values=bv)
                for role in (core.SELLER, core.BUYER):
                    assert fw.action_log_hash(r_eng, role) == fw.action_log_hash(r_ref, role), (a.name, b.name)
                assert np.allclose(r_eng.seller_payoff, r_ref.seller_payoff)
