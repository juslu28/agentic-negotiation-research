# Unit test: feed one recorded public history (from my budgeted diagnostic run) to act() at t = 19.
import sys
import numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, "strategies")
from negotiation.core import MatchInfo, GameStart, TurnObs, EnvConfig, BUYER
import w3a_v11 as M; import json; P=json.load(open("runs/g1a_params.json"))
cfg = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)
hist = [100, 0, 96, 0, 96, 0, 92, 0, 92, 0, 88, 0, 88, 0, 84, 0, 84, 0, 80]   # seller WSLS r = 60
for v in (99.5, 85.5, 70.5):
    s = M.W3AdaptV11(**P)
    s.reset_match(MatchInfo(BUYER, 1, cfg, np.random.default_rng(0)))
    s.start_game(GameStart(0, np.array([v])))
    offers = np.full((1, 20), -1, np.int64)
    for t in range(1, 20, 2):            # replay my turns with the recorded opponent offers
        offers[0, :t] = hist[:t]
        obs = TurnObs(t=t, game_index=0, final_response=False, active=np.ones(1, bool),
                      standing=np.array([hist[t - 1]]), own_last=np.array([hist[t - 2] if t >= 2 else -1]),
                      offers=offers.copy(), claims=np.zeros((1, 20), np.int8), claim_values=np.zeros((1, 20), np.int64))
        a = s.act(obs)
        hist_t = list(hist)
    print("v", v, "final action kind", int(a.kind[0]), "price", int(a.price[0]),
          "lo/hi of staircase rows:", [(round(float(s.lo[0, k]), 2), round(float(s.hi[0, k]), 2), bool(s.cons[0, k])) for k in range(12, s.F.shape[0])])
