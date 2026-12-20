---
title: "AI-Designed Bargaining Strategies Did Not Outperform a Tuned Conventional Baseline: A Pre-Specified Held-Out Evaluation in a Five-Round Price Negotiation"
author: "Justin Lu"
date: "December 2026"
bibliography: ../research/references.bib
link-citations: true
---

::: {.abstract}
## Abstract {-}

Language-model agents are increasingly used to design negotiation strategies, and it is an open empirical question whether the strategies they write generalize better than conventional ones. This paper reports a pre-specified, once-only held-out evaluation in a five-round bilateral price negotiation with private values in which a deal is always possible. Six AI agents, working in two teams of three, wrote strategies as code in an open league over three design cycles (generations). The conventional arm comprised CMA-ES tuning of a 26-parameter strategy family (five seeds, each matched to the league's game spend per generation), a three-parameter rule search, four theory-derived strategies, published negotiation agents and common tactics. One rule, weighting surplus and robustness to attackers equally, selected each arm's candidate on development opponents; both were frozen and evaluated once against 124 held-out opponents in four groups. The league's selection earned 46.7% of the expected gains from trade, averaged over all games including those that ended without agreement, and the conventional selection, a CMA-ES-tuned strategy, 53.5% (difference −6.81 percentage points; 95% confidence interval −8.35 to −5.26, clustered by opponent), so the league's selection was worse under the pre-specified rule. The gap arose almost entirely in the seller role and was largest against synthetic, human-calibrated opponent models. A post-freeze attacker search also exploited the league's selection more (44.9% retained against 51.2%), whereas an attacker that reads the strategy's code reversed this ordering. Exploratory analyses associate the gap with a lenient end-game rule found by tuning and with a selection-time overestimate of the league candidate's robustness. The evidence concerns AI design in place of, not in addition to, parameter tuning, in one short league run.
:::

## 1. Introduction

Software agents that negotiate on behalf of people are moving from research competitions into consumer settings [@zhu2025automated; @bansal2025magentic], and language models are now used both as negotiators and as designers of negotiating programs. A strategy written as code has practical advantages over a prompted language model: it is deterministic, auditable, cheap to run, and its behavior can be frozen and tested. Whether an AI system that writes such code produces better strategies than the established alternatives, namely bargaining theory, published competition agents, and automatic parameter tuning, is an empirical question. Answering it requires guarding against overfitting to the evaluation: the designs must be frozen before they meet the test opponents, and the test must be run once.

This study is the second iteration of a project whose first iteration compared AI-designed and tuned strategies in a longer game with independent values (Appendix B). It studies one question, stated in a written protocol fixed before any strategy was designed (quoted verbatim):

> When AI agents compete in an open league to design haggling strategies for a simple five-round price negotiation in which a deal is always possible, does the strategy they select capture more of the available surplus than the strongest non-AI strategy (automated search, simple rules, theory, published agents, common tactics), against opponents no designer has seen — and how exploitable is it?

In the protocol's wording, automated search refers to the CMA-ES tuning of Section 4.3, and the opponents no designer has seen are unseen instances (Section 4.1 specifies which are also unseen designs).

The contributions are as follows.

- A pre-specified comparison between strategies selected from an open league of language-model coding agents and strategies selected from a conventional toolkit whose tuning budget was matched to the league's game spend, with both candidates frozen and evaluated once against a sealed, four-group held-out pool, and with uncertainty quantified across held-out opponents rather than only across simulated games.
- An exploitability evaluation from the user's side, in which a post-freeze attacker search maximizes its own payoff against each frozen strategy, and an attacker that reads the strategy's code is reported separately.
- A negative primary result together with descriptive and exploratory analyses that locate the gap by role, opponent group, behavioral mechanism and selection step, and that describe what the league produced over its three generations.
- A classification of every member of the ranking set (the 26 frozen strategies of Section 4.5) by how easily a person could execute it, and a practical-significance comparison of the best strategy with strategies that need no computer.

The main finding is negative for the league's selection. Its candidate, Open Floor (A\*), earned 46.7% of the pie against held-out opponents; the conventional candidate, the Computer-Tuned Champion (C\*), earned 53.5%. The difference is Δ = −6.81 share points, with a 95% CI of −8.35 to −5.26 that lies entirely below zero and below the pre-specified margin. The gap is concentrated in the seller role and against synthetic human-calibrated opponents. C\* was also harder for the pre-specified attacker search to exploit, although an attacker that reads its code exploited it more than any strategy written by the league agents. By design, the comparison is one of AI design in place of tuning, at a small budget, over three short generations of one league; it does not show that AI agents cannot improve on tuning.

Section 2 reviews related work. Section 3 defines the game, Section 4 the experimental design and the strategies compared, and Section 5 the results. Section 6 discusses explanations and threats to validity, and Sections 7 to 9 give limitations, future work and conclusions. Appendix A lists every deviation from the protocol, Appendix B compares the study with the first iteration, Appendix C gives implementation details, Appendix D describes the league's dynamics, Appendix E gives an exploratory per-role breakdown, and Appendix F lists the source files of all reported numbers and figures.

## 2. Background and related work

### 2.1 Bargaining with incomplete information and deadlines

Alternating-offers bargaining with complete information has a unique subgame-perfect equilibrium in which agreement is immediate and shares depend on patience [@rubinstein1982perfect]. In the finite-horizon version without discounting, the player who makes the last offer holds the advantage at a hard deadline [@stahl1972bargaining]. When values are private and their ranges overlap, no incentive-compatible, individually rational and budget-balanced mechanism is always efficient [@myerson1983efficient]; for the sealed-bid double auction, a linear equilibrium attains the second best [@chatterjee1983bargaining], but the same game also has much worse equilibria, including no trade [@leininger1989equilibria]. Deadlines concentrate agreements at the final moment, both in laboratory bargaining [@roth1988deadline] and in models in which players cannot perfectly control the timing of their offers [@ma1993bargaining].

A second strand treats bargaining as a contest of commitment. Schelling argued that the ability to bind oneself is a source of bargaining power [@schelling1956essay], and delegation to an agent with fixed instructions is one way to commit [@fershtman1991observable]. Incompatible commitments, however, produce disagreement [@crawford1982theory]. Adding a small probability of obstinate types to alternating offers turns the equilibrium into a war of attrition [@abreu2000bargaining]; outside options neutralize obstinacy [@compte2002role], and evolutionary dynamics can favor obstinate demands [@ellingsen1997evolution]. Against a buyer with private values, a seller who can commit does best by posting a take-it-or-leave-it price [@riley1983optimal], which bounds what toughness can gain against a best-responding opponent. A frozen strategy is a committed type in this sense, so these results bear directly on code delegates.

### 2.2 Automated negotiation agents

Heuristic negotiation tactics set each offer as a function of time, resources or the opponent's behavior; a single concession exponent separates Boulware tactics, which hold firm until the deadline, from conceders [@faratin1998negotiation]. Mixtures of such tactics have been evolved with genetic algorithms, and the best mixture depended on the opponents [@matos1998determining]. The bidding–opponent model–acceptance decomposition allowed components of competition agents to be recombined into agents that outperformed the originals [@baarslag2014decoupling].

The Automated Negotiating Agents Competition (ANAC) has provided a common benchmark since 2010. Its organizers concluded that no strategy beats all others in all scenarios and that tough agents tended to do well [@baarslag2015anac; @jonker2017anac]. An empirical game-theoretic reanalysis of the 2011 finalists showed that rankings depend on the field and that the most robust strategy need not win [@baarslag2013evaluating]. Automated algorithm configuration of one parameterized agent outperformed past competition agents [@renting2020automated], which indicates that parameter tuning is a strong baseline for any new design method. The present study uses tuning of a parameterized family as the principal conventional comparator for that reason.

### 2.3 Evaluation in populations, population-based training and exploitability

Round-robin tournament scores depend on the field [@axelrod1980effective; @axelrod1981evolution], and strategies trained by search can dominate the field they were trained in [@harper2017reinforcement]. Evolutionary stability [@maynardsmith1973logic] and replicator dynamics [@taylor1978evolutionary] provide population-level criteria, but pure evolutionarily stable strategies need not exist in repeated games [@boyd1987no]. Empirical game-theoretic analysis estimates a meta-game by simulation and analyzes its equilibria [@wellman2006methods; @wellman2025empirical]. Nash averaging [@balduzzi2018reevaluating] and α-Rank [@omidshafiei2019alpharank] rank agents within such meta-games, whose real instances often cycle among strategies of middling strength [@czarnecki2020spinning].

Population-based methods generate strategies by repeated best response. The double oracle algorithm [@mcmahan2003planning] and Policy-Space Response Oracles (PSRO) [@lanctot2017unified; @marris2021multiagent] grow a population by adding best responses to a meta-strategy. League training, in which a population of main agents and dedicated exploiters co-evolve, was used at scale in StarCraft II [@vinyals2019grandmaster]; population-based training adapts members of a population by exploiting and exploring around the current best [@jaderberg2017population]; and quality-diversity methods such as MAP-Elites maintain a diverse archive rather than a single optimum [@mouret2015illuminating]. The league in this study borrows from these designs: it combines main entries, attacker entries aimed at the leaders, a behavioral-novelty slot, and two islands (separate subpopulations) that exchange results but not code. The conventional arm uses CMA-ES [@hansen2001completely], a standard evolution strategy for continuous parameters.

Exploitability is the payoff an opponent can secure by best-responding. In large games it is estimated with a learned or searched best response, which yields a bound whose tightness depends on the strength of the search [@timbers2022approximate]. In general-sum bargaining, an attacker that maximizes its own payoff is not the same as one that minimizes the target's payoff, and a strategy that never trades cannot be exploited but earns nothing. The present study therefore measures exploitability from the user's side, always together with the strategy's surplus.

### 2.4 Language models as negotiators and as program designers

Language models have been trained or prompted to negotiate in dialogue tasks [@lewis2017deal; @he2018decoupling]. Separating the choice of offers from the generation of language improves outcomes [@he2018decoupling; @xia2024measuring], and fine-tuning for bilateral trade with private information has been reported to raise surplus while lowering deal rates [@bergemann2026training]. Large tournaments of prompted language-model negotiators [@vaccaro2025advancing], studies of agent-to-agent consumer transactions [@zhu2025automated], simulated agentic marketplaces [@bansal2025magentic] and comparisons of human and AI bargainers [@qian2025strategic] document large differences between agents and sensitivity to the population. A tournament of rule-based, search, optimization, learned and language-model negotiators found no architecture that led in every condition and role [@deavilaarmenta2026before]. Prompted language-model negotiators are exploitable by rigid tough heuristics [@smithline2025measuring] and by opponents trained to maximize their own profit [@wang2026profit].

A related line uses language models to write programs that are improved under automatic evaluation. FunSearch pairs a model that proposes programs with an evaluator and has produced new mathematical constructions [@romeraparedes2024mathematical]; AlphaEvolve generalizes the loop to an evolutionary coding agent [@novikov2025alphaevolve]. In adversarial settings the evaluator is a changing population: language models have served as code-writing best-response oracles inside PSRO [@hennes2026codespace], evolved programs against all predecessors in Core War [@kumar2026digital], co-evolved code with an opponent pool [@li2026beyond], and improved codebases between tournament rounds [@yang2026codeclash]. Work on general-sum games is thinner: language models have written strategies for social dilemmas [@willis2025will] and open-source games [@sistla2025evaluating], strategy programs refined against a hall of fame [@li2026code], natural-language policies inside game-theoretic solvers for negotiation-like dialogue tasks [@gemp2024steering], and natural-language skills revised under co-evolving opponents in auctions and Cournot competition [@zhang2026evolving]. Comparisons between evolutionary searches are themselves fragile, because rankings change with how a fixed budget is divided between seeds and iterations [@oved2026evolution], which motivates a multi-seed conventional baseline.

### 2.5 Human bargaining data

CraigslistBargain contains several thousand human buyer–seller chats over real listings [@he2018decoupling]. Field data on eBay's Best Offer mechanism cover millions of sequential bargaining interactions [@backus2020sequential; @nber_bestoffer]. In this study, human data enter only through synthetic opponent models fitted to CraigslistBargain chats in the first iteration (Section 4.1); no human participant takes part.

### 2.6 Position of this study

Each ingredient of the design has precedents: language-model-written code improved under tournament selection and tested against held-out opponents, mostly in zero-sum or win–loss settings [@hennes2026codespace; @kumar2026digital; @yang2026codeclash]; strong parameter-tuning baselines for negotiation agents [@renting2020automated]; profit-seeking adversaries as an exploitability test [@wang2026profit]; and empirical game-theoretic evaluation of negotiation agents [@baarslag2013evaluating]. The present study combines these elements in one design: a pre-specified, once-only comparison between strategies selected from a league of language-model coding agents and strategies selected from a conventional toolkit whose tuning budget was matched to the league's game spend, in bilateral price bargaining with private values, evaluated against a sealed held-out pool, with exploitability measured from the user's side. We make no novelty claim, for the combination, the individual methods or the strategies discovered; the structured literature search carried out for the first iteration's design was not repeated for the present study. The question the design answers is empirical: whether, under controls against overfitting to the evaluation, strategies designed by AI agents outperform those produced by conventional methods in a setting simple enough for the result to be interpreted.

## 3. The bargaining game

### 3.1 Rules

Two values are drawn uniformly at random as two distinct points of the grid {0.5, 1.5, …, 99.5}; the higher becomes the buyer's value v and the lower the seller's cost c, so a mutually beneficial deal always exists. The prior is common knowledge, and each player observes only its own value. Play consists of T = 10 offer turns, that is, five rounds in which each side names a price once. The seller moves at even turns and the buyer at odd turns. At each turn the mover may accept the standing offer, name an integer price from 0 to 100, or walk away, which ends the game without a deal. After the buyer's fifth offer the seller has one final move, in which it can only accept or walk away. There is no risk of exogenous breakdown, no cost of waiting, no cheap talk, and one game per match. Every strategy plays each role equally often.

### 3.2 Payoffs, unit and the no-deal convention

On a deal at price p the buyer receives v − p and the seller p − c. A game that ends without agreement, whether by walking away or at the deadline, pays both players zero. Results are reported as a **share of the pie**: 100 × payoff / E[v − c], where E[v − c] = 101/3 ≈ 33.67 price points is the expected gains from trade. Because a game without agreement pays zero and enters every average, a reported share is an unconditional mean over all games, failed negotiations included. A strategy that reached agreement in every game and split every surplus evenly would score 50%; a score of 50% therefore does not mean that each deal was split evenly, and the shares of the two sides in a pairing sum to at most 100%, the shortfall being surplus lost to failed deals. All differences are in share points, that is, percentage points of the pie.

### 3.3 Role asymmetry

The value distribution is symmetric between the roles, but the protocol is not. The seller names the first price; the buyer makes the last offer; and the seller's last move is only to accept or reject that offer. Results therefore differ by role, and every strategy is evaluated in both roles with equal weight. Per-role results are reported as descriptive breakdowns.

### 3.4 Theoretical benchmarks and the deadline effect

Because waiting is free and the deadline is hard, theory predicts that agreements cluster in the last round, consistent with the deadline effect observed in experiments [@roth1988deadline] and derived in models with imperfect control of timing [@ma1993bargaining]. Two theoretical readings, derived for this game before discovery in the supplementary theory notes (sketch in Appendix C.5), frame the results. In equilibrium, the seller's threat to refuse a profitable final offer is not credible, so the buyer, who makes the last offer, captures about half the pie, with 75% efficiency. Programs, however, can commit credibly, which turns the game into a contest of commitment: a player that commits to one price takes about half the pie from an opponent that yields, and two committed players practically never trade. The results describe this game and are not claims about bargaining with real costs of delay.

### 3.5 Observation limits

A strategy observes the public rules, its own role and value, and the offers made so far. It never observes the opponent's value, identity or code, or the random seed of the match. An automated firewall enforced these limits for every strategy (Section 4.7).

## 4. Experimental design

The protocol was written, reviewed twice by independent reviewers, and fixed at a recorded commit before the first generation of strategy design. Every later change is a numbered deviation (Appendix A). Results labeled pre-specified are copied from the stage files of the once-only final evaluation; results labeled exploratory (post hoc) were computed after the held-out results were known, are unadjusted for multiplicity, and carry no verdict.

### 4.1 Opponent pools and construction of the held-out test set

The design requires two opponent pools. The development pool F2 must be rich enough for both arms to learn from, and the held-out pool R2 must differ from it in ways that test generalization, while remaining comparable so that a difference in performance is interpretable. The study resolves this tension by building both pools from the same four opponent groups (strata), each given weight 1/4, and by constructing the held-out part of each group at a different distance from the development part (Table 1). The whole held-out pool was hidden from both arms until after the freeze.

::: {.keep}
: Table 1. Opponent pools. F2 has 112 members; R2 has 124 members in 46 clusters (C 12, L 12, A 10, H 12), every group above its minimum cluster count, and none dropped. In code the held-out groups are called C_R, L_R, A_R and H_R.

| Group (weight 1/4) | Development pool F2 (code readable by designers) | Held-out pool R2 (sealed until after the freeze) |
|---|---|---|
| C, common tactics | 12 families × 2 variants | the same 12 families × 2 fresh secret parameter draws |
| L, published agents | 12 families × 2 instances | the other 12 families × 2 instances (split by a sealed salt) |
| A, AI-written | 40 strategies by the 10 isolated authors of the first iteration's test set | 10 new isolated authors × 4 strategies |
| H, human-calibrated (synthetic) | 12 cells × model variants A, B | 12 cells × variants A, B and K (K out-of-model) |
:::

The held-out pool therefore tests two kinds of generalization. Groups C and H (variants A and B) contain new instances of designs known to the designers; groups L and A and the out-of-model variant K contain designs the designers never saw.

*Common tactics (C).* The 12 families are Last-Minute Ultimatum (a hold-out tactic), Lowballer/Highballer, Split the Difference, Steady Conceder, Slow (Boulware) Conceder, Quick Conceder, Tit-for-Tat, Nibbler, Hardliner, Straight Shooter, Deadline Rusher and Pushover. Development variants came from a public seed; each held-out variant's parameters were drawn uniformly from the family's public range with a generator keyed on a sealed salt, by code hashed before discovery, and computed only after the freeze. This group tests generalization over parameters, not over designs.

*Published agents (L).* Twenty-four published negotiation agents were adapted to single-issue price bargaining, with sources cited, two instances each. Before discovery, the families were ordered by a salted hash and alternately assigned to the two pools; the hashes of the salt and of the family list were committed. The 12 development families, visible to both arms and eligible as conventional candidates, were AgentGG, Aspiration Adaptation, Bayesian Reservation Learner, CUHKAgent, Gahboninho, Nash Seeker, Nice Tit-for-Tat, OMAC, PonPoko, Schelling Focal, The Fawkes and Zero-Intelligence Constrained Trader. The 12 held-out families were AgentK, Atlas3, BRAM, Caduceus, Gjerstad–Dickhaut, HardHeaded, IAMhaggler2011, MiCRO, Optimal Stopping, Rubinstein–Ståhl SPE Offerer, Win-Stay Lose-Shift and Zeuthen. In particular, AgentK and HardHeaded, the two opponents that later proved hardest (Section 5.9), were held-out opponents only: neither arm saw their code or played against them during design, and neither was a candidate in either arm. Three held-out families were implemented during discovery by isolated implementers from sealed specifications. Nine of the 12 held-out families come from the first iteration, whose family names were public; for these only the code, not the identity, was hidden. Designers may also know published ANAC agents from training data.

*AI-written strategies (A).* The development part consists of the 40 strategies written by the first iteration's 10 isolated test-set authors, who saw only the rules and nine classic baselines. The held-out part was written by 10 new authors, one sealed persona each, working in isolated directories outside the repository from a verbatim, pre-hashed prompt; they saw only the rules, the core engine and the classic baselines, with a harness against those baselines only, and their outputs were sealed until after the freeze. These authors ran on the same language model as the league agents and may share its blind spots; a positive result carried by this group alone would have been flagged as a possible home advantage.

*Human-calibrated models (H).* These opponents are synthetic models fitted, in the first iteration, to role-play chats from CraigslistBargain [@he2018decoupling]; they are not people. There are 12 cells (six item categories crossed with a low or high buyer-target band). Variants A and B are two mappings of the same model code; variant K is a structurally different conditional-action model, out of model for the designers. A held-out cell counts ½ × mean(A, B) + ½ × K. The models were fitted to chats without a five-round deadline, so their behavior in this game is an extrapolation, and they support no statement about how people bargain. The held-out models were published in the first iteration and were withheld from the designers by the firewall only.

The intervals for groups C and H are conditional on the fixed 12 families and 12 cells.

### 4.2 The AI arm: an open league in two islands

Six AI agents, all instances of one language model (Claude Fable 5.2, Anthropic), worked in two islands of three (I: a1, a2, a3; II: a4, a5, a6). Each began from a different perspective (game theory and commitment; opponent modeling; learning and evolution; probing and deception; simplicity and robustness; exploiting rivals) and could change it freely. Work proceeded in generations, that is, design cycles that each ended with a close, a scored evaluation of all active entries. In each generation an agent could submit up to two main entries, one exploration entry (which had to pass a behavioral-novelty rule) and up to two attacker entries aimed at the leaders; a bounty board credited successful attackers. Within an island, agents could read and run each other's code; across islands they saw results and replays of play but no code, and could use the other island's attackers only as black boxes. Each agent had 15 million games per generation in a ledgered harness, and simulation outside the harness was forbidden. Appendix C.4 summarizes the agents' instructions.

At each close, every entry played F2 at n = 5,000 games per role per opponent, every other entry, and the attacker set: a fixed suite of 52 hold-out, anchor-and-ultimatum, mimic, posted-price best-response and commitment attackers (Appendix C.3), plus every league attacker submitted so far. The leaderboard showed the selection score S2 (Section 4.4) and its components. The protocol allowed up to eight generations before a fixed deadline; three were completed (Appendix A, Deviations 4 and 8).

### 4.3 The conventional arm

The conventional arm (called the control in the protocol and code) comprised five classes of candidates (Table 2; the labels follow the protocol, in which class (a) is the AI arm).

: Table 2. The conventional arm. C\* is the top of all candidates of classes (b) to (f) under the selection rule of Section 4.5.

| Class | Description | Candidate |
|------------------|--------------------------------------------------------------|--------------------|
| (b) budget-matched tuning | CMA-ES plus 20% random draws over a 26-parameter strategy family from the first iteration, objective S2, 4 lineages, 5 seeds; generation g trains against the attacker set the agents saw in generation g; per generation each lineage spends max(largest single-agent spend, league total / 4) plus a quarter of the league's close games | each seed's winner |
| (c) pocket-rule tuning | CMA-ES over a three-number rule (opening fraction, per-round concession fraction, final margin), 50 million games per seed, 3 seeds | best of the 3 seeds |
| (d) theory | Posted Price (PP), Last Word (D; a last-offer deadline strategy), Shaded Slow Conceder (CSB), Stubbornness Detector (AGD), re-derived for this game before discovery | each |
| (e) published agents | the 24 development instances | each |
| (f) common tactics | the 24 development variants | each |

Three terms are used throughout. The 26-parameter family is a fixed strategy template whose parameters control the opening offer, the concession curve, shading of the offer path, reciprocity, acceptance tolerance and the end game (Appendix C.1); CMA-ES tuning searches its parameter space (settings in Appendix C.2). Each tuning seed ran four lineages, that is, four independent CMA-ES runs whose best result is the seed's winner. A pocket rule is a strategy defined by at most three numbers. The tuning budget was matched per seed: with four lineages, one tuning seed spent about as many games in each generation as the whole league (six agents plus the close). Five seeds ran, and all five seeds' winners were candidates for C\*. Tuning ran for the same three generations as the league, against the attacker sets the agents had seen.

### 4.4 Measures

Let U(d; P) denote the surplus measure of strategy d against pool P: d's expected share per game, averaged over the two roles, with each of the four groups weighted 1/4 and clusters weighted equally within a group (C and L families, A authors, H cells).

S_adv(d) is the exploitability measure: d's share against the attacker, within a given attacker set, that earns the most for itself against d, chosen per role and then role-averaged. During design and selection the attacker set is the league's attacker set; after the freeze it is the oracle's (Section 4.6). Attackers whose own payoff is within 0.5 share points of the best count as tied, and ties go to the attacker that leaves d less. An attacker written by d's own agent never counts. A strategy that never trades has S_adv = 0, so robustness is always read as the pair (U, S_adv), never from S_adv alone.

X(d) = U(d; R2) − S_adv(d) is the loss when the opponent adapts to d. Because a strategy that never trades has X = 0, X is never used alone.

S2(d) = ½ U(d; F2) + ½ S_adv(d; final attacker set) is the selection score, which weights surplus and exploitability equally.

The primary estimand is Δ = U(A\*; R2) − U(C\*; R2), computed as a paired difference per held-out opponent with common random numbers at n = 20,000 games per role per pairing. It compares two realized strategies and is conditional on one league run and on the conventional arm's five tuning seeds. Two pre-specified sensitivity versions restrict Δ to the unseen-design clusters: Δ_clean uses L and K at ½ each, and Δ_unseen uses L, A and K at 1/3 each.

Ease of execution was classified, before the held-out pool was revealed, into three tiers by one auditor and checked by a second (a disagreement takes the harder tier): tier 1, pocket rule (at most three numbers: an offer schedule fixed in advance plus an acceptance rule); tier 2, cheat sheet (an offer table plus at most two if-then reactions to the opponent); tier 3, requires a computer (anything else). The study design fixed a practical-significance rule: if an AI-designed strategy adds less than 10% surplus over a simple strategy, all else being equal, a person should use the simple strategy and reserve the AI strategy for automated use or for very important deals. The rule is tested as r = U(A\*)/U(T\*) − 1, where T\* is the best tier-1 or tier-2 candidate; if A\* is itself tier 1 or 2, the rule reads "not needed: A\* is executable without a computer" and is reported descriptively.

### 4.5 Selection, ranking set and freeze

Every selection used the same two steps: (1) take the top five of the pool by S2 against the final attacker set; (2) within those five, choose the highest S2_sel = ½ U(F2) + ½ S_adv(fixed suite plus one fresh attacker search built against the candidate), with equal search budgets for every candidate. A\* is the top of the active league entries at the last close; C\* the top of classes (b) to (f); the island champions the top within each island; and T\* the top among tier-1 and tier-2 candidates, including a cheat-sheet ("distilled") version of A\* written by an auditor.

The frozen ranking set (26 strategies after removing behaviorally identical duplicates) adds each agent's best entry, the five tuning seeds' winners, every class best, the theory strategies, A\*'s ablations, the best hold-out tactic (Last-Minute Ultimatum, the opponent that defeated the first iteration's C\*), and a strategy that never trades. The protocol specified four ablations, versions of A\* with one component changed: H1 removes the shading of offers, H2 replaces the end game with a baseline, H3 freezes adaptive components, and H4 removes rules aimed at named agents; a further theory-check variant changes only the seller's final answer.

The freeze then proceeded in a fixed order: audits of transcripts and code; tier classification, ablations and the distilled A\*; Manifest 1 (hashes of the ranking set, code, configurations, the sealed-seed digest and the margin); the reveal of the held-out pool (salt and family list checked against committed hashes, the C draws, the new published-agent implementations and the sealed AI-written strategies); Manifest 2; and the final evaluation. The evaluation script verifies both manifests, commits a "started" marker, runs six stages once (primary; secondary confirmatory family; exploitability; learning on R2; population; sensitivity), and refuses to run if a results file exists. The final evaluation ran once, on 16 December 2026 (14:26–14:51 UTC). Every stage ran at its specified size (n = 20,000 games per role per pairing; three oracle runs of 1,500 evaluations for each of the 26 targets; re-evaluation at n = 50,000), and no target was capped.

### 4.6 Analysis plan

The primary interval is a stratified cluster-level t interval with Satterthwaite degrees of freedom [@satterthwaite1946approximate], so uncertainty is across held-out opponents, not only across simulated games. The decision rule uses a margin of m = 3.0 share points: Superior if the lower bound exceeds 0; otherwise no meaningful advantage if the upper bound is below m (sub-label "worse" if the upper bound is below 0); otherwise inconclusive. The margin equals the first iteration's practical threshold expressed in share points. A Superior verdict would have received two further checks: a resampling check of sensitivity to skewed cluster differences (a false-Superior rate above 0.035 adds the sub-label "size-sensitive"), and flags for an advantage carried by one opponent group alone. Neither applies to the verdict obtained.

The secondary confirmatory family is the only other confirmatory analysis. It contrasts A\* with the best member of each conventional class other than C\*'s, using Holm's step-down correction [@holm1979simple] at familywise level 0.05, two-sided, with directional conclusions. All other analyses are descriptive.

Exploitability is estimated after the freeze by an attacker search (the oracle), separately for each target and role. Version (i) of S_adv uses common attackers only: the fixed suite plus three CMA-ES runs of 1,500 evaluations over an attacker family (the 26-parameter family together with hold-out, mimic and commitment attackers). Version (ii) adds the league attackers. Version (i) is used for the A\*–C\* comparison because league attackers were built against league entries. The chosen attacker is re-evaluated at n = 50,000 games per role. For every deterministic target, the oracle also builds a white-box attacker that reads the target's code at design time and observes only moves at play time; the protocol requires it to be reported separately and excludes it from S_adv. The oracle passed its four pre-discovery validity controls in both roles.

### 4.7 Firewalls and audits

League agents worked in sanitized clones built from an allowlist (engine, harness, firewall, development opponents, attacker suite, league client, theory notes and rules), and were barred, by their instructions and an audited ban, from web, GitHub and repository tools; an automated scan for the names of held-out families blocked the launch on any hit. Every submitted strategy passed an automated check of observation limits (a static scan; a replay test that the strategy's actions do not depend on the opponent's value; seed independence; validity and individual rationality; determinism; and speed). Strategies could condition on public moves, but recognition of same-author or same-island strategies by a signature was forbidden.

The audits found nothing disqualifying. The transcript audit of the six league agents found no access to held-out material and no web or repository-tool use; its only findings were four instances in which agents a4 and a5 wrote their own files to a shared scratch directory; no use of it as a channel between agents was found. The code audit found no kin recognition or handshake, no rule aimed at a named published agent, and no cross-island copying, and all 12 candidates were deterministic and passed the close's firewall battery. The audit of the builders of the conventional candidates found one directory listing of the first iteration's held-out published agents' folder by the tuning arm's builder, with no file opened.

### 4.8 The strategies compared

Table 3 lists the 26 ranking-set strategies with plain names, code names, execution tiers and one-line descriptions. Full descriptions for both roles, and cheat sheets for tiers 1 and 2, are given in the supplementary strategy guide (Reproducibility and data availability).

: Table 3. The 26 ranking-set strategies. A player's "room" is the price range on its favorable side of its value: from its cost to 100 for the seller, and from 0 to its value for the buyer. Tiers were assigned before the reveal by two auditors.

| Plain name | Code name | Tier | Description |
|----------------------------|----------------------|:----:|--------------------------------------------|
| Open Floor (A\*) | `g02/a5/main1` | 2 | Fixed ask at its floor + 30, so the floor can be read; floor 37% of the room; buyer bids ¼ of value, then 60%. |
| Open Floor, Cheat-Sheet Version (T\*) | `derived/a_star_distilled` | 2 | Open Floor with the seller floor rounded to 40%. |
| Decoy Gate (island I champion) | `g02/a2/main1` | 2 | Asks 100, then floor + 30; round-by-round acceptance thresholds; floor 35%. |
| Computer-Tuned Champion (C\*) | `c2_control_seed_5_s2_g02_1` | 3 | 26-parameter tuned rule: holds out, concedes late, partly mirrors, rarely walks away. |
| Pocket Rule | `pocket_pocket_seed_3` | 1 | Open near the extreme, give up 18% of the remaining gap each round, keep 1 point. |
| Last Word (D) | `D_E2` | 1 | Theory: seller posts the optimal price; buyer bids 0, then half its value at the end. |
| Posted Price (PP) | `PP_E2` | 1 | Name the theory-optimal price every round and never move. |
| Shaded Slow Conceder (CSB) | `CSB_E2` | 2 | Hold, then concede late to a theory target; never accept less at the end. |
| Stubbornness Detector (AGD) | `AGD_E2` | 3 | Slow concession; give in when the other side has been stubborn long enough. |
| AgentGG (published negotiation program) | `l2-agentgg-1` | 3 | Re-implemented ANAC 2019 winner: estimates a fair point, concedes on a timetable. |
| Tit-for-Tat | `tft_dev2` | 3 | Concede exactly as fast as the other side does. |
| Last-Minute Ultimatum | `holdout(20)` | 2 | Extreme price for four rounds, then the other side's last price moved 20 points toward one's own. |
| Decoy Gate (a1) | `g02/a1/main2` | 2 | Agent a1's gate design with its own parameters. |
| Decoy Gate (a2, no last-ask signal) | `g02/a2/main2` | 2 | The island I champion's rules, asking 100 in all five rounds. |
| Tuned Gate (a3) | `g02/a3/main2` | 3 | Re-tuned version of a1's gate design: high asks, sliding thresholds, final floor 34%. |
| Signal Floor | `g02/a4/main2` | 2 | Hold high for three rounds, then two stepped asks from which the floor (40%) can be read; buyer caps at 60%. |
| Open Floor, High Start | `g02/a5/main2` | 2 | Open Floor with the first three asks at least 85% of the room. |
| Ratchet | `g02/a6/main1` | 2 | Asks fall from 90% to 80% of the room; hidden final floor 35%. |
| Computer-Tuned Run 1 / 2 / 4 | `c2_control_seed_{1_s2,2_s1,4_s1}_g02_1` | 3 | Tuned rules that hold one high price; take-it-or-leave-it last bid as buyer. |
| Computer-Tuned Run 3 | `c2_control_seed_3_s4_g02_1` | 3 | Tuned very slow conceder with a firm final margin. |
| Open Floor without the Shade (H1) | `derived/a_star_H1` | 2 | Ablation: offers reveal the true limit. |
| Open Floor with a Soft Ending (H2) | `derived/a_star_H2` | 2 | Ablation: baseline last round. |
| Open Floor, Lenient Final Answer | `derived/a_star_Htheory` | 2 | Theory check: seller accepts any profitable final bid. |
| Never Trade | `never_trade` | 1 | Reference: walks away at once. |

After the results were known, the provenance of the AI-designed strategies was checked against the literature (exploratory; one reviewer, comparisons mostly at abstract level; Appendix F). Each is built from known ingredients: fixed prices, firm floors, extreme openings and a final take-it-or-leave-it offer. For Open Floor, Signal Floor and Decoy Gate the check did not find the exact rule in the literature it covered; Ratchet is essentially a published slow-start concession tactic [@faratin1998negotiation] over a narrow price band, with a lower acceptance threshold at the deadline and numbers tuned by the agent. This check changes no result, and practitioner advice was not searched systematically.

## 5. Results

### 5.1 Primary contrast (pre-specified)

A\* is Open Floor, designed by agent a5 in island II; C\* is the Computer-Tuned Champion, the winner of tuning seed 5 (Table 3 describes every strategy). Across the 124 held-out opponents, U(A\*; R2) = 46.7% and U(C\*; R2) = 53.5%, so Δ = −6.81 share points (95% CI −8.35 to −5.26; SE 0.75, Satterthwaite df 24.9). The whole interval lies below 0 and below the margin m = 3.0, so the pre-specified verdict is no meaningful advantage (worse).

The projected probability of a "no meaningful advantage" verdict if Δ were 0 is 0.885. This projection was computed inside stage 1 from development-pool plug-in values, because no freeze-time record existed; the protocol had required it at the freeze (Deviation 7). The false-Superior rate of the skew check is 0.051, above its 0.035 threshold; as the check applies only to a Superior verdict (Section 4.6), it does not affect the verdict. The simulation SE of Δ is 0.018.

### 5.2 Sensitivity and method-level analyses (pre-specified, descriptive)

The result holds under every pre-specified sensitivity analysis. A cluster bootstrap gives −6.80 (−8.22 to −5.42); leaving out any one cluster leaves Δ between −7.06 and −6.42; Dirichlet reweighting of clusters gives P(A\* above C\*) = 0.0; and without the H group (C, L and A at 1/3 each) Δ is −3.60 (−5.66 to −1.55), still in the "worse" region.

At the method level, Δ against each tuning seed's winner is −5.20, −3.97, −0.48, −5.10 and −6.81 (seeds 1 to 5). The five-seed mean is −4.31 (95% CI −7.19 to −1.43), which covers variation across opponents and tuning seeds. A\* is below every seed's winner. The league's run-to-run variation cannot be estimated, because there was one league run.

An independent re-simulation (exploratory; n = 2,000 games per role per opponent, on a fixed public seed) gives U(A\*) 46.96 and U(C\*) 53.71, against the stage-1 values of 46.71 and 53.51, and Δ −6.76 against −6.81.

### 5.3 Secondary confirmatory family (pre-specified)

The secondary confirmatory family (Table 4) places A\* between the conventional classes. A\* cannot be distinguished from a three-number pocket rule or from the theory candidate, is below a re-implemented published agent, and is above Tit-for-Tat.

: Table 4. Secondary confirmatory family (Holm, familywise 0.05, two-sided). The family has four members because A\* is tier 2, so the practical-significance rule is descriptive (Section 5.7).

| A\* against (class best) | Δ (95% CI) | Holm-adjusted p | Conclusion |
|---|---|---|---|
| Pocket Rule (pocket-rule tuning) | −1.44 (−4.65 to 1.77) | 0.73 | no conclusion |
| Last Word, D (theory) | −0.50 (−1.96 to 0.96) | 0.73 | no conclusion |
| AgentGG (published negotiation program) | −6.19 (−7.76 to −4.62) | < 0.0001 | A\* lower |
| Tit-for-Tat (common tactic) | +8.42 (5.39 to 11.44) | < 0.0001 | A\* higher |

### 5.4 The gap by opponent group and role

The gap lies in the seller role and is largest against the synthetic human-calibrated models (Table 5; Figure 1).

: Table 5. Δ = U(A\*; R2) − U(C\*; R2) in share points, by opponent group and by role (pre-specified, stage 6, descriptive, unadjusted).

| Breakdown | Δ (95% CI) |
|---|---|
| C, common tactics | −1.41 (−4.78 to 1.96) |
| L, published agents | −4.41 (−7.50 to −1.32) |
| A, AI-written | −4.99 (−9.86 to −0.11) |
| H, human-calibrated (synthetic) | −16.42 (−16.89 to −15.95) |
| Seller role | −13.26 (−15.90 to −10.63) |
| Buyer role | −0.35 (−1.80 to 1.10) |

Within H the gap is largest on the out-of-model variant K (−18.12; A −13.83, B −15.60) and is spread evenly over all 12 cells (cell SD of Δ 0.73, exploratory). Restricted to unseen designs, Δ_clean (L and K) is −11.27 (−12.82 to −9.71). Δ_unseen (L, A and K), pre-specified but missing from the guarded run and computed afterward, is −9.17 (−11.00 to −7.35; exploratory, Deviation 6).

![Figure 1. Exploratory (post hoc): U(A\*) − U(C\*) per held-out opponent, by role and group; bars are means.](figures/v2/final_deltas.png){width=92%}

*One-rule check.* This pre-specified ablation, reported descriptively, changes only A\*'s final answer as seller to "accept any profitable bid" (Open Floor, Lenient Final Answer). It raises U by 6.00 points (95% CI 5.39 to 6.61) to 52.7, close to C\*'s 53.5, but lowers S_adv from 44.9 to 39.0. These are two separate contrasts, not a decomposition of Δ.

### 5.5 Behavioral mechanism and selection-time evidence (exploratory)

*Behavioral mechanism.* This analysis is a behavior simulation on a public seed (n = 2,000 games per role per pairing); it describes play and does not re-estimate U. A\* is fully open-loop. As seller it sets a floor 37% of the way from its cost to 100, asks the floor plus 30 points in every round (on average 52.9 points above cost), and at the end accepts only bids at or above the floor (on average 25.2 points above cost). As buyer it bids a quarter of its value for four rounds and 60% in the last. C\* opens near the extreme, concedes very late toward a target, partly mirrors the other side, accepts any offer within 18.5 points of its own next offer, at the seller's final response accepts any bid about 10.5 points above cost, and practically never walks away. Against the H models, A\* as seller closes 0.34 of games against C\*'s 0.59; the models walk away before the deadline in 0.51 of A\*'s selling games (C\*: 0.34), and A\* refuses the last bid in 0.16. A\*'s deals are richer (it takes 91.7% of the surplus in its deals against C\*'s 87.3%), but this does not compensate for the lost deals. Against the AI-written group, A\* as seller refuses the final bid in 0.84 of games (C\*: 0.56); the five non-H opponents with the largest gaps are AI-written strategies against which A\* as seller closes 0.06 to 0.13 of games. As buyer, A\*'s low fixed bids cost little on average (Δ buyer −0.35) because they gain against the AI-written group and lose against the H models.

*Development-pool ordering.* This comparison uses development data. On F2, C\* already earned more surplus than A\* (U(F2) 57.8 against 53.5) and had the higher S2 (54.8 against 50.9). The selection rule weights robustness equally, and the protocol deliberately compared S2-selected strategies rather than each arm's best surplus earner. Under the surplus-only reading of "strongest", the top-U(F2) entry of each arm, the gap is smaller: −2.26 (−3.30 to −1.23; exploratory, Deviation 6).

### 5.6 Exploitability

*Pre-specified comparison.* Version (i) of S_adv, reported descriptively, leaves A\* 44.9% and C\* 51.2% (X: 1.8 and 2.3; spread over the three search runs 0.78 and 0.38). Adding the league attackers (version (ii)) changes neither. For three other members version (ii) is higher, not lower (Last Word 40.8 → 50.6, AgentGG 44.9 → 48.8, Tuned Gate (a3) 43.0 → 48.4): S_adv is the share left by the attacker that earns the most for itself, and a league attacker that out-earns the searched one can leave the target more (the attacker's objective is its own payoff, not the target's loss). For Ratchet version (ii) is 0.5 lower (47.6 → 47.1), and for the other members it is unchanged. Of the 25 ranking-set members that trade, C\* alone is on the frontier of (U, S_adv) (Figure 2).

The companion metrics point the same way. The best attacker's own share is 34.6 against A\* and 39.9 against C\*. In self-play A\* keeps a 15.0% share (efficiency 30.0%) and C\* 24.7% (49.3%). A\*'s held-out deal rate is 0.31 as seller and 0.49 as buyer, C\*'s 0.55 and 0.47; the mean agreement round is 4.56 and 4.14. For reference, Posted Price (PP) keeps 49.8 against its best attacker (U 39.0). Its X is negative because its best attacker simply accepts its price, whereas held-out opponents often refuse it (deal rates 0.30 and 0.43), so its U is below its S_adv. The comparison has a known tilt: only the league received fresh-attacker feedback during discovery (Deviation 1), which should favor A\* on S_adv; C\* is nevertheless higher.

![Figure 2. Held-out surplus U against S_adv (version (i)) for 25 ranking-set strategies (the never-trade strategy, at (0, 0), is not shown). The ringed point, the Computer-Tuned Champion (C\*), is the only strategy that no other strategy matches or exceeds on both measures. Descriptive.](figures/v2/final_frontier.png){width=66%}

*White-box attacker.* The protocol required this attacker to be reported separately; the comparison below is descriptive. Against the attacker that reads the target's code, C\* falls to 35.3%, while the league's readable-floor strategies keep 46 to 48%: Open Floor (A\*) 47.1, its cheat-sheet version 47.4, Signal Floor 48.1, Decoy Gate 46.5, Open Floor High Start 47.1; the Pocket Rule keeps 48.3. The ordering of A\* and C\* on exploitability therefore depends on the attacker. Against a search that observes only moves, C\* is harder to exploit; against an attacker that reads the code, the AI agents' strategies are. The white-box result rests on one attacker design per target, has no interval, and was excluded from S_adv by design (Deviation 3).

### 5.7 Ease of execution and the practical-significance rule

*A\* against its own cheat sheet.* This pre-specified comparison is descriptive. A\* is tier 2, so the rule reads "not needed: A\* is executable without a computer". T\* is the distilled A\* (Open Floor, Cheat-Sheet Version; seller floor rounded from 37% to 40% of the room, where the room is the distance from the seller's cost to 100). A\* earns 2.1% more than T\* (95% CI 1.8% to 2.4%; L₁₀ = U(A\*) − 1.10 · U(T\*) = −3.62, CI −4.11 to −3.13), so the full version adds little over its cheat sheet.

*Across the ranking set.* This comparison is exploratory, ranked in hindsight on R2. The best strategy overall, C\*, requires a computer (tier 3). Table 6 compares it with the best tier-2 and tier-1 strategies.

: Table 6. Exploratory (post hoc): the practical-significance rule applied across the ranking set (Fieller-type intervals for a ratio, obtained by inverting the test of the linear contrast, paired per opponent, unadjusted). C\*: U 53.5, S_adv 51.2.

| C\* over | Tier | U ratio − 1 (95% CI) | Under 10%? | S_adv of the simple strategy |
|----------------------------------|------|----------------------|----------------------|----------------|
| Shaded Slow Conceder (best tier 2 by U, ablations excluded) | 2 | 4.6% (1.6% to 7.9%) | yes, whole interval | 35.3 |
| Signal Floor (best tier 2 by held-out S2) | 2 | 7.5% (4.4% to 10.9%) | point estimate yes; interval reaches 10.9% | 48.1 |
| Pocket Rule (best tier 1) | 1 | 11.1% (4.7% to 18.1%) | unclear; interval includes 10% | 49.0 |

The condition "all else being equal" does not hold for the Shaded Slow Conceder, which keeps only 35.3 against its best attacker. Signal Floor, written by agent a4, has the best held-out balance among tier-2 strategies (U 49.8, S_adv 48.1, S2 49.0); it gives up about 3.7 points of U and 3.1 of S_adv relative to C\*, and its surplus gap is 7.5% at the point estimate. On this exploratory basis, Signal Floor is the strategy that the practical-significance rule would recommend to a person executing a strategy without a computer, with the caveat that its interval does not exclude a gap slightly above 10%. The tier-1 Pocket Rule is close behind (U 48.1, S_adv 49.0).

### 5.8 Population view: the agents' best entries against the five tuning winners

Table 7 and Figure 3 compare each league agent's best entry with each tuning seed's winner. On surplus the tuning winners are higher (medians 51.8 against 49.8); on S_adv the agents' best entries are higher than four of the five tuning winners (medians 45.2 against 40.0); C\* is the exception, high on both. In an exploratory comparison, the mean U of the agents' best entries minus the mean U of the tuning winners is −1.66 (95% CI −2.51 to −0.81, paired per opponent, conditional on these 11 strategies). The population view thus shows a smaller surplus gap than the primary contrast and a robustness advantage for the agents over most tuning winners; it does not alter the headline, which is the pre-specified contrast of the two selected strategies.

: Table 7. Each league agent's best ranking-set entry by development S2, compared with each tuning seed's winner (U and S_adv pre-specified, from the stage files). For a5 the best entry is Open Floor, High Start, not A\*; for a2 it is Decoy Gate (a2, no last-ask signal), while a2's island-I champion Decoy Gate has U 50.6 and S_adv 44.7.

| Group | Strategy | U | S_adv | held-out S2 |
|---|---|---|---|---|
| AI agent best | Ratchet (a6) | 50.2 | 47.6 | 48.9 |
| AI agent best | Decoy Gate (a1) | 49.8 | 44.7 | 47.3 |
| AI agent best | Signal Floor (a4) | 49.8 | 48.1 | 49.0 |
| AI agent best | Tuned Gate (a3) | 49.7 | 43.0 | 46.3 |
| AI agent best | Decoy Gate (a2, no last-ask signal) | 49.6 | 45.4 | 47.5 |
| AI agent best | Open Floor, High Start (a5) | 47.0 | 44.9 | 45.9 |
| tuning winner | Computer-Tuned Champion = C\* (seed 5) | 53.5 | 51.2 | 52.4 |
| tuning winner | Computer-Tuned Run 1 | 51.9 | 40.9 | 46.4 |
| tuning winner | Computer-Tuned Run 4 | 51.8 | 40.0 | 45.9 |
| tuning winner | Computer-Tuned Run 2 | 50.7 | 38.7 | 44.7 |
| tuning winner | Computer-Tuned Run 3 | 47.2 | 39.2 | 43.2 |

![Figure 3. Held-out U and S_adv of the six agents' best entries and the five tuning seeds' winners; bars are medians. Descriptive.](figures/v2/final_population.png){width=82%}

In the pre-specified head-to-head meta-game among ranking-set members (not against R2), the symmetric Nash equilibrium is the pure strategy Open Floor, Lenient Final Answer (payoff 42.2), and replicator dynamics, in which strategies that earn more grow in the population [@taylor1978evolutionary], converge there from 99.5% of starting points; the remainder converge to Tit-for-Tat. The maximum-entropy mixture of Nash averaging [@balduzzi2018reevaluating] is Posted Price 0.5 and Never Trade 0.5 (not unique), so it does not rank the members usefully. The equilibrium strategy is an ablation of A\* because the meta-game is played among ranking-set members, most of them firm bargainers, against which a lenient final answer closes the most deals; its weakness appears only against attackers, which are not part of the meta-game.

### 5.9 The hardest opponents (pre-specified, descriptive)

The ten held-out opponents with the lowest median share across all 26 ranking-set members are AgentK instances 1 and 2 (0.5 and 0.5), HardHeaded instance 1 (4.4), Zeuthen instance 2 (7.5), HardHeaded instance 2 (11.2), BRAM instance 1 (16.2), Hardliner variant 1 (18.9), one held-out AI-written strategy (a posted floor; 19.7), MiCRO instance 1 (24.2) and Tit-for-Tat variant 2 (24.2). Seven of the ten are published agents. AgentK, an ANAC 2010 winner with an adaptive target, and HardHeaded, an ANAC 2011 winner that concedes very slowly [@baarslag2013evaluating; @baarslag2015anac], leave nearly every strategy with almost nothing. A\* earns 0.0 against AgentK and 4.6 against HardHeaded (cluster means); C\* earns 4.4 and 17.4. Section 6.5 discusses why.

### 5.10 Variation across opponent groups

Every strategy's performance varies strongly across groups: the range of a member's four group shares is 10.3 to 42.7 share points across the 25 trading members (pre-specified, stage 5; Figure 4). The weakest group is the published agents (L) for 10 of 22 members and the AI-written group (A) for the other 12 (exploratory); A\*'s weakest is L (36.9). The pre-specified Spearman correlations across the 26 members are weak: range with S_adv 0.28, range with X −0.01, SD with S_adv 0.19, SD with X 0.11. Exploratory variants (22 members, excluding never-trade and the ablations) are similar (−0.18 to 0.29). For 22 to 26 independent items the two-sided 5% threshold is about |ρ| = 0.4, and these members are related (several are versions of one strategy), so none of these correlations is evidence of an association. Uneven performance across groups does not identify the more exploitable strategies here.

The pattern is shared across classes (exploratory). Mean U (unweighted over class members) is 52 to 61 against the common tactics (C) and 56 to 63 against the human-calibrated synthetic models (H), but 35 to 41 against the published agents (L) and 38 to 42 against the AI-written strategies (A), for the AI entries (59.7 / 38.4 / 37.6 / 61.1 for C / L / A / H), the tuning winners (61.1 / 40.9 / 40.1 / 61.9), the Pocket Rule (52.4 / 34.6 / 42.3 / 63.3) and the theory strategies (52.0 / 35.1 / 40.4 / 55.8). The published group contains hard-liners such as AgentK and HardHeaded, and the AI-written group contains firm floors such as the posted floor of Section 5.9.

![Figure 4. Exploratory (post hoc): range (maximum − minimum) of U across the four opponent groups against S_adv, 22 strategies (never-trade and the ablations excluded).](figures/v2/final_variation.png){width=70%}

### 5.11 Development-to-held-out transfer and selection in hindsight (exploratory)

Every strategy lost surplus from F2 to R2 (drops of 0.2 to 9.6 points; A\* −6.8, C\* −4.2), but the ordering largely held (Figure 5): the Spearman correlation is 0.87 between U(F2) and U(R2), 0.71 between development and held-out S2, and 0.81 between development and held-out S_adv (25 members). The simplest strategies transferred best (Pocket Rule −0.2, Posted Price −0.4).

![Figure 5. Exploratory (post hoc): U on the development pool F2 against U on the held-out pool R2, 25 strategies; the dotted line marks no change.](figures/v2/final_transfer.png){width=58%}

In hindsight, A\* was the weakest AI choice available: it ranks 8th of the 8 AI ranking-set members on held-out S2 and on U, and every AI member is below C\* on both. A\* entered the league's top five by S2 in fifth place (50.9) and won step 2 on S2_sel (53.7). Island I's champion, Decoy Gate, had a higher S2_sel (54.8) but a lower S2 (50.4), so the top-five gate excluded it; on the held-out pool it earned more than A\* (pre-specified island contrast +3.86, 95% CI 2.47 to 5.25; U 50.6, S_adv 44.7). On the conventional side the same rule selected well: C\* is first of the five seeds' winners on U and on S_adv, and step 2's fresh attacker eliminated seed 3's winner, whose S2 led the pool (58.0) but whose S2_sel was 43.6. Selection regret for all final-generation candidates was not computed (Deviation 6).

The pre-specified per-role tie rule also mattered. Agent a1's first main entry ranked second at the generation-2 close (S2 52.1) but last of the 12 main entries in the selection rescore (S2 48.2), because at n = 20,000 a second attacker fell within the 0.5-point tie band in the buyer role and, as the rule prescribes, the one leaving the target less (30.7 as buyer) was taken. Without the tie rule its S2 would have been 52.4, second, inside the top-five gate in place of A\* (fifth, 50.9); its S2_sel was not computed, so whether it would have been selected is unknown.

### 5.12 Ablations of A\* (pre-specified, descriptive)

Table 8 reports A\*'s ablations. Removing the shade (H1) or the firm ending (H2) costs a little surplus and much robustness (under H2, an attacker that waits takes almost everything). The lenient final answer gains surplus and loses robustness (Section 5.4).

: Table 8. A\*'s ablations, written by an auditor before the reveal. H3 (adaptive components frozen) does not apply because A\* has no adaptive component. H4 (rules detecting named published agents) does not apply because the code audit found none.

| Version | Change | U | A\* − version (95% CI) | S_adv | X |
|----------------------|--------------------------------------|-------|-------------------|--------|------|
| Open Floor (A\*) | none | 46.7 | – | 44.9 | 1.8 |
| without the shade (H1) | offers reveal the true limit: seller asks cost + 30; buyer's last bid = value (final floor kept) | 42.5 | 4.16 (1.89 to 6.44) | 22.0 | 20.6 |
| with a soft ending (H2) | baseline end game: last ask = cost, accept any profitable final bid; last bid = value | 44.4 | 2.30 (−1.25 to 5.84) | 1.5 | 42.9 |
| Lenient Final Answer (theory check) | only the seller's final answer: accept any profitable bid | 52.7 | −6.00 (−6.61 to −5.39) | 39.0 | 13.7 |
| Cheat-Sheet Version (distilled) | seller floor rounded to 40% of the room | 45.8 | 0.95 (0.86 to 1.05) | 45.1 | 0.6 |

### 5.13 What the league produced over three generations

*Learning on the held-out pool.* This pre-specified analysis is descriptive (n = 5,000 per role). The island leaders' U(R2) by generation was 49.2, 53.5 and 49.7 (island I) and 46.4, 51.3 and 47.0 (island II; Figure 6). The contrast "last leader − generation-0 leader" is +0.51 (95% CI −2.58 to 3.60) for island I and +0.57 (−0.36 to 1.50) for island II. In both islands the generation-1 leader performed best on R2, and neither island's final leader was its best. On the development side, robust S2, which uses the lower of the close's S_adv and a fresh-attacker value, barely moved: median 48.7 → 48.2 → 49.1, best 50.4 → 51.2 → 51.0 (Appendix D gives the full learning curves and the other league dynamics).

![Figure 6. Island leaders by generation (stage 4): held-out U(R2) overall and by opponent group, with development U(F2) dashed. Descriptive.](figures/v2/final_learning.png){width=70%}

*Convergence and the agents' reasoning.* The league converged on one design family. The mean between-island behavioral distance of the main entries stayed below the protocol's novelty threshold at every close, island I collapsed to a1's gate design, and all twelve final main entries share one design: hold a high public offer and accept down to a fixed floor at 30% to 40% of the room. The agents' notes record how they arrived there. In generation 0, all six agents independently found that a side keeps about 200 f (1 − f) share points against a best-responding attacker if its floor sits at fraction f of its room, and that the development pool pays more if the public offer stays high and the floor serves only as an acceptance threshold. In generation 1 they built decoys that made a generous suite attacker the top earner, hidden floors, and snipers aimed at rivals' floors; one agent identified the problem: "the gain is from the finite attacker set, not from real robustness". After the fresh-attacker feedback (Deviation 1), every agent drew the same lesson ("a searched attacker finds the hidden floor, so only the floor itself counts"; "make the floor easy to find and impossible to pass"), and four agents made their floors readable from their offers. Several ended by scoring candidates with their own formula and found the frontier flat ("firmness and pool surplus trade one for one").

## 6. Discussion

The analyses in this section were conducted after the held-out results were known. They are exploratory (post hoc), draw on a consistency review of the materials and an additional behavior simulation (n = 2,000 games per role per pairing, on a fixed public seed), and change no pre-specified result.

### 6.1 Why the tuned baseline outperformed the league's selection

The surplus gap has a specific behavioral source in the end game described in Section 5.5. C\* holds a high price almost to the end and then, as seller, accepts a final bid that A\*, whose floor is on average 25.2 points above cost, would refuse. C\* therefore closes deals that A\* loses, which is consistent with the seller-role gap (Δ seller −13.3) and with the lost deals against the human-calibrated models, which walk away from a high fixed ask. The Lenient Final Answer ablation, which changes only this rule, reaches U 52.7, close to C\*'s 53.5 (a separate contrast, not a decomposition of Δ; Section 5.4). A\*'s firm final answer bought robustness with surplus, and against the held-out pool the robustness gained did not compensate for the surplus lost.

C\* combines this leniency with a high S_adv against the searched attackers because its offers reveal its cost (its first ask correlates 0.98 with cost) along a nonlinear path that the searched attacker family does not invert; the searched attackers leave it 51.2. Section 6.4 discusses the code-reading attacker, which does invert the path.

The agents had tried the ingredients of C\*’s approach and abandoned them. They used hidden limits and lenient final answers in generations 0 and 1, and the fresh attacker searches reduced those entries to about 40 (a5's notes: "My hidden limits were the weakness, not the strength"). After the fresh-attacker feedback they moved to firm, readable floors. On F2 the surplus cost appeared small (median U of the main entries 54.7 → 54.3), but the island leaders lost 3.9 and 4.4 points on R2 from generation 1 to 2, mostly against AI-written opponents. This is consistent with the generation-1 leaders' better held-out performance (53.5 and 51.3 against 49.7 and 47.0 for the generation-2 leaders): the generation-1 leaders were the lenient designs that the fresh search exploited (fresh S_adv 36.5 and 43.4), and they closed more deals with unseen opponents. The agents' own analysis of robustness against a best responder (Section 5.13) was correct as far as it went; what it missed, on the held-out pool, was the surplus lost to opponents that walk away from a high fixed ask.

### 6.2 Budget and information asymmetries between the arms

Several features of the comparison were symmetric by design. Both arms played the same game against the same development pool, with the same objective (S2) and the same two-step selection rule. Each tuning seed was matched to the league's game spend in every generation, and both arms ran the same three generations (Section 4.3); neither was stopped earlier than the other. The tuning arm's optimizer and its 26-parameter family were present in every agent's workspace. Each arm had one informational advantage: the league received fresh-attacker feedback (Deviation 1), and the tuning arm trained against the agents' attackers (Deviation 2).

Other features favored the conventional arm or narrow the claim. First, the agents could not learn from the tuning arm. Nothing in their workspaces or in the material published to them named a tuning strategy, score or file, and their instructions did not state that the comparator was a tuning procedure; information flowed in the other direction, since the tuning arm's attacker set grew from 52 to 64 to 76 with the league's attackers. Second, the agents did not run the optimizer. No agent script imports the CMA-ES or parametric-family modules. The agents hand-designed small rule families and tuned 2 to 10 numbers with their own short scans: 10 to 164 distinct candidates per agent per generation, 1,054 summed over agents and generations (1,045 distinct over the whole run), against 349 to 438 CMA-ES evaluations per tuning lineage per generation and 24,200 for the tuning arm as a whole.

Third, the budget match was per seed, and there were five seeds. One tuning seed spent about as many games as the whole league (six agents plus the close) in each generation (105–119 million against 95–119 million; seed means 113, 119 and 105 million in generations 0, 1 and 2, against 115, 119 and 95 million), and the best of the five seeds' winners became C\*, as pre-specified. In total the tuning arm spent 1,686 million games, 9.3 times the league agents' 182 million (5.1 times including the 147 million close games). Each agent had at most 15 million games per generation, and the six agents used 67% of their allowance. Fourth, the generations were short. The rules announced generations of about 2.25 hours, but each generation was closed as soon as all six agents had submitted, so generations 0, 1 and 2 were open for about 17, 12 and 7 minutes; a usage limit on the agents' language model then ended discovery (Deviations 4 and 8).

A natural argument holds that an AI arm with access to the optimizer cannot do worse than the optimizer, because it could always submit the optimizer's winner. That argument requires the AI arm to see the optimizer's output or to run it with a comparable budget. Here the AI arm saw no output of the tuning arm, was not told that tuning was the comparator, did not run the optimizer, and had about an eighth of one seed's games per agent per generation against the best of five seeds. The result therefore concerns AI design in place of tuning, in this league design, at this budget, over three short generations, in one run. It does not show that AI agents cannot outperform tuning, and AI design on top of tuning, with the tuning results visible, is the natural next experiment (Section 8).

### 6.3 Selection effects

The conventional arm's lead rests on one seed. Every AI entry keeps more against its best searched attacker than four of the five tuning winners, and five of the eight AI entries, led by Signal Floor and Ratchet (held-out S2 49.0 and 48.9), exceed four of the five tuning winners on held-out S2. Only C\* (seed 5) is better than every AI entry on both U and S_adv. The pre-specified method-level contrast (A\* against each seed's winner, mean −4.31, 95% CI −7.19 to −1.43) nevertheless places A\* below every seed's winner.

A\* was the weakest AI choice partly because of measurement error in selection. In step 2, the fresh attacker search (500 evaluations per role; Deviation 10) left A\* 53.8, whereas the oracle's larger search left it 44.9. The same overstatement of about 9 points affected two other designs with a readable last ask, while for every other entry and every tuning winner the two measures agree within 3.6 points. In hindsight, and not as a valid selection rule, re-ranking the league's top five with the oracle's values would have selected an entry 3.9 points of U below C\*, not 6.8.

Overfitting to the visible attackers, by contrast, was a problem for tuning rather than for the league. Tuning seed 3's winner kept 64.8 against the final attacker set on F2 but 39.2 against the oracle; it had learned which visible attacker earns most. The selection step's fresh attacker detected this (S2_sel 43.6), so it was not chosen. The AI entries' S_adv changed by 0 to 5.6 points between the two measures.

### 6.4 Exploitability depends on the attacker

The two exploitability measures disagree about A\* and C\* (Section 5.6). The pre-specified searched attacker ranks C\* as harder to exploit; the code-reading attacker ranks every AI entry (45.8–48.1) above every tuning winner (35.3–42.2). It leaves C\* 35.3 (28.5 as seller). A plausible explanation, not a tested one, is that C\*'s 26 parameters encode the lenient end game of Section 5.5 along an offer path that reveals its cost, which a code reader can invert and target, whereas the readable-floor strategies already disclose their floor. The agents, who could read each other's code and wrote attackers that invert asks, designed against code readers.

Both are legitimate threat models. A deployed strategy whose code is public, or can be inferred, faces something closer to the white-box attacker, whereas a strategy whose code is private faces an adaptive opponent that observes only moves. The same pattern, with the roles of the arms reversed, appeared in the first iteration (Appendix B), so neither iteration's exploitability ranking is independent of the attacker. S_adv from a fixed-budget search is in any case an upper bound on what a stronger attacker would leave the target. The protocol's S_adv excludes the white-box attacker, as pre-specified, and the primary Δ, which measures surplus, does not depend on it.

### 6.5 Opponent-specific behavior and deadlock with hard-headed agents

AgentK and HardHeaded leave almost every strategy with almost nothing, and this is mutual deadlock rather than an implementation error. Against a partner that never moves, AgentK's last ask is still 90% of its room above its cost, because its concession is capped by the spread of the opponent's offers, which stays near zero over five rounds. AgentK itself earns at most 10.5% against the strategies checked, HardHeaded at most 23.0%, and neither walks away before the deadline. Both are published agents adapted from long multi-round sessions to a five-round game, and their behavior reflects that compression. Because they were held-out opponents only, neither arm could adapt to them; their effect on the primary contrast is through the L group, where Δ is −4.41. Firm opponents such as these, and the firm floors of several AI-written held-out strategies, are a likely reason why every class of strategy performs worst against the published and AI-written groups (Section 5.10): the pattern is shared across classes, which suggests that it arises from the opponent groups rather than from AI design; against a firm opponent, a firm strategy deadlocks, and a lenient end game such as C\*'s recovers part of the surplus.

## 7. Limitations

*One league run and one tuning run.* Δ compares two realized strategies and is conditional on one league run, one tuning run (five seeds) and the selection rule. The league's run-to-run variance cannot be estimated; the method-level interval covers the tuning seeds only.

*A league shorter than planned, with short generations.* The protocol allowed up to eight generations; three were completed, which the protocol labels "truncated" (Deviation 4). Generations were open for about 17, 12 and 7 minutes, rather than the announced 2.25 hours (Deviation 8). Learning curves have three points. The best robust S2 was flat over the three generations, which suggests that the gain lost to truncation was small, but this is a judgment, not a measurement.

*Comparison of AI design in place of tuning.* Both arms ran the same three generations at a matched per-seed budget, but the conventional arm ran five seeds and kept the best, spent 9.3 times the league agents' games, and its results were not visible to the agents (Section 6.2). The pre-specified fallback that would have dropped lagging tuning seeds was not applied (Deviation 9), which favored the conventional arm; the verdict does not depend on it. The result does not show that AI agents cannot outperform tuning.

*Synthetic opponents, not people.* The human-calibrated group, where the gap is largest, consists of models fitted to online role-play chats without a five-round deadline; their behavior in this game is an extrapolation, and nothing here is a statement about how people bargain.

*Same-model AI-written opponents.* The held-out AI authors ran on the league agents' language model and may share blind spots with the league.

*One game.* The game has a hard deadline and no cost of waiting, so most deals occur in the final round and commitment matters. The results describe this game, not bargaining with delay costs, breakdown risk, multiple issues or impossible deals.

*Generalization over parameters, not designs, in the C group.* The held-out common tactics are fresh parameter draws from the development families. The C and H intervals are conditional on fixed families and cells, and nine of the twelve held-out published families had public names.

*The oracle is a search.* S_adv comes from a fixed-budget attacker search; a stronger attacker could leave less, so S_adv is an upper bound on robustness.

*Related ranking-set members.* Several members are versions of one strategy (three Open Floors, three entries of a1's gate design, the ablations), so correlations and population summaries are not independent evidence.

*Exploratory analyses.* The provenance check of Section 4.8, Sections 5.5 and 5.11, parts of Sections 5.2 (the re-simulation), 5.4 (the cell spread and Δ_unseen), 5.7 (the comparison across the ranking set), 5.8 (the mean difference) and 5.10 (the variants and the comparison across classes), Section 6, and Appendix E are post hoc and unadjusted; they explain and do not test.

## 8. Future work

*Hybrid discovery combining language-model agents with the optimizer.* The most promising direction suggested by these results is to let the AI agents see and learn from the conventional arm's tuned strategies and optimized parameters, and to give them the optimizer as a tool with their own budget. The present design kept the arms separate, so the agents neither observed what tuning found (for example, C\*'s lenient end game hidden in a nonlinear offer path) nor used CMA-ES to refine their own designs. A hybrid design would ask whether AI design adds to tuning rather than replaces it: agents could propose new strategy templates and parameterizations, delegate the tuning of continuous parameters to the optimizer, inspect the tuned parameter vectors and their behavior, and test hypotheses about why a tuned strategy works. Such a design could also guard against the failure observed here, in which the agents optimized against the attackers they could see while losing surplus against opponents that walk away.

*Longer leagues and replicate runs with a fresh test set.* More generations of realistic length, and several independent leagues, would allow the AI arm's run-to-run variation to be estimated. Because the present held-out pool has now been revealed, a new sealed test set would be required.

*Code-reading attackers as a first-class measure.* The white-box attacker reversed the ordering found by the black-box search. Several white-box attacker designs per target, with intervals, would make exploitability under code disclosure a measured quantity.

*Breakdown risk and other game variants.* A probability that talks collapse after each rejection would remove the free-waiting deadline effect and reward early agreement; the first iteration showed that results can change with breakdown risk. Independent values, in which a deal is not always possible, would test how efficiently a strategy detects that no agreement can work. Multi-issue negotiation would bring the setting closer to the ANAC domains.

*Human participants.* The recommended cheat sheets should be tested with people, with informed consent and stakes expressed in the game's own units, instead of synthetic models.

*Role-specific selection and recommendations.* The gap between the arms arose almost entirely in the seller role, and the protocol is asymmetric between roles. Selecting and evaluating strategies separately for each role, with pre-specified per-role estimands, would turn the per-role breakdowns reported here as descriptive results (Appendix E) into tested recommendations.

## 9. Conclusion

In a pre-specified, once-only held-out evaluation of a five-round bilateral price negotiation, the strategy selected from an open league of six AI agents earned 6.81 share points less than the strategy selected from a conventional toolkit whose winner came from budget-matched CMA-ES tuning, with a confidence interval clustered by held-out opponent lying entirely below zero. The gap arose in the seller role and against synthetic human-calibrated opponents, and exploratory analyses associate it with a firm final answer that preserved robustness against attackers at the cost of deals with opponents that walk away. The searched attacker found the AI selection more exploitable, whereas an attacker that reads code reversed that ordering. The league converged on one family of designs within three short generations and showed no measurable learning on the held-out pool. The result is a negative finding for AI design in place of tuning, in one short league run at this budget; whether AI agents that can observe and use the optimizer improve on it remains open.

## Author contributions and use of AI {-}

This project was carried out by AI agents under the direction of the author. The author chose the project's direction (AI delegates that haggle over a price, with strategies discovered in tournaments between agents) and set its constraints and standing rules (`research/brief.md`). After reviewing the first iteration, the author set the second iteration's game, its scoring scale, its ranking measures, the ease-of-use rule and the requirements for the opponents and the league (`research/brief_iteration2.md`; `research/decisions.md`, D-011, D-013 and D-015). The author reviewed progress reports and drafts and directed the revisions of this paper and of the website through written feedback (D-022). AI agents (Claude models, Anthropic), organized as a coordinating agent with subordinate agents, proposed and chose the specific research question (D-002), reviewed the literature, wrote the protocols and all code, ran the experiments and analyses, and wrote this paper, the overview and the website.

Two consequences should be stated plainly. First, the reported numbers were checked against the result files by AI agents separate from those that produced them; the author did not re-derive them independently. The record of that check (`research/audits/iter2_factcheck.md`) covers the paper's version of 16 December 2026; the rewrite of 18 December, which changed no number, was checked in a further review round by AI agents that is recorded only in the commit history. With the commands in the next section, a reader can check the stage files against their hashes and regenerate the exploratory analyses. Second, from 15 December 2026 the coordinating agent, which wrote the second iteration's protocol, ran the league, the freeze and the final evaluation, and wrote this paper, ran on the same model as the league agents (Claude Fable 5.2, Section 4.2); earlier work and some building, reviewing and fact-checking used other Claude models. The safeguards against bias from this arrangement are those of Section 4: a protocol fixed before the first generation of strategy design, a firewall between strategy designers and held-out opponents, strategies frozen with file hashes, and a final evaluation that was run once. The project's working record is in `research/` (indexed in `research/README.md`), the league agents' instructions are in `docs/` (Table 9), and the coordinating agent's standing rules are in `CLAUDE.md`; the repository's commit history records every change to them.

## Reproducibility and data availability

All code, frozen strategies, manifests, stage files and analysis outputs are in the project repository. Table 9 lists the principal artifacts; Appendix F lists the source of every reported number and figure. A supplementary strategy guide (`report/strategies_v2.md`) gives full descriptions of the 26 ranking-set strategies for both roles, and an accompanying website (HaggleLab, in `app/`) presents a subset of them for practical use.

: Table 9. Principal artifacts.

| Item | Location |
|-----------------------------------|-----------------------------------------------------------------|
| Fixed protocol | commit `59bcfc2` (`research/protocol_v2.md`, section 13) |
| Freeze (Manifest 1) | commit `da068bc` (`iter2/freeze/manifest.json`; Manifest 2: `iter2/freeze/manifest2.json`) |
| Final results | commit `7e0c316` (`iter2/final2/`, `summary.md`, `results.json`) |
| Published seeds | `iter2/freeze/seeds_revealed.json` (hash committed in `iter2/seeds_public.json` before discovery) |
| Selection, ranking set, tiers | `iter2/selection/`, `iter2/freeze/ranking_set.json`, `iter2/freeze/tiers.json` |
| League, tuning arm, pocket-rule tuning | `iter2/league/`, `iter2/control/` |
| League agents' instructions | `docs/league_agent_brief.md` (the brief; `scripts/coordinator/iter2_make_clone.py` filled in each agent's name, island, starting perspective, budget and deadline, and wrote its standing instructions), `docs/RULES_E2.md` |
| Theory notes | `research/theory_e2.md` |
| Post hoc consistency review (Section 6; exploratory; written notes plus a script) | `iter2/analysis/sense_check.md`, `sense_check.json` |

```bash
# verify both manifests and the stage files
python scripts/final2.py verify --seeds iter2/freeze/seeds_revealed.json
# exploratory analysis of the final evaluation and Figures 1-6
PYTHONPATH=src python scripts/iter2/final_analysis.py
# league report and Figures 7-11
PYTHONPATH=src python scripts/iter2/league_report.py
# consistency-review simulation (exploratory; n = 2,000 per role per pairing)
PYTHONPATH=src python scripts/iter2/sense_check.py
# website data and the strategy guide
PYTHONPATH=src python scripts/site/build_hagglelab.py
# this paper and the overview as PDF
bash report/build_v2.sh
```

The final evaluation itself must not be re-run (`python scripts/final2.py run` refuses when results exist). The procedure and file formats are documented in `docs/final2_evaluation.md`. No paid service and no live language-model call is used inside any simulation; all payoffs are in the game's own units.

## References {-}

::: {#refs}
:::

## Appendix A. Deviations from the protocol {-}

The protocol was fixed at commit 59bcfc2 before generation 0. Ten deviations followed, all recorded in section 11 of the protocol. The times below are those of the commit that first recorded each deviation; the protocol's own headings give times 1 to 38 minutes later, a difference that corrections appended to protocol section 11 record.

1. Fresh-attacker feedback for every main entry (2026-12-16 04:06 UTC, at the close of generation 1). The protocol published the fresh attacker-search value only for the two island leaders. Because agents reported steering which visible attacker earned most, and one search varied by up to 10 points between seeds, the fresh search was run three times for every main entry, and the lowest value and a "robust S2" were published to all agents. The close's scores, the leaderboard, the tuning arm's objective, the selection rule and every estimand were unchanged. Expected effect: league entries become more robust to searched attackers; the tuning arm received no such feedback, which favors the AI arm on S_adv. C\* was nonetheless less exploitable than A\* under the pre-specified comparison, so this tilt strengthens the negative reading.
2. Tuning generations 1 and 2 redone with the league attackers (2026-12-16 11:49 UTC). The file from which the tuning arm reads the league attackers was never written, so generations 1 and 2 of all five seeds trained against the fixed suite only. An independent builder found this; the file was written, the faulty runs were moved (not deleted) to a separate directory, and both generations were recomputed with the same seeds and budgets, before any held-out result existed. Expected effect: none on the estimands; the comparator is as specified.
3. Wiring fixes in the evaluation script and the pocket-rule search (2026-12-16 11:49 UTC; dry-run fixes 14:15 to 14:22 UTC, commit 5309423; all before the freeze). One line of the evaluation script misread pool rows; the pocket search's launcher looked up its specification builder in the wrong module; and a dry run with the real pool and oracle found three further wiring errors (group names, a search-run count, and S_adv versions that wrongly included the white-box attacker). All were fixed before Manifest 1, and the oracle code was unchanged. Expected effect: none on any estimand; the white-box attacker is reported separately, as the protocol requires.
4. Discovery stopped after three generations (2026-12-16 11:49 UTC). The protocol allowed up to eight generations until 2026-12-17 09:15 UTC. Generation 3 was opened, but a usage limit on the agents' language model stopped all six agents before any submitted, and the remaining weekly allowance (less than a quarter; one generation cost about a tenth) could not cover further generations together with the post-discovery work. This applies the protocol's "fewer generations" fallback for compute rather than time; under the protocol's labels, three completed generations (fewer than four) is "truncated". The tuning arm was stopped at the same generation (generation 2), with matched budgets. Expected effect: less search for the AI arm, which works against it; learning curves have three points. Because the best robust S2 was flat (50.4, 51.2, 51.0), the lost gain is probably small, but that is a judgment, not a measurement.
5. The kin-recognition screen ran once, before the freeze (2026-12-16 12:09 UTC). The protocol required the full kin-recognition and handshake screen at every close; the closes ran only an identical-copy check. The full screen was run once on the 12 final candidates. It flagged two entries of one agent against that agent's own attacker; the auditor judged them "not a handshake", and both remained eligible. Expected effect: none; no entry was removed late.
6. Four sensitivity items missing from the guarded run (2026-12-16 15:04 UTC, after the final evaluation). Stage 6 did not compute Δ_unseen, the contrast between the arms' top-U(F2) entries, selection regret per arm, or A\* re-selected without its own island's attackers. The guarded run was not repeated. Δ_unseen (−9.17) and the top-U(F2) contrast (−2.26) were computed afterward with the protocol's interval code and are labeled exploratory; selection regret is reported in hindsight for ranking-set members only; the own-island re-selection was not computed. Expected effect: none on the primary result or the secondary confirmatory family.
7. The power projection was not recorded at the freeze (2026-12-16 15:12 UTC, after the final evaluation). The projection that labels the verdict (P(no meaningful advantage | Δ = 0) = 0.885) was computed inside stage 1 of the guarded run, from the development pool's stand-in cluster differences and the sealed seed, and was not written to a file at the freeze as the protocol requires. Its inputs use no held-out outcome, so the value is the one the freeze would have recorded, but no freeze-time file documents it. Expected effect: none on the estimate, the interval or the verdict; the projection is a label.
8. The league's generations were much shorter than announced (recorded 2026-12-16 16:14 UTC, after the final evaluation; identified by the post hoc consistency review). The rules told the agents "about 2.25 h" per generation. Each generation was closed as soon as all six agents had submitted, after about 17, 12 and 7 minutes of open time; each agent worked one session per generation and used 67% of its game allowance overall. The tuning arm's game budget was still computed from the league's actual spend, as specified. Expected effect: against the AI arm. The agents explored 1,054 candidates, counted per generation, against the tuning arm's 24,200 evaluations (Section 6.2), and the result is a statement about one short league run.
9. The tuning-lag fallback was not applied (recorded after the final evaluation; identified during the final review of the materials). The protocol states that a tuning generation lagging more than one league generation behind drops seeds 5, 4, … at once. The league's three generations closed at 03:52, 04:06 and 04:17 UTC, while tuning generation 0 finished between 04:05 (seed 1) and 09:06 UTC (seed 5), so the tuning arm lagged by two generations; no seed was dropped and nothing was logged at the time. All five seeds completed all three generations before the freeze. C\* comes from seed 5, the first seed the rule would have dropped. Expected effect: in favor of the conventional arm. In hindsight, with seeds 2 to 5 dropped the C\* rule selects the published agent AgentGG, against which A\* is 6.19 points lower (secondary confirmatory family); against seed 1's winner A\* is 5.20 lower (stage 6). The verdict does not depend on this deviation.
10. The fresh development attacker ran with half the stated evaluations (recorded after the final evaluation; identified during the final review of the materials). The protocol text gives the fresh development attacker 1,000 evaluations per role; the league code hashed before discovery gives 500 (2 million games), and every such search at the closes and in selection used that budget, the same for both arms. Expected effect: a weaker selection-time attacker for all candidates alike; it probably contributed to the selection step overstating A\*'s robustness (53.8 at selection against the oracle's 44.9; Section 6.3).

## Appendix B. Comparison with the first iteration {-}

Table 10 compares the two iterations of the project.

: Table 10. First-iteration numbers are quoted from the first iteration's report (sections 7.1, 7.3 and 7.6; see Appendix F); they concern a different game and unit and are not directly comparable.

| | First iteration | Second iteration (this paper) |
|---|---|---|
| Game | 20 offers, independent values (deals not always possible), 5% breakdown after each rejection | 10 offers, buyer value always higher, no breakdown |
| Unit | price points per game | share of the pie (%) |
| AI arm | 4 workers, separate clones, 5 generations | 6 agents in 2 islands, open code within an island, 3 generations |
| Selection score | surplus on the development pool | ½ surplus + ½ S_adv |
| Primary Δ (95% CI) | +0.647 price points (0.192 to 1.101), "Superior"; the interval straddles the 0.5-point margin | −6.81 share points (−8.35 to −5.26), "no meaningful advantage (worse)" |
| Against the other tuning seeds | +0.25 to +0.28; five-seed interval −0.001 to 0.682 | A\* below every seed's winner; five-seed interval −7.19 to −1.43 |
| Code-reading attacker | left A\* 1.33, C\* 3.23 (price points) | left C\* 35.3, A\* 47.1 (share points) |

The first iteration's AI selection was labeled Superior to its comparator, but that comparator was the weakest of five tuning seeds on held-out data, and against the other four seeds the lead was about a quarter of a point, with a five-seed interval that reached zero. The second iteration simplified the game, rewarded robustness in selection, chose C\* over all five seeds, and gave the AI agents more interaction. Neither iteration found an advantage for the AI-designed strategy over the budget-matched tuning baseline once the comparison covered all tuning seeds; in the second iteration the AI selection is clearly worse. One pattern recurs with the roles reversed: a code-reading attacker hurt the first iteration's AI selection most and the second iteration's tuned selection most, so neither iteration's exploitability ranking is independent of the attacker.

## Appendix C. Implementation details {-}

### C.1 The 26-parameter strategy family {-}

The tuned strategies of class (b) are members of a parameterized family from the first iteration that follows the bidding–opponent model–acceptance decomposition [@baarslag2014decoupling]. Table 11 lists its parameters. CMA-ES searches the unit cube [0, 1]^26^, which is mapped to these ranges (the concession exponent on a log scale, categorical parameters by equal bins). Points are price points; "clock" is the turn divided by 9; the reservation is the player's own value rounded toward its side; the target is the reservation shaded in the player's favor. Six parameters are inert in this game, because it has no claims and one game per match, so the effective dimension is 20. The family nests the time-dependent tactics of @faratin1998negotiation, and every parameter vector plays validly and individually rationally.

: Table 11. Parameters of the 26-parameter family.

| # | Parameter | Component | Range | Meaning |
|------|------------------|----------------|----------------|--------------------------------------------|
| 0 | opening | bidding | 0 to 1 | opening offer, from the extreme price (0) to the target (1) |
| 1 | psi | bidding | 0.05 to 20 (log) | concession exponent (below 1 holds firm, above 1 concedes early) |
| 2 | shade | bidding | 0 to 50 points | target shaded from the reservation in the player's favor |
| 3 | reciprocity | opponent response | 0 to 2 | points conceded per point of the opponent's total concession |
| 4 | split_pull | opponent response | 0 to 1 | pull toward the midpoint of the own bid and the standing offer |
| 5 | accept_tol | acceptance | 0 to 20 points | accept an offer within this distance of the own next offer |
| 6 | accept_lookahead | acceptance | 0 to 1 | also accept an offer as good as the own planned offer this far ahead on the clock |
| 7 | final_margin | acceptance | 0 to 50 points | seller's final response: minimum surplus accepted |
| 8 | walk_time | walk-away | 0 to 1 | clock after which walking away is possible |
| 9 | walk_gap | walk-away | 0 to 100 points | walk if the standing offer is worse than the reservation by more than this |
| 10–13 | claim_kind, claim_time, claim_shade, claim_credence | claims | various | inert (no claims in this game) |
| 14–15 | adapt_up, adapt_down | cross-game adaptation | 0 to 10 points | inert (one game per match) |
| 16 | shade_slope | value-dependent shading | 0 to 1 | slope of an affine, value-dependent target |
| 17 | shade_offset | value-dependent shading | −100 to 50 points | offset of that target |
| 18 | final_commit | acceptance | 0 to 1 | final-response threshold moved this fraction toward the target |
| 19 | open_pp | opening | 0 to 1 | opening offer blended toward the optimal posted price |
| 20 | end_mode | end game | none, take-it-or-leave-it, posted | end-game mode |
| 21 | tioli_time | end game | 0 to 1 | clock at which the take-it-or-leave-it price starts |
| 22 | tioli_price | end game | 0 to 1 | that price, from the target (0) to the optimal posted price (1) |
| 23 | obst_window | stubbornness | 2 to 6 | number of the opponent's latest offers examined |
| 24 | obst_threshold | stubbornness | 0 to 10 points | largest total movement counted as stubborn |
| 25 | obst_hazard | stubbornness | 0 to 10 | in this game, a yield fraction (divided by 10) toward a stubborn opponent at the last offer |

### C.2 CMA-ES settings {-}

Both tuning classes used a (μ/μ_w, λ)-CMA-ES with the standard default strategy parameters [@hansen2001completely] on the unit cube, with infeasible samples mirrored into the cube, an initial step size of 0.3 (the cube's side is 1) and a restart from a new random mean if the step size falls below 10⁻⁸. Each iteration adds uniform random points to the CMA-ES samples (the "20% random draws" of Table 2), and the best random point replaces the worst CMA-ES sample in the update if it is better. For class (b) (26 dimensions) the population size is λ = 13 with μ = 6 parents and three random points per iteration; each lineage started from a random mean, carried its state across generations, re-evaluated its previous submissions under each generation's new seed, and spent exactly its generation budget. For class (c) (three dimensions) λ = 7 with two random points per iteration, starting from the center of the cube; each seed spent 50 million games in four phases with different common random numbers, followed by a re-evaluation of the best points on a common final seed.

### C.3 The fixed attacker suite {-}

The fixed suite has 52 attackers: eight hold-out attackers, which name the extreme price until the end and then move the opponent's last price δ points toward their own (δ = 0, 2, 4, 6, 8, 10, 15, 20); four commitment attackers, which name a fixed price at fraction 0.3, 0.5, 0.7 or 0.9 of their room and accept nothing worse; eight anchor-and-ultimatum attackers, which open at an anchor, hold it or split the difference, and end with a hold-out ultimatum; 24 mimic attackers, which imitate one development variant of each of the 12 common-tactic families for two or four own turns and then hold out; two posted-price best responders; and six offer-reading hold-out attackers, which hold out and then, at their last offer, move the opponent's last offer further in their own favor by a multiple of the opponent's latest concession step. The oracle's attacker family (Section 4.6) adds to the 26-parameter family a switch to a hold-out attacker after a searched number of turns.

### C.4 The agents' instructions {-}

Each league agent received a short instruction file, a brief and the rules of the game. The brief stated the goal (maximize S2 with the main entries; simplicity breaks ties), the agent's starting perspective, what it could see each generation (its own island's code, all results, replays of both islands' entries, the other island's attackers as black boxes, the development pool and the fixed suite), its entry slots, its budget of 15 million games per generation, the prohibitions (no kin recognition, no access outside its clone, no held-out material, no web or GitHub tools, no use of the opponent's private information) and its deliverables, including notes on what it tried. The brief did not name the conventional comparator. The full texts are listed in Table 9.

### C.5 Theoretical benchmarks {-}

Given its own value, each side's belief about the other's value is uniform on the side that allows trade: the cost is uniform below v, and the value is uniform above c. A buyer's last offer is therefore a take-it-or-leave-it bid against a seller who accepts any profitable offer; it maximizes (v − b)·P(c ≤ b | v) ≈ (v − b)·b/v, so b ≈ v/2. Symmetrically, a seller's best posted price is about (100 + c)/2. The side that posts its optimal price against a responder that accepts any profitable offer takes 50% of the pie and leaves the responder 25%; the remaining 25% is lost to no-trade, so efficiency is 75%. Because the seller's final refusal of a profitable bid is not credible, the last-offer reading favors the buyer; a seller that commits to a posted price cancels this advantage, and a committed seller facing a committed buyer almost never trades. The supplementary theory notes give exact values by enumeration of the 4,950 equally likely value pairs.

## Appendix D. League dynamics {-}

*Learning curves on the development side.* This analysis is descriptive. The best S2 at the close rose and fell (55.2, 55.3, 52.5), but most of this movement reflected the agents learning to steer which visible attacker earned most against them (Figure 7). On robust S2 the league barely moved (Section 5.13), less than the seed-to-seed spread of one fresh search (median spread 3.4 to 4.3 points). The mean gap between the close's S_adv and the fresh value was 3.7 → 9.2 → 3.5 points, so the generation-1 peak was largely due to exploiting the composition of the visible attacker set. Island I improved slightly (robust median +1.5) and island II did not (−0.9). Four of six agents raised their best robust S2 from generation 0 to 2 (a1 to a3 by about 2 points).

![Figure 7. League learning curves: best and median S2 at each close (solid) and robust S2 (dashed), by island, with the median components. Descriptive; three points per curve.](figures/v2/league_learning_curves.png){width=95%}

*Repeat losses.* This pre-specified check asks whether entries kept losing to the same tailored attackers. The main entries did keep losing most to the same, already visible attackers (Figure 8): in generation 2, 15 of 24 role slots of the best attacker went to league attackers already known at the previous close, and one attacker, written by agent a4 in generation 0, was the best attacker in all three generations. The entries did, however, lose less to them: the median share kept against known league attackers rose from 46.8 (generation 1) to 48.6 (generation 2), and generation-2 newcomers took less (49.6 kept).

![Figure 8. Repeat-loss check: median S_adv of the 12 main entries against the fixed suite, the league attackers already known, the new ones, and the close.](figures/v2/league_repeat_loss.png){width=72%}

*Diversity and convergence.* The behavioral fingerprint of a strategy records its offers and outcomes against a fixed set of probe opponents; the distance between two fingerprints is measured in price points. The mean between-island fingerprint distance of the main entries stayed below the novelty threshold D_min = 15.4 at every close (10.4, 9.0, 9.1; Figure 9), which the protocol reports as convergence (no intervention follows, and D_min is a demanding threshold). The islands remained distinguishable (between-island distance above both within-island distances), but island I collapsed to one code family (within-island distance 10.1 → 4.3): by generation 2, a2 and a3 ran a1's gate design (the design family behind the Decoy Gate strategies). Only 1 of 15 exploration entries passed the novelty rule. The audit found no cross-island copying.

![Figure 9. Behavioral diversity: mean fingerprint distance within and between islands, for main entries and for all entries; the dotted line is D_min.](figures/v2/league_diversity.png){width=72%}

*Hall of fame and search effort.* New leaders beat past leaders by more than 2 SE in 6 of 12 pairings; the pattern follows the opponent's island, not its age (Figure 10). The league spent 66.6, 66.3 and 48.8 million games in generations 0 to 2, and each tuning lineage 28.8, 29.8 and 26.3 million (Figure 11). On its own objective, each tuning seed's best S2 rose by 0.0 to 5.5 points from generation 0 to 2 (seed 5, C\*'s seed: 55.7, 56.6, 56.9). This measure is not on the close's yardstick, its attacker set grew with the league's attackers, and it had no fresh-attacker check, so it is not directly comparable with the league's curves.

![Figure 10. Hall of fame: each island leader's share against every other leader (row player's share of the pie). Descriptive.](figures/v2/league_hall_of_fame.png){width=62%}

![Figure 11. Left: games spent per agent and generation (budget 15 million). Right: the league's best close S2 and best robust S2 by generation, with each tuning seed's best S2 on its own evaluation, which is a different yardstick. Descriptive.](figures/v2/league_search_effort.png){width=95%}

## Appendix E. Per-role breakdown (exploratory) {-}

Table 12 splits U and S_adv by role for the main strategies. The breakdown uses the games in which a strategy held the given role and was looked at after the results were in; the role-averaged comparison of Section 5 remains the study's result.

: Table 12. Exploratory (post hoc): held-out U and S_adv (version (i)) by role.

| Strategy | U, seller | S_adv, seller | U, buyer | S_adv, buyer |
|---|---|---|---|---|
| Open Floor (A\*) | 41.0 | 41.6 | 52.4 | 48.2 |
| Computer-Tuned Champion (C\*) | 54.2 | 43.0 | 52.8 | 59.4 |
| Open Floor, Cheat-Sheet Version (T\*) | 39.1 | 42.1 | 52.4 | 48.2 |
| Open Floor, Lenient Final Answer | 53.0 | 29.8 | 52.4 | 48.2 |
| Decoy Gate (island I champion) | 45.3 | 41.2 | 55.9 | 48.2 |
| Signal Floor | 46.0 | 48.1 | 53.6 | 48.2 |
| Ratchet | 46.6 | 47.4 | 53.8 | 47.7 |
| Pocket Rule | 44.8 | 48.3 | 51.5 | 49.6 |
| Last Word (D) | 43.3 | 31.8 | 51.1 | 49.8 |
| Posted Price (PP) | 31.4 | 49.7 | 46.5 | 49.8 |
| AgentGG | 49.6 | 41.5 | 56.2 | 48.3 |

As seller, C\* has the highest U in Table 12, and the strategies written by the league agents earn 41.0 to 46.6. As buyer, the strategies are closer: AgentGG (56.2) and Decoy Gate (55.9) lead on U, and C\* has by far the highest buyer S_adv (59.4). The selection and practical-significance rules could therefore point to different strategies for the two roles (Section 8). The accompanying website applies a version of the practical-significance rule to each role's numbers, restricted to the strategies it can coach and choosing the simplest that qualifies; under its default settings it suggests the Pocket Rule to a seller and Decoy Gate to a buyer, against Signal Floor for both roles together.

## Appendix F. Sources of reported numbers {-}

Every number in this paper is taken from a committed file or computed from such files by a committed script. Pre-specified results come from the stage files of the once-only final evaluation (`iter2/final2/stage1_primary.json` to `stage6_sensitivity.json`); exploratory results come from `scripts/iter2/final_analysis.py` (`iter2/analysis/final_report.md` and `.json`), `scripts/iter2/league_report.py` and `scripts/iter2/sense_check.py`. Table 13 lists the sources by section.

: Table 13. Source files by section.

| Section | Sources |
|--------------|--------------------------------------------------------------------------------------|
| 1, 3 | `research/protocol_v2.md` §1–2; `research/theory_e2.md`; `iter2/final2/summary.md` (E[v − c] = 33.6667) |
| 2 | `research/literature.md`; `research/references.bib` |
| 4.1–4.7 | `research/protocol_v2.md` §1, §4–8, §13; `iter2/pools/L_split_public.json`, `iter2/heldout/reveal/L_split.json`, `iter2/pools/C_dev_variants.json`; `iter2/final2/stage1_primary.json` (`design`); `iter2/selection/selection.md`; `iter2/freeze/tiers.json`; `iter2/validation/oracle_lite_validation.md`; `iter2/final2/stage3_exploitability.json` (`budget`); `research/audits/iter2_*.md`; `report/report.md` §3 (H cells); `iter2/final2/summary.md` (run time) |
| 4.8 | `report/strategies_v2.md`; `app/data/strategy_names_v2.json`; `iter2/freeze/tiers.json`; `research/audits/iter2_provenance_check.md` (provenance check) |
| 5.1–5.2 | `iter2/final2/stage1_primary.json` (`primary`, `decision`, `power_projection`, `skew_projection`); `iter2/final2/stage6_sensitivity.json` (`bootstrap`, `leave_one_cluster_out`, `dirichlet`, `delta_without_H`, `carried_by`, `method_level`); `iter2/final2/summary.md`; `iter2/analysis/sense_check.json` (re-simulation) |
| 5.3 | `iter2/final2/stage2_family1.json` (`holm`) |
| 5.4–5.5 | `iter2/final2/stage6_sensitivity.json` (`per_stratum`, `per_role`, `per_H_variant`, `delta_clean`, `derivatives`); `iter2/analysis/final_report.md` §2, §4, §10; `iter2/freeze/derived/README.md`; `iter2/selection/selection.md` |
| 5.6 | `iter2/final2/stage3_exploitability.json` (`per_target.<name>.S_adv`, `.S_adv_with_league`, `.S_adv_whitebox`, `.X`, `.search_run_spread`, `.U_cstar`, `.deal_rate_R2`, `.mean_agreement_round_R2`, `frontier`); `iter2/final2/stage5_population.json` (`self_play`); `iter2/analysis/final_report.md` §1; `iter2/analysis/sense_check.md` |
| 5.7 | `iter2/final2/stage2_family1.json` (`ten_percent_rule`); `iter2/analysis/final_report.md` §3 and `final_report.json`; `research/decisions.md` D-021 |
| 5.8 | `iter2/analysis/final_report.md` §7; `iter2/final2/stage1_primary.json`, `stage3_exploitability.json`, `stage5_population.json` (`nash`, `replicator`, `nash_averaging`); `research/decisions.md` D-021; `iter2/analysis/sense_check.md` |
| 5.9 | `iter2/final2/stage5_population.json` (`lowest_median_R2_opponents`, `hardest_clusters`); `iter2/analysis/final_report.md` §5 |
| 5.10 | `iter2/final2/stage5_population.json` (`variation_vs_exploitability`); `iter2/analysis/final_report.md` §5–6 |
| 5.11 | `iter2/analysis/final_report.md` §8; `iter2/selection/selection.md`; `iter2/final2/stage6_sensitivity.json` (`islands`); `iter2/analysis/league_report.md` §1 |
| 5.12 | `iter2/final2/stage6_sensitivity.json` (`derivatives`); `iter2/final2/stage3_exploitability.json`; `iter2/freeze/derived/README.md`; `iter2/analysis/final_report.md` §10 |
| 5.13, Appendix D | `iter2/final2/stage4_learning.json`; `iter2/analysis/final_report.md` §9; `iter2/analysis/league_report.md` §1–6; `research/audits/iter2_code_audit.md` |
| 6 | `iter2/analysis/sense_check.md` and `sense_check.json`; `iter2/league/schedule.json`; `iter2/control/matched/*/gen_*/summary.json`; `iter2/analysis/league_agent_ledgers.csv` (one row per evaluation in the six league agents' ledgers; the full ledgers were working files and are not in the repository); `iter2/selection/selection.json`; `iter2/final2/stage1_primary.json`, `stage3_exploitability.json`, `results.json`; `iter2/analysis/final2_run.log` (the log of the final evaluation run) |
| 7, 8 | `research/protocol_v2.md` §2, §4, §11; `iter2/analysis/final_report.md` (Caveats); `research/brief_iteration2.md`; `research/decisions.md` D-011 |
| Appendix A | `research/protocol_v2.md` §5.1, §8.4, §11, §13; `research/decisions.md` D-018 to D-021; `iter2/final2/stage1_primary.json` (`decision.projection_source`) |
| Appendix B | the first iteration's report, `report/report.md` §5, §7.1, §7.3, §7.6; Sections 5.1 and 5.6 of this paper |
| Appendix C | `src/negotiation/parametric.py`, `control2.py`, `cmaes.py`, `discovery_config.py`, `attackers.py` (`fixed_suite`), `tactics/pocket.py`; `docs/league_agent_brief.md`, `scripts/coordinator/iter2_make_clone.py`; `research/theory_e2.md` §1–3 |
| Appendix E | `iter2/final2/stage1_primary.json` (`members.<name>.u_seller`, `.u_buyer`); `iter2/final2/stage3_exploitability.json` (`per_target.<name>.S_adv_seller`, `.S_adv_buyer`); website suggestions: `app/data/hagglelab.json` (`scores.all.by_role`, built from the same stage files) and `app/js/hagglelab/recommend.js` |
| Figures | drawn by `scripts/iter2/final_analysis.py` (Figures 1–6) and `scripts/iter2/league_report.py` (Figures 7–11) into `report/figures/v2/`; data: Figure 1 `iter2/analysis/final_report.json` (`why_A_lost.per_opponent`); Figure 2 `iter2/final2/stage3_exploitability.json`; Figures 3–5 `iter2/analysis/final_report.json`; Figure 6 `iter2/final2/stage4_learning.json`; Figures 7–11 `iter2/analysis/league_report.json` and `league_report.md` |
