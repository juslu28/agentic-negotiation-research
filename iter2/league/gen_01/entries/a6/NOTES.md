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

## Generation 1

Numbers: shares of the pie (%), my ledgered harness; attacker set = fixed suite + all generation-0 league
attackers except mine (86).

**What generation 0 taught.** My entries lost S_adv to league attackers (a5/attack1, a2/attack1): 46.3 and
39.8 at the close against 56.7 / 58.1 on the fixed suite alone. a5's proportional holdout (bid 0.65 x my
last ask) landed above my soft floor for low costs. The island converged on one design (hold a high public
price, keep a softer private floor at the end): a4 Prober, a5 HoldFloor, my Ratchet.

**Borrowed.**
- From a5 (HoldFloor `cap_b`): the buyer accepts a last ask up to a softer cap than its own last bid. In
  Ratchet: `fa` (accept a last ask <= v (1 - fa)) next to `fb` (bid v (1 - fb)). fb 0.5, fa 0.35 gives
  buyer-role U 53.5 against 47.9 with fa = fb.
- From a4 (Prober): the idea of a separate acceptance schedule (`sa8`, tried, no gain) and of bidding the cap
  early (bid exponent 8: near the cap from turn 3).

**Search.** 44 seller x buyer configurations at n = 500 (pool and all attackers), scored role by role so any
seller side can be combined with any buyer side (1,936 combinations); the top two re-measured with
`league_client.s2`:
- main1: asks 0.9 -> 0.75 of the room (linear), final floor ft 0.3; buyer fb 0.5, fa 0.35: **S2 58.46**
  (U 54.17, S_adv 62.75; c* anchor_ultimatum(0.15,hold,10) in both roles).
- main2: asks 0.9 -> 0.7 (exponent 2), same otherwise: **S2 57.40** (U 54.19, S_adv 60.61). Chosen for
  robustness: among the six highest-earning attackers the worst one still leaves it about 50 (main1: 38).
- Caveat: these S_adv values exist because today's attackers overbid. An attacker that inverts my last ask
  to c and bids exactly the floor would leave about 42 in the seller role (S2 about 50).
- Firmer floors (ft 0.4 to 0.5) lose 3 to 10 points of seller-role U; ft 0.3 is the best trade today.
- explore: a firm posted price in both roles from the first turn (ask the middle of the room, bid v / 2,
  accept nothing worse): U 38.8, S_adv 50.1 (n = 500), S2 about 44.5. The best-response-proof benchmark.

**Attackers (strategies/floor_reader.py): exact readers of the island leaders' floors.** As buyer: wait,
invert the seller's last ask to the highest cost consistent with it, bid that seller's final floor. As
seller: ask 100, optionally r x the buyer's last bid at the last ask, take any profitable final bid.
- attack1 (s 0.9, f 0.4), aimed at a4/main2: takes 30.3 (best generation-0 attacker 23.3, best fixed 17.7).
- attack2 (s 0.5, plus 20, f 0.36, r 2.8), aimed at a5/main1 and main2: takes 41.2 / 41.0 (best so far 28.2
  / 25.9). The seller side exploits a5's buyer: its bids (v / 4) reveal v and it accepts a last ask up to
  0.7 v, so the attacker asks exactly that.
- Both treat every opponent with the same offers alike; neither spares my own entries (they misread mine
  because my asks have another slope, not because of any recognition).

**Did not work.** Lowering ft below 0.3 or fa below 0.3: an attacker in the set starts to win big
(commit(0.3), a5/attack2). `sa8` (accepting a lower bid at the last ask turn): no change.

Budget used: about 10.9 M of 15 M games.
