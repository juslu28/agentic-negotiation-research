# Protocol (pre-specified)

**Status: DRAFT v0.1 (2026-11-29), under independent critique. It is not fixed yet.**
Once two critique rounds are done, this file is fixed at a commit hash recorded
in section 13. Every change after that is a labeled deviation (section 13).

This protocol implements the question in `research/decisions.md` D-002 and the
environment in D-003. Terms are defined once, in section 1, and used
consistently.

---

## 1. Question, estimands and glossary

**Question (D-002).** When AI research agents co-evolve haggling delegates in a
tournament, does the delegate they select earn its user more surplus against
opponents that no designer has seen than the best delegate available without
AI designers at the same evaluation budget? And how much of that surplus
survives when challengers are built to exploit it?

**Notation.** All payoffs are in price points: the buyer earns v - p and the
seller p - c on a deal at price p, and both earn 0 without a deal.
- U(a; b) is delegate a's expected surplus per game against opponent b,
  averaged over the two roles (a sells to b; a buys from b) with equal weight,
  in the primary environment (section 2).
- For a pool P split into strata P_1..P_m:
  U(a; P) = (1/m) sum_s (1/|P_s|) sum_{b in P_s} U(a; b).
  Strata get equal weight, and opponents get equal weight within a stratum.

**Primary estimand.**
Delta = U(A*; R) - U(C*; R), where:
- A* is the AI winner (section 7.1);
- C* is the strongest non-AI comparator (section 7.2);
- R is the held-out pool (section 4.2).

Delta is computed as a paired difference per opponent, with common random
numbers.

**Key secondary estimand: consumer-centric exploitability.**
X(d) = U(d; R) - S_adv(d), with S_adv(d) = U(d; c*(d)).
- c*(d) is the challenger with the highest own surplus U(c; d) that the
  fixed-budget oracle O_B finds against d (section 9).
- Ties go to the challenger with the lower U(d; c).

X is *oracle-dependent*: in a general-sum game a stronger oracle can move
S_adv either way. It is therefore always reported with its companion metrics
(section 9.4) and never used alone to rank delegates. A never-trade delegate
has X = 0.

**Glossary.**
- *On top:* rank 1 on the selection score S (section 7) within a stated set.
- *Beaten (discovery):* a newly submitted strategy (worker or challenger) has
  S above the current leader's S by more than delta_beat (section 6.6).
- *Exploited:* a challenger lowers d's surplus, measured by S_adv(d) and X(d).
- *Robust:* reported as X(d) together with its companion metrics.

No other robustness criterion may serve as a headline.

---

## 2. Environment

**Primary environment E0** (`EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)`):
- Buyer value v and seller cost c are drawn iid uniform on
  {0.5, 1.5, ..., 99.5}. Prices are integers 0..100.
- Alternating offers, with the seller opening at turn 0. The buyer makes the
  20th (last) offer, and the seller's final response (accept or walk) is at
  turn 20.
- After each rejection (a counter-offer at turn >= 1), talks break down with
  probability 0.05.
- One game per match (K = 1).
- Cheap-talk claims are disabled.
- Every delegate plays both roles equally often, and per-role results are
  reported.

**What a delegate observes.** It sees the public parameters, its own role and
private value, and every offer and action so far in the current game (core.py
contract). It never sees the opponent's value or identity.

**Validation environment.** E0 with q = 0. Theory gives known answers there,
used for the engine and oracle checks.

**Sensitivity environments.** These are used in the final evaluation only.
The list is fixed now, and nothing will be added later:
- S1: q = 0;
- S2: q = 0.10;
- S3: T = 10 (a shorter deadline, with q = 0.05).

Delegates must run in every configuration the eligibility battery covers. They
learn the configuration only through `EnvConfig`.

**Units.** Price points. No money values are attached.

---

## 3. Strategies and eligibility (information firewall)

A strategy is one self-contained Python file defining a `Strategy` subclass
(`negotiation.core`). It may import only `numpy`, `math`, `negotiation.core`,
`negotiation.strategy_utils`, and the standard-library modules the firewall
allows.

A strategy is eligible only if `negotiation.firewall.check_strategy` passes
all six checks:
1. a static source scan;
2. opponent-value independence (replay test);
3. validity and individual rationality: zero invalid actions, and never
   accepting or offering a price that gives its own user a negative payoff;
4. determinism given its random stream;
5. a clean-subprocess isolation check;
6. speed: at most 1.0 s per pairing at n = 10,000 on the reference machine.

These checks run at every submission and again at the freeze. Strategies may
use only:
- the public parameters;
- their own value;
- the moves so far;
- knowledge gained from development data.

---

## 4. Opponent pools

### 4.1 Development pool F (visible to every discovery author)

F has two strata:
- **L_F (classic, literature and theory), about 25 agents:**
  - the 13 baselines in `baseline_specs()`, deduplicated where they behave
    identically with claims off, leaving 9 distinct: `linear` stands for
    {linear, truthful_linear, credulous}, and `bluffer_limit` (a Boulware
    shaded by 15) stands for {bluffer_limit, bluffer_final, bluffer_outside};
  - the four theory delegates (`theory_delegates.py`): last-offer
    take-it-or-leave-it D, optimal posted price PP, Chatterjee–Samuelson-shaded
    Boulware CSB, and the Abreu–Gul obstinacy detector AGD;
  - the development half of the literature library (section 4.3).
- **H_F (human-calibrated), 24 agents:** the 12 DEV profiles under mapping
  variant A and the same 12 under variant B (`opponents/human.py`). They are
  fitted on DEV CraigslistBargain posts only. They are synthetic stand-ins for
  humans and are labeled as such.

### 4.2 Held-out pool R (loads only after `freeze/manifest.json` exists)

R is defined by fixed generating procedures. Its three strata get equal
weight:
- **H_R (human-calibrated), 24 agents:** the 12 category × target-band cells
  fitted on HELDOUT posts only, under mapping variants A and B (the same code
  as H_F, run once after the freeze). The data split was drawn before any
  fitting (`data/splits/craigslist_posts.json`). Clusters for the bootstrap
  are the two mapping variants and the 12 cells.
- **A_R (unseen AI-written), 40 agents:**
  - **Authors.** Five isolated authors write 8 strategies each after the
    freeze. Each has a pre-assigned philosophy (Appendix A.2).
  - **What they see.** Only `core.py`, the rules in sections 2–3, and the
    source of the classic baselines. Never the candidates, discovery results,
    worker records, the control, or each other's code.
  - **Instructions.** Each is told to write strategies that do well for their
    users against unknown opponents in both roles.
  - **Clusters** for the bootstrap are the authors.
  - **Model family.** These authors come from the same model family as the
    discovery workers. Delta is reported per stratum, and a positive result
    carried only by A_R is flagged as possible home advantage.
- **L_R (held-out literature), 2 instances × about 10–12 families:** the
  held-out half of the literature library (section 4.3).
  - An isolated agent re-implements them after the freeze from the published
    descriptions. They are not ported, because the NegMAS and ANAC ports are
    AGPL-3.0.
  - Instances are nested in families for the bootstrap.

Challengers never enter R.

### 4.3 Literature library and its split

**The library.** Before discovery, a library of up to 24 published negotiation
tactic families is written down with sources, each adapted to single-issue
price haggling (`research/literature_library.md`). Examples are AgentK,
HardHeaded, Gahboninho, CUHKAgent, IAMhaggler, Atlas3, the Zeuthen strategy,
Faratin resource-dependent tactics, a Bayesian reservation learner, and
aspiration adaptation.

**Excluded.** Families already in the dev pool are excluded: the Faratin
time-dependent tactics, hardliner, split-the-difference, tit-for-tat, naive
acceptor, and the theory delegates.

**The split.** The list is split into development and held-out halves by a
salted SHA-256 of each family's name, with the salt "anr-litlib-split-v1". The
split is committed before any family is implemented. The development half is
implemented now as dev opponents. The held-out half is implemented only after
the freeze. If fewer than 20 distinct families are feasible, this is stated
before discovery, and instances are nested in families.

**Leakage note.** The held-out family names are visible in the library file.
Discovery authors are told not to target them. This leakage is reported as a
limitation.

---

## 5. Arms and budgets

### 5.1 AI arm (the method under study)

**Workers.** Four AI research workers (w1–w4), each a background agent in its
own git worktree (`.claude/worktrees/wN`, branch `claude/discovery-wN`). Each
has a pre-assigned initial philosophy (Appendix A.1):
- w1: game-theoretic and commitment;
- w2: adaptive opponent modeling;
- w3: learning and evolutionary design (search as a tool);
- w4: deception through offers, probing and end-game exploitation.

**Challengers.** In each generation, one fresh AI challenger agent (section
6.5) tries to beat the current leader.

### 5.2 Control arm: matched-budget automated co-evolution

Four search lineages (s1–s4) mirror the four workers:
- each starts from a different random seed;
- each optimizes over the pre-specified parametric family
  (`parametric.py`, 26 parameters on the unit cube). The family nests the
  time-dependent tactics and the four theory delegates move for move
  (`THEORY_PARAMS`, tested).

Each generation:
1. **Search.** Each lineage runs CMA-ES plus random search for one generation's
   share of its budget (section 5.3). The objective is its arena score (section
   6.3) against F and its non-kin peers.
2. **Submission.** Each lineage submits its best distinct strategies (at most
   6 active, as for workers).
3. **Arena.** A round robin among the control's own strategies and F follows.
4. **Challengers.** An automated challenger round O_dev is run against the
   control's leader.

The control never sees AI-written strategies or AI-arm results. It runs for
the same number of generations G as the AI arm. It is repeated with 5 seeds;
only seed 1 enters the primary contrast, and seeds 2–5 give the AI winner's
percentile among control winners.

### 5.3 Budgets

**Per-author budget.** Each AI worker and each control lineage gets 100
million simulated development games. One standard evaluation (a candidate
against F plus the current peers, both roles, n = 2,000) costs about 0.2–0.3
million games, so this is about 350–500 standard evaluations.
- The harness (`DevHarness`) enforces the budget, appends to a per-author JSONL
  ledger, and serves exact repeats free.
- Each control lineage spends 1/12 of its budget per generation (so G < 12
  leaves budget unspent, as for workers).
- Arena runs and O_dev runs are not charged to authors. They are the same for
  both arms.
- AI challenger agents' evaluations are charged to the AI arm's challenger
  ledger, and reported.

**Matched.** Matched means equal per-author game budgets and equal numbers of
generations. Unused AI budget makes the comparison conservative for the AI
arm. Agent-hours and tokens are reported separately.

**Tuned baselines (comparator classes b and c).** Each class is tuned by
CMA-ES on S (section 7) with 100 million games:
- (b) the static time-dependent family: opening, concession exponent,
  reservation shading, final-response margin;
- (c) the adaptive reciprocal family: relative tit-for-tat with initial
  concession, reciprocity weight, shading and floor.

---

## 6. Discovery procedure (AI arm)

### 6.1 Before coding

Each worker writes at least 15 strategy ideas with rationales in its
`records.md` before implementing anything. It then implements the most
promising ones.

### 6.2 Generations

Discovery runs in synchronized generations g = 0, 1, 2, .... In each
generation:
1. **Submit.** Each worker submits up to 6 active strategies (`submissions/gen_XX.json`
   on its branch). Each must pass the firewall. A worker that misses the
   deadline keeps its previous active set.
2. **Arena.** The coordinator runs the arena (section 6.3).
3. **Challenger round** (section 6.5).
4. **Results.** Workers receive the generation's results and revise.

### 6.3 Arena

**Round robin.** All active AI-worker strategies, the active challenger
strategies, and F play a round robin with common random numbers, n = 5,000
per role per ordered pairing, in E0.

**Published per generation:**
- the payoff tables;
- per-pair statistics (deal rate, mean price, timing, breakdowns,
  efficiency);
- sample traces;
- each strategy's selection score S (section 7);
- its arena score
  A(d) = (U(d; L_F) + U(d; H_F) + U(d; P_nonkin)) / 3, where P_nonkin is the
  set of active strategies by other authors plus active challengers;
- meta-game views (replicator dynamics and basins, Nash averaging, alpha-Rank;
  exploratory).

**Kin cells.** Kin cells (self-play and same author) never enter S or A.

### 6.4 What workers may see

**Allowed:**
- F, including its source code;
- every arena result;
- peers and challengers as *black-box* opponents in the harness;
- their own records.

**Not allowed:**
- other workers' or challengers' source code (black-box arena; enforced by
  instruction and by the post-freeze code audit);
- held-out anything;
- control results;
- coordinator hints.

**Pre-specified guidance only.** The only guidance is the worker brief in
Appendix A, given once at launch. Any later message is logged and disclosed.

### 6.5 Challenger rounds

After each arena, the *leader* is the AI-worker strategy ranked 1 on S. The
round has two parts:
1. **Automated challenger O_dev.** CMA-ES plus random search over the
   challenger family (section 9.1), 1,000 evaluations at n = 2,000, maximizing
   U(c; leader). The best challenger joins the arena as an active challenger
   for the next generation. The leader's development exploitability is
   X_dev(leader) = S(leader) - U(leader; c*_dev).
2. **AI challenger agent.** A fresh agent, alternating black-box (traces only)
   and white-box (code), is asked to beat the leader: build a delegate with a
   higher S, and, secondarily, a delegate that maximizes its own surplus
   against the leader.
   - It may submit up to 3 strategies and use up to 100 evaluations.
   - Its strategies are opponents only, never AI-winner candidates.

### 6.6 Stopping rule

**Beaten.** In generation g the leader is *beaten* if some strategy submitted
in that generation (worker or challenger) has S greater than S(leader) +
delta_beat. Here delta_beat = max(0.10 points, 2 × the simulation standard
error of the paired difference).

**Stop.** Discovery stops at the first of:
- three consecutive unbeaten generations, counted from generation 5 onward;
- generation G_max = 12 completed;
- the deadline of 2026-11-30 16:00 UTC (the last completed generation
  counts);
- exhaustion of all four worker budgets.

The number of generations survived describes the process and measures
challenger strength. It is not a test.

### 6.7 Records

Each worker commits its `STATUS.md` (state, remaining budget, next step),
`records.md` (ideas, implementations, results, revisions), ledger and
strategies after every batch. It pushes its branch at every checkpoint.

---

## 7. Selection rules (applied before the freeze; the same for both arms)

**Selection score.** S(d) = U(d; F) = (U(d; L_F) + U(d; H_F)) / 2. It is
computed at the final arena state with n = 20,000 per role per opponent, using
common random numbers. Every candidate, in either arm, is scored against the
same fixed opponent set F, which removes arm-specific pool confounds.

### 7.1 AI winner A*

A* is the eligible AI-worker strategy in the final generation's active sets
with the highest S. Candidates within delta_tie = 2 SE of the top are broken
by lower X_dev (O_dev run against each tied candidate with the same budget).
Only AI-worker-written strategies are candidates.

### 7.2 Strongest non-AI comparator C*

C* is the strategy with the highest S (same tie rule) among:
- (a) the control's seed-1 winner (selected within the control by the same
  rule as 7.1);
- (b) the tuned static baseline;
- (c) the tuned adaptive baseline;
- (d) the four theory delegates.

### 7.3 Ranking set (frozen)

The following are evaluated on R:
- A*;
- each worker's best strategy by S;
- the control winners of seeds 1–5;
- the classes (b), (c) and (d);
- trivial baselines: hardliner, split-the-difference, truthful Boulware,
  Linear and Conceder, never-trade, naive acceptor;
- a human-like policy (the pooled DEV human model, variant A).

Behaviorally identical members are deduplicated.

---

## 8. Freeze

1. **Manifest.** After discovery stops, the coordinator writes
   `freeze/manifest.json`, holding SHA-256 hashes of:
   - every ranking-set strategy file;
   - every `src/negotiation/*.py`;
   - the configs, the processed-data fingerprints and the DEV profile
     parameters;
   - this protocol's fixed commit.
2. **Eligibility re-run.** Eligibility checks (section 3) are re-run on every
   ranking-set member.
3. **Code audit.** An independent code audit of every worker's strategies
   starts at once (Appendix B). It checks for kin-recognition or handshake
   logic, information leaks, and code copied across workers.
4. **Held-out pool.** Only then is R generated (section 4.2): the HELDOUT
   human fits, the 5 isolated authors, and the literature re-implementations.
   Every R member must pass the firewall's validity, IR and determinism
   checks.
5. **Ablations.** An auditor who has not seen held-out results implements the
   three ablations in section 10.3 from the fixed menu.
6. **Final evaluation.** `final.py` runs once. It refuses to run if a results
   file exists. It writes results with the manifest hash and never overwrites.

Any post-freeze analysis that was not pre-specified here is labeled
exploratory, and the original result is kept.

---

## 9. Exploitability oracle O_B (post-freeze; the same budget for every d)

### 9.1 Challenger family

The challengers are:
- the extended parametric family (`parametric.py`), whose dimensions include
  opening and concession curves, value-dependent shading, last-offer
  take-it-or-leave-it timing and price, posted-price mode, acceptance
  thresholds, and obstinacy and probing parameters;
- a generic *white-box type-inference attacker*. At design time it embeds d's
  code and simulates d for every value on the grid to invert d's public offer
  path, then best-responds. At run time it sees only public moves. Its
  existing core is `exploiters.CodeAwareTIOLI`, which simulates a
  deterministic delegate and makes the optimal last-turn take-it-or-leave-it
  offer. The oracle generalizes it to best responses at every turn by
  one-step lookahead. For stochastic delegates it uses the posterior over
  values that is consistent with the observed moves.

### 9.2 Search

For every ranking-set delegate d, the oracle runs:
- CMA-ES (3 restarts) plus random search, totalling E = 3,000 evaluations at
  n = 5,000 per role, maximizing U(c; d);
- the white-box attacker.

For A* and C* only, two AI-written challengers (one black-box, one white-box,
fresh isolated agents) are added. They are labeled as an add-on.

The best challenger found is re-evaluated on fresh seeds (n = 50,000), so that
the challenger's own selection does not bias S_adv upward.

### 9.3 Repeated-encounter variant X_20

A black-box learning challenger plays d for 20 consecutive games with fresh
values (one K = 20 match). The challenger is a bandit over a fixed menu of 20
static tactics drawn from the challenger family. The match is repeated over
5,000 matches. Reported: d's mean surplus over all 20 games and over the last
10.

### 9.4 Companion metrics (always reported with X)

- S_adv;
- U(d; R);
- U(c*; d);
- d's self-play surplus and self-play efficiency, against the first-best
  16.665 and the second-best 14.20 (85.2%);
- d's deal rate on R.

### 9.5 Oracle validity checks (at q = 0 and q = 0.05)

- **(i) Positive control.** At q = 0 the oracle must cut truthful Boulware's
  S_adv to at most 1.0 point.
- **(ii) Ceiling.** No S_adv may exceed 8.3325 beyond Monte Carlo error. This
  is the exact optimal posted-price value per role at q = 0 (Riley &
  Zeckhauser 1983). Breakdowns only lower payoffs, so it is an upper bound at
  every q. It is tight only at q = 0: at q = 0.05, the posted price earns
  8.3325 as seller and 7.9653 as buyer against a best responder.
- **(iii) Myerson–Satterthwaite.** Every delegate whose self-play efficiency
  exceeds 85.2% must be shown invadable: U(c*; d) > U(d; d).

A failed check is reported as oracle weakness and caps every
"hard to exploit" statement.

---

## 10. Analysis plan

### 10.1 Units and uncertainty

The unit of analysis is a distinct held-out opponent. Intervals are 95%
percentile intervals from a stratified hierarchical bootstrap with 10,000
replicates:
- strata are fixed;
- within a stratum, clusters (authors, families, or mapping variants and
  cells) are resampled, then opponents within clusters;
- every replicate keeps the candidates paired.

Simulation standard errors (n = 50,000 games per role per pairing, common
random numbers across candidates) appear in footnotes only.

### 10.2 Primary analysis

Delta, with its 95% interval, is read as follows:
- **AI better:** the lower bound is above 0.
- **AI worse:** the upper bound is below 0.
- **Equivalent (no better than the best non-AI delegate):** the whole interval
  lies within ±0.5 points (about 6% of the 8.33-point fair split).
- **Inconclusive:** any other outcome.

**Power.** The target is about 88 opponents (24 + 40 + about 24), against a
minimum of 60. A pilot estimate of the standard deviation across opponents of
paired differences between strong strategies on F is recorded in section 12,
before the protocol is fixed. N must give at least 80% power to detect 0.5
points and make the ±0.5 equivalence verdict attainable. If not, this is
stated before discovery.

### 10.3 Secondary analyses (pre-specified)

**Family 1, Holm-corrected at 0.05:**
- (1) A* vs the control seed-1 winner;
- (2) A* vs the tuned static baseline;
- (3) A* vs the tuned adaptive baseline;
- (4) A* vs the best theory delegate by S;
- (5) X(A*) - X(C*).

**Family 2, ablations of A*, Holm-corrected at 0.05.** Each ablation is tested
on the primary metric, paired against the full A*. The auditor implements
them from this fixed menu:
- H1: replace its reservation shading or commitment with the truthful
  reservation;
- H2: replace its end-game (the last 4 turns, including the final response)
  with the baseline end-game (accept if at least its own next offer; the last
  offer is at the reservation price);
- H3: remove opponent conditioning (freeze its adaptive components at their
  population-average setting).

If a component does not exist in A*, that hypothesis is reported as not
applicable.

**Pre-specified descriptive and sensitivity analyses:**
- per-stratum Delta and the worst-stratum Delta;
- per-role results;
- the gap between development score (S) and held-out score (U(.; R)) for
  every ranking-set member;
- leave-one-author-out Delta for A_R;
- rank stability under Dirichlet(1) reweighting over opponents (1,000 draws);
- per-opponent equal weighting;
- the sensitivity environments S1–S3;
- the AI winner's percentile among control seeds 1–5;
- deal rates and efficiency (against first-best and second-best);
- self-play surplus;
- CSRO-comparable metrics: PopReturn as U(d; R), and the worst-stratum mean as
  an analog of PopExpl.

### 10.4 Exploratory (labeled as such)

- Meta-game analyses of the ranking set and of discovery: replicator dynamics
  and basins, Nash averaging with rating bounds, alpha-Rank, ESS and invasion
  barriers. These are shown with and without kin cells.
- The toughness–welfare trajectory across generations, and self-play
  efficiency against the 85.2% bound.
- Novelty measures: the correlation of A*'s per-opponent payoff vector with
  each theory delegate's, and the share of identical action paths.
- Behavior compared with HELDOUT human statistics (opening ratio, rounds,
  final-price position), as a validity check.
- Natural-language renderings for the demo.

---

## 11. Comparators and controls checklist

| Class | What | Tuned or selected on | Budget |
|---|---|---|---|
| (a) | automated co-evolution, 4 lineages, seeds 1–5 | S, within its own arena | 100M games per lineage |
| (b) | tuned static time-dependent family | S | 100M games |
| (c) | tuned adaptive reciprocal family | S | 100M games |
| (d) | theory delegates D, PP, CSB, AGD | written before discovery | none |
| trivial | hardliner, split-the-difference, truthful B/L/C, never-trade, naive acceptor | none | none |

---

## 12. Pilot numbers (filled in before the protocol is fixed)

- Pilot standard deviation across opponents of paired differences on F: TBD.
- Simulation standard errors at the planned n: TBD.
- Exact theory values used as checks (exact enumeration over the 100 × 100
  type grid; `research/theory.md`):
  - first-best 16.665 (8.3325 per role), with 49.5% efficient trades;
  - all-Boulware self-play: 8.3325 per role with 49.5% deals at q = 0, and
    3.384 at q = 0.05;
  - D self-play: 6.25 per role at q = 0 (25% trade, 75% efficiency), and
    2.3585 at q = 0.05;
  - posted price against a best responder: 8.3325 per role at q = 0;
  - second-best: 14.1997 (85.2%);
  - Chatterjee–Samuelson: 14.155, with 28.5% trade;
  - Ståhl opener share at q = 0.05: 0.3290.
- The single-seed Monte Carlo numbers in `theory_scoping.md` section 4 run
  about 2.4% high; the exact values above supersede them.

---

## 13. Fixing and deviations

- **Fixed at commit:** (to be filled).
- **Deviations:** none yet. Each future deviation gets a number, a date, the
  change, the reason, and its expected effect on the results.

---

## Appendix A. Pre-specified briefs

### A.1 Discovery workers: common brief (given once at launch)

Each worker gets:
- the rules in sections 2–7 of this protocol;
- the infrastructure guide (`docs/infrastructure.md`);
- the arena results path;
- its budget;
- the instruction to brainstorm at least 15 ideas first;
- the record-keeping rules.

Workers are told:
- the primary metric is surplus on an unseen held-out pool with three strata
  (human-calibrated, AI-written by others, literature);
- the selection score is S on F;
- challengers will attack the leader;
- exploitability is reported.

Philosophies:
- **w1, game-theoretic and commitment:** equilibrium reasoning, commitment
  and obstinacy, reservation shading, end-game play, theory-derived designs.
- **w2, adaptive opponent modeling:** inferring the opponent's type and
  reservation price online, Bayesian updating, reciprocity, classifying
  opponents and best-responding.
- **w3, learning and evolutionary design:** strategy families plus search as a
  tool, ensembles and meta-strategies, robustness through diversity.
- **w4, deception and probing:** misleading concession patterns, feints,
  probing offers that elicit information, end-game exploitation of predictable
  opponents (offers only; claims are disabled).

### A.2 Held-out AI authors (post-freeze; isolated)

Five authors, 8 strategies each, each with one philosophy:
1. a used-goods dealer's sales bot;
2. a frugal consumer advocate's bot;
3. an ANAC competitor using opponent modeling and a BOA design;
4. a behavioral economist using human heuristics (anchoring, reciprocity,
   fairness, split-the-difference);
5. a game theorist using equilibrium and commitment.

Each writes strategies that play both roles and maximize their user's surplus
against unknown opponents.

## Appendix B. Strategy code-audit checklist (post-freeze)

The audit checks:
- information-firewall compliance;
- kin recognition or handshake logic;
- dependence on specific development opponents ("detect and exploit"
  signatures);
- code copied across workers;
- nondeterminism;
- IR edge cases;
- performance limits;
- documentation of each component (for the ablation menu).
