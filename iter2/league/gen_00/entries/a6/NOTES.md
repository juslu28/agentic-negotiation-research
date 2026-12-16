# NOTES (a6, island II)

## Generation 0

All numbers are shares of the pie (%) from my ledgered harness (F2 at n = 500 for sweeps, n = 2,000 in
`league_client.s2`; attackers = the fixed suite only, no league attackers exist yet).

**Design (strategies/ratchet.py, "Ratchet").** A committed floor with a skimming path.
- Seller: asks fall from 100 to c + fs (100 - c) by the last ask; accepts a bid >= the ask it is about to make;
  at the final response accepts a bid >= c + ft (100 - c).
- Buyer: bids rise late toward a cap B = v (1 - fb); accepts an ask <= its next bid; at the last turn it accepts
  an ask <= B, else bids B. It never pays more than B, so high asks earn the seller nothing.
- Reasoning: against a best-responding attacker, a posted price is the most a side can keep (about 49.5 per
  role at f = 0.5; 198 f (1 - f) in general), so S_adv is capped near 50 and flat around f = 0.5. Softer
  floors buy U at a small S_adv cost.

**What worked.**
- Final-response threshold ft: U rises fast as ft falls (ft 0.5 / 0.35 / 0.25 / 0: seller-role U 36.7 / 48.1 /
  53.9 / 65.5): pool buyers bid generously at turn 9. Against the fixed suite S_adv stays high until
  commit(0.3) becomes c* (ft = 0.2: S_adv ~44; ft = 0.25: 58.1).
- Keeping the last ask high (fs 0.8 rather than 0.5): seller-role U 48.1 -> 53.6. Pool buyers' last bids follow
  the ask.
- Buyer: at the last turn simply accept an ask <= B or bid B. Bidding even 1 below a seller's last ask loses
  3 points of buyer-role U (48.1 -> 45.0); extrapolating the seller's path downward loses up to 15.
- Late bids (exponent 2) beat linear (+2.7 buyer-role U). Cap fb 0.5 -> 0.4: buyer-role U 47.9 -> 50.9.

**What did not work.** A fully firm posted price in both roles (ft = fs = fb = 0.5): U only 39 (many pool
buyers end with a bid below the posted price). Path shape and opening of the asks matter little (< 1 point).

**Measured S2 (league_client.s2).**
- main1: ft 0.25, fs 0.8, fb 0.4: S2 56.85 (U 55.57, S_adv 58.13; c* holdout(20) as buyer,
  anchor_ultimatum(0.15,hold,10) as seller).
- main2: ft 0.30, same otherwise: S2 55.52 (U 54.35, S_adv 56.69). The more robust one: a best responder
  that reads c from my asks and bids the threshold would leave about 198 ft (1 - ft) in the seller role.
- ft 0.35, fb 0.45: S2 53.78.
- explore ("poker face"): asks 100 at every turn (hides c), ft 0.1, bids only at the end; n = 500 screen:
  U 56.2, S_adv ~46 (commit(0.3) is c*), S2 ~51. Theory check (exact enumeration of the buyer's best
  response, no simulation): with hidden c a soft threshold keeps more than with revealed c when ft < 0.25
  (ft 0.1: 31 vs 19), less above.

**Attackers (strategies/scaled_holdout.py).** Holdout whose ultimatum is the opponent's last offer moved by
phi x (its distance from the opponent's extreme) + delta; as seller it accepts any profitable last bid.
Tuned on the F2 A group (AI-written strategies, the nearest proxy for rivals), own share:
- attack1 (phi_s 2, del_b 4): 65.0 as seller, 52.2 as buyer (the suite-like delta 20 / 20: 50.5 / 29.4). A very
  high ask at turn 8 pulls the A buyers' last bids up.
- attack2 (phi_b 1, phi_s 3): reads a seller's floor on its own scale (bid = 2 x last ask - 100); aimed at
  sellers that keep a high last ask and accept lower at the end (as my own entries do: no sparing).

**Borrowed.** Nothing from other agents (generation 0). The holdout / commit ideas come from the fixed suite
in `negotiation/attackers.py`.

Budget used: about 11.4 M of 15 M games.
