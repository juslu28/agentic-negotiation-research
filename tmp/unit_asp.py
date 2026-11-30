# Unit test: recorded public history (published gen-2 trace of my W3G2A) replayed through act() as the seller.
import sys
import numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, "strategies")
from negotiation.core import MatchInfo, GameStart, TurnObs, EnvConfig, SELLER
import w3a_v16 as M; import json; P=json.load(open("runs/g2a_params.json"))
cfg = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)
bids = {1: 7, 3: 15, 5: 22, 7: 30, 9: 38, 11: 45, 13: 53, 15: 60, 17: 68, 19: 76}
s = M.W3AdaptV16(**P)
s.reset_match(MatchInfo(SELLER, 1, cfg, np.random.default_rng(0)))
s.start_game(GameStart(0, np.array([31.5])))
offers = np.full((1, 20), -1, np.int64)
orig_thr = s._thr
for t in range(0, 20, 2):
    if t >= 1:
        offers[0, t - 1] = bids[t - 1]
    obs = TurnObs(t=t, game_index=0, final_response=False, active=np.ones(1, bool),
                  standing=np.array([offers[0, t - 1] if t >= 1 else -1]), own_last=np.array([offers[0, t - 2] if t >= 2 else -1]),
                  offers=offers.copy(), claims=np.zeros((1, 20), np.int8), claim_values=np.zeros((1, 20), np.int64))
    a = s.act(obs)
    k = s.F.shape[0]
    cons = s.cons[0] & (s.lo[0] <= s.hi[0])
    print(t, "kind", int(a.kind[0]), "price", int(a.price[0]), "thr", round(float(orig_thr(t)), 3),
          "consistent", [i for i in range(k) if cons[i]][:8])
    if a.kind[0] != 0:
        break
    offers[0, t] = a.price[0]
