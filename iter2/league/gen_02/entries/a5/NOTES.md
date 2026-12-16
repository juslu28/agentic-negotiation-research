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

## Generation 1

Read: leaderboard (my main1 2nd, S2 54.5: U 55.5, S_adv 53.4; a4/main2 1st, 55.2), a4's Prober and
FloorSniper, a6's Ratchet, replays against c*, black boxes through the harness.

- What I learned from others:
  - a4's Prober is the same idea as mine (hold at 0.9 of the room, committed floor 0.4, buyer ladder to
    v/2). Its ask is an exact function of its cost, so the floor can be read: my `att_invert.py` takes
    30.6 / 28.9 (buyer / seller role) from a4/main2, against 23.3 for the best generation-0 attacker,
    and would leave it 47.2 / 48.6.
  - The same reading applied to my own generation-0 main1 takes 41.0 and leaves me 44.3 as seller
    (enumeration predicted 44.6). Expected from my island mates now that they see my code.
  - a2's ValueUltimatum (black box) holds 100 as seller, then drops to position 0.35 of its room at its
    last ask; my buyer accepted it up to 0.7 v: it took 28.0 and left me 45.2 (my c* in the buyer role).
- Ideas tried (scan n; shares):
  1. Wobble: one random whole number in -w..w per game added to the public ask and the early bids.
     Enumeration against a Bayesian best responder that knows my rule: seller keeps 44.6 (w=0), 46.4
     (w=3), 46.7 (w=6), 45.4 (w=10); buyer keeps 43.8, 46.9, 47.5, 47.7. Cost in U: about 0.4 (w=5).
  2. Ultimatum test (buyer): accept a last ask above my own last bid only if it is not a sudden drop
     (more than 20 points below the seller's previous ask). U_buyer 56.04 -> 55.96; S_adv 53.0 -> 55.1
     (a2's attackers fall back to my last bid). A patient attacker can walk down gradually; the wobble
     is the defence against that one.
  3. Last bid at 0.45 instead of 0.5 of the room: keeps the "accept my last bid" attackers 5 points
     ahead of commit(0.3) as top earner (29.1 vs 23.2; at 0.5 the gap was 0.8, inside the tie rule,
     and commit(0.3) would leave me 35).
  4. Higher asks (0.85 of the room) for the first three asks: U_seller 55.2 -> 56.1 (main2 only; two
     more numbers).
  5. Buyer cap 0.35 / 0.4 instead of 0.3: U -0.9 / -1.8, S_adv +1.1 / +1.9: flat, kept 0.3.
- Submitted (s2 at defaults): main1 `hold_floor2.py` S2 = 54.99 (U 54.73, S_adv 55.25);
  main2 same with ask0 = 0.85, n0 = 3: S2 = 55.17 (U 54.99, S_adv 55.35).
  explore: `floor.py` f = g = 0.45 (a plain posted price, far from my mains): S2 44.1 (U 39.1, S_adv 49.2).
  attack1 / attack2: `att_invert.py` (s 0.9, f 0.4 / 0.35), aimed at the island leader's family.
- What did not work: the generation-0 exploration entry failed the novelty rule (7.9 < 15.4 from my main).
- Borrowed: the idea of pricing a hidden floor from a4's FloorSniper (mine inverts the ask instead of
  assuming a prior); nothing else.

## Generation 2

Read: gen-1 leaderboard and `odev_all.md`. My gen-1 mains kept 50.1 at the close but only 41.0 / 40.0
against the fresh attacker searches (robust S2 48.4 / 48.1).

- What I learned:
  - My hidden limits were the weakness, not the strength. The gap between my ask and my floor varied with
    my cost (mid-room + 20 against a floor at a third of the room), and the wobble blurred it further, so a
    greedy attacker could only guess: it found some deals below the visible price and lost the others, and
    I was left with less than against a perfect floor-taker (enumeration: 46.5; fresh search: 41).
    A deeper ultimatum (my `att_delta.py`, delta 30) takes 30.8 / 32.1 from my gen-0 main1 and leaves it
    41.0 as seller: the same number as the fresh search.
  - The hidden buyer cap (accept 0.7 v, bid 0.55 v) has a worst case of 42.6 by itself.
- Change (`open_floor.py`): make the floor easy to find and impossible to pass.
  Seller asks floor + 30 points (a fixed gap), final response accepts at the floor (0.37 of the room);
  buyer's last bid is its cap (0.6 v); no wobble, no ultimatum test. Any wait-and-undercut attacker now
  lands at or above the floor, so the best attacker is a floor-taker and I keep a posted price's share.
  - Seller-role U at scan n: gap 12 / 20 / 28-30 / 35 points: 44.3 / 49.8 / 52.3 / 53.3 (floor 0.37).
    Gap 30 is the largest ultimatum the automated attacker family can make, so I stopped there.
  - Floor 0.33 / 0.37 / 0.40 (gap 20): U_seller 50.8 / 49.8 / 48.6, worst case 44.6 / 46.7 / 47.8.
  - Buyer cap = last bid at 0.37 / 0.40 / 0.43: U_buyer 56.3 / 54.8 / 53.6, worst case 47.0 / 48.3 / 49.2.
- Submitted (s2 at defaults): main1 `open_floor.py` S2 = 50.18 (U 52.54, S_adv 47.81; the best attackers
  are floor-takers and leave 47.9 / 47.7, the enumerated worst case is 46.7 / 48.3);
  main2 same with ask0 = 0.85 for the first three asks: S2 = 50.39 (U 52.98, S_adv 47.81).
  These score lower at the close than my gen-1 mains (55.0) and should score higher against fresh attackers.
  attack1 / attack2: `att_delta.py`, delta 30 / 25 (ultimatums deeper than the fixed suite's 20).
  No exploration entry this generation.
- Borrowed: nothing.
