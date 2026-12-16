"""Runs `control2 pocket` with the pocket family wired correctly (protocol v2, Deviation 3).

`control2.pocket_family()` looks for the spec builder in `negotiation.tactics.pocket`, but the builder
(`pocket_spec`) lives in the package `negotiation.tactics`. Only that lookup is replaced here; the hashed
`control2.py` and the pocket rule itself are unchanged. Arguments are those of `control2 pocket`.
"""
import sys
import types

from negotiation import control2 as c2
from negotiation import tactics
from negotiation.tactics import pocket


def pocket_family():
    mod = types.SimpleNamespace(__name__=pocket.__name__, __file__=pocket.__file__, DIM=pocket.DIM,
                                decode=pocket.decode, pocket_spec=tactics.pocket_spec)
    return c2.family_from_module(mod, "pocket", dim=3)


c2.pocket_family = pocket_family
sys.argv = ["control2", "pocket", *sys.argv[1:]]
sys.exit(c2.main())
