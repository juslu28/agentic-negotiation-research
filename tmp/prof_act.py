# Synthetic profiling of W2Adaptive.act(): fabricated observation arrays, no engine, no opponent, no outcomes.
import cProfile, pstats, time, sys
import numpy as np
sys.path.insert(0, "src")
from negotiation.core import EnvConfig, MatchInfo, GameStart, TurnObs, BUYER, SELLER, NO_PRICE
from negotiation.firewall import load_strategy
spec = load_strategy("strategies/w2_adaptive.py", "W2Adaptive", {})
cfg = EnvConfig(claims_enabled=False)
n = 10000
g = np.random.default_rng(0)
def run(role):
    s = spec.build()
    s.reset_match(MatchInfo(role, n, cfg, np.random.default_rng(1)))
    s.start_game(GameStart(0, np.arange(n) % 100 + 0.5))
    offers = np.full((n, cfg.T), NO_PRICE, np.int64)
    # fabricated boulware-like histories: seller asks near 100, buyer bids near 0
    for t in range(cfg.T):
        offers[:, t] = int(100 - (t / 19) ** 5 * 60) if t % 2 == 0 else int((t / 19) ** 5 * 60)
    par = 0 if role == SELLER else 1
    for t in range(par, cfg.T + 1, 2):
        o = offers.copy(); o[:, t:] = NO_PRICE
        obs = TurnObs(t=t, game_index=0, final_response=(t == cfg.T), active=np.ones(n, bool),
                      standing=o[:, t - 1].copy() if t >= 1 else np.full(n, NO_PRICE),
                      own_last=o[:, t - 2].copy() if t >= 2 else np.full(n, NO_PRICE), offers=o,
                      claims=np.zeros((n, cfg.T), np.int8), claim_values=np.zeros((n, cfg.T), np.int64))
        s.act(obs)
for role in (SELLER, BUYER):
    t0 = time.process_time(); run(role); print(role, round(time.process_time() - t0, 3), "s")
pr = cProfile.Profile(); pr.enable(); run(BUYER); pr.disable()
pstats.Stats(pr).sort_stats("cumulative").print_stats(14)
