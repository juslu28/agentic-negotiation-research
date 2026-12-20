# Decisions

## D-001 — Hybrid design at $0 (owner's choice)

**Decision.**
- The tournament strategies are code.
- Natural language enters through two routes:
  - a mapping from code-level moves to text;
  - a small, labeled set of demo transcripts written by in-session agents.
- No paid APIs, and no LLM calls inside simulations.

**Reason.** The owner chose the hybrid approach and set the budget to $0.

## D-002 — The single research question (2026-11-29)

**Question.** *When AI research agents co-evolve haggling delegates in a
tournament, does the delegate they select earn its user more surplus against
opponents that no designer has seen than the best delegate available without
AI designers at the same evaluation budget, and how much of that surplus
survives when challengers are built to exploit it?*

Plain version for the owner: *can AI-invented haggling bots beat what automated
search and textbook theory already give us, against opponents they have never
met, and can they be exploited?*

**Primary metric.** The delegate's mean surplus for its user per game, in price
points (no deal = 0), averaged over the two roles, against a held-out opponent
pool. Strata get equal weight, and opponents get equal weight within a
stratum. The strata are human-calibrated profiles, unseen AI-written
strategies from several isolated authors, and held-out literature agents.
Uncertainty is reported at the opponent level (hierarchical bootstrap).

**Primary contrast.** The paired difference, per held-out opponent, between
the AI winner and the strongest non-AI comparator. Both are chosen by the same
pre-specified rule on development data that excludes self-play and same-author
cells. The non-AI comparators are:
- a matched-budget automated co-evolution (search over a pre-specified
  parameter family);
- tuned static and tuned adaptive baselines;
- delegates derived from bargaining theory, written before discovery.

A pre-specified equivalence margin makes "no better than search" a reportable
result. The automated control is repeated over several seeds. The AI process
is one run, so it is reported as a case study of one discovery process.

**Key secondary: exploitability, consumer-centric.** A fixed-budget oracle
builds challengers that maximize their own surplus against the frozen delegate
d. The adapted surplus S_adv(d) is d's surplus against the best challenger.
Exploitability is X(d) = U(d; held-out) - S_adv(d). It is always reported
with the level metrics, because a never-trade delegate has X = 0. There is
also a repeated-encounter variant: a learning challenger meets d for 20 games.

**Explanatory analyses.** "Why the winner wins" is limited to at most three
pre-specified ablation hypotheses, Holm-corrected. The toughness-and-welfare
mechanism (C2/C3: self-play efficiency against the 85.2% second-best bound)
is reported as explanation, not as a separate question. Everything else is
labeled exploratory.

**How the question was chosen.** Three independent agents critiqued the
coordinator's recommendation (brief section 2):
- **Scorer.** The recommendation ranked first under every weighting tried
  (4.15 on a 5-point scale). The toughness arms race came second (3.85) and
  is nested inside it as the explanation. Bluffing (C1) came fourth (3.50).
  It was not a coin-flip.
- **Design refuter.** Verdict: adopt with changes. The question as worded
  was ill-posed ("stays on top", "beaten" and "robust" were undefined, and
  plausible definitions crown different strategies) and lacked a primary
  contrast. Both are fixed above.
- **Novelty refuter.** Verdict: partially answered (next paragraph).

**Novelty, corrected.** The brief's claim that the method has no precedent is
refuted:
- Code-Space Response Oracles (Hennes et al. 2026) has an LLM write best
  responses as code inside PSRO, tested against held-out bots.
- Digital Red Queen (Kumar et al. 2026) co-evolves LLM-written programs and
  tests their generality against held-out human-written programs.
- CodeClash (2025) has coding agents revise code across tournament rounds.

*Corrected after the literature review (`research/literature.md` section 7):*
- Only Code-Space Response Oracles' games are stated to be zero-sum; Core War
  and CodeClash are win–loss competitive games.
- General-sum settings alone do not set the project apart: LLM-written or
  LLM-revised strategies already exist for social dilemmas (Willis et al.
  2025; Sistla & Kleiman-Weiner 2025), and for auctions and Cournot
  competition under co-evolving opponents (OASE, Zhang et al. 2026, preprint).

The defensible claim therefore rests on private-value price bargaining plus
the evaluation design: to our knowledge, this is the first study to co-evolve
AI-written code delegates for bilateral, private-value price bargaining, with
the frozen winner tested once under a pre-specified protocol against held-out
pools and post-freeze best-response challengers, alongside a matched-budget
non-AI search control.

The open scientific question: preprint evidence from a few competitive games
suggests that LLM code search converges toward general, hard-to-exploit
strategies. Does that carry over to bargaining? In bargaining, exploitability
has no natural zero, and toughness trades off against breakdowns.

**Alternatives rejected.**
- **C1 (bluffing) as the single question.** Its answer is largely fixed by
  design: cheap, unverifiable claims are babble in theory, and binding claims
  are obstinacy, whose cost is set by the revocation cost. It needs an
  outside-option variable that E0 lacks, has no human grounding, and repeats
  the owner's previous cheap-talk project.
- **C2/C3 and Gap 3 as separate questions.** They are nested as explanations
  (the welfare cost of robustness; the worst-case versus average-case
  frontier).

## D-003 — Primary environment (2026-11-29)

**Decision.** The primary environment is E0 with:
- one game per match (K = 1);
- breakdown probability q = 0.05 after each rejection;
- T = 20 alternating offers, with the seller opening;
- every delegate playing both roles;
- **cheap-talk claims disabled.**

Natural language in the demo is rendered from behavior: openings, counters,
repeated prices ("insist"), concessions, acceptances, walk-aways and
breakdowns. q = 0 serves as the theory-validation environment and as a
sensitivity analysis.

**Reasons.**
- **q = 0** makes strategies collapse to end-game take-it-or-leave-it
  thresholds. A last-offer take-it-or-leave-it delegate is a symmetric
  Bayes-Nash equilibrium there.
- **K = 1** is the everyday one-shot haggle. It keeps the human calibration
  and the per-game theory instruments valid; linking games can beat the
  Myerson–Satterthwaite bound (Jackson & Sonnenschein 2007). Repeated
  encounters enter through the exploitability measurement instead.
- **Claims off.** In one-shot E0, claims have no consequence and can never be
  verified, so theory predicts babbling and any claim-responsive delegate is
  exploitable. Claims would add design freedom, an uncalibrated human
  response, and a kin-recognition channel (exact claim values as handshakes),
  without a real mechanism.

**Owner flag.** This departs from the coordinator's recommendation to include
claims in the move space, which was made to enrich the demo. The owner may
reverse it, but only before discovery starts. Illustrative in-session
transcripts with claims remain possible as labeled demo material (D-001).

## D-004 — Engineering choices from the stage-3 builders (2026-11-29)

- **Common random numbers.** Values, costs and breakdown draws depend only on
  the seed, so every pairing faces identical draws. Strategy random streams
  come from `SeedSequence([seed, 1])` (seller) and `[seed, 2]` (buyer).
- **Claim values.** An OUTSIDE or LIMIT claim value must be a valid integer
  price, or the action is invalid. FINAL and NONE values are stored as 0,
  which closes a covert channel.
- **Relative tit-for-tat.** Faratin's price-ratio formula is undefined at
  price 0, so the baseline implements gap-fraction reciprocity instead.
- **Default baseline set:** 13 strategies (`baseline_specs()`).
- **Human-calibrated opponents.** There are 12 DEV profiles (item category x
  buyer-target band). They are fitted on DEV posts only and validated with
  grouped cross-validation by post. The HELDOUT data and profiles are locked
  until `freeze/manifest.json` exists. The mapping assumptions A1–A10 are in
  `research/data_audit.md`.
- **eBay Best Offer check: not possible.** NBER's server now refuses automated
  downloads (403, "disallowed bots"). It was not circumvented, and it is
  reported as a limitation. The owner could download the data by hand.

## D-005 — Design changes after protocol critique round 1 (2026-11-29)

Four independent reviewers (methods, game theory, statistics, code audit) all
returned "fix before discovery". The changes that touch D-002 and D-003 are
recorded here. The full list is in `research/protocol.md` Appendix D.

- **Comparator set (amends D-002).** "The best delegate available without AI
  designers" now also includes the development half of the literature
  library: published negotiation agents (class (e)). Leaving them out would
  let a skeptic say the AI beat only textbook baselines. Adding them makes the
  comparison harder for the AI side.
- **The control arm optimizes the selection score S directly** and does not
  co-evolve. An automated optimizer gains nothing from co-evolution except a
  mis-targeted objective. The control runs after AI discovery and spends, in
  each generation, the largest budget any worker actually spent in that
  generation, so budgets are matched on realized spending.
- **Selection-score weights.** Human-calibrated agents count for 1/3 of S and
  the classic, theory and literature agents for 2/3, mirroring the held-out
  pool, where the human stratum is one of three.
- **Human-calibrated held-out stratum.** It adds a sealed, structurally
  different human model class (variant K: an empirical conditional-action
  model with a third value mapping). Variants A and B reuse the development
  code and are labeled "in-distribution held-out".
- **Sealing and isolation.** The held-out AI authors' philosophies, the
  held-out literature families and variant K are kept outside git with
  committed hashes. Workers work in single-branch clones outside the
  repository and see peers only as compiled bytecode. Every transcript is
  audited after the freeze.
- **Held-out AI stratum.** It now has 10 authors × 4 strategies (two authors
  per philosophy) instead of 5 × 8, for enough clusters.
- **Security fix.** The code audit found that a strategy could rebuild the
  opponent's private values from its own random generator's seed. The engine
  now unlinks strategy generators from the match seed, and production seeds
  are large and secret.

## D-006 — Amendments after protocol critique round 2 (2026-11-29)

These amend D-002 and D-005 where the protocol (v0.4) now differs.
- **X_20 becomes X_200.** The repeated-encounter challenger is a contextual
  Thompson take-it-or-leave-it learner over 200 games, with a power check
  before discovery. A 20-game bandit cannot learn when noise is this large.
- **Primary interval.** It is a stratified cluster-level t interval with
  Satterthwaite degrees of freedom. The hierarchical bootstrap is now a
  sensitivity analysis, because coverage simulations favored the t interval.
- **S excludes self-play** (leave-self-out), as D-002 first stated.
- **Clusters.** The held-out AI stratum has 10 authors with 10 distinct sealed
  philosophies. Within each human cell, ½ (variants A and B) + ½ variant K.
- **Delta_clean** (on K ∪ L_R) is reported in the headline with any stratum
  flag.
- **Isolation.**
  - Access to held-out or sealed material removes a worker's strategies from
    candidacy.
  - Workers get sanitized clones with no remote, and transcripts are audited
    at every generation close.
- **The oracle** is fully specified and hashed before discovery results
  exist.

## D-007 — Discovery ran under usage limits and stopped at the deadline (2026-11-30)

- **Stop.** Discovery stopped after generation 4, at the pre-specified
  deadline of 2026-11-30 16:00 UTC (protocol 6.6).
  - Generation 5 had opened at 13:50 UTC. A usage-limit pause ran from 13:52
    to 17:00 UTC, so it never completed, and it does not count.
  - G = 5 completed generations (0–4). The label is "deadline-stopped
    (leader unbeaten for 1 generation)", not "truncated".
  - The final leader was w4:w4_probe_e (S = 7.702 at n = 20,000, rescore
    seed of generation 4).
- **Usage limits.** The 5-hour windows lasted 49–107 minutes of agent time
  with 4–7 agents.
  - Each pause extended the open generation's clock (protocol 6.2). The
    pauses are recorded in `research/discovery_messages.md`.
  - From generation 2 on, only the four workers ran while a generation was
    open. Challengers and builders ran while generations were closing. See
    Deviation 6 for the AI challengers that were never completed.
- **Coordinator defects fixed during discovery**, logged as Deviations 3–5:
  - shared-scratch isolation;
  - the protocol-6.5 leader rescore;
  - O_dev role-split registration;
  - the never-trade crash in the oracle.
- **The control arm** runs for the same G = 5 generations. Each generation's
  budget per lineage is the largest single worker's spend in that generation:
  42.95M, 13.05M, 25.76M, 15.22M and 6.35M games. The total, 103.3M, exceeds
  one worker's 100M budget because the maximum is taken per generation. The
  control code flags this, and the paper reports it.

## D-008 — Compressed schedule after discovery (owner's request, 2026-11-30 22:30 UTC)

The owner asked to finish within about 18 hours, accepting slightly less thoroughness. Changes:
- **Model tier.** Every remaining agent runs on Claude Sonnet: builders, reviewers, the ablation auditor, the 18 held-out agents (10 A_R authors and 8 L_R implementers), the T9 challengers and the deliverable writers. The discovery workers ran on Claude Opus.
  - Protocol 4.2 says the A_R authors are "from the same model family as the discovery workers". Sonnet is the same model family at a different tier.
  - The A_R stratum may therefore be somewhat weaker opponents than same-tier authors would write. This is reported as a limitation.
- **Reviews.** One independent reviewer for the final-evaluation code, in place of two. It focuses on the statistics and the guard.
- **T9 AI challengers.** Two white-box agents, one each against A* and C*, in place of four. Protocol 9.1 (iii) calls them an add-on reported separately. A Deviation entry is added when they run.
- **Monitoring.** The coordinator's hourly self-check now runs every 3 hours. The wake-ups at each usage reset remain.
- **Unchanged:** the confirmatory analyses (primary, Family 1 and Family 2), the oracle O_B, X_200, the sensitivity analyses and the held-out pool's size and structure.

## D-009: How the paper reads two fixed interpretation rules of the oracle (2026-12-02)

No analysis changed. These are readings of protocol text, recorded so that the paper's wording can be checked
against them.
- **Designer attention (protocol 9.5).** The protocol says "A lower S_adv(A*) than S_adv(C*) may reflect
  designer attention to a metric that S does not score." Only the AI workers were told that exploitability is
  reported (`research/worker_brief.md`: "How much surplus the winner keeps ... is reported as the key secondary
  result"). Attention to that metric would raise S_adv(A*), not lower it. The paper therefore applies the
  caveat to a difference in A*'s favour, which is what was observed (3.001 against 2.743). It quotes the
  protocol's word "lower" and states this reading.
- **"Hard to exploit" relative to d's clone (protocol 9.5).** The paper uses `selfplay_per_role`, which
  `final.stage_oracle` writes as `hard_to_exploit_references.U_d_clone`. That is d's surplus per role against
  a copy of itself.
- **Companion metrics (protocol 1 and 9.4).** X is always shown with U(c*; d), self-play surplus and
  efficiency, and the deal rate on R per role (paper Table C5).
- **X_200 label against its mechanism.** The label fixed in advance, "payoff against a uniform mix of 5 tactics"
  (protocol 9.3), does not describe the implemented learner. The learner chooses by Thompson sampling among eight
  take-it-or-leave-it offers (`docs/oracle_spec.md` §6, delta in {0, 2, 4, 6, 8, 10, 15, 20}). The "5" comes
  from an earlier five-arm design listed in the protocol's critique table. The deliverables quote the label
  verbatim as a name and describe the mechanism correctly.
- **Pairwise level contrasts with the other control winners (exploratory).** The stage files give only point
  estimates for A* minus each other control winner (`method_level.deltas`). The paper adds 95% intervals,
  computed with the primary's stratified cluster t method (`analysis.stratified_contrast`, which reproduces the
  primary interval exactly), and labels them exploratory: A* − c2 0.247 (−0.106 to 0.600), A* − c3 0.282
  (−0.036 to 0.601), A* − c4 0.265 (−0.043 to 0.572), A* − c5 0.260 (−0.094 to 0.613), and w2 − A* 0.010
  (−0.248 to 0.269).

## D-010: Iteration 2 begins: the owner's feedback and its scope (2026-12-15)

The owner reviewed iteration 1 and set the brief for a final iteration, recorded in
`research/brief_iteration2.md`: "simple problem, deep efficient research", to be finished by
**2026-12-18 14:00 UTC**. The resulting decisions are in `research/iteration2_design.md` and become binding
when `research/protocol_v2.md` is fixed. Iteration 1 stays reproducible at commit `bdb3f24` on main; its files
are not changed.

## D-011: The iteration-2 game E2 (owner's decisions)

- **Values.** Two distinct values are drawn and the buyer gets the higher, so a deal is always possible.
- **Rounds.** Five rounds: T = 10 offer turns, then the seller's final response.
- **No breakdown risk.** q = 0. Breakdown risk, risk resilience and the efficiency of detecting impossible
  deals are future directions.
- **Expected deadline effect.** With free waiting and a hard deadline, many deals are expected in the last
  round, with an advantage to the last mover (the buyer). Every strategy plays both roles equally.
- **Engine.** EnvConfig gained `value_mode` ("independent" keeps iteration 1's draws exactly; "ordered" is
  E2).

## D-012: Scores on the share-of-pie scale

The headline unit is the share of the pie, 100 × U / E[v − c], with E[v − c] = 101/3 in E2. 50% is an even
split of every deal. It is a linear rescaling of price points, so every contrast and interval carries over.
It is analogous to normalized utility in automated-negotiation competitions and to efficiency in bargaining
theory. Iteration 1's 8.33 was the even split of the first-best gains of the independent-uniform model (1/6
of the range per game), not a field-wide standard.

## D-013: The open league, with diversity safeguards (owner: open code is fine if the agents do not all converge)

- **Islands.** 6 agents in two islands of 3, with code shared within an island only. The islands are
  partly independent lineages and serve as a replication check.
- **Novelty.** Each agent has an exploration slot that must pass a behavioral-novelty rule.
- **Bounties.** Agents submit attacker entries against the current leaders.
- **Reporting.** Diversity statistics are reported every generation.
- **Selection score.** S2 = ½ U(F2) + ½ S_adv(attacker set), so selection rewards both surplus and
  robustness. These are the owner's two ranking metrics.

## D-014: Simplifications for depth (coordinator's recommendation, stated to the owner on 2026-12-15)

- **Exploitability.** One measure, made by one validated attacker set plus a fixed-budget search. It
  replaces X_200 and the T = 4 checks. The holdout tactic that beat C\* becomes a regular opponent and
  attacker.
- **Comparators.** Classes: matched-budget search, simple pocket rules (new), theory, published agents and
  common tactics. The tuned static and tuned adaptive classes are dropped.
- **Tests.** One headline test and one confirmatory family; everything else is descriptive.
- **Human-calibrated models.** They are kept as one of four strata (the brief asks for them), with the same
  caveat that they are synthetic models.

## D-015: The randomized firewall for iteration 2 (owner: randomize which opponents are held out)

- **Published agents.** About 24 published-agent families (iteration 1's 17 plus 7 new ones) were split
  12/12 by a sealed salt. The public part is in `iter2/pools/L_split_public.json`; the family list is sealed
  so that the held-out names stay hidden.
- **Common tactics.** These are in both pools, with fresh secret parameter draws for the held-out pool.
- **AI-written opponents.** The held-out group is written by 10 new isolated authors with new personas, on
  the same model tier as the league agents (this fixes the iteration-1 tier asymmetry). Iteration 1's
  AI-written strategies join the development pool.
- **Human-calibrated models.** They keep iteration 1's post-level salted split.
- **Seeds.** The production seeds are sealed; their hash is in `iter2/seeds_public.json`.

## D-016: Model switch and the coordinator's review at the restart (2026-12-15 21:20 UTC)

- **Model switch.** The owner switched the session to Claude Fable 5.2, ended the pause early and asked for
  token-efficient work, because the Fable allowance is limited.
- **Review verdict.** The new coordinator reviewed the iteration-2 setup and continued without a restart:
  the E2 engine change is tested, the sealed materials are in place, and the builders had barely started.
- **Amendments.** A1 to A5 are in `research/iteration2_design.md` section 11:
  - walking away stays legal;
  - commitment attackers join the fixed suite, because E2 is at heart a commitment (chicken) game;
  - each control seed's budget is at least the league's total;
  - the league agents and the held-out authors run on Fable.
- **Flagged to the owner.** With no cost of waiting, E2 has a deadline effect: theory puts most of the action
  in the last round, and the strongest strategies are likely to hold firm and decide at the end. This is the
  owner's chosen game and stays; the paper and the site must state the caveat.

## D-017: E2 adaptations of published agents (2026-12-15)

- **Rescaled constants.** Constants calibrated per turn for T = 20 (aspiration adaptation's steps and
  Gahboninho's rho0) are rescaled by 19/(T − 1), only when values are ordered. E0 behaviour is unchanged;
  action-log hashes are tested.
- **Held-out families.** The same rule applies to any held-out family with per-turn constants. It is applied
  when the R2 members are prepared.
- **Reconstructed agents.** AgentGG, Nice Tit-for-Tat, OMAC and TheFawkes are reconstructions from the
  published descriptions. TheFawkes is known only at chapter level, so its constants are ours.
- **A dependence between pools.** OMAC's acceptance rule follows IAMhaggler2011, a family outside F2. This is
  a mild dependence between pools, reported as a limitation.

## D-018: Deviation 1, fresh-attacker feedback for every league entry (2026-12-16)

After two generations the league agents were steering which visible attacker earned the most against them
(their own notes say so). The coordinator now runs the fresh automated attacker for every main entry at each
close and publishes the values; see protocol v2, section 11, Deviation 1. The close's own scores and the
selection rule are unchanged. The asymmetry with the control (no such feedback) is reported.

## D-019: control generations 1 and 2 redone; `final2.py` pool fix (2026-12-16)

Two errors found by the independent builder of the selection tool, both before any held-out result:
the control had trained without league attackers (file never written), and `final2._norm_pool` misread
pools2 rows. Both are fixed and recorded as Deviations 2 and 3 of protocol v2. The faulty control files are
kept under `iter2/control/superseded_no_league_attackers/`.

## D-020: discovery ends after generation 2 (2026-12-16)

The owner reported 24% of the weekly usage allowance left. One league generation costs about a tenth of the
allowance, so five more generations plus the remaining work do not fit. Discovery stops at three completed
generations (Deviation 4). The owner was asked at 08:50 UTC whether to use a usage reset for more
generations; with no answer by 12:00 UTC the lean path was taken. The freeze is the point of no return: if
the owner answers before it, generations can still be added. Correction (2026-12-16, final run-through): this decision was committed at 11:49 UTC
(commit 0baffd6), so the lean path was taken with no answer by 11:49 UTC, not 12:00 UTC.

## D-021: final result of iteration 2 and the professor's review (2026-12-16)

The guarded final evaluation ran once (14:26 to 14:51 UTC). Δ = U(A\*) − U(C\*) = −6.81 share points (95% CI
−8.35 to −5.26): "no meaningful advantage (worse)". The search control's pick is also less exploitable
(S_adv 51.2 against 44.9). The result is reported as it is.

Review, as a professor would read it:
- The loss is almost all on the seller side (−13.3; buyer −0.3) and largest against the synthetic
  human-calibrated models (−16.4): A\* holds a high fixed ask and a high final floor, and those models walk
  away. The development pool's stand-ins already showed this gap, so the selection rule (half surplus, half
  robustness) chose robustness knowingly; on held-out the robustness did not hold either.
- A\* ranks last of the eight AI ranking-set members on held-out. The comparison "A\* against C\*" is
  conditional on one league run, one control run and the selection rule; the population view (agents' bests
  against the five control winners) shows a smaller surplus gap (−1.7) and the agents more robust than four
  of the five control winners. Both views go in the paper; the primary result stays the headline.
- Fresh-attacker feedback (Deviation 1) went only to the league and still did not give it the robustness
  lead. This strengthens, not weakens, the negative reading.
- The owner's 10% rule, applied across the ranking set (exploratory): the best strategy needs a computer
  and earns 7.5% more than Signal Floor (`g02/a4/main2`, a cheat-sheet strategy written by an AI agent), so
  the rule recommends Signal Floor to a person. HaggleLab recommends on this basis.
- Four descriptive section-6.6 items were missing from the guarded run (Deviation 6).
- No further experiments: the remaining usage goes to the paper, the site and fact-checks.

## D-022: presentation revision after the owner's notes on V2 (2026-12-18)

The owner's notes of 2026-12-17 asked for plainer language, a formal paper, a role-specific website with the
reasoning and the origin of each strategy, and answers to five comments. Decisions:

- **No experiment was re-run.** Every change is presentation. `final2.py verify` passes after the revision.
- **Plain terms.** The non-AI arm is "the conventional toolkit" and its CMA-ES winner "the computer-tuned
  strategy". Plain names changed: "Search Champion" to "Computer-Tuned Champion", "Search Winner, Seed k" to
  "Computer-Tuned Run k". Ids and code names are unchanged.
- **No-deal convention stated everywhere.** A share of the pie averages over all games, and a game without
  a deal counts as 0 for both sides.
- **Paper.** Rewritten in standard form (background, design, results, discussion, limitations, future work,
  conclusion; deviations and implementation details in appendices). The former section 9 is ordinary
  discussion prose. Novelty-style sentences were removed. Hybrid discovery (agents that see the tuned
  parameters and use the optimizer) is the first future direction.
- **Website ranks by role (exploratory).** The recommender applies the 10% rule to the chosen role's stored
  numbers (`by_role` U and S_adv), a breakdown of the final test looked at after the results were in. The
  both-roles pick stays Signal Floor (the paper's headline recommendation). For the "Not sure" opponent group
  the default picks are Pocket Rule for a seller (fallback: no hand-playable strategy is within 10% of the
  best) and Decoy Gate for a buyer.
- **Provenance.** `research/audits/iter2_provenance_check.md` compares the four AI-designed site strategies
  with published tactics. Wording is limited to "we did not find this exact rule in the literature we
  checked"; Ratchet is described as essentially a published slow-start concession tactic with tuned numbers.
  The check was made after the results were known, mostly at abstract level.
- **Pushed back on one comment.** "Usage limits ended the competition": both arms ran the same three
  generations, so neither was cut short relative to the other. The short league stays the main limitation.
  A resumed league could not be confirmatory because the held-out pool is revealed.
- **Figures.** Label text only was changed in `scripts/iter2/final_analysis.py` and `league_report.py`; the
  regenerated `iter2/analysis/*.json` are numerically identical.

## D-023: license, byline and statement on the use of AI (2026-12-20, owner's decisions)

- **License.** Code under MIT (`LICENSE`); text and figures under CC BY 4.0 (`LICENSE-CC-BY-4.0.txt`). The
  README's License section lists what is third-party (the Nunito font, the CraigslistBargain data, which is not
  in the repository).
- **Byline.** The paper, overview, README citation and `CITATION.cff` name Justin Lu as author.
- **Use of AI.** The paper has an unnumbered section, "Author contributions and use of AI", that says who did
  what, that the author did not re-derive the numbers independently, and that the coordinating agent ran on the
  same model as the league agents from 15 December 2026. An independent review corrected its first draft
  against the briefs and this log.
- **Record copies.** `iter2/analysis/league_agent_ledgers.csv` (one row per evaluation in the six league
  agents' ledgers; games charged sum to 181,770,000, as in `sense_check.json`) and
  `iter2/analysis/final2_run.log` replace the paper's citations of working folders that are not in the
  repository. The CSV shows that the 1,054 "distinct candidates" are summed over agents and generations; 1,045
  are distinct over the whole run. The paper now says so. No result changed and no experiment was re-run.
- The three dated records that the cleanup of 2026-12-20 had lightly edited (`iter2/analysis/sense_check.md`,
  `research/audits/iter2_code_audit.md`, `iter2_provenance_check.md`) were restored to their original wording;
  `sense_check.md` carries a dated note instead.

