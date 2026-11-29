"""Profile Stahl.act on fabricated observations (no engine, no opponent code). w1 only."""
import cProfile
import pstats
import sys
import time

import numpy as np

sys.path.insert(0, "strategies")
from negotiation.core import BUYER, NO_PRICE, GameStart, MatchInfo, TurnObs  # noqa: E402
from negotiation.discovery_config import e0_config  # noqa: E402
from stahl import Stahl  # noqa: E402

cfg = e0_config()
n = 10000
role = sys.argv[1] if len(sys.argv) > 1 else BUYER
rng = np.random.default_rng(1)


def run():
    s = Stahl()
    s.reset_match(MatchInfo(role, n, cfg, np.random.default_rng(0)))
    vals = cfg.value_grid[rng.integers(0, 100, n)] if role == BUYER else cfg.cost_grid[rng.integers(0, 100, n)]
    s.start_game(GameStart(0, vals))
    offers = np.full((n, cfg.T), NO_PRICE, np.int64)
    claims = np.zeros((n, cfg.T), np.int8)
    cv = np.zeros((n, cfg.T), np.int64)
    active = np.ones(n, bool)
    opp_r = rng.integers(1, 100, n)
    for t in range(cfg.T + 1):
        mine = (t % 2 == 1) if role == BUYER else (t % 2 == 0)
        if not mine:
            if t < cfg.T:
                frac = (t / 19) ** 5
                offers[:, t] = np.ceil(100 + (opp_r - 100) * frac) if role == BUYER else np.floor(opp_r * frac)
            continue
        standing = offers[:, t - 1].copy() if t >= 1 else np.full(n, NO_PRICE)
        own_last = offers[:, t - 2].copy() if t >= 2 else np.full(n, NO_PRICE)
        obs = TurnObs(t, 0, t == cfg.T, active.copy(), standing, own_last, offers.copy(), claims.copy(), cv.copy())
        a = s.act(obs)
        if t < cfg.T:
            offers[:, t] = np.where(a.kind == 0, a.price, offers[:, t])


t0 = time.process_time()
run()
print("total", round(time.process_time() - t0, 3))
cProfile.run("run()", "/tmp/claude-0/-home-user-agentic-negotiation-research/f6b55465-7765-5aac-a4f4-a2e22ef386ff/scratchpad/w1_prof.out")
pstats.Stats("/tmp/claude-0/-home-user-agentic-negotiation-research/f6b55465-7765-5aac-a4f4-a2e22ef386ff/scratchpad/w1_prof.out").sort_stats("tottime").print_stats(12)
