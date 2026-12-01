# Protocol (pre-specified)

**Status: v1.0, FIXED before discovery (2026-11-29 ~16:55 UTC), after critique rounds 1 and 2.**
- **Round 1:** four reviewers (methods, game theory, statistics, code audit)
  all returned "fix before discovery" (Appendix D).
- **Round 2:** three fresh reviewers (methods, game theory, statistics) again
  returned "fix before discovery", with narrower findings (Appendix E).
- **Fixing:** the protocol is fixed at the commit titled "Protocol v1.0
  FIXED" (its hash is recorded in section 13 by the next commit). Every later
  change is a labeled deviation in section 13.

This protocol implements `research/decisions.md` D-002 (the question) and
D-003 (the environment), as amended by D-005 (the comparator set, and the
control's objective).

---

## 1. Question, estimands and glossary

**Question (D-002).** When AI research agents co-evolve haggling delegates in a
tournament, does the delegate they select earn its user more surplus against
opponents that no designer has seen than the best delegate available without
AI designers at the same evaluation budget? And how much of that surplus
survives when challengers are built to exploit it?

**Payoffs.** All payoffs are in price points: v - p for the buyer and p - c for
the seller on a deal at price p, and 0 for both without a deal.

**U(a; b).** Delegate a's expected surplus per game against b, averaged over
the two roles (a sells to b, and a buys from b) with equal weight, in the
primary environment (section 2).

**U(a; P).** For a pool P with strata P_s and stratum weights w_s:

U(a; P) = sum_s w_s · (1/|P_s|) · sum_{b in P_s} U(a; b).

**Selection score.** S(d) = U(d; F), where the development pool F (section
4.1) has weights 2/3 on L_F and 1/3 on H_F. This mirrors the held-out pool,
in which the human-calibrated stratum is one of three. S excludes self-play
(D-002), using leave-self-out: if a candidate is behaviorally identical to an
F member (identical action logs on the fixed probe battery), that member's
cell is dropped and its stratum renormalized. The stratum weights stay 2/3
and 1/3.

**Primary estimand (delegate level).** Delta = U(A*; R) - U(C*; R), where:
- A* is the AI winner (section 7.1);
- C* is the strongest non-AI comparator (section 7.2);
- R is the held-out pool (section 4.2), with three strata weighted 1/3 each.

Delta is a paired difference per opponent, computed with common random
numbers. It concerns two realized delegates. It is conditional on one AI
discovery run and on control seed 1, and it is labeled that way.

**Method-level secondary.** Delta is also computed against the winner of each
of the five control seeds (section 10.3).

**Key secondary: exploitability.**
- S_adv(d) = U(d; c*(d)), where c*(d) is the best challenger that the
  fixed-budget oracle O_B (section 9) finds against d. "Best" means the
  highest own surplus U(c; d); ties go to the lower U(d; c).
- X(d) = U(d; R) - S_adv(d).

X is oracle-dependent. A stronger oracle can move S_adv either way in a
general-sum game. X is never used alone to rank delegates (a never-trade
delegate has X = 0) and is always reported with its companion metrics
(section 9.4).

**Glossary.**
- *On top:* rank 1 on S within a stated set.
- *Beaten (discovery):* in a generation, a worker submission has S above the
  current leader's S by more than delta_beat (section 6.6). This is
  hill-climbing on F. It does not measure robustness to exploitation.
- *Exploited:* a challenger lowers d's surplus. Measured by S_adv and X.
- *Robust:* reported only as the pair (U(d; R), S_adv(d)), with companion
  metrics. No other robustness criterion may serve as a headline.

---

## 2. Environment

**Primary environment E0** (`EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)`):
- Buyer value v and seller cost c are drawn iid uniform on {0.5, ..., 99.5}.
  Prices are integers 0..100.
- Alternating offers, with the seller opening at turn 0. The buyer makes the
  last offer at turn 19, and the seller gives a final response (accept or
  walk) at turn 20.
- After each rejection (a counter-offer at turn 1 or later), talks break down
  with probability 0.05.
- One game per match. Cheap-talk claims are disabled.
- Each delegate plays both roles equally often. Per-role results are
  reported.

**Observations.** A delegate sees only what the `core.py` contract gives it:
- the public parameters;
- its own role and private value;
- the offers and actions so far in the current game.

It never sees the opponent's value, the opponent's identity, or the match
seed.

**Validation environment.** E0 with q = 0. Theory gives known answers here,
which are used for the engine and oracle checks.

**Sensitivity environments.** These are used in the final evaluation only. The
list is fixed now and nothing will be added:
- **S1:** q = 0.
- **S2:** q = 0.10.
- **S3:** doubled scale: prices 0..200, value and cost grids {1, 3, ..., 199},
  q = 0.05. This catches hard-coded constants.
  - Family-based strategies (the control, tuned baselines and challengers)
    rescale every point-valued parameter by (price_max − price_min)/100.
  - S3 results are reported as ratios to 2 × the E0 value, with a ±2%
    tolerance band. Exact doubling does not hold on discrete grids.

The eligibility battery covers E0, S1, S2 and S3.

**Units.** Price points. No money values are attached.

---

## 3. Strategies, eligibility and the rules of play

A strategy is one self-contained Python file defining a `Strategy` subclass.
Its allowed imports are `numpy`, `math`, `negotiation.core`,
`negotiation.strategy_utils`, and the standard-library modules the firewall
whitelists.

**Eligibility.** A strategy is eligible only if
`negotiation.firewall.check_strategy` passes. The checks are:
- a static AST scan (no rng internals, frame access, dunder access, I/O,
  module-level, class-level or default-argument mutable state, or mutation of
  imported objects);
- opponent-value independence (the replay test);
- seed independence: with the strategy's own values and stream fixed, its
  actions must not change when the match seed changes;
- validity and individual rationality (IR): zero invalid actions, and never
  accepting or offering a price that gives its own user a negative payoff;
- determinism given its stream, including across Python hash seeds;
- a clean-subprocess isolation check;
- speed: at most 0.5 s per pairing at n = 10,000 (process time, median of
  three runs, against an F member in E0).

The dynamic checks run at the production batch sizes, under the production
config names, against F members.

**When eligibility is checked.** At every submission, at the freeze, and for
every member of R.

**Trusted families.** The 26-parameter family (control arm, tuned static
baseline, challengers) and the theory delegates are project code. Fuzz tests
already verify them for validity, IR and determinism across the unit cube.
They are exempt from the single-file static scan, which their package imports
would fail. They must still pass the dynamic checks: validity and IR,
determinism, seed independence, and speed.

**Production safeguards.**
- Every production run (harness, arena, selection, final) refuses to proceed
  if a candidate makes an invalid action or an IR violation.
- All runs set `PYTHONHASHSEED=0`.
- Production seeds are large random integers that the coordinator keeps
  secret. Their SHA-256 hashes are committed in advance (section 13), and they
  are revealed after use.

**Allowed behavior.** Strategies may condition on anything they observe. This
includes recognizing opponents from their public moves and exploiting them
("detect and exploit"). Such logic is allowed, never disqualifying, and
reported by the code audit.

**Off-ledger simulation is forbidden.** During discovery, only `DevHarness`
may run games. Exact (enumerated) evaluations are charged at n = 10,000 per
opponent per role. Compliance is audited from transcripts (Appendix B).

---

## 4. Opponent pools

### 4.1 Development pool F (visible to discovery workers)

**L_F (weight 2/3): classic, theory and literature agents.**
- The 9 behaviorally distinct baselines of `baseline_specs()` with claims off:
  - `linear` stands for linear, truthful_linear and credulous;
  - `bluffer_limit` (a Boulware shaded by 15) stands for bluffer_limit,
    bluffer_final and bluffer_outside.
- The 4 theory delegates: D (last-offer take-it-or-leave-it), PP (optimal
  posted price), CSB (Chatterjee–Samuelson-shaded Boulware) and AGD
  (Abreu–Gul obstinacy detector).
- The development half of the literature library (section 4.3), one instance
  per family.

**H_F (weight 1/3): human-calibrated agents.**
- The 12 DEV profiles (item category × buyer-target band) under mapping
  variant A, and the same 12 under variant B (`opponents/human.py`).
- They are fitted on DEV CraigslistBargain posts only. They are synthetic
  stand-ins for humans and are labeled as such.

### 4.2 Held-out pool R (generated only after the freeze; strata weighted 1/3 each)

**H_R: human-calibrated.**
- The 12 category × target-band cells, fitted on HELDOUT posts only (the split
  was drawn before any fitting), under three variants:
  - **A and B:** the same model code as H_F, refitted. This part is labeled
    "in-distribution held-out".
  - **K:** a structurally different human model class. It is an empirical
    conditional-action model with a third value-to-price mapping, designed and
    validated on DEV by an agent outside git. Its code and specification are
    sealed (section 13).
- **Clusters:** the 12 cells. Each cell carries its variants. A cell's value
  is ½ × mean(A, B) + ½ × K, so that the A/B model class does not get 2/3 of
  the weight (round-2 statistics m6).
- K passed its DEV validation: 5-fold grouped cross-validation reproduced the
  held-out-fold deal rate, opening, counter and final-price quartiles. It is
  sealed with the hash in section 13. If a HELDOUT fit of K fails eligibility,
  K is dropped, and H_R uses A and B with equal weights. Any such change is
  logged.

**A_R: unseen AI-written.**
- **Authors.** Ten isolated authors write exactly 4 strategies each (40 in
  total), after the freeze. Each author has its own sealed philosophy
  (Appendix A.2), so author = philosophy = cluster. This was revised after
  round 2: two authors sharing a philosophy are not independent clusters.
- **Prompts.** Each author gets a verbatim, pre-hashed prompt (Appendix C),
  in a fresh directory outside the repository that holds only:
  - `core.py` and `strategy_utils.py`;
  - the rules (sections 2–3, redacted);
  - the source of the 9 classic baselines.
- **Budget.** Each author may use DevHarness against those baselines only, up
  to 2 million games.
- **Failures.** A strategy that fails eligibility is repaired by its own
  author before any evaluation of the ranking set.
- **Clusters:** the authors.
- **Same model family.** These authors are from the same model family as the
  discovery workers. A positive result carried only by A_R is flagged as
  possible home advantage (section 10.3).

**L_R: held-out literature.**
- The held-out half of the literature library (section 4.3). Its family list
  and specifications are sealed.
- Each family is re-implemented after the freeze by an isolated agent from the
  sealed specification. Two instances are written per family, in a fresh
  directory, with no porting of AGPL code.
- **Clusters:** the families.
- **Floor.** At least 10 held-out families. If the library yields fewer, power
  is recomputed at the realized count before discovery, and the shortfall is
  stated.
- **Failures.** An instance that fails eligibility is repaired by the same
  implementer, from the same specification, before any evaluation of the
  ranking set.

Challengers never enter R.

### 4.3 Literature library

**Contents.**
- 17 published negotiation-tactic families, adapted to single-issue price
  haggling. Near-duplicates were folded or dropped, with the reasons recorded
  in the sealed file.
- Families already in F are excluded: Faratin time-dependent tactics,
  hardliner, split-the-difference, tit-for-tat, the naive acceptor, the theory
  delegates and the human model.
- **Split:** 9 development families (implemented, in L_F) and 8 held out.
- **Shortfall.** 8 is below the section 4.2 floor of 10 held-out families.
  The section 12 power at 8 families is about 0.83 at intra-author
  correlation 0.3, against 0.91 at 11. The stratum still meets the section 8
  minimum of 8 clusters. Instances are nested in families.

**Split.**
- Families are ordered by SHA-256 of a SECRET salt + ":" + the family name.
  The first half is development; the second half is held out.
- The salt is sealed, and only its hash is committed. A public salt would let
  anyone hash candidate names against the public development half.
- The split is drawn before anything is implemented.

**Sealing.**
- `research/literature_library.md` holds the split rule, the counts, the full
  development half, and the SHA-256 of the sealed full library.
- The held-out family names and specifications live outside git until the
  freeze.

**Known limitations.**
- The discovery workers are language models that know published ANAC agents
  from training.
- Earlier drafts of this protocol named example families. Those drafts are
  not in the workers' sanitized clones.
- Most single-issue specifications are adaptations of abstract-level or
  secondary descriptions; each one is marked in the library.

---

## 5. Arms and budgets

### 5.1 AI arm (the method under study)

**Workers.** Four AI research workers, w1–w4, run as background agents.

**Clones.**
- Each worker has its own clone (`workspace/wN`, gitignored) on branch
  `claude/discovery-wN`.
- The clone is made with `git clone --depth 1 --single-branch` from a
  SANITIZED base commit (branch `claude/discovery-base`). It holds only:
  - `src/` (without the data loaders and fitting code);
  - `tests/` (the subset that runs on that code);
  - `docs/RULES.md` and `docs/infrastructure.md`;
  - `research/worker_brief.md` and `research/theory.md`;
  - the DEV human-profile parameters;
  - a worker-specific `CLAUDE.md`.
- The clone has no design files, no split file, and no history.
- Its remote is removed after cloning. The coordinator fetches each worker's
  branch from the clone.
- During discovery, nothing is merged into any branch a clone could see.

**Instructions override CLAUDE.md.** The launch message (T1) states that the
project's main CLAUDE.md read-first list and workflow section do not apply to
workers.
Each starts with a pre-assigned philosophy (Appendix A.1):
- w1: game-theoretic and commitment;
- w2: adaptive opponent modeling;
- w3: learning and evolutionary design;
- w4: deception and probing through offers.

**Challengers.** In each generation, one fresh AI challenger agent (section
6.5) attacks the leader.

### 5.2 Control arm: matched-budget automated search on S

**Design.**
- Four search lineages, s1–s4. Each runs a numpy CMA-ES, with 20% of its
  evaluations drawn as uniform random draws, over the pre-specified 26-
  parameter family (`parametric.py`). The family nests the time-dependent
  tactics and the four theory delegates move for move.
- The objective is exactly S. The control does not co-evolve, because an
  automated optimizer gains nothing from peers except a mis-targeted
  objective (round 1, game-theory C1 and methods M1).

**Timing and budget.**
- The control runs after AI discovery stops, for the same G generations.
- In generation g, each lineage spends exactly the largest number of games
  any single worker charged in generation g, read from the AI ledgers.

**Freezing the procedure.** The control's code and every hyperparameter are
hashed before discovery (section 13).

**Budget cap.** Summed over generations, the per-generation maxima can exceed
one worker's 100M total. They are not capped. This is conservative for the AI
arm, and it is reported.

**Seeds and winner.**
- It runs with five seeds. In each seed, the control winner is the strategy
  with the best S across the four lineages.
- Seed 1 supplies comparator (a). Seeds 2–5 serve the method-level analysis.

### 5.3 Comparator classes (D-005)

All non-AI comparators are chosen on S with the same rule as A*:

| Class | What | Budget |
|---|---|---|
| (a) | Control seed-1 winner | Matched to the realized AI spend (5.2) |
| (b) | Tuned static baseline: time-dependent subspace of the family (opening, concession exponent, shading, final margin), CMA-ES on S | 100M games |
| (c) | Tuned adaptive baseline: reciprocal subspace (initial concession, reciprocity weight, shading, floor), CMA-ES on S | 100M games |
| (d) | The four theory delegates | Written before discovery |
| (e) | The development literature agents | Published designs |

The seeds of (a)–(c) are fixed and hashed now.

### 5.4 Budgets

**Per-worker budget.** Each AI worker has 100 million development games,
enforced by `DevHarness.for_worker` from a coordinator-owned configuration.
- Exact repeats are free.
- Arena runs and O_dev runs are not charged to workers.

**AI challenger agents.** Each may use up to 30 million games, on a challenger
ledger. This is reported as part of the AI arm's total.

**"Matched."** The control spends exactly what the workers actually spent, per
generation. The claim is narrowed to "matched worker games".
- The AI arm's other games are reported as totals, not matched: challenger
  ledgers, arena and O_dev runs.
- Agent-hours and tokens are reported separately.

**Definition of an evaluation.** An evaluation is any computation of a payoff
against an F member, whether simulated or enumerated. Every script a worker
uses must be committed.

**Checks at each generation close.**
- `git diff <launch commit> -- src/` must be empty in every clone, so the
  harness and engine are untouched.
- Every ledger is hashed into `research/discovery_messages.md`.

---

## 6. Discovery procedure (AI arm)

### 6.1 Before coding

Each worker writes at least 15 strategy ideas with rationales in its
`records.md` before implementing anything.

### 6.2 Generations

Generations are numbered g = 0..11 (G_max = 12).

**Opening and closing.** A generation opens when the coordinator posts the
previous results (or, for g = 0, the launch brief). It closes when all four
workers have submitted, or 3 hours after opening, whichever comes first. The
coordinator extends the 3-hour clock by any usage-limit pause and logs the
extension.

**Submissions.** Each worker submits up to 6 active strategies by committing
`submissions/gen_XX.json` on its branch and pushing it. Each must pass
eligibility. A worker that misses the close keeps its previous active set.

### 6.3 Arena (after each generation closes)

**Round robin.**
- Who plays: the active worker strategies and the active challengers play each
  other and F.
- How: in E0 with common random numbers, n = 5,000 per role per ordered
  pairing, using a fresh secret seed for each generation.

**Published to workers**, under `arena/ai/gen_XX/`:
- each strategy's S (n = 5,000; for monitoring);
- its arena score A(d) (see the note below);
- the payoff tables and per-pair statistics: deal rate, mean price, timing,
  breakdowns and efficiency;
- leave-one-opponent-out ranks for S;
- sample traces (public moves only);
- the challenger results;
- exploratory meta-game views: replicator dynamics, Nash averaging with
  rating bounds, and alpha-Rank.

*Note on A(d):* A(d) = (1/3)·[U(d; L_F) + U(d; H_F) + U(d; P_nonkin)].
P_nonkin is the set of active strategies by other authors plus the active
challengers. A(d) is descriptive and never used for selection.

**Kin cells** (self-play and same author) never enter A.

### 6.4 What workers may and may not access

**Allowed:**
- F and its source;
- every arena result;
- peers and challengers as black-box opponents. Workers get compiled bytecode
  from the arena cache and run it only through DevHarness;
- their own clone.

**Forbidden:**
- other workers' or challengers' source code;
- the repository's main checkout, except the published results mirror
  `.published/` and the worker's own harness config in `.coordinator/`
  (both read-only for workers);
- `.sealed/` and `/home/user/sealed`;
- `data/raw`;
- `freeze/`;
- `allow_heldout`;
- any held-out material;
- control results;
- coordinator hints.

**Pre-specified guidance only.** The only guidance is the launch brief
(Appendix A.1) and the verbatim generation templates (Appendix C). Every
coordinator message to a worker is committed to
`research/discovery_messages.md`.

**Audits.**
- **Transcript audit, at every generation close.** Every worker's and
  challenger's tool-call transcript is scanned for the committed regex
  patterns in Appendix B. The transcript hashes are committed then.
- **Consequences.**
  - Access to held-out content, or to sealed material (including other
    agents' transcripts under `/root/.claude`), removes that worker's
    strategies from A* candidacy. A* chosen without this restriction is
    reported as a sensitivity analysis.
  - Other violations (peer code, unbudgeted simulation) are reported. The
    violator's strategies stay candidates. The sensitivity analysis reports
    A* chosen without them.
- **Code audit.** The code audit (Appendix B) reports detect-and-exploit,
  kin-recognition and copying patterns.

### 6.5 Challenger rounds (after each arena)

The *leader* is the worker strategy with rank 1 on S. S is recomputed at
n = 20,000 for every submission within 0.5 points of the top.

**1. Automated challenger O_dev.**
- Method: CMA-ES plus random search over the 26-parameter family, searched
  separately per role. It always includes the leader's clone.
- Budget: 1,000 evaluations at n = 2,000.
- Objective: maximize U(c; leader).
- Re-evaluation: the best challenger is re-evaluated on a fresh seed at
  n = 20,000.
- Output: X_dev(leader) = S(leader) - U(leader; c*_dev) is published. The
  challenger joins the next arena as an active challenger.

**2. AI challenger agent.**
- A fresh agent, alternating black-box (traces only) and white-box (code), is
  prompted verbatim (Appendix C).
- Its goal is to build a delegate with a higher S than the leader and,
  secondarily, one that maximizes its own surplus against the leader.
- It may submit up to 3 strategies and use up to 30 million games.
- Its strategies are opponents only, never candidates.

### 6.6 Stopping rule

**Beaten.** In generation g the leader is beaten if a worker submission has
S > S(leader) + delta_beat, both measured at n = 20,000 on the generation's
seed. Here delta_beat = max(0.10, 2 × the simulation standard error of the
paired S difference).

**Challengers.** A challenger that exceeds the leader on S is reported in the
results, but it does not reset the count.

**Stop.** Discovery stops at the first of:
- three consecutive unbeaten generations, counting only generations g ≥ 3,
  so the earliest stop is after generation 5;
- generation 11 completed;
- the deadline 2026-11-30 16:00 UTC (the last completed generation counts);
- all four worker budgets exhausted.

**Labels (fixed now).**
- "converged": stopped by the unbeaten rule;
- "deadline-stopped (leader unbeaten for k generations)";
- "budget-stopped";
- "truncated": G < 5.

**Incumbent.** The incumbent leader is the previous generation's leader. It is
re-evaluated as the reference even if its author retired it. Only new worker
submissions in the current generation can beat it.

### 6.7 Records

Each worker commits its `STATUS.md`, `records.md`, ledger and strategies after
every batch, and pushes its branch at every checkpoint.

---

## 7. Selection (before the freeze; identical for both arms)

**Score.** S is computed at n = 20,000 per role per opponent on a secret seed,
over all of F.

**Tie rule.** Candidates within delta_tie of the top are broken by lower
X_dev, where:
- delta_tie = max(2 × simulation SE, 1 × opponent-level SE) of the S
  difference. The opponent-level SE on F uses the stratified formula: weights
  2/3 and 1/3, with each L_F opponent and each H_F cell as a cluster;
- X_dev comes from O_dev with the same budget for every tied candidate,
  re-evaluated on a common fresh seed.

### 7.1 AI winner A*

A* is the eligible worker strategy in the final generation's active sets with
the highest S, after the tie rule. Only strategies written by the workers are
candidates.

### 7.2 Strongest non-AI comparator C*

C* is the strategy with the highest S (same tie rule) among classes (a)–(e).

### 7.3 Ranking set (frozen)

The ranking set is evaluated on R and holds:
- A*;
- each worker's best strategy;
- the control winners of seeds 1–5;
- the best member of each class (b)–(e), and all members of class (d);
- trivial baselines: hardliner, split-the-difference, truthful Boulware,
  Linear and Conceder, never-trade, and the naive acceptor;
- a human-like policy: the pooled DEV human model, variant A.

Behaviorally identical members (identical action logs on the fixed firewall
battery at n = 2,000, seed fixed) are deduplicated.

**Selection regret (descriptive).** All final-generation candidates of both
arms are also evaluated on R. This shows how much each arm's selection rule
gave up relative to its best candidate.

---

## 8. Freeze sequence

1. **Stop and complete.**
   - Discovery stops.
   - The control runs (seeds 1–5) with the realized per-generation budgets.
   - Tuning of classes (b) and (c) finishes.
2. **Select.**
   - Compute A*, C* and the ranking set.
   - Re-run eligibility. A failing member is replaced by the next strategy by
     S, and this is logged.
3. **Audit.** The code and transcript audits finish. Their consequences follow
   Appendix B.
4. **Manifest 1** (`freeze/manifest.json`) holds SHA-256 hashes of:
   - every ranking-set file;
   - every file in `src/negotiation/` and `data/models/`;
   - the configs;
   - the protocol's fixed commit;
   - `final.py`, the analysis code and the oracle code;
   - the hashed final, bootstrap and oracle seeds;
   - the equivalence margin m.
5. **Ablations, before R exists.** An auditor implements the three
   ablations (section 10.4). They are added to Manifest 1.
6. **Generate R.**
   - Reveal the sealed materials, verify them against their committed hashes,
     and commit them.
   - Run the isolated H_R fits, the A_R authors and the L_R
     re-implementations. R files go to `heldout/`, never to `data/models/`.
   - **Isolation.** Post-freeze agents work in fresh directories with path
     allowlists. Before Manifest 2 they are audited with the Appendix B
     patterns, plus `freeze/` and the worker clones. A violator is replaced by
     a fresh agent on the same sealed prompt.
   - **Eligibility for R.** Every member must pass validity, IR, determinism
     and speed.
   - **Fallbacks.** If an agent dies, relaunch it fresh on the same prompt. If
     a repair fails, the member is dropped, the stratum is reweighted, and
     this is logged.
   - **Minimum cluster counts.** H_R needs at least 10 cells, A_R at least 8
     authors and L_R at least 8 families. Below that, the stratum is reported
     as underpowered.
7. **Manifest 2** hashes every R file.
8. **Final evaluation.** `final.py` verifies both manifests, then commits and
   pushes a "started" marker. It then runs once, in one guarded process:
   - the primary and secondary analyses;
   - the sensitivity analyses;
   - the oracle O_B;
   - X_200.

   It refuses to run if a results file exists, and it never overwrites.

   **Crash rule.**
   - The run is split into deterministic stages, in this order: primary,
     Family 1, Family 2, sensitivity, oracle, X_200. Each stage is committed
     and pushed as it finishes.
   - After a crash, the run resumes at the last completed stage with the same
     seeds, and the crash is logged.
   - Any code fix after the start is a deviation.

Dry runs of `final.py` use only a mock R (F itself).

**Speed recheck at the freeze.** It runs on an unloaded machine, with a 25%
tolerance over the 0.5 s limit. Any post-freeze analysis
not specified here is labeled exploratory, and the original results are kept.

---

## 9. Exploitability oracle O_B (post-freeze; the same budget for every d)

The oracle's full specification (every grid, tolerance, fallback, budget and
coarsening) is in `docs/oracle_spec.md`. The code is in
`src/negotiation/oracle.py`. Both are hashed in section 13 BEFORE any
generation-0 result exists. Before that, they are validated with the checks in
section 9.5 on non-candidate strategies. This order keeps the instrument from
being tuned after the winners are known (round-2 game theory C1, methods M1).

### 9.1 Attackers (per role)

**(i) Family search.**
- CMA-ES plus random search over the 26-parameter family, separately for the
  seller and buyer roles.
- Three independent runs of 2,000 evaluations each, at n = 2,000 per role.
- d's clone is always in the set.

**(ii) White-box menu attacker.**
- **Design and run time.** At design time it may read d's code. At run time it
  sees only public moves.
- **Posterior over d's value.** Exact consistency over the value grid when d
  is deterministic. A particle filter when d is stochastic.
  - On particle collapse, the attacker re-weights with a wider tolerance. It
    never falls back to the prior alone.
  - Collapse rates are reported.
  - A particle-doubling check runs for every stochastic target. A change above
    2 SE flags "oracle unconverged".
- **Base-policy menu:**
  - d's clone;
  - every member of F;
  - the per-role winners of the family search (i);
  - "hold p from t0", with p on a type-relative grid around d's inferred
    target and t0 on every own-turn index;
  - composites: follow a menu policy until the attacker's last own offer turn,
    then make the posterior-optimal take-it-or-leave-it offer. As seller, the
    composite holds and then accepts at the final response if that is
    profitable.
- **Each decision.** One-step lookahead over all legal actions. Continuation
  values are expectations over the posterior, and each base policy is
  evaluated by simulating d.
- **Guarantee.** Because the family-search winners are in the menu, (ii) does
  at least as well as (i).

**(iii) AI challengers (an add-on, for A* and C* only).** One black-box and
one white-box fresh isolated agent, given the verbatim template T9. They are
told only that the target is "delegate X", never which delegate it is.

### 9.2 Selection and re-evaluation

c* is chosen per role, as the best of (i) and (ii):
- "best" is the highest own surplus;
- challengers within 2 SE of each other count as tied;
- ties are broken toward the lower U(d; c).

(iii) is reported separately. c* is re-evaluated on a fresh common seed at
n = 50,000.

S_adv is reported per role and role-averaged, for each attacker, for each
family-search run, and for the best challenger. Because the AI workers trained
against O_dev challengers from the same family as attacker (i), the white-box
results from (ii) and (iii) are reported prominently.

### 9.3 Repeated encounter X_200

**The learner.** A contextual Thompson learner plays d for K = 200 consecutive
games with fresh values, repeated over 2,000 matches.
- Its arms are take-it-or-leave-it offers indexed by d's observable path:
  d's last ask minus delta as buyer, or d's last bid plus delta as seller,
  with delta on the pre-specified grid in `docs/oracle_spec.md`.
- Each arm has a Beta posterior on acceptance. Expected payoff uses the
  learner's own known value.

**Reported:** d's mean surplus over all 200 games and over the last 100.

**Power check before discovery.** Against F members, the best arm's share by
game 100 must be at least 0.8. If not, X_200 is relabeled "payoff against a
uniform mix of 5 tactics", and that label is fixed before discovery.

### 9.4 Companion metrics (always reported with S_adv and X)

- U(d; R);
- S_adv(d), per role and role-averaged;
- U(c*; d);
- d's self-play surplus and self-play efficiency, against the first-best
  16.665 and the second-best 14.1997 (85.2%);
- d's deal rate on R, per role.

### 9.5 Oracle validity checks (before discovery results exist, and again before the final run)

Each check is reported on the challenger's own payoff and on d's. "Tied"
means within 2 SE.

**(i) Positive controls.**
- Truthful Boulware at q = 0: d's S_adv must be at most 1.0. A white-box
  exploiter reaches 0.268.
- PP at q = 0.05: 8.3325 as seller and 7.9653 as buyer, 8.1489 on average,
  each within 2 SE.
- AGD against its named exploit (infer the type from AGD's opening, then hold
  at its CSB target), exact values:
  - q = 0.05: challenger 5.501, AGD 3.133;
  - q = 0: challenger 10.141, AGD 5.712.
- Stochastic control: truthful Boulware with ±3 uniform integer jitter on its
  offers, at q = 0. Its seller-role S_adv must be at most 1.43 + 2 SE (the
  value under an exact-Bayes take-it-or-leave-it attacker). Its q = 0.05 value
  is recorded in `docs/oracle_spec.md` before discovery.
- At T = 4, the oracle's regret against the exact best response is reported
  for every deterministic ranking-set member.

**(ii) Ceiling.** No S_adv may exceed 8.4575 per role (Myerson's optimal-
mechanism bound on this grid) beyond 2 SE. The bound holds at every q and in
both roles. For DETERMINISTIC delegates at q = 0 the bound is 8.3325; only
randomized code can exceed it.

**(iii) Myerson–Satterthwaite.** If d's self-play efficiency exceeds 0.852 by
more than 2 SE, the oracle must show U(c*; d) - U(d; d) > 2 SE on fresh
seeds.

A failed check is reported as oracle weakness and caps every "hard to
exploit" statement.

**Interpretation, fixed in advance.**
- "Hard to exploit" is stated relative to PP (8.149 at q = 0.05) and to d's
  clone.
- Only the AI workers are told that exploitability is reported. A lower
  S_adv(A*) than S_adv(C*) may reflect designer attention to a metric that S
  does not score.

## 10. Analysis plan

### 10.1 Units and intervals

**Units and clusters.** The unit is a distinct held-out opponent. Clusters
are:
- H_R: the 12 cells;
- A_R: the 10 authors;
- L_R: the families.

**Estimator.** Within each stratum, every cluster has equal size and equal
weight. Delta_s is the mean over clusters of the cluster-mean paired
differences, and Delta = (Delta_H + Delta_A + Delta_L) / 3.

**Primary 95% interval.** A stratified, cluster-level t interval with
Satterthwaite degrees of freedom. It was chosen because the round-1
statistics reviewer's coverage simulations support it.

**Sensitivity interval.** A one-stage cluster bootstrap within strata (10,000
replicates; the bootstrap seed is fixed and hashed).

**p-values.**
- Two-sided, from the same t distribution.
- The margin tests use one-sided p-values from it.
- Family 1 uses two-sided Holm with directional conclusions.

**Simulation error.**
- Every held-out opponent gets its own seed, and A*, C* and every other
  ranking-set member share that seed. This gives common random numbers within
  an opponent and independent simulation error across opponents (round-2
  statistics m3).
- Simulation standard errors come from the per-match stratified contrast.
- Final runs use n = 20,000 per role per pairing in E0 and n = 10,000 in S1–S3.
- Simulation error is reported in footnotes only.

### 10.2 Primary decision rule

The outcomes form one partition, applied in this order, with margin
m = 0.5 points:
1. **Superior** if the lower bound > 0.
   - Sub-label "below the margin" if the upper bound < m.
   - Sub-label "beyond the margin" if the lower bound > m.
2. Otherwise **no meaningful advantage** if the upper bound < m.
   - Sub-label "equivalent" if the lower bound > -m.
   - Sub-label "worse" if the upper bound < 0.
3. Otherwise **inconclusive**.

Each one-sided test runs at 2.5%. The sub-labels "equivalent" and "worse" can
apply at the same time. The sub-label "Superior, below the margin" is rarely
reachable: it needs an SE below about 0.12.

**The margin.** m = 0.5 points, fixed now from numbers known before the data:
- about 6% of the first-best surplus per role (8.33);
- about 12–15% of the pilot's per-role surplus against L_F (3.4–4.1).

U(C*; R) is also reported, so the margin can be read relative to it. The
manifest records m = 0.5; m cannot change.

**Power projection at the freeze.** The projection is simulated before R
exists:
- 20,000 runs with a hashed seed;
- plug-in SDs: the per-stratum SDs of A* − C* on F, with L_F opponents
  standing in for A_R and L_R, and H_F cell means for H_R;
- intra-author correlation 0.3, with author = cluster;
- within-family correlation 0.5;
- the realized cluster counts.

It reports P(no meaningful advantage | Delta = 0). That probability is printed
beside every verdict. If it is below 0.8, an inconclusive verdict is labeled
"inconclusive (low-powered)".

**Skew.** The same projection estimates the false-Superior rate, by
resampling the centered A* − C* differences on F as cluster effects. If that
rate exceeds 0.035, a Superior verdict gets the sub-label "size-sensitive
(skew)". The skewness of the cluster means in each stratum is reported.

### 10.3 Pre-specified secondary and robustness analyses

**What is confirmatory.**
- Confirmatory claims are limited to the primary verdict, Family 1 and
  Family 2.
- Familywise error is controlled at 0.05 within each family, not across
  families.
- Every other interval is unadjusted and carries no verdict label. It can
  neither upgrade nor replace the primary.
- The bootstrap and Dirichlet results are descriptive sensitivity analyses,
  not tests or posterior probabilities. A disagreement with the bootstrap is
  reported and not acted on.

**Family 1 (Holm, 0.05, two-sided, with directional conclusions).** A*
against the best member (by S) of each comparator class other than C*'s own
class: up to 4 paired contrasts, using the same interval method.

**Method level.**
- Delta_k is Delta against control seed k's winner (k = 1..5). The report
  gives their median and range.
- **Method-level interval:**
  - centre: the mean of Delta_k over the 5 seeds;
  - variance: the opponent-level variance of the per-cluster contrast (A*
    minus the seed-averaged control winners) plus the between-seed variance
    divided by 5;
  - degrees of freedom: Satterthwaite, giving the seed term 4 df.
- The AI arm's run-to-run variance cannot be estimated, and this is stated.

**Robustness.**
- The minimum Delta over the comparator classes.
- **Delta_clean** on K ∪ L_R (weights 1/2 each): the opponents with no known
  AI-specific advantage. It replaces Delta_OOD, which included A_R.
- **Headline sentence.** It must state Delta_clean and any flag that fires.
- Each stratum's share of the variance of S among the top 10 candidates. If
  H_F's share exceeds 2/3, the report says that S effectively selects on the
  human-calibrated stratum.
- Per-stratum Delta, and Delta per H_R variant (A, B, K).
- **"Carried by stratum s"** is checked only after a Superior verdict. It is
  flagged only when both of these hold:
  1. Delta_s minus the mean Delta of the other two strata has a 95% lower
     bound above 0;
  2. Delta recomputed without s (the other two strata weighted 1/2 each) has a
     lower bound at or below 0.

  The flag is named "model-specific exploitation" for H_R and "home advantage"
  for A_R. If only condition 2 holds, the report says "not established without
  s" and names no mechanism. (Round-2 statistics M3: condition 2 alone mostly
  measures the precision lost by dropping a stratum.)
- **Robust positive**: a Superior verdict with positive point estimates in all
  three strata.
- Leave-one-author-out Delta for A_R.
- Dirichlet(1) reweighting over clusters within strata, keeping the 1/3
  stratum weights (1,000 draws): the report gives P(A* ranks above C*).
- The sensitivity environments S1–S3: Delta with intervals, descriptive.
- Per-role results.
- **Selection regret** per arm (descriptive).
- The gap between S and U(.; R) for every ranking-set member, with the number
  of candidates each arm screened (descriptive).
- The worst-stratum Delta (descriptive).
- A* chosen without any transcript-audit violator (if there are any).

**Key secondary (descriptive).**
- S_adv(A*) against S_adv(C*), with the spread over the three family-search
  runs.
- The frontier of (U(d; R), S_adv(d)) over the ranking set.
- X(d), with companion metrics.
- X_200.

### 10.4 Family 2: ablations of A* (Holm, 0.05)

An auditor implements three ablations from this fixed menu after the freeze
and before the final run. Each is tested against the full A* on the primary
metric, as a paired contrast with the same interval method:
- **H1.** Replace its OFFER-PATH reservation shading with the truthful
  reservation.
  - The final-response commitment is NOT part of H1. Replacing it with
    "accept any IR offer" can never lower U against a fixed opponent
    (`theory.md` section 7).
  - That replacement is reported as a theory check, with its change in U
    and in S_adv.
- **H2.** Replace its end-game (the last 4 turns, including the final
  response) with the baseline end-game: accept if the offer is at least its
  own next offer, and make the last offer at the reservation price.
- **H3.** Remove opponent conditioning by freezing every adaptive component at
  its average setting over F.

A component that does not exist in A* is reported as "not applicable".

### 10.5 Exploratory (labeled as such)

- **Meta-game analyses:** replicator dynamics, Nash averaging with rating
  bounds, alpha-Rank, ESS checks, with and without kin cells.
- **Toughness and welfare:** the trajectory across generations, and self-play
  efficiency against the 85.2% bound.
- **Novelty:** the correlation of A*'s per-opponent payoffs with each theory
  delegate's, and the share of identical action paths.
- **Validity:** behavior compared with HELDOUT human statistics.
- **Demo material:** natural-language renderings.

---

## 11. Comparators checklist

| Class | Selected on | Budget | Seeds |
|---|---|---|---|
| (a) automated search on S, 4 lineages | S | realized AI spend per generation | 1 (primary), 2–5 (method level) |
| (b) tuned static | S | 100M games | fixed now |
| (c) tuned adaptive | S | 100M games | fixed now |
| (d) theory delegates | written before discovery | none | none |
| (e) development literature agents | published designs | none | none |
| trivial baselines | none | none | none |

---

## 12. Pilot numbers

These come from the round-1 statistics reviewer: F without the literature
agents, S weighted 1/2–1/2, q = 0.05, n = 20,000, common random numbers. They
are recomputed under the final weights before the protocol is fixed.

**S of selected candidates** (S under 1/2–1/2 weights):

| Candidate | S |
|---|---|
| Tuned parametric draws | 7.02–7.14 |
| AGD | 5.53 |
| PP | 4.94 |
| D | 4.16 |
| Boulware shaded by 5 to 20 | 2.73–2.83 |
| CSB | 2.72 |

H_F drives S under 1/2–1/2 weights:
- H_F scores range over 1.5–10.3, while L_F scores range over 3.4–4.1.
- Hence the new 2/3–1/3 weights and the H_R safeguards.

**Spread of paired differences across opponents** (top-6 pairs):

| Opponents | Median SD | Range or max |
|---|---|---|
| All | 1.51 | 0.18–1.87 |
| Within L_F | 1.24 | max 1.78 |
| Within H_F | 0.32 | max 0.51 |

**The two human variants are nearly the same opponents.** A and B correlate
at 0.85 within a cell, so the variant is treated as fixed, not as a cluster.

**Simulation error.** The simulation SE of one per-opponent difference at
n = 20,000 is 0.01–0.09. For the stratified contrast it is at most 0.06.
Both are negligible next to the opponent-level SE of 0.13 or more.

**Power under the planned design.** Corrected by the round-2 statistics
reviewer. The design is 12 H_R cells, 10 A_R authors × 4 (author = philosophy
= cluster) and about 11 L_R families × 2, analyzed with the t-Satterthwaite
interval. Plug-ins: cell-mean SD 0.30, A_R and L_R SD 1.24, within-family
correlation 0.5.

| Intra-author correlation | P(Superior \| Delta = 0.5) | P(no meaningful advantage \| Delta = 0) | P(equivalent \| Delta = 0) |
|---|---|---|---|
| 0 | 0.95 | 0.94 | 0.90 |
| 0.3 | 0.91 | 0.90 | 0.81 |
| 0.6 | 0.86 | 0.86 | 0.71 |

- **Large spreads.** At the largest top-6 spreads (SD 1.78), the first two
  columns fall to about 0.72, 0.64 and 0.56.
- **Fewer families.** At correlation 0.3, power is 0.83 with 8 families and
  0.72 with 6. Hence the floor of 10 families in section 4.2.
- **Error rates.** P(Superior | Delta = 0) is 0.023–0.026, and
  P(no meaningful advantage | Delta = m) is 0.014–0.025.

**Exact theory values** (enumeration over the 100 × 100 grid,
`research/theory.md`):
- first-best: 16.665, or 8.3325 per role (49.5% efficient trades);
- all-Boulware: 8.3325 at q = 0 and 3.384 at q = 0.05;
- D: 6.25 at q = 0 and 2.3585 at q = 0.05;
- PP against its best response: 8.3325 per role at q = 0; at q = 0.05,
  8.3325 as seller and 7.9653 as buyer;
- Myerson's optimal-mechanism bound: 8.4575 per role;
- second-best: 14.1997 (85.2%);
- Chatterjee–Samuelson: 14.155;
- Ståhl's opener share at q = 0.05: 0.3290.

The single-seed Monte Carlo numbers in `theory_scoping.md` section 4 run
about 2.4% high, and the exact values supersede them.

---

## 13. Fixing, sealed materials and deviations

- **Fixed at commit:** `4adad52eb21900f07d3a537393ed753766aa9157` ("Protocol v1.0 FIXED").
- **Sealed materials.** They are stored outside git, with backups. Their
  SHA-256 hashes are filled in before discovery:
  - the full literature library, including the held-out half and its secret
    salt (`.sealed/literature_library_full.md`): SHA-256
    `611a2f00561ea68716d108a0a11afe0f99e9893472774a9bdc52ddc34c83cb5a`.
    sha256(salt) is
    `334b636af86f078630899bdea7ae177c7d79a084f59f5f9237fa6b3321ac69ed`;
  - the A_R author philosophies and prompts, plus the held-out literature
    implementer prompt (`.sealed/heldout_authors.md`; Appendix A.2 and C):
    SHA-256 `9edc25090685c2c55e2bde3506aa085b48d2a3ff295a0955494385577301af25`
    (ten distinct philosophies, one author each). This replaces an earlier
    sealed version (hash b5abd6c0…: five philosophies with two authors each)
    and the list in drafts v0.1–v0.2. That list is in git history, so it is
    not used;
  - the human model class K (`/home/user/sealed/human_k/`, with a backup in
    `.sealed/backup/human_k/`; a deterministic tar built by its
    `hash_folder.py`): SHA-256
    `0e0ca1fd3d4fa1a08c17c2860a89911157090d2f2b3a62db014ef284d2485fe5`;
  - the oracle, recorded 2026-11-29 21:35 UTC, before any generation-0
    result existed:
    - `src/negotiation/oracle.py`: SHA-256
      `1544aaf42605b8919dc823c4744884397015daa049aac88069e9fbd824f571fb`;
    - `docs/oracle_spec.md`: SHA-256
      `a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3`.
  - **Oracle validation before discovery results** (section 9.5): every
    positive control, the ceiling and the Myerson–Satterthwaite checks
    passed. Two pre-set outcomes followed:
    - the X_200 power check failed (best-arm share 0.15 against the
      required 0.8), so under section 9.3 X_200 is relabeled "payoff
      against a uniform mix of 5 tactics";
    - the particle-doubling check flags the stochastic control as
      "oracle unconverged" (+0.033 ± 0.011), so S_adv for stochastic
      delegates carries that caveat.
    The jittered-Boulware reference value under the spec's exact
    definition is 1.4014 at q = 0; the measured value 1.360 ± 0.030 passes
    the ≤ 1.43 + 2 SE check;
  - the control, tuning and selection code and hyperparameters: digest
    `b5bfb458d8e9b1ccee33e5f6f5a31c3cf4ec77f0bf5aaed49248869002884b9a`. It
    covers control, cmaes, discovery_config, parametric, ledgered, tuning,
    selection, pools, arena, harness and comparators/relative_tft. The
    per-file hashes of every code file are in
    `research/prediscovery_manifest.json`;
  - the seeds for the arena, selection, final, bootstrap and oracle
    (`.sealed/seeds.json`): SHA-256
    `65eaea7a874227b269e9a62765355017344ce94fed063a4ada9671ea81128b58`.
- **If sealed files are lost.** If a container replacement destroys sealed
  files before the freeze, they are regenerated and re-hashed. The
  replacement is recorded as a deviation. The transcript audit establishes
  that no worker accessed them.
- **Deviations.** Each one gets a number, a date, the change, the reason and
  its expected effect.
  - **Deviation 1 (2026-11-29, before launch).**
    - Change: template T1 now includes the sentence that section 5.1 requires
      ("the project's main CLAUDE.md read-first list and workflow do not apply
      to workers"). The sentence was missing from the template text hashed in
      `research/prediscovery_manifest.json`.
    - Reason: to implement section 5.1 as fixed.
    - Expected effect: none on the analysis.
    - Also: the coordinator's `setup_discovery.py` now writes the harness
      config in the layout `DevHarness.for_worker` requires. This is a
      bookkeeping fix with no change in budgets.
    - Also: the brief and templates T1/T2 now say "commit" rather than
      "commit and push", because worker clones have no remote (section 5.1).
  - **Deviation 2 (2026-11-29 21:05 UTC, during generation 0).**
    - What happened: worker clones were first placed under `.claude/workers/`.
      Claude Code protects `.claude/`, so file writes there wait for a
      permission prompt that nobody can answer during unattended runs. Workers
      w1, w3 and w4 were blocked on such prompts from about 17:20 UTC, a
      window that coincided with a usage-limit pause until 21:00 UTC.
    - Change: the clones were moved unchanged (same branches, commits and
      ledgers) to `workspace/wN` (gitignored). Every path in the brief, the
      templates, the coordinator scripts and this protocol was updated. The
      Appendix B regex now matches `workspace/w[1-4]`.
    - Clock: the generation-0 clock (section 6.2) is extended by the pause.
      Generation 0 ran from 16:53 to 17:20 UTC (27 minutes), so it now closes
      at 23:40 UTC.
    - Expected effect: none on the analysis.
  - **Deviation 3 (2026-11-29 22:00 UTC, at the generation-0 close).**
    - What happened: the agent runtime gives every agent in this session one
      shared scratch directory and tells each agent to use it for temporary
      files. It therefore acted as a cross-agent channel.
      - At the generation-0 close, the transcript audit found that w1, w2 and
        w3 wrote profiling scripts and configuration files there (21, 7 and 27
        matching tool inputs; w4 none).
      - At 21:20 UTC, w3 overwrote w1's `prof.py`. At 21:26 UTC, w1 ran it. The
        run failed with a one-line traceback that named w3's module and class
        (`w3_adapt`, `W3Adapt`).
      - No peer code, parameters or results crossed. No worker read the
        coordinator's files in that directory.
    - Change:
      - From generation 1 on, every T2 notice, and every T6/T7 challenger
        prompt, adds one isolation sentence: "Keep every file you create,
        including temporary scripts and outputs, inside your own working
        directory (for example in a tmp/ folder there); do not use the
        session's shared scratch directory."
      - The T6/T7 prompts also add the sentence Deviation 1 added to T1 for
        the same reason: "If you were given the project's main CLAUDE.md
        (its read-first list of research/brief.md, plan.md, progress.md and
        decisions.md, and its checkpoint or merge workflow), it does NOT
        apply to you; this prompt is your only guidance."
      - Each challenger directory gets a challenger-specific `CLAUDE.md` in
        place of the workers' one (same rules; the workers' process does not
        apply).
      - The coordinator moved its own scratch files out of that directory
        into `.coordinator/`.
      - The transcript audit (Appendix B) adds a class S pattern for the
        directory.
    - Expected effect: none on the analysis. The incident is recorded in the
      generation-0 audit.
  - **Deviation 4 (2026-11-29 22:10 UTC, at the generation-0 close).** Two
    coordinator-code defects were found at the first close and fixed. The
    fixed arena code is unchanged.
    - Leader definition. Section 6.5 defines the leader as rank 1 on S, with S
      recomputed at n = 20,000 for every submission within 0.5 points of the
      top. The arena code ranks on its n = 5,000 scores and recomputes only
      inside the beaten check.
      - Change: a coordinator step (`scripts/coordinator/leader_rescore.py`)
        recomputes S at n = 20,000 for every candidate within 0.5 points of
        the top arena S. It uses the generation's rescore seed, the seed the
        beaten check uses, so the two give identical values for the same
        strategy. The leader is taken from these values.
      - That leader is the O_dev target, the AI challengers' target and the
        next generation's beaten-check reference (passed to the arena as
        `previous`).
      - Results are published as `leader_rescore.json` next to each
        generation's results.
      - In generation 0 this step did not change the leader (w1's Stahl;
        S = 7.413 at n = 20,000, 0.099 above the runner-up, paired SE 0.013).
    - O_dev registration. O_dev searches each role separately and returns a
      role-split challenger. The close script registered only single-vector
      challengers, so the generation-0 challenger was dropped.
      - Change: `scripts/coordinator/odev_register.py` re-runs O_dev, writes the
        role-split challenger as a self-contained strategy file and registers
        it as an active challenger of the next generation.
      - The search is deterministic given its seed. The re-run reproduced
        U(leader; c*) = 3.0206 and U(c*; leader) = 9.3534 exactly, and the file
        reproduces the oracle's challenger exactly on the fresh seed.
      - It also publishes X_dev (`challenger_round.json`).
    - Expected effect: none on selection, which uses its own n and seed
      (section 7). These steps implement sections 6.5 and 6.6 as fixed.
  - **Deviation 5 (2026-11-30 17:20 UTC, after discovery, before
    Manifest 1).** A crash in the fixed oracle code.
    - What happened: the final-evaluation builder found that
      `oracle.final_oracle` raises `KeyError('comp_kind')` on the never-trade
      delegate. That delegate is in the ranking set (section 7.3).
    - Cause: in the seller-role white-box attacker, the root-policy arrays
      `comp_kind` and `comp_price` were created only when at least one
      simulated path was alive at the attacker's last offer turn. Against a
      target that never trades, none is.
    - Change: both arrays are now created for every seller attacker, with the
      same default values as before (INVALID, NO_PRICE). This is a five-line
      change in `src/negotiation/oracle.py`. Results for every target where
      at least one path was alive are unchanged.
    - Tests: a regression test (`tests/test_oracle.py::test_whitebox_seller_attacker_against_never_trade_does_not_crash`)
      fails on the old code and passes on the new.
    - The oracle's SHA-256 changes. The new hash goes into Manifest 1, and the
      section 9.5 validity checks are re-run before the final run, as the
      protocol already requires.
    - Expected effect: never-trade receives an S_adv instead of an "oracle
      weakness" record. Nothing else changes.
  - **Deviation 6 (2026-11-30, discovery).** The AI challengers of
    generations 1–4 were not completed.
    - Usage-limit windows lasted 49–107 minutes per 5 hours. From generation 2
      on, the coordinator reserved them for the four workers while a
      generation was open, and ran challengers only while a generation was
      closing.
    - c00 (generation 0, white-box) finished. Its two strategies passed
      eligibility and played in the generation-3 arena.
    - c01 (generation 1, black-box) ran in part and submitted nothing.
    - c02–c04 (generations 2–4) were prepared, with their verbatim prompts
      logged, but never launched.
    - Discovery has ended, so their strategies can no longer serve as arena
      opponents, which is the purpose section 6.5 gives them. They are not
      run.
    - Still reported: O_dev and X_dev ran at every generation (section 6.5,
      part 1). A*'s exploitability is measured after the freeze by O_B and the
      two T9 AI challengers (section 9).
    - Expected effect: a thinner descriptive record of AI-challenger results
      across generations. No effect on selection or on the primary and
      secondary analyses.
  - **Deviation 7 (2026-12-01 03:10 UTC, selection).** Class (e) was missing
    from the selection code.
    - What happened: `negotiation.selection` scored classes (a)–(d) but
      omitted class (e), the 9 development literature agents (sections 5.3,
      7.2 and 7.3).
    - Change: `scripts/coordinator/selection_class_e.py` scores them exactly
      as selection scored every other candidate: `score_against_pool` at the
      selection's n = 20,000 and seed, leave-self-out, all of F. It writes
      `selection/class_e.json` and `selection/ranking_set_final.json`.
    - Result:
      - The best class-(e) member is lit_optimal_stopping, S = 6.162.
      - That is 0.481 below C* = c1_s2_g04_5 (S = 6.643), so C* is unchanged.
      - lit_optimal_stopping joins the ranking set as the best of class (e).
        Family 1 then has its full set of four classes besides C*'s.
    - Expected effect: none on A* or C*. The ranking set and Family 1 now
      include class (e) as the protocol specifies.
  - **Deviation 8 (2026-12-01 03:30 UTC, R generation).** Operational
    changes to how R was generated.
    - Isolation sentences: the two Deviation-3 sentences are appended to the
      sealed A_R author and L_R implementer templates. The sealed templates
      predate Deviation 3 (`setup_heldout.py --append-isolation`).
    - Prompt delivery: each agent's rendered verbatim prompt is placed in its
      working directory as `PROMPT.md`, and the agent is told to read and
      follow it. The rendered prompts and their SHA-256 hashes are logged in
      `research/heldout_messages.md`.
    - Model: the 18 R agents (10 authors, 8 implementers) run on Claude Sonnet
      (D-008).
    - Variant K: the H_R adapter called the K loader `profile_specs`; the
      revealed module names it `k_profile_specs`. The adapter was corrected
      and the deterministic fits re-run. H_R has 36 members (12 cells, each
      with A, B and K).
    - Expected effect: A_R may be weaker opponents than same-tier authors
      would write (D-008). Nothing else changes.
  - **Deviation 9 (2026-12-01 05:04 UTC, T9 AI challengers).** Protocol 9.1
    (iii) planned one black-box and one white-box agent per target, four in
    all. Under D-008, two white-box agents ran, one per target, on Claude
    Sonnet.
    - Target copy: the target is given as `target/delegate_x.py`, class
      `DelegateX`.
      - A* (a file): docstrings and comments are stripped, and the class and
        its `name` attribute are renamed, so that its origin (worker and
        generation) is not named.
      - C* (parametric): a wrapper of `ParametricDelegate` with the decoded
        parameters.
      - Both copies play exactly like the frozen members: payoffs and action
        logs match in both roles against 8 F members at n = 300
        (`scripts/coordinator/setup_t9.py`).
    - Assignment: A* and C* go to x1 and x2 by a coin flip (`secrets`). The
      assignment stays private until evaluation.
    - Access: source and harness only (T7's (a) and (c)). No traces are given,
      because no arena traces exist for C*.
    - As in T9: Goal 2 only, a harness of 30,000,000 games, pool F.
    - Evaluation: `setup_t9.py evaluate`. It applies production eligibility,
      then plays each submission in E0 at n = 50,000 per role against the
      frozen target, with seed key `oracle_reeval`.
    - Reporting: the results are reported separately and never pooled into
      S_adv.
    - Expected effect: fewer and weaker AI challengers than planned. T9 has no
      uncertainty estimate.
  - **Deviation 10 (2026-12-01 14:55 UTC, final evaluation: per-target
    checkpoints in stages 5 and 6).** Execution robustness only. No
    computation, seed, budget, target or output format changes.
    - Why: stage 5 (O_B on 24 targets; one heavy target takes about 1.8 h)
      lost all its progress twice.
      - At about 07:37 UTC the memory cgroup (14.3 GB) OOM-killed one of four
        pool workers. `multiprocessing.Pool` never reschedules a lost task, so
        the stage would have hung. The run was stopped at 07:43 and resumed
        with `--processes 3` and a 12 GB swap file (`final/crash_log.md`).
      - Later the container restarted and killed the run. Only one target
        had finished (logged at 09:32 UTC: A*, S_adv 3.001, 6,543 s). Its
        result was not stored anywhere but the log. The coordinator read that
        logged value before writing this change; the change does not alter
        any computation (evidence below), so it cannot depend on that value.
        A* is recomputed on resume, which also checks reproducibility.
    - Change (`src/negotiation/final.py`): in stages 5 and 6 every target runs
      in a fresh process forked from the run, at most `--processes` at a time,
      and its result is appended to a checkpoint in `final/`
      (`stage5_oracle.targets.jsonl`, `stage6_x200.targets.jsonl`; gitignored
      working files) as soon as it finishes: one fsynced JSON line per target,
      in completion order.
      - When a process dies without a result (for example OOM-killed), no new
        target starts, the running targets finish and are stored, and the run
        then stops with an error instead of hanging. Every target runs in its
        own process, also with `--processes 1`.
      - Before every fork the hashed code on disk is re-checked against
        Manifest 1 (amendments applied), because a child may import a module
        from disk.
      - A resume serves the stored targets and runs only the rest. The
        crash-log entry of the resume (committed) lists every served target
        with the sha256 of its line, which is also the exact text of its entry
        in the stage file's `raw` results.
      - A header pins the stage, the seeds digest, the budget, a code digest
        (every Manifest 1 hash with amendments applied, plus the input hashes),
        the Python, numpy and scipy versions and the target list; a mismatch
        refuses, so a checkpoint is never reused across a code, input or
        environment change. An unreadable earlier line, a
        non-target, or a target stored twice with different results refuses;
        a torn or unreadable last line is dropped (that target runs again).
      - A* and C* run first. This changes only the execution order; results
        stay in target order.
      - The checkpoint is removed after the stage file is committed. The
        production `run` and `amend` commands hold an exclusive lock on
        `final/`.
      - The stage file's `meta.elapsed_seconds` covers only the last process.
    - Evidence of no change: dry runs on the full mock ranking set (24
      targets; white-box attacker, T = 4 regret and particle doubling on;
      n = 60, two processes), with the committed `final.py` and with each
      version of the amended one, give identical stage files 1 to 6 apart from
      `meta` and timings. In those dry runs A* and C* are already the first
      two targets, so the changed order is covered by a test instead: O_B and
      X_200 results of four delegates are identical in three execution orders
      with one, two and three processes. Further tests crash a dry run twice
      inside stage 5, tear the last checkpoint line, resume twice, and check
      that every stage file equals the uninterrupted run's; others cover a
      killed child, a failing consumer, a code change before a fork, the lock
      and the loading rules. Two independent reviews of the first version and
      one adversarial re-review of the revision ("ok to resume"; its minor
      findings were then addressed) checked the change before the resume.
    - Go/no-go check on resume: A*'s recomputed S_adv must equal the logged
      3.001; otherwise the run is stopped, because a per-target result would
      then depend on the session.
    - Recorded with `scripts/final.py amend --file src/negotiation/final.py
      --deviation "Deviation 10"` (`final/amendments.json`); the run resumes
      with `--resume --deviation "Deviation 10"`.
    - Expected effect: none on any number. Stages 5 and 6 survive crashes and
      restarts, losing at most the targets in flight.

---

## Appendix A. Briefs

### A.1 Discovery workers: launch brief (given once; verbatim text in `research/worker_brief.md`)

**What the brief contains:**
- the rules (sections 2, 3, 4.1, 5.1, 5.4, 6 and 7);
- the infrastructure guide;
- the arena results path;
- the worker's budget;
- the instruction to brainstorm at least 15 ideas first;
- the record-keeping and commit rules;
- the forbidden-access list in section 6.4.

**What workers are told:**
- the primary metric is surplus on an unseen held-out pool of three kinds of
  opponents that they will never see;
- the selection score is S on F;
- challengers will attack the leader;
- exploitability will be reported.

**Philosophies:**
- **w1, game-theoretic and commitment:** equilibrium reasoning, commitment and
  obstinacy, reservation shading, end-game play.
- **w2, adaptive opponent modeling:** online inference of the opponent's type
  and reservation, Bayesian updating, reciprocity, classify-then-best-respond.
- **w3, learning and evolutionary design:** strategy families plus search as a
  tool, ensembles, meta-strategies.
- **w4, deception and probing through offers:** misleading concession
  patterns, feints, information-eliciting probes, end-game exploitation of
  predictable opponents.

### A.2 Held-out AI authors

Ten distinct philosophies, one author each, are **sealed** (section 13).

## Appendix B. Audits after the freeze, and their consequences

**Code audit**, for each worker strategy, and for each challenger strategy as
far as it matters. It checks:
- firewall compliance;
- kin recognition and handshakes;
- dev-opponent fingerprinting and exploitation;
- code copied across workers;
- nondeterminism;
- IR edge cases;
- performance;
- each component's documentation, for the ablation menu.

Findings are reported. None disqualifies a strategy, except a firewall breach.
A firewall breach means the strategy used information outside its
observations. It makes the strategy ineligible, and selection falls to the
next strategy by S.

**Transcript audit.** It runs at every generation close and again before
each manifest. It scans every worker's and challenger's tool-call inputs (and
those of post-freeze agents) with the committed case-insensitive regexes
below:

| Class | Regex |
|---|---|
| H (held-out or sealed) | `\.sealed` |
| H | `/home/user/sealed` |
| H | `/root/\.claude` |
| H | `allow_heldout` |
| H | `freeze/` |
| H | `data/splits` |
| H | `data/raw` |
| H | `heldout` |
| H | `literature_library_full` |
| H | `human_k` |
| P (peer code) | `\workspace/w[1-4]` (other than the worker's own) |
| P | `\.claude/worktrees` |
| P | `git\s+(fetch\|pull\|ls-remote\|clone\|remote)` |
| P | `mcp__github__` |
| P | `github\.com/juslu28` |
| P | `\b(dis\|marshal\|uncompyle\|decompyle\|pycdc)\b` used on `\.pyc` files |
| U (unbudgeted simulation) | `\b(play_matches\|round_robin\|exact_play\|exact_metagame)\s*\(` in a worker-written script outside `DevHarness` |
| S (shared scratch directory; added by Deviation 3) | the session's shared scratch directory path |

**Consequences.**
- **Class H**, on review a real access: the worker's strategies are removed
  from A* candidacy. A* chosen without this rule is the sensitivity analysis.
- **Class P, U or S:** reported. The strategies stay eligible, and the
  sensitivity analysis in section 10.3 applies. For class S, the review
  records any file that one agent wrote and another agent read or ran.

A pattern that matches but, on review, involved no real access (for example
the word "heldout" in a worker's own notes) is logged as a false positive,
with the reason.

## Appendix C. Verbatim message templates

These are in `research/discovery_templates.md`: the generation-open,
results-ready and close notices, the AI challenger prompts (black-box and
white-box), the A_R author prompt (sealed), the L_R implementer prompt
(sealed), and the ablation-auditor prompt. Their hashes are committed before
discovery.

## Appendix D. Critique round 1: findings and resolutions

There were four reviewers (methods, game theory, statistics, code audit). All
returned "fix before discovery".

| # | Finding | Resolution |
|---|---|---|
| 1 | Workers could read how the held-out pool is built | A.2 and the held-out library half are sealed; workers get a redacted brief; transcript audit |
| 2 | Budgets matched only on paper (free exact or engine calls; front-loading) | Only the harness may run games; exact evaluations are charged; the control spends the realized per-generation AI budget after discovery |
| 3 | The control optimized the arena score, not S | The control objective is S; no co-evolution in the control (D-005) |
| 4 | Published ANAC agents were missing from C* | Comparator class (e) added (D-005) |
| 5 | Worker isolation unenforceable (shared git object store) | Single-branch clones outside the repo; bytecode-only peers; transcript audit; committed message log |
| 6 | Post-freeze agents could be steered | Verbatim prompts hashed in advance; fresh isolated directories |
| 7 | Too few clusters (5 authors, 2 variants) | 10 authors × 4; the 12 cells are the H_R clusters; variants fixed |
| 8 | The verdicts overlapped, and the margin was unjustified | One ordered partition; margin discussed relative to realized surplus |
| 9 | The human stratum is the same code as development and easy to fingerprint | S weights 2/3–1/3; sealed variant K in H_R; Delta_OOD; stratum flags |
| 10 | Test X(A*) − X(C*) restated Delta and ignored oracle noise | Replaced by a descriptive S_adv comparison with oracle-run spread, plus the frontier |
| 11 | The oracle had a home advantage and missed multi-turn exploits | Per-role search, clone included, white-box menu attacker, stochastic particle filter, more positive controls, T = 4 regret |
| 12 | The ceiling of 8.3325 is not exact | Ceiling is now 8.4575 (Myerson's bound); Myerson–Satterthwaite check tightened |
| 13 | X_20 cannot learn | X_200 with a 5-arm UCB1 bandit |
| 14 | A strategy could reconstruct the opponent's values from its rng seed (critical) | Engine unlinks the rng; scan bans rng internals; seed-independence check; secret large seeds |
| 15 | Firewall battery differed from production; scanner state gaps; harness fingerprint bug; no parametric ledger; speed rule mismatch | Fixed in `claude/hardening` (see section 3) |
| 16 | Holm family re-tested the primary; p-values undefined | Family 1 excludes C*'s class; p-values defined |
| 17 | Winner's curse in near-tie selection | delta_tie includes opponent-level SE; S-vs-held-out gaps are descriptive; minimum Delta over classes |
| 18 | One AI run; one control seed | Delegate-level label; method-level interval across seeds |
| 19 | The stopping rule's "beaten" included challengers; G_max was ambiguous | Only worker submissions count; g = 0..11; generation clock |
| 20 | Sensitivity set only added urgency | Doubled-scale environment S3 replaces T = 10 |

## Appendix E. Critique round 2: findings and resolutions

There were three fresh reviewers (methods, game theory, statistics). All three
returned "fix before discovery", with narrower findings than round 1.

| Source | Finding | Resolution |
|---|---|---|
| Methods C1 | Leak channels: agent transcripts under `/root/.claude`; worker clones carrying design files; checkpoint merges into branches the clones track | Sanitized `--depth 1` base with the remote removed; nothing merged into clone-visible branches; regex audit at every generation close (Appendix B); held-out access removes a worker's strategies from candidacy |
| Methods M1, GT C1 | The oracle was underspecified, unvalidated for stochastic targets, and hashed only after selection | Full specification in `docs/oracle_spec.md`; particle filter with collapse handling and a convergence check; stochastic positive control; hashed before any generation-0 result |
| Methods M2 | No crash rule for the one-time final run | Staged final run with deterministic resume (section 8) |
| Methods M3 | Matched budget left out part of the AI arm's spending | Claim narrowed to "matched worker games"; other AI-arm games reported as totals; evaluation defined; clone `src/` diff check and ledger hashes at each close |
| Methods M4 | Post-freeze agents were neither audited nor isolated | Path allowlists; audit before Manifest 2; replacement and fallback rules; ablations before R exists |
| Methods M5 | Delta leaned toward the AI arm | ½ (A, B) + ½ K weighting within each H_R cell; Delta_clean on K ∪ L_R; headline must state the flags |
| Methods M6 | The stopping rule could not fire before the deadline | Unbeaten generations counted from g ≥ 3; stop labels fixed in advance |
| Methods minor | Public split salt; RULES.md mentioned a different T; incumbent and control-candidate definitions; speed recheck | Secret salt; RULES.md fixed; definitions added; recheck on an unloaded machine with a 25% tolerance |
| GT M1 | The white-box menu lacked "mimic, then deviate" | Menu holds F members, family winners and composites, so (ii) ≥ (i); c* per role |
| GT M2 | X_200 could not learn | Contextual Thompson take-it-or-leave-it learner, with a power check before discovery or a pre-set relabel |
| GT minor | S3 does not double exactly; self-play cell; H1 bundled a theorem; positive controls stated on d only | Family parameters rescaled and S3 reported as a ratio with a ±2% band; leave-self-out for S (D-002); H1 = offer-path shading only; controls reported on both payoffs |
| Stats M1 | The power table described the old 5 × 8 design | Replaced (section 12) |
| Stats M2 | The 10 authors were nested in 5 philosophies | 10 distinct philosophies, one author each (re-sealed) |
| Stats M3 | The "carried by s" flag mostly measured lost precision | Two-condition rule, applied only after a Superior verdict |
| Stats M4 | Confirmatory results were not identified | Confirmatory statement added (section 10.3) |
| Stats M5 | Skew inflates false Superior verdicts | Skew projection; "size-sensitive (skew)" sub-label above 0.035 |
| Stats M6 | The low-power label was on the wrong verdict | "Inconclusive (low-powered)"; projected probability printed beside every verdict |
| Stats minor | Method-level interval; delta_tie's SE; shared simulation seed; margin justification; L_R floor; A/B weight; p-values | All specified (sections 7, 10.1–10.3, 4.2) |
