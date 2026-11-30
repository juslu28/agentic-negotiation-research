# Micro-benchmark of W3Adapt.act on synthetic observation arrays (no engine, no opponent, no game).
import sys, time, cProfile, pstats
import numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, "strategies")
from negotiation.core import MatchInfo, GameStart, TurnObs, EnvConfig, SELLER, BUYER
from w3_adapt import W3Adapt
cfg = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)
n = 10000
def bench(role):
    s = W3Adapt(probe=2)
    s.reset_match(MatchInfo(role, n, cfg, np.random.default_rng(0)))
    g = np.random.default_rng(1)
    s.start_game(GameStart(0, cfg.value_grid[g.integers(0, 100, n)]))
    offers = np.full((n, 20), -1, np.int64)
    par_me = 0 if role == SELLER else 1
    t0 = time.process_time()
    for t in range(par_me, 20, 2):
        # fabricate opponent offers: a descending/ascending curve
        for u in range(1 - par_me, t, 2):
            offers[:, u] = (100 - 3 * u) if role == BUYER else 3 * u
        stand = offers[:, t - 1].copy() if t >= 1 else np.full(n, -1)
        own = offers[:, t - 2].copy() if t >= 2 else np.full(n, -1)
        obs = TurnObs(t=t, game_index=0, final_response=False, active=np.ones(n, bool), standing=stand,
                      own_last=own, offers=offers.copy(), claims=np.zeros((n, 20), np.int8),
                      claim_values=np.zeros((n, 20), np.int64))
        a = s.act(obs)
        offers[:, t] = a.price
    return time.process_time() - t0
for role in (SELLER, BUYER):
    print(role, round(bench(role), 3))
cProfile.run("bench(BUYER)", "/tmp/claude-0/-home-user-agentic-negotiation-research/f6b55465-7765-5aac-a4f4-a2e22ef386ff/scratchpad/p.out")
pstats.Stats("/tmp/claude-0/-home-user-agentic-negotiation-research/f6b55465-7765-5aac-a4f4-a2e22ef386ff/scratchpad/p.out").sort_stats("tottime").print_stats(12)
