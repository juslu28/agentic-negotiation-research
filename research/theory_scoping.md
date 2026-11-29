# Theory scoping: bargaining, cheap talk, commitment, and tournament evaluation

Stage 1(b) of `research/plan.md`: the benchmarks that should anchor the single
research question, and where adaptive code strategies may diverge from them.
Every citation was checked against Crossref, RePEc/IDEAS, arXiv, or the
publisher. Section 4's numbers come from an exact linear program and a Monte
Carlo run that are not yet in the repo; the simulator should reproduce them as
regression tests.

**Notation.** A buyer B has private value v and a seller S has private cost c.
At price p, payoffs are v − p and p − c, and both get 0 if there is no deal.
There are gains from trade when v > c. Here δ is a discount factor, q is the
per-rejection breakdown probability, and T is the number of offers before the
deadline.

---

## 1. Bilateral bargaining

### 1.1 Complete information

- **Nash (1950).** Four axioms pin down a unique solution: Pareto optimality,
  symmetry, scale invariance, and independence of irrelevant alternatives. The
  solution maximizes (u_B − d_B)(u_S − d_S), where d is the disagreement point.
  With risk-neutral parties and known v > c, it gives p* = (v + c)/2. The
  asymmetric version maximizes (u_B − d_B)^β (u_S − d_S)^(1−β), which gives
  p = c + β(v − c).
- **Rubinstein (1982).** Players alternate offers over an infinite horizon with
  discount factors δ_1 and δ_2. The unique subgame-perfect equilibrium (SPE)
  ends in immediate agreement, and the first proposer gets the share
  x* = (1 − δ_2)/(1 − δ_1δ_2). If breakdown happens with probability q after
  each rejection and there is no discounting, then δ = 1 − q and the proposer
  gets 1/(2 − q). Binmore, Rubinstein & Wolinsky (1986) show that as the time
  between offers goes to 0, the SPE converges to the asymmetric Nash solution.
  The weights depend on the patience ratio: share_i = r_j/(r_i + r_j).
- **Ståhl (1972).** This is the finite-horizon version, solved by backward
  induction. With a hard deadline and no discounting, the last proposer makes a
  take-it-or-leave-it offer and captures (almost) all the surplus. With integer
  prices, the responder is left indifferent or gets one tick. With breakdown
  risk q and T offers, the first proposer's share follows x_t = 1 − (1 − q)x_{t+1}
  with x_T = 1. So x_1 = 1/(2 − q) + (−(1 − q))^(T−1)·(1 − 1/(2 − q)), which
  oscillates toward the Rubinstein value. Each implemented protocol therefore
  has a **mover-order advantage** that has nothing to do with negotiating skill.
  Tournaments must balance roles.
- **Outside options.** Under the outside-option principle, an outside option
  changes the outcome only if it is worth more than the bargaining share. In
  that case the party gets exactly the outside option, and otherwise it is
  irrelevant. Binmore, Shaked & Sutton (1989) tested this in the lab. It is the
  cleanest benchmark for claims like "I have another buyer at X": even a *true*
  outside option below the Rubinstein share should not move the price.

### 1.2 Incomplete information

- **Chatterjee & Samuelson (1983): the sealed-bid double auction.** The buyer
  bids b and the seller asks s. Trade happens at (b + s)/2 if b ≥ s. With v and c
  iid U[0,1], the linear equilibrium is
  b(v) = (2/3)v + 1/12 and s(c) = (2/3)c + 1/4.
  So trade happens iff v ≥ c + 1/4. Both sides shade their reports. The trade
  probability is 9/32 (the efficient rate is 1/2). Expected gains are 9/64, or
  27/32 ≈ 84.4% of the first-best 1/6. The game also has many other equilibria,
  including step-function ones and no-trade ones (Leininger, Linhart & Radner
  1989; Satterthwaite & Williams 1989). Radner & Schotter (1989) study it in the
  lab.
- **Myerson & Satterthwaite (1983).** No Bayesian incentive-compatible (IC),
  interim individually rational (IR), budget-balanced mechanism is ex post
  efficient when the supports of v and c overlap. Define the virtual valuations
  φ_B(v) = v − (1 − F_B(v))/f_B(v) and γ_S(c) = c + F_S(c)/f_S(c). A monotone
  trade rule Q is implementable without a subsidy iff
  E[Q(v,c)(φ_B(v) − γ_S(c))] ≥ 0.
  For U[0,1], φ_B = 2v − 1 and γ_S = 2c. The efficient rule gives
  E[(2(v − c) − 1)·1{v > c}] = 1/3 − 1/2 = −1/6 < 0, so it is infeasible. The
  second-best rule trades iff v − c ≥ 1/4, which makes the constraint hold with
  equality. This is exactly the Chatterjee–Samuelson linear outcome.
  **By the revelation principle, the bound applies to *every* bargaining
  protocol**, including alternating offers with talk and deadlines, as long as
  play is a Bayesian equilibrium. The test does not apply to strategy pairs that
  are not in equilibrium. That gap is the basis of candidate question C3.
- **One-sided offers and screening.** Fudenberg & Tirole (1983) solve two-period
  bargaining with private values. Sobel & Takahashi (1983) let an uninformed
  seller make every offer to a buyer with a private value over many periods.
  Prices fall over time and screen buyer types: high-value buyers accept early.
  Two-period illustration: v ~ U[0,1], c = 0, and the seller cannot commit to
  its second price.
  - In period 2, the remaining types are [0, κ], so the seller sets p_2 = κ/2.
  - The marginal type κ is indifferent between buying now and waiting:
    κ − p_1 = δκ/2, so κ = p_1/(1 − δ/2).
  - Maximizing p_1(1 − κ) + δκ²/4 gives κ = (2 − δ)/(4 − 3δ).
  - At δ = 0.9: p_1 ≈ 0.465 and p_2 ≈ 0.423, for profit ≈ 0.233. Committing to
    the static monopoly price 1/2 would give 0.25.

  The seller's inability to commit costs it money.
- **Coase conjecture.** A seller making repeated offers competes against its own
  future prices (Coase 1972). Gul, Sonnenschein & Wilson (1986) proved that in
  stationary equilibria, as the time between offers goes to 0, the opening price
  converges to the lowest buyer valuation. AI delegates reply in milliseconds,
  so a protocol with unlimited rapid counteroffers should strip an uncommitted
  seller of most screening power.
- **Surveys:** Kennan & Wilson (1993); Ausubel, Cramton & Deneckere (2002).

### 1.3 Deadlines and attrition

- **The deadline effect.** In Roth, Murnighan & Schoumaker (1988), a large share
  of lab agreements came in the final seconds before the deadline.
- **Ma & Manove (1993):** continuous time, a deadline, and imperfect control over
  when offers arrive. The unique symmetric Markov-perfect equilibrium has early
  strategic delay, late agreement, some sessions running past the deadline, and
  a near-equal split.
- **Fershtman & Seidmann (1993).** If rejecting an offer commits a player never
  to accept a lower share later, deadline effects and inefficient delay follow.
  The motivation is a *delegate* who cannot justify to its principal accepting
  less than it already rejected, which describes AI delegates with "never go
  below what I turned down" rules.
- **Fanning (2016)** gets deadline effects from reputation: under an uncertain
  deadline, rational players imitate stubborn types. If those types are rare and
  make fixed demands, the split converges to the Nash solution whatever the
  patience of each side.
- **War of attrition** (Maynard Smith 1974; Hendricks, Weiss & Wilson 1988;
  Bulow & Klemperer 1999): each side pays a flow cost until the other gives in,
  so delay signals toughness. With breakdown risk, the flow cost is q times the
  surplus at stake.

---

## 2. Commitment and cheap talk in bargaining

### 2.1 Commitment, final offers, burning bridges

Schelling (1956) recasts bargaining as a contest to *commit*: a player who can
credibly bind itself to a demand forces the other side to accept it. Burning
bridges, publicly staking reputation, and delegating to an agent with tied hands
all work this way. Crawford (1982) shows that when parties try to commit
simultaneously and the cost of backing down is uncertain, two incompatible
commitments can both stick, so disagreement happens in equilibrium. In Muthoo
(1996), partial commitment comes from revocation costs, and outcomes depend on
how costly backing down is.

**"This is my final offer"** is cheap talk in plain alternating offers. It gains
force only if (a) the delegate's code really enforces it (commitment visible only
through behavior), (b) the platform makes revisions costly, or (c) reneging is
seen in later encounters (reputation, §2.4). In a tournament of code strategies,
(a) is automatic: a fixed strategy *is* committed, which is why Abreu & Gul fits
so well.

### 2.2 Cheap-talk baselines

Crawford & Sobel (1982): every cheap-talk game has a babbling equilibrium, and
informative equilibria need some common interest. The key test for bargaining
claims is whether **every sender type** wants the receiver to believe the same
thing. If so, the message is uninformative in equilibrium. Every seller type
wants the buyer to believe it has a high outside option or a near deadline. So
"I have another buyer at X" carries no information unless the claim changes what
happens next in a way that different types value differently.

### 2.3 When talk matters

- **Farrell & Gibbons (1989).** Talk comes before a Chatterjee–Samuelson double
  auction, and taking part in good-faith negotiation is endogenous. Saying you
  are "keen" makes the other side more likely to negotiate, but it weakens your
  terms of trade. The keenest types (high-value buyers, low-cost sellers) want to
  say it most, *and* it costs them most in bargaining position. The authors'
  abstract describes this as using talk "to trade off bargaining position
  against the probability of continued negotiation." The resulting equilibria
  produce bargaining behavior that could not happen without talk.
- **Matthews & Postlewaite (1989).** When unmediated talk comes before a
  two-person double auction, the set of equilibrium outcomes "dramatically
  enlarge[s]". It becomes every allocation rule that is an equilibrium outcome
  of a game in which each trader can veto the proposed trade at the end, and a
  mediator adds nothing. So talk can reach second-best outcomes, but it can also
  support worse ones. Equilibrium selection becomes the empirical question,
  which is exactly what an evolving population settles.
- **Field evidence.** Backus, Blake & Tadelis (2019) find that eBay items listed
  at round prices get offers 8–12% lower but are 15–25% more likely to sell.
  Their reading is a costly-in-equilibrium signal of a weaker bargaining
  position. Backus, Blake, Larsen & Tadelis (2020) document widespread
  split-the-difference play and gradual, reciprocal concessions on eBay Best
  Offer that current models fail to explain.

**When unverifiable claims about outside options or deadlines shift outcomes, and when they are ignored:**

| Condition | Prediction |
|---|---|
| All types prefer the same receiver belief, and the claim has no downstream consequence | Babbling: the claim is ignored |
| The claim is backed by a commitment (e.g., the sender walks away if the buyer goes below X, so a bluff risks losing the deal) | Partial separation is possible. Bluffing is costlier for types with a weak real outside option. This is a Farrell–Gibbons-style trade-off |
| The true outside option is below the bargaining share | Irrelevant even when true (outside-option principle) |
| The claim is verifiable on request, or hard evidence is possible | Unraveling toward disclosure (outside this scope review) |
| Receivers are not equilibrium players (naive or fixed code) | Bluffs pay until receivers adapt. This is the dynamic question for C1 |

### 2.4 Reputation and obstinate types

- **Kreps & Wilson (1982)** and **Fudenberg & Levine (1989)** show that a small
  prior probability of a "commitment type" lets a patient player capture close
  to its Stackelberg payoff.
- **Abreu & Gul (2000)** add obstinate types to alternating offers. Type i
  insists on share α_i, with prior probability z_i, and α_1 + α_2 > 1. As offers
  become frequent, the outcome no longer depends on the protocol. The unique
  equilibrium is a war of attrition. A rational player j concedes at the
  constant hazard rate that keeps i indifferent between conceding and waiting:
  λ_j = r_i(1 − α_j)/(α_i + α_j − 1).
  Player j's reputation then grows as z_j·e^(λ_j t) and reaches 1 at
  T_j = −ln z_j / λ_j. The player who would take longer (larger T_i) is weaker:
  it concedes with positive probability at time 0, and its rational type gets
  exactly 1 − α_j. As z → 0, delay disappears. When the type sets are rich,
  payoffs are inversely proportional to the players' discount rates.
- **Compte & Jehiel (2002).** Stationary outside options, when opting out beats
  giving in to an obstinate demand, *neutralize* obstinacy. In the unique
  perfect Bayesian equilibrium, each party reveals that it is rational as soon
  as possible.
- **Kambe (1999)** makes commitment endogenous.
- **Ellingsen (1997)** studies the evolutionary version, where strategies can
  recognize each other. When the pie is known, evolution favors obstinate
  players who demand at least half, and the equal split is the only outcome.
  When there is noise, sophisticated and greedy obstinate types coexist and
  conflict happens.
- **Young (1993).** Stochastic adaptive play in the Nash demand game selects the
  Nash bargaining solution.

**Why this matters for tournaments.** A pool of frozen code strategies is
literally a population of commitment types with known shares. Abreu & Gul gives a
quantitative benchmark: how fast an adaptive strategy *should* concede to a
suspected obstinate opponent, given z, α, and q. Compte & Jehiel predicts that
adding an outside option (a fallback market price) should erase the advantage of
toughness.

---

## 3. Tournament and evolutionary analysis of strategies

### 3.1 ESS and replicator dynamics

A strategy s is an evolutionarily stable strategy (ESS; Maynard Smith & Price
1973) if, for every mutant s′ ≠ s, either u(s,s) > u(s′,s), or u(s,s) = u(s′,s)
and u(s,s′) > u(s′,s′).

The replicator dynamics (Taylor & Jonker 1978) are
ẋ_i = x_i[(Mx)_i − xᵀMx].

An ESS is asymptotically stable under these dynamics (not conversely), and the
dynamics can cycle forever in rock-paper-scissors games. Because buyer and seller
are asymmetric roles, either symmetrize by having each strategy play both roles
(as in §4) or use two-population dynamics, where mixed equilibria are never
asymptotically stable.

### 3.2 Empirical game-theoretic analysis (EGTA)

In EGTA (Wellman 2006; survey: Wellman, Tuyls & Greenwald 2025), the underlying
game is simulated, the payoff matrix among a finite strategy set S is estimated,
and that *empirical game* is analyzed (Tuyls et al. 2018 give error bounds).

- **Nash averaging (Balduzzi et al. 2018).** For an antisymmetric matrix A
  (zero-sum), compute the maximum-entropy Nash equilibrium p* and rate agent i
  by (Ap*)_i. Copies of an agent add nothing to the rating. Caveat: bargaining
  is general-sum, so Nash averaging applies only to a zero-summed transform such
  as "my payoff minus yours". That transform rewards spite and changes the
  question. Use it only as a secondary view.
- **α-Rank (Omidshafiei et al. 2019)** ranks strategies by evolutionary dynamics
  and works for general-sum games.
- **Double oracle and PSRO.** Double oracle (McMahan, Gordon & Blum 2003) and
  PSRO (Lanctot et al. 2017) alternate between two steps: solve the meta-game,
  then add a best response to the meta-equilibrium. Here the "oracle" is a
  research agent or an automated search trying to beat the current mix.
- **Exploitability** of a population mix σ is
  ε(σ) = max_{s′ ∈ S∪{oracle}} u(s′, σ) − u(σ, σ).
  It is only a *lower bound*, limited by how strong the oracle is. Report the
  oracle's budget along with ε.

### 3.3 What "unbeatable" can honestly mean

Each level below is a stronger claim:

1. **Tops a round robin.** This depends entirely on the field, as Axelrod-style
   results show.
2. **In the support of the empirical meta-game equilibrium,** robust to adding
   copies of existing strategies.
3. **ε-best response to itself against a stated oracle.** The best challenger
   found with budget B gains ≤ ε (with a confidence interval) against a
   population of the leader.
4. **Empirically ESS.** No tested mutant invades, ideally with a reported
   invasion barrier.
5. **Robust out of sample:** against held-out opponents (human-calibrated or
   unseen), under perturbed environments (distributions, T, q), and across both
   roles.

**Pitfalls.**

- **Intransitivity.** Real games look like "spinning tops", with cycles at every
  skill level (Czarnecki et al. 2020), so a single winner can be an artifact of
  which strategies were sampled.
- **Relative scoring.** "Never earn less than the opponent" is trivially won by
  toughness and costs deals; score the user's payoff.
- **ANAC.** In 2011 the most adaptive agents were robust but did not always win,
  and empirical-game basins told a different story from average utility
  (Baarslag et al. 2013).
- **Noise.** Use common random numbers and confidence intervals before claiming
  a cycle or dominance.

---

## 4. Worked example: a used-item price negotiation

**Environment E0.**

- **Types.** v and c are drawn iid and uniform on {0.5, 1.5, …, 99.5}. Half-integer
  types against integer prices rule out ties, and the benchmarks stay within
  about 1% of the continuous U[0,100] case.
- **Prices.** Integers from 0 to 100.
- **Protocol.** The seller opens. Offers alternate, T = 20 in total, so the buyer
  makes offer 20 and the seller can only accept or reject it.
- **Breakdown.** After each rejected offer, talks end with probability q
  (q ∈ {0, 0.05}).
- **Payoffs.** v − p and p − c, in points. No deal pays 0.

**Benchmarks.** The "discrete E0" second-best is the exact optimum of a
10,000-variable linear program. It maximizes E[Q(v−c)] subject to the discrete
virtual-value budget constraint and monotonicity of interim trade probabilities.

| Benchmark | Continuous U[0,100] | Discrete E0 |
|---|---|---|
| Efficient trade rate P(v > c) | 50% | 49.5% |
| First-best expected surplus | 100/6 = 16.67 | 16.665 |
| Myerson–Satterthwaite second-best surplus | 900/64 = 14.06 (84.4%) | 14.20 (85.2%) |
| Second-best trade rate (trade iff v − c ≥ 25; at the gap of 24, some pairs trade fully and one with probability between 0 and 1) | 9/32 = 28.1% | 28.7% |
| Chatterjee–Samuelson linear equilibrium: b = (2/3)v + 25/3, s = (2/3)c + 25 | trade iff v − c ≥ 25. Surplus 14.06, split equally, mean price 50 | 28.5% trades, surplus 14.15 |
| Complete-information Ståhl SPE, q = 0 | Buyer (last proposer) takes ≈ all surplus. Immediate agreement at p ≈ c | same |
| Complete-information Ståhl SPE, q = 0.05, T = 20 | Seller (opener) share x_1 = 0.513 − 0.95^19·0.487 ≈ 0.33. Immediate agreement | same |

**Boulware versus Conceder.** These are the time-dependent tactics of Faratin,
Sierra & Jennings (1998). The offer at time t moves from the opening aspiration
a_0 (100 for the seller, 0 for the buyer) toward the agent's own reservation
price r:
p(t) = a_0 + (r − a_0)·(t/(T−1))^(1/ψ).
Boulware has ψ = 0.2 (it holds firm, then caves near the deadline), Linear has
ψ = 1, and Conceder has ψ = 5. An agent accepts if the standing offer is at least
as good as its own next counter. Results are Monte Carlo with N = 20,000 draws
per pairing and common random numbers. Standard errors are about 0.1 points.

| Seller vs. buyer, q = 0 | Deals | Surplus/first-best | Seller gain | Buyer gain | Mean price | Deals in final 2 offers |
|---|---|---|---|---|---|---|
| Boulware vs. Boulware | 50.2% | 100% | 8.66 | 8.41 | 50.2 | 100% |
| Boulware vs. Conceder | 50.2% | 100% | 15.53 | 1.53 | 63.9 | 63% |
| Conceder vs. Boulware | 50.2% | 100% | 1.62 | 15.44 | 36.2 | 49% |
| Conceder vs. Conceder | 50.2% | 100% | 8.48 | 8.58 | 49.8 | 7% |

With q = 0.05, the results change:

- Boulware vs. Boulware: 20.0% deals, 41% of first-best surplus, 3.5 points each.
- Conceder vs. Conceder: 36.2% deals, 83% of first-best, 7.1 points each.
- Boulware vs. Conceder: Boulware takes about 90% of the realized gains.

**Meta-game.** Each strategy plays both roles, and payoffs are averaged over
roles:

| q | Boulware vs. B / L / C | Linear vs. B / L / C | Conceder vs. B / L / C |
|---|---|---|---|
| 0 | 8.53 / 13.02 / 15.49 | 4.04 / 8.53 / 13.01 | 1.58 / 4.05 / 8.53 |
| 0.05 | 3.46 / 5.68 / 7.10 | 1.77 / 4.38 / 7.99 | 0.73 / 2.52 / 7.11 |

**Lessons.**

1. **Boulware dominates the pairwise matchup.** It is the unique ESS of this
   three-strategy game, and replicator dynamics from a uniform start converge to
   all-Boulware. With q = 0.05, Linear invades Conceder and Boulware invades
   Linear. The game has a **social dilemma** structure: the ESS earns 3.46
   points, while all-Conceder would earn 7.11.
2. **With q = 0, every pairing is 100% efficient,** which is *above* the
   Myerson–Satterthwaite bound of 85.2%. This is possible only because these
   tactics concede to their *true* reservation price at the deadline, which is
   not equilibrium behavior. A Boulware that understates its reservation by 25
   points raises its own payoff from 8.53 to 11.42 against a truthful Boulware.
   The deal rate falls from 50.2% to 39.4% and efficiency to 92%. Smaller shading
   amounts show the same pattern. As shading spreads, efficiency must fall toward
   the bound or below it.
3. **The deadline effect appears mechanically:** Boulware pairs close every deal
   in the final two offers.

---

## 5. Candidate research questions

**C1. Does bluffing about outside options survive in an evolving population?**

- *Setting.* Add the message "I have another offer at X" (and optionally "my
  deadline is t"). The sender has a privately known true outside option.
- *Theory.* Babbling when the claim has no consequence. Partial separation only
  when the claim is tied to a walk-away commitment (Farrell–Gibbons logic). True
  options below the Rubinstein share are irrelevant (outside-option principle).
- *What a tournament adds.* The *dynamics* of credibility, which theory leaves
  open: do bluff-and-call cycles appear, does the population converge to
  babbling, or does an informative convention emerge once claims carry
  walk-away risk? It also gives the value of skepticism to a delegate's user.
- *Main risk.* The environment's design fixes the answer (no consequence means
  babbling). A strong design compares the two message rules, cheap and
  commitment-backed, as the treatment.

**C2. Does a "tough" commitment type dominate a population of adaptive strategies?**

- *Theory.* Abreu–Gul: obstinacy pays when z is small and rivals are rational.
  The weaker side's rational type gets 1 − α_j. Ellingsen: obstinate demands of
  at least half win when the pie is known, and coexistence with conflict appears
  under noise. Compte–Jehiel: outside options neutralize obstinacy. Fanning:
  under uncertain deadlines, the split goes to the Nash solution.
- *What a tournament adds.* Adaptive agents that can *detect* obstinacy, and
  checking evolved concession hazards against λ_j. It also tests whether the E0
  result (Boulware is the ESS, and the population becomes a social dilemma)
  survives when the strategy space is rich.
- *Main risk.* The result may depend on which strategy families the research
  agents happen to propose. Mitigate with a parameterized-search control and
  oracle-based exploitability checks.

**C3. Efficiency versus the Myerson–Satterthwaite bound: do evolved populations trade above or below 85%, and does exceeding it signal exploitability?**

- *Theory.* No equilibrium of any protocol exceeds 85.2% of first-best in E0.
  Exceeding it requires play that is not an equilibrium.
- *What a tournament adds.* The welfare path over generations: whether evolving
  delegates drift into the "race to the bottom" (more shading, fewer deals). It
  also tests whether efficiency above the bound reliably predicts that a
  challenger can win, which would give users and platforms a cheap diagnostic.
- *Main risk.* It is a measurement question. Its credibility depends on how
  strong the exploitability oracle is.

**C4. Is the deadline effect a property of AI delegates?**

- *Theory.* Ståhl, Ma–Manove, Fershtman–Seidmann, and Fanning predict late
  deals; a pure breakdown hazard predicts immediate Rubinstein agreement.
- *What a tournament adds.* Emergent timing across hard-deadline, random-deadline
  and hazard-only protocols.
- *Main risk.* Protocol-driven and already common in ANAC. Low novelty.

**C5. What is a first-offer anchor worth?**

- *Theory.* In equilibrium, an opening offer that does not bind is informative
  only through its effects on delay and breakdown (screening and signaling).
  Anchoring is a behavioral effect (Galinsky & Mussweiler 2001). Round-number
  openings act as a costly signal in the field (Backus et al. 2019).
- *What a tournament adds.* The value of extreme versus moderate openings
  against adaptive code compared with human-calibrated opponents.
- *Main risk.* Against code opponents, anchoring exists only if the opponent
  models build it in, which makes the result circular. It needs human-data
  calibration.

**C6. Does making "final offer" costly create commitment value, and does it cause more breakdowns?**

- *Setting.* Saying "final offer" and then revising costs κ points, or is logged
  for later opponents to see.
- *Theory.* Schelling: commitment power; Crawford (1982): incompatible
  commitments lead to disagreement; Muthoo (1996): outcomes vary with
  revocation cost.
- *What a tournament adds.* Comparing the population across different values of
  κ: whether an arms race of commitments ends in more impasses.
- *Main risk.* Results may be very sensitive to κ. The design needs a full sweep
  over κ, decided in advance.

**C7. Where do surplus shares converge?**

- *Theory.* Equal (Nash) split (Young 1993; Fanning 2016) versus the protocol's
  mover advantage (x_1 ≈ 0.33 in E0 with q = 0.05).
- *What a tournament adds.* Which benchmark evolving delegates select.
- *Main risk.* Descriptive; weak on user welfare unless paired with C2 or C3.

---

## References

- Abreu, D., & Gul, F. (2000). Bargaining and reputation. *Econometrica* 68(1), 85–117. https://doi.org/10.1111/1468-0262.00094
- Ausubel, L., Cramton, P., & Deneckere, R. (2002). Bargaining with incomplete information. *Handbook of Game Theory* 3, ch. 50, 1897–1945. https://doi.org/10.1016/S1574-0005(02)03013-8
- Baarslag, T., et al. (2013). Evaluating practical negotiating agents: Results and analysis of the 2011 international competition. *Artificial Intelligence* 198, 73–103. https://doi.org/10.1016/j.artint.2012.09.004
- Backus, M., Blake, T., Larsen, B., & Tadelis, S. (2020). Sequential bargaining in the field. *QJE* 135(3), 1319–1361. https://doi.org/10.1093/qje/qjaa003
- Backus, M., Blake, T., & Tadelis, S. (2019). On the empirical content of cheap-talk signaling: An application to bargaining. *JPE* 127(4), 1599–1628. https://doi.org/10.1086/701699
- Balduzzi, D., Tuyls, K., Pérolat, J., & Graepel, T. (2018). Re-evaluating evaluation. *NeurIPS 31*. https://arxiv.org/abs/1806.02643
- Binmore, K., Rubinstein, A., & Wolinsky, A. (1986). The Nash bargaining solution in economic modelling. *RAND J. Econ.* 17(2), 176–188. https://doi.org/10.2307/2555382
- Binmore, K., Shaked, A., & Sutton, J. (1989). An outside option experiment. *QJE* 104(4), 753–770. https://doi.org/10.2307/2937866
- Bulow, J., & Klemperer, P. (1999). The generalized war of attrition. *AER* 89(1), 175–189. https://doi.org/10.1257/aer.89.1.175
- Chatterjee, K., & Samuelson, W. (1983). Bargaining under incomplete information. *Operations Research* 31(5), 835–851. https://doi.org/10.1287/opre.31.5.835
- Coase, R. (1972). Durability and monopoly. *J. Law & Econ.* 15(1), 143–149. https://doi.org/10.1086/466731
- Compte, O., & Jehiel, P. (2002). On the role of outside options in bargaining with obstinate parties. *Econometrica* 70(4), 1477–1517. https://doi.org/10.1111/1468-0262.00339
- Crawford, V. (1982). A theory of disagreement in bargaining. *Econometrica* 50(3), 607–637. https://doi.org/10.2307/1912604
- Crawford, V., & Sobel, J. (1982). Strategic information transmission. *Econometrica* 50(6), 1431–1451. https://doi.org/10.2307/1913390
- Czarnecki, W., et al. (2020). Real world games look like spinning tops. *NeurIPS 33*. https://arxiv.org/abs/2004.09468
- Ellingsen, T. (1997). The evolution of bargaining behavior. *QJE* 112(2), 581–602. https://doi.org/10.1162/003355397555299
- Fanning, J. (2016). Reputational bargaining and deadlines. *Econometrica* 84(3), 1131–1179. https://doi.org/10.3982/ECTA12628
- Faratin, P., Sierra, C., & Jennings, N. (1998). Negotiation decision functions for autonomous agents. *Robotics and Autonomous Systems* 24(3–4), 159–182. https://doi.org/10.1016/S0921-8890(98)00029-3
- Farrell, J., & Gibbons, R. (1989). Cheap talk can matter in bargaining. *JET* 48(1), 221–237. https://doi.org/10.1016/0022-0531(89)90125-7
- Fershtman, C., & Seidmann, D. (1993). Deadline effects and inefficient delay in bargaining with endogenous commitment. *JET* 60(2), 306–321. https://doi.org/10.1006/jeth.1993.1045
- Fudenberg, D., & Levine, D. (1989). Reputation and equilibrium selection in games with a patient player. *Econometrica* 57(4), 759–778. https://doi.org/10.2307/1913771
- Fudenberg, D., & Tirole, J. (1983). Sequential bargaining with incomplete information. *RES* 50(2), 221–247. https://doi.org/10.2307/2297414
- Galinsky, A., & Mussweiler, T. (2001). First offers as anchors. *JPSP* 81(4), 657–669. https://doi.org/10.1037/0022-3514.81.4.657
- Gul, F., Sonnenschein, H., & Wilson, R. (1986). Foundations of dynamic monopoly and the Coase conjecture. *JET* 39(1), 155–190. https://doi.org/10.1016/0022-0531(86)90024-4
- Hendricks, K., Weiss, A., & Wilson, C. (1988). The war of attrition in continuous time with complete information. *IER* 29(4), 663–680. https://doi.org/10.2307/2526827
- Kambe, S. (1999). Bargaining with imperfect commitment. *GEB* 28(2), 217–237. https://doi.org/10.1006/game.1998.0700
- Kennan, J., & Wilson, R. (1993). Bargaining with private information. *JEL* 31(1), 45–104. https://ideas.repec.org/a/aea/jeclit/v31y1993i1p45-104.html
- Kreps, D., & Wilson, R. (1982). Reputation and imperfect information. *JET* 27(2), 253–279. https://doi.org/10.1016/0022-0531(82)90030-8
- Lanctot, M., et al. (2017). A unified game-theoretic approach to multiagent reinforcement learning. *NeurIPS 30*. https://arxiv.org/abs/1711.00832
- Leininger, W., Linhart, P., & Radner, R. (1989). Equilibria of the sealed-bid mechanism for bargaining with incomplete information. *JET* 48(1), 63–106. https://doi.org/10.1016/0022-0531(89)90120-8
- Ma, C.-T. A., & Manove, M. (1993). Bargaining with deadlines and imperfect player control. *Econometrica* 61(6), 1313–1339. https://doi.org/10.2307/2951644
- Matthews, S., & Postlewaite, A. (1989). Pre-play communication in two-person sealed-bid double auctions. *JET* 48(1), 238–263. https://doi.org/10.1016/0022-0531(89)90126-9
- Maynard Smith, J. (1974). The theory of games and the evolution of animal conflicts. *J. Theor. Biol.* 47(1), 209–221. https://doi.org/10.1016/0022-5193(74)90110-6
- Maynard Smith, J., & Price, G. (1973). The logic of animal conflict. *Nature* 246, 15–18. https://doi.org/10.1038/246015a0
- McMahan, H. B., Gordon, G., & Blum, A. (2003). Planning in the presence of cost functions controlled by an adversary. *ICML*, 536–543. https://ttic.edu/blum/Papers/mgb.pdf
- Muthoo, A. (1996). A bargaining model based on the commitment tactic. *JET* 69(1), 134–152. https://doi.org/10.1006/jeth.1996.0041
- Myerson, R., & Satterthwaite, M. (1983). Efficient mechanisms for bilateral trading. *JET* 29(2), 265–281. https://doi.org/10.1016/0022-0531(83)90048-0
- Nash, J. (1950). The bargaining problem. *Econometrica* 18(2), 155–162. https://doi.org/10.2307/1907266
- Omidshafiei, S., et al. (2019). α-Rank: Multi-agent evaluation by evolution. *Scientific Reports* 9. https://doi.org/10.1038/s41598-019-45619-9
- Radner, R., & Schotter, A. (1989). The sealed-bid mechanism: An experimental study. *JET* 48(1), 179–220. https://doi.org/10.1016/0022-0531(89)90124-5
- Roth, A., Murnighan, J. K., & Schoumaker, F. (1988). The deadline effect in bargaining: Some experimental evidence. *AER* 78(4), 806–823. https://ideas.repec.org/a/aea/aecrev/v78y1988i4p806-23.html
- Rubinstein, A. (1982). Perfect equilibrium in a bargaining model. *Econometrica* 50(1), 97–109. https://doi.org/10.2307/1912531
- Satterthwaite, M., & Williams, S. (1989). Bilateral trade with the sealed bid k-double auction: Existence and efficiency. *JET* 48(1), 107–133. https://doi.org/10.1016/0022-0531(89)90121-X
- Schelling, T. (1956). An essay on bargaining. *AER* 46(3), 281–306. https://www.jstor.org/stable/1805498
- Sobel, J., & Takahashi, I. (1983). A multistage model of bargaining. *RES* 50(3), 411–426. https://doi.org/10.2307/2297673
- Ståhl, I. (1972). *Bargaining Theory*. Stockholm: Economic Research Institute, Stockholm School of Economics. (Book. No DOI.)
- Taylor, P., & Jonker, L. (1978). Evolutionary stable strategies and game dynamics. *Math. Biosci.* 40(1–2), 145–156. https://doi.org/10.1016/0025-5564(78)90077-9
- Tuyls, K., et al. (2018). A generalised method for empirical game theoretic analysis. *AAMAS*. https://arxiv.org/abs/1803.06376
- Wellman, M. (2006). Methods for empirical game-theoretic analysis. *AAAI-06*, 1552–1556. https://mlanthology.org/aaai/2006/wellman2006aaai-methods/
- Wellman, M., Tuyls, K., & Greenwald, A. (2025). Empirical game theoretic analysis: A survey. *JAIR* 82, 1017–1076. https://doi.org/10.1613/jair.1.16146
- Young, H. P. (1993). An evolutionary model of bargaining. *JET* 59(1), 145–168. https://doi.org/10.1006/jeth.1993.1009
