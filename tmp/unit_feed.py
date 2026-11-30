# Unit test: replay a recorded public history (my budgeted diagnostic run) through act() as the seller.
import sys, json
import numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, "strategies")
from negotiation.core import MatchInfo, GameStart, TurnObs, EnvConfig, SELLER
import w3a_v13 as M
P = json.load(open("runs/g1a_params.json")); P.update({"ev_final": 1, "probe_agree": 0})
cfg = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)
bids = {1: 0, 3: 5, 5: 5, 7: 10, 9: 15, 11: 21}
s = M.W3AdaptV13(**P)
s.reset_match(MatchInfo(SELLER, 1, cfg, np.random.default_rng(0)))
s.start_game(GameStart(0, np.array([20.5])))
offers = np.full((1, 20), -1, np.int64)
for t in range(0, 12, 2):
    if t >= 1:
        offers[0, t - 1] = bids[t - 1]
    obs = TurnObs(t=t, game_index=0, final_response=False, active=np.ones(1, bool),
                  standing=np.array([offers[0, t - 1] if t >= 1 else -1]), own_last=np.array([offers[0, t - 2] if t >= 2 else -1]),
                  offers=offers.copy(), claims=np.zeros((1, 20), np.int8), claim_values=np.zeros((1, 20), np.int64))
    a = s.act(obs)
    offers[0, t] = a.price[0] if a.kind[0] == 0 else -9
    k = s.F.shape[0]
    cons = s.cons[0] & (s.lo[0] <= s.hi[0])
    print(t, "kind", int(a.kind[0]), "price", int(a.price[0]), "fed", bool(s.fed[0]), "feed_ask", round(float(s.feed_ask[0]), 1),
          "consistent rows", [i for i in range(k) if cons[i]], "eot01 lo/hi", round(float(s.lo[0, s.eot01]), 1), round(float(s.hi[0, s.eot01]), 1))
