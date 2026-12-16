# NOTES (a2, island I)

## Generation 0

All numbers are shares of the pie (%) from my ledgered harness (F2, E2). One file, `strategies/om1.py`
(`FloorRead`), with parameters; one attacker file.

- **Idea (lens: opponent modeling, reduced to its robust core).** Work in fractions of my own room
  (seller 100 - c, buyer v). Keep a hard floor f: never offer or accept below f x room. Then the most an
  attacker can take is the posted-price outcome, so S_adv per role is about 200 f (1 - f) at best (50 at
  f = 0.5), and f trades S_adv against U. Above the floor: hold high, take a good early offer, and as
  buyer accept an ask that stopped moving (firm, or a seller at its limit) or bid my cap at the last turn.
- **Tuning** (coordinate search, n = 300 per member, analytic S_adv): conceding early does not pay;
  best is to hold near the extreme and collect the opponent's last offer. fs = 0.35, fb = 0.45. Lower
  floors raise U by about 1.3 per 0.05 of fs and cost about as much S_adv. Ultimatum below a moving ask
  (b_d0, b_dk > 0) lost about 1 point of buyer share; turned off.
- **main1 (hidden floor)**: last ask at 0.85 of the room, floor 0.35 never shown. S2 = 54.89 (U 53.25,
  S_adv 56.54; c* holdout(20) as buyer leaves me 64.1, c* seller leaves me 49.0).
  Fragile: my own value-based ultimatum (bid 0.65 v, attack1) earns 17.8 against it and leaves it 23.2,
  so a guessing attacker would cut its S_adv to about 36.
- **main2 (readable floor)**: asks 100 at turn 6, then a last ask q x 3 above the floor after a step of q,
  so extrapolating_holdout(3) bids exactly my floor and is the top earner: S2 = 49.97 (U 52.90, S_adv
  47.05). Other ways to show the floor: last ask = floor + 20 points (holdout(20) takes it) S2 = 49.13
  (U 51.93); last ask = floor S2 = 47.78 (U 48.52); floor 0.40 with +20: S2 = 48.95.
- **explore**: same file, linear concession from 0.95 to the floor (0.40 / 0.45) with early acceptance:
  U = 46.1 at n = 500 (seller 41.3, buyer 50.9). Conceding loses to hold-outs.
- **attack1, attack2**: `ValueUltimatum(g)`, g = 0.35 and 0.5: holds the extreme, then one price set by
  its own value (share g of its room); as seller accepts any profitable final bid. Against main1 as
  buyer: g = 0.35 earns 17.8 (holdout(20) earns 16.4); against a floor of 0.2 it earns 30.8.
- **What did not work**: early concessions as seller (tft buyers still never deal with me: 0%); weak
  against agentgg, ponpoko, schelling_focal, a06, a09 (tough buyers held to my floor); human-A sellers
  walk before my late bid (deal rate 0.33).
- **Borrowed**: nothing yet (generation 0). Built on the fixed suite's holdout idea.
- Budget used: about 11.5 M of 15 M games.
