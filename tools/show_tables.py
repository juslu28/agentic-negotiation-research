"""Print one model's offer/threshold rows from my own strategy tables (no games)."""
import sys
import numpy as np
sys.path.insert(0, "strategies")
from negotiation.core import MatchInfo, BUYER, SELLER  # noqa: E402
from negotiation.discovery_config import e0_config  # noqa: E402
from stahl import Stahl, MODEL_NAMES  # noqa: E402
cfg = e0_config()
name = sys.argv[1]
for role in (BUYER, SELLER):
    s = Stahl()
    s.reset_match(MatchInfo(role, 4, cfg, np.random.default_rng(0)))
    m = MODEL_NAMES.index(name)
    for j in (20, 50, 80):
        turns = s._opp_turns()
        print(role, name, "r=", s.orr[j], "off", [int(s.OFF[m, t, j]) for t in turns])
        print(" " * len(role), " " * len(name), "     thr", [int(s.THR[m, t, j]) for t in turns] + ([int(s.THR[m, s.T, j])] if s.so > 0 else []))
