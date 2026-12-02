---
title: "Can AI-Invented Haggling Delegates Beat Automated Search? A Case Study with Held-Out Opponents"
subtitle: "Agentic Negotiation Research: paper draft (final evaluation complete)"
date: "2026-12-02. The one-time final evaluation finished at 15:48:43 UTC on 2026-12-02 (`final/results.json`)."
bibliography: ../research/references.bib
link-citations: true
---

::: {.status}
**Status.** The one-time final evaluation is complete: all six stages and `final/results.json` were written by 15:48:43 UTC on 2026-12-02 (the stage-file hashes, Manifest 1 and Manifest 2 were verified by `scripts/verify_final.py`). Section 7 reports the primary contrast, Families 1 and 2, the sensitivity analyses, the oracle (stage 5, all 24 targets), X_200 (stage 6) and the T9 add-on. Every number is taken from a committed file named in a footnote or table caption. Development-pool numbers (pool F) are labeled as such and are not test results. The paper awaits the independent fact-check.
:::

## Abstract {-}

Does an AI-designed haggling delegate serve its user better than the best delegate available without AI designers, against opponents no designer has seen? In single-item private-value price bargaining, four AI research workers (Claude Opus) co-evolved code delegates for five generations. The non-AI comparators were a matched-budget automated search (CMA-ES over a 26-parameter family, five seeds), tuned baselines, theory-derived delegates and published agents. The AI winner (A\*) and the strongest non-AI comparator (C\*) were chosen by one pre-specified rule on development data, frozen with file hashes, and evaluated once against 92 held-out opponents: human-calibrated profiles (models fitted to CraigslistBargain, not people), unseen AI-written strategies from ten isolated authors, and held-out literature agents. On the development pool A\* scored 7.75 price points per game and C\* 6.64. On the held-out pool A\* earned 7.03 and C\* 6.38, a difference of Δ = 0.65 points (95% interval across opponents 0.19 to 1.10), which the pre-specified rule labels Superior (projected probability of a "no meaningful advantage" verdict if Δ were 0: 0.55); on the opponents with no known AI-specific advantage (the sealed human-model class K and the held-out literature agents) Δ_clean is 0.71 (95% interval 0.07 to 1.36), and no carried-by-stratum flag fires. The interval straddles the 0.5-point equivalence margin, so a margin-sized advantage is not established. The result depends on the comparator seed: against the winners of the other four control seeds A\*'s lead is 0.25 to 0.28, and the five-seed method-level interval is −0.00 to 0.68. The lead is positive in all three opponent groups but is small against the human-calibrated models (0.28), not distinguishable from zero against unseen AI-written strategies (0.36, CI −0.27 to 0.99) and largest, and most uncertain, against held-out literature agents (1.30). It vanishes when the breakdown probability is raised to 0.10 (0.08). A single white-box AI challenger per target left A\* 1.33 points per game and C\* 3.23. After adaptation by the fixed-budget oracle (stage 5, descriptive; 24 targets), A\* keeps 3.00 points per game and C\* 2.74, about 43% of each one's held-out level, whereas the winners of the other four control seeds keep 4.71 to 4.94, so A\*'s small level lead over them (whose exploratory intervals include zero) is reversed against this oracle; A\* is on the frontier of level against surplus kept (on point estimates; with w2, the control winner c2 and the posted-price delegate), and C\* is not. On the weakest-powered measure, X_200 (payoff against a uniform mix of 5 tactics), A\* earns 4.97 against C\*'s 0.18; this disagrees with the near tie under O_B, and the two descriptive measures are not combined. The study is a case study of one AI discovery run, which stopped at a deadline after five generations, and it records every deviation from its protocol.

## 1. Introduction

A delegate is a program that haggles on a user's behalf. If delegates are written by AI systems, can AI designers invent bargaining behavior that beats what automated search and textbook theory already provide, and does it survive opponents it was not built against? Two things make this hard to answer. A tournament winner is only a winner relative to its field: in the Automated Negotiating Agents Competition the qualifying-round winner was not the final's winner, and the most robust agent need not win [@baarslag2013evaluating]. And bargaining is general-sum: a delegate that refuses all deals cannot be exploited and earns nothing, so "hard to exploit" means little unless read next to the surplus the delegate earns.

This paper reports one pre-specified study built around a single question:

> *When AI research agents co-evolve haggling delegates in a tournament, does the delegate they select earn its user more surplus against opponents that no designer has seen than the best delegate available without AI designers at the same evaluation budget, and how much of that surplus survives when challengers are built to exploit it?*

The delegates are code, so every game is cheap and exactly repeatable, and no language model is called inside any simulation (the budget is zero; natural-language renderings are demonstration material only). Both arms are selected by the same rule on the same development data, the winners are frozen before the held-out opponents exist, and the held-out evaluation runs once in a guarded program. Uncertainty is reported across held-out opponents, not only across simulated games.

**Contributions.** (1) A pre-specified protocol (version 1.0, fixed before discovery, after two rounds of independent critique) comparing AI-designed code delegates with a matched-budget search, tuned baselines, theory delegates and published agents, with a primary contrast, an equivalence margin and an exploitability oracle (Section 5). (2) An exact theory benchmark for the environment (Section 3). (3) A complete account of the AI discovery process, including failures, incidents and deviations (Section 6, Appendices A and D). (4) The held-out results: a Superior verdict of 0.65 points that depends on the control seed and shrinks to a quarter-point against the other seeds' winners (Section 7); the oracle and X_200 results follow in Section 7.5.

**What this study is not.** There is one AI discovery run, so the AI arm's run-to-run variation cannot be estimated, and the primary contrast concerns two realized delegates. The human-calibrated opponents are synthetic models fitted to role-play chats, not people. We make no claim that the method is new beyond the narrow statement in Section 2.6.

## 2. Background

**Negotiation agents.** Standard tactics set each offer as a function of time or the opponent's behavior; one exponent separates *Boulware* agents, which hold firm until the deadline, from *Conceders* [@faratin1998negotiation]. Recombining competition-agent components beat the originals [@baarslag2014decoupling], and genetic search over tactics is old [@matos1998determining]. The Automated Negotiating Agents Competition concluded that no strategy beats all others everywhere and that "it does not pay to be too nice" [@baarslag2015anac; @jonker2017anac]. Automated algorithm configuration of one parameterized agent beat every past competitor [@renting2020automated], which is why the non-AI control here is a serious, matched-budget search.

**Bargaining theory.** With complete information, alternating offers have a unique equilibrium with immediate agreement [@rubinstein1982perfect]; with a finite horizon and no discounting the last proposer takes almost everything [@stahl1972bargaining]. With private values no incentive-compatible, individually rational, budget-balanced mechanism is always efficient [@myerson1983efficient]; the Chatterjee-Samuelson linear equilibrium is near the second best [@chatterjee1983bargaining], but the same game has far worse equilibria, including no trade [@leininger1989equilibria]. Commitment can help [@schelling1956essay; @fershtman1991observable] but incompatible commitments cause disagreement [@crawford1982theory], and obstinate types turn bargaining into a war of attrition [@abreu2000bargaining; @compte2002role; @ellingsen1997evolution]. Its gain is capped: against a best responder no committed seller beats the optimal posted price [@riley1983optimal].

**Evaluating strategies in populations.** Round-robin scores depend on the field [@axelrod1980effective; @axelrod1981evolution], and search can win the pool it trained on [@harper2017reinforcement]. A pure evolutionarily stable strategy need not exist [@maynardsmith1973logic; @taylor1978evolutionary; @boyd1987no]. Empirical game analysis [@wellman2006methods; @wellman2025empirical], Nash averaging and alpha-Rank [@balduzzi2018reevaluating; @omidshafiei2019alpharank] rate agents in a simulated meta-game, whose real instances often cycle [@czarnecki2020spinning]. Best-response oracles [@mcmahan2003planning; @lanctot2017unified; @marris2021multiagent] depend on the oracle's strength [@timbers2022approximate]; in our general-sum game a stronger oracle can move S_adv either way, so we treat exploitability numbers as oracle-dependent estimates, not bounds (Section 8).

**AI systems that write code under selection.** LLM-guided program search pairs a model that proposes programs with an automatic evaluator [@romeraparedes2024mathematical; @novikov2025alphaevolve]. In adversarial games the evaluator is a changing population: Code-Space Response Oracles have a model write best responses as code, tested on zero-sum games [@hennes2026codespace]; Digital Red Queen reports increasing generality against held-out human programs (a preprint) [@kumar2026digital]; coding agents revise codebases between tournament rounds [@yang2026codeclash; @li2026beyond]. General-sum work is thinner [@willis2025will; @sistla2025evaluating; @zhang2026evolving; @gemp2024steering].

**LLM negotiators and human data.** Prompted LLM negotiators fare better with warmth and claim value with dominance [@vaccaro2025advancing], benefit from separating strategy from language [@xia2024measuring], are exploitable by a rigid tough heuristic [@smithline2025measuring] and by opponents trained to maximize their own profit [@wang2026profit], and strike unbalanced deals for their users [@zhu2025automated; @bansal2025magentic; @qian2025strategic; @bergemann2026training; @deavilaarmenta2026before]. CraigslistBargain has 6,682 human buyer-seller chats [@he2018decoupling]. eBay Best Offer data [@backus2020sequential] would be a real-money check, but the host refuses automated downloads, so we did not use them [@nber_bestoffer]. Many of these works are preprints.

### 2.6 What is and is not new

Each ingredient has precedent: LLM-written code under tournament selection with held-out opponents, LLM-written strategies in general-sum games, profit-driven challengers, empirical game analysis of negotiation agents and strong parameter-search baselines. General-sum alone does not set this study apart. To our knowledge, after a dozen targeted searches in 2023 to 2026 (`research/literature.md`, section 7), no study combines (i) AI-written code delegates co-evolved for bilateral private-value price bargaining, (ii) a frozen winner tested once against held-out pools under a pre-specified protocol, (iii) post-freeze best-response challengers that measure exploitability from the user's side, and (iv) a matched-budget multi-seed non-AI search control with theory delegates. Searches cannot prove absence and the field moves monthly, so this is a statement about our searches. It is not a priority claim, and it should be re-checked before publication.

## 3. Theory: what the environment allows

The primary environment E0 is defined in Section 5.1. All numbers in this section are exact expectations over the 100 x 100 value grid, computed by enumeration through the reference engine (breakdown weights 0.95 per rejection), and agree with engine Monte Carlo within three standard errors.^[`research/theory.md` and `research/theory_tables.md`; protocol section 12 for the exact values. Payoffs are in price points per game, and "per role" averages the seller and buyer roles.]

**Benchmarks.** The first-best surplus is 16.665 per game (8.3325 per role), with 49.5% of pairs trading. By the Myerson-Satterthwaite argument the second-best surplus is 14.1997, 85.2% of first best, and the Chatterjee-Samuelson linear equilibrium reaches 14.155. A symmetric code profile whose self-play efficiency exceeds 85.2% is therefore not an equilibrium. With complete information and q = 0.05 the opener's share would be 0.329, so the buyer, who moves last, has the mover advantage; every comparison therefore averages the two roles.

**A ceiling on exploitability.** A challenger who knows d's code and best-responds turns d into a direct mechanism, so Myerson's optimal-mechanism bound caps d's surplus against any adapted challenger at 8.4575 per role on this grid (8.3325 for deterministic delegates at q = 0), which the optimal posted price (PP) attains at q = 0.

**The toughness dilemma.** Toughness wins each match but destroys surplus when both sides are tough. At q = 0.05, Boulware is the unique evolutionarily stable strategy among Boulware, Linear and Conceder, yet an all-Boulware population earns 3.38 per role against 6.93 for all-Conceder; in the full 13-strategy field (nine distinct baselines and four theory delegates) the last-offer take-it-or-leave-it delegate D is the only pure evolutionarily stable strategy, yet its all-D population earns 2.36.

**Four theory delegates,** written before discovery: D (a Bayes-Nash equilibrium at q = 0, 6.25 per role in self-play); PP, the optimal posted price (8.149 against its best response at q = 0.05); CSB, a Boulware curve shaded to the Chatterjee-Samuelson value; and AGD, an obstinacy detector after Abreu and Gul. No theory delegate tops the baseline round robin, and the exact values double as oracle tests (Section 5.6). Against any fixed opponent, accepting every individually rational offer at the final response weakly dominates any committed threshold; commitment pays only against opponents that condition on the delegate's code.

**Exploitability from the user's side.** A challenger's gain and the Nash gap measure the opponent's success, and a delegate that never trades has zero of both. We therefore define X(d) = U(d; R) - S_adv(d), the surplus the user loses when the opponent adapts to d's code, and report it with the level U(d; R). Never-trade has X = 0, which is exactly why X is never used alone.

## 4. Data: human-calibrated opponents are models, not people

Human data enter the study in one way: as parameters of opponent models, and as a validity check. They are not played against, and no human subject took part.

**Source and split.** CraigslistBargain [@he2018decoupling]: 6,682 role-play buyer-seller chats on Mechanical Turk, covering 4,072 scenarios and 1,402 posts. It carries no stated license, so the raw files are kept out of the repository and re-created by script, with SHA-256 checks, and only aggregates, fitted parameters and post identifiers are committed. Our import reproduces the published descriptives exactly (74.9% of chats end in a deal; median buyer first offer 0.70 of the listing price; median closing price 0.84).^[`research/data_audit.md`, section 5; `data/aggregates/craigslist_import_check.json`.] The unit of the split is the post: a post is DEV if the first 64 bits of SHA-256(salt + post id) are below one half, else HELDOUT, a rule committed before the assignment was computed. This gave 714 DEV posts (3,389 dialogues) and 688 HELDOUT posts (3,293 dialogues). A guard blocks the held-out data until the freeze manifest exists; only partition sizes and the full-corpus import check touched it before the freeze, and all fitting used DEV only.

**The mapping is an assumption.** CraigslistBargain has no reservation prices, and its chats are free text, whereas the environment has binding private values and strictly alternating offers. Disclosed assumptions (A1 to A10 in the data audit) map observable dynamics (ratios to the seller's opening, fractions of the gap, round counts) into model behavior, with the model's own value acting only as a hard limit. Two mappings, A and B, bracket the unidentified surplus split: in human-versus-human play A favors sellers and B favors buyers. A third, structurally different class (variant K) is an empirical conditional-action model with a third mapping, designed and validated on DEV by an agent outside git, and sealed until the freeze. There are 12 cells (six item categories by a low or high buyer-target band), each fitted with shrinkage toward a pooled fit. Five-fold cross-validation grouped by post reproduced the held-out-fold statistics of the pooled model closely: deal rate 0.928 in the model against 0.918 observed, buyer-opening quartiles 0.593, 0.714 and 0.856 against 0.588, 0.715 and 0.858, and median final price over the opening 0.853 against 0.859.^[`research/data_audit.md`, section 8; `data/aggregates/human_model_cv.json`. Fold SD of the deal rate is 0.017.] This validates the model of the chat, not the model as an economic agent.

**Limits.** The chats are role play with no money at stake, and the level of the seller's opening is not identified. Participants are not identified, so leakage through shared workers cannot be ruled out, and the coordinator saw full-corpus descriptive aggregates before the split. The 12 profiles are not 12 independent human populations. **All human-calibrated opponents in this paper are synthetic stand-ins for humans.**

## 5. Environment and protocol

### 5.1 The game

The primary environment E0 has T = 20 alternating offers, the seller opening, and the buyer making the last offer at turn 19, followed by the seller's final response (accept or walk). Buyer value v and seller cost c are drawn independently and uniformly on {0.5, ..., 99.5}, and prices are integers from 0 to 100. After each rejection that is a counter-offer, talks break down with probability q = 0.05. There is one game per match, cheap-talk claims are disabled (in a one-shot game they can never be verified, so theory predicts babble; D-003), and every delegate plays both roles equally often. Payoffs are v - p for the buyer and p - c for the seller on a deal at price p, and zero for both without a deal, in price points with no money value attached. Repeated encounters enter through the exploitability measure. Sensitivity environments were fixed in advance: S1 (q = 0), S2 (q = 0.10) and S3 (prices 0 to 200, to catch hard-coded constants).

A delegate sees only the public parameters, its own role and private value, and the offers exchanged in the current game; never the opponent's value, identity or the match seed. An automated firewall enforces this before every submission (static scan, opponent-value and seed independence replays, validity and individual rationality, determinism, clean-subprocess and speed checks).

### 5.2 Opponent pools

| Pool | Role | Contents | Clusters |
|---|---|---|---|
| F (development) | visible to discovery workers; selection score S | L_F, weight 2/3: 9 distinct baselines, 4 theory delegates, 9 development literature agents (22 in all). H_F, weight 1/3: 12 human-calibrated cells under mappings A and B (24 in all) | each L_F member; each H_F cell |
| R (held-out) | final evaluation only; strata weighted 1/3 each | H_R: the same 12 cells refitted on HELDOUT posts, under A, B and K (36 members). A_R: 10 isolated AI authors, 4 strategies each (40). L_R: 8 held-out literature families, 2 instances each (16) | H_R: 12 cells; A_R: 10 authors; L_R: 8 families |

: Opponent pools. The realized R has 92 members in 30 clusters, as designed, and no member was dropped; every stratum meets its minimum cluster count (10, 8 and 8). Source: `final/stage1_primary.json` `design`.

The selection score is S(d) = U(d; F), the mean over opponents of d's role-averaged surplus, with leave-self-out for any opponent behaviorally identical to d; self-play and same-author cells never count. The human stratum is one of three in R, so S weights H_F at 1/3. The ten A_R authors, each with a distinct sealed philosophy, work after the freeze from a verbatim pre-hashed prompt, with access only to the rules and the nine baselines. The literature library has 17 families, split by a secret-salted hash into nine developed and eight sealed families that isolated agents implement after the freeze; with eight, the protocol's projected power for the primary decision is lower than planned (0.83 against 0.91 at 11 families, at intra-author correlation 0.3).

### 5.3 Arms and budgets

**AI arm.** Four workers (Claude Opus) each started with a pre-assigned philosophy: w1, game-theoretic and commitment; w2, adaptive opponent modeling; w3, learning and evolutionary design; w4, deception and probing through offers. Each worked in its own clone without remote or history, holding only an allowlisted, sanitized copy of the project (Appendix D.4), and could run games only through a ledgered harness with a budget of 100 million games (exact repeats free). Peers and challengers were visible only as compiled black boxes through the arena. Generations ran up to three hours (extended by usage-limit pauses). After each close, an arena round robin ran on a secret seed, the leader was found on S at n = 20,000 games per role, and an automated challenger O_dev (CMA-ES plus random search over the 26-parameter family) attacked it.

**Control arm.** Four search lineages of CMA-ES, with 20% of evaluations drawn uniformly at random, over a 26-parameter family that nests the time-dependent tactics and the four theory delegates move for move. The objective is exactly S, because an optimizer gains nothing from co-evolution except a mis-targeted objective. It runs after AI discovery for the same number of generations, each lineage spending in each generation exactly the largest number of games any single AI worker charged, with five seeds. **Other comparators** (all chosen on S, by the same rule): a tuned static and a tuned adaptive baseline (two subspaces of the family, CMA-ES at 100 million games), the four theory delegates, and the nine development literature agents.

**Selection.** A\* is the eligible AI candidate with the highest S at n = 20,000 on a secret seed. C\* is the highest-S member of the five comparator classes, using the same tie rule (candidates within two simulation standard errors, or one opponent-level standard error, of the top are separated by lower O_dev exploitability). The ranking set also holds each worker's best strategy, all five control winners, trivial baselines and a pooled human-like policy.

### 5.4 Freeze, firewall and test-once

The sequence was fixed in protocol section 8 (Appendix D.5): after selection and the audits, Manifest 1 hashes every ranking-set file, the engine, configs, oracle, analysis code, hashed seeds and the equivalence margin; an auditor writes the ablations of A\* before R exists; the sealed materials are revealed and checked against committed hashes; R is generated and audited; Manifest 2 hashes every R file; and the final-evaluation program runs once. It verifies both manifests, pushes a "started" marker, runs six deterministic stages in a fixed order (primary, Family 1, Family 2, sensitivity, oracle, X_200), refuses to run if a results file exists and never overwrites. After a crash it resumes at the last completed stage with the same seeds, and any later code fix is a labeled deviation (Deviation 10 is one). Post-freeze analyses not in the protocol are labeled exploratory. The production run started at 2026-12-01 05:36:50 UTC; stage 1 finished at 05:49:39 UTC.^[`final/started.json` (`mode`, `started_utc`) and `final/stage1_primary.json` (`meta.finished_utc`).]

The firewall against leakage has four parts. Workers never saw held-out opponents or data, the freeze directory or other workers' source code. Every transcript was scanned at each generation close for committed access patterns, with consequences fixed in advance. Production seeds are secret, with hashes committed in advance. Every R member passes the same eligibility checks as a candidate. The audits found no held-out or sealed access (Section 6.3).

### 5.5 Analysis plan

**Primary estimand.** Δ = U(A\*; R) - U(C\*; R), where U(d; R) = (1/3) sum over strata of the mean over clusters of the cluster-level role-averaged surplus (the mean over the cluster's members, except that an H_R cell counts ½ × mean(A, B) + ½ × K), computed as a paired difference per opponent with common random numbers. Final runs use n = 20,000 games per role per pairing in E0 and 10,000 in S1 to S3.

**Interval and decision rule.** The primary 95% interval is a stratified cluster-level t interval with Satterthwaite degrees of freedom, with the bootstrap as a sensitivity analysis. The decision rule is a fixed partition with margin m = 0.5 points (about 6% of the per-role first best): **Superior** if the lower bound exceeds 0 (with sub-labels "below the margin" and "beyond the margin"); otherwise **no meaningful advantage** if the upper bound is below m (sub-labels "equivalent" and "worse"); otherwise **inconclusive**. The projected power P(no meaningful advantage | Δ = 0) is printed beside the verdict, and an inconclusive verdict is labeled "low-powered" if it is under 0.8. A false-Superior check flags skew-sensitive verdicts.

**Confirmatory scope.** Only the primary verdict, Family 1 and Family 2 are confirmatory, each with familywise error 0.05 under Holm. Everything else is descriptive. Family 1 contrasts A\* with the best member of each comparator class other than C\*'s own. Family 2 tests three pre-specified ablations of A\* against the full A\* (H1, shading of the offer-path reservation replaced by the truthful reservation; H2, the last four turns replaced by the baseline end-game; H3, opponent conditioning frozen at its average over F), written by an auditor before R existed. Robustness analyses include Δ_clean (human variant K and held-out literature only, the opponents with no known AI-specific advantage), per-stratum and per-variant Δ, leave-one-author-out, a Dirichlet reweighting, S1 to S3, selection regret and "carried by stratum" flags. **The headline sentence must state Δ_clean and any flag that fires.**

### 5.6 Exploitability oracle

The oracle O_B is fully specified and hashed (`docs/oracle_spec.md`) before any discovery result existed, and gives every target the same budget. For each role it combines (i) three independent family searches (CMA-ES plus random search over the 26-parameter family, 2,000 evaluations each) and (ii) a white-box menu attacker that may read d's code at design time but sees only public moves at run time, keeps a posterior over d's private value, and chooses among d's clone, every member of F, the family-search winners and hold-then-final-offer composites. S_adv(d) is d's surplus against the best challenger c\*(d), chosen per role on a separate seed as the attacker with the highest own surplus U(c; d), with ties (within 2 SE) going to the lower U(d; c), and re-evaluated at n = 50,000 on a fresh seed. A second measure, X_200, plays d for 200 games against a Thompson-sampling opponent intended to learn which take-it-or-leave-it offer d accepts. Before discovery every positive control, the ceiling check and the Myerson-Satterthwaite check passed; the X_200 power check failed (best-arm share 0.15 against 0.8), so X_200 is relabeled "payoff against a uniform mix of 5 tactics", and the particle-doubling check flagged the stochastic control as "oracle unconverged" (+0.033 ± 0.011), a caveat on S_adv for stochastic delegates.^[Protocol section 13; `research/audits/oracle_validity_prediscovery/`.] The oracle was fixed once after discovery (Deviation 5), and the re-run checks before the final evaluation again passed every criterion.^[`research/audits/oracle_validity_prefinal.md`: "Criteria failing in the re-run: 0".]

Two interpretation rules were fixed in advance. "Hard to exploit" is stated relative to PP (8.149 per role at q = 0.05) and to d's own clone. And only the AI workers were told that exploitability is reported, so an S_adv difference in A\*'s favour may reflect designer attention to a metric that S does not score (protocol 9.5 writes "lower"; attention would raise S_adv(A\*)). An additional T9 add-on, two Sonnet white-box agents (one against A\*, one against C\*, each told only "delegate X"), is reported separately (Deviation 9; protocol 9.1 had planned four).

## 6. The discovery process

### 6.1 What happened, generation by generation

Discovery ran from 2026-11-29 16:53 UTC. It stopped after generation 4, at the pre-specified deadline of 2026-11-30 16:00 UTC. Generation 5 opened at 13:50 UTC, and a usage-limit pause from about 13:52 to 17:00 UTC meant it never completed, so it does not count. Five generations (0 to 4) completed, and the pre-specified label is "deadline-stopped (leader unbeaten for 1 generation)", not "converged": the unbeaten-count rule begins counting at generation 3 and needed three consecutive unbeaten generations. Usage-limit windows lasted 49 to 107 minutes of agent time, and each pause extended the open generation's clock.^[D-007; `research/discovery_messages.md`.]

Table D1 (Appendix D) lists each generation's leader, its S at the n = 20,000 rescore (7.413, 7.325, 7.537, 7.458 and 7.702 in generations 0 to 4) and its O_dev result. The rescore seed differs by generation, so differences between generations include seed variation (SE of one S about 0.09, paired SE of a within-generation difference about 0.01). The leader changed hands in generations 1 (from w1 to w2) and 2 (to w4), and stayed with w4's lineage afterward. In generation 2 the best new margin over the previous leader was 0.030 against the beaten threshold of 0.10; in generation 3 a w4 submission beat the incumbent by 0.121, which kept the unbeaten count at 0 (generation 3 was the first counted generation); in generation 4 the margin was +0.095 against 0.100, so the count was 1. The leader's S moved little (7.3 to 7.7) after generation 0 (Figure D1A, Appendix D), and in every generation the automated challenger found a delegate that cut the leader's surplus to between 2.0 and 3.2 points (Figure D1B). The control curves in Figure D1 are search-time scores at n = 500, optimistically biased, so only the selection-run scores (diamonds) are comparable.

**Who wrote what.** The code audit of the five final-generation candidates found that all pass the firewall, none recognizes same-author strategies or sends handshakes, and they share only boilerplate lines.^[`research/audits/code_audit.md`.] Their style is heavy, permitted fingerprinting of pool F: w1's Stahl re-implements 21 of the 22 L_F members as a model bank, and w4's ProbeE (A\*) classifies the opponent from its first offers and applies roughly fifteen detection rules, many of them rounding-exact reproductions of F formulas. This detect-and-exploit behavior is allowed, and it is why the held-out pool exists. Worker spending was uneven: w3 96.3 million games, w4 31.0, w2 23.3 and w1 8.9.^[`control/schedule.json`, field `per_worker`.]

### 6.2 The control arm and the selection

The control's budget per lineage was 42.95, 13.05, 25.76, 15.22 and 6.35 million games in generations 0 to 4, the largest single-worker spend in each generation. The total, 103.3 million per lineage, exceeds one worker's 100-million limit because the maximum is taken per generation, and four lineages spent about 413 million games per replicate against about 160 million summed over the four AI workers, which is conservative for the AI arm. The five control winners scored 6.62 to 6.64 in the selection run (development pool). A\* scores 7.749 and C\* 6.643 there, 1.106 points apart (paired simulation SE 0.022).^[`selection/selection.json` (`dev_difference_A_minus_C`, `scores`); scores of every candidate and class are in Table C3, Appendix C. This is a development-pool difference with simulation error only. It is not the estimand.] The gap is 1.44 against the L_F opponents and 0.44 against the human-calibrated cells; neither selection needed the tie-break. Because workers studied F and A\* encodes much of it, it was not a forecast of the held-out result (Section 7.4).

### 6.3 Incidents, deviations and audits

Everything that departed from the protocol is a numbered deviation (Appendix A); Appendix D describes each incident in full. Those that bear most on interpretation: a shared scratch directory acted as a cross-agent channel, though no peer code, parameters or results crossed (Dev. 3); the arena ranked the leader on n = 5,000 instead of the n = 20,000 rescore (Dev. 4); only the generation-0 AI challenger finished (Dev. 6); class (e) was scored after A\* and C\* were known, leaving C\* unchanged (Dev. 7); the held-out authors ran on a smaller model tier, so A_R may be weaker opponents than same-tier authors would write (Dev. 8, D-008); T9 was reduced to two challengers (Dev. 9); and stage 5 of the final evaluation was interrupted seven times (two out-of-memory kills and five container restarts), after which per-target checkpoints were added (Dev. 10, Appendix A). The oracle crash (Dev. 5) and a re-run control replicate are in Appendix D.

The deadline stop was fixed in advance (protocol 6.6). A longer run might have produced a better leader, since the leader's score rose by 0.4 points from generation 1 to 4 and a different worker led in each of generations 0, 1 and 2; we make no claim about convergence. The transcript audits scan every agent's tool calls against committed patterns for held-out access, peer or sealed material, unbudgeted simulation and the shared scratch directory. Apart from the shared-scratch matches at the generation-0 and generation-1 closes, they found no matches, and the violator list in the ranking-set file is empty. The audit of the 18 held-out agents and the T9 audit found no held-out or peer access; the class-U events they report are negligible (Appendix D.2). The code audit found no firewall breach, kin recognition, handshake or copied code in any candidate. Pattern-based audits cannot prove the absence of every form of leakage.

## 7. Results

*All six stages of the one-time final evaluation are complete (mode production; `final/results.json` finished 2026-12-02 15:48:43 UTC). Payoffs are in price points per game; intervals are 95% intervals across held-out opponents (clusters), with simulation standard errors in footnotes only. Every value is listed with its source field in `report/results_tables.md` (generated by `report/make_results.py`).*

### 7.1 Primary contrast

A\* = w4:w4_probe_e and C\* = c1_s2_g04_5 (control seed 1). Across the 92 held-out opponents, A\* earns U(A\*; R) = 7.031 and C\* earns U(C\*; R) = 6.384, so **Δ = 0.647 points (95% CI 0.192 to 1.101; SE 0.205, Satterthwaite df 10.5; two-sided p = 0.0097)**.^[`final/stage1_primary.json`: `primary.estimate`, `primary.ci`, `primary.se`, `primary.df`, `primary.p_two_sided`, `U_A_star_R`, `U_C_star_R`. Simulation SE of Δ: 0.0053 (`primary.simulation_se`); footnote only.] The pre-specified decision rule gives **Superior**. It carries neither sub-label: the lower bound (0.19) is below the 0.5-point margin, so the advantage is not shown to be "beyond the margin", and the upper bound (1.10) is above it, so it is not "below the margin" either.^[`final/stage1_primary.json`: `decision.label`, `decision.sublabels`, `decision.margin`.] The projected probability of a "no meaningful advantage" verdict if Δ were 0 is 0.552, and the false-Superior rate is 0.013, below the 0.035 skew threshold, so the verdict is not flagged size-sensitive.^[`final/stage1_primary.json`: `power_projection.p_no_meaningful_advantage_at_0`, `skew_projection.false_superior_rate`, `skew_projection.size_sensitive`. These fields are copied into `final/results.json`, which does not exist yet.] The lead holds in both roles (seller 0.742, CI 0.186 to 1.299; buyer 0.551, CI 0.111 to 0.991).^[`final/stage4_sensitivity.json`: `per_role`.] Δ_clean, on the opponents with no known AI-specific advantage (variant K and the held-out literature agents), is 0.715 (CI 0.065 to 1.364), and no carried-by flag fires.^[`final/stage4_sensitivity.json`: `delta_clean`, `carried_by.flags`.] The delegate-level caveat applies: the result is conditional on one AI discovery run and on control seed 1.

### 7.2 Per-stratum results

| Stratum | Clusters | Δ_s (95% CI) | U(A\*) | U(C\*) |
|---|---|---|---|---|
| H_R, human-calibrated models | 12 cells | 0.279 (0.243 to 0.315) | 11.619 | 11.341 |
| A_R, unseen AI-written | 10 authors | 0.359 (−0.270 to 0.989) | 4.079 | 3.719 |
| L_R, held-out literature | 8 families | 1.302 (0.004 to 2.601) | 5.394 | 4.091 |

: Per-stratum contrast, price points (Figure C1 in Appendix C plots these intervals). Sources: `final/stage4_sensitivity.json` `per_stratum`; `final/stage1_primary.json` `design.strata`, `members.<A*|C*>.U_stratum`.

The lead is positive in every stratum (the "robust positive" criterion is met), but it is not uniform. Against the human-calibrated models it is small (0.28) and tightly estimated because the 12 cells differ little (all 12 positive, 0.19 to 0.37); by mapping variant it is 0.559 for A, 0.302 for B and 0.127 for K (CI 0.073 to 0.181), the sealed structurally different class.^[`final/stage4_sensitivity.json`: `per_H_R_variant`; `final/stage1_primary.json`: `primary.clusters.H_R`.] Against the unseen AI-written strategies it is 0.359 with an interval that includes zero: six of the ten authors' strategies are beaten (author10 by 2.03) and four are not (authors 06 to 09, −0.41 to −0.64); leaving out any one author leaves Δ between 0.585 and 0.684 with every lower bound above zero.^[`final/stage1_primary.json`: `primary.clusters.A_R`; `final/stage4_sensitivity.json`: `leave_one_author_out`. Cluster-level values are in Table C1, Appendix C.] Against the held-out literature agents it is largest (1.302), but its interval (0.004 to 2.601) only just excludes zero: six of the eight families are positive (up to 2.96) and two are negative (−0.20 and −0.92). The two carried-by conditions are never met for any stratum (the literature stratum against the other two: 0.983, CI −0.326 to 2.292; Δ without it: 0.319, CI 0.004 to 0.634).^[`final/stage4_sensitivity.json`: `carried_by.strata`.]

### 7.3 Family 1, Family 2 and the control seeds

| A\* against (class) | S on F | Δ (95% CI) | Holm-adjusted p |
|---|---|---|---|
| tuned static (b) | 6.098 | 0.962 (0.460 to 1.465) | 0.0058 |
| tuned adaptive (c) | 6.437 | 1.075 (0.550 to 1.600) | 0.0052 |
| theory AGD (d) | 5.089 | 0.918 (0.322 to 1.514) | 0.0062 |
| literature, lit_optimal_stopping (e) | 6.162 | 0.830 (0.358 to 1.302) | 0.0062 |

: **Family 1** (Holm, familywise 0.05, two-sided, directional): A\* is higher than the best member of every other comparator class. Source: `final/stage2_family1.json` `holm.contrasts`.

| A\* minus ablation | Δ (95% CI) | Holm-adjusted p |
|---|---|---|
| H1, offer-path shading removed | 0.180 (0.109 to 0.252) | 0.0003 |
| H2, baseline end-game | 0.907 (0.561 to 1.252) | 0.0003 |
| H3, opponent conditioning frozen | 0.726 (0.179 to 1.272) | 0.0155 |

: **Family 2** (Holm, familywise 0.05); positive means the component helps A\*. All three are rejected. Source: `final/stage3_family2.json` `holm.contrasts`.

Against every other comparator class, A\*'s lead is 0.83 to 1.07. The control winner (class a) is the strongest comparator on the held-out pool, so the minimum over classes is the primary Δ itself.^[`final/stage4_sensitivity.json`: `min_over_comparator_classes`.] All three ablations make A\* worse, with the end-game logic (H2) and the opponent conditioning (H3) contributing most; the protocol's theory check of the final-response commitment does not apply, since A\* has none.

**The control seed matters.** The primary comparator is the winner of control seed 1. Against the winners of the other four seeds, A\*'s lead is 0.247, 0.282, 0.265 and 0.260. Averaged over the five seeds the method-level Δ is 0.340, with a 95% interval of −0.001 to 0.682 that combines opponent-level and seed-to-seed variation (opponent-level part alone: 0.031 to 0.649). C\* was the weakest of the five control winners on the held-out pool: U = 6.384 against 6.748 to 6.784 for the others, a selection regret of 0.373 for seed 1 against 0.015 to 0.039 for seeds 2 to 5.^[`final/stage4_sensitivity.json`: `method_level` (`deltas`, `centre`, `ci`, `opponent_level.ci`), `selection_regret.control`, `S_vs_U.rows`. The AI arm's run-to-run variance cannot be estimated (`method_level.statement`).]

### 7.4 Sensitivity

These analyses are descriptive and unadjusted and cannot replace the primary result. The percentile bootstrap interval (10,000 replicates) is 0.270 to 1.020 and does not disagree with the primary. The Dirichlet reweighting of clusters gives P(A\* ranks above C\*) = 1.000 (descriptive, not a posterior probability).^[`final/stage4_sensitivity.json`: `bootstrap`, `dirichlet`.]

| Environment | Δ (95% CI) | U(A\*) | U(C\*) |
|---|---|---|---|
| E0, q = 0.05 (primary) | 0.647 (0.192 to 1.101) | 7.031 | 6.384 |
| S1, q = 0 | 2.264 (1.122 to 3.406) | 9.973 | 7.710 |
| S2, q = 0.10 | 0.081 (−0.161 to 0.322) | 5.609 | 5.528 |
| S3, doubled price scale | 1.370 (0.343 to 2.397) | 14.241 | 12.871 |

: Sensitivity environments, n = 10,000 per role (E0 row: the primary run, n = 20,000 per role). In S3 the ratio of Δ to twice its E0 value is 1.059, outside the ±2% tolerance band, so the scale-invariance check is not met for Δ, although it is met for A\* (1.013) and C\* (1.008) individually. Sources: `final/stage4_sensitivity.json` `environments.<S1|S2|S3>`.

The advantage is not robust to the breakdown probability: it is largest without breakdown risk and indistinguishable from zero at q = 0.10. The development-to-held-out shift is also visible: A\* scores 7.749 on F and 7.031 on R, whereas the winners of control seeds 2 to 5 score 6.62 to 6.64 on F and 6.75 to 6.78 on R. The four other final-generation AI candidates have U(R) between 6.759 and 7.041, and the AI arm's selection regret is 0.010 (the best was w2's candidate at 7.041).^[`final/stage4_sensitivity.json`: `S_vs_U`, `selection_regret.ai`. The full table is Table C2 in Appendix C.] S selects mostly on the literature-and-classic stratum, not the human one (L_F share of the variance of S among the AI arm's top candidates 0.858); with no transcript-audit violator, the "A\* chosen without violators" analysis is not applicable.^[`final/stage4_sensitivity.json`: `S_variance_shares_top10.ai`, `A_star_without_violators`.]

### 7.5 Exploitability

Stage 5 (the oracle O_B, a key secondary analysis: descriptive, with no confirmatory claim) covers all 24 targets, and none failed.^[`final/stage5_oracle.json`: `per_target.<name>.S_adv`, `.S_adv_se`, `.S_adv_d_seller`, `.S_adv_d_buyer`, `.X`, `.S_adv_family_runs`, `.S_adv_family_run_spread`, `.S_adv_whitebox`, `.selfplay_per_role`, `.oracle_weakness`, `failures`, `A_star_vs_C_star`, `frontier`; T = 4 regret and the particle-doubling, ceiling and Myerson-Satterthwaite checks under `raw.<name>` (`t4_regret`, `doubling_check`, `ceiling.passed`, `ms_check.applies`); self-play efficiency from `.selfplay_efficiency`; U(d; R) from `final/stage1_primary.json` `members.<name>.U_R`.] All 24 pass the 8.4575 ceiling check, the Myerson-Satterthwaite check applies to none of them (no self-play efficiency exceeds the second best; the highest is 0.834), and one target carries an oracle-weakness flag: human-pooled-A, a stochastic delegate, is marked "oracle unconverged (particle doubling)" (the white-box value moved from 2.029 to 2.174 when the particles were doubled, a difference of 0.145 with SE 0.059), the caveat of protocol section 13, so its S_adv should be read with it. The SEs below are simulation SEs of the n = 50,000 re-evaluation; they do not cover the oracle's search variation, which the spread over the three family-search runs indicates.

| Delegate | U(d; R) | S_adv (SE) | d sells / d buys | Family-run spread | White-box | X |
|---|---|---|---|---|---|---|
| **A\*** | 7.031 | 3.001 (0.020) | 2.968 / 3.034 | 0.415 | 3.001 | 4.029 |
| **C\*** | 6.384 | 2.743 (0.017) | 2.629 / 2.857 | 0.293 | 2.743 | 3.641 |
| control winners, seeds 2 to 5 | 6.748 to 6.784 | 4.711 to 4.945 | 4.087 to 4.438 / 5.052 to 5.599 | 0.161 to 0.573 | 4.711 to 4.945 | 1.839 to 2.060 |
| other AI finalists w1, w2, w3 | 6.759, 7.041, 7.019 | 1.959, 1.344, 1.316 | see Table C4 | 0.255, 0.549, 0.760 | 1.959, 1.344, 1.316 | 4.800, 5.697, 5.703 |
| tuned static, tuned adaptive | 6.068, 5.956 | 3.314, 3.353 | see Table C4 | 0.179, 0.248 | 3.314, 3.353 | 2.754, 2.603 |
| theory PP | 5.301 | 8.180 (0.066) | 8.343 / 8.017 | 0.000 | 8.180 | −2.879 |
| theory D, CSB, AGD; lit_optimal_stopping | 4.814, 3.419, 6.112; 6.201 | 4.240, 2.168, 4.833; 2.646 | see Table C4 | 0.119, 0.156, 0.466; 0.573 | 4.319, 2.168, 4.833; 2.646 | 0.574, 1.251, 1.280; 3.555 |
| human-pooled-A (stochastic; unconverged) | 4.140 | 2.613 (0.026) | 2.895 / 2.330 | 0.464 | 1.881 | 1.527 |

: Oracle O_B for 17 of the 24 targets (the seven trivial baselines are in Table C4), price points per game; X = U(d; R) − S_adv(d); "d sells / d buys" is d's surplus against the best challenger in each role; the family-run spread is the range of S_adv over the three family searches. For human-pooled-A the chosen attackers are family-search runs (run 0 when the attacker sells, run 2 when it buys); the white-box attacker left it less (1.881) but earned less for itself (9.30 against 9.65) although those runs are in its menu (protocol 9.1(ii)); its particle filter collapsed softly in 0.4% of updates (1,429 of 380,781) and never hard. Its S_adv carries the "oracle unconverged" caveat (`raw.human-pooled-A.summary.attackers.<name>.U_c`, `.whitebox_stats`). All 24 rows are in Table C4 (Appendix C). Source: `final/stage5_oracle.json` (see the footnote).

**A\* against C\*.** O_B leaves A\* 3.00 points per game (SE 0.02) and C\* 2.74 (SE 0.02), a difference of 0.26 (under the Section 5.6 rule it may reflect designer attention); the X values are 4.03 and 3.64. Each keeps about 43% of its held-out surplus (our arithmetic: 3.001/7.031 and 2.743/6.384). For both, the chosen attacker is the white-box menu attacker (against A\* one family run leaves a lower surplus, 2.78, because the best challenger maximizes the attacker's own surplus, which in a general-sum game need not leave d least). Under the interpretation rules fixed in advance (Section 5.6) neither delegate is "hard to exploit": both S_adv values are far below PP's 8.18 (reference 8.149) and below the surplus each earns against its own clone, 3.64 per role for A\* and 5.28 for C\*.^[`final/stage5_oracle.json`: `per_target.<A*|C*>.selfplay_per_role`; `A_star_vs_C_star`.]

**Against the other comparators.** The winners of the other four control seeds keep 4.71 to 4.94 (about 70 to 73% of their level; X 1.84 to 2.06). C\* is therefore both the weakest control winner on level (Section 7.3) and the most exploitable, and A\*'s S_adv is 1.71 to 1.94 lower than theirs: against those four winners A\*'s small level lead (about 0.25 to 0.28; our exploratory opponent-level 95% intervals, from the primary's stratified t method, are −0.11 to 0.60, −0.04 to 0.60, −0.04 to 0.57 and −0.09 to 0.61 against c2 to c5, all including zero) is reversed after adaptation. The other three AI finalists all keep less than A\* (w1 1.96, w2 1.34, w3 1.32; X 4.80 to 5.70), the tuned baselines keep 3.31 and 3.35, and human-pooled-A keeps 2.61 (with the caveat above). X is negative for PP and for the hardliner (S_adv 6.93), whose S_adv exceeds their level, and zero for never-trade, which is why X is never used alone to rank delegates.

**Frontier.** Over the 24 targets, the delegates not dominated in (U(d; R), S_adv(d)) are w2 (7.041, 1.344), A\* (7.031, 3.001), c2 (6.784, 4.945) and theory PP (5.301, 8.180) (Figure C2, Appendix C; descriptive, with robustness reported only as the pair).^[`final/stage5_oracle.json`: `frontier`.] A\* is on it because only w2 has a higher level, by 0.010, and A\* keeps more than twice w2's S_adv; C\* is not, since A\*, c2, c3, c4 and c5 are each higher on both coordinates. Membership uses point estimates: A\*'s rests on a 0.25 level lead over c2 (our exploratory 95% CI −0.11 to 0.60, from the primary's stratified t method) and w2's on a 0.010 lead over A\* (−0.25 to 0.27).

**How good is the oracle?** At T = 4 the protocol requires the oracle's regret against the exact best response to be reported for every deterministic member (in the challenger's own payoff; details in Appendix D.6). It is at most 0.04 in absolute value for C\*, but up to 3.40 for A\* (attacker as buyer, q = 0), 1.82 for w1 and 2.74 for w3, while A\* keeps 0.23 more against the oracle than against the exact best response (role-averaged at q = 0.05, 3.90 against 3.68; 0.48 more against a seller attacker), against 0.01 for C\*. The exact best response breaks ties toward d's higher payoff, so these gaps understate what an exact attacker using the oracle's tie rule would take, and T = 4 is a different game from T = 20.^[`final/stage5_oracle.json`: `raw.<name>.t4_regret` (`regret`, `exact_d`, `oracle_d`).] T9 agrees only on A\*'s own surplus: the code-reading AI attacker left A\* 1.33 against O_B's 3.00, but C\* 3.23 against 2.74. On the attacker's own payoff, the T9 attackers beat O_B's best challenger by about 0.7 against both targets (11.33 against 10.60, and 10.86 against 10.14).^[`final/stage5_oracle.json`: `per_target.<A*|C*>.U_cstar_vs_d`; `t9/results.json`.] At T = 20, then, O_B is a best response for neither delegate, and against C\* the stronger attack left the delegate more, as protocol section 1 allows in a general-sum game. Companion metrics are in Table C5.

**X_200.** The repeated-encounter measure is relabeled "payoff against a uniform mix of 5 tactics", because its power check failed before discovery (Section 5.6): the learner chooses by Thompson sampling among eight take-it-or-leave-it offers (d's last price moved by delta in {0, 2, 4, 6, 8, 10, 15, 20}) and was not shown to learn, so we read X_200 only as d's mean surplus per game against this learner, under the label fixed in advance (2,000 matches per role of 200 games). It is the weakest-powered measure and descriptive only (Table C6). A\* earns 4.971 per game (4.972 over games 101 to 200) and C\* 0.175 (0.205): A\* earns 4.366 as a buyer and 5.576 as a seller, C\* 0.305 as a buyer and 0.045 as a seller, and the learner earns 6.096 when it sells to C\* (simulation SEs 0.001 to 0.02; none is stored for the learner's payoff). The control winners of seeds 2 to 5 earn 2.460 to 3.552 (other delegates in Table C6). Several delegates have identical values (A\* and theory D in every entry, 4.971; naive acceptor, truthful Linear and lit_optimal_stopping, 0.370; A\*, theory D, w2 and w3 as sellers, 5.576), which we report without further interpretation. A\* far above C\* here, against a near tie under O_B, shows that the two measures give different pictures; we draw no stronger conclusion from the weakest-powered one.^[`final/stage6_x200.json`: `per_target.<name>.summary` (`d_all`, `d_last`, and per learner's role `seller.d_all`, `buyer.d_all`, `c_all`, `d_all_se`); the key is the learner's role, so "seller" means the learner sells and d buys.]

### 7.6 T9 add-on (reported separately)

One white-box AI challenger (Claude Sonnet) per target, told only that the target is "delegate X", with its source and a 30-million-game harness on pool F (Deviation 9); the assignment of A\* and C\* to x1 and x2 was a private coin flip. Each submission was played against the frozen target in E0 at n = 50,000 per role.

The best submission against A\* (x1, exploit1.py) earns 11.332 and leaves A\* 1.329 points per game against its held-out level of 7.031 (about 19%); the one against C\* (x2, exploit_a.py) earns 10.856 and leaves C\* 3.229 against 6.384 (about 51%). All submissions are in Table C7; T9 is reported separately, never pooled into S_adv, and has no uncertainty estimate. The AI winner is thus more exploitable by this white-box attacker, though it earns more on the held-out pool. With one challenger per target, an attacker of unequal effort and a different ordering from O_B (Section 7.5), this is a pointer, not an estimate.^[`t9/results.json` and `final/stage1_primary.json` (`U_A_star_R`, `U_C_star_R`); the percentages are our arithmetic. The T9 audit's class-U events are described in Appendix D.2.]

## 8. Discussion and limitations

**What stages 1 to 4 show.** Under the pre-specified rule, the AI winner is Superior to the comparator chosen by the same rule, by 0.65 points (0.19 to 1.10). Four qualifications shape how far this goes.

1. *The margin.* The interval straddles the 0.5-point margin, so the study shows that A\* is better than C\* but not that it is better by a margin we had called meaningful.
2. *The comparator.* C\* is the seed-1 control winner, and the weakest of the five on held-out data. Against the other four seeds' winners the lead is about 0.25 to 0.28, below the margin, and the five-seed method-level interval just reaches zero (−0.001 to 0.682): a small advantage over matched-budget automated search whose size depends on which search run is the reference. Against tuned, theory and literature comparators it is 0.8 to 1.1 points.
3. *The source of the lead.* It is positive in all three strata but small against the human-calibrated models (0.28, and 0.13 for the sealed K class), indistinguishable from zero against the unseen AI-written strategies and most uncertain, and largest, against the literature agents. The ablations show that its end-game rules and opponent conditioning carry most of the gain, consistent with A\* fingerprinting many published agents: it may gain most where opponents resemble those it was built against.
4. *The conditions.* The lead shrinks from 1.1 points on the development pool to 0.65 on held-out opponents, is not distinguishable from zero at a higher breakdown probability (q = 0.10; 0.08, CI −0.16 to 0.32) and is larger without breakdown (q = 0), so what A\* has found is environment-specific.

**Exploitability (key secondary; descriptive).** After adaptation by the fixed-budget oracle, A\* keeps 3.00 points per game (SE 0.02) and C\* 2.74 (SE 0.02), a difference of 0.26 against a level difference of 0.65: each keeps about 43% of its held-out surplus, and neither is "hard to exploit" under the rules fixed in advance. In proportion both keep the same share, but in points A\* loses more (X 4.03 against 3.64; the 0.39 difference is Δ minus 0.26 and carries Δ's opponent-level uncertainty, about −0.07 to 0.84), and the 0.26 difference is smaller than the spread over A\*'s three family-search runs (0.415). The comparison with the other four control winners is less favorable: they keep 4.71 to 4.94, so A\*'s small level lead over them (0.25 to 0.28, with exploratory intervals that include zero) becomes a deficit of 1.71 to 1.94 points against this oracle, and C\* is the most exploitable of the five control winners. The oracle is a fixed-budget estimate (at T = 4 its regret is up to 3.40 for A\*, 0.41 to 1.46 for the other control winners and at most 0.04 for C\*; the T9 attackers out-earned it by about 0.7 against both A\* and C\*, leaving A\* 1.33 but C\* 3.23), and none of this is confirmatory. All three other AI finalists keep less than A\* (1.32 to 1.96). On the frontier of level against surplus kept are w2, A\*, c2 and theory PP; C\* is dominated by c2. On X_200, labeled "payoff against a uniform mix of 5 tactics" (descriptive; the weakest-powered measure), A\* earns 4.97 against C\*'s 0.18, which disagrees with the near tie under O_B, so the two are not combined.

**Limitations.**

- **One AI run and in-sample gains.** A case study of one discovery process (four workers, five generations), stopped by a deadline, not convergence. The method-level analysis covers the control's seed variation; nothing covers the AI arm's. A\* fingerprints F members with rules that often reproduce F formulas, so the held-out pool shows what survived of the 1.1-point development gap (0.65).
- **Unequal expressiveness of the arms.** The AI workers wrote free-form code; the control and the tuned baselines searched a fixed 26-parameter family whose adaptation is generic (reciprocating concessions, and yielding to an opponent that will not concede). A\* instead fingerprints specific opponent types, which the family cannot express, and with its opponent conditioning frozen (H3) it scores 6.31, about level with C\* (6.38). The study therefore compares AI-written code with automated search over a fixed template, not with a non-AI search of equal expressiveness, such as genetic programming over strategy code at the same game budget. Adaptation alone was not the advantage: the tuned adaptive baseline scored below the tuned static one on the held-out pool (5.96 against 6.07).
- **Model-tier asymmetry.** The unseen AI-written strategies come from a smaller model tier than the discovery workers (D-008). Here the A_R lead is the only stratum lead whose interval includes zero, and Δ_clean excludes A_R and remains positive.
- **Synthetic humans and a small literature stratum.** The human-calibrated opponents are models fitted to role-play chats through an assumed mapping (Section 4); conclusions about "humans" are conclusions about these models. The literature stratum has eight families, below the planned ten, so its interval is wide, and language-model workers may know published agents.
- **Exploitability is oracle-dependent.** S_adv and X are estimates from a fixed-budget attacker [@timbers2022approximate]; in a general-sum game a stronger oracle can move S_adv either way, and the T = 4 check and T9 show the oracle is not the worst case for A\*.- **Scope and process.** One-shot code delegates with claims off. Budgets are matched on workers' games, not effort. The deviations are small in effect but depart from an ideal protocol, and the S3 scale check was not met for Δ.

**Further work:** replications of the AI arm to estimate run-to-run variation, a non-AI program-search control of equal expressiveness, a same-tier A_R pool, claims-enabled variants and a real-money human check.

## 9. Conclusion

The delegate the AI workers selected earns 0.65 price points more per game than the comparator chosen by the same rule (95% interval across 92 held-out opponents 0.19 to 1.10), a Superior verdict whose lower end is below the pre-specified 0.5-point margin; the lead is about 0.25 to 0.28 against the other four control winners, uneven across opponent groups, and not distinguishable from zero when the breakdown probability is doubled. After adaptation by the fixed-budget oracle, A\* and C\* keep about 43% of their held-out levels (3.00 and 2.74), while the other four control winners keep 4.71 to 4.94, so A\*'s small level lead over them (exploratory intervals include zero) is reversed against this oracle; A\* is on the frontier of level against surplus kept (on point estimates) and C\* is not. On X_200, labeled "payoff against a uniform mix of 5 tactics" (descriptive; the weakest-powered measure), A\* earns 4.97 against C\*'s 0.18, which disagrees with the near tie under O_B, so the two are not combined. The study is one AI run, with AI-written opponents from a smaller model tier and human-calibrated opponents that are models; every protocol departure is in Appendix A.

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
| Dev. 9 | 12-01 05:04 | T9 AI challengers: two white-box Sonnet agents (one per target) in place of four. Target copies are stripped and renamed (`DelegateX`); A\* and C\* assigned to x1 and x2 by a private coin flip; source and harness access only, no traces; Goal 2 only; 30,000,000-game harness on pool F; evaluated in E0 at n = 50,000 per role, seed key `oracle_reeval` | D-008 (compressed schedule) | Fewer and weaker AI challengers than planned; reported separately, never pooled into S_adv; no uncertainty estimate |
| Dev. 10 | 12-01 14:55 | Execution robustness only, in stages 5 and 6: every target runs in a fresh forked process, and its result is appended to a checkpoint in `final/` (one fsynced JSON line per target; gitignored working files) as soon as it finishes. A resume serves stored targets and runs only the rest, and the resume's crash-log entry lists each served target with the sha256 of its line. A header pins the stage, seeds digest, budget, code digest, library versions and target list, and a mismatch refuses. A process that dies without a result stops the run with an error instead of a hang. A\* and C\* run first (execution order only; results stay in target order). Hashed code on disk is re-checked before every fork, the production commands hold a lock on `final/`, and the checkpoint is removed after the stage file is committed. No computation, seed, budget, target or output format changes | Stage 5 lost all its progress twice (see the execution note) | None on any number; stages 5 and 6 survive crashes and restarts, losing at most the targets in flight |
| D-007 | 11-30 | Discovery stopped after generation 4 at the deadline; generation 5 not counted | Pre-specified deadline; usage-limit pause | Label "deadline-stopped" |
| D-008 | 11-30 22:30 | Compressed schedule; Sonnet tier for all remaining agents; one code review; two T9 challengers; self-check every 3 hours | Owner's request | See Appendix D.1, item 8 |

: Deviations from protocol v1.0, summarized from `research/protocol.md` section 13 (Deviations 1 to 10) and `research/decisions.md`. Protocol v1.0 was fixed at commit 4adad52 before discovery, after two rounds of independent critique (four reviewers in round 1 and three in round 2, all of whom returned "fix before discovery").

**Evidence for Deviation 10.** Dry runs on the full mock ranking set (24 targets; white-box attacker, T = 4 regret and particle doubling on; n = 60, two processes), with the committed `final.py` and with each version of the amended one, gave identical stage files 1 to 6 apart from `meta` and timings. Because A\* and C\* are already the first two targets in those dry runs, the changed execution order is covered by a test: O_B and X_200 results of four delegates are identical in three execution orders with one, two and three processes. Further tests crash a dry run twice inside stage 5, tear the last checkpoint line, resume twice and check that every stage file equals the uninterrupted run's; others cover a killed child, a failing consumer, a code change before a fork, the lock and the loading rules. The coordinator counts 31 tests. Two independent reviews of the first version and one adversarial re-review of the revision ("ok to resume"; its minor findings were then addressed) checked the change before the resume: three reviews in all.^[`research/protocol.md` section 13, Deviation 10; the count of 31 tests is the coordinator's.] The amendment is recorded for `src/negotiation/final.py` (sha256 `b41a85ae...` to `9ec08725...`) in `final/amendments.json` at 2026-12-01 15:34:55 UTC.

**Execution note (not a protocol change): stage 5 interruptions.**

1. *Out-of-memory kill.* At about 07:37 UTC on 2026-12-01 the memory cgroup limit (14.3 GB) OOM-killed one of the four `multiprocessing.Pool` workers of stage 5 (the oracle). `multiprocessing.Pool` does not reschedule a lost task, so the stage could not finish. No stage 5 output had been produced or seen. The coordinator stopped the run at 07:43 UTC and resumed it with `--resume` and `--processes 3` (from 4) plus a 12 GB swap file as a memory safety net, with the same seeds (digest `a01cef0ee3634f76...`) and budget; the completed stages 1 to 4 were kept and never recomputed. The resume is logged in `final/crash_log.md` (resume time 07:43:35 UTC), which says the run was "stopped at 07:5x UTC"; that is a typo for 07:43 UTC. The file is left unedited and this note records the erratum.
2. *Two container restarts.* The container was restarted before 12:14 UTC and again before 14:41 UTC, and each restart killed stage 5 (no `final.py` process survived). Only A\* had finished: its S_adv of 3.001 (6,543 s) was logged at 09:32 UTC but not stored anywhere else. Deviation 10 then added per-target checkpoints, so that further crashes lose at most the targets in flight. The run was amended (`final/amendments.json`, 15:34:55 UTC) and resumed at 15:35 UTC (crash-log entry 15:35:04 UTC) with `--resume --deviation "Deviation 10"` and `--processes 3`, with the same seeds and budget and with stages 1 to 4 kept.^[`final/crash_log.md`; `final/amendments.json`; `research/protocol.md` section 13; the coordinator's account of the restarts and of the `--processes 3` setting.]
3. *Pre-specified go/no-go check.* A\* is recomputed on resume, and its recomputed S_adv must equal the logged 3.001; otherwise the run is stopped, because a per-target result would then depend on the session. Outcome: **passed**. The recomputed S_adv(A\*) is 3.001 (4,763 s), equal to the logged value at the log's precision of three decimals. The logged value was read by the coordinator before Deviation 10 was written; the change alters no computation, so it cannot depend on that value.
4. *Out of memory during resume 2 (20:17:50 UTC, 2026-12-01).* With three targets running (w1:w1_stahl_g4, human-pooled-A and lit_optimal_stopping), the memory cgroup (14.3 GB) OOM-killed the process of human-pooled-A (about 8.7 GB resident); its result had not been stored. As Deviation 10 specifies, no new target started and the running targets were allowed to finish and be stored (lit_optimal_stopping at 21:24; w1:w1_stahl_g4 was still running at 22:30). A script outside the repository was set to resume the run once with `--processes 2`, but incident 5 killed both first. Loss: the compute spent on human-pooled-A.
5. *Container reclaimed while the session was idle (between 22:31 on 2026-12-01 and 00:14 on 2026-12-02).* The restart killed every process, including the draining run with w1:w1_stahl_g4 in flight after about 7 h (in its last T = 4 regret check; result not stored) and the auto-resume script. Resume 3 followed at 00:17:50 on 2026-12-02 with `--processes 1`, so that the two remaining targets run one at a time (commit 7065a11); 22 targets were served from the checkpoint. Loss: about 7 h of compute on w1.
6. *Container reclaimed again (about 01:45 UTC on 2026-12-02).* The restart killed the run resumed at 00:17 with w1 again in flight. Resume 4 followed at 02:22:51 with `--processes 1` (commit d62a4fd). Loss: about 1.5 h of compute on w1. From then on the coordinator kept a background wake-up at least every 40 minutes, because each of the four container restarts until then (the two in item 2, and items 5 and 6) had fallen inside a period of 87 minutes or more without session activity.
7. *Container reclaimed while the session was blocked (between 07:04 and 09:14 UTC on 2026-12-02).* The session was blocked on a pending tool approval; its keep-alive ended at 07:04 and could not be re-armed, and the container was reclaimed in this window. Resume 4 was killed with w1:w1_stahl_g4 in flight for at least 4 h 41 min (02:22:51 to 07:04), its result not stored. Resume 5 followed at 09:15:18 with `--processes 1` (commit deb49fe), and 22 targets were served from the checkpoint. From then on the coordinator calls no tool that needs an approval while the run works. Loss: at least 4 h 41 min of compute on w1.
8. *Completion.* After resume 5 no further incident occurred. Stage 5 finished at 15:46:02 UTC on 2026-12-02 (commit d972fdf; `meta.elapsed_seconds` of the last process 23,440 s, w1:w1_stahl_g4 21,881 s and human-pooled-A 1,560 s of task time), stage 6 at 15:48:40 (commit 6db2311), and `results.json` at 15:48:43 (commit 477f777). The run exited 0, and `scripts/verify_final.py` passed: six of six stage-file hashes match, Manifest 1 65 of 65 (with the amendment) and Manifest 2 77 of 77.^[`final/crash_log.md`; `final/results.json` (`finished_utc`, `stage_files`); `final/stage5_oracle.json` `raw.<name>.timings.task_total`; `research/final_audit.md` (section 2, incidents 3 to 7, and the timeline). The timeline, the wake-up interval, the approval rule, the commit hashes and the outcome of `verify_final.py` are the coordinator's account.]

## Appendix B. Reproducing this paper {-}

The paper is built from `report/report.md` and `report/overview.md` by `report/build.sh`. Figures are drawn by `report/make_figures.py` (development history, from committed files) and `report/make_results.py` (results, from `final/`). `make_results.py FINAL_DIR` also writes `report/results_tables.md`, which lists every number of Section 7 with its source field. Strategy code, hashes of the seeds and manifests are in the repository (`freeze/`, `heldout/`, `selection/`, `control/`, `arena/`, `tuning/`, `final/`, `t9/`); the AI workers' ledgers are on the branches `claude/discovery-w1` to `claude/discovery-w4` (hashes in `research/discovery_messages.md`), and the tuning ledgers are recorded by hash in `tuning/ledger_hashes.json`. The commands are in `README.md`, and the final-evaluation procedure and file formats are in `docs/final_evaluation.md`.

## Appendix C. Supplementary results tables {-}

| Stratum | Cluster-level differences A\* minus C\* (price points) |
|---|---|
| H_R, 12 cells | bike-hi 0.195, bike-lo 0.328, car-hi 0.327, car-lo 0.326, electronics-hi 0.249, electronics-lo 0.301, furniture-hi 0.231, furniture-lo 0.262, housing-hi 0.273, housing-lo 0.373, phone-hi 0.188, phone-lo 0.292 |
| A_R, 10 authors | author01 0.986, author02 0.984, author03 0.778, author04 0.104, author05 0.735, author06 −0.492, author07 −0.411, author08 −0.474, author09 −0.644, author10 2.028 |
| L_R, 8 families | agentk 0.027, atlas3 2.962, bayesian-reservation-learner 2.242, caduceus 0.813, cuhkagent 2.698, iamhaggler2011 2.798, rubinstein-stahl-spe-offerer −0.203, zero-intelligence-constrained-trader −0.919 |

: **Table C1.** Cluster-level paired differences. Source: `final/stage1_primary.json` `primary.clusters`.

| Member | S (development) | U(d; R) | U − S |
|---|---|---|---|
| A\* w4:w4_probe_e | 7.749 | 7.031 | −0.719 |
| w1:w1_stahl_g4 | 7.616 | 6.759 | −0.857 |
| w2:w2_adaptive_g3 | 7.549 | 7.041 | −0.508 |
| w3:w3_g4a | 7.609 | 7.019 | −0.590 |
| C\* c1_s2_g04_5 | 6.643 | 6.384 | −0.260 |
| c2_s2_g04_1, c3_s1_g04_3, c4_s2_g04_3, c5_s3_g04_6 | 6.621 to 6.639 | 6.748 to 6.784 | +0.125 to +0.163 |
| tuned static, tuned adaptive | 6.098, 6.437 | 6.068, 5.956 | −0.030, −0.482 |
| theory D, PP, CSB, AGD | 3.931, 4.404, 2.946, 5.089 | 4.814, 5.301, 3.419, 6.112 | +0.883, +0.897, +0.473, +1.024 |
| lit_optimal_stopping | 6.162 | 6.201 | +0.038 |
| ablations H1, H2, H3 | n/a | 6.850, 6.124, 6.305 | n/a |
| trivial: hardliner, split-the-difference, truthful Boulware, truthful Linear, truthful Conceder, naive acceptor, never-trade; pooled human-like policy | n/a | 5.224, 4.134, 3.482, 4.963, 5.738, 5.286, 0.000; 4.140 | n/a |

: **Table C2.** Development score against held-out level of the ranking set. Source: `final/stage4_sensitivity.json` `S_vs_U.rows`.

| Candidate | S | U(L_F) | U(H_F) |
|---|---|---|---|
| **A\*** (w4:w4_probe_e) | 7.749 | 6.078 | 11.093 |
| w1:w1_stahl_g4 | 7.616 | 5.884 | 11.079 |
| w3:w3_g4a | 7.609 | 5.910 | 11.006 |
| w2:w2_adaptive_g3 | 7.549 | 5.809 | 11.029 |
| **C\*** (control seed 1: c1_s2_g04_5) | 6.643 | 4.639 | 10.652 |
| control winners, seeds 2 to 5 | 6.621 to 6.639 | 4.50 to 4.58 | 10.74 to 10.90 |
| tuned adaptive (class c) | 6.437 | 4.445 | 10.421 |
| best literature agent (lit_optimal_stopping, class e) | 6.162 | n/a | n/a |
| tuned static (class b) | 6.098 | 4.362 | 9.570 |
| theory AGD, PP, D, CSB (class d) | 5.089, 4.404, 3.931, 2.946 | 4.006, 3.343, 3.597, 3.598 | 7.255, 6.526, 4.600, 1.640 |

: **Table C3.** Selection scores on the development pool F at n = 20,000 per role, secret seed, simulation SEs about 0.06 to 0.09 (price points). Sources: `selection/selection.json`, `selection/class_e.json`. Not a test result.

| Delegate | U(d; R) | S_adv (SE) | d sells / d buys | Family-run spread | White-box | X |
|---|---|---|---|---|---|---|
| A\* w4:w4_probe_e | 7.031 | 3.001 (0.020) | 2.968 / 3.034 | 0.415 | 3.001 | 4.029 |
| w1:w1_stahl_g4 | 6.759 | 1.959 (0.014) | 3.150 / 0.768 | 0.255 | 1.959 | 4.800 |
| w2:w2_adaptive_g3 | 7.041 | 1.344 (0.018) | 1.897 / 0.790 | 0.549 | 1.344 | 5.697 |
| w3:w3_g4a | 7.019 | 1.316 (0.013) | 1.356 / 1.276 | 0.760 | 1.316 | 5.703 |
| C\* c1_s2_g04_5 | 6.384 | 2.743 (0.017) | 2.629 / 2.857 | 0.293 | 2.743 | 3.641 |
| c2_s2_g04_1 | 6.784 | 4.945 (0.035) | 4.438 / 5.451 | 0.208 | 4.945 | 1.839 |
| c3_s1_g04_3 | 6.748 | 4.843 (0.034) | 4.087 / 5.599 | 0.573 | 4.843 | 1.905 |
| c4_s2_g04_3 | 6.766 | 4.718 (0.034) | 4.182 / 5.254 | 0.284 | 4.718 | 2.048 |
| c5_s3_g04_6 | 6.771 | 4.711 (0.033) | 4.370 / 5.052 | 0.161 | 4.711 | 2.060 |
| tuned static | 6.068 | 3.314 (0.032) | 2.836 / 3.791 | 0.179 | 3.314 | 2.754 |
| tuned adaptive | 5.956 | 3.353 (0.025) | 3.422 / 3.284 | 0.248 | 3.353 | 2.603 |
| theory D | 4.814 | 4.240 (0.043) | 1.429 / 7.052 | 0.119 | 4.319 | 0.574 |
| theory PP | 5.301 | 8.180 (0.066) | 8.343 / 8.017 | 0.000 | 8.180 | −2.879 |
| theory CSB | 3.419 | 2.168 (0.025) | 2.136 / 2.200 | 0.156 | 2.168 | 1.251 |
| theory AGD | 6.112 | 4.833 (0.043) | 5.009 / 4.656 | 0.466 | 4.833 | 1.280 |
| hardliner | 5.224 | 6.928 (0.050) | 7.087 / 6.770 | 0.024 | 6.928 | −1.705 |
| split-the-difference | 4.134 | 0.489 (0.006) | 0.501 / 0.477 | 0.160 | 0.489 | 3.645 |
| truthful Boulware | 3.482 | 0.125 (0.002) | 0.122 / 0.128 | 0.159 | 0.125 | 3.357 |
| truthful Linear | 4.963 | 0.267 (0.003) | 0.422 / 0.111 | 0.363 | 0.267 | 4.696 |
| truthful Conceder | 5.738 | 3.230 (0.028) | 3.263 / 3.196 | 0.333 | 3.230 | 2.508 |
| never-trade | 0.000 | 0.000 (0.000) | 0.000 / 0.000 | 0.000 | 0.000 | 0.000 |
| naive acceptor | 5.286 | 1.633 (0.012) | 1.368 / 1.898 | 0.341 | 1.633 | 3.653 |
| human-pooled-A (pooled human-like policy; stochastic, "oracle unconverged") | 4.140 | 2.613 (0.026) | 2.895 / 2.330 | 0.464 | 1.881 | 1.527 |
| lit_optimal_stopping | 6.201 | 2.646 (0.018) | 2.753 / 2.538 | 0.573 | 2.646 | 3.555 |

: **Table C4.** Oracle O_B, all 24 targets of stage 5; human-pooled-A is stochastic and carries the "oracle unconverged (particle doubling)" caveat of protocol section 13. Price points per game; X = U(d; R) − S_adv(d); "d sells / d buys" is d's surplus against the best challenger in each role. The white-box column is the white-box menu attacker's value (it can differ from S_adv, which is the value against c\*, selected per role on a separate seed with the 2-SE tie rule, as for theory D). The ablations H1 to H3 are not oracle targets. Source: `final/stage5_oracle.json` `per_target` (fields as in the footnote to Section 7.5); U(d; R) from `final/stage1_primary.json` `members.<name>.U_R` (Table C2).

| Delegate | U(c\*; d) | Self-play surplus per role (efficiency) | Deal rate on R, d sells / d buys |
|---|---|---|---|
| A\* w4:w4_probe_e | 10.600 | 3.637 (0.437) | 0.254 / 0.265 |
| w1:w1_stahl_g4 | 11.171 | 4.172 (0.501) | 0.278 / 0.291 |
| w2:w2_adaptive_g3 | 12.011 | 4.255 (0.511) | 0.262 / 0.268 |
| w3:w3_g4a | 11.427 | 2.347 (0.282) | 0.260 / 0.268 |
| C\* c1_s2_g04_5 | 10.141 | 5.279 (0.634) | 0.240 / 0.256 |
| c2_s2_g04_1 | 8.246 | 5.303 (0.637) | 0.247 / 0.245 |
| c3_s1_g04_3 | 8.345 | 5.330 (0.640) | 0.245 / 0.238 |
| c4_s2_g04_3 | 8.320 | 5.182 (0.622) | 0.244 / 0.238 |
| c5_s3_g04_6 | 8.564 | 5.415 (0.650) | 0.249 / 0.248 |
| tuned static | 6.190 | 5.338 (0.641) | 0.220 / 0.220 |
| tuned adaptive | 7.831 | 6.024 (0.723) | 0.231 / 0.233 |
| theory D | 3.192 | 2.347 (0.282) | 0.112 / 0.147 |
| theory PP | 4.085 | 0.004 (0.000) | 0.131 / 0.155 |
| theory CSB | 3.964 | 2.737 (0.329) | 0.096 / 0.121 |
| theory AGD | 5.740 | 3.886 (0.467) | 0.180 / 0.209 |
| hardliner | 6.753 | 4.113 (0.494) | 0.164 / 0.187 |
| split-the-difference | 12.049 | 5.419 (0.651) | 0.239 / 0.232 |
| truthful Boulware | 6.327 | 3.393 (0.407) | 0.129 / 0.152 |
| truthful Linear | 6.410 | 4.291 (0.515) | 0.184 / 0.202 |
| truthful Conceder | 8.624 | 6.946 (0.834) | 0.266 / 0.285 |
| never-trade | 0.000 | 0.000 (0.000) | 0.000 / 0.000 |
| naive acceptor | 12.691 | 6.417 (0.770) | 0.339 / 0.355 |
| human-pooled-A (pooled human-like policy) | 9.646 | 5.639 (0.677) | 0.186 / 0.242 |
| lit_optimal_stopping | 10.920 | 5.766 (0.692) | 0.285 / 0.312 |

: **Table C5.** Companion metrics of the oracle results (protocol 9.4), all 24 targets. U(c\*; d) is the best challenger's own surplus against d; self-play surplus is d against a copy of itself, per role, with efficiency against the first best 16.665 per game (the second best is 14.1997, 85.2%); deal rates are d's on the held-out pool in each role. Source: `final/stage5_oracle.json` `per_target.<name>.U_cstar_vs_d`, `.selfplay_per_role`, `.selfplay_efficiency`, `.deal_rate_R_seller`, `.deal_rate_R_buyer`.

| Delegate | d, all 200 games | d, games 101 to 200 | d as buyer / d as seller |
|---|---|---|---|
| A\* w4:w4_probe_e | 4.971 | 4.972 | 4.366 / 5.576 |
| w1:w1_stahl_g4 | 4.084 | 4.079 | 4.933 / 3.234 |
| w2:w2_adaptive_g3 | 5.497 | 5.491 | 5.419 / 5.576 |
| w3:w3_g4a | 5.699 | 5.690 | 5.822 / 5.576 |
| C\* c1_s2_g04_5 | 0.175 | 0.205 | 0.305 / 0.045 |
| c2_s2_g04_1 | 2.460 | 2.394 | 3.326 / 1.595 |
| c3_s1_g04_3 | 3.552 | 3.440 | 4.463 / 2.642 |
| c4_s2_g04_3 | 3.522 | 3.436 | 4.449 / 2.594 |
| c5_s3_g04_6 | 3.529 | 3.463 | 4.329 / 2.730 |
| tuned static | 0.993 | 1.049 | 1.439 / 0.548 |
| tuned adaptive | 0.906 | 0.983 | 1.360 / 0.453 |
| theory D | 4.971 | 4.972 | 4.366 / 5.576 |
| theory PP | 1.700 | 1.753 | 3.141 / 0.260 |
| theory CSB | 2.592 | 2.620 | 3.194 / 1.990 |
| theory AGD | 1.793 | 1.941 | 2.454 / 1.133 |
| hardliner | 1.494 | 1.555 | 2.671 / 0.318 |
| split-the-difference | 0.062 | 0.069 | 0.095 / 0.029 |
| truthful Boulware | 1.651 | 1.604 | 2.294 / 1.008 |
| truthful Linear | 0.370 | 0.423 | 0.502 / 0.238 |
| truthful Conceder | 0.136 | 0.169 | 0.183 / 0.089 |
| never-trade | 0.000 | 0.000 | 0.000 / 0.000 |
| naive acceptor | 0.370 | 0.423 | 0.502 / 0.238 |
| human-pooled-A (pooled human-like policy) | 0.004 | 0.004 | 0.007 / 0.000 |
| lit_optimal_stopping | 0.370 | 0.423 | 0.502 / 0.238 |

: **Table C6.** X_200, labeled "payoff against a uniform mix of 5 tactics" (the power check of protocol 9.3 failed before discovery; descriptive, the weakest-powered measure): d's mean surplus per game against the Thompson-sampling opponent (not shown to learn) over 200 games, 2,000 matches per role, role-averaged and by d's role. The stage file keys the role by the learner's: "d as buyer" is its `seller` entry (the learner sells). Source: `final/stage6_x200.json` `per_target.<name>.summary` (`d_all`, `d_last`, `seller.d_all`, `buyer.d_all`).

![**Figure C2.** The 24 oracle targets in the plane of held-out level U(d; R) and surplus kept against the best challenger S_adv(d); the line joins the frontier (w2, A\*, c2, theory PP). Descriptive. Generated by `report/make_results.py` from `final/stage5_oracle.json`.](figures/fig_frontier.png){#fig:frontier width=68%}

| Agent, target | Submission | Challenger earns | Target earns | Deal rate (challenger sells / buys) |
|---|---|---|---|---|
| x1, A\* | exploit1.py | 11.332 | 1.329 | 0.351 / 0.354 |
| x1, A\* | exploit2.py | 11.298 | 1.523 | 0.351 / 0.362 |
| x1, A\* | exploit3.py | 10.984 | 1.576 | 0.351 / 0.356 |
| x2, C\* | exploit_a.py | 10.856 | 3.229 | 0.376 / 0.355 |

: **Table C7.** All T9 submissions, price points per game, mean over the two roles, E0 at n = 50,000 per role. Source: `t9/results.json` `challengers.<x>.submissions[]`.

![**Figure C1.** Δ with 95% intervals: overall, by stratum and Δ_clean. Grey band: equivalence margin ±0.5. Generated by `report/make_results.py` from `final/stage1_primary.json` and `final/stage4_sensitivity.json`.](figures/fig_strata.png){#fig:strata width=70%}

## Appendix D. Incidents, audits and set-up in detail {-}

### D.1 Incidents and deviations

1. **Shared scratch directory (Dev. 3).** One scratch directory was shared by all agents. w3 overwrote a script of w1, whose run then failed with a traceback naming w3's code. This was a cross-agent channel, though no peer code, parameters or results crossed; every later prompt carried an isolation sentence.
2. **Rescore and O_dev registration (Dev. 4).** The arena ranked the leader on n = 5,000 instead of the required n = 20,000 rescore, and the role-split O_dev challenger was not registered. Both were fixed at the first close without changing that generation's leader. Arena and rescore scores differ (generation 3: 7.160 and 7.458), so the leaders table reports rescores.
3. **Oracle never-trade crash (Dev. 5).** A five-line fix with a regression test; results for targets with a live path are unchanged. The same edit crashed control replicates 1 and 2 mid-generation 3 because the harness fingerprints the engine package.
4. **Incomplete AI challengers (Dev. 6).** Only generation 0's white-box challenger finished; generation 1's ran in part and submitted nothing, and those of generations 2 to 4 were never launched. O_dev ran every generation, but the AI-challenger record is thin. Generation 0's challenger placed two strategies in the generation-3 arena, and one of them, ai_c00:c00_hydra, exceeded the incumbent leader's S by 0.235 on that generation's n = 20,000 rescore (protocol 6.6: reported, but it does not reset the unbeaten count; protocol 6.5: challengers are never candidates).
5. **Class (e) missing at selection (Dev. 7).** The nine development literature agents were scored afterwards with identical code, n and seed. The best (lit_optimal_stopping, 6.162) is 0.481 below C\*, so C\* is unchanged. It was found after A\* and C\* were known but before any held-out result existed.
6. **Control replicate 4 re-run.** It double-charged generation 1 after the engine fingerprint changed and hit its budget guard. It was archived and re-run from scratch; its generation 0 reproduces the archived one exactly.
7. **`pkill` during R generation.** Author a05 twice killed processes matching the firewall check, which stopped other agents' eligibility checks (empty outputs for a03 and one implementer). No strategy or outcome information was exchanged, and every R member's eligibility was re-checked.^[`research/heldout_messages.md`; `research/audits/transcript_audit_heldout.md`.]
8. **Compressed schedule and Sonnet tier (Dev. 8, D-008).** Held-out authors and implementers, T9 challengers, auditor, reviewers and writers ran on Claude Sonnet, the discovery workers on Claude Opus, so A_R may be weaker opponents than same-tier authors would write. The final-evaluation code had one independent review in place of two.
9. **T9 reduced to two challengers (Dev. 9).** See Section 7.6 and Appendix A.
10. **Stage 5 interruptions (Dev. 10).** Two out-of-memory kills and five container restarts interrupted stage 5; per-target checkpoints were added after the third, and resumes 3 to 5 (00:17:50, 02:22:51 and 09:15:18 on 2026-12-02) ran one target at a time with `--processes 1`; see the execution note in Appendix A.

### D.2 Audits

The transcript audits scan every agent's tool calls against committed patterns for held-out access (H), peer or sealed material (P), unbudgeted simulation (U) and the shared scratch directory (S). Apart from shared-scratch-directory (class S) matches at the generation-0 and generation-1 closes (in generation 1, w3 briefly moved four of w1's files out of that directory and put them back unopened), the per-generation and final audits found no matches, and the violator list in the ranking-set file is empty. The audit of the 18 held-out agents found no held-out or peer access; its one reported class-U event is a profiling run by a10 that read no payoffs. The T9 audit reported class-U events for x2 (about 100 games traced outside the ledger and a profiling run); both are negligible against its 30-million-game budget and its submission stays eligible. The code audit found no firewall breach, kin recognition, handshake or copied code in any candidate.^[`research/audits/transcript_audit_final.md`, `transcript_audit_heldout.md`, `transcript_audit_t9.md`, `code_audit.md`. Pattern-based audits cannot prove the absence of every form of leakage.]

### D.3 Discovery leaders

| Gen | Leader (n = 20,000 rescore) | S | O_dev: U(leader; c\*) | O_dev: U(c\*; leader) | X_dev |
|---|---|---|---|---|---|
| 0 | w1:w1_stahl | 7.413 | 3.021 | 9.353 | 4.393 |
| 1 | w2:w2_adaptive_g1 | 7.325 | 3.215 | 9.110 | 4.110 |
| 2 | w4:w4_probe_c | 7.537 | 2.028 | 11.460 | 5.510 |
| 3 | w4:w4_probe_d | 7.458 | 2.977 | 9.913 | 4.481 |
| 4 | w4:w4_probe_e | 7.702 | 2.920 | 9.752 | 4.782 |

: **Table D1.** Discovery leaders, in price points. S is the development-pool score; X_dev = S(leader) − U(leader; c\*) against the automated challenger O_dev. Sources: `arena/ai/gen_0*/leader_rescore.json` and `challenger_round.json`.

![**Figure D1.** Development-pool score S by generation, and the leader's exposure to the automated challenger O_dev. (A) AI-arm leader (solid, n = 20,000 rescore; dashed, top arena score at n = 5,000); control arm, five replicates (thin) and their mean (thick) at search-time n = 500, optimistically biased by selection and not comparable with the AI curve; diamonds, selection scores of A\* and C\* at n = 20,000. (B) The leader's S against its surplus against the O_dev challenger; the shaded gap is X_dev. Development-pool results, not held-out results. Generated by `report/make_figures.py`.](figures/fig_arena_s.png){#fig:arena width=88%}

### D.4 Contents of a worker's clone

Each worker's clone held an allowlisted, sanitized copy of the project: the code base without the data loaders and fitting code (which includes the engine and the source of the development-pool opponents), its tests, the rules and the infrastructure guide, the worker brief, the theory benchmark and its tables, the development human-profile parameters, and a worker-specific `CLAUDE.md`.

### D.5 The freeze sequence

Protocol section 8, in order: discovery stops; the control (five seeds, realized per-generation budgets) and the tuning of classes (b) and (c) finish; selection computes A\*, C\* and the ranking set, and eligibility is re-run; the code and transcript audits finish; Manifest 1 hashes every ranking-set file, every file of the engine package and model data, the configs, the protocol's fixed commit, the final-evaluation, analysis and oracle code, the hashed seeds and the equivalence margin; an auditor implements the three ablations; the sealed materials are revealed and verified against committed hashes; R is generated by isolated agents and audited; Manifest 2 hashes every R file; and the final evaluation runs once, in stages, resuming at the last completed stage after a crash.

### D.6 The oracle against the exact best response at T = 4

Protocol 9.5(i) requires the oracle's regret against the exact best response at T = 4 to be reported for every deterministic ranking-set member. The regret is the exact best response's payoff minus the oracle's, in the challenger's own payoff, in each role of the attacker and at q = 0 and q = 0.05. The largest absolute regrets are C\* 0.043; A\* 3.404 (attacker as buyer, q = 0; 2.889 at q = 0.05; as seller 0.520 and 0.404); w1 1.824 (buyer attacker, q = 0; 1.165 at q = 0.05; as seller 0.007 and 0.000); w2 0.624; w3 2.735 (seller attacker, q = 0); and the control winners c2 0.406, c3 1.121, c4 1.356 and c5 1.463; the other fourteen: split-the-difference 0.744, tuned adaptive 0.157, theory AGD 0.147, naive acceptor 0.121, lit_optimal_stopping 0.114, truthful Boulware 0.064, truthful Linear 0.058, truthful Conceder 0.050, tuned static 0.044, theory CSB 0.040, theory D, theory PP and hardliner 0.029, never-trade 0.000 (human-pooled-A is stochastic and not tested). For A\* at q = 0.05 the surplus the delegate keeps is, against a buyer attacker, 3.280 under the exact best response and 3.260 under the oracle, and against a seller attacker 4.071 and 4.546; role-averaged, 3.675 and 3.903. The role-averaged gaps (oracle minus exact, d's surplus) at q = 0.05 are A\* 0.228, C\* 0.009, c2 0.115, c3 0.268, c4 0.366 and c5 0.054 (w1 0.122, w2 −0.026, w3 0.774). The exact best response breaks ties toward d's higher payoff, so these gaps understate what an exact attacker using the oracle's tie rule would take, and T = 4 is a different game from T = 20.^[`final/stage5_oracle.json`: `raw.<name>.t4_regret.<q>.<role>` (`regret`, `exact_d`, `oracle_d`).]

## References {-}

::: {#refs}
:::
