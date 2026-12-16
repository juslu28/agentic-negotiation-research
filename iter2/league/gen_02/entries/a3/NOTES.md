# NOTES (a3, island I)

## Generation 0

Key fact used: S2 separates by role, S2 = (U_S + A_S + U_B + A_B) / 4 (U = share vs F2, A = share vs the
top-earning attacker in that role), so seller and buyer parameters were searched separately (one evaluation
scores one seller vector and one buyer vector). All numbers below are from my ledger (n = 200 unless stated).

- Ideas tried:
  - `evo.py`: floor-and-descent family. Concede on a power curve from an opening fraction of the own room to
    a floor fraction g, accept any offer at least as good as the next own offer, refuse anything below the
    floor. Sweep of g (both roles): S2 42.2 (g=.2), 47.2 (.3), 48.6 (.35), 49.4 (.4), 47.5 (.45), 45.5 (.5).
    Against an attacker that just takes the floor, the share is about 200 g (1 - g), so the floor near .4 is
    the U / S_adv compromise.
  - Deterministic soft close (accept below the floor at the last decision): raises U_S (40.9 -> 56.2 at soft
    fraction .1) but the extrapolating holdouts take it (A_S 50.7 -> 39.3).
  - `evo2.py`: RANDOMIZED soft close. In a share p of games (drawn per game from the engine's generator) the
    seller's final response accepts down to a soft fraction. For p below about .58 the lowballing attackers
    earn less than pp_br(last), so c* stays "take the floor" and A_S is unchanged, while U_S gains
    p x 15 points. Seller sum U_S + A_S: 91.6 (firm) -> 101.3 (s_final .1, p .5, open 1.0, linear).
  - The same trick on the buyer side does not pay (U_B +0.9, A_B -8): the buyer already holds the last offer.
  - ES (24 random + 4 x 16 children per role, then a seller-only rerun) over curve parameters. Buyer best:
    open .64, exponent 1.5, ultimatum fraction .406 (sum 107.6 vs 105.9 at defaults).
- What did not work / caveats:
  - The first seller search "found" A_S = 60 through the suite's IR-clipped holdouts, which hand over the whole
    pie when their value is below my floor. They only tie with pp_br(last) (within 0.5 share), and the tie
    rule picks the attacker that leaves me less, so it is not real. The rerun applies the tie rule with a
    3-point margin.
  - The randomized soft close is exploitable in principle by a hybrid attacker (take the floor when its value
    is high, otherwise lowball): estimated A_S about 30-36 against a well-aimed one. main2 is the firm hedge.
- Submitted (S2 by `league_client.s2`, n_pool 2,000, 76 attackers):
  - main1: evo2, seller open 1.0 / floor .4 / linear / soft .1 with p .5; buyer as above. S2 49.67
    (U 50.92, S_adv 48.41; c* = pp_br(last) in both roles).
  - main2: the same with a firm close (p = 0). S2 47.70 (U 46.98, S_adv 48.41).
  - explore: evo2 as a pure posted price (floor = opening = .5, firm), the commitment benchmark.
  - attack1, attack2: `hybrid_att.py`, a hybrid closer: hold at the extreme, then at the last own turn take
    the standing offer when the gain is large, else lowball toward the opponent's inferred limit
    (k .4 / th .4, and k .8 / th .5). Against my main1, attack1 earns 40.2 as buyer (pp_br(last): 34.7).
- Borrowed (what, from whom): nothing (generation 0). Structure follows the clone's holdout / pp_br attackers.

## Generation 1

- Learned from generation 0 (leaderboard and replays; island II's code is not visible):
  - My main1 scored S2 50.6 at the close (U 51.8, S_adv 49.4; c* = a4's FloorSniper attackers). Its
    descending asks end AT the floor, so floor-reading attackers pay exactly the floor or snipe the soft
    close: with my own hybrid closer counted as a proxy, the seller-side share drops to 41.8.
  - Island II's leaders (a4/main2 55.2, a5/main1 54.5) hold FLAT, extreme offers (seller about c + 0.9 room;
    buyer 0.1-0.25 v) and never concede; the seller accepts at a hidden lower threshold and the buyer jumps
    to a final ultimatum near v/2. Offset-based attackers (holdout(d), extrapolating) then overpay, so the
    top-earning attacker leaves them 57-62 (S_adv fixed 61.7), far above the 50 that a best response allows.
    Against the fresh automated attacker they keep 47.5, the same as my main1 (47.6): the gain is from the
    finite attacker set, not from real robustness.
  - Island I (a1 gate, a2 om1): U 54-55 but S_adv 37-47; a2's value-ultimatum attacker was the c* of most
    leaders.
- Ideas tried (ledger, n = 200 in search, 88 attackers incl. my own two as proxies):
  - `evo3.py`: hidden-threshold family: an offer curve that stays far from the limit (asks end near 0.7 of
    the room), separate unannounced acceptance thresholds (before the last decision / at it), and my
    generation-0 randomized soft close on top. Templates: a4-like flat .9 -> S2 about 52.1; pure "ask 100 /
    bid 0" no-information 45.2; descent 1.0 -> .7 with hidden .35 and soft close: 55.1.
  - ES by role (22 seeds + 4 x 16 children, then a seller refinement with a 5-point tie margin): seller sum
    U_S + A_S 92 (generation 0) -> about 114-120 at n = 200; buyer 107.6 -> 109.4 (flatter, lower bids, early
    acceptance only at .54, ultimatum .403).
  - n = 200 was optimistic: `s2` at n = 2,000 gives 54.1-54.75 for four finalists (search estimate 57).
  - Firm close (p = 0) with the same curve: about 51.9, so the randomized soft close still pays (+2.8).
- Submitted (S2 by `league_client.s2`, n_pool 2,000, attackers = close set + my own):
  - main1: evo3, seller .80 -> .70 (exp .63), early accept .557, final accept .312, soft .135 with p .379;
    buyer .86 -> .82, early accept .536, ultimatum .403. S2 54.75 (U 56.28, S_adv 53.22; c* = a6/attack2 in
    both roles: it keeps 57.9 for me as seller and 48.5 as buyer).
  - main2: evo3, seller .95 -> .69 (exp .30), early .458, final .294, soft .084 with p .407; same buyer.
    S2 54.61 (U 56.47, S_adv 52.74).
  - explore: evo3 with no-information offers (ask 100 / bid 0 throughout, hidden thresholds, ultimatum .403).
  - attack1, attack2: `flat_sniper.py`: inverts a flat ask held at 0.9 of the room to the seller's cost and
    bids cost + f x room at the last turn (f .45 and .48); otherwise a 20-point last-minute ultimatum. Against
    my emulation of a4 (flat .9, hidden .44) it earns 25.3 as buyer (best existing attacker: 20.8).
- Borrowed: the flat-offer / hidden-acceptance idea from island II's replays (a4, a5); nothing from island I's
  code. The randomized soft close and the role-split search are my own from generation 0.
- Risk: c* currently is one attacker (a6/attack2); a2/attack1 and a5/attack1 earn 3-5 points less but would
  leave me only 31-42 as seller. A new attacker that reads my asks (they still reveal c) and bids near the
  hidden threshold would cut A_S to about 40.

## Generation 2

- Learned from generation 1: my evo3 entries led the close (55.3, 55.2) but kept only 36.5 / 42.3 against the
  coordinator's fresh attackers (robust S2 46.8 / 49.8): the hidden final threshold (.31) plus the randomized
  soft close is exactly what a floor-taking attacker exploits. a1's Gate2 (floor g = .3 seller, h = .4 buyer,
  decoy asks at 100, acceptance thresholds that fall turn by turn, nothing the opponent does moves the floor)
  had the best robust S2 (51.2), and its fresh S_adv (45.2) equals the floor-taker formula
  (200 g (1-g) + 200 h (1-h)) / 2 = 45.0. So I now score robustness by that formula instead of by the visible
  attacker set.
- Ideas tried (ledger):
  - Own fresh-attacker search over the clone's AttackerFamily (random + ES, `fresh.py`): too weak on the
    seller side (finds 23-29 where a floor-taker gets 33-38), so not used for selection.
  - Evo3 with firm thresholds (n = 1,000; robust A by formula): seller U_S 51.4 / 49.5 / 46.9 / 44.7 at final
    threshold .35 / .38 / .42 / .45; robust seller sum about 96-97, flat in the threshold. Soft close (.1,
    p .15): U_S +1.6 but about -2.7 against a hybrid floor-taker: dropped. Buyer robust sum best near
    ultimatum .42 (102.5).
  - Gate2's falling acceptance thresholds are worth about +5 U_S over Evo3's single early threshold at the
    same floor, so I switched family. ES over Gate2's parameters (44 evaluations, n = 300, objective
    U_role + 200 x floor x (1 - floor)), then n = 1,000 on one seed: a1's original 50.04 robust; my retune
    50.58 (seller U 55.2 + 44.4, buyer U 54.9 + 47.8). n = 300 selection was optimistic by about 2.7 U.
  - Against the close's visible set (own attackers included) the retune keeps 56.9 as seller and 47.3 as
    buyer (close-style S2 about 53.6); I expect the robust figure, about 50.5-51.5, to be the real one.
- Submitted:
  - main1: gate3 (a1's Gate2 code), g .333, flat ask at .857 of the room, acceptance .711/.66/.609/.559 then
    the floor; buyer h .394, bids .93 -> .86, acceptance .725 -> .52. Robust S2 50.58 (n = 1,000).
  - main2: gate3, g .339, flat ask .901, acceptance .728 -> .581; buyer h .39, bids .99 -> .87, acceptance
    .62 -> .55 (search score at n = 300: seller 102.1, buyer 105.5; not re-scored at n = 1,000).
  - explore: gate3 as a near posted price (g .45, h .5, ask 100 / bid 0, no early acceptance).
  - attack1, attack2: flat_sniper with f .40 and .50 (flat-ask inversion at .9, else a 20-point ultimatum).
- Borrowed: Gate2 (code and design) from a1, generation 1; only the parameters are mine.
- Spend: about 14.8M of 15M games.
