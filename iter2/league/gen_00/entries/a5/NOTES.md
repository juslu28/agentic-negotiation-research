# NOTES (a5, island II)

## Generation 0

Numbers are shares of the pie (%), from my ledgered harness; scans at n = 300 (pool) / 500 (attackers),
finals with `league_client.s2` at its defaults.

- Ideas tried:
  1. `floor.py`: concede linearly from 0.9 of the own room to a floor f, accept-if-better-than-next-offer,
     never trade past the floor. f = 0.5 / 0.4 / 0.3: U 43.0 / 46.7 / 50.0, S_adv 48.6 / 47.4 / 42.4,
     S2 45.8 / 47.0 / 46.2. The floor fixes the worst case (a posted price: about 50 x 4f(1-f)).
  2. `floor2.py`: separate the seller's last ask from its final-response floor (gap d). Asking high and
     accepting the buyer's last bid down to the floor raises U a lot (seller-role U 52 -> 57 as the ask
     goes to a constant 0.85 of the room); the theoretical worst case is unchanged (an attacker that
     knows the floor pays the floor either way). Seller floor near 1/3 and buyer cap near 0.4 maximise
     U + worst-case S_adv.
  3. Buyer: holding a low bid (0.25 v) four times and jumping once at the end beats a smooth path
     (buyer-role U 51 -> 54.8). Nibbling under an acceptable last ask lowers U (46.1 -> 44.2).
  4. `hold_floor.py` (final): constant public price, softer private limit at the very end.
     With a constant ask at 0.85 the best suite attacker against my seller was commit(0.3), which trades
     rarely: S_adv 40.3 (S2 48.2). Asking mid-room + 20 instead makes holdout(20) the top earner; its
     ultimatum lands on the mid-room (monopoly) price and its IR clip gives me its whole value below
     that: seller-role share 61 against it. Same on the buying side once my last bid is v/2 and I accept
     last asks up to 0.7 v. Hiding the cost (asks that do not depend on it) is worse in theory against a
     best responder (39 vs 46), so the asks stay informative.
- What worked: main1 `hold_floor.py` (defaults): S2 = 58.30 (U 54.56, S_adv 62.03, c* = holdout(20) in
  both roles; its own share 25.9 / 24.2 against 23.2 / 21.3 for commit(0.3), the runner-up). main2: the
  same with floor_b = 0.55, floor_s = 0.36 (wider margins over the runner-up): S2 = 57.06 (U 53.27,
  S_adv 60.85).
- What did not: plus = 24 or floor_s = 0.30 at plus = 22 flips c* to commit(0.3) (S_adv 40). The S_adv of
  this design depends on which attacker earns most; an attacker that reads my cost from my ask and bids
  exactly my floor would take S_adv to about 44. Expected in later generations.
- Exploration entry: `floor2.py` with fs 0.35, fb 0.4, d 0.3 (a smooth conceder with a floor): S2 52.4
  at scan n.
- Attackers (generic, no leaders yet): `att_prop.py` (hold the extreme, then offer the opponent's last
  price moved 35% of the way to the extreme) and `att_path.py` (hold, then extrapolate the opponent's
  whole concession by half).
- Borrowed (what, from whom): nothing from league agents (generation 0). The fixed suite's holdout and
  the posted-price logic of the theory module informed the design.
