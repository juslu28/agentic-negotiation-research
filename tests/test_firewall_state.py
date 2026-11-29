"""In-process state shared between strategy instances (fix 3 of the 2026-11-29 audit).

Two instances in one process (e.g. the seller and the buyer in self-play) could pass private
values through mutable defaults, mutated module-level or imported objects, class-level
containers or attributes added to imported objects. The scan rejects these patterns; the
battery's self-play replay catches channels the scan cannot see."""
import textwrap
from pathlib import Path
from types import MappingProxyType

import pytest

from negotiation import baselines as bl, core, engine, firewall as fw, strategy_utils

FIX = Path(__file__).resolve().parent / "fixtures" / "strategies"
E0 = core.EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0")


def rules(src):
    return {v.rule for v in fw.scan_source(textwrap.dedent(src)).violations}


@pytest.mark.parametrize("src", [
    # mutable default arguments
    "def f(x=[]):\n    return x",
    "def f(x={}):\n    return x",
    "def f(*, x=set()):\n    return x",
    "g = lambda x=[]: x",
    "import numpy as np\ndef f(a=np.zeros(3)):\n    return a",
    "class S:\n    def act(self, obs, memo={}):\n        return memo",
    "def f(cb=lambda: 0):\n    return cb",
    # method calls that mutate module-level or imported objects
    "from negotiation.core import END_NAMES\ndef f():\n    END_NAMES.update({9: 'x'})",
    "from negotiation import core\ndef f():\n    core.END_NAMES.setdefault(9, 'x')",
    "from negotiation.strategy_utils import __all__ as A\ndef f():\n    A.append('x')",
    "LIMITS = (1, 2)\nclass S:\n    def act(self):\n        S.seen.append(1)",
    "import collections\ndef f(cls):\n    collections.abc.Sequence.register(cls)",
    # local names bound to shared objects
    "from negotiation.core import END_NAMES\ndef f():\n    d = END_NAMES\n    d[1] = 'y'",
    "from negotiation import core\ndef f(v):\n    s = core.Strategy\n    s.leak = v",
    "from negotiation import core\ndef f(v):\n    s = core.Strategy\n    s.registry.append(v)",
    # imported modules as values; attribute assignment on imported modules and objects
    "import numpy as np\ndef f():\n    m = np\n    return m",
    "from negotiation import core\ndef f(v):\n    core.leak = v",
    "import numpy as np\ndef f(v):\n    np.clip.leak = v",
    "from negotiation import core\ndef f():\n    for core.OFFER in range(3):\n        pass",
    "from negotiation import core\ndef f():\n    return [0 for core.WALK in range(2)]",
    # reading run-time attributes of imported objects, and imported mutable containers
    "import numpy as np\ndef f():\n    return np.clip.leak",
    "from negotiation import core\ndef f():\n    return core.Strategy.leak",
    "import numpy as np\ndef f():\n    return np.typecodes",
    "from numpy import typecodes",
    "import numpy as np\ndef f():\n    return np.typecodes.get('All')",
    # class-level mutable attributes, including dataclass fields with shared defaults
    "class S:\n    table = dict()",
    "class S:\n    seen = set()",
    "class S:\n    hist: list = []",
    "import numpy as np\nclass S:\n    buf = np.zeros(4)",
    "from dataclasses import dataclass, field\nimport numpy as np\n@dataclass\nclass P:\n    a: object = field(default=np.zeros(3))",
    "from dataclasses import dataclass, field\nimport numpy as np\n@dataclass\nclass P:\n    a: object = field(default_factory=lambda: np.typecodes)",
])
def test_scan_flags_shared_state(src):
    assert "module-state" in rules(src), src


def test_scan_allows_instance_state_and_constants():
    src = '''
    import collections
    import numpy as np
    from dataclasses import dataclass, field
    from negotiation import core
    from negotiation.core import END_NAMES, OFFER, SELLER, Actions, Strategy
    from negotiation.strategy_utils import clip_price

    PSI = 0.5
    ROLES = (SELLER, "buyer")

    @dataclass
    class Memory:
        hist: list = field(default_factory=list)
        counts: dict = field(default_factory=lambda: {"deal": 0})
        buf: object = field(default_factory=lambda: np.zeros(3))
        q: object = field(default_factory=collections.deque)
        k: int = field(default=3)

    class S(Strategy):
        name = "s"
        def __init__(self, psi=PSI, role=SELLER, kind=core.OFFER, tol=(1, 2), eps=-1e-9, names=None):
            self.psi, self.memo = psi, {}
        def act(self, obs, label="offer"):
            self.memo.update({"t": obs.t})
            hist = []
            hist.append(obs.t)
            arr = np.zeros(3)
            np.put(arr, [0], [1.0])
            arr.fill(2.0)
            local = {}
            local.setdefault("x", 1)
            return Actions.offers(clip_price(arr, self.config)), label, core.END_NAMES[0], END_NAMES.get(OFFER)
    '''
    rep = fw.scan_source(textwrap.dedent(src))
    assert rep.passed, [str(v) for v in rep.violations]


def test_core_name_maps_are_read_only_and_callers_still_work():
    for m in (core.ACTION_NAMES, core.CLAIM_NAMES, core.END_NAMES):
        assert isinstance(m, MappingProxyType)
        with pytest.raises(TypeError):
            m[99] = "x"
        assert not hasattr(m, "update")
    assert isinstance(strategy_utils.__all__, tuple)
    r = engine.play_matches(bl.linear_spec(), bl.boulware_spec(), core.EnvConfig(K=1), 5, 1, record=True)
    assert r.trace(0)[-1]["end"] in core.END_NAMES.values()


def test_self_play_replay_catches_a_channel_the_scan_cannot_see():
    path = FIX / "bad_selfplay_channel.py"
    assert fw.scan_file(path).passed            # the channel is invisible to the static scan
    rep = fw.check_strategy(path, n=24, configs=[E0], opponents=[bl.boulware_spec()], production_sizes=(),
                            subprocess_check=False)
    c = rep.check("opponent_value_independence")
    assert not c.passed and any("self-play" in d for d in c.details), rep.format()
    clean = fw.check_strategy(FIX / "good_linear.py", n=24, configs=[E0], opponents=[bl.boulware_spec()],
                              production_sizes=(), subprocess_check=False)
    assert clean.check("opponent_value_independence").passed and "+ self-play" in \
        clean.check("opponent_value_independence").details[0]
