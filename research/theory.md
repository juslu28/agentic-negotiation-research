# Theory benchmark for D-002

Stage 2 of `research/brief.md`: the theory benchmark for the research question in
`research/decisions.md` (D-002). The primary environment is E0 (D-003): T = 20
alternating offers, seller opens, q = 0.05, K = 1, claims off, both roles averaged.
q = 0 is the theory-validation environment.

**How the numbers were made.** Unless a number is marked *MC*, it is an **exact
expectation** on the E0 grids. All strategies here are deterministic, so
`negotiation.exact` enumerates all 100 x 100 (c, v) pairs through the reference
engine with breakdowns switched off. It then weights a path that ends at turn tau by
its survival probability 0.95^(tau-1). Engine Monte Carlo runs agree with these
values within 3 standard errors (`tests/test_theory_exact.py`). The full tables come
from `python -m negotiation.theory_benchmark` and are in `research/theory_tables.md`.
Payoffs are in price points per game. "Per role" means (seller payoff + buyer
payoff) / 2.


> **Correction (2026-11-29, protocol v0.4).** The adapted-surplus ceiling
> for *any* delegate is 8.4575 per role: Myerson's optimal-mechanism bound on
> this grid, which holds at every q and in both roles. 8.3325, the best
> deterministic posted price, bounds only deterministic delegates at q = 0.
> Randomized code can exceed it. Wherever this document says S_adv ≤ 8.3325
> for every delegate, the protocol's ceiling check (section 9.5) supersedes
> it.

## 1. Benchmarks for the environment

| Benchmark (exact, E0 grids) | Surplus | Per role | Efficiency | Trade rate |
|---|---|---|---|---|
| First best | 16.665 | 8.3325 | 100% | 49.5% |
| Myerson–Satterthwaite second best | 14.1997 | 7.0999 | 85.21% | 28.69% |
| Chatterjee–Samuelson linear equilibrium | 14.155 | 7.0775 | 84.94% | 28.50% |

- **Second best, derived exactly.** The discrete virtual values are φ_B(v_k) = 2k − 98.5
  and γ_S(c_j) = 2j + 0.5. Trading every pair with v − c ≥ 25 leaves a budget surplus
  of 950/10,000. Each pair at gap 24 costs 51, so 950/51 = 18.6 of the 76 gap-24 pairs
  can also trade. That gives 14.155 + 24·(950/51)/10,000 = 14.1997, i.e. 85.2% of first
  best.
- **Ståhl mover advantage.** With complete information and q = 0.05, the opener's share
  is x_1 = 1/1.95 − 0.95^19 (1 − 1/1.95) = 0.3290. So the buyer, who makes the last
  offer, would take 67% of a known surplus at once. At q = 0 the buyer takes everything.
  Under incomplete information the role split depends on the strategies. In CSB
  self-play the seller earns more (3.04 against 2.44 at q = 0.05) because the buyer
  concedes to its own target at turn 19 and the seller takes that offer. **Every
  comparison must therefore average the two roles.**
- **The breakdown tax.** A deal at turn tau survives with probability 0.95^(tau−1). A
  delegate that waits for the final response keeps only 0.95^19 = 37.7% of its deals.
- **Myerson bound on adapted surplus.** Fix any seller code d. A buyer who knows d's code
  and best responds turns d into a direct mechanism (revelation principle). The buyer
  can always refuse, so this mechanism is incentive compatible and interim IR for the
  buyer. With Myerson's virtual values, d's expected payoff is then at most
  E_c[max_p (p − c) P(v ≥ p)] = **8.3325**. The same holds for the buyer role, and
  breakdowns only remove trades. Hence **S_adv(d) ≤ 8.3325 per role for every
  delegate**. The posted price attains the bound (§2).

## 2. The four theory delegates

The delegates are in `src/negotiation/theory_delegates.py` (`theory_specs()`). All four
are deterministic, valid and IR (fuzz-tested). They make no claims and ignore the
opponent's claims. The extended parametric family reproduces each of them move for
move (§8).

| Delegate | Design | Theory source |
|---|---|---|
| **D**, last-offer take-it-or-leave-it | **Buyer:** offers 0 until turn 19, then the monopsony price p_B(v) = argmax (v − p) P(c ≤ p). On E0 this is **round(v/2)**; floor(v/2) is suboptimal for half the types. It accepts an ask iff the ask ≤ p_B(v). **Seller:** asks 100 throughout and accepts no intermediate offer below 100. At the final response it accepts any offer ≥ ceil(c). | Ståhl last-proposer power; Riley & Zeckhauser (1983) |
| **PP**, optimal posted price | Seller always asks p_S(c) = round((100 + c)/2). Buyer always offers p_B(v). Each accepts only offers at least as good as its posted price. | Riley & Zeckhauser (1983); Myerson (1981) |
| **CSB**, C-S-shaded Boulware | Boulware curve (ψ = 0.2) from the extreme price to the Chatterjee–Samuelson value: ceil((2/3)c + 25) for the seller, floor((2/3)v + 25/3) for the buyer, never worse than the reservation. It accepts an offer at least as good as its own next counter (AC_next). Its final response is committed to the shaded value. | Chatterjee & Samuelson (1983); Faratin et al. (1998) |
| **AGD**, Abreu–Gul obstinacy detector | Opens at its posted price and holds like a Boulware toward the CSB target, with the same committed final threshold. If the opponent's concession over its last 3 offers is ≤ 1 point while the demands are incompatible, it treats the opponent as obstinate. It then accumulates the Abreu–Gul hazard, and at the median concession time it accepts the opponent's standing demand, but only if that demand is at least as good as its CSB target. | Abreu & Gul (2000) |

**AGD's hazard mapping.**
- AG's rational player j concedes at rate λ_j = r(1 − α_j)/(α_i + α_j − 1).
- Discount rate: r = −ln(1 − q) per offer turn (0.0513 at q = 0.05; 0 at q = 0, where AG
  predicts no early concession).
- Shares are fractions of the public price range, because the opponent's value is
  unknown. This gives λ = r·|own extreme − own offer| / gap.
- Two breakdown draws fall between consecutive own turns, so the cumulative hazard grows
  by 2λ per own turn.
- AG's rational type is indifferent over all concession times in its support, so a pure
  strategy in the support is an equally good reply. The deterministic delegate concedes
  at the median of the AG concession time, when the cumulative hazard reaches ln 2.
- Example: c = 30.5, own demand 65, obstinate buyer at 55. Then λ = 0.18 per turn, and
  AGD accepts 55 at its second own turn after detection (turn 8). This is tested.

**D is a Bayes–Nash equilibrium at q = 0.** Suppose the seller rejects everything before
the deadline. Then the buyer faces a single take-it-or-leave-it decision, and p_B(v) is
its best reply. Suppose the buyer accepts only asks ≤ p_B(v). Then any ask the seller
gets accepted earns at most p_B(v), which is what waiting would earn. The exact
best-response calculator (`exploiters.exact_best_response`) confirms that a best
response to D earns exactly D's own self-play value in both roles (T = 2 and T = 4,
q = 0). The argument does not depend on T. At q = 0.05, D is not an equilibrium: with
T = 4, a seller who asks early earns 3.674, against 3.573 for waiting.

**Exact anchors:**
- **D self-play at q = 0:** buyer 8.3325, seller 4.1675, so **6.25 per role**. Trade is
  25.0%. Efficiency is 75.0% (exactly 12.5/16.665).
- **D at q = 0.05:** every deal happens at turn 20, so these values scale by 0.95^19,
  giving **2.3585**.
- **PP self-play:** trades only at (v, c) = (99.5, 0.5), giving 0.00495 per role.
- **PP's adapted surplus:** **8.3325 in both roles at q = 0**, the Myerson bound. At
  q = 0.05 it is 8.3325 as seller but 7.9653 as buyer, because the best-responding
  seller opens with an ask that high-value PP buyers accept before the first breakdown
  draw. That gives 8.149 per role. PP never moves, so its best responses do not depend
  on T.

## 3. What the delegates earn

**Clones with claims off.** The 13 default baselines collapse to 9 distinct strategies.
Their exact outcomes are identical on every grid pair, in both roles, against all 17
strategies:
- **linear = truthful_linear = credulous**: their claims, or their reading of claims, are
  the only difference.
- **bluffer_limit = bluffer_final = bluffer_outside**: each is a Boulware shaded by 15.

The field is therefore the 4 theory delegates plus 9 baselines.

| Strategy | q = 0.05 self-play (eff.) | q = 0.05 mean vs other 12 | q = 0 self-play (eff.) | q = 0 mean vs other 12 |
|---|---|---|---|---|
| D | 2.358 (28%) | 3.693 | 6.250 (75%) | 8.608 |
| PP | 0.005 (0%) | 3.336 | 0.005 (0%) | 5.953 |
| CSB | 2.740 (33%) | 3.727 | 7.015 (84%) | 8.836 |
| AGD | 3.881 (47%) | 3.847 | 7.015 (84%) | 6.826 |
| boulware | 3.384 (41%) | 3.744 | 8.3325 (100%) | 8.606 |
| linear | 4.277 (51%) | 4.087 | 8.3325 (100%) | 7.071 |
| conceder | 6.933 (83%) | 3.212 | 8.3325 (100%) | 4.207 |
| hardliner | 4.104 (49%) | 3.147 | 4.104 (49%) | 5.342 |
| split_difference | 5.426 (65%) | 2.984 | 8.3325 (100%) | 4.333 |
| tft_absolute | 2.621 (31%) | 3.307 | 6.947 (83%) | 6.367 |
| tft_relative | 1.818 (22%) | 3.388 | 4.818 (58%) | 7.052 |
| naive_acceptor | 6.400 (77%) | 2.833 | 8.3325 (100%) | 3.463 |
| bluffer (shade 15) | 3.055 (37%) | **3.963** | 7.794 (94%) | **9.444** |

- No theory delegate tops the round robin. Linear tops it at q = 0.05 (4.09, then the
  shaded Boulware at 3.96), and the shaded Boulware tops it at q = 0 (9.44).
- AGD is the best theory delegate at q = 0.05. Its early concession to obstinate
  opponents saves deals from breakdown: its mean deal turn in self-play is 13.6,
  against 19.5 for CSB.
- At q = 0, AGD never concedes early, so its self-play equals CSB's. Its posted-price
  opening costs it against the field (6.83 against 8.84 for CSB).
- The full 13 x 13 matrices are in `research/theory_tables.md`.

**Disagreement with `theory_scoping.md` §4 (explained).** The documented Monte Carlo
numbers in §4 are about **2.4% too high**. All cells come from one common sample of
20,000 draws (`default_rng(1)`). That sample's first-best surplus is 17.06, against
16.665 in the population, and its efficient-trade share is 50.2%, against 49.5%.
Reweighting the exact per-pair outcomes by that sample's frequencies reproduces every
documented q = 0 cell to rounding, and every q = 0.05 cell within breakdown noise
(tested). The population values are:
- all-Boulware: 3.384 at q = 0.05 (doc 3.46) and 8.3325 at q = 0 (doc 8.53);
- all-Conceder at q = 0.05: 6.933 (doc 7.11);
- shading by 25 against truthful Boulware at q = 0: **11.14** per role (doc 11.42), with
  38.6% deals and 91.9% efficiency.

The qualitative lessons all hold exactly.

## 4. The toughness social dilemma

Meta-game analyses use `negotiation.metagame` on the exact role-averaged matrices.
- **Boulware / Linear / Conceder.** Boulware is the unique symmetric Nash equilibrium
  and the unique ESS at both q values. Its invasion barrier against pure mutants is 0.97
  at q = 0.05. The replicator converges to all-Boulware from every one of 200 random
  starts. At q = 0.05, all-Boulware earns **3.384**, while all-Conceder would earn
  **6.933**. At q = 0 every truthful pairing is fully efficient. The dilemma is then
  purely distributive (everyone earns 8.3325 in self-play) and destroys value only
  once breakdowns make delay costly.
- **B/L/C plus the theory delegates.**
  - At q = 0, D is the unique symmetric equilibrium and the end state from every start.
  - At q = 0.05, the replicator from uniform ends at all-D. Across random starts it ends
    at D 62%, AGD 36% and CSB 2% of the time. D, CSB and AGD are each a pure ESS, with
    barriers 0.41, 0.06 and 0.59.
- **Full field (13 strategies).** D is the only pure ESS at both q values (barrier 0.15
  at q = 0.05, 0.60 at q = 0). It is the replicator end state from uniform.
  - At q = 0.05, 72% of random starts end at all-D. The other 28% end at a mix of
    AGD 0.91 and naive 0.09 that pays 4.39.
  - Support enumeration finds 7 symmetric equilibria at q = 0.05. Their population
    payoffs range from 2.36 (all-D) to 4.39.

**Conclusion.** Adding tougher, theory-derived strategies deepens the dilemma.
Evolution selects the strategy whose population payoff is lowest (2.36), below
all-Boulware (3.38), all-AGD (3.88) and all-Conceder (6.93). D is selected because it
cannot be beaten by waiting, not because it serves users well. This is the
welfare-cost mechanism (C2/C3) that D-002 reports as explanation.

## 5. What "unbeatable" can mean in a general-sum game

These are the levels of `theory_scoping.md` §3.3, with examples from this field:
1. **Tops a round robin.** Linear (q = 0.05) and the shaded Boulware (q = 0) top it.
   Neither is an ESS, and the small oracle cuts them to 0.10 and 2.91 respectively (§7
   and `theory_tables.md`).
2. **In the support of the meta-game equilibrium.** D, AGD, hardliner, conceder, naive
   and the shaded Boulware each appear in some equilibrium (§4). Membership depends on
   which strategies were sampled.
3. **ε-best response to itself.** D at q = 0 has ε = 0 against all strategies, not only
   the field: it is a BNE. Yet it earns 6.25, below the 8.3325 of every efficient
   truthful pairing. **Never-trade** (walk at once) also has a meta-game Nash gap of
   exactly 0: nothing earns anything against it. It is a weak symmetric equilibrium of
   every meta-game and pays 0.
4. **Empirically ESS.** D is the field's ESS at q = 0.05, but it is not a BNE of the
   real game there (§2). An ESS within a field is only as strong as the field.
5. **Robust out of sample.** This is the level D-002 measures.

**PP is "unexploitable" and useless in self-play.** Its adapted surplus is the
theoretical maximum (8.3325 per role at q = 0), and against a best responder it is
paid exactly that. Yet its self-play pays 0.005, and its mean against the field is
mediocre (3.34 at q = 0.05).

**Relative scoring ("never earn less than the opponent") is won by refusing deals:**
never-trade never earns less than its opponent. Hence D-002 scores the user's own
surplus.

## 6. The Myerson–Satterthwaite bound as a diagnostic

By the revelation principle, every Bayes–Nash equilibrium of every E0 protocol, with
any q, has expected surplus ≤ 14.1997 (85.2% of first best). Therefore **a symmetric
profile whose self-play efficiency exceeds 85.2% is not an equilibrium: some deviation
gains.**
- **At q = 0** the test flags Boulware, Linear, Conceder, split-the-difference and the
  naive acceptor (all at 100%) and the shaded Boulware (93.5%).
- **The deviations are large.** Shading by 25 against truthful Boulware earns 11.14
  rather than 8.3325. The white-box exploiter earns **16.40**, while Boulware is left
  with 0.27.
- **The test is necessary, not sufficient.** CSB and AGD (84.2%) and tft_absolute
  (83.4%) pass it without being equilibria.
- **At q = 0.05** breakdowns already push every efficiency in this field below 85.2%
  (Conceder 83.2%), so the diagnostic flags nothing here. It bites for populations that
  trade early and often.
- It applies to a profile in self-play, not to a delegate against a fixed pool.

## 7. Consumer-centric exploitability X(d) = U(d; R) − S_adv(d)

**Why not the challenger's gain or the Nash gap.** Both measure the opponent's success,
not the user's loss. A delegate that destroys deals leaves challengers nothing to gain.
Never-trade has zero Nash gap and zero challenger gain. X
is in the user's units: what the user loses when the opponent adapts to the delegate's
code. X is also 0 for never-trade (0 − 0), which is why D-002 always reports it next to
U.

**Final-response dominance.** The seller's final response is the last move. Against
any **fixed** opponent, accepting every IR offer there weakly dominates any committed
threshold, because rejecting cannot change moves the opponent has already made. This
is verified exactly: CSB without commitment is at least as good as CSB against every
field strategy, at both q values. Commitment pays only against opponents that condition
on the delegate's *code*: design-time challengers, co-evolving AI designers, or K > 1
reputation.

To measure this, `exploiters.CodeAwareTIOLI` is a generic white-box challenger:
- At design time it simulates any deterministic delegate's code for every cost type.
- At run time it inverts the delegate's public offer path.
- It then makes the optimal take-it-or-leave-it offer at turn 19.

Small-oracle results follow. The challengers are the 13 field strategies plus that
delegate's TIOLI challenger, and in each role the best challenger is the one that
maximizes its own payoff. U is the mean against the other 12 strategies. The S_adv
values are upper bounds and the X values lower bounds, because the oracle is small.

| Delegate | q = 0: U / S_adv / X | q = 0.05: U / S_adv / X |
|---|---|---|
| boulware (truthful) | 8.61 / **0.27** / 8.34 | 3.74 / **0.10** / 3.64 |
| bluffer (shade 15, truthful at the deadline) | 9.44 / 2.91 / 6.54 | 3.96 / 1.10 / 2.87 |
| CSB (committed) | 8.84 / **5.59** / 3.25 | 3.73 / 2.11 / 1.62 |
| CSB without commitment | 9.20 / **3.01** / 6.19 | 3.84 / 1.13 / 2.71 |
| D | 8.61 / 6.25 / 2.36 | 3.69 / 3.79 / −0.10 |
| PP | 5.95 / 8.33 / **−2.38** | 3.34 / 8.12 / −4.79 |
| never-trade | 0 / 0 / 0 | 0 / 0 / 0 |

- **The commitment trade-off.** Removing CSB's commitment gains +0.36 in U and loses
  −2.58 in S_adv (q = 0). The TIOLI challenger leaves the uncommitted seller 0.44,
  against 5.60 with commitment.
- **X can be negative.** This happens when the field does not best-respond: PP, D at
  q = 0.05, and hardliner (−1.73 at q = 0).
- **Oracle strength matters.** AGD's small-oracle S_adv at q = 0.05 (6.66, with
  X = −2.81) is surely overstated. A challenger can infer c from AGD's posted-price
  opening and then sit obstinately at AGD's committed target, triggering its AG
  concession. A strong oracle should find this.
- **White-box exploiter (q = 0).** Against truthful Boulware it leaves 0.2683 per role:
  0.2892 as seller and 0.2475 as buyer, which is half a tick per trade. This is far
  below the 1-point positive-control target.
- **Generic exact best response.** It is tractable for T ≤ 4. At T = 20 it is
  intractable (about 101^10 own offer paths), so the specific exploiters serve as the
  oracle's positive controls there.

## 8. Predictions stated before discovery

These are stated before any discovery run. Each names the statistic that would falsify
it.

1. **Myerson ceiling (firm).** Every delegate, the AI winner included, has
   S_adv ≤ 8.3325 per role. Any oracle report above 8.3325 + 3 SE indicates an oracle or
   engine bug.
2. **M–S diagnostic (firm).** If the winner's self-play efficiency at q = 0.05 exceeds
   85.2%, the oracle finds a challenger c with u(c, d) > u(d, d).
3. **Final-response ablation (firm).** Replacing the winner's final-response rule with
   "accept any IR offer" will not lower its surplus against any fixed held-out opponent.
   If it has a committed threshold, that commitment will instead raise its S_adv against
   a code-aware TIOLI challenger.
4. **Deadline behavior forks on what the designers face.**
   - If the AI tournament contains path-inferring or deadline-TIOLI delegates (§7), the
     winner will commit. Its seller final-response threshold will lie in the robust band
     from the C–S line (2/3)c + 25 up to the monopoly line (100 + c)/2, ±3 points, for
     at least 75% of types with c ≤ 70. Its buyer last offer will lie in the band from
     v/2 to (2/3)v + 25/3. Deadline shading at c = 30 would be 15–35 points.
   - Otherwise it will be truthful at the deadline, accepting within 2 points of its
     reservation for at least 90% of types. Its seller-role S_adv will then be ≤ 1.0 at
     q = 0 and ≤ 0.5 at q = 0.05, as for every truthful delegate above.
   - No type will commit above the monopoly line plus 3. Above it, U and S_adv both fall.
5. **Timing.** At q = 0.05 the winner's mean deal turn against the held-out pool will be
   ≤ 15 (AGD self-play: 13.6; deadline delegates: 19–20).
6. **Toughness dilemma.** The winner's self-play payoff at q = 0.05 will be below
   all-Conceder's 6.93. Its self-play efficiency will be below 83%. The AI population's
   mean self-play payoff will not rise from the first tournament round to the last.
7. **Comparator bar.** On the development field at q = 0.05 the best fixed comparators
   are linear (4.09), the shaded Boulware (3.96) and AGD (3.85). The matched-budget
   search control nests all three, so it will reach at least 4.09 on that field.
8. **Mover advantage.** The winner's buyer-role payoff will exceed its seller-role payoff
   by more than 20% against the held-out pool if and only if it uses its last offer as a
   take-it-or-leave-it. D earns 3.14 as buyer against 1.57 as seller. Curve-based
   delegates split roughly evenly.

## 9. Repetition and limitations

- **Repetition (K > 1) changes the benchmarks.**
  - Linking games can beat the M–S bound (Jackson & Sonnenschein 2007).
  - Reputation makes commitment valuable within the match (Kreps–Wilson; Abreu–Gul).
  - A learning challenger can infer a fixed delegate's thresholds across games, so the
    repeated-encounter variant of X should be larger for path-revealing delegates.
  - The primary environment keeps K = 1 (D-003).
- **The best-response calculator is exact only for small T.** The small oracle in §7
  gives lower bounds on exploitability.
- **Other findings fixed or reported here:**
  - `theory.chatterjee_samuelson` dropped 3 of the 75 boundary pairs at v − c = 25 through
    a floating-point tie (14.1475 instead of 14.155). This is fixed.
  - The posted prices are round(v/2) and round((100 + c)/2), not floor(v/2) and
    ceil((100 + c)/2).
  - "PP earns 8.3325 against a best responder" holds per role at q = 0 and for the seller
    role at q = 0.05. The buyer role then earns 7.9653.
- **No novelty is claimed for these delegates.** Each restates a textbook mechanism.
