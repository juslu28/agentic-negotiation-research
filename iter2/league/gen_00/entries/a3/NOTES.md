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
