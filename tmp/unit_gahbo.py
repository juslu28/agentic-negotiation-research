# Unit test: recorded public history (my budgeted diagnostic run) replayed through act() as the buyer.
import sys, json
import numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, "strategies")
from negotiation.core import MatchInfo, GameStart, TurnObs, EnvConfig, BUYER
import w3a_v14 as M
P = json.load(open("runs/v13_best_params.json"))
cfg = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)
asks = {0: 100, 2: 100, 4: 99, 6: 89, 8: 80, 10: 73, 12: 67, 14: 62, 16: 59, 18: 58}
for v in (76.5, 90.5):
    s = M.W3AdaptV14(**P)
    s.reset_match(MatchInfo(BUYER, 1, cfg, np.random.default_rng(0)))
    s.start_game(GameStart(0, np.array([v])))
    offers = np.full((1, 20), -1, np.int64)
    for t in range(1, 20, 2):
        offers[0, t - 1] = asks[t - 1]
        obs = TurnObs(t=t, game_index=0, final_response=False, active=np.ones(1, bool),
                      standing=np.array([asks[t - 1]]), own_last=np.array([offers[0, t - 2] if t >= 2 else -1]),
                      offers=offers.copy(), claims=np.zeros((1, 20), np.int8), claim_values=np.zeros((1, 20), np.int64))
        a = s.act(obs)
        offers[0, t] = a.price[0] if a.kind[0] == 0 else -9
    cons = s.cons[0] & (s.lo[0] <= s.hi[0])
    k = s.F.shape[0]
    print("v", v, "my offers", [int(x) for x in offers[0, 1::2]], "consistent", [i for i in range(k) if cons[i]],
          "quad rows lo/hi", [(round(float(s.lo[0, i]), 1), round(float(s.hi[0, i]), 1)) for i in range(k - 2, k)])
