# Theory for E2

Exact theory for the iteration-2 game E2 (`research/iteration2_design.md` §1, §4.2(d), §11 A1–A2).
**E2:** two distinct points of {0.5, …, 99.5} are drawn and the buyer gets the higher one, so a deal is
always possible. There are five rounds (offer turns 0–9; the seller names prices at even turns, the buyer at
odd turns). At turn 10 the seller accepts or rejects the buyer's fifth price. Prices are integers 0–100,
there is no breakdown (q = 0), and walking away stays legal (A1).

**How the numbers were made.** Every number is **exact** unless marked otherwise.
- Benchmarks enumerate the 4,950 equally likely pairs as fractions (`negotiation.theory_e2`).
- Strategy results enumerate the same pairs through the engine (`negotiation.exact`, which now enumerates
  the ordered prior).
- Engine Monte Carlo agrees within 3 SE:
  - n = 200,000 for every benchmark (`tests/test_theory_e2.py`);
  - n = 20,000 for all 96 strategy pairings in §4 (max |z| = 3.04 over 96 comparisons).
- `python -m negotiation.theory_e2` prints every table.

**Units.** Everything is a share of the pie, E[v − c] = 101/3 ≈ 33.67 price points. A *role share* is one
role's surplus over the pie. A *role-averaged share* is the mean of a strategy's two role shares, so an even
split of every deal is 50%.

## 1. Benchmarks

The best take-it-or-leave-it prices under the conditional prior are:
- **seller:** p*(c) = argmax (p − c) P(v ≥ p | c) = round((100 + c)/2);
- **buyer:** b*(v) = round(v/2).

These match iteration 1's prices, because given its own value each side's belief is a truncated uniform
(v uniform above c, c uniform below v).

| Benchmark | Seller share | Buyer share | Efficiency | Deal rate |
|---|---|---|---|---|
| First best (every game trades) | — | — | 100% | 100% |
| Seller posts p*(c); buyer accepts iff profitable | **50.00%** (101/6 pts) | 25.01% (1667/198) | 75.0% | 50.5% |
| Buyer posts b*(v), or makes it as its last offer; seller accepts iff b ≥ c | 25.01% | **50.00%** | 75.0% | 50.5% |
| Seller commits to accept the last offer only if b ≥ c + m*, m* = 20; buyer best-responds | **32.01%** (1778/165) | 25.60% (474/55) | 57.6% | 32.3% |
| Complete information, Ståhl (last proposer takes the pie; integer prices: buyer offers ceil(c)) | 1.49% (½ tick) | 98.51% | 100% | 100% |
| Optimal-mechanism ceiling for one role (§3) | 50.75% | 50.75% | — | — |
| Second best: BIC, interim IR, ex post budget balance (LP, §5) | — | — | 91.6% (89.5% with prices in range; 85.2% ex post IR) | 71.3% |

**Notes on the benchmarks.**
- **The committed margin.** Against a seller who accepts only b ≥ c + m, the buyer's best last offer is
  b_m(v) = argmax (v − b) P(c + m ≤ b | v), roughly (v + m)/2. The seller's share rises from 25.0% at m = 0 to
  **32.0% at m* = 20**, then falls (31.8% at m = 24, 27.0% at m = 40). Integer m is without loss on the
  half-integer grid.
- **The posted price takes exactly half the pie** from a yielding responder, and the responder keeps a
  quarter. A quarter of the pie is lost to no-trade.

## 2. The deadline effect and the last-mover advantage

**The deadline effect.**
- Waiting is free (q = 0) and the deadline is hard, so nothing pins down timing before the last offer.
  Theory therefore predicts agreements piled up at the end.
- In the D profile below, every deal is at turn 10; in CSB self-play the mean deal turn is 9.8.
- Only AGD_E2, which concedes to obstinate opponents before the deadline, deals earlier (mean turn 7.8).

**The last-mover advantage is structural only against an uncommitted seller.**
- **Complete information (Ståhl 1972).** The buyer names the last price, so it takes everything: 98.5% (all
  but half a tick per deal).
- **Private values, uncommitted seller.** The buyer's last offer is a posted price. It takes 50% and leaves
  25% (the D benchmark is a Bayes–Nash equilibrium: a seller who rejects everything before the deadline
  faces no better offer than b*(v)).
- **A seller who can commit cancels the advantage.**
  - Committing to a margin m* = 20 lifts the seller from 25.0% to 32.0%.
  - Committing to a posted price lifts it to 50%, as much as the buyer's last offer gets. The buyer can no
    longer extract anything by waiting, since the seller accepts nothing less.
- AI delegates can commit, so the headline is role-averaged (design §1).

## 3. Commitment: the chicken structure of E2 (A2)

**PP against D never trades.**
- The posted seller asks p*(c) ≥ 50, accepts nothing less, and rejects every final offer below p*(c).
- The last-offer buyer accepts only asks ≤ b*(v) ≤ 50 and bids b*(v) ≤ 50 at the end.
- They trade only at (c, v) = (0.5, 99.5), at a price of 50: a deal rate of 1/4,950.

**The commit/yield 2×2 game.**
- *Commit* (`COMMIT_E2`) posts p*(c) as seller and makes the last-offer bid b*(v) as buyer.
- *Yield* is the truthful Linear tactic: it concedes to its value and accepts any profitable offer at least
  as good as its next one.
- Each entry is the row player's exact role-averaged share:

| Row \ column | Commit | Yield |
|---|---|---|
| **Commit** | 0.03 (no deals) | **53.71** |
| **Yield** | 21.30 | 50.00 |

**Reading the commit/yield game.**
- **Commit against a yielder.** As seller, Commit gets 50.0% (the posted-price benchmark). As buyer it gets
  57.4%, because the yielding seller's own asks fall below b*(v) before the deadline and the D buyer accepts
  them.
- **The order is CY > YY > YC > CC: a game of chicken.**
  - Commit is the best reply to Yield, and Yield is the best reply to Commit.
  - Two committed players lose almost everything.
  - The symmetric mixed equilibrium commits with probability 0.149 and earns 45.7% (exact entries,
    rounded).
- **Implication for discovery.** A population of yielders invites a committer, a population of committers
  invites a yielder, and no single pure strategy is stable. This is why the attacker suite contains
  commit(f) in both roles (A2), and why S2 averages surplus with S_adv.

**The bound on adapted surplus.**
- Fix any delegate code d and let the opponent know it and best-respond. By the revelation principle d is
  then a mechanism that is incentive compatible and IR for the opponent.
- Given its own value, d faces one counterpart with the conditional prior. For one counterpart the optimal
  mechanism is a posted price at a real price (Riley & Zeckhauser 1983), so

  **S_adv(d) ≤ E_c[max_p (p − c) P(v ≥ p | c)] / pie = 50.75% per role, so 50.75% role-averaged.**
- **Who attains it.**
  - With the game's integer prices, a deterministic code earns at most the integer posted price, **50.00% in
    each role**. PP_E2 attains this in both roles. As buyer, D_E2 and COMMIT_E2 attain it too, because the
    best-responding seller can only accept b*(v).
  - The remaining 0.75 points are open only to randomized code.
- **Positive controls.** An oracle that reports S_adv above 50.75% + 2 SE has a bug. One that reports PP_E2
  below 50% − 2 SE is weak.

## 4. The theory strategies (`negotiation.theory_delegates_e2`)

All five are deterministic, valid and IR. Each passes the firewall single-strategy checks on E2:
- opponent-value independence;
- seed independence;
- validity and IR;
- determinism;
- speed.

| Strategy | Rule in E2 | Adaptation from iteration 1 |
|---|---|---|
| **PP_E2** | Posts p*(c) or b*(v) at every turn; accepts only offers at least as good | Prices optimized against the conditional prior (they coincide on this grid) |
| **D_E2** | Buyer: bids 0 until turn 9, then b*(v); accepts asks ≤ b*(v). Seller: holds at p*(c) and accepts a final offer iff b ≥ c + 20 | Iteration 1's seller accepted any IR final offer (m = 0); the margin is the commitment value of §1 |
| **CSB_E2** | Boulware (ψ = 0.2) toward the Chatterjee–Samuelson target (2/3)c + 25 or (2/3)v + 25/3; committed final threshold | None in the rule. The C–S target was derived for independent values, so in E2 it is a shading heuristic with no equilibrium claim |
| **AGD_E2** | Opens at p*(c) or b*(v); CSB hold; concedes to an obstinate opponent at the median Abreu–Gul time, never below its CSB target | With q = 0 the AG rate is 0. The cost of delay is replaced by a deadline hazard −ln(1 − 1/(T − t)) per turn |
| **COMMIT_E2** | PP_E2 as seller, D_E2 as buyer | The committed player of §3 |

**Results.** Each entry is the theory strategy's exact role-averaged share against the opponent, in
percent of the pie. The opponents are the `negotiation.baselines` defaults.

| Strategy | Self-play share (eff., deal rate) | boulware | linear | conceder | hardliner | split | tft | naive | Mean |
|---|---|---|---|---|---|---|---|---|---|
| PP_E2 | 0.03 (0.1%, 0.02%) | 50.0 | 50.0 | 50.0 | 17.1 | 25.0 | 25.0 | 50.0 | 38.2 |
| D_E2 | 18.9 (37.8%, 18.2%) | 57.8 | 61.5 | 60.8 | 24.8 | 58.6 | 25.0 | 61.5 | 50.0 |
| D_E2, seller holds at 100 | 18.9 (37.8%, 18.2%) | 69.1 | 72.8 | 72.1 | 26.3 | 75.1 | 25.0 | 72.8 | 59.0 |
| CSB_E2 | 42.1 (84.2%, 56.6%) | 58.3 | 76.4 | 87.7 | 36.8 | 89.0 | 26.2 | 81.0 | **65.0** |
| AGD_E2 | 42.1 (84.2%, 56.6%) | 46.2 | 59.4 | 67.1 | 35.3 | 56.4 | 16.7 | 67.3 | 49.8 |
| COMMIT_E2 | 0.03 (0.1%, 0.02%) | 50.0 | 53.7 | 53.0 | 17.1 | 31.6 | 25.0 | 53.7 | 40.6 |

**Reading the results.**
- **Role splits in self-play.** CSB_E2 is lopsided: seller 54.1% against buyer 30.1%, because the buyer
  concedes to its target at turn 9 and the seller takes it. D_E2 splits 16.2% (seller) and 21.6% (buyer).
  AGD_E2 trades the same pairs as CSB_E2 but earlier, at a more even split (47.6% and 36.6%).
- **Against the baselines.** The curve-based CSB_E2 is strongest (mean 65.0%). The committed strategies win
  against yielders and fail against each other and against hardliner and tit-for-tat: chicken again.
- **D_E2's seller hold is a trade-off.**
  - *Holding at 100, as in iteration 1, hides c.* It earns more against the baselines (59.0% against 50.0%),
    because conceding buyers walk their bids up toward v before the final response. Against a buyer who best
    responds to the prior, it secures 32.0% in the seller role.
  - *Holding at p*(c), the contract, reveals c to within two grid points.* A code-aware buyer then bids just
    over c + 20, which trades more often. The seller keeps **40.2%** in that role and the buyer gets 50.3%
    (exact computation in the build notes; not in the test suite).
  - So the posted hold is the more robust choice, and the hold at 100 is the better choice against naive
    opponents. Both are available (`d_e2_spec(seller_hold=…)`).

## 5. The second best for the correlated prior (LP)

**The linear program.** `theory_e2.second_best_lp` maximizes expected surplus over direct mechanisms. A
mechanism here is:
- a trade probability Q and a payment P for every reported pair, including the impossible reports j ≥ k
  that only lies produce;
- subject to Bayesian IC against every misreport, interim IR on both sides, and **ex post budget balance**
  (one payment from buyer to seller).

The truncated-uniform beliefs make every interim sum a cumulative sum, so the LP is sparse. It is validated
three ways:
- against a dense formulation on small grids;
- against iteration 1's Myerson–Satterthwaite second best for independent values;
- by tests on 6- and 9-point grids.

Three transfer regimes:
- **free:** unbounded transfers;
- **range:** a trade at a price in 0–100 and no transfer without a trade, i.e. outcomes a bargaining game
  can produce;
- **ex post IR:** additionally no one ever loses, as for strategies that never accept a loss.

| Grid (points) | Free | Range | Ex post IR |
|---|---|---|---|
| 6 | 100% | 98.8% | 95.2% |
| 10 | 97.46% | 95.91% | 91.64% |
| 25 | 94.04% | 92.03% | 87.69% |
| 50 | 92.49% | 90.40% | 86.01% |
| **100 (E2)** | **91.60%** (trade 71.3%) | **89.54%** (68.6%) | **85.21%** (58.0%) |

**Can trade be efficient?** Correlation helps, but on the E2 grid efficient trade is **not** possible with
budget balance.
- On a coarse 6-point grid the first best is attainable, but efficiency falls as the grid gets finer.
- The ex post IR optimum trades exactly when v − c ≥ 25, plus part of the gap-24 pairs. That is the same rule
  and the same 85.21% as iteration 1's independent-values second best.
- Unrestricted transfers trade some pairs at every gap, which lifts efficiency to 91.6%.
- The 100-point LPs take about a minute each with HiGHS's interior-point solver.

The failure of efficient trade matches a first-order argument in the continuous limit:
- Profitable lies (a buyer understating, a seller overstating) can produce "impossible" report pairs (c ≥ v).
- With ex post budget balance, the transfer that punishes the buyer at such a pair rewards the seller, and
  the two local IC conditions cannot both hold.

**Efficient trade is possible only by burning money off path.** With **ex ante** budget balance and a third
party who collects fines, it is possible:
- trade every reported pair at the midpoint (c + v)/2;
- fine both sides for an impossible pair.

Each profitable lie is caught with probability ≥ 1/99, so a large fine deters it
(`ex_ante_efficient_mechanism`, which is exactly IC and IR; tested). This is the moving-support version of
the Crémer–McLean idea. It needs an enforcer, which a bargaining game does not have.

**The diagnostic.** By the revelation principle, no Bayes–Nash equilibrium of E2 exceeds 89.5% efficiency
(the range bound). No equilibrium of strategies that never accept or offer a loss exceeds 85.2%. So a self-play
profile above these bounds has a profitable deviation, as in iteration 1's diagnostic. Examples are the
truthful time-dependent tactics, which are 100% efficient in self-play.

**What is not claimed.** No novelty is claimed. The results restate Ståhl (1972), Riley & Zeckhauser (1983),
Myerson & Satterthwaite (1983), Crémer & McLean (1988) and Abreu & Gul (2000) on this grid. The literature
on efficient bilateral trade with correlated types (e.g. Matsuo 1989; Gresik 1991) was not re-checked here.
