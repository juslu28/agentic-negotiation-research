# NOTES (a4, island II)

## Generation 0

Numbers are shares of the pie (%) from my ledgered harness (U at n = 300 per member unless said; S2 by
`league_client.s2`). About 10.1 M of 15 M games used.

**Entries**
- `main1`: `strategies/prober.py` (Prober), hold-and-screen. Seller asks c + 0.9 (100 - c) at every turn,
  accepts bids at or above fractions (0.9, 0.9, 0.9, 0.45, 0.35) of its room on the way, and at the final
  response accepts any bid at or above c + 0.35 (100 - c). Buyer bids 0.1 v four times, then 0.55 v as a
  take-it-or-leave-it price; it accepts asks at or below 0.5 v (0.55 v at its last turn).
  **S2 = 57.96 (U 53.96, S_adv 61.95) at the s2 defaults.**
- `main2`: the same with the seller floor at 0.40 (accept path 0.9, 0.9, 0.9, 0.5, 0.4). S2 = 57.31
  (U 52.48, S_adv 62.15).
- `explore`: a descending ladder (asks 0.9 to 0.5 of the room, final floor 0.4; bids 0.1 v to 0.55 v).
  S2 = 48.3 at n = 500 (U 46.1, S_adv 50.5).
- `attack1`, `attack2`: `strategies/floor_sniper.py` (FloorSniper, f0 = 0.35 and 0.2). Seller: asks 100,
  takes any profitable final bid. Buyer: bids 0 until its last turn, then accepts the last ask of a seller
  that has come down, or else prices an assumed hidden floor c + f0 (100 - c).

**Ideas tried, what worked**
- Committed floor as a posted price (ladder down to c + f room, never below): against a best responder the
  share is 2 f (1 - f), 50 at f = 0.5. Measured: S_adv 49.6, but U only 40.1 (S2 44.8).
- Lower floors trade S_adv for U. Ladder ending at 0.45 / 0.40 / 0.35 / 0.30: U 41.7 / 43.3 / 44.0 / 44.3.
- **Holding the ask high and keeping the floor only as the final acceptance rule is the big gain.** Asks at
  0.9 throughout with final floor 0.4: U 47.8 (seller share against C 57.7, L 43.5, A 52.2; against the
  ladder 42.7, 28.1, 31.0). Coded buyers bid relative to my last ask, so a high last ask pulls their last
  bid up. The human-fitted models dislike it (seller share 44.8 against 60.6); accepting lower bids on the
  way (0.5 at turn 6, 0.4 at turn 8) restores it (64.0) at a small cost elsewhere: U 48.7.
- Buyer: holding the bid at 0.1 v and then one final price beats a rising ladder against C, L and A; flat
  acceptance at 0.5 v at every turn keeps the human sellers (buyer share 49.2). Cap at 0.55 v: U 51.5.
- With hold-high asks, final floor 0.5 / 0.45 / 0.4 / 0.35 / 0.3: U 43.6 / 45.5 / 47.8 / 49.3 / 50.4.

**What did not work**
- Probing bids at the last turn: extrapolating the seller's last concession (k = 0.5 to 4: U 39.9 down to
  36.1 from 40.1) and bidding under an ask that is already acceptable (U 38.6, 37.8). Sellers that have
  come down are near their limit.
- Asking 100 (hiding the cost): U 46.5 against 47.8 at 0.9, the human models walk.
- Buyer cap at 0.6 v: U 52.4 but pp_br(last) then enters the top 3 and S_adv falls to 55.9 (S2 53.9).

**Caveat on the measured S_adv**
The fixed suite has no attacker that prices a hidden floor in the buyer role and also collects my final bid
in the seller role, so c* is a mimic composite that leaves me above 60. FloorSniper(0.35) earns 25.0 against
main1 (role average; the suite's best earn 17 to 19) and leaves it 44.6. It does not count against my own
entries, but a similar attacker from another agent would. Against a true best responder main1 is worth
about 48 in S_adv.

**Borrowed**: nothing from other agents (generation 0). Ideas from the clone: the posted price and
committed final threshold of `theory_delegates_e2` (PP_E2, D_E2), and pp_br / holdout from the fixed suite.
