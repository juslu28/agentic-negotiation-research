# The 27 strategies of the ranking set, in plain language

This note describes every member of `freeze/ranking_set.json`. It is written for a reader who does not
program. Each description was checked against the code. Where I could not check something, it says
"not verified".

## How to read this note

**The game (environment E0).** A seller and a buyer haggle over one item. The price is a whole number from
0 to 100, so one price point is also one percent of the range. The seller has a private cost c and the
buyer a private value v, each drawn at random between 0.5 and 99.5. A deal at price p pays the seller
p - c and the buyer v - p. No deal pays both 0. The game lasts 20 turns (T = 20). The seller offers first
(turn 0), then the buyer (turn 1), and so on. The buyer makes the last offer (turn 19). At turn 20 the seller
may only accept or walk away. After every rejection followed by a counter-offer, the talks break off for good with
probability 0.05. Every payoff in this note is in price points. No money is involved
(`research/protocol.md` section 2).

**What a strategy may see** (protocol 3, `src/negotiation/core.py`): the public game parameters (turns,
breakdown chance, price range, how values are drawn), its own private value, and the offers and actions so
far in this game. It never sees the other side's value, the other side's identity, or the other side's code.
Unless a section says otherwise, every member below sees exactly this and nothing more.

**The traces.** Short example games below come from my own runs of the committed code at q = 0 (no
breakdown), so that paths are easy to read. In them the seller's cost is 30.5 (its lowest acceptable price,
the "reservation price", is 31) and the buyer's value is 80.5 (its highest acceptable price is 80). These
are demo runs, not study results.

**Scores.** "S" is the selection score from `selection/selection.json`: mean payoff in price points per game,
averaged over both roles and over the development pool of opponents (weights 2/3 for textbook and
literature opponents, 1/3 for human-calibrated ones). It was computed on the pool that the strategies were built and tuned against.
It is not a held-out result. The human-calibrated opponents are models fitted to CraigslistBargain dialogues.
They are not people.

**Roles.** A* is the AI winner. C* is the strongest non-AI comparator. Comparator classes (b) to (e), the
trivial baselines, the human-like model and the three ablations of A* complete the 27 (`ranking_set.json`,
`roles`).

---

## The two strategies that matter most

### `w4:w4_probe_e` — A* (AI winner)
> It starts by doing almost nothing, watches what the other side does, works out what the other side will accept, and asks for exactly that.

**Role and score.** A*. S = 7.75 (standard error 0.09; seller 7.74, buyer 7.76). The strategy was written by an AI research agent (worker w4, file `freeze/strategies/w4_w4_probe_e.py`, class `ProbeE`).

**As seller.** It opens at 100 and keeps asking 100 while it watches. Two modes follow from the buyer's first bid.
- *Fast mode* (first bid at least 10). It asks the bid plus 40, then plus 12, plus 6, plus 3. It accepts a bid that leaves at least 60 points of surplus, then 25, then 12. No ask goes below its cost plus 10.
- *Hold mode* (first bid below 10). It keeps asking 100. If every bid so far was exactly 0, it tries a single ask of 50 at turn 6.

In both modes it accepts a bid repeated three times (twice if the first bid was 10 or more). It also tests whether the buyer's bids follow a known formula, such as a steady straight line. If one fits exactly, it infers the buyer's top price and asks for it. In the traced game against a linear buyer it asked 76 at turn 4. Against a "Boulware" buyer (one that holds firm and concedes late) it asked 79 at turn 18, and the buyer, whose limit was 80, accepted. At turn 20 it accepts any offer that gives at least zero surplus.

**As buyer.** It bids 0 at turn 1. It accepts an opening ask below 100 that leaves at least 40 points. If the seller opens below 100 or drops its ask by 12 or more on the first move, it moves to fast mode. There it bids 50 below the ask, then 10, 5 and 2 below, never within 10 of its own value, and accepts a surplus of 25, then 12. Otherwise it makes one probe bid of 35% of its value at turn 3 (28 in the trace), then goes fast if the seller drops 12 or more, and holds at 0 if not. At turn 19, its last offer, it bids the seller's inferred limit if a formula fits. If none fits it bids the price that maximises its own surplus times the chance that a random seller accepts (40 in the trace). In the traced game against a Boulware seller it bid 31, which was exactly the seller's limit.

**Adapts?** Strongly. It has separate counters for about a dozen opponent patterns. Examples are fixed demands, offers that meet in the middle, staircase concessions, and posted prices. Each is triggered by an exact test on the offers so far (`research/audits/code_audit.md` section 5.3).

**Key numbers.** Thresholds are in price points (E0 range 100). Fast-mode switch: 10 (seller), 12 (buyer). Probe bid: 0.35 x value. Last-offer fallback: the posted price, about half the value.

**Sees.** Public parameters (it also reads the public cost distribution to compute the posted price), its own value, the offers so far. The audit found no breach and no randomness.

**Weak spot.** Many of its tests copy the formulas of opponents in the development pool, so its edge may not carry over to unfamiliar opponents. When it cannot classify an opponent it waits, so two holders meet late or not at all (in an informal 200-game demo of A* against itself, run while writing this note and not part of the study, 31% of the games in which v exceeded c ended in a deal).

### `c1_s2_g04_5` — C* (best non-AI comparator)
> A fixed concession schedule that gives in quickly at first, holds a small cushion above its limit, and accepts anything near its next move.

**Role and score.** C*. S = 6.64 (standard error 0.08; seller 6.72, buyer 6.57). It is the winner of control seed 1: the best of the strategies found by a CMA-ES search (an automatic parameter search) with no AI agent writing code. It is a point in a 26-parameter family (`src/negotiation/parametric.py`). Its 26 numbers are in `ranking_set.json`.

**As seller.** It opens at 99 (for cost 30.5). It then concedes along a curve toward a target of its reservation price plus 6.4 (31 + 6.4 = 37.4 for cost 30.5). The curve is steep at first: 24% of the distance to the target at turn 1, 34% at turn 2, 52% at turn 5, 73% at turn 10, 97% at turn 18 and all of it at turn 19. Against a buyer that never concedes, a seller with cost 30.5 asks 99, 79 and 54 at turns 0, 2 and 10 (traced), and about 39 at turn 18 (from the formula, not traced).

**As buyer.** It bids about 24% of the way to its target at turn 1 (18 for value 80.5, whose target is 73.6, i.e. its reservation price 80 minus 6.4), and reaches the target at turn 19.

**When it accepts.** It accepts an offer if the offer is within 3.2 points of its own next move, or at least as good as what its curve would give about 3.6 turns later (0.192 of the clock). The seller's last-chance response at turn 20 accepts an offer of at least cost plus 5.8 points.

**Near the deadline.** Nothing special. The curve simply arrives at its target. The buyer's last bid is value minus 6.4.

**Adapts?** Barely. It concedes an extra 0.03 points per point the other side has conceded. A rule that detects a stubborn opponent and then gives in (the "Abreu-Gul" module) is switched on, but I did not check how often it fires. Cross-game learning and claims are inert, because E0 has one game per match and no claims.

**Key numbers.** Concession exponent 2.06. Cushion 6.4. Opening at about 99 percent of the range. Accept margin 3.2.

**Weak spot.** The schedule ignores the opponent. A buyer facing a seller that never moves ends up bidding its limit minus 6.4: in the traced game against a seller that asks 100 until the end, C* bid 88 with value 95.5.

---

## The other AI candidates (best strategy of each worker)

These three were written by AI research agents in the same search as A*. Their internals are taken from the file docstrings and from `research/audits/code_audit.md`. I checked their behavior with traced games, not line by line. All three accept any non-negative-surplus offer at the turn-20 final response and have no randomness (audit).

### `w1:w1_stahl_g4` — Stahl
> It keeps a catalogue of 21 known opponent types, narrows down which one it faces from every offer, and plans when to accept or lock in a price.

**Role and score.** Best of worker w1. S = 7.62 (se 0.09; seller 7.56, buyer 7.67).

**As seller.** It opens at 100 and keeps asking 100 while it identifies the buyer. In the traced games against a linear buyer and a Boulware buyer it never left 100 and accepted the buyer's last bid of 80 at turn 20. Against a fixed-demand buyer (55) it asked 98, 96 and accepted 55 at turn 6.

**As buyer.** It bids 0 for as long as the seller opens at 100. It makes a real counter-offer only if the opening is below 100 (a bid of 3 against a seller demanding 56). At turn 19 it bids a price it expects the seller to accept: 31 (the seller's exact limit) in the traced games against linear and Boulware sellers.

**Adapts?** Yes. For each of 21 opponent models it tracks which opponent values still fit the offers seen. A planner then compares accepting now, locking in a price the opponent accepts next turn, and waiting, all discounted by the breakdown risk. If no model fits and the offers look human, it switches to a one-step lookahead using the pooled development human fit. It then stays in that mode for the rest of the game. It has two more special modes: conceding 40% of the gap each turn against a relative tit-for-tat opponent (trigger: model weight at least 0.6), and, as seller, asking just under a staircase buyer's inferred limit.

**Key numbers.** Human mode when its weight exceeds 0.5. Tit-for-tat mode concedes 0.4 of the gap. Staircase mode asks 99% of the inferred limit.

**Sees.** The standard information, plus constants of the pooled human model fitted to development data (allowed as "knowledge from development data").

**Weak spot.** The audit notes that human mode never switches off within a game, and it often switches on after one or two offers. The random PonPoko opponent is not in its model bank.

### `w2:w2_adaptive_g3` — W2Adaptive
> It holds at its extreme, fits a curve to the other side's offers, and accepts when an offer beats its forecast of what waiting would bring.

**Role and score.** Best of worker w2. S = 7.55 (se 0.09; seller 7.46, buyer 7.64).

**As seller.** It opens at 100. If the first bid is 15 or more, it asks the bid plus 30 (85 after a bid of 55, as traced). It accepts a first bid that leaves at least 67% of its room. It then sorts the buyer into a class. "Split" meets in the middle. "Fast" concedes at least 15% of the gap in one of its first two moves. Otherwise it fits the buyer's bids to a curve over 12 exponents. If the curve is a straight line, it asks the buyer's inferred limit (76 at turn 4 against the traced linear buyer, then held near 75).

**As buyer.** It bids 0 and at turn 19 offers the seller's fitted limit plus 1 point plus 3 times the fit error. It falls back to a price based on the public cost distribution (34 against a Boulware seller whose limit was 31, as traced).

**Accepts when** its surplus beats the breakdown-discounted forecast of the next offers.

**Adapts?** Yes: curve fit, split detection, a tit-for-tat test, a staircase "pump" and a posted-price decoder.

**Weak spot.** Its "fast" class uses fixed walk-away rates (0.03, 0.45, 0.28 by offer count) taken from human data. Against opponents outside its classes it relies on the generic forecast. In my 200-game demo against A*, the median deal came at turn 20.

### `w3:w3_g4a` — W3G4A
> It fits the other side's offers to 23 candidate concession shapes, estimates the hidden limit, then probes or matches it.

**Role and score.** Best of worker w3. S = 7.61 (se 0.09; seller 7.70, buyer 7.52).

**As seller.** It opens at 100. It accepts a first bid that leaves 61% of its room. If the first bid lies between 14.8 and 52.3 (a pattern of the "belief-based" Gjerstad-Dickhaut trader), it asks a price computed from that trader's formula, provided this leaves 10% of its room. Against a linear bidder it makes an early probe ask (76 after a bid of 4, as traced). Rejected probes are withdrawn at the next turn (78 then back to 100 in the traced game against a Boulware buyer).

**As buyer.** It bids 0 and probes at the inferred seller limit. At turn 19 it bids that limit, or just above it (32 against a seller whose limit was 31).

**Accepts when** the offer is a large enough share of its room, a share that falls from 0.70 to 0.11 over the game, or when the other side stalls.

**Adapts?** Yes. The 23 shapes are 12 power curves, 9 staircases and 2 hold-then-concede curves.

**Weak spot.** If the other side fits none of the 23 shapes, it falls back on the time-based threshold. Its probes also cost turns. In my demo against A*, the median deal came at turn 20 as seller.

---

## The other strategies found by search without AI agents (control arm)

These four are the winners of control seeds 2 to 5. They are points in the same 26-parameter family as C* (`src/negotiation/parametric.py`). I decoded their numbers from `ranking_set.json`. They differ from C* in style: all four are Boulware-type (exponent 0.07 to 0.12) and strongly reciprocal.

**What they share.** They open at the extreme (100 for a seller, 0 for a buyer). They hold near it for most of the game, then concede quickly. They give back about 1.8 points for every point the other side concedes. They keep a cushion of 13 to 17 points above their reservation as the target. They accept any offer within 6 to 10 points of their own next move. At the turn-20 final response they accept anything leaving at least about 1.5 to 2.9 points (from the decoded final margin and commitment parameters). They see only the standard information.

**What I traced.** Against a linear opponent, c2 as seller asked 100, 96, 83, 67, 54, 47 and accepted a bid of 46 at turn 12. Against a Boulware buyer that bid 0, it held 96 until turn 8 and then fell to 47 by turn 16, following the other side's tiny moves. This shows the reciprocal term at work.

**Weak spot (all four).** Their concession follows the other side's pace, so a slow-moving opponent gets slow concessions in return. How this affects deals is not measured.

| Member | S (se) | Exponent | Cushion (points) | Reciprocity | Accept margin |
|---|---|---|---|---|---|
| `c2_s2_g04_1` | 6.62 (0.08) | 0.12 | 15.9 | 1.81 | 8.7 |
| `c3_s1_g04_3` | 6.62 (0.08) | 0.07 | 15.8 | 1.84 | 6.3 |
| `c4_s2_g04_3` | 6.63 (0.08) | 0.07 | 17.1 | 1.82 | 9.6 |
| `c5_s3_g04_6` | 6.64 (0.08) | 0.09 | 13.2 | 1.81 | 7.8 |

### `c2_s2_g04_1` — Control 2
> A Boulware-style delegate that follows the other side's pace: slow start, 1.8 points back per point it receives.

Exponent 0.12, cushion 15.9, reciprocity 1.81, accept margin 8.7. See the shared description below.

### `c3_s1_g04_3` — Control 3
> A Boulware-style delegate with the strongest early hold (exponent 0.07) and strong reciprocity.

Exponent 0.07, cushion 15.8, reciprocity 1.84, accept margin 6.3. See the shared description below.

### `c4_s2_g04_3` — Control 4
> A Boulware-style delegate with the largest cushion (17.1 points) and strong reciprocity.

Exponent 0.07, cushion 17.1, reciprocity 1.82, accept margin 9.6. See the shared description below.

### `c5_s3_g04_6` — Control 5
> A Boulware-style delegate with the smallest cushion (13.2 points) of the four and strong reciprocity.

Exponent 0.09, cushion 13.2, reciprocity 1.81, accept margin 7.8. See the shared description below.

---

## Tuned non-AI comparators

### `tuned_static` — Tuned static (class b)
> One fixed concession curve, no reaction to the opponent, tuned by search.

**Role and score.** Comparator class (b). S = 6.10 (se 0.07; seller 6.28, buyer 5.92).

**As seller and as buyer.** It opens at the extreme price (100 or 0). It then concedes along a conceder curve (exponent 3.26): 41% of the way to its target at turn 1, 66% by turn 5, 82% by turn 10, 98% by turn 18, all at turn 19. The target is its reservation shaded by 7.6 points. Traced as seller against a linear buyer: 100, 70, 62, 57, 53, 50, 47, accepted at 47 when the buyer bid 47.

**Accepts when** the standing offer is at least as good as its own next offer. At the turn-20 final response it needs at least 1.6 points of surplus, which in whole prices means 2 points. It does not react to the other side at all, and it never walks.

**Weak spot.** The curve is the same against every opponent, so a patient opponent collects the early concessions.

### `tuned_adaptive` — Tuned adaptive (class c)
> It concedes about half of its remaining room each turn, and a little more if the other side conceded.

**Role and score.** Comparator class (c), `RelativeTFT` (`src/negotiation/comparators/relative_tft.py`). S = 6.44 (se 0.08; seller 6.45, buyer 6.43).

**As seller and as buyer.** It opens at the extreme. Its limit is the reservation shaded by 5.7 points. Each counter-offer concedes the larger of two things. One is 0.04 times the fraction of the gap that the other side just conceded, applied to the current gap. The other is at least 47% of its remaining room to the limit. In the traces the second term dominates: a seller with cost 30.5 went 100, 71, 55, 47, 43, 41 against a linear buyer. The first counter concedes 12.7% of the gap.

**Accepts when** the standing offer is at least as good as its next offer. At turn 20 it accepts anything at least as good as its limit.

**Weak spot.** The reciprocal part is small (0.04), so in practice it behaves like a fast conceder. I confirmed this only in traces.

---

## Theory-based comparators (class d)

These four are built from textbook economic theory (`src/negotiation/theory_delegates.py`). They are the references in the paper for what theory predicts. Each plays both roles, never reads claims, and sees only the standard information plus the public value distribution (used to compute posted prices).

### `theory_D` — Last-offer take-it-or-leave-it
> Make non-serious offers until the last turn, then make one take-it-or-leave-it offer.

**Role and score.** S = 3.93 (seller 2.74, buyer 5.12).

**As seller.** It asks 100 at every turn and accepts only 100 until the final response, where it accepts any offer leaving at least zero surplus. **As buyer.** It bids 0 at every turn except turn 19, where it bids the "posted price" that maximises its surplus times the chance that a random seller accepts. On the E0 grid that is its value divided by 2, rounded (40 for value 80.5, as traced). It accepts an ask only if it is at or below that price. It does not adapt. The theory (Stahl 1972; Riley and Zeckhauser 1983) says the player who moves last holds the power.

**Weak spot.** It earns nothing if the other side also waits. In the traced game of a D seller against a PP buyer it accepted 40 at turn 20; a D buyer against a PP seller (asking 65, value 80.5) ended with no deal, since 40 is below 65.

### `theory_PP` — Optimal posted price
> It names one price, the best take-it-or-leave-it price against the public value distribution, and never moves.

**Role and score.** S = 4.40 (seller 3.81, buyer 5.00).

The seller asks (100 + cost) / 2 at every turn (65 for cost 30.5, traced). The buyer bids value / 2 (40 for value 80.5). Each accepts only an offer at least as good as its own price, also at the final response. It never adapts. Two PP delegates trade only when their prices happen to cross: the traced PP-versus-PP game ended with no deal at turn 20.

**Weak spot.** It refuses all deals that need a concession, even ones that leave both sides better off.

### `theory_CSB` — Chatterjee-Samuelson shaded Boulware
> A Boulware concession toward a limit shaded by the textbook equilibrium rule.

**Role and score.** S = 2.95 (seller 2.88, buyer 3.01).

It opens at the extreme and concedes along a very late Boulware curve (exponent 0.2) toward a shaded target: the seller's target is (2/3) cost + 25, and the buyer's is (2/3) value + 8.3, never worse than its reservation. For cost 30.5 that target is 46. It accepts an offer at least as good as its own next offer. At the final response it accepts only offers at least as good as its target. As traced against a linear buyer, it held 100 until turn 8 and accepted 71 at turn 18. It does not adapt.

**Weak spot.** With the target 15 points inside its reservation (46 against 31), it passes up deals; its score is the lowest of the four.

### `theory_AGD` — Abreu-Gul obstinacy detector
> It starts at the posted price, holds like a Boulware, and gives in to an opponent that looks stubborn.

**Role and score.** S = 5.09 (seller 4.68, buyer 5.50).

It opens at the optimal posted price (65 for seller cost 30.5, traced) instead of 100, holds it, then concedes toward the CSB target along a late curve. If the other side's last three offers moved by at most 1 point while the two sides disagree, it counts the opponent as stubborn. It then accepts the opponent's standing offer once a "concession clock" (based on the breakdown risk) reaches its limit, provided the offer is at least as good as the CSB target. In the trace it accepted the fixed-demand buyer's 55 at turn 18.

**Weak spot.** Against a patient opponent that does not move yet is also far from its target, the clock may never run out: AGD against PP ended with no deal.

---

## Literature comparator (class e)

### `lit_optimal_stopping` — Optimal stopping acceptor
> It treats the other side's future offers as random draws and accepts the first offer that beats the value of waiting.

**Role and score.** Class (e), added by Deviation 7. S = 6.16 (`ranking_set.json`; 0.48 below C*, per protocol Appendix). It follows Baarslag and Hindriks (2013). The code is `src/negotiation/literature/optimal_stopping.py`.

**As seller and as buyer.** The seller opens at 100. After that it offers whichever is better for itself: a straight-line concession over the clock, or the current acceptance threshold. It measures offers on a scale from 0 (its reservation) to 1 (the extreme price). The threshold is computed backward: it is the expected value of the best of the remaining offers, discounted by (1 - 0.05)^2 for each exchange. The expected value uses a bell-shaped distribution fitted to the other side's offers so far. It accepts an offer if it is above the threshold. As buyer at turn 19 it has no more offers to wait for, so it accepts any acceptable ask. In the traces it accepted 65 and 56 at turn 19. It does not otherwise adapt to the opponent. Final response: accepts any acceptable offer.

**Weak spot.** It never makes a last take-it-or-leave-it bid, which gives up the strongest end-game move that A* uses.

---

## Trivial baselines

All seven see only the standard information and never adapt, except where noted. S is not recorded for them in `selection/selection.json`.

### `hardliner` — Hardliner
> Names a fixed price 25 points better than its limit and never moves.

The seller demands its reservation plus 25 (56 for cost 30.5). The buyer bids its reservation minus 25 (55 for value 80.5). It accepts only offers at least as good as that demand, including at the final response. If the other side's limit lies inside the gap, the game ends with no deal.

**Weak spot.** It wastes every deal that needs a concession.

### `split_difference` — Split the difference
> Opens at the extreme, then offers the midpoint between its last offer and the other side's last offer.

The seller opens at 100, the buyer at 0. After that each offer is the midpoint of its own last offer and the standing offer, rounded in its own favour. It never goes beyond its reservation (it has no cushion). It accepts an offer within 1 point of its own next offer. At the final response it accepts any acceptable offer.

**Weak spot.** It moves halfway to the other side every turn, whatever the other side does (not tested against hard opponents).

### `truthful_boulware` — Truthful Boulware
> A late-conceding tactic that is truthful about its limit.

Faratin et al. (1998) time-dependent tactic with exponent 0.2 and no cushion. It opens at the extreme and concedes only 4% of the way by turn 10, 57% by turn 17, 76% by turn 18, and reaches its reservation at turn 19. It accepts an offer that is at least as good as its own next offer. At turn 20 it accepts any acceptable offer.

**Weak spot.** It reaches its true limit at the end, so any deal it gets near the deadline gives it almost no surplus.

### `truthful_linear_tactic` — Truthful linear
> Concedes at a steady pace to its true limit.

Same tactic with exponent 1: 5% of the way at turn 1, 53% at turn 10, 95% at turn 18, all at turn 19. No cushion, accepts any offer at least as good as its next offer. (This is the plain tactic, not the `TruthfulLinear` class, which adds claims that are switched off in E0.)

**Weak spot.** It ends at zero surplus by construction.

### `truthful_conceder` — Truthful conceder
> Gives in quickly to its true limit.

Same tactic with exponent 5: 55% of the way at turn 1, 77% at turn 5, 88% at turn 10, 99% at turn 18. No cushion.

**Weak spot.** It gives away most of its surplus in the first five turns.

### `never_trade` — Never trade
> Walks away at its first move.

It returns "walk" at its first turn in either role (seller at turn 0, buyer at turn 1), so the payoff is 0. It is a control for metrics, not a serious strategy.

### `naive_acceptor` — Naive acceptor
> Concedes in a straight line and accepts any acceptable offer at once.

It opens at the extreme and concedes linearly (exponent 1), but accepts the first offer that gives it any non-negative surplus. A seller with cost 30.5 accepts a bid of 31.

**Weak spot.** The first acceptable offer is usually a poor one. Opponents that exploit it, as A* does with a probe, take almost all the surplus.

---

## Human-like model

### `human-pooled-A` — Pooled human-calibrated model (variant A)
> A random model of haggling fitted to CraigslistBargain dialogues. It is not a person.

**Role and score.** Synthetic stand-in for human behaviour: the parameters were fitted to development dialogues (`data/models/human_dev_profiles.json`, entry `pooled`; code `src/negotiation/opponents/human.py`). It is the only ranking-set member that uses random numbers. No S is recorded for it.

**As seller.** It opens at 100 most of the time (a fitted fraction of the top of the range, below 1 for the lowest quantiles of the fit). **As buyer.** At its first reply it accepts the opening with probability 0.082, walks with probability 0.006, and otherwise counters with 40% to 94% of the opening (or of its value if lower).

**Later turns.** It accepts, walks or counters at random, with probabilities that depend on the gap to the standing offer, on how many offers it has made, and on claims (none in E0). A counter concedes a fraction of the gap drawn from the fitted distribution (0 to about 0.85), shifted by 0.15 times how much the other side just conceded. It accepts if the counter would reach the standing offer. It never offers or accepts below its reservation. At the final response it accepts any acceptable offer. It keeps no memory across games.

**Weak spot.** It is a fit to chat data with assumptions about how chat prices map onto E0 values (`negotiation.data.fit_human`). It may differ from real people in ways I cannot check here. Because it stays near 100 and then jumps, an opponent that waits does well against it, as the traces of A*, Stahl and W3 show.

---

## Ablations of A*

An isolated auditor built these three by removing one part of A* each (`research/audits/ablations/README.md`). Everything not named below is identical to A*. The question each one asks is: how much of A*'s score comes from that part? I did not run any evaluation, so I give no scores here. Only the traces below are mine.

### `w4:w4_probe_e_H1` — A* without reservation shading
> A* with its 10-point safety margin in fast mode removed.

In fast mode, A* keeps its asks at least 10 above its cost and its bids at least 10 below its value. H1 changes that one number from 10 to 0 (`clip_pad`), so fast-mode offers can sit exactly at the reservation. The traces against hardliner, human-like, linear and Boulware opponents were identical to A* in the games I traced, which only shows the difference is rare in those games. All other rules, including the end game, are unchanged.

**Weak spot.** A fast-mode concession can now go all the way to zero surplus.

### `w4:w4_probe_e_H2` — A* with a baseline end game
> A* whose last four turns are replaced by a plain rule.

In the last four turns (turns 17 to 20) the original logic still runs but its actions are replaced. It accepts an offer if it is at least as good as its own next offer, and its last offer (the buyer's at turn 19, the seller's at turn 18) is made at its reservation. In the traces the seller's last ask was 31 (its cost 30.5 rounded up), against 79 for A*, and the buyer's last bid was 80 (its value 80.5 rounded down), against 31 for A*.

**Weak spot.** The last offer leaves it with almost no surplus when the other side accepts.

### `w4:w4_probe_e_H3` — A* with frozen adaptation
> A* with every opponent-reading part switched off.

The auditor measured how often each part fires on the development pool. The mode is frozen at fast mode (it ends there in about 74% of buyer games and 55% of seller games), and all detectors are turned off. What remains is the fast schedule and the unchanged final response. In the traces the seller asked 41 (its cost plus 10) against a Boulware buyer and waited, and the buyer bid 50, then 70 (its value minus 10) and held 70.

**Weak spot.** It makes the same concessions to every opponent and cannot recognise one that would accept more.

---

## How A* differs from C* and from textbook strategies

**Textbook strategies** (Faratin et al. 1998 and the theory delegates) choose each offer from the clock and a few numbers. They accept an offer that is as good as their own next offer. Many reveal their limit only at the end.

**C*** is a textbook strategy with tuned numbers. It uses a conceder curve with exponent 2.06, a 6.4-point cushion, a 3.2-point accept margin, and a look-ahead accept rule. It does not read the opponent in any way I could confirm. It makes the same offers whatever the other side does, apart from the small 0.03 reciprocal term.

**A*** does the opposite in several ways.
1. *It waits.* As seller it keeps 100, and as buyer it keeps 0, for most of the game in the traces. C* starts to concede at turn 1.
2. *It reads the opponent.* It tests the other side's offers against a list of known formulas. If one fits exactly, it infers the hidden limit.
3. *It uses the end of the game.* At turn 19 a buyer's bid can be a take-it-or-leave-it offer. A* bids the inferred limit of the seller (31 in a trace) and the seller must accept or lose the deal.
4. *It plans against breakdown.* It compares accepting now with a later lock-in, discounted by the 5% breakdown chance.
5. *It has specific counters.* Several of its rules match the formulas of named development-pool opponents (audit section 5.3).

**What the numbers say, and do not say.** On the development pool A* scores 7.75 and C* 6.64, a difference of 1.11 points with a paired simulation standard error of 0.022 (`selection/selection.json`). That is a development difference with simulation uncertainty only, not the study's estimate. The held-out evaluation is the study's test. As a demo, I played the two against each other for 200 games per role (seeds 31 and 32, my own run). C* earned more than A* head to head: 6.70 against 3.57 points per game (difference -3.13, SE 0.46) in the first run, and a similar gap in the second (-3.92, SE 0.56). Head to head is not the study's measure. One plausible reading is that A* gains by recognising the pool's specific opponent types, and C* does not look like any of them. I have not tested that reading.

---

## Glossary

- **Price points.** The unit of everything here. Prices are whole numbers from 0 to 100, so one point is one percent of the range.
- **Reservation price.** The worst price a side can accept without losing money: a seller's cost rounded up, a buyer's value rounded down. All strategies here are "individually rational": they never accept or offer a price worse than this.
- **Surplus.** What a side gains from a deal: price minus cost for a seller, value minus price for a buyer.
- **Concession.** A move toward the other side's position.
- **Breakdown.** A random end of talks. After each rejected offer (a counter-offer from turn 1 on) it happens with probability 0.05 in E0.
- **Deadline and final response.** Offers run through turn 19. At turn 20 the seller can only accept or walk.
- **Faratin tactic, exponent (psi).** A concession curve over the clock. Exponent 0.2 is "Boulware": hold firm, concede late. Exponent 1 is linear. Exponent 5 is a "conceder": give in early.
- **Cushion or shading.** The gap a strategy keeps between its stated target and its true reservation.
- **AC_next.** "Accept if the standing offer is at least as good as the offer I would make next."
- **TIOLI (take it or leave it).** A last offer that the other side must accept or reject. The buyer's turn-19 bid is one.
- **Posted price.** The single price that best trades off the margin against the chance of acceptance, given the public value distribution.
- **Tit-for-tat, reciprocity.** Conceding in response to the other side's concessions.
- **Stubborn (obstinate) opponent.** One whose offers stop moving. Abreu and Gul (2000) is the theory behind AGD's response.
- **Fast mode and hold mode (A*).** Fast: make real counter-offers on a short schedule. Hold: keep the extreme price and wait.
- **Probe.** An offer made to test a guess about the other side's limit.
- **Curve fitting or inversion.** Finding the hidden limit that makes a known formula reproduce the other side's offers exactly.
- **Development pool (F).** The opponents the strategies were built and scored against. Strategy-development workers never saw the held-out opponents.
- **Held-out pool (R).** The opponents used in the final test. This note contains no held-out results.
- **S.** Selection score, defined above. It is a development score, not a final result.
- **Human-calibrated opponent.** A model fitted to CraigslistBargain dialogues. It is synthetic.
- **Ablation.** A copy of a strategy with one part removed or frozen.
