---
title: "AI-Designed Haggling Strategies Did Not Beat Automated Search: A Pre-Specified Test in a Simple Five-Round Game"
subtitle: "Agentic Negotiation Research, iteration 2 (final iteration): paper"
date: "2026-12-16. The guarded final evaluation ran once, from 14:26 to 14:51 UTC on 2026-12-16 (`iter2/final2/`)."
bibliography: ../research/references.bib
link-citations: true
---

::: {.status}
**How to read this paper.** Every number comes from a committed file, named in a short *Sources* note at the end of each section. **Pre-specified** results are copied from the stage files of the one-time final evaluation (`iter2/final2/stage1_primary.json` to `stage6_sensitivity.json`). Items marked **EXPLORATORY** were computed after the results were known (`scripts/iter2/final_analysis.py`, `iter2/analysis/final_report.md`); they are unadjusted and carry no verdict. Payoffs are **shares of the pie** in percent; 50% is an even split of every possible deal. The human-calibrated opponents are synthetic models fitted to online chats, **not people**.
:::

## Abstract {-}

The strategy selected from an open league of six AI agents earned **6.81 share points less** than the strategy selected from a matched-budget automated search (Δ = −6.81, 95% interval across held-out opponents −8.35 to −5.26), which the pre-specified rule labels "no meaningful advantage (worse)". The game is a simple bargaining problem: a buyer and a seller hold private values, the buyer's is always the higher, and they alternate price offers for at most five rounds each. Six AI agents in two islands of three designed strategies as code for three generations; the non-AI arms were a CMA-ES search (an evolutionary optimizer) over a 26-parameter strategy family (five seeds), a three-number "pocket rule" search, four theory strategies, published negotiation agents and common tactics. Both picks were chosen by one rule on development data (half surplus, half robustness to the best of a set of attackers), frozen with file hashes, and evaluated once against 124 held-out opponents in four groups. The AI pick (Open Floor, A\*) earned 46.7% of the pie and the search pick (Search Champion, C\*) 53.5%. The gap is almost entirely in the seller role (−13.3; buyer −0.3) and largest against the synthetic human-calibrated models (−16.4). The search pick was also harder to exploit by the post-freeze attacker search (it kept 51.2% against its best attacker; A\* kept 44.9%), although the AI league alone received fresh-attacker feedback during discovery (Deviation 1). A separately reported white-box attacker that reads the code (descriptive) reverses that ordering: it leaves C\* 35.3%, while the AI league's readable-floor strategies keep 46 to 48%. In Family 1, A\* is lower than the best published agent (−6.19) and higher than Tit-for-Tat (+8.42), with no conclusion against the pocket rule or the theory pick. On the owner's 10% rule, A\* needs no computer (tier 2), and across the ranking set (EXPLORATORY) the tier-2 strategy with the best held-out balance of surplus and robustness is the AI agent a4's Signal Floor (C\* earns 7.5% more, 95% interval 4.4% to 10.9%, so a gap above 10% is not excluded). Over three generations, the agents' scores against fresh attackers were flat. This is one league run and one control run, stopped after three generations by a usage limit, against synthetic opponents. An after-the-fact sense check (EXPLORATORY, section 9) adds that the agents never saw the search's results, did not run its optimizer themselves, and spent about a ninth of the control arm's games in generations of 7 to 17 minutes, so the result concerns AI design instead of search at this budget, not AI design on top of search.

## 1. The question

The owner's brief for this final iteration asks for "Simple problem, deep efficient research" (`research/brief_iteration2.md`). The fixed protocol states one question:

> *When AI agents compete in an open league to design haggling strategies for a simple five-round price negotiation in which a deal is always possible, does the strategy they select capture more of the available surplus than the strongest non-AI strategy (automated search, simple rules, theory, published agents, common tactics), against opponents no designer has seen, and how exploitable is it?*

**The answer is no.** The AI league's pick captured less surplus than the non-AI pick, and it was also more exploitable by the pre-specified attacker search. The rest of this paper reports the size of the gap, where it comes from, what the league learned (little that held up), and which simple strategy a person could follow.

"Unseen" means unseen *instances*. Two parts are drawn from families the designers knew (fresh parameter draws of the common tactics, and refits of the human-calibrated model code, variants A and B); the published agents, the AI-written strategies and human-calibrated variant K are unseen designs.

*Sources:* `research/protocol_v2.md` §1; `research/brief_iteration2.md`.

## 2. Background

This section reuses the literature review of iteration 1 (`report/report.md`, section 2), cut to what bears on this game.

**Negotiation agents.** Time-dependent tactics set each offer as a function of time; one exponent separates Boulware agents, which hold firm until the deadline, from conceders [@faratin1998negotiation]. The Automated Negotiating Agents Competition (ANAC) concluded that no strategy beats all others everywhere [@baarslag2015anac; @jonker2017anac], and a tournament winner is a winner relative to its field [@baarslag2013evaluating]. Automated configuration of one parameterized agent beat past competitors [@renting2020automated], which is why the non-AI control here is a serious, matched-budget search.

**Bargaining theory.** With alternating offers, a finite horizon and no cost of delay, the last proposer has the advantage [@stahl1972bargaining; @rubinstein1982perfect]. With private values no mechanism is always efficient [@myerson1983efficient]. Commitment can win a bargain [@schelling1956essay; @fershtman1991observable], but incompatible commitments cause disagreement [@crawford1982theory], and obstinate types turn bargaining into a war of attrition [@abreu2000bargaining]. Against a best responder, no committed seller beats the optimal posted price [@riley1983optimal].

**Evaluating strategies in populations.** Round-robin scores depend on the field [@axelrod1980effective]; meta-game methods rate agents within a simulated population [@balduzzi2018reevaluating], whose real instances often cycle [@czarnecki2020spinning]. Exploitability measured by a best-response search depends on the search's strength [@timbers2022approximate].

**AI systems that write code under selection.** Language-model-guided program search pairs a model that proposes programs with an automatic evaluator [@romeraparedes2024mathematical; @novikov2025alphaevolve]; in adversarial settings the evaluator is a changing population [@hennes2026codespace; @kumar2026digital; @yang2026codeclash]. Prompted language-model negotiators are exploitable by rigid tough heuristics [@smithline2025measuring] and by profit-seeking opponents [@wang2026profit].

**Novelty.** We make no novelty claim for this iteration. Iteration 1's narrow statement (`report/report.md` §2.6) rested on a literature search for iteration 1's design and is not repeated here.

*Sources:* `report/report.md` §2; `research/references.bib`.

## 3. The game (E2)

- **Values.** Two distinct points of {0.5, 1.5, …, 99.5} are drawn uniformly at random; the buyer's value v is the higher and the seller's cost c the lower, so a deal is always possible. The prior is common knowledge.
- **Moves.** There are T = 10 offer turns, that is, five rounds in which each side names a price once. The seller moves at even turns and the buyer at odd turns. At each turn the mover accepts the standing offer, names an integer price from 0 to 100, or walks away (no deal). At the last turn the seller only accepts or walks.
- **Payoffs.** On a deal at price p the buyer gets v − p and the seller p − c; without a deal both get 0. There is no breakdown risk and no cost of waiting, cheap talk is off, and there is one game per match.
- **Roles.** Every strategy plays each role equally often, and results are averaged over the two roles.
- **What a strategy sees.** The public rules, its own role and value, and the offers so far: never the opponent's value, identity, code or the match seed. An automated firewall enforces this.
- **Unit: share of the pie.** share = 100 × payoff / E[v − c], where E[v − c] = 101/3 ≈ 33.67 price points. A strategy that strikes every deal and splits every surplus evenly scores 50%. All results below are in share points (percentage points of the pie).

**Deadline caveat.** Waiting is free and the deadline is hard, so theory predicts that deals cluster in the last round. In equilibrium the seller's threat to refuse a profitable final bid is not credible, and the buyer, who makes the last offer, takes about half the pie (with 75% efficiency). But programs can commit credibly, which turns the game into a commit-or-yield contest: a player that commits to one price takes about half the pie from an opponent that yields, and two committed players never trade. The results describe this game, not haggling with real costs of delay.

*Sources:* `research/protocol_v2.md` §1–2; `research/theory_e2.md` (cited by the protocol); `iter2/final2/summary.md` (E[v − c] = 33.6667).

## 4. Design

### 4.1 Development and held-out opponents

| Group (weight 1/4) | Development pool F2 (designers could read the code) | Held-out pool R2 (hidden until after the freeze) |
|---|---|---|
| C, common tactics | 12 families × 2 variants | the same 12 families × 2 fresh secret parameter draws |
| L, published agents | 12 families × 2 instances | the other 12 families × 2 instances (split by a sealed salt) |
| A, AI-written | iteration 1's 40 held-out-author strategies | 10 new isolated authors × 4 strategies |
| H, human-calibrated (synthetic) | 12 cells × model variants A, B | 12 cells × variants A, B and K (K out-of-model) |

: Opponent pools. F2 has 112 members; R2 has 124 members in 46 clusters (C 12, L 12, A 10, H 12), every stratum above its minimum cluster count, and none dropped. In code the held-out strata are called C_R, L_R, A_R and H_R.

The H opponents are models fitted to role-play chats from CraigslistBargain [@he2018decoupling] in iteration 1. They were fitted to chats without a five-round deadline, so their behaviour in E2 is an extrapolation, and they say nothing about people. The C and H intervals are conditional on the fixed 12 families and 12 cells. Nine of the 12 held-out published families come from iteration 1, whose family names were public, so for them only the code was hidden; the H_R models were also published in iteration 1 and were held out from the designers by the firewall only. The held-out AI authors worked in isolated directories from a sealed, pre-hashed prompt, saw only the rules and the classic baselines, and ran on the same model tier as the league agents.

### 4.2 Metrics

- **U(d; P)**, the surplus measure: d's expected share per game against pool P, averaged over the two roles, with each of the four strata weighted 1/4 and clusters weighted equally within a stratum. An H cell counts ½ × mean(A, B) + ½ × K.
- **S_adv(d)**, the exploitability measure: d's share against the attacker that earns the **most for itself** against d, chosen per role and then role-averaged. Attackers within 0.5 share points of the best count as tied, and ties go to the attacker that leaves d less. An attacker written by d's own agent never counts. A strategy that never trades has S_adv = 0, so robustness is always read as the pair (U, S_adv), never S_adv alone.
- **X(d) = U(d; R2) − S_adv(d)**, how much d loses when the opponent adapts to it. X is never used alone (never-trade has X = 0).
- **S2(d) = ½ U(d; F2) + ½ S_adv(d; attacker set)**, the selection score: the owner's two ranking measures, surplus and exploitability, with equal weight.
- **Δ = U(A\*; R2) − U(C\*; R2)**, the primary estimand, paired per held-out opponent with common random numbers (n = 20,000 games per role per pairing). It compares two realized strategies and is conditional on one league run and the control's five seeds.

### 4.3 Ease of execution: three tiers and the owner's 10% rule

Before the reveal, an auditor assigned each strategy a tier, and a second auditor checked it (a disagreement takes the harder tier): **tier 1, pocket rule** (at most three numbers: an offer schedule fixed in advance plus an acceptance rule); **tier 2, cheat sheet** (an offer table plus at most two if-then reactions to the opponent); **tier 3, needs a computer** (anything else). The owner's rule: if an AI strategy adds less than 10% surplus over a simple strategy, all else equal, a person should use the simple one, and the AI strategy only online or for very important deals. The protocol tests it as r = U(A\*)/U(T\*) − 1, where T\* is the best tier-1 or tier-2 candidate; if A\* is itself tier 1 or 2 the rule reads "not needed: A\* is executable without a computer" and is reported descriptively.

### 4.4 The AI arm: an open league in two islands

Six AI agents, all on one model, worked in two islands of three (I: a1, a2, a3; II: a4, a5, a6). Each started from a different lens (game theory and commitment; opponent modelling; learning and evolution; probing and deception; simplicity and robustness; exploiting rivals) and could switch freely. Per generation an agent could submit up to two **main** entries, one **exploration** entry (which had to pass a behavioural-novelty rule) and up to two **attacker** entries aimed at the leaders (a bounty board credited successful attackers). Within an island, agents saw and could run each other's code; across islands they saw results only, and the other island's attackers only as compiled black boxes. Each agent had 15 million games per generation in a ledgered harness. At each close every entry played F2 at n = 5,000 per role, every other entry, and the attacker set (a fixed suite of holdout, anchor-and-ultimatum, mimic, posted-price best-response and commitment attackers, plus every league attacker submitted so far). The leaderboard showed S2 and its parts.

### 4.5 The non-AI arms

| Class | What | Candidate |
|---|---|---|
| (b) matched-budget search | CMA-ES plus 20% random draws over the 26-parameter family of iteration 1, objective S2, 4 lineages, 5 seeds; generation g trains against the attacker set the agents saw in generation g; per generation each lineage spends max(largest single-agent spend, league total / 4) plus a quarter of the league's close games | each seed's winner |
| (c) pocket rules | CMA-ES over a three-number rule (opening fraction, per-round concession fraction, final margin), 50 M games per seed, 3 seeds | best of the 3 seeds |
| (d) theory | posted price (PP), last-offer deadline (D), shaded slow conceder (CSB), stubbornness detector (AGD), re-derived for E2 before discovery | each |
| (e) published agents | the 24 F2 instances | each |
| (f) common tactics | the 24 F2 variants | each |

: Non-AI comparators. C\* is the top of all candidates of classes (b) to (f).

### 4.6 Selection, freeze and reveal

Every selection used the same two steps: (1) the top 5 of the pool by S2 against the final attacker set; (2) within those 5, the highest **S2_sel = ½ U(F2) + ½ S_adv(fixed suite plus one fresh attacker search built against the candidate)**, with equal search budgets. A\* is the top of the active league entries at the last close; C\* the top of classes (b) to (f); the island champions the top within each island; and T\* the top among tier-1 and tier-2 candidates, including a cheat-sheet ("distilled") version of A\* written by an auditor. The frozen **ranking set** (26 strategies after deduplication) adds each agent's best entry, the five control winners, every class best, the theory strategies, A\*'s ablations, the best holdout ("Last-Minute Ultimatum", the opponent that beat iteration 1's C\*), and never-trade.

Then: audits of transcripts and code; tiers, ablations (versions of A\* with one part changed) and the distilled A\*; **Manifest 1** (hashes of the ranking set, code, configs, the sealed-seed digest and the margin; commit da068bc); the reveal of the held-out pool (salt and family list checked against committed hashes, the C draws, the new published-agent implementations, the sealed AI-written strategies); **Manifest 2**; and the final evaluation.

Audit results (`research/audits/iter2_*.md`): the transcript audit of the six league agents found no disqualifying (held-out) access and no web or GitHub tool use; its only hits were 4 in the shared-scratch class (a4 and a5 wrote their own files to the session's shared scratch directory; not disqualifying, and no use as a cross-agent channel was found). The code audit found nothing disqualifying: no kin recognition or handshake, no rule aimed at a named published agent, no cross-island copying, and all 12 candidates deterministic and passing the close's firewall battery. The audit of the non-AI builders found one directory listing of iteration 1's held-out published agents' folder (`heldout/L_R`) by the control's builder, with no file opened.

### 4.7 The once-only final evaluation and the analysis plan

`final2.py` verifies both manifests, commits a "started" marker and runs six stages once (primary; Family 1; exploitability; learning on R2; population; sensitivity), refusing to run if a results file exists. **Primary interval:** stratified cluster-level t with Satterthwaite degrees of freedom, so uncertainty is across held-out opponents, not only across simulated games. **Decision rule** with margin m = 3.0 share points: *Superior* if the lower bound > 0; otherwise *no meaningful advantage* if the upper bound < m (sub-label "worse" if the upper bound < 0); otherwise *inconclusive*. **Family 1** (Holm's step-down correction for multiple comparisons, familywise 0.05, two-sided, directional): A\* against the best member of each class other than C\*'s. Everything else is descriptive. **Exploitability oracle** (post-freeze, per target and role): the fixed suite plus 3 CMA-ES runs × 1,500 evaluations over an attacker family; version (i) uses these common attackers, version (ii) adds the league attackers; a **white-box attacker** that reads the target's code at design time is reported separately. The chosen attacker is re-evaluated at n = 50,000 per role. The oracle passed its four pre-discovery validity controls in both roles.

*Sources (section 4):* `research/protocol_v2.md` §1, §4–8, §13; `iter2/final2/stage1_primary.json` (`design`); `iter2/selection/selection.md`; `iter2/freeze/tiers.json`; `iter2/validation/oracle_lite_validation.md`; `iter2/final2/stage3_exploitability.json` (`budget`).

## 5. Results

![**Figure 1.** Held-out surplus U against S_adv (version (i)) for 25 ranking-set strategies (never-trade at 0, 0 not shown). The ringed point, the Search Champion (C\*), is the only strategy not dominated on both. Descriptive. Source: `iter2/final2/stage3_exploitability.json`.](figures/v2/final_frontier.png){width=82%}

### 5.1 Primary contrast (pre-specified)

A\* = Open Floor (`g02/a5/main1`, agent a5, island II); C\* = Search Champion (`c2_control_seed_5_s2_g02_1`, control seed 5). Across the 124 held-out opponents, **U(A\*; R2) = 46.7%** and **U(C\*; R2) = 53.5%**, so **Δ = −6.81 share points (95% CI −8.35 to −5.26; SE 0.75, Satterthwaite df 24.9)**. The whole interval is below 0 and below the margin m = 3.0, so the pre-specified verdict is **"no meaningful advantage (worse)"**. The projected probability of a "no meaningful advantage" verdict if Δ were 0 is 0.885. The stage file records that this projection was computed inside stage 1 from development-pool plug-ins because no freeze-time record existed (`decision.projection_source`); the protocol had asked for it at the freeze (Deviation 7). The false-Superior rate of the skew check is 0.051, above its 0.035 threshold, but that check only sub-labels a Superior verdict, so it does not apply. The simulation SE of Δ is 0.018.

The result holds up under every pre-specified sensitivity analysis (all descriptive): a cluster bootstrap gives −6.80 (−8.22 to −5.42); leaving out any one cluster leaves Δ between −7.06 and −6.42; Dirichlet reweighting of clusters gives P(A\* above C\*) = 0.0; and without the H stratum (C, L, A at 1/3 each) Δ is −3.60 (−5.66 to −1.55), still "worse". The "carried by one stratum" flags are checked only after a Superior verdict, so they were not checked.

**Against all five control seeds (method level, descriptive).** Δ against each seed's winner is −5.20, −3.97, −0.48, −5.10 and −6.81 (seeds 1 to 5); the five-seed mean is −4.31 (95% CI −7.19 to −1.43), covering opponent and control-seed variation. A\* is below every seed's winner. The league's run-to-run variation cannot be estimated, because there was one league run.

*Sources:* `iter2/final2/stage1_primary.json` (`primary`, `decision`, `power_projection`, `skew_projection`); `iter2/final2/stage6_sensitivity.json` (`bootstrap`, `leave_one_cluster_out`, `dirichlet`, `delta_without_H`, `carried_by`, `method_level`); `iter2/final2/summary.md`.

### 5.2 Family 1 (pre-specified, confirmatory)

| A\* against (class best) | Δ (95% CI) | Holm-adjusted p | Conclusion |
|---|---|---|---|
| Pocket Rule (pocket) | −1.44 (−4.65 to 1.77) | 0.73 | no conclusion |
| Last Word, D (theory) | −0.50 (−1.96 to 0.96) | 0.73 | no conclusion |
| AgentGG, published agent | −6.19 (−7.76 to −4.62) | < 0.0001 | A\* lower |
| Tit-for-Tat (tactics) | +8.42 (5.39 to 11.44) | < 0.0001 | A\* higher |

: Family 1 (Holm, familywise 0.05, two-sided). The family has four members because A\* is tier 2, so the 10% rule is descriptive (section 5.4).

A\* cannot be told apart from a three-number pocket rule or from the theory pick, is below a re-implemented published agent, and is above Tit-for-Tat.

*Sources:* `iter2/final2/stage2_family1.json` (`holm`); `iter2/final2/summary.md`.

### 5.3 Exploitability

**Pre-specified comparison (version (i), descriptive).** The attacker search leaves **A\* 44.9%** and **C\* 51.2%** (X: 1.8 and 2.3; spread over the three search runs 0.78 and 0.38). Adding the league attackers (version (ii)) changes neither. For three other members version (ii) is higher, not lower (Last Word 40.8 → 50.6, AgentGG 44.9 → 48.8, Tuned Gate (a3) 43.0 → 48.4): S_adv is the share left by the attacker that earns the most for itself, and a league attacker that out-earns the searched one can leave the target more (a spiteful attacker earns no credit, protocol §1); for Ratchet it is 0.5 lower (47.6 → 47.1), and for the other members it is unchanged. Of the 25 trading ranking-set members, C\* alone is on the frontier of (U, S_adv) (Figure 1). The companion metrics point the same way: the best attacker's own share is 34.6 against A\* and 39.9 against C\*; in self-play A\* keeps a 15.0% share (efficiency 30.0%) and C\* 24.7% (49.3%); A\*'s held-out deal rate is 0.31 as seller and 0.49 as buyer, C\*'s 0.55 and 0.47; mean agreement round 4.56 and 4.14. For reference, the theory posted price keeps 49.8 against its best attacker (U 39.0). This comparison has a known tilt: only the league received fresh-attacker feedback during discovery (Deviation 1), which should favour A\* on S_adv. C\* is still higher.

**The white-box attacker (pre-specified to be reported separately; the comparison below is descriptive).** For every deterministic target the oracle also built an attacker that reads the target's code at design time and sees only moves at run time. Against it, **C\* falls to 35.3%**, while the league's readable-floor strategies keep **46 to 48%**: Open Floor (A\*) 47.1, its cheat-sheet version 47.4, Signal Floor 48.1, Decoy Gate 46.5, Open Floor High Start 47.1; the Pocket Rule keeps 48.3. So the ordering of A\* and C\* on exploitability depends on the attacker: against a search that sees only moves, C\* is harder to exploit; against an attacker that reads the code, the AI agents' strategies are. A plausible reading, not a tested one: C\*'s 26 numbers hide an end-game that, at the seller's final response, accepts any bid about 10.5 points above cost (section 5.6), which a code reader can target, whereas the readable-floor strategies already announce the one number that matters. The white-box result is one attacker design per target, without an interval, and was kept out of S_adv by design (protocol §6.4, §7; Deviation 3).

*Sources:* `iter2/final2/stage3_exploitability.json` (`per_target.<name>.S_adv`, `.S_adv_with_league`, `.S_adv_whitebox`, `.X`, `.search_run_spread`, `.U_cstar`, `.deal_rate_R2`, `.mean_agreement_round_R2`, `frontier`); `iter2/final2/stage5_population.json` (`self_play`); `iter2/analysis/final_report.md` §1 (WB column).

### 5.4 The owner's 10% rule

**A\* against its own cheat sheet (pre-specified, descriptive).** A\* is tier 2, so the rule reads **"not needed: A\* is executable without a computer"**. T\* is the distilled A\* (Open Floor, Cheat-Sheet Version; seller floor rounded from 37% to 40% of the room). A\* earns 2.1% more than T\* (95% CI 1.8% to 2.4%; L₁₀ = −3.62, CI −4.11 to −3.13), so the full version adds little over the cheat sheet.

**Across the ranking set (EXPLORATORY; ranked in hindsight on R2).** The best strategy overall, C\*, needs a computer (tier 3). Compared with the best tier-2 and tier-1 strategies:

| C\* over | tier | U ratio − 1 (95% CI) | Under 10%? | S_adv of the simple strategy |
|---|---|---|---|---|
| Shaded Slow Conceder (best tier 2 by U, ablations excluded) | 2 | 4.6% (1.6% to 7.9%) | yes, whole interval | 35.3 |
| Signal Floor (best tier 2 by held-out S2) | 2 | 7.5% (4.4% to 10.9%) | point estimate yes; interval reaches 10.9% | 48.1 |
| Pocket Rule (best tier 1) | 1 | 11.1% (4.7% to 18.1%) | unclear; interval includes 10% | 49.0 |

: EXPLORATORY: the 10% rule applied across the ranking set (Fieller-type intervals for a ratio, paired per opponent, unadjusted). C\*: U 53.5, S_adv 51.2.

"All else equal" does not hold for the Shaded Slow Conceder: it keeps only 35.3 against its best attacker. **Signal Floor** (`g02/a4/main2`, written by agent a4) has the best held-out balance among tier-2 strategies (U 49.8, S_adv 48.1, S2 49.0); it costs about 3.7 points of U and 3.1 of S_adv against C\*, and its surplus gap is 7.5% at the point estimate. On this basis, the recommendation for a person following the owner's rule is **Signal Floor (EXPLORATORY)**, with the caveat that its interval does not exclude a gap slightly above 10%. The tier-1 Pocket Rule is close behind (U 48.1, S_adv 49.0).

*Sources:* `iter2/final2/stage2_family1.json` (`ten_percent_rule`); `iter2/analysis/final_report.md` §3 and `final_report.json`; `research/decisions.md` D-021.

### 5.5 Population view: the agents' bests against the five control winners

| Group | Strategy (code) | U | S_adv | held-out S2 |
|---|---|---|---|---|
| AI agent best | Ratchet (`g02/a6/main1`) | 50.2 | 47.6 | 48.9 |
| AI agent best | Decoy Gate (a1) (`g02/a1/main2`) | 49.8 | 44.7 | 47.3 |
| AI agent best | Signal Floor (`g02/a4/main2`) | 49.8 | 48.1 | 49.0 |
| AI agent best | Tuned Gate (a3) (`g02/a3/main2`) | 49.7 | 43.0 | 46.3 |
| AI agent best | Decoy Gate (a2, no last-ask signal) (`g02/a2/main2`) | 49.6 | 45.4 | 47.5 |
| AI agent best | Open Floor, High Start (`g02/a5/main2`) | 47.0 | 44.9 | 45.9 |
| control winner | Search Champion = C\* (seed 5) | 53.5 | 51.2 | 52.4 |
| control winner | Search Winner, Seed 1 | 51.9 | 40.9 | 46.4 |
| control winner | Search Winner, Seed 4 | 51.8 | 40.0 | 45.9 |
| control winner | Search Winner, Seed 2 | 50.7 | 38.7 | 44.7 |
| control winner | Search Winner, Seed 3 | 47.2 | 39.2 | 43.2 |

: Each league agent's best ranking-set entry by development S2 (the ranking set's "best entry of agent"; for a5 this is `g02/a5/main2`, not A\*, and for a2 it is `g02/a2/main2`, while a2's island-I champion `g02/a2/main1` has U 50.6, S_adv 44.7) against each control seed's winner (U and S_adv pre-specified, from the stage files).

On surplus the control winners are higher (medians 51.8 against 49.8); on S_adv the agents' bests are higher than four of the five control winners (medians 45.2 against 40.0); C\* is the exception, high on both. EXPLORATORY: mean U of the agents' bests minus mean U of the control winners is −1.66 (95% CI −2.51 to −0.81, paired per opponent, conditional on these 11 strategies). So the population view shows a smaller surplus gap than the primary contrast and a robustness edge for the agents over most control winners; it does not change the headline, which is the pre-specified contrast of the two selected strategies (D-021).

In the pre-specified head-to-head meta-game among ranking-set members (not against R2), the symmetric Nash equilibrium is pure "Open Floor, Lenient Final Answer" (payoff 42.2), and replicator dynamics (a model in which strategies that earn more spread through the population) end there from 99.5% of starts; the rest end at Tit-for-Tat. Nash averaging's maximum-entropy mixture is Posted Price 0.5 and Never Trade 0.5 (not unique), so it does not rank the members usefully (`stage5_population.json`, `nash_averaging`).

![**Figure 2.** U and S_adv of the six agents' bests and the five control seeds' winners; bars are medians. Descriptive. Source: `iter2/analysis/final_report.json`.](figures/v2/final_population.png){width=82%}

*Sources:* `iter2/analysis/final_report.md` §7; `iter2/final2/stage1_primary.json`, `stage3_exploitability.json`, `stage5_population.json` (`nash`, `replicator`); `research/decisions.md` D-021.

### 5.6 Why the AI pick lost: by opponent group and by role

| | C_R tactics | L_R published | A_R AI-written | H_R human-calibrated (synthetic) | seller | buyer |
|---|---|---|---|---|---|---|
| Δ (95% CI) | −1.41 (−4.78 to 1.96) | −4.41 (−7.50 to −1.32) | −4.99 (−9.86 to −0.11) | −16.42 (−16.89 to −15.95) | −13.26 (−15.90 to −10.63) | −0.35 (−1.80 to 1.10) |

: Δ by stratum and by role (stage 6, descriptive, unadjusted).

The gap is in the **seller role** and largest against the **synthetic human-calibrated models**. Within H_R it is largest on the out-of-model variant K (−18.12; A −13.83, B −15.60) and spread evenly over all 12 cells (cell SD of Δ 0.73, EXPLORATORY). On the unseen designs only, Δ_clean (L ∪ K) is −11.27 (−12.82 to −9.71); Δ_unseen (L, A, K at 1/3), pre-specified but missing from the guarded run and computed afterwards, is −9.17 (−11.00 to −7.35; EXPLORATORY, Deviation 6).

![**Figure 3.** EXPLORATORY: U(A\*) − U(C\*) per held-out opponent, by role and group; bars are means. Source: `iter2/analysis/final_report.json` (`why_A_lost.per_opponent`).](figures/v2/final_deltas.png){width=92%}

**Mechanism (EXPLORATORY; behaviour simulation on a public seed, n = 2,000 per role per pairing; it explains and does not re-estimate U).** A\* is fully open-loop. As seller it sets a floor 37% of the way from its cost to 100, asks the floor plus 30 points in every round (on average 52.9 points above cost), and at the end accepts only bids at least the floor (on average 25.2 points above cost). As buyer it bids a quarter of its value for four rounds and 60% in the last. C\* opens near the extreme, concedes very late toward a target, partly mirrors the other side, accepts any offer within 18.5 points of its next own offer, at the seller's final response accepts any bid about 10.5 points above cost, and practically never walks. Against the H models, A\* as seller closes 0.34 of games against C\*'s 0.59; the models walk away before the deadline in 0.51 of A\*'s selling games (C\*: 0.34), and A\* refuses the last bid in 0.16. A\*'s deals are richer (it takes 91.7% of the surplus in its deals against C\*'s 87.3%), but that does not make up for the lost deals. Against the AI-written group, A\* as seller refuses the final bid in 0.84 of games (C\*: 0.56); the five non-H opponents with the largest gaps are AI-written strategies against which A\* as seller closes 0.06 to 0.13 of games. As buyer, A\*'s low fixed bids cost little on average (Δ buyer −0.35) because they gain against the AI-written group and lose against the H models.

**A one-rule check (pre-specified ablation, descriptive).** Changing only A\*'s seller final answer to "accept any profitable bid" ("Open Floor, Lenient Final Answer") raises U by 6.00 points (95% CI 5.39 to 6.61) to 52.7, close to C\*'s 53.5, but lowers S_adv from 44.9 to 39.0. A\*'s firm final answer bought robustness with surplus, and on held-out it bought too little robustness to pay. These are two separate contrasts, not a decomposition of Δ.

**Was this visible before the freeze?** Yes. On development data C\* already earned more surplus (U(F2) 57.8 against A\*'s 53.5) and had the higher S2 (54.8 against 50.9); the selection rule weighs robustness equally, and the protocol knowingly compared S2-selected strategies, not the arms' best surplus earners (D-021). The surplus-only reading of "strongest", the top-U(F2) entry of each arm, gives a smaller gap: −2.26 (−3.30 to −1.23; EXPLORATORY, Deviation 6).

*Sources:* `iter2/final2/stage6_sensitivity.json` (`per_stratum`, `per_role`, `per_H_variant`, `delta_clean`, `derivatives`); `iter2/analysis/final_report.md` §2, §4, §10; `iter2/freeze/derived/README.md`; `iter2/selection/selection.md`.

### 5.7 The hardest opponents

The ten held-out opponents with the lowest median share across all 26 ranking-set members (pre-specified, stage 5): AgentK instances 1 and 2 (0.5 and 0.5), HardHeaded instance 1 (4.4), Zeuthen instance 2 (7.5), HardHeaded instance 2 (11.2), BRAM instance 1 (16.2), Hardliner variant 1 (18.9), the AI author q07's "posted floor" (19.7), MiCRO instance 1 (24.2) and Tit-for-Tat variant 2 (24.2). Seven of the ten are published agents; AgentK (an ANAC 2010 winner with an adaptive target) and HardHeaded (an ANAC 2011 winner that concedes very slowly) leave nearly everybody with almost nothing. A\* earns 0.0 against AgentK and 4.6 against HardHeaded (cluster means); C\* earns 4.4 and 17.4.

*Sources:* `iter2/final2/stage5_population.json` (`lowest_median_R2_opponents`, `hardest_clusters`); `iter2/analysis/final_report.md` §5.

### 5.8 Does variation across opponent groups relate to exploitability?

The owner asked why results vary so much between groups and whether the variation is bad. Every strategy varies a lot: the range of a member's four stratum shares is 10.3 to 42.7 share points across the 25 trading members (pre-specified, stage 5; Figure 4). The weakest group is the published agents (L_R) for 10 of 22 members and the AI-written group (A_R) for the other 12 (EXPLORATORY); A\*'s weakest is L_R (36.9). The pre-specified Spearman correlations across the 26 members are weak: range ~ S_adv 0.28, range ~ X −0.01, SD ~ S_adv 0.19, SD ~ X 0.11. EXPLORATORY variants (22 members, without never-trade and the ablations) are similar (−0.18 to 0.29). For 22 to 26 independent items the two-sided 5% threshold is about |ρ| = 0.4, and these members are related (several are versions of one strategy), so **none of these correlations is evidence of an association**. Uneven results across groups do not mark the more exploitable strategies here.

**Why the groups differ (EXPLORATORY).** The pattern is shared across classes, so it comes from the opponent groups, not from AI design. Mean U (unweighted over class members) is 52 to 61 against the common tactics (C_R) and 56 to 63 against the human-calibrated synthetic models (H_R), but 35 to 41 against the published agents (L_R) and 38 to 42 against the AI-written strategies (A_R), for the AI entries (59.7 / 38.4 / 37.6 / 61.1 for C_R / L_R / A_R / H_R), the control winners (61.1 / 40.9 / 40.1 / 61.9), the Pocket Rule (52.4 / 34.6 / 42.3 / 63.3) and the theory strategies (52.0 / 35.1 / 40.4 / 55.8). The published group contains hard-liners such as AgentK and HardHeaded, and the AI-written group firm floors such as q07's "posted floor" (section 5.7); against a firm opponent, a firm strategy deadlocks (`iter2/analysis/final_report.md` §5).

![**Figure 4.** EXPLORATORY: spread of U across the four opponent groups against S_adv, 22 strategies. Source: `iter2/analysis/final_report.json`.](figures/v2/final_variation.png){width=70%}

*Sources:* `iter2/final2/stage5_population.json` (`variation_vs_exploitability`); `iter2/analysis/final_report.md` §6.

### 5.9 Development-to-held-out transfer and the selection rule in hindsight (EXPLORATORY)

Every strategy lost surplus from F2 to R2 (drops of 0.2 to 9.6 points; A\* −6.8, C\* −4.2), but the order largely held: Spearman U(F2) ~ U(R2) = 0.87, development S2 ~ held-out S2 = 0.71, development S_adv ~ held-out S_adv = 0.81 (25 members). The simplest strategies transferred best (Pocket Rule −0.2, Posted Price −0.4).

In hindsight, A\* was the weakest AI choice available: it ranks 8th of the 8 AI ranking-set members on held-out S2 and on U, and every AI member is below C\* on both. A\* entered the league's top 5 by S2 in fifth place (50.9) and won step 2 on S2_sel (53.7). Island I's champion, Decoy Gate (`g02/a2/main1`), had a higher S2_sel (54.8) but a lower S2 (50.4), so the top-5 gate excluded it; on held-out it earned more than A\* (pre-specified island contrast +3.86, 95% CI 2.47 to 5.25; U 50.6, S_adv 44.7). On the control side the same rule picked well: C\* is first of the five seeds' winners on U and on S_adv, and step 2's fresh attacker removed seed 3's winner, whose S2 led the pool (58.0) but whose S2_sel was 43.6. Selection regret for all final-generation candidates was not computed (Deviation 6). The pre-specified per-role tie rule also mattered (EXPLORATORY): `g02/a1/main1` ranked second at the generation-2 close (S2 52.1) but last of the 12 mains in the selection rescore (S2 48.2), because at n = 20,000 a second attacker fell within the 0.5-point tie band as buyer and, as the rule prescribes, the one leaving the target least (30.7 as buyer) was taken. Without the tie rule its S2 would have been 52.4, second, inside the top-5 gate in place of A\* (fifth, 50.9); its S2_sel was not computed, so whether it would have been chosen is unknown (`iter2/analysis/league_report.md` §1).

![**Figure 5.** EXPLORATORY: U on the development pool F2 against U on the held-out pool R2, 25 strategies; the dotted line is no change. Source: `iter2/analysis/final_report.json`.](figures/v2/final_transfer.png){width=70%}

*Sources:* `iter2/analysis/final_report.md` §8; `iter2/selection/selection.md`; `iter2/final2/stage6_sensitivity.json` (`islands`).

### 5.10 Ablations (pre-specified, descriptive)

| Version | What changes | U | A\* − version (95% CI) | S_adv | X |
|---|---|---|---|---|---|
| Open Floor (A\*) | – | 46.7 | – | 44.9 | 1.8 |
| without the Shade (H1) | offers reveal the true limit: seller asks cost + 30; buyer's last bid = value (final floor kept) | 42.5 | 4.16 (1.89 to 6.44) | 22.0 | 20.6 |
| with a Soft Ending (H2) | baseline end-game: last ask = cost, accept any profitable final bid; last bid = value | 44.4 | 2.30 (−1.25 to 5.84) | 1.5 | 42.9 |
| Lenient Final Answer (theory check) | only the seller's final answer: accept any profitable bid | 52.7 | −6.00 (−6.61 to −5.39) | 39.0 | 13.7 |
| Cheat-Sheet Version (distilled) | seller floor rounded to 40% of the room | 45.8 | 0.95 (0.86 to 1.05) | 45.1 | 0.6 |

: A\*'s ablations, written by an auditor before the reveal. H3 (adaptive parts frozen) does not apply: A\* has no adaptive part. H4 (rules detecting named published agents) does not apply: the code audit found none.

Removing the shade (H1) or the firm ending (H2) costs a little surplus and a lot of robustness (H2: an attacker that waits takes almost everything). The lenient final answer gains surplus and loses robustness (section 5.6).

*Sources:* `iter2/final2/stage6_sensitivity.json` (`derivatives`); `iter2/final2/stage3_exploitability.json`; `iter2/freeze/derived/README.md`; `iter2/analysis/final_report.md` §10.

## 6. Discovery: did the agents learn?

**Short answer: not measurably.** Over three generations the agents' scores against fresh attackers were flat, and their island leaders did not improve on the held-out pool.

**Learning on held-out (stage 4, pre-specified, descriptive; n = 5,000 per role).** The island leaders' U(R2) by generation was 49.2, 53.5, 49.7 (island I) and 46.4, 51.3, 47.0 (island II). The contrast "last leader − generation-0 leader" is +0.51 (95% CI −2.58 to 3.60) for island I and +0.57 (−0.36 to 1.50) for island II. Both islands' generation-1 leaders did best on R2, and neither island's final leader was its best.

**Learning curves on the development side (descriptive).** The close's S2 rose and fell (best 55.2, 55.3, 52.5), but most of that was the agents learning to steer which *visible* attacker earned most against them. On **robust S2**, which uses the lower of the close's S_adv and the fresh-attacker value, the league barely moved: median 48.7 → 48.2 → 49.1, best 50.4 → 51.2 → 51.0, less than the seed-to-seed spread of one fresh search (median spread 3.4 to 4.3 points). The gap between the close's S_adv and the fresh value went 3.7 → 9.2 → 3.5 points (mean), so generation 1's peak was largely gaming of the visible attackers. Island I improved a little (robust median +1.5); island II did not (−0.9). Four of six agents raised their best robust S2 from generation 0 to 2 (a1 to a3 by about 2 points).

![**Figure 6.** League learning curves: best and median S2 at each close (solid) against robust S2 (dashed), by island, and the median components. Descriptive; three points per curve. Source: `iter2/analysis/league_report.md`.](figures/v2/league_learning_curves.png){width=95%}

![**Figure 7.** Island leaders by generation (stage 4): held-out U(R2) overall and by opponent group, with development U(F2) dashed. Descriptive. Source: `iter2/final2/stage4_learning.json`.](figures/v2/final_learning.png){width=70%}

**Repeat-loss check (the owner's "not losing to the same tailored attackers").** The mains did keep losing most to the same, already visible attackers: in generation 2, 15 of 24 role slots of the best attacker went to league attackers already known at the previous close, and one attacker (`g00/a4/attack1`) was the best attacker in all three generations. But they lost less to them: the median share kept against known league attackers rose from 46.8 (generation 1) to 48.6 (generation 2), and generation-2 newcomers took less (49.6 kept).

![**Figure 8.** Repeat-loss check: median S_adv of the 12 main entries against the fixed suite, the league attackers already known, the new ones, and the close. Source: `iter2/analysis/league_report.md` §2.](figures/v2/league_repeat_loss.png){width=72%}

**Diversity and convergence.** The mean between-island fingerprint distance of the mains (how far apart two entries' offers and outcomes are, in price points, against a fixed set of probe opponents) stayed below the novelty threshold D_min = 15.4 at every close (10.4, 9.0, 9.1), which the protocol's rule reports as **convergence** (no intervention follows; D_min is a high bar). The islands stayed distinguishable (between-island distance above both within-island distances), but island I collapsed to one code family (within-island distance 10.1 → 4.3): by generation 2, a2 and a3 ran a1's Gate2 code. Only 1 of 15 exploration entries passed the novelty rule. In kind, all twelve final mains are the same design: hold a high public offer and accept down to a fixed floor at 30% to 40% of the room. The audit found no cross-island copying.

![**Figure 9.** Behavioural diversity: mean fingerprint distance within and between islands, for main entries and all entries; dotted line D_min. Source: `iter2/analysis/league_report.md` §3.](figures/v2/league_diversity.png){width=72%}

**Hall of fame and search effort.** New leaders beat past leaders by more than 2 SE in 6 of 12 pairings; the pattern follows the opponent's island, not its age (`league_hall_of_fame.png`). The league spent 66.6, 66.3 and 48.8 million games in generations 0 to 2; each control lineage 28.8, 29.8 and 26.3 million (`league_search_effort.png`). On its own objective, each control seed's best S2 rose by 0.0 to 5.5 points from generation 0 to 2 (seed 5, C\*'s seed: 55.7, 56.6, 56.9; `league_report.md` §5); this is not on the close's yardstick, its attacker set grew with the league's attackers, and it had no fresh-attacker check, so it is not directly comparable with the league's curves.

**What the agents figured out (from their notes).** In generation 0, all six separately found that a side keeps about 200 f (1 − f) share points against a best-responding attacker if its floor sits at fraction f of its room, and that the pool pays more if the public offer stays high and the floor is only an acceptance rule. In generation 1 they built decoys that made a generous suite attacker the top earner, hidden floors, and snipers aimed at rivals' floors; one agent named the problem: "the gain is from the finite attacker set, not from real robustness". After the fresh-attacker feedback (Deviation 1), every agent drew the same lesson ("a searched attacker finds the hidden floor, so only the floor itself counts"; "make the floor easy to find and impossible to pass"), and four agents made their floors readable from their offers. Several ended by scoring candidates with their own formula and found the frontier flat ("firmness and pool surplus trade one for one"). This is a correct reading of robustness against a best responder; what it missed, on held-out, was the surplus lost to opponents that walk away from a high fixed ask.

*Sources:* `iter2/final2/stage4_learning.json`; `iter2/analysis/final_report.md` §9; `iter2/analysis/league_report.md` §1–6; `research/audits/iter2_code_audit.md`.

## 7. The strategies

| Plain name | Code name | Tier | One line |
|---|---|---|---|
| Open Floor (A\*) | `g02/a5/main1` | 2 | Fixed ask at its floor + 30, so the floor can be read; floor 37% of the room; buyer bids ¼ of value, then 60%. |
| Open Floor, Cheat-Sheet Version (T\*) | `derived/a_star_distilled` | 2 | Open Floor with the seller floor rounded to 40%. |
| Decoy Gate (island I champion) | `g02/a2/main1` | 2 | Asks 100, then floor + 30; round-by-round acceptance thresholds; floor 35%. |
| Search Champion (C\*) | `c2_control_seed_5_s2_g02_1` | 3 | 26-number searched rule: holds out, concedes late, partly mirrors, rarely walks. |
| Pocket Rule | `pocket_pocket_seed_3` | 1 | Open near the extreme, give up 18% of the remaining gap each round, keep 1 point. |
| Last Word (D) | `D_E2` | 1 | Theory: seller posts the optimal price; buyer bids 0, then half its value at the end. |
| Posted Price (PP) | `PP_E2` | 1 | Name the theory-optimal price every round and never move. |
| Shaded Slow Conceder (CSB) | `CSB_E2` | 2 | Hold, then concede late to a theory target; never accept less at the end. |
| Stubbornness Detector (AGD) | `AGD_E2` | 3 | Slow concession; give in when the other side has been stubborn long enough. |
| AgentGG (published agent) | `l2-agentgg-1` | 3 | Re-implemented ANAC 2019 winner: estimates a fair point, concedes on a timetable. |
| Tit-for-Tat | `tft_dev2` | 3 | Concede exactly as fast as the other side does. |
| Last-Minute Ultimatum | `holdout(20)` | 2 | Extreme price for four rounds, then the other side's last price moved 20 points your way. |
| Decoy Gate (a1) | `g02/a1/main2` | 2 | Agent a1's Gate2 with its own numbers. |
| Decoy Gate (a2, no last-ask signal) | `g02/a2/main2` | 2 | Island I champion's rules, asking 100 in all five rounds. |
| Tuned Gate (a3) | `g02/a3/main2` | 3 | Re-tuned Gate2: high asks, sliding thresholds, final floor 34%. |
| Signal Floor | `g02/a4/main2` | 2 | Hold high three rounds, then two stepped asks from which the floor (40%) can be read; buyer caps at 60%. |
| Open Floor, High Start | `g02/a5/main2` | 2 | Open Floor with first three asks at least 85% of the room. |
| Ratchet | `g02/a6/main1` | 2 | Asks fall from 90% to 80% of the room; hidden final floor 35%. |
| Search Winner, Seed 1 / 2 / 4 | `c2_control_seed_{1_s2,2_s1,4_s1}_g02_1` | 3 | Searched rules that hold one high price; take-it-or-leave-it last bid as buyer. |
| Search Winner, Seed 3 | `c2_control_seed_3_s4_g02_1` | 3 | Searched very slow conceder with a firm final margin. |
| Open Floor without the Shade (H1) | `derived/a_star_H1` | 2 | Ablation: offers reveal the true limit. |
| Open Floor with a Soft Ending (H2) | `derived/a_star_H2` | 2 | Ablation: baseline last round. |
| Open Floor, Lenient Final Answer | `derived/a_star_Htheory` | 2 | Theory check: seller accepts any profitable final bid. |
| Never Trade | `never_trade` | 1 | Reference: walks away at once. |

: The 26 ranking-set strategies. Full descriptions, both roles and cheat sheets for tiers 1 and 2: `report/strategies_v2.md`, and the HaggleLab guide page (`app/guide.html`). Tiers were assigned before the reveal by two auditors.

*Sources:* `report/strategies_v2.md`; `app/data/strategy_names_v2.json`; `iter2/freeze/tiers.json`.

## 8. Deviations from the fixed protocol

The protocol was fixed at commit 59bcfc2 before generation 0. Ten deviations followed, all recorded in protocol section 11. The times below are those of the commit that first recorded each deviation; the protocol's headings give times 1 to 38 minutes later, which corrections appended in protocol section 11 note.

**Deviation 1 (2026-12-16 04:06 UTC, at the close of generation 1): fresh-attacker feedback for every main entry.** The protocol published the fresh attacker-search value only for the two island leaders. Because agents reported steering which visible attacker earned most, and one search varied by up to 10 points between seeds, the coordinator ran it three times for every main entry and published the lowest value and a "robust S2" to all agents. The close's scores, the leaderboard, the control's objective, the selection rule and every estimand were unchanged. *Expected effect:* league entries become more robust to searched attackers; the control got no such feedback, which favours the AI arm on S_adv. C\* was nonetheless less exploitable than A\* under the pre-specified comparison, so this tilt strengthens the negative reading.

**Deviation 2 (2026-12-16 11:49 UTC): control generations 1 and 2 redone with the league attackers.** The file from which the control reads the league attackers was never written, so generations 1 and 2 of all five seeds trained against the fixed suite only. An independent builder found this; the file was written, the faulty runs were moved (not deleted) to `iter2/control/superseded_no_league_attackers/`, and both generations were recomputed with the same seeds and budgets, before any held-out result. *Expected effect:* none on the estimands; the comparator is as specified.

**Deviation 3 (2026-12-16 11:49 UTC; dry-run fixes 14:15 to 14:22 UTC, commit 5309423; all before the freeze): wiring fixes in `final2.py` and the pocket search.** One line of `final2.py` misread pool rows; the pocket search's launcher looked up its spec builder in the wrong module; and a dry run with the real pool and oracle found three more wiring errors (stratum names, a search-run count, and S_adv versions that wrongly included the white-box attacker). All were fixed before Manifest 1; the oracle code was unchanged. *Expected effect:* none on any estimand; the white-box attacker is reported separately as the protocol requires.

**Deviation 4 (2026-12-16 11:49 UTC): discovery stopped after three generations.** The protocol allowed up to eight generations until 2026-12-17 09:15 UTC. Generation 3 was opened, but the usage limit stopped all six agents before any submitted, and the owner's remaining weekly allowance could not cover more generations and the post-discovery work. This applies the protocol's "fewer generations" fallback for usage instead of time; under protocol §5.1's labels, three completed generations (fewer than four) is "truncated". The control also stopped at generation 2 with matched budgets. *Expected effect:* less search for the AI arm, which works against it; learning curves have three points. Because the best robust S2 was flat (50.4, 51.2, 51.0), the lost gain is probably small, but that is a judgement, not a measurement.

**Deviation 5 (2026-12-16 12:09 UTC): the kin-recognition screen ran once, before the freeze.** The protocol asked for the full kin-recognition and handshake screen at every close; the closes ran only an identical-copy check. The full screen was run once on the 12 final candidates. It flagged two entries of one agent against that agent's own attacker; the auditor judged them "not a handshake", and both stayed eligible. *Expected effect:* none; no entry was removed late.

**Deviation 6 (2026-12-16 15:04 UTC, after the final evaluation): four section-6.6 items missing from the guarded run.** Stage 6 did not compute Δ_unseen, the contrast between the arms' top-U(F2) entries, selection regret per arm, or A\* re-selected without its own island's attackers. The guarded run was not repeated. Δ_unseen (−9.17) and the top-U(F2) contrast (−2.26) were computed afterwards with the protocol's interval code and are labelled EXPLORATORY; selection regret is reported in hindsight for ranking-set members only; the own-island re-selection was not computed. *Expected effect:* none on the primary result or Family 1.

**Deviation 7 (2026-12-16 15:12 UTC, after the final evaluation): the power projection was not recorded at the freeze.** The projection that labels the verdict (P(no meaningful advantage | Δ = 0) = 0.885) was computed inside stage 1 of the guarded run, from the development pool's stand-in cluster differences and the sealed seed, and not written to a file at the freeze as the protocol asks. Its inputs use no held-out outcome, so the value is the one the freeze would have recorded, but no freeze-time file proves it. *Expected effect:* none on the estimate, the interval or the verdict; the projection is a label.

**Deviation 8 (recorded 2026-12-16 16:14 UTC, after the final evaluation; found by the sense check): the league's generations were much shorter than announced.** The rules told the agents "about 2.25 h" per generation. The coordinator closed each generation as soon as all six agents had submitted, after about 17, 12 and 7 minutes of open time; each agent worked one session per generation and used 67% of its game allowance overall. The control's game budget was still computed from the league's actual spend, as specified. *Expected effect:* against the AI arm: the agents explored 1,054 candidates in all against the search's 24,200 evaluations (section 9), and the result is a statement about one short league run.

**Deviation 9 (recorded after the final evaluation; found by the final run-through): the control-lag fallback was not applied.** The protocol says a control generation lagging more than one league generation behind drops seeds 5, 4, … at once. The league's three generations closed at 03:52, 04:06 and 04:17 UTC, while control generation 0 finished between 04:05 (seed 1) and 09:06 UTC (seed 5), so the control lagged by two generations; no seed was dropped and nothing was logged at the time. All five seeds completed all three generations before the freeze. C\* comes from seed 5, the first seed the rule would have dropped. *Expected effect:* in favour of the non-AI arm. In hindsight, with seeds 2 to 5 dropped the C\* rule picks the published agent AgentGG, against which A\* is 6.19 points lower (Family 1); against seed 1's winner A\* is 5.20 lower (stage 6). The verdict does not depend on this deviation.

**Deviation 10 (recorded after the final evaluation; found by the final run-through): the fresh development attacker ran with half the stated evaluations.** The protocol text gives O_dev 1,000 evaluations per role; the league code hashed before discovery gives 500 (2 M games), and every O_dev search of the closes and of the selection used that budget, the same for both arms. *Expected effect:* a weaker selection-time attacker for all candidates alike; it probably contributed to the selection step overstating A\*'s robustness (53.8 at selection against the oracle's 44.9; section 9).

*Sources:* `research/protocol_v2.md` §5.1, §8.4, §11, §13; `research/decisions.md` D-018 to D-021; `iter2/final2/stage1_primary.json` (`decision.projection_source`).

## 9. Did the AI agents get a fair shot? Counterintuitive results and their explanations

This section is **EXPLORATORY and after the fact**: a sense check written at the owner's request once the results were known (`iter2/analysis/sense_check.md`, `scripts/iter2/sense_check.py`). It changes no pre-specified result.

**The question, stated plainly.** How can AI agents lose to an automated search, when they could in principle learn what the search does, use the same optimizer and the same knowledge, and then do better?

**What was fair.** Both arms played the same game against the same development pool F2, with the same objective (S2) and the same two-step selection rule; each control seed was matched to the league's games of every generation (protocol §5.2); the control's optimizer (`cmaes.py`) and its 26-parameter family (`parametric.py`) were in every agent's workspace; the agents had more information than the control in one respect (fresh-attacker feedback, Deviation 1) and the control in another (it trained against the agents' attackers, Deviation 2).

**What handicapped the AI arm or narrows the claim.**

- **The agents could not learn the search control.** Nothing in their clones or in what the league published to them named a control strategy, score or file, and the brief never said the comparator was a search; the information flowed the other way (the control's attacker set grew from 52 to 64 to 76 with the league's attackers).
- **They did not run the optimizer.** No agent script imports `cmaes` or `parametric`. The agents hand-designed small rule families and tuned 2 to 10 numbers with their own short scans: 10 to 164 distinct candidates per agent per generation, 1,054 in all, against 349 to 438 CMA-ES evaluations per control lineage per generation and 24,200 for the control arm.
- **Budget.** One control seed spent about as many games as the whole league (six agents plus the close) in each generation (105–119 M against 95–119 M; seed means 113, 119 and 105 M in generations 0, 1 and 2, against 115, 119 and 95 M), and five seeds ran, the best of whose winners was C\*. In total the control spent 1,686 M games, 9.3 times the league agents' 182 M (5.1 times including the 147 M close games); each agent had at most 15 M per generation and the six used 67% of their allowance.
- **Time.** The rules announced generations of "about 2.25 h", but each generation was closed as soon as all six agents had submitted: generations 0, 1 and 2 were open for about 17, 12 and 7 minutes (ledger timestamps and the commit log), and the usage limit then ended discovery (Deviation 4). This early-close practice was found by this sense check and is now recorded as Deviation 8 (section 8).
- **The control's lead rests on one seed.** Every AI entry keeps more against its best searched attacker than four of the five control winners, and five of the eight AI entries, led by Signal Floor and Ratchet (held-out S2 49.0 and 48.9), beat four of five control winners on held-out S2. Only C\* (seed 5) is better than every AI entry on both U and S_adv. The pre-specified method-level contrast (A\* against each seed's winner, mean −4.31, 95% CI −7.19 to −1.43) still puts A\* below every seed's winner.
- **A\* was the weakest AI choice partly by measurement.** In step 2 of selection, the fresh attacker search (500 evaluations per role) left A\* 53.8, but the oracle's larger search left it 44.9; the same 9-point overstatement hit two other designs with a readable last ask, and for every other entry and every control winner the two measures agree within 3.6 points. In hindsight (not a valid selection rule), re-ranking the league's top 5 with the oracle's values would have chosen an entry 3.9 points of U below C\*, not 6.8.

**Why "an AI with access to search cannot lose to it" does not apply here.** That argument holds when the AI arm may run the search and see its output, because it can always submit the search's winner. Here the AI arm saw no output of the search, did not know a search was the comparator, did not run it, and had about an eighth of one seed's games per agent per generation against the best of five seeds. **The result is therefore about AI design *instead of* search, in this league design, at this budget, over three short generations, in one run. It does not show that AI agents cannot beat search.** "AI design on top of search, with the search's results visible" is the natural next experiment.

**Other counterintuitive results and their explanations.**

*How C\* gets both surplus and robustness.* C\* holds a high price almost to the end and then, as seller, accepts any last bid about 10.5 points above its cost (A\*'s floor is on average 25.2 points above cost, and it accepts most bids only from about 30 up); that closes the deals A\* loses (Δ as seller −13.3). Its offers reveal its cost (first ask correlates 0.98 with cost) but along a nonlinear path that the searched attacker family does not invert, so the searched attackers leave it 51.2. An attacker that reads its code does invert it and leaves 35.3 (seller 28.5). The agents, who could read each other's code and wrote attackers that invert asks, designed against code readers: on the white-box measure every AI entry (45.8–48.1) beats every control winner (35.3–42.2). The protocol's S_adv excludes the white-box attacker, as pre-specified, and the primary Δ (surplus) does not depend on it.

*Why the agents did not adopt C\*'s lenient ending.* They had tried hidden limits and lenient last answers in generations 0 and 1; the fresh attacker searches cut those entries to about 40 (a5's notes: "My hidden limits were the weakness, not the strength"). After the fresh-attacker feedback they moved to firm, readable floors. On F2 the surplus cost looked small (median U of the mains 54.7 → 54.3), but the island leaders lost 3.9 and 4.4 points on R2 from generation 1 to 2, mostly against AI-written opponents.

*Generation-1 leaders did better on held-out than generation-2 leaders* (53.5 and 51.3 against 49.7 and 47.0): the generation-1 leaders were the lenient designs the fresh search exploited (fresh S_adv 36.5 and 43.4); they made more deals with unseen opponents.

*Overfitting to the visible attackers was a control problem.* Control seed 3's winner kept 64.8 against the final attacker set on F2 but 39.2 against the oracle; it had learned which visible attacker earns most. The selection step's fresh attacker caught it (S2_sel 43.6), so it was not chosen. The AI entries' S_adv moved by 0 to 5.6 points between the two.

*AgentK and HardHeaded leave almost everyone with almost nothing.* This is mutual deadlock, not a bug: against a partner that never moves, AgentK's last ask is still 90% of its room above its cost, because its concession is capped by the spread of the opponent's offers, which stays near zero over five rounds; AgentK itself earns at most 10.5% against the strategies checked (HardHeaded at most 23.0), and neither walks away before the deadline.

*The final evaluation ran in 25 minutes although a 10–14 h run had been projected.* Every stage ran at its specified size (n = 20,000 per role; 3 × 1,500 oracle evaluations at n = 2,000 for all 26 targets, re-evaluation at n = 50,000, white-box on, no target capped). The projection had no recorded basis; it most likely came from iteration 1, whose oracle stage alone took 6.5 h with regret runs that `oracle_lite` drops.

*The meta-game's Nash equilibrium is an ablation, and Posted Price has negative X.* The meta-game is played among ranking-set members, most of them firm bargainers, against whom a lenient final answer closes the most deals; its weakness shows only against attackers, which are not in the meta-game. Posted Price's best attacker simply accepts its price, while held-out opponents often refuse it (deal rates 0.30 and 0.43), so its U is below its S_adv.

*Spot check.* An independent simulation (n = 2,000 per role per opponent, public seed 20261218) gives U(A\*) 46.96 and U(C\*) 53.71 against the stage-1 values 46.71 and 53.51; Δ −6.76 against −6.81.

*Sources:* `iter2/analysis/sense_check.md` and `sense_check.json`; `iter2/league/schedule.json`; `iter2/control/matched/*/gen_*/summary.json`; `workspace2/a*/ledger.jsonl`; `iter2/selection/selection.json`; `iter2/final2/stage1_primary.json`, `stage3_exploitability.json`, `results.json`; `.coordinator/final2.log`.

## 10. Limitations

- **One league run, one control run.** Δ compares two realized strategies, conditional on one league run, one control run (five seeds) and the selection rule. The league's run-to-run variance cannot be estimated; the method-level interval covers the control seeds only.
- **Three generations and the deadline effect.** Discovery stopped after three generations (Deviation 4). The game has a hard deadline and no cost of waiting, so most deals happen in round 5 and commitment matters; results describe this game, not haggling with delay costs.
- **Synthetic opponents, not people.** The human-calibrated group, where the gap is largest, consists of models fitted to online role-play chats without a five-round deadline; their behaviour in E2 is an extrapolation. Nothing here is a statement about how people haggle.
- **The oracle is a search.** S_adv comes from a fixed-budget attacker search; a stronger attacker could leave less, so S_adv is an upper bound on robustness. The white-box result shows that the ordering of strategies can change with the attacker.
- **Related ranking-set members.** Several members are versions of one strategy (three Open Floors, three Gate2 entries, the ablations), so correlations and population summaries are not independent evidence.
- **Same-model blind spots.** The held-out AI authors ran on the league agents' model tier; they may share blind spots with the league. The C and H intervals are conditional on fixed families and cells.
- **AI design instead of search, at this budget.** The agents never saw the control's strategies or scores, did not run the optimizer in their workspace, had at most 15 M games per generation against the best of five searches each about as large as the whole league, and their generations closed after 7 to 17 minutes (section 9). The result does not show that AI agents cannot beat search.
- **Exploratory items.** Sections 5.4 (across the ranking set), 5.5 (mean difference), 5.6 (mechanism, Δ_unseen, top-U(F2) contrast), 5.8 (variants and the reasons the groups differ), 5.9 and 9 are post hoc and unadjusted; they explain, they do not test.

*Sources:* `research/protocol_v2.md` §2, §4, §11; `iter2/analysis/final_report.md` (Caveats).

## 11. Comparison with iteration 1

| | Iteration 1 | Iteration 2 |
|---|---|---|
| Game | 20 offers, independent values (deals not always possible), 5% breakdown after each rejection | 10 offers, buyer value always higher, no breakdown |
| Unit | price points per game | share of the pie (%) |
| AI arm | 4 workers, separate clones, 5 generations | 6 agents in 2 islands, open code within an island, 3 generations |
| Selection score | surplus on the development pool | ½ surplus + ½ S_adv |
| Primary Δ (95% CI) | +0.647 price points (0.192 to 1.101), "Superior"; the interval straddles the 0.5-point margin | −6.81 share points (−8.35 to −5.26), "no meaningful advantage (worse)" |
| Against the other control seeds | +0.25 to +0.28; five-seed interval −0.001 to 0.682 | A\* below every seed's winner; five-seed interval −7.19 to −1.43 |
| Code-reading AI attacker / white-box | left A\* 1.33, C\* 3.23 (price points) | left C\* 35.3, A\* 47.1 (share points) |

: Iteration 1 numbers are quoted from `report/report.md` (sections 7.1, 7.3, 7.6); they are in a different game and unit and are not directly comparable.

Iteration 1's AI pick was labelled Superior to its comparator, but that comparator was the weakest of five control seeds on held-out data, and against the other four seeds the lead was a quarter-point with a five-seed interval that reached zero. Iteration 2 simplified the game, rewarded robustness in selection, chose C\* over all five seeds, and gave the AI agents more interaction. **Neither iteration found an advantage for the AI-designed strategy over the matched-budget search control** once the comparison covered the search's seeds; in iteration 2 the AI pick is clearly worse. One pattern recurs with the roles reversed: a code-reading attacker hurt iteration 1's AI pick most and iteration 2's search pick most, so neither iteration's exploitability ranking is attacker-independent.

*Sources:* `report/report.md` §5, §7.1, §7.3, §7.6; this paper, sections 5.1 and 5.3.

## 12. Future directions

- **Breakdown risk and risk resilience.** Add a chance that talks collapse after each rejection, which removes the free-waiting deadline effect and rewards early agreement (the owner's stated next step; iteration 1 showed results can change with breakdown risk).
- **Code-reading attackers.** Make the white-box attacker a first-class exploitability measure, with several attacker designs per target and an interval, since it reverses the ordering found by the black-box search.
- **Detecting when no deal is possible.** With independent values, measure how efficiently a strategy discovers that a deal will not work out.
- **Human participants.** Test the recommended cheat sheets with people, with consent and real stakes in the game's own units, instead of synthetic models.
- **AI design on top of search.** Give the AI agents the search's results and let them run it with their own budget, so the question becomes whether AI design adds to search rather than replaces it (section 9).
- **Simplification (the brief asks whether to simplify further).** The game itself does not need to be simpler: its deadline effect (section 3) already makes it a commit-or-yield contest, and the next step is to add breakdown risk rather than to remove features.
- **More generations and replicate leagues.** Run more generations and several independent leagues, so the AI arm's run-to-run variation can be estimated.

*Sources:* `research/brief_iteration2.md` (future directions); `research/decisions.md` D-011.

## 13. Reproducibility

| Item | Where |
|---|---|
| Fixed protocol | commit `59bcfc2` (`research/protocol_v2.md`, section 13) |
| Freeze (Manifest 1) | commit `da068bc` (`iter2/freeze/manifest.json`; Manifest 2: `iter2/freeze/manifest2.json`) |
| Final results | commit `7e0c316` (`iter2/final2/`, `summary.md`, `results.json`) |
| Published seeds | `iter2/freeze/seeds_revealed.json` (hash committed in `iter2/seeds_public.json` before discovery) |
| Selection, ranking set, tiers | `iter2/selection/`, `iter2/freeze/ranking_set.json`, `iter2/freeze/tiers.json` |
| League, control, pocket | `iter2/league/`, `iter2/control/` |
| Sense check (section 9) | `iter2/analysis/sense_check.md`, `sense_check.json` |

```bash
python scripts/final2.py verify --seeds iter2/freeze/seeds_revealed.json   # both manifests and the stage files
PYTHONPATH=src python scripts/iter2/final_analysis.py                      # iter2/analysis/final_report.* and figures/v2/final_*
PYTHONPATH=src python scripts/iter2/league_report.py                       # iter2/analysis/league_report.* and figures/v2/league_*
PYTHONPATH=src python scripts/iter2/sense_check.py                         # iter2/analysis/sense_check.json (EXPLORATORY; n = 2,000 per role per pairing, public seed 20261218); sense_check.md is hand-written
PYTHONPATH=src python scripts/site/build_hagglelab.py                      # app/data/hagglelab.json and report/strategies_v2.md
bash report/build_v2.sh                                                    # report_v2.pdf and overview_v2.pdf
```

The final evaluation itself must not be re-run (`python scripts/final2.py run` refuses when results exist). Procedure and file formats: `docs/final2_evaluation.md`.

## References {-}

::: {#refs}
:::
