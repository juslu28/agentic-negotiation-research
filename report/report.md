---
title: "Can AI-Invented Haggling Delegates Beat Automated Search? A Case Study with Held-Out Opponents"
subtitle: "Agentic Negotiation Research: paper draft (results pending)"
date: "Draft of 2026-12-01. Results sections are placeholders until the one-time final evaluation finishes."
bibliography: ../research/references.bib
link-citations: true
---

::: {.status}
**Draft status.** Everything except the Results section is written. Text in the form `[[RESULT: ...]]` marks a number or verdict that will come from the one-time final evaluation (`final/stage1_primary.json` to `final/stage6_x200.json`, `final/results.json`, `final/summary.md`). No number in this draft is invented: every number is taken from a committed file, named in a footnote. Where a number comes from a development-pool score (pool F), it is labeled as such. It is not a test result.
:::

## Abstract {-}

Does an AI-designed haggling delegate serve its user better than the best delegate available without AI designers, against opponents no designer has seen? In single-item private-value price bargaining, four AI research workers (Claude Opus) co-evolved code delegates for five generations. The non-AI comparators were a matched-budget automated search (CMA-ES over a 26-parameter family, five seeds), tuned baselines, theory-derived delegates and published agents. The AI winner (A\*) and the strongest non-AI comparator (C\*) were chosen by one pre-specified rule on development data, frozen with file hashes, and evaluated once against held-out opponents: human-calibrated profiles (models fitted to CraigslistBargain, not people), unseen AI-written strategies from ten isolated authors, and held-out literature agents. A fixed-budget oracle then built challengers to exploit each frozen delegate. On the development pool A\* scored 7.75 price points per game and C\* 6.64, but the workers could study that pool. `[[RESULT: one sentence with Delta(A*, C*), its 95% interval and the decision label, from final/results.json fields primary.estimate, primary.ci, verdict.label_with_power]]` `[[RESULT: one sentence on exploitability, S_adv(A*) and S_adv(C*), from final/results.json field S_adv]]` The study is a case study of one AI discovery run, which stopped at a deadline after five generations, and it records every deviation from its protocol.

## 1. Introduction

A delegate is a program that haggles on a user's behalf. If delegates are written by AI systems, a natural question is whether AI designers can invent bargaining behavior that beats what automated search and textbook theory already provide, and whether that behavior survives opponents it was not built against. Two things make this harder to answer than it looks. First, a tournament winner is only a winner relative to its field: in the Automated Negotiating Agents Competition, the agent that won the qualifying round was not the one that won the final, and the most robust agent need not win [@baarslag2013evaluating]. Second, bargaining is general-sum. A delegate that refuses all deals cannot be exploited and earns nothing, so "hard to exploit" means little unless it is read next to how much surplus the delegate actually earns.

This paper reports one pre-specified study built around a single question:

> *When AI research agents co-evolve haggling delegates in a tournament, does the delegate they select earn its user more surplus against opponents that no designer has seen than the best delegate available without AI designers at the same evaluation budget, and how much of that surplus survives when challengers are built to exploit it?*

The delegates are code, so every game is cheap and exactly repeatable, and no language model is called inside any simulation (the budget is zero; natural-language renderings are demonstration material only). Both arms are selected by the same rule on the same development data, the winners are frozen before the held-out opponents exist, and the held-out evaluation runs once in a guarded program. Uncertainty is reported across held-out opponents, not only across simulated games.

**Contributions.**

1. A pre-specified protocol (version 1.0, fixed before discovery, after two rounds of independent critique) for comparing AI-designed code delegates with a matched-budget search, tuned baselines, theory delegates and published agents, with a primary contrast, an equivalence margin and an exploitability oracle (Section 5).
2. An exact theory benchmark for the environment, including the Myerson-Satterthwaite bound and the delegates it implies (Section 3).
3. A complete account of the AI discovery process, including the failures, incidents and deviations that happened along the way (Section 6 and Appendix A).
4. The held-out results `[[RESULT: one line summarizing the primary verdict once final/results.json exists]]` (Section 7).

**What this study is not.** There is one AI discovery run, so the AI arm's run-to-run variation cannot be estimated, and the primary contrast concerns two realized delegates. The human-calibrated opponents are synthetic models fitted to role-play chats, not people. We make no claim that the method is new beyond the narrow statement in Section 2.6.

## 2. Background

### 2.1 Automated negotiation agents

Standard negotiation tactics set each offer as a function of time or the opponent's behavior; one exponent separates *Boulware* agents, which hold firm until the deadline, from *Conceders* [@faratin1998negotiation]. Recombining competition-agent components beat the originals [@baarslag2014decoupling], and genetic search over tactics is old [@matos1998determining]. The Automated Negotiating Agents Competition concluded that no strategy beats all others everywhere and that "it does not pay to be too nice" [@baarslag2015anac; @jonker2017anac]. Automated algorithm configuration of one parameterized agent beat every past competitor [@renting2020automated], which is why the non-AI control here is a serious, matched-budget search.

### 2.2 Bargaining theory

With complete information, alternating offers have a unique equilibrium with immediate agreement [@rubinstein1982perfect]; with a finite horizon and no discounting the last proposer takes almost everything [@stahl1972bargaining]. With private values no incentive-compatible, individually rational, budget-balanced mechanism is always efficient [@myerson1983efficient]; the Chatterjee-Samuelson linear equilibrium is near the second best [@chatterjee1983bargaining], but the same game has far worse equilibria, including no trade [@leininger1989equilibria]. Commitment can help [@schelling1956essay; @fershtman1991observable] but incompatible commitments cause disagreement [@crawford1982theory], and obstinate types turn bargaining into a war of attrition [@abreu2000bargaining; @compte2002role; @ellingsen1997evolution]. Its gain is capped: against a best responder no committed seller beats the optimal posted price [@riley1983optimal].

### 2.3 Evaluating strategies in populations

Round-robin scores depend on the field [@axelrod1980effective; @axelrod1981evolution], and search can win the pool it trained on [@harper2017reinforcement]. A pure evolutionarily stable strategy need not exist [@maynardsmith1973logic; @taylor1978evolutionary; @boyd1987no]. Empirical game analysis [@wellman2006methods; @wellman2025empirical], Nash averaging and alpha-Rank [@balduzzi2018reevaluating; @omidshafiei2019alpharank] rate agents in a simulated meta-game, and real games often cycle among mid-ranked strategies [@czarnecki2020spinning]. Best-response oracles [@mcmahan2003planning; @lanctot2017unified; @marris2021multiagent] give only a lower bound on exploitability that depends on the oracle's strength [@timbers2022approximate]; we treat our exploitability numbers as lower bounds.

### 2.4 AI systems that write code under selection

LLM-guided program search pairs a model that proposes programs with an automatic evaluator [@romeraparedes2024mathematical; @novikov2025alphaevolve]. In adversarial games the evaluator is a changing population: Code-Space Response Oracles have a model write best responses as code, tested on zero-sum games [@hennes2026codespace]; Digital Red Queen reports increasing generality against held-out human programs (a preprint) [@kumar2026digital]; coding agents revise codebases between tournament rounds [@yang2026codeclash; @li2026beyond]. General-sum work is thinner [@willis2025will; @sistla2025evaluating; @zhang2026evolving; @gemp2024steering].

### 2.5 LLM negotiators and human haggling data

Prompted LLM negotiators benefit from separating strategy from language [@vaccaro2025advancing; @xia2024measuring], are exploitable by opponents trained to maximize their own profit [@wang2026profit; @smithline2025measuring], and strike unbalanced deals for their users [@zhu2025automated; @bansal2025magentic; @qian2025strategic; @bergemann2026training; @deavilaarmenta2026before]. CraigslistBargain has 6,682 human buyer-seller chats [@he2018decoupling]. eBay Best Offer data [@backus2020sequential] would be a real-money check, but the host refuses automated downloads, so we did not use them [@nber_bestoffer]. Many of these works are preprints.

### 2.6 What is and is not new

Each ingredient has precedent (Sections 2.1 to 2.5): LLM-written code under tournament selection with held-out opponents, LLM-written strategies in general-sum games, profit-driven challengers, empirical game analysis of negotiation agents and strong parameter-search baselines. General-sum alone does not set this study apart. To our knowledge, after a dozen targeted searches in 2023 to 2026 (`research/literature.md`, section 7), no study combines (i) AI-written code delegates co-evolved for bilateral private-value price bargaining, (ii) a frozen winner tested once against held-out pools under a pre-specified protocol, (iii) post-freeze best-response challengers that measure exploitability from the user's side, and (iv) a matched-budget multi-seed non-AI search control with theory delegates. Searches cannot prove absence and the field moves monthly, so this is a statement about our searches. It is not a priority claim, and it should be re-checked before publication.

## 3. Theory: what the environment allows

The primary environment E0 is defined in Section 5.1. All numbers in this section are exact expectations over the 100 x 100 value grid, computed by enumeration through the reference engine (breakdown weights 0.95 per rejection), and agree with engine Monte Carlo within three standard errors.^[`research/theory.md` and `research/theory_tables.md`; protocol section 12 for the exact values. Payoffs are in price points per game, and "per role" averages the seller and buyer roles.]

**Benchmarks.** The first-best surplus is 16.665 per game (8.3325 per role), with 49.5% of pairs trading. By the Myerson-Satterthwaite argument the second-best surplus is 14.1997, 85.2% of first best, and the Chatterjee-Samuelson linear equilibrium reaches 14.155. A symmetric code profile whose self-play efficiency exceeds 85.2% is therefore not an equilibrium. With complete information and q = 0.05 the opener's share would be 0.329, so the buyer, who moves last, has the mover advantage; every comparison therefore averages the two roles.

**A ceiling on exploitability.** A challenger who knows d's code and best-responds turns d into a direct mechanism, so Myerson's optimal-mechanism bound caps d's surplus against any adapted challenger at 8.4575 per role on this grid (8.3325 for deterministic delegates at q = 0), which the optimal posted price (PP) attains at q = 0.

**The toughness dilemma.** Toughness wins each match but destroys surplus when both sides are tough. At q = 0.05, Boulware is the unique evolutionarily stable strategy among Boulware, Linear and Conceder, yet an all-Boulware population earns 3.38 per game against 6.93 for all-Conceder. Among the 13 baselines the last-offer take-it-or-leave-it delegate D is the only pure evolutionarily stable strategy, yet its all-D population earns 2.36.

**Four theory delegates,** written before discovery: D (a Bayes-Nash equilibrium at q = 0, 6.25 per role in self-play); PP, the optimal posted price (8.149 against its best response at q = 0.05); CSB, a Boulware curve shaded to the Chatterjee-Samuelson value; and AGD, an obstinacy detector after Abreu and Gul. No theory delegate tops the baseline round robin, and the exact values double as oracle tests (Section 5.6).

**Final-response dominance.** Against any fixed opponent, accepting every individually rational offer at the final response weakly dominates any committed threshold; commitment pays only against opponents that condition on the delegate's code.

**Why exploitability is measured from the user's side.** A challenger's gain and the Nash gap measure the opponent's success. A delegate that never trades has zero of both. We therefore define X(d) = U(d; R) - S_adv(d), the surplus the user loses when the opponent adapts to d's code, and report it with the level U(d; R). Never-trade has X = 0, which is exactly why X is never used alone.

## 4. Data: human-calibrated opponents are models, not people

Human data enter the study in one way: as parameters of opponent models, and as a validity check. They are not played against, and no human subject took part.

**Source.** CraigslistBargain [@he2018decoupling]: 6,682 role-play buyer-seller chats on Mechanical Turk, covering 4,072 scenarios and 1,402 posts. It carries no stated license, so the raw files are kept out of the repository and re-created by script, with SHA-256 checks. Only aggregates, fitted parameters and post identifiers are committed. Our import reproduces the published descriptives exactly (74.9% of chats end in a deal; median buyer first offer 0.70 of the listing price; median closing price 0.84).^[`research/data_audit.md`, section 5; `data/aggregates/craigslist_import_check.json`.]

**Split.** The unit is the post. A post is DEV if the first 64 bits of SHA-256(salt + post id) are below one half, else HELDOUT. The rule was committed before the assignment was computed. This gave 714 DEV posts (3,389 dialogues) and 688 HELDOUT posts (3,293 dialogues). A guard blocks the held-out data until the freeze manifest exists; only partition sizes and the full-corpus import check touched it before the freeze, and all fitting used DEV only.

**The mapping is an assumption.** CraigslistBargain has no reservation prices, and its chats are free text, whereas the environment has binding private values and strictly alternating offers. A set of disclosed assumptions (A1 to A10 in the data audit) maps observable dynamics (ratios to the seller's opening, fractions of the gap, round counts) into model behavior, with the delegate's own value acting only as a hard limit. Two mappings, A and B, bracket the unidentified surplus split: in human-versus-human play A favors sellers and B favors buyers. A third, structurally different class (variant K) is an empirical conditional-action model with a third mapping, designed and validated on DEV by an agent outside git, and sealed until the freeze.

**Profiles and validation.** There are 12 cells (six item categories by a low or high buyer-target band), each fitted with shrinkage toward a pooled fit. Five-fold cross-validation grouped by post reproduced the held-out-fold statistics of the pooled model closely. The deal rate was 0.928 in the model against 0.918 observed, the buyer-opening quartiles were 0.593, 0.714 and 0.856 against 0.588, 0.715 and 0.858, and the median final price over the opening was 0.853 against 0.859.^[`research/data_audit.md`, section 8; `data/aggregates/human_model_cv.json`. Fold SD of the deal rate is 0.017.] This validates the model of the chat, not the model as an economic agent.

**Limits.** The chats are role play with no money at stake. The level of the seller's opening is not identified and drives the seller's advantage. Posts are grouped, but participants are not identified, so leakage through shared workers cannot be ruled out. The coordinator saw full-corpus descriptive aggregates during scoping, before the split. The 12 profiles are distinct opponents but not 12 independent human populations. **All human-calibrated opponents in this paper are synthetic stand-ins for humans.**

## 5. Environment and protocol

### 5.1 The game

The primary environment E0 has T = 20 alternating offers, the seller opening, and the buyer making the last offer at turn 19, followed by the seller's final response (accept or walk). Buyer value v and seller cost c are drawn independently and uniformly on {0.5, ..., 99.5}, and prices are integers from 0 to 100. After each rejection that is a counter-offer, talks break down with probability q = 0.05. There is one game per match, cheap-talk claims are disabled, and every delegate plays both roles equally often. Payoffs are v - p for the buyer and p - c for the seller on a deal at price p, and zero for both without a deal. They are reported in price points, with no money value attached.

Claims are disabled because in a one-shot game they can never be verified, so theory predicts babble; they would add design freedom, an uncalibrated human response and a same-author recognition channel (D-003). The single game keeps the human calibration and theory instruments valid, and repeated encounters enter through the exploitability measure. Sensitivity environments were fixed in advance: S1 (q = 0), S2 (q = 0.10) and S3 (prices 0 to 200, to catch hard-coded constants).

**Observations.** A delegate sees only the public parameters, its own role and private value, and the offers exchanged in the current game. It never sees the opponent's value, identity or the match seed. An automated firewall enforces this before every submission: a static scan, an opponent-value independence replay, seed independence, validity and individual rationality (no invalid action, no deal at a loss), determinism, a clean-subprocess check and a speed limit.

### 5.2 Opponent pools

| Pool | Role | Contents | Clusters |
|---|---|---|---|
| F (development) | visible to discovery workers; selection score S | L_F, weight 2/3: 9 distinct baselines, 4 theory delegates, 9 development literature agents (22 in all). H_F, weight 1/3: 12 human-calibrated cells under mappings A and B (24 in all) | each L_F member; each H_F cell |
| R (held-out) | final evaluation only; strata weighted 1/3 each | H_R: the same 12 cells refitted on HELDOUT posts, under A, B and K (36 in all). A_R: 10 isolated AI authors, 4 strategies each (40 designed). L_R: 8 held-out literature families, 2 instances each (16 designed) | H_R: 12 cells; A_R: 10 authors; L_R: 8 families |

: Opponent pools as designed in protocol sections 4.1 and 4.2. `[[RESULT: realized R membership and any dropped members from heldout/manifest_r.json and heldout/H_R/members.json]]`

The selection score is S(d) = U(d; F), the mean over opponents of d's role-averaged surplus, with leave-self-out for any opponent behaviorally identical to d. Self-play and same-author cells never count. The human stratum is one of three in R, so S weights H_F at 1/3. The ten A_R authors, each with a distinct sealed philosophy, work after the freeze in fresh directories from a verbatim pre-hashed prompt, with access only to the rules and the nine baselines. The literature library has 17 families adapted to single-issue haggling, split by a secret-salted hash into nine developed and eight sealed families that isolated agents implement after the freeze. With eight held-out families, projected power for that stratum is lower than planned (0.83 against 0.91 at 11 families, at intra-author correlation 0.3).

### 5.3 Arms and budgets

**AI arm.** Four workers (Claude Opus) each started with a pre-assigned philosophy: w1, game-theoretic and commitment; w2, adaptive opponent modeling; w3, learning and evolutionary design; w4, deception and probing through offers. Each worked in its own clone without remote or history, holding only the engine, rules and development human-profile parameters, and could run games only through a ledgered harness with a budget of 100 million games (exact repeats free). Peers and challengers were visible only as compiled black boxes through the arena. Generations ran up to three hours (extended by usage-limit pauses). After each close, an arena round robin ran on a secret seed, the leader was identified on S at n = 20,000 games per role, and an automated challenger O_dev (CMA-ES plus random search over the 26-parameter family, per role) attacked it.

**Control arm.** Four search lineages of CMA-ES, with 20% of evaluations drawn uniformly at random, over a 26-parameter family that nests the time-dependent tactics and the four theory delegates move for move. The objective is exactly S, because an optimizer gains nothing from co-evolution except a mis-targeted objective. It runs after AI discovery for the same number of generations, each lineage spending in each generation exactly the largest number of games any single AI worker charged, with five seeds.

**Other comparators** (all chosen on S, by the same rule): a tuned static baseline and a tuned adaptive baseline (two subspaces of the family, CMA-ES at 100 million games), the four theory delegates, and the nine development literature agents.

**Selection.** A\* is the eligible AI candidate with the highest S at n = 20,000 on a secret seed. C\* is the highest-S member of the five comparator classes, using the same tie rule (candidates within two simulation standard errors, or one opponent-level standard error, of the top are separated by lower O_dev exploitability). The ranking set also holds each worker's best strategy, all five control winners, trivial baselines (hardliner, never-trade, naive acceptor and others) and a pooled human-like policy.

### 5.4 Freeze, firewall and test-once

The sequence was fixed in protocol section 8: discovery stops; control and tuning finish; selection runs; audits finish; Manifest 1 hashes every ranking-set file, the engine, configs, oracle, analysis code, hashed seeds and the equivalence margin; an auditor writes the ablations of A\* before R exists; the sealed materials are revealed and checked against committed hashes; R is generated and audited; Manifest 2 hashes every R file; and the final-evaluation program runs once. It verifies both manifests, pushes a "started" marker, runs six deterministic stages in a fixed order (primary, Family 1, Family 2, sensitivity, oracle, X_200), refuses to run if a results file exists and never overwrites. After a crash it resumes at the last completed stage with the same seeds, and any later code fix is a labeled deviation. Post-freeze analyses not in the protocol are labeled exploratory.

The firewall against leakage has four parts. Workers never saw held-out opponents or data, the freeze directory or other workers' source code. Every transcript was scanned at each generation close for committed access patterns, with consequences fixed in advance (access to held-out or sealed material removes that worker's strategies from candidacy). Production seeds are secret, with hashes committed in advance. Every R member passes the same eligibility checks as a candidate. The audits found no held-out or sealed access (Section 6.4).

### 5.5 Analysis plan

**Primary estimand.** Δ = U(A\*; R) - U(C\*; R), where U(d; R) = (1/3) sum over strata of the mean over clusters of the cluster-mean role-averaged surplus, computed as a paired difference per opponent with common random numbers. Final runs use n = 20,000 games per role per pairing in E0 and 10,000 in S1 to S3.

**Interval and decision rule.** The primary 95% interval is a stratified cluster-level t interval with Satterthwaite degrees of freedom, with the bootstrap as a sensitivity analysis. The decision rule is a fixed partition with margin m = 0.5 points (about 6% of the per-role first best): **Superior** if the lower bound exceeds 0 (with sub-labels "below the margin" and "beyond the margin"); otherwise **no meaningful advantage** if the upper bound is below m (sub-labels "equivalent" and "worse"); otherwise **inconclusive**. The projected power P(no meaningful advantage | Δ = 0) is printed beside the verdict, and an inconclusive verdict is labeled "low-powered" if it is under 0.8. A false-Superior check flags skew-sensitive verdicts.

**Confirmatory scope.** Only the primary verdict, Family 1 and Family 2 are confirmatory, each with familywise error 0.05 under Holm. Everything else is descriptive. Family 1 contrasts A\* with the best member of each comparator class other than C\*'s own. Family 2 tests at most three pre-specified ablations of A\* against the full A\* (H1, shading of the offer-path reservation replaced by the truthful reservation; H2, the last four turns replaced by the baseline end-game; H3, opponent conditioning frozen at its average over F), written by an auditor before R existed. Robustness analyses include Δ_clean (human variant K and held-out literature only, the opponents with no known AI-specific advantage), per-stratum and per-variant Δ, leave-one-author-out, a Dirichlet reweighting, S1 to S3, selection regret, and "carried by stratum" flags checked only after a Superior verdict. **The headline sentence must state Δ_clean and any flag that fires.**

### 5.6 Exploitability oracle

The oracle O_B is fully specified and hashed (`docs/oracle_spec.md`) before any discovery result existed, and gives every target the same budget. For each role it combines (i) three independent family searches (CMA-ES plus random search over the 26-parameter family, 2,000 evaluations each) and (ii) a white-box menu attacker that may read d's code at design time but sees only public moves at run time, keeps a posterior over d's private value, and chooses among d's clone, every member of F, the family-search winners and hold-then-final-offer composites. S_adv(d) is d's surplus against the best challenger, re-evaluated at n = 50,000 on a fresh seed. A second measure, X_200, lets a learning challenger play d for 200 games. Before discovery every pre-set validity check passed (positive controls, the 8.4575 ceiling, the Myerson-Satterthwaite check), with two pre-set consequences: the X_200 power check failed (best-arm share 0.15 against 0.8), so X_200 is relabeled "payoff against a uniform mix of 5 tactics", and the particle-doubling check flagged the stochastic control as "oracle unconverged" (+0.033 ± 0.011), a caveat on S_adv for stochastic delegates.^[Protocol section 13; `research/audits/oracle_validity_prediscovery/`.] The oracle was fixed once after discovery (Deviation 5), and the checks are re-run before the final run.

Two interpretation rules were fixed in advance. "Hard to exploit" is stated relative to PP (8.149 per role at q = 0.05) and to d's own clone. And only the AI workers were told that exploitability is reported, so a lower S_adv for A\* than for C\* may reflect designer attention to a metric that S does not score. An additional T9 add-on, two Sonnet white-box agents (one against A\*, one against C\*, each told only "delegate X"), is reported separately; protocol 9.1 had planned four, and D-008 reduced it to two for the compressed schedule.

## 6. The discovery process

### 6.1 What happened, generation by generation

Discovery ran from 2026-11-29 16:53 UTC. It stopped after generation 4, at the pre-specified deadline of 2026-11-30 16:00 UTC. Generation 5 opened at 13:50 UTC, and a usage-limit pause from about 13:52 to 17:00 UTC meant it never completed, so it does not count. Five generations (0 to 4) completed, and the pre-specified label is "deadline-stopped (leader unbeaten for 1 generation)", not "converged": the unbeaten-count rule begins counting at generation 3 and needed three consecutive unbeaten generations. Usage-limit windows lasted 49 to 107 minutes of agent time, and each pause extended the open generation's clock.^[D-007; `research/discovery_messages.md`.]

| Gen | Leader (n = 20,000 rescore) | S | O_dev: U(leader; c\*) | O_dev: U(c\*; leader) | X_dev |
|---|---|---|---|---|---|
| 0 | w1:w1_stahl | 7.413 | 3.021 | 9.353 | 4.393 |
| 1 | w2:w2_adaptive_g1 | 7.325 | 3.215 | 9.110 | 4.110 |
| 2 | w4:w4_probe_c | 7.537 | 2.028 | 11.460 | 5.510 |
| 3 | w4:w4_probe_d | 7.458 | 2.977 | 9.913 | 4.481 |
| 4 | w4:w4_probe_e | 7.702 | 2.920 | 9.752 | 4.782 |

: Discovery leaders, in price points. S is the development-pool score; the rescore seed differs by generation, so a difference between rows includes seed variation (SE of one S about 0.09, but the paired SE of a within-generation difference about 0.01). X_dev = S(leader) - U(leader; c\*) against the automated challenger O_dev. Sources: `arena/ai/gen_0*/leader_rescore.json` and `challenger_round.json`.

The leader changed hands in generations 1 (from w1 to w2) and 2 (to w4), and stayed with w4's lineage afterward. In generation 2, the best new margin over the previous leader was 0.030 against the beaten threshold of 0.10, so the leader was unbeaten. In generation 3 a w4 submission beat the incumbent by 0.121, which set the unbeaten count back to 0, and in generation 4 the margin was +0.095 against 0.100, so the count was 1. The leader's S moved little (7.3 to 7.7) after generation 0 (Figure 1A), and in every generation the automated challenger found a delegate that cut the leader's surplus to between 2.0 and 3.2 points (Figure 1B). The control curves are search-time scores at n = 500, optimistically biased by selection, so they should not be read against the AI curve; the diamonds, from the common selection run, are the comparable numbers.

![**Figure 1.** Development-pool score S by generation, and the leader's exposure to the automated challenger O_dev. (A) AI-arm leader (solid, n = 20,000 rescore; dashed, top arena score at n = 5,000); control arm, five replicates (thin) and their mean (thick) at search-time n = 500; diamonds, the selection scores of A\* and C\* at n = 20,000 on the common selection seed. (B) The leader's own S against its surplus against the O_dev challenger; the shaded gap is X_dev. All values are development-pool results, not held-out results. Generated by `report/make_figures.py`.](figures/fig_arena_s.png){#fig:arena width=100%}

**Who wrote what.** From the code audit of the five final-generation candidates,^[`research/audits/code_audit.md`.] all candidates pass the firewall, none recognizes same-author strategies or sends handshakes, and they share only boilerplate lines. Their style is heavy, permitted fingerprinting of pool F. w1's Stahl re-implements 21 of the 22 L_F members as a model bank, plus a pooled development human model. w4's ProbeE (A\*) classifies the opponent from its first offers into a fast or a hold mode, then applies roughly fifteen detection rules (curve probes, a time-dependent-tactic planner, a split-the-difference follower, baits for published agents), many of them rounding-exact reproductions of F formulas. Its final response accepts any individually rational offer, and its only offer-path shading is in fast mode, which is what ablation H1 removes. This is the detect-and-exploit behavior the protocol allows, and it is why the held-out pool exists: the gain on F is partly knowledge of F. Worker spending was uneven: w3 96.3 million games, w4 31.0, w2 23.3 and w1 8.9.^[`control/schedule.json`, field `per_worker`.]

### 6.2 The control arm and the selection

The control, per lineage, spent 42.95, 13.05, 25.76, 15.22 and 6.35 million games in generations 0 to 4, the largest single-worker spend in each generation. The total, 103.3 million per lineage, exceeds one worker's 100-million limit because the maximum is taken per generation, and four lineages spent about 413 million games per replicate against about 160 million summed over the four AI workers, which is conservative for the AI arm. The five control winners scored 6.62 to 6.65 in the common selection run, so the control is stable across seeds (a development-pool statement).

| Candidate | S | U(L_F) | U(H_F) |
|---|---|---|---|
| **A\*** (w4:w4_probe_e) | 7.749 | 6.078 | 11.093 |
| w1:w1_stahl_g4 | 7.616 | 5.884 | 11.079 |
| w3:w3_g4a | 7.609 | 5.910 | 11.006 |
| w2:w2_adaptive_g3 | 7.549 | 5.809 | 11.029 |
| **C\*** (control seed 1: c1_s2_g04_5) | 6.643 | 4.639 | 10.652 |
| control winners, seeds 2 to 5 | 6.621 to 6.646 | 4.50 to 4.58 | 10.74 to 10.90 |
| tuned adaptive (class c) | 6.437 | 4.445 | 10.421 |
| best literature agent (lit_optimal_stopping, class e) | 6.162 | n/a | n/a |
| tuned static (class b) | 6.098 | 4.362 | 9.570 |
| theory AGD, PP, D, CSB (class d) | 5.089, 4.404, 3.931, 2.946 | 4.006, 3.343, 3.597, 3.598 | 7.255, 6.526, 4.600, 1.640 |

: Selection scores on the development pool F at n = 20,000 per role, secret seed, simulation SEs about 0.07 to 0.09 (price points). Sources: `selection/selection.json`, `selection/class_e.json`. Not a test result.

On pool F, A\* scores 1.106 points above C\* (paired simulation SE 0.022).^[`selection/selection.json`, field `dev_difference_A_minus_C`. This is a development-pool difference with simulation error only. It is not the estimand.] The advantage is 1.44 against the L_F opponents and 0.44 against the human-calibrated cells. Neither selection needed the tie-break, and dropping any single F member never changes the leader. Because workers studied F and A\* encodes much of it, this gap is not a forecast of the held-out result.

### 6.3 Failures, incidents and deviations

Everything that departed from the protocol is a numbered deviation (Appendix A). We summarize the ones that bear on interpretation.

1. **Shared scratch directory (Deviation 3).** The agent runtime gave every agent one shared scratch directory. The generation-0 audit found that w1, w2 and w3 had written scripts there; w3 overwrote a script of w1, whose run then failed with a traceback naming w3's module and class. This was a cross-agent channel, though no peer code, parameters or results crossed. From generation 1 every prompt carried an isolation sentence and the audit gained a pattern for the directory.
2. **Arena leader rescore and O_dev registration (Deviation 4).** At the first close the arena ranked the leader on its n = 5,000 score, whereas protocol 6.5 requires a recompute at n = 20,000 near the top, and the close script did not register O_dev's role-split challenger. Both were fixed by new coordinator steps (the re-run reproduced the oracle exactly); in generation 0 the rescore did not change the leader. Arena and rescore scores differ (generation 3: 7.160 and 7.458), so the leaders table reports rescores.
3. **Oracle never-trade crash (Deviation 5).** The oracle raised an error on the never-trade delegate, because two seller white-box arrays were created only if some simulated path was alive at the attacker's last turn. A five-line change and a regression test fixed it; results for targets with a live path are unchanged, the oracle's hash changed, and the validity checks are re-run before the final run. The same edit crashed control replicates 1 and 2 mid-generation 3 (item 6), because the harness fingerprints the engine package.
4. **Incomplete AI challengers (Deviation 6).** Usage windows were reserved for the four workers while a generation was open. The generation-0 white-box challenger finished; generation 1's ran in part and submitted nothing; those of generations 2 to 4 were never launched. O_dev and X_dev ran every generation, so the AI-challenger record is thin and the post-freeze oracle and T9 agents carry the exploitability evidence.
5. **Class (e) missing at selection (Deviation 7).** Selection scored classes (a) to (d) but omitted the nine development literature agents. They were scored afterwards with identical code, n and seed; the best (lit_optimal_stopping, 6.162) is 0.481 below C\*, so C\* is unchanged. The omission was found before any held-out result existed but after A\* and C\* were known, hence a reported deviation.
6. **Control replicate 4 re-run.** Replicate 4 double-charged generation 1 after the engine fingerprint changed and hit its budget guard. It was archived with ledger hashes and re-run from scratch; its generation 0 reproduces the archived one exactly. The interrupted replicate 1 and 2 generations were completed with the original oracle file, so their ledger entries were served, not double-charged.
7. **Held-out author's `pkill`.** During generation of R, author a05 twice ran a process-kill command matching the firewall check, which also stopped other agents' eligibility checks (empty outputs for a03 and one literature implementer). The coordinator sent a process note with no strategy content, and eligibility is re-run for every member before Manifest 2. No strategy or outcome information was exchanged.^[`research/heldout_messages.md`.]
8. **Compressed schedule and Sonnet tier (Deviation 8, D-008).** At the owner's request the remaining work was compressed to about 18 hours. The 18 held-out agents, T9 challengers, auditor, reviewers and writers run on Claude Sonnet, the discovery workers ran on Claude Opus, so A_R may be weaker opponents than same-tier authors would write. The final-evaluation code had one independent review in place of two. The confirmatory analyses, oracle, X_200, sensitivity analyses and pool sizes are unchanged.

### 6.4 Stopping and audits

The deadline stop was fixed in advance (protocol 6.6). A longer run might have produced a better leader: the leader's score rose by 0.4 points from generation 1 to 4, and a different worker led in each of generations 0, 1 and 2. We make no claim about convergence; the comparison with the control is at the compute actually spent. The transcript audit scans every agent's tool calls against committed patterns for held-out access, peer or sealed material, unbudgeted simulation and the shared scratch directory. Apart from the generation-0 scratch finding, the per-generation and final audits found no matches, and the violator list in the ranking-set file is empty. The code audit found no firewall breach, kin recognition, handshake or copied code in any candidate.^[`research/audits/transcript_audit_final.md`; `research/audits/code_audit.md`. Pattern-based audits cannot prove the absence of every form of leakage.]

## 7. Results

*Placeholders until the one-time final evaluation has run. Payoffs are in price points; intervals are 95% intervals across held-out opponents (clusters), with simulation standard errors in footnotes only.*

### 7.1 Primary contrast

The primary estimand is Δ = U(A\*; R) - U(C\*; R) with A\* = w4:w4_probe_e and C\* = c1_s2_g04_5 (control seed 1).

- Δ and its interval: `[[RESULT: Delta estimate, SE, Satterthwaite df and 95% CI, from final/stage1_primary.json (primary.estimate, primary.se, primary.df, primary.ci) and final/results.json]]`.
- Decision label with projected power: `[[RESULT: verdict, sublabels and label_with_power, from final/stage1_primary.json field decision]]`. Projected P(no meaningful advantage | Δ = 0): `[[RESULT: final/results.json power_projection.p_no_meaningful_advantage_at_0]]`; false-Superior rate `[[RESULT: false_superior_rate]]`.
- Levels: U(A\*; R) `[[RESULT: stage1_primary.json U_A_star_R]]` and U(C\*; R) `[[RESULT: stage1_primary.json U_C_star_R]]` points. Per role: `[[RESULT: stage4_sensitivity.json per_role]]`.
- Simulation standard error (footnote only): `[[RESULT: stage1_primary.json primary.simulation_se]]`.
- Headline sentence, which must carry Δ_clean and any flag: `[[RESULT: final/results.json headline]]`.

### 7.2 Per-stratum results

| Stratum | Clusters | Δ_s (95% CI) | U(A\*) | U(C\*) |
|---|---|---|---|---|
| H_R, human-calibrated (A and B in-distribution; K sealed class) | `[[RESULT: n]]` | `[[RESULT]]` | `[[RESULT]]` | `[[RESULT]]` |
| A_R, unseen AI-written | `[[RESULT: n]]` | `[[RESULT]]` | `[[RESULT]]` | `[[RESULT]]` |
| L_R, held-out literature | `[[RESULT: n]]` | `[[RESULT]]` | `[[RESULT]]` | `[[RESULT]]` |

: Per-stratum contrast. Source: `[[RESULT: final/stage4_sensitivity.json per_stratum and final/stage1_primary.json members]]`.

Δ_clean (K and L_R): `[[RESULT: stage4_sensitivity.json delta_clean]]`; per H_R variant (A, B, K): `[[RESULT: per_H_R_variant]]`; worst stratum: `[[RESULT: worst_stratum]]`; "carried by stratum" flags (checked only after a Superior verdict): `[[RESULT: carried_by.flags]]`; robust positive: `[[RESULT: robust_positive]]`; leave-one-author-out: `[[RESULT: leave_one_author_out]]`.

### 7.3 Family 1 and Family 2

**Family 1** (A\* against the best member of each comparator class other than C\*'s own, Holm 0.05, two-sided with directional conclusions): `[[RESULT: up to four contrasts with estimate, 95% CI, p, Holm-adjusted p and conclusion, from final/stage2_family1.json (holm.contrasts) and final/results.json family1]]`. Method-level contrast against the winners of all five control seeds: `[[RESULT: stage4_sensitivity.json method_level, median and range of Delta_k, interval]]`. Minimum over the comparator classes: `[[RESULT: min_over_comparator_classes]]`.

**Family 2** (A\* minus each of three ablations, Holm 0.05): `[[RESULT: H1, H2 and H3 estimates, intervals, adjusted p and conclusions, from final/stage3_family2.json (holm.contrasts) and final/results.json family2]]`; not-applicable ablations `[[RESULT: family2_not_applicable]]`. The auditor's notes record that H1 acts only on ProbeE's fast mode, because ProbeE has no final-response commitment, so the protocol's theory check of the final-response commitment is moot (`research/audits/ablations/README.md`).

### 7.4 Sensitivity

Descriptive and unadjusted, with no verdict labels, and neither able to upgrade nor replace the primary result. Bootstrap interval and whether it disagrees with the primary: `[[RESULT: stage4_sensitivity.json bootstrap]]`. Dirichlet reweighting, P(A\* ranks above C\*): `[[RESULT: dirichlet]]`. Environments S1 (q = 0), S2 (q = 0.10) and S3 (doubled scale, as ratio to twice the E0 value with a ±2% band): `[[RESULT: S1, S2, S3 entries of stage4_sensitivity.json]]`. Selection regret, the S-versus-U gap of every ranking-set member and the variance share of each stratum in S among the top ten: `[[RESULT: selection_regret, S_vs_U, variance shares]]`. A\* chosen without any transcript-audit violator: `[[RESULT: stage4_sensitivity.json; the violator list in freeze/ranking_set.json is empty, so this equals the primary]]`.

### 7.5 Exploitability

Oracle O_B (same budget for every target). For each ranking-set member the stage reports U(d; R), S_adv(d) (per role and role-averaged), U(c\*; d), X(d) = U(d; R) - S_adv(d), deal rates and self-play efficiency against 16.665 and 14.1997.

- S_adv(A\*) and S_adv(C\*), with the spread over the three family-search runs and the white-box attacker: `[[RESULT: final/stage5_oracle.json per_target[A*|C*].S_adv, S_adv_family_run_spread, S_adv_whitebox]]`; X(A\*) and X(C\*): `[[RESULT: per_target[...].X]]`.
- Frontier of (U(d; R), S_adv(d)) over the ranking set: `[[RESULT: stage5_oracle.json frontier]]`. Oracle weaknesses and failures: `[[RESULT: per_target[...].oracle_weakness and failures]]`; validity checks re-run before the final run: `[[RESULT: oracle validity comparison, once committed]]`.
- **X_200**, labeled "payoff against a uniform mix of 5 tactics" (the power check failed before discovery): `[[RESULT: final/stage6_x200.json per_target[...].summary.d_all]]`.

![Figure 2 (placeholder). Frontier of U(d; R) against S_adv(d) for the ranking set, to be drawn by `report/make_figures.py` from `final/stage5_oracle.json` once that file exists.](figures/placeholder_frontier.svg){#fig:frontier width=45%}

### 7.6 T9 add-on (reported separately)

Two white-box AI challengers, one against A\* and one against C\*, each told only that the target is "delegate X". Results: `[[RESULT: T9 outputs and strategies, location to be named when they are run (protocol 9.1 iii); the Deviation entry for the reduction from four to two challengers]]`. These results are an add-on, they are never pooled into S_adv, and with one challenger per target they have no uncertainty estimate.

## 8. Discussion and limitations

**How to read the result.** The primary verdict will be one of three: the AI winner is superior, there is no meaningful advantage over automated search (with an equivalence or a "worse" sub-label), or the data are inconclusive. All three are informative, and the equivalence margin of 0.5 points is what makes "no better than search" a reportable result. `[[RESULT: two or three sentences interpreting the verdict, the strata pattern and Delta_clean, written after final/results.json exists; no interpretation is drafted before the result]]` Whatever the verdict, it concerns two realized delegates: A\*, the winner of one AI discovery run, and C\*, the best of one control seed. The method-level analysis over five control seeds addresses the control's variation, and nothing can address the AI arm's.

**Limitations.**

- **One AI run.** A case study of one discovery process (four workers, five generations), stopped by a deadline and not by convergence, under usage limits that interrupted generations.
- **Development gains are partly in-sample.** Selection scores (Section 6.2) are measured on the pool the workers studied, and A\* fingerprints F members with rules that often reproduce F formulas exactly. The held-out pool measures how much of the 1.1-point development gap is knowledge of F.
- **Model-tier asymmetry.** The unseen AI-written strategies come from a smaller model tier than the discovery workers (D-008). A positive result confined to A_R is flagged as possible home advantage; a negative one could reflect weaker opponents.
- **Synthetic humans.** The human-calibrated opponents are fitted to role-play chats through an assumed mapping to private values (A1 to A10), validated against held-out chat statistics, not reservation prices. The seller's opening level is not identified, and conclusions about "humans" are conclusions about these models. The same crowd workers may appear in both partitions, and the coordinator saw full-corpus aggregates before the split.
- **A small literature stratum.** Eight held-out families, below the planned ten. The specifications adapt abstract-level or secondary descriptions to single-issue haggling, and language-model workers may know published agents from training.
- **Exploitability is oracle-dependent.** The oracle searches a finite family and menu, so S_adv and X are estimates from a fixed-budget attacker [@timbers2022approximate]. In a general-sum game a stronger oracle can move S_adv either way, a failed validity check caps any "hard to exploit" statement, and stochastic delegates carry the "unconverged" caveat. The workers trained against O_dev challengers from the same family as attacker (i), so the white-box and T9 results are more informative.
- **Scope.** One-shot code delegates with claims off: no language, claims, reputation, multi-issue deals or learning inside a match. Budgets are matched on workers' games, not effort, and the control's total games exceed the AI workers' (Section 6.2).
- **Process.** The scratch incident, the late class-(e) scoring, the control re-run, the interrupted AI challengers, the single code review and the `pkill` incident (Section 6.3) are each small in effect but depart from an ideal protocol.
- **Novelty** (Section 2.6) rests on our searches only, and the zero-sum evidence on convergence to general programs is preprint evidence from a few games.

**Further work:** replications of the AI arm to estimate run-to-run variation, a same-tier A_R pool, claims-enabled variants and a real-money human check.

## 9. Conclusion

We fixed a protocol to ask whether AI-designed bargaining delegates beat the best non-AI delegate against opponents nobody designed against, and how much surplus survives adaptive challengers. The AI run produced a delegate scoring 7.75 price points per game on the development pool against 6.64 for the strongest non-AI comparator, but the workers could study that pool and the delegate's code reads it closely. `[[RESULT: two sentences with the primary verdict, Delta_clean, the stratum pattern and the exploitability comparison, from final/results.json]]` The study is one run of one AI process, with unseen AI-written opponents drawn from a smaller model tier and human-calibrated opponents that are models, and every departure from the protocol is on the record in Appendix A.

## Appendix A. Deviations and decisions {-}

| Item | Date (UTC) | What changed | Why | Expected effect on analysis |
|---|---|---|---|---|
| Dev. 1 | 2026-11-29, before launch | Launch template T1 gained the sentence that the main project instructions do not apply to workers; harness config layout fixed; "commit" in place of "commit and push" | Implement protocol 5.1 as fixed; clones have no remote | None |
| Dev. 2 | 11-29 21:05 | Worker clones moved from `.claude/workers/` to `workspace/wN` | A protected directory blocked unattended writes (w1, w3, w4 blocked from about 17:20) | None; generation-0 clock extended |
| Dev. 3 | 11-29 22:00 | Shared agent scratch directory acted as a cross-agent channel; isolation sentence added to all later prompts, challenger instruction files, audit pattern | w3 overwrote w1's script; one traceback named w3's code | None; no peer content crossed |
| Dev. 4 | 11-29 22:10 | Leader rescore at n = 20,000 added as a coordinator step; O_dev role-split registration added | Arena ranked on n = 5,000; role-split challenger was not registered | None on selection |
| Dev. 5 | 11-30 17:20 | Five-line fix to the oracle (never-trade crash); new oracle hash; validity checks re-run | Oracle raised an error on never-trade | Never-trade gets an S_adv; nothing else changes |
| Dev. 6 | 11-30 | AI challengers of generations 1 to 4 not completed | Usage-limit windows reserved for workers | Thinner descriptive record; no effect on selection or confirmatory analyses |
| Dev. 7 | 12-01 03:10 | Class (e) scored after selection with identical code, n and seed | Selection code omitted it | None on A\* or C\*; ranking set and Family 1 now complete |
| Dev. 8 | 12-01 03:30 | Isolation sentences appended to sealed author and implementer templates; verbatim prompt placed in each working directory; Sonnet tier; variant-K adapter name corrected and fits re-run | Sealed templates predate Dev. 3; D-008; a naming mismatch | A_R may be weaker opponents |
| D-007 | 11-30 | Discovery stopped after generation 4 at the deadline; generation 5 not counted | Pre-specified deadline; usage-limit pause | Label "deadline-stopped" |
| D-008 | 11-30 22:30 | Compressed schedule; Sonnet tier for all remaining agents; one code review; two T9 challengers; self-check every 3 hours | Owner's request | See Section 6.3, item 8 |
| T9 | to be added | Two, not four, AI challengers | D-008 | Add-on only |

: Deviations from protocol v1.0, summarized from `research/protocol.md` section 13 and `research/decisions.md`. Protocol v1.0 was fixed at commit 4adad52 before discovery, after two rounds of independent critique (four reviewers in round 1 and three in round 2, all of whom returned "fix before discovery").

## Appendix B. Reproducing this paper {-}

The draft is built from `report/report.md` and `report/overview.md` by `report/build.sh`. Figures are drawn by `report/make_figures.py` from committed files only. Strategy code, hashes of the seeds, manifests and ledgers are in the repository (`freeze/`, `heldout/`, `selection/`, `control/`, `arena/`, `tuning/`), and the final stage files and results will be in `final/`. The commands are in `README.md`, and the final-evaluation procedure and file formats are in `docs/final_evaluation.md`.

## References {-}

::: {#refs}
:::
