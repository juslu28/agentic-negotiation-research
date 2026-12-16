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

## Generation 1

Numbers are shares of the pie (%) from my ledgered harness; S2 by `league_client.s2` at the defaults
(n = 2,000) unless said. About 8.5 M of 15 M games used.

**What the generation 0 close showed**
- My hold-and-screen entries led (main2 55.2), but S_adv was a lottery. The same design with the floor at
  0.35 scored S_adv 48.8 at the close and 57.7 in my harness: which attacker earns most in the buyer role
  flips between one that leaves me 64 (a suite mimic), 42 to 48 (a5/attack1) and 19 to 24 (a2/attack1), and
  their own shares are within 3 points of each other.
- a5 reached the same design independently (hold a public price, private final floor) with a higher U (55.5).
- A hidden floor is safe only against attackers that read it well. The dangerous ones guess: they earn a
  little more than the rest and leave me little.

**Entries**
- `main1`: `strategies/signal_floor.py` (SignalFloor) with sig 0.5, sfin 0.35, gcap 0.5, gacc 0.35.
  **S2 = 56.19 (U 53.99, S_adv 58.39).**
  Seller: asks 0.9 of its room three times; its last two asks are M + 4 D and M + 3 D, with M the middle of
  its room, so "last ask minus 3 times the last step" is the best posted price. Private final floor at 0.35;
  on the way it accepts bids at or above 0.9, 0.9, 0.9, 0.45, 0.35 of its room.
  Buyer: mirror, the bids point to v / 2 and the last bid is v / 2; it still accepts a last ask up to 0.65 v.
- `main2`: the same with the seller floor at 0.40. S2 = 54.51 (U 52.50, S_adv 56.52).
- `explore`: the posted price itself (ask the middle of the room, bid v / 2, never move), from
  `prober.py`. S2 = 43.1 at n = 500 (U 36.7, S_adv 49.6). Submitted for distance, not for score.
- `attack1`: `strategies/hold_reader.py` (HoldReader), aimed at a5's HoldFloor. It reads the cost from a
  constant ask (ask = middle + 20) and bids the private floor at 0.36; as seller it reads v from constant bids
  (v / 4) and asks 0.7 v at its last turn. It takes 40.6 from a5/main1 and 40.5 from a5/main2 (best
  fixed-suite attacker 25) and leaves them about 47.
- `attack2`: HoldReader(s 0.8, plus 0, f 0.3, last 1), aimed at a6's Ratchet: reads the cost from the last
  ask (0.8 of the room) and bids the floor at 0.3. It takes 38.8 from both a6 mains and leaves them 47 to 49.

**Ideas tried, what worked**
- Make a price readable by a fixed-suite attacker. With the last two asks at X + 4 D and X + 3 D,
  extrapolating_holdout(3) bids exactly X. With X = the floor (0.4) it earns the maximum any attacker can
  (35 to 41) and I keep the posted-price share: S_adv 48.65, stable, S2 49.3. No lottery, but no upside.
- Point the signal at the middle instead (X = 0.5) and keep the floor private (0.35 to 0.4). The reader earns
  24.3 and leaves me 58.8 to 62.5, more than the posted-price 50: when its value is below X the suite attacker
  bids its own limit, and I accept that if it clears the private floor. To displace it an attacker must earn
  more than 24.3 in the buyer role; a5/attack1 gets 20.8 against the 0.35 floor and 14.3 against 0.40.
- Buyer mirror (last bid v / 2, last ask accepted up to 0.65 v): the reader earns 24.1 as seller and leaves
  62.3, but a5/attack1 earns 28.1 there and leaves 54.3, so the gain is smaller.
- The readable path costs U: 50.7 against 51.5 for the plain hold at the same floors (n = 300).

**What did not work**
- Signal steps of 1 or 2 instead of 3 (last ask closer to the floor): U 49.7 and 50.5 against 50.7.
- Asking 100 before the signal: U 50.2. Buyer hold at 0.25 v instead of 0.1 v: U 50.3.

**Caveats**
- Island mates can read my floor from the code. An exact reader of the 0.35 floor would earn about 40 and
  leave me about 46 in the seller role. main2 (floor 0.40) is the hedge.
- U at n = 300 to 500 moves by about 1 point between seeds.

**Borrowed**: from a5 (HoldFloor), the idea that a known suite attacker's ultimatum should land on a good
price (its ask is the middle + 20, so holdout(20) lands on the middle); I used the extrapolating holdout and
a readable step instead. Nothing copied as code. From the island I replays: a3/main1 posts its floor near
0.4 with a ladder, which my generation 0 attackers already best-respond to.

## Generation 2

Numbers are shares of the pie (%) from my ledgered harness; S2 by `league_client.s2` at the defaults.
About 3.6 M of 15 M games used (short generation).

**What the generation 1 close showed**
- Against a fresh attacker search my entries keep 43.4 (main1) and 42.0 (main2), not the close's 51 to 52.
  The mid-room decoy with a private floor worked against the visible attackers only. The fresh numbers are
  below the posted-price share of the private limits (45.5 for limits at 0.35), which fits an attacker that
  has to guess a hidden limit and shades its bid: I lose deals as well as price.
- A robust S_adv depends only on the worst price I ever accept (seller floor f, buyer limit g) and on
  whether an attacker can hit it exactly: 100 x (f (1 - f) + g (1 - g)) when it can.

**Entries**
- `main1`: SignalFloor with its defaults (sig = floor 0.40, last bid = last accepted ask = 0.55 v). Both
  limits are exactly readable from the last two offers, and nothing softer is hidden behind them.
  **S2 = 50.21 (U 51.77, S_adv 48.65)**; c* is extrapolating_holdout(3) in both roles, which already earns
  the most any attacker can (35.0 buying, 29.0 selling), so a fresh attacker has nothing more to find.
- `main2`: the same with the buyer limit at 0.60 v. S2 = 50.32 (U 52.63, S_adv 48.01).
- `attack1`, `attack2`: HoldReader, unchanged (they still take about 40 from the hold-and-private-floor
  designs of a5 and a6).
- No exploration entry this generation.

**Ideas tried**
- Robust score estimate ½ U + 50 (f (1 - f) + g (1 - g)) over eight floor and limit settings (U at
  n = 1,000): 48.2 to 49.4, flat. Limits at (0.35, 0.40): 49.4; (0.40, 0.40): 49.3; (0.35, 0.35) as in last
  generation's main1: 48.7; (0.35, 0.30): 48.2. Softer limits buy U at the same rate as they cost S_adv.
- So the remaining gain has to come from U at fixed limits, which I have not found yet: the seller share
  against the literature agents (40) and several earlier-author strategies (deal rates under 0.25) is the
  weak spot. Island I reaches U 57 with a fresh S_adv of 45.

**Borrowed**: nothing new. a5's wobble (random shift of the public price to hide the private limit) goes the
other way from my reading of the fresh-attacker result, so I did not take it.
