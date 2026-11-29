"""Tests for negotiation.firewall (eligibility checks), run on the real engine."""
import textwrap
from pathlib import Path

import numpy as np
import pytest

from engine_helpers import RandomOpponent
from negotiation import baselines, core, engine, firewall as fw

TESTS = Path(__file__).resolve().parent
FIX = TESTS / "fixtures" / "strategies"
PLAY = "negotiation.engine:play_matches"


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
    ("import functools\ndef f(x):\n    return functools.reduce(getattr, ['__class__'], x)", "dynamic-attr"),
    ("import typing\ndef f(g):\n    return typing.get_type_hints(g)", "builtin"),
    ("import numpy as np\ndef f():\n    return np._core", "private"),
    ("def f(a):\n    return a.ctypes.data", "unsafe-attr"),
    ("def f(fmt, x):\n    return fmt.format(x)", "dynamic-attr"),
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
    r1 = engine.play_matches(X.build(), fw.ProbeClaimer(), cfg, 40, 5, record=True)
    r2 = engine.play_matches(X.build(), fw.ReplayStrategy(fw.action_log(r1, core.BUYER)), cfg, 40, 5,
                             record=True)
    assert fw.action_log_hash(r1, core.SELLER) == fw.action_log_hash(r2, core.SELLER)
    assert np.array_equal(r1.price, r2.price) and np.array_equal(r1.end_reason, r2.end_reason)

    class DictLayout:   # alternative engine layout: result.actions[role][field]
        deal, price, end_turn, end_reason = r1.deal, r1.price, r1.end_turn, r1.end_reason
        actions = {core.SELLER: {f: getattr(r1.seller_log, f) for f in ("kind", "price", "claim", "claim_value")}}
    assert fw.action_log_hash(DictLayout, core.SELLER) == fw.action_log_hash(r1, core.SELLER)
    with pytest.raises(AttributeError):
        fw.action_log(object(), core.SELLER)


def test_probes_are_valid_and_individually_rational():
    probes = fw.default_opponents()
    for cfg in fw.default_configs():
        for a in probes:
            for b in probes[:4]:
                r = engine.play_matches(a, b, cfg, 50, 3)
                assert r.invalid_seller == r.invalid_buyer == 0
                assert r.ir_violations_seller == r.ir_violations_buyer == 0
                assert (r.seller_payoff >= 0).all() and (r.buyer_payoff >= 0).all()


# --------------------------------------------------------------------------- full checks
SMALL_POOL = [baselines.boulware_spec(), fw.dev_pool_specs()[-1]]     # a baseline and a human profile


def run_check(name, **kw):
    kw.setdefault("n", 24)
    kw.setdefault("production_sizes", (300,))
    kw.setdefault("production_opponents", SMALL_POOL)
    return fw.check_strategy(FIX / f"{name}.py", play=PLAY, **kw)


def test_clean_strategy_passes_everything():
    opps = fw.default_opponents() + [core.StrategySpec("random_opponent", RandomOpponent)]
    rep = run_check("good_linear", opponents=opps)
    assert rep.passed, rep.format()
    assert {c.name for c in rep.checks} == {"static_scan", "opponent_value_independence", "seed_independence",
                                            "validity_ir", "determinism", "subprocess_isolation", "speed"}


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
    rep = fw.check_strategy(spec, play=PLAY, n=8, configs=fw.default_configs()[:1], production_sizes=())
    assert rep.check("static_scan").skipped and rep.check("validity_ir").passed and not rep.passed


def test_cli(capsys):
    args = ["--n", "16", "--production-sizes", "200"]
    assert fw.main([str(FIX / "good_linear.py")] + args) == 0
    assert "PASS" in capsys.readouterr().out
    assert fw.main([str(FIX / "bad_global_random.py"), "--static-only"]) == 1
    assert "global-random" in capsys.readouterr().out
    assert fw.main([str(FIX / "good_linear.py"), "--play", "no_such_module:play", "--production-sizes", ""]) == 1
    assert "engine unavailable" in capsys.readouterr().out


# --------------------------------------------------------------------------- baselines
@pytest.mark.parametrize("spec", baselines.baseline_specs(), ids=lambda s: s.name)
def test_baselines_pass_dynamic_checks(spec):
    """Generalizes the engine's baseline black-box test: replays of value-DEPENDENT opponents,
    K > 1, claims, both roles (static and subprocess checks need a source file: skipped)."""
    opps = fw.default_opponents(include_baselines=False) + [core.StrategySpec("random_opponent", RandomOpponent)]
    rep = fw.check_strategy(spec, play=PLAY, n=16, configs=[fw.default_configs()[2]], opponents=opps,
                            subprocess_check=False, production_sizes=())
    for c in ("opponent_value_independence", "validity_ir", "determinism", "speed"):
        assert rep.check(c).passed, rep.format()
