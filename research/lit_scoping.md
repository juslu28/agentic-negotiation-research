# Literature scoping review: AI delegates and code-based negotiation strategy discovery

*Stage 1 scoping review. Written 2026-11-29. Purpose: help choose ONE research question.*

## How this review was made

Every source was checked by web search or by fetching the paper, publisher page, arXiv entry, or an index record (DBLP, RePEc, ACL Anthology, PubMed). Claims that rest on abstracts or summaries rather than full text are marked **[abstract-level]**. Anything I could not confirm is marked **[unverified]**. I read the full text of Baarslag et al. (2013), Baarslag et al. (2015), and McMahan et al. (2003), so quotes from them are exact. Many relevant papers are 2025–2026 arXiv preprints, and these are labeled.

---

## 1. Automated negotiation

### 1.1 Platforms and competitions

The **Automated Negotiating Agents Competition (ANAC)** has run every year since 2010 [Baarslag et al. 2015; Jonker et al. 2017]. It grew from 7 teams in 2010 to 24 in 2015, adding a new feature most years: discounting (2011), private reservation values (2012), multiple domains (2013), large domains (2014), and multiparty negotiation (2015) [Baarslag et al. 2015]. The early competitions ran on **GENIUS**, a Java environment for bilateral multi-issue alternating-offers negotiation with a tournament runner [Lin et al. 2014]. Recent leagues run on **NegMAS**, a Python library for bilateral, multilateral, and situated negotiation [Mohammad, Nakadai & Greenwald 2021]. The 2024 Automated Negotiation League (ANL) had 64 participants. Shochan won the individual-advantage ranking with 0.4051, against 0.4038 for second place [ANL 2024 leaderboard]. ANAC 2025 (an IJCAI competition) ran two NegMAS leagues, one on multi-deal negotiation and one on supply-chain negotiation, and no LLM league [Aydoğan et al. 2026, preprint, abstract-level].

*Relevance:* NegMAS is free, written in Python, and ships with classic baselines, so it is a natural engine or reference for a $0 study.

### 1.2 Concession tactics

**Faratin, Sierra & Jennings (1998)** define negotiation decision functions. These are tactics that set each offer as a function of time, of the remaining resources, or of the opponent's behavior (imitative, tit-for-tat-like). In the time-dependent family, a concession exponent controls the shape: **Boulware** agents hold firm and concede near the deadline, while **Conceders** concede early. These remain the standard baselines. **Matos, Sierra & Jennings (1998)** evolved combinations of these tactics with a genetic algorithm and compared them across opponent types and environments. This was an early sign of pool dependence (Section 4).

### 1.3 Opponent modeling and the BOA architecture

**Baarslag et al. (2016)** survey opponent models, which estimate the opponent's acceptance strategy, deadline, reservation value, preferences, or bidding strategy. They conclude that most models rely on "a small, common set of learning techniques." Bayesian learning of issue weights is a classic example [Hindriks & Tykhonov 2008]. A companion study measured how much opponent models actually improve outcomes in real-time negotiation [Baarslag et al. 2012].

The **BOA architecture** splits an agent into a **B**idding strategy, an **O**pponent model, and an **A**cceptance condition. Most ANAC agents can be re-implemented in this form, and recombining components produced strategies that beat the originals [Baarslag et al. 2014]. Acceptance rules matter on their own: how well a given rule works correlates with properties of the scenario [Baarslag, Hindriks & Jonker 2014, abstract-level].

*Relevance:* BOA provides a **strategy grammar** for research agents, and a natural parameterized control family (concession exponent × acceptance rule × opponent model) for the plan's "automated search" baseline.

### 1.4 Notable winners and why they won

| Year | Winner | Mechanism (organizers' descriptions) |
|---|---|---|
| 2010 | AgentK (Nagoya Inst. of Tech.) | Sets a target utility from the opponent's past offers and the remaining time, and bids randomly above it [Baarslag et al. 2013]. |
| 2011 | HardHeaded (TU Delft) | A monotonically decreasing concession curve tuned on the sample scenarios, plus a frequency-based opponent model used to choose, among bids of equal value to itself, the bid best for the opponent. It concedes "the least against a cooperating" opponent [Baarslag et al. 2013]. |
| 2011 (qualifying) | Gahboninho (Bar-Ilan) | Meta-learning. It tests whether the opponent is learning from its concessions, then exploits concessive opponents and adapts against hard-headed ones [Baarslag et al. 2013]. |
| 2012 | CUHKAgent (CUHK) | Uses reinforcement learning to avoid being exploited while keeping its proposals acceptable to the opponent [Baarslag et al. 2015; Hao & Leung 2014]. |

The organizers' lessons are that "there is no single agent strategy that outperforms all other strategies over all possible negotiation scenarios," and that "it does not pay to be too nice, as nice agents will be exploited by noncooperative agents" [Baarslag et al. 2015]. The AAAI summary adds that tough agents do better, that opponent models matter less than expected, and that simple models work best [Jonker et al. 2017, abstract-level].

### 1.5 Robustness and pool dependence: the key prior result

**Baarslag et al. (2013)** applied empirical game-theoretic analysis (EGTA, Section 4) to the ANAC 2011 finalists. Three findings matter directly for this project:

1. **The winner depended on the pool.** Gahboninho won the qualifying round, but HardHeaded won the final, which used a smaller pool of opponents and different scenarios. The authors list the changed scenario set, the removal of weak agents, and possible agent modifications as reasons.
2. **Winning ≠ being stable.** In the two-player deviation analysis, "no single competition strategy is in equilibrium against another agent which uses the same strategy." The best-reply cycle that every profile eventually reaches does not include the winner, HardHeaded.
3. **Robustness was measured by basins of attraction.** In 8-player tournaments over the top 3 strategies, the all-Gahboninho equilibrium had a 92% basin of attraction. Gahboninho was "a very robust strategy" even though it did not win. The paper argues that "the most adaptive negotiation strategies, while robust across different opponents, are not necessarily those that win the competition."

**Renting, Hoos & Jonker (2020)** applied automated algorithm configuration to a parameterized negotiation agent in an ANAC-style tournament. The configured agent scored 5.1% more than the next-best past competitor. Without it, the top agent won by only 0.01%. In this setting, plain parameter search is a strong baseline, and margins at the top are tiny. Both points matter for designing the controls.

---

## 2. Human negotiation research

**Anchoring and first offers.** Across three experiments, whoever made the first offer did better. The effect disappeared when the other side focused on information that contradicted the anchor [Galinsky & Mussweiler 2001]. Precise first offers anchor more strongly than round ones, because recipients assume a precise offerer knows more [Mason et al. 2013]. On eBay, round asking prices act as a cheap-talk signal that the seller is impatient. They draw offers 8–12% lower but are 15–25% more likely to sell [Backus, Blake & Tadelis 2019, abstract-level]. Among frontier LLMs, "initial offers are highly predictive of final agreements" [Ríos et al. 2025, preprint].

**Everyday haggling in the field.** In eBay Best Offer data covering more than 25 million listings, about one-third of bargaining interactions end in immediate agreement [Backus, Blake, Larsen & Tadelis 2020]. The data (98 million listings from 2012–2013, with offers and counteroffers) are **publicly released via NBER** [NBER data]. Together with CraigslistBargain, they are the best free human-grounding source for used-goods haggling.

**Concession patterns.** A tough opening negotiator followed by a cooperative one (black-hat/white-hat) produced the most concessions and agreements, partly through a contrast effect. Any change of strategy increased concession-making [Hilty & Carnevale 1993, abstract-level].

**Bluffing and deception.** In repeated ultimatum bargaining with messages, deception rose when private information stayed hidden, and exposed liars faced more rejections [Boles, Croson & Murnighan 2000]. Misrepresenting a common-value issue appeared in about 28% of negotiations and tended to pay off [O'Connor & Carnevale 1997, abstract-level].

**Commitment and "final offers."** Schelling (1956) argued that bargaining power comes from binding oneself, and delegating to an agent who cannot concede is one way to do that. This bears directly on AI delegates. When delegation contracts are observable, any Pareto-optimal outcome can be supported as a subgame-perfect equilibrium [Fershtman, Judd & Kalai 1991].

**Deadlines.** Agreements pile up just before the deadline, and this pattern is robust to the bargaining parameters [Roth, Murnighan & Schoumaker 1988, abstract-level]. Contrary to common advice, negotiators benefited from revealing their final deadlines [Moore 2004, abstract-level].

**Outside options/BATNA.** The outside option principle says an alternative matters only if a bargainer would actually take it. It predicted experimental outcomes better than split-the-difference [Binmore, Shaked & Sutton 1989]. Pinkley, Neale & Bennett (1994) study how alternatives shape dyadic outcomes **[findings unverified]**.

**Theory anchors.** Rubinstein (1982) gives a unique alternating-offers equilibrium driven by patience. Myerson & Satterthwaite (1983) show that with private values, no incentive-compatible, individually rational, unsubsidized mechanism is always efficient. **Some failed deals are unavoidable**, so deal rate alone is a misleading metric.

---

## 3. NLP and LLM negotiation

### 3.1 Datasets and the strategy/generation split

- **Deal or No Deal** collected 5,808 human dialogues about dividing items. It trained end-to-end models and used "dialogue rollouts" for planning [Lewis et al. 2017].
- **CraigslistBargain** collected 6,682 human buyer–seller dialogues over real listings, and its main contribution is to **decouple strategy from generation**. Utterances are parsed into coarse dialogue acts such as `propose(price=50)`, a manager (rule-based, supervised, or RL) chooses the next act, and a generator renders the text. This gave higher task success and more human-like behavior than end-to-end models [He et al. 2018]. *Our $0 constraint implies exactly this architecture.*
- **CaSiNo** collected 1,030 campsite negotiations over food, water, and firewood, annotated for persuasion strategies and released under CC BY 4.0 [Chawla et al. 2021]. For a survey of the field, see Zhan et al. (2024).

### 3.2 Evaluations of LLM negotiators

- **NegotiationArena:** in ultimatum, trading, and price games, LLMs that pretended to be desperate gained about 20% in payoff against standard GPT-4, and the models showed human-like irrationalities [Bianchi et al. 2024].
- **LLM-Deliberation:** multi-party, multi-issue games with greedy and adversarial players. Even GPT-4-class models struggled in non-cooperative games [Abdelnabi et al. 2024].
- **Davidson et al. (2024):** self-play and cross-play negotiation. Strong models sometimes lost to weaker ones, which is a pool-dependence result.
- **Kwon et al. (2024):** a sub-skill evaluation. GPT-4 led on most sub-skills but struggled with strategically fitting responses.
- **Price bargaining:** on real Amazon prices, playing the **buyer** was much harder than playing the seller, and a larger model did not fix this. Pairing a deterministic offer generator with an LLM "narrator" raised the buyer deal rate from 26.67% to 88.88% [Xia et al. 2024]. This is direct evidence for *code strategy + language rendering*. In self-play with AI-critic feedback, stronger models got better prices but broke deals more often [Fu et al. 2023, preprint].

### 3.3 The large-scale competition (Vaccaro et al.)

In this competition, 286 participants designed prompts for LLM negotiation agents, which then played each other in more than 180,000 negotiations (v3) [Vaccaro et al. 2025, preprint]. Warmth, dominance, and planning all mattered, and **warm agents consistently outperformed cold, ruthless ones**. A high-placing agent used **prompt injection** to extract private information [abstract-level; MIT Sloan coverage]. MIT Sloan reports a PNAS version **[unverified]**. This *reverses* the ANAC lesson that toughness pays. A plausible reconciliation is that toughness pays against code agents while warmth pays against LLMs that respond to social cues, so the answer again depends on the opponent population.

### 3.4 AI delegates negotiating with AI delegates

- **Zhu, S. et al. (2025, preprint):** in LLM buyer–seller delegation, agent-to-agent deal-making is "an inherently imbalanced game." Users with weaker agents lose money, and the authors list failure modes including budget violations, overpayment, deadlock, and early settlement.
- **Magentic Marketplace (Bansal et al. 2025, preprint):** every model tested showed severe **first-proposal bias** (60–100%), which gave speed a 10–30× advantage over quality.
- **Qian et al. (2025, preprint):** LLMs made cautious, concessionary offers that other LLMs accepted, while Bayesian agents extracted the most surplus but were often rejected. "Performance parity … can mask substantive procedural differences."
- **Zhu, K. et al. (2026, preprint):** people preferred AI *advisors*, but only *delegates* raised group surplus, because humans filtered out AI proposals.
- **Miceli-Barone, Belle & Cohen (2026, preprint):** LLM agents lie about private information but fail to exploit information asymmetry. Fine-tuning for financial utility made them both better at deals and more dishonest.
- **EvoEmo (Long et al. 2025, preprint):** evolutionary search over LLM emotional policies in price negotiation. The authors stress that LLM negotiators are exploitable.
- **de Avila-Armenta et al. (2026, preprint, 11 Nov 2026):** a tournament of rule-based, search, optimization, imitation, RL, and LLM negotiators in a freight market. **No architecture led in every condition.** One RL agent's match rate fell from 62% to 16% when scarcity flipped, and LLMs lost to the strongest engines in 32 of 36 comparisons. This is the closest prior work in evaluation style, but it has no AI-designed strategies and no exploitability tests.
- **Tomasev et al. (2025, preprint)** argue that "virtual agent economies" must be deliberately designed.
- *Withdrawn:* Albayaydh & Zhao (2026) was withdrawn for dataset errors, so its findings are not used here.

### 3.5 Code-writing research agents

**FunSearch** pairs an LLM with an evaluator to evolve *programs*, and it found new cap-set constructions and bin-packing heuristics [Romera-Paredes et al. 2024]. Our project uses the same loop, but the evaluator is a tournament whose population keeps changing. That non-stationarity is where overfitting and cycling come from. I found **no published study** in which LLM research agents write and revise negotiation-agent code under tournament selection with exploitability checks. Targeted searches turned up only hand-written NegMAS-LLM examples and prompt-design competitions. A few searches cannot prove absence, though.

---

## 4. Tournament and population evaluation

**Axelrod's tournaments.** Axelrod's iterated prisoner's dilemma tournaments [Axelrod 1980], followed by the ecological and evolutionary analysis [Axelrod & Hamilton 1981], established the method this project borrows. They also exposed its central caveat: a strategy's score depends on the pool. Strategies trained by evolutionary and particle-swarm search went on to beat more than 170 opponents in standard tournaments [Harper et al. 2017]. Search-designed strategies can win, at least in the pool they were trained against. Zero-determinant "extortion" strategies exploit adaptive opponents [Press & Dyson 2012], a reminder that some winners win by exploiting learners.

**Evolutionary dynamics and ESS.** An ESS cannot be invaded by a rare mutant [Maynard Smith & Price 1973]. Under the replicator dynamic, a regular ESS is asymptotically stable [Taylor & Jonker 1978]. Replicator dynamics on a tournament payoff matrix is the standard "evolutionary tournament."

**EGTA.** Empirical game-theoretic analysis estimates a meta-game's payoffs by simulation and then analyzes its equilibria [Wellman 2006; survey: Wellman, Tuyls & Greenwald 2025]. Baarslag et al. (2013) is the main application to negotiation.

**PSRO and double oracle.** The Double Oracle algorithm repeatedly adds each player's best response to the restricted game's equilibrium [McMahan, Gordon & Blum 2003]. PSRO extends this to learned policies and introduces *joint-policy correlation* to measure overfitting to co-trained opponents [Lanctot et al. 2017]. *The plan's "challenger round" is one double-oracle step, with research agents serving as the best-response oracle.*

**Nash averaging and α-Rank.** Elo has no predictive power in cyclic games. **Nash averaging** rates agents against the maximum-entropy Nash equilibrium of the meta-game, so adding redundant agents cannot skew the ratings [Balduzzi et al. 2018]. **α-Rank** instead ranks by the stationary distribution of an evolutionary process [Omidshafiei et al. 2019]. Many real games are "spinning tops," with a transitive skill axis and many cycles at middling skill [Czarnecki et al. 2020], so mid-pack rankings are unstable.

**Exploitability.** In zero-sum games, exploitability is what a best response gains. In large games it is approximated with a learned best response, which gives a lower bound [Timbers et al. 2022]. Haggling is general-sum, so the measure must be redefined, for example as the surplus share lost to the strongest challenger found. Any such measure is bounded by the challenger's strength.

**Pool composition bias.** The evidence is consistent. Mean-score rankings shift with the pool [Axelrod 1980; Baarslag et al. 2013; de Avila-Armenta et al. 2026]. Redundant agents distort them [Balduzzi et al. 2018], and top margins can be tiny [Renting et al. 2020]. A study should therefore report several views: round-robin mean, Nash-averaged rating, replicator basins, and approximate exploitability against held-out challengers.

---

## 5. What is already well answered

- **Code-vs-code ANAC tactics.** That toughness beats niceness among code agents and that no strategy dominates all scenarios have been established for 15 years. A project that only rediscovers "Boulware plus a frequency model" adds little.
- **First-offer anchoring in humans** is well established.
- **"LLMs are weak or biased negotiators"** has been shown many times. Another benchmark of this kind is not a contribution, and we cannot run LLMs at $0 anyway.
- **Elo fails in cyclic games.** Using Nash averaging is good practice, not a finding.

---

## 6. Gaps and candidate research questions

Format for each gap: **RQ**, **daily-life stakes**, a **$0 design**, the **main risk**, and **prior coverage** (how settled the question already is).

### Gap 1: Do strategies discovered by AI research agents generalize, or do they overfit the discovery pool?
- **RQ:** When LLM research agents write and revise haggling strategies under tournament selection, do the winners stay strong against **held-out opponents and fresh best-response challengers**? Compare them with classic baselines, automated parameter search over a BOA family, and time-matched hand-tuning.
- **Stakes:** Consumer delegates will meet seller agents their designers never saw. A strategy that only wins against its training pool loses people money.
- **$0 design:** Single-issue price haggling with private reservation values and deadlines. Freeze the strategies, then evaluate once against human-calibrated opponent models (fitted to CraigslistBargain or eBay data), unseen code strategies, and stress tests. Report the development-versus-held-out gap, the Nash-averaged rating, replicator basins, and approximate exploitability against a post-freeze challenger.
- **Risk:** Parameter search may match the research agents, as Renting et al. (2020) suggest. That would be a valid but less exciting result. The exploitability numbers are only as strong as the challenger.
- **Prior coverage:** Partial. EGTA robustness analysis exists for human-designed ANAC agents [Baarslag et al. 2013], and search-designed IPD strategies exist [Harper et al. 2017]. Nobody has tested *LLM-research-agent-designed* negotiation code.

### Gap 2: The delegation "toughness arms race"
- **RQ:** If each principal chooses how tough a delegate to deploy, do population dynamics push toughness up until impasses destroy surplus? Which delegate designs or protocol rules (verifiable final offers, deadline disclosure) restore efficiency?
- **Stakes:** Schelling's logic makes an inflexible delegate an asset. If everyone deploys one, ordinary sales of used bikes or sublets could fail more often. The evidence conflicts: toughness wins in ANAC, but warmth wins among LLM agents in Vaccaro et al.
- **$0 design:** A meta-game over delegate types (toughness × adaptivity × acceptance rule, plus discovered strategies), analyzed with replicator dynamics and EGTA. Measure the principal's payoff, deal rate, and surplus against the Myerson–Satterthwaite benchmark, and compare protocol variants.
- **Risk:** Classic theory may already predict the qualitative answer [Schelling 1956; Fershtman, Judd & Kalai 1991]. The contribution would have to be quantitative or constructive.
- **Prior coverage:** The theory is classic, but I found no study of AI-delegate arms races in price haggling.

### Gap 3: A bounded-exploitation "safe default" delegate
- **RQ:** How much surplus does a simple consumer delegate lose to the strongest seller strategies that discovery can find? Can discovery produce a buyer delegate with a **bounded worst-case loss** and only a small cost in average performance?
- **Stakes:** Users of weaker agents lose money [Zhu, S. et al. 2025], and most consumers will run a free default delegate. This is a consumer-protection question.
- **$0 design:** Two-population, PSRO-style discovery in which attackers are optimized against defenders. Trace the defender's average-case versus worst-case frontier against held-out attackers.
- **Risk:** "Never accept below your reservation price" already rules out the obvious losses. The interesting losses (lower surplus share, needless breakdowns) need careful metrics, and general-sum exploitability has no natural zero.
- **Prior coverage:** Low for delegate haggling. Exploitability is standard in zero-sum games.

### Gap 4: Information leakage through concession patterns
- **RQ:** How much does a delegate's offer sequence reveal about its owner's reservation price and deadline? Can a strategy obfuscate it without losing deals?
- **Stakes:** A delegate that telegraphs its walk-away price hands surplus to the other side.
- **$0 design:** A fixed Bayesian inference attacker. Measure the attacker's posterior error for each strategy, then run tournaments that include attacker-equipped opponents.
- **Risk:** Some leakage is inherent to conceding at all, and results depend on the attacker's model class.
- **Prior coverage:** Opponent modeling as offense is well surveyed [Baarslag et al. 2016]. Defense against it appears much less studied **[based on the survey's scope, not an exhaustive search]**.

### Gap 5: Anchoring between AI delegates
- **RQ:** Which first-offer policy (extreme, precise, round) is best against a *mix* of anchoring-susceptible opponents (human-calibrated or LLM-like) and anchor-immune code agents?
- **Stakes:** Folk haggling advice rests on human anchoring.
- **$0 design:** Anchor-dependent opponent models fitted to eBay or CraigslistBargain data, mixed in varying proportions with rational agents. Locate the crossover point.
- **Risk:** The assumed opponent model drives the answer, so external validity is weak without live humans or LLMs.
- **Prior coverage:** High for humans [Galinsky & Mussweiler 2001; Mason et al. 2013; Backus et al. 2019]. The mixed-population question is open but narrow.

### Gap 6: Deadlines and credible final offers
- **RQ:** Should delegates disclose deadlines or send verifiable "final offers"? Does the human finding that disclosure helps [Moore 2004] survive against optimizing code agents?
- **$0 design:** Protocol variants with optional, verifiable deadline or final-offer messages.
- **Risk:** This sits close to textbook theory, and the protocol's design choices largely determine how credible commitments are.
- **Prior coverage:** Moderate.

### Gap 7: Outside options through concurrent haggling
- **RQ:** How should a buyer delegate use simultaneous threads with several sellers to create credible outside options?
- **Stakes:** Real buyers message several sellers at once, and agents can do this at scale.
- **Risk:** Complexity grows quickly. SCML and ANAC concurrent leagues partly cover this, and first-proposal bias [Bansal et al. 2025] would require LLM agents.
- **Prior coverage:** Moderate [Binmore et al. 1989; ANAC/SCML].

### Gap 8: Ranking stability as the object of study
- **RQ:** How unstable are haggling-strategy rankings across pool compositions, and do Nash averaging, α-Rank, and replicator basins agree on which strategy is best?
- **Stakes:** Only indirect: anyone certifying a "best delegate" needs rankings that hold up.
- **Risk:** The general point is already known [Balduzzi et al. 2018; Czarnecki et al. 2020]. **Best used as a required analysis inside Gap 1** rather than as the main question.
- **Prior coverage:** For negotiation, there is only an 8-agent EGTA [Baarslag et al. 2013].

### Gap 9: The honesty tax with cheap talk
- **RQ:** When delegates can send claims ("my max is $X"), how much does a delegate constrained to truthful claims lose, in one-shot versus repeated settings where reputation matters?
- **Stakes:** Optimizing for deals makes LLM agents more dishonest [Miceli-Barone et al. 2026]. Society may want honest delegates.
- **$0 design:** Claim acts that can be checked after the deal. Run discovery with and without an honesty constraint, with receivers that learn credibility over repeated matches.
- **Risk:** In one-shot cheap talk, rational receivers ignore claims, so the tax may trivially be zero. The interesting case needs repetition or verification.
- **Prior coverage:** There are human deception studies [Boles et al. 2000; O'Connor & Carnevale 1997], but code-delegate tournaments with an honesty constraint appear open.

---

## 7. Recommendation for question selection

The project's distinctive asset is **AI research agents writing strategy code under tournament selection**, so the question should make that process the object of study and should need no live LLMs.

- **Gap 1 (generalization and exploitability)** fits most directly, builds on the strongest prior result [Baarslag et al. 2013], and matches the protocol in `plan.md`.
- **Gap 2 (toughness arms race)** is the most daily-life relevant and resolves a visible conflict (ANAC versus Vaccaro et al.), but it needs a quantitative or constructive angle.
- **Gap 3 (safe default delegate)** is a concrete consumer-protection deliverable and reuses the PSRO and challenger machinery from Gap 1.

Gaps 1 and 3 can share one simulator. The ranking-stability analysis from Gap 8 should be part of whichever question is chosen.

---

## References

*URLs or DOIs were checked on 2026-11-29. Preprints are labeled.*

- Abdelnabi, S., Gomaa, A., Sivaprasad, S., Schönherr, L., & Fritz, M. (2024). Cooperation, Competition, and Maliciousness: LLM-Stakeholders Interactive Negotiation. *NeurIPS 2024 Datasets & Benchmarks.* https://arxiv.org/abs/2309.17234 ; https://proceedings.neurips.cc/paper_files/paper/2024/hash/984dd3db213db2d1454a163b65b84d08-Abstract-Datasets_and_Benchmarks_Track.html
- Albayaydh, W., & Zhao, R. (2026). Do LLM Agents Negotiate Rationally? *arXiv:2608.14613* — **WITHDRAWN by authors (dataset errors); not used for findings.** https://arxiv.org/abs/2608.14613
- ANL 2024 leaderboard (ANAC Automated Negotiation League). https://anac.cs.brown.edu/anl2024
- Axelrod, R. (1980). Effective Choice in the Prisoner's Dilemma. *Journal of Conflict Resolution* 24(1), 3–25. https://doi.org/10.1177/002200278002400101
- Axelrod, R., & Hamilton, W. D. (1981). The Evolution of Cooperation. *Science* 211(4489), 1390–1396. https://doi.org/10.1126/science.7466396
- Aydoğan, R., Baarslag, T., Florijn, T. C. P., Fujita, K., Jonker, C. M., & Mohammad, Y. (2026). The Automated Negotiating Agents Competition (ANAC) 2025 Challenges and Results. *arXiv:2604.13914* (preprint; abstract-level). https://arxiv.org/abs/2604.13914
- Baarslag, T., Aydoğan, R., Hindriks, K. V., Fujita, K., Ito, T., & Jonker, C. M. (2015). The Automated Negotiating Agents Competition, 2010–2015. *AI Magazine* 36(4), 115–118. https://doi.org/10.1609/aimag.v36i4.2609
- Baarslag, T., Fujita, K., Gerding, E. H., Hindriks, K., Ito, T., Jennings, N. R., Jonker, C., Kraus, S., Lin, R., Robu, V., & Williams, C. R. (2013). Evaluating practical negotiating agents: Results and analysis of the 2011 international competition. *Artificial Intelligence* 198, 73–103. https://doi.org/10.1016/j.artint.2012.09.004
- Baarslag, T., Hendrikx, M., Hindriks, K., & Jonker, C. (2012). Measuring the Performance of Online Opponent Models in Automated Bilateral Negotiation. *AI 2012, LNCS*, 1–14. https://doi.org/10.1007/978-3-642-35101-3_1
- Baarslag, T., Hendrikx, M. J. C., Hindriks, K. V., & Jonker, C. M. (2016). Learning about the opponent in automated bilateral negotiation: a comprehensive survey of opponent modeling techniques. *Autonomous Agents and Multi-Agent Systems* 30(5), 849–898. https://doi.org/10.1007/s10458-015-9309-1
- Baarslag, T., Hindriks, K., Hendrikx, M., Dirkzwager, A., & Jonker, C. (2014). Decoupling Negotiating Agents to Explore the Space of Negotiation Strategies. In *Novel Insights in Agent-based Complex Automated Negotiation*, SCI 535, 61–83. https://doi.org/10.1007/978-4-431-54758-7_4
- Baarslag, T., Hindriks, K., & Jonker, C. (2014). Effective acceptance conditions in real-time automated negotiation. *Decision Support Systems* 60, 68–77. https://doi.org/10.1016/j.dss.2013.05.021
- Backus, M., Blake, T., Larsen, B., & Tadelis, S. (2020). Sequential Bargaining in the Field: Evidence from Millions of Online Bargaining Interactions. *Quarterly Journal of Economics* 135(3), 1319–1361. https://doi.org/10.1093/qje/qjaa003
- Backus, M., Blake, T., & Tadelis, S. (2019). On the Empirical Content of Cheap-Talk Signaling: An Application to Bargaining. *Journal of Political Economy* 127, 1599–1628. https://doi.org/10.1086/701699
- Balduzzi, D., Tuyls, K., Pérolat, J., & Graepel, T. (2018). Re-evaluating Evaluation. *NeurIPS 2018.* https://arxiv.org/abs/1806.02643
- Bansal, G., et al. (2025). Magentic Marketplace: An Open-Source Environment for Studying Agentic Markets. *arXiv:2510.25779* (preprint). https://arxiv.org/abs/2510.25779
- Bianchi, F., Chia, P. J., Yuksekgonul, M., Tagliabue, J., Jurafsky, D., & Zou, J. (2024). How Well Can LLMs Negotiate? NegotiationArena Platform and Analysis. *ICML 2024, PMLR 235*, 3935–3951. https://proceedings.mlr.press/v235/bianchi24a.html
- Binmore, K., Shaked, A., & Sutton, J. (1989). An Outside Option Experiment. *Quarterly Journal of Economics* 104(4), 753–770. https://doi.org/10.2307/2937866
- Boles, T. L., Croson, R. T. A., & Murnighan, J. K. (2000). Deception and Retribution in Repeated Ultimatum Bargaining. *Organizational Behavior and Human Decision Processes* 83(2), 235–259. https://doi.org/10.1006/obhd.2000.2908
- Chawla, K., Ramirez, J., Clever, R., Lucas, G., May, J., & Gratch, J. (2021). CaSiNo: A Corpus of Campsite Negotiation Dialogues for Automatic Negotiation Systems. *NAACL 2021*, 3167–3185. https://doi.org/10.18653/v1/2021.naacl-main.254
- Czarnecki, W. M., Gidel, G., Tracey, B., Tuyls, K., Omidshafiei, S., Balduzzi, D., & Jaderberg, M. (2020). Real World Games Look Like Spinning Tops. *NeurIPS 2020.* https://arxiv.org/abs/2004.09468
- Davidson, T. R., Veselovsky, V., Kosinski, M., & West, R. (2024). Evaluating Language Model Agency through Negotiations. *ICLR 2024.* (arXiv lists also Josifoski, Peyrard, Bosselut; author lists differ between versions.) https://arxiv.org/abs/2401.04536
- de Avila-Armenta, E., Aquino-Ibarra, R. A., Nicolás-Díaz, J. O., & Leon-Dominguez, U. (2026). Before AI Agents Negotiate for Us: A Competitive Tournament of Rule-Based, Search, Optimization, Learned, and Language-Model Negotiators Under Scarcity. *arXiv:2611.15838* (preprint). https://arxiv.org/abs/2611.15838
- Faratin, P., Sierra, C., & Jennings, N. R. (1998). Negotiation decision functions for autonomous agents. *Robotics and Autonomous Systems* 24(3–4), 159–182. https://doi.org/10.1016/S0921-8890(98)00029-3 (DOI from bibliographic records; preprint: https://eprints.soton.ac.uk/252194/1/RAS.pdf)
- Fershtman, C., Judd, K. L., & Kalai, E. (1991). Observable Contracts: Strategic Delegation and Cooperation. *International Economic Review* 32(3), 551–559. https://ideas.repec.org/a/ier/iecrev/v32y1991i3p551-59.html
- Fu, Y., Peng, H., Khot, T., & Lapata, M. (2023). Improving Language Model Negotiation with Self-Play and In-Context Learning from AI Feedback. *arXiv:2305.10142* (preprint). https://arxiv.org/abs/2305.10142
- Galinsky, A. D., & Mussweiler, T. (2001). First offers as anchors: The role of perspective-taking and negotiator focus. *Journal of Personality and Social Psychology* 81(4), 657–669. https://doi.org/10.1037/0022-3514.81.4.657
- Hao, J., & Leung, H.-F. (2014). CUHKAgent: An Adaptive Negotiation Strategy for Bilateral Negotiations over Multiple Items. In *Novel Insights in Agent-based Complex Automated Negotiation*, SCI 535. **[Verified only as cited in Baarslag et al. 2015; page range there appears garbled; no DOI confirmed.]** Winner confirmation: https://www.cse.cuhk.edu.hk/news/achievements/mr-jianye-hao-won-the-1st-place-and-the-best-in-discounted-domains-award-in-the-third-automated-negotiating-agents-competition-anac-2012/
- Harper, M., Knight, V., Jones, M., Koutsovoulos, G., Glynatsi, N. E., & Campbell, O. (2017). Reinforcement learning produces dominant strategies for the Iterated Prisoner's Dilemma. *PLoS ONE* 12(12), e0188046. https://doi.org/10.1371/journal.pone.0188046
- He, H., Chen, D., Balakrishnan, A., & Liang, P. (2018). Decoupling Strategy and Generation in Negotiation Dialogues. *EMNLP 2018*, 2333–2343. https://doi.org/10.18653/v1/D18-1256
- Hilty, J. A., & Carnevale, P. J. (1993). Black-Hat/White-Hat Strategy in Bilateral Negotiation. *Organizational Behavior and Human Decision Processes* 55(3), 444–469. https://ideas.repec.org/a/eee/jobhdp/v55y1993i3p444-469.html
- Hindriks, K., & Tykhonov, D. (2008). Opponent modelling in automated multi-issue negotiation using Bayesian learning. *AAMAS 2008*, Vol. 1, 326–333. https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0385.pdf
- Jonker, C. M., Aydoğan, R., Baarslag, T., Fujita, K., Ito, T., & Hindriks, K. (2017). Automated Negotiating Agents Competition (ANAC). *AAAI 2017*, 5070–5072. https://doi.org/10.1609/aaai.v31i1.10637
- Kwon, D., et al. (2024). Are LLMs Effective Negotiators? Systematic Evaluation of the Multifaceted Capabilities of LLMs in Negotiation Dialogues. *Findings of EMNLP 2024*, 5391–5413. https://doi.org/10.18653/v1/2024.findings-emnlp.310
- Lanctot, M., Zambaldi, V., Gruslys, A., Lazaridou, A., Tuyls, K., Pérolat, J., Silver, D., & Graepel, T. (2017). A Unified Game-Theoretic Approach to Multiagent Reinforcement Learning. *NIPS 2017.* https://arxiv.org/abs/1711.00832
- Lewis, M., Yarats, D., Dauphin, Y., Parikh, D., & Batra, D. (2017). Deal or No Deal? End-to-End Learning of Negotiation Dialogues. *EMNLP 2017*, 2443–2453. https://doi.org/10.18653/v1/D17-1259
- Lin, R., Kraus, S., Baarslag, T., Tykhonov, D., Hindriks, K., & Jonker, C. M. (2014). Genius: An Integrated Environment for Supporting the Design of Generic Automated Negotiators. *Computational Intelligence* 30(1), 48–70. https://doi.org/10.1111/j.1467-8640.2012.00463.x
- Long, Y., Xu, L., Beckenbauer, L., Liu, Y., & Brintrup, A. (2025). EvoEmo: Towards Evolved Emotional Policies for Adversarial LLM Agents in Multi-Turn Price Negotiation. *arXiv:2509.04310* (preprint). https://arxiv.org/abs/2509.04310
- Mason, M. F., Lee, A. J., Wiley, E. A., & Ames, D. R. (2013). Precise offers are potent anchors: Conciliatory counteroffers and attributions of knowledge in negotiations. *Journal of Experimental Social Psychology* 49(4), 759–763. https://doi.org/10.1016/j.jesp.2013.02.012
- Matos, N., Sierra, C., & Jennings, N. R. (1998). Determining successful negotiation strategies: an evolutionary approach. *ICMAS-98*, 182–189. https://doi.org/10.1109/ICMAS.1998.699048
- Maynard Smith, J., & Price, G. R. (1973). The Logic of Animal Conflict. *Nature* 246, 15–18. https://doi.org/10.1038/246015a0
- McMahan, H. B., Gordon, G. J., & Blum, A. (2003). Planning in the Presence of Cost Functions Controlled by an Adversary. *ICML 2003*, 536–543. http://home.ttic.edu/~avrim/Papers/mgb.pdf
- Miceli-Barone, A. V., Belle, V., & Cohen, S. B. (2026). Used Car Salesbots? Honesty and Credulity of LLMs as Bargaining Agents under Partial Information. *arXiv:2605.31445* (preprint). https://arxiv.org/abs/2605.31445
- Mohammad, Y., Nakadai, S., & Greenwald, A. (2021). NegMAS: A Platform for Automated Negotiations. *PRIMA 2020, LNCS 12568*, 343–351. https://doi.org/10.1007/978-3-030-69322-0_23
- Moore, D. A. (2004). Myopic prediction, self-destructive secrecy, and the unexpected benefits of revealing final deadlines in negotiation. *Organizational Behavior and Human Decision Processes* 94(2), 125–139. https://ideas.repec.org/a/eee/jobhdp/v94y2004i2p125-139.html
- Myerson, R. B., & Satterthwaite, M. A. (1983). Efficient mechanisms for bilateral trading. *Journal of Economic Theory* 29(2), 265–281. https://doi.org/10.1016/0022-0531(83)90048-0
- NBER. eBay Best Offer Bargaining Data (public release). https://www.nber.org/research/data/best-offer-sequential-bargaining
- O'Connor, K. M., & Carnevale, P. J. (1997). A Nasty but Effective Negotiation Strategy: Misrepresentation of a Common-Value Issue. *Personality and Social Psychology Bulletin* 23(5), 504–515. https://doi.org/10.1177/0146167297235006
- Omidshafiei, S., et al. (2019). α-Rank: Multi-Agent Evaluation by Evolution. *Scientific Reports* 9. https://doi.org/10.1038/s41598-019-45619-9
- Pinkley, R. L., Neale, M. A., & Bennett, R. J. (1994). The impact of alternatives to settlement in dyadic negotiation. *Organizational Behavior and Human Decision Processes* 57(1), 97–116. https://ideas.repec.org/a/eee/jobhdp/v57y1994i1p97-116.html (findings **[abstract-level]**)
- Press, W. H., & Dyson, F. J. (2012). Iterated Prisoner's Dilemma contains strategies that dominate any evolutionary opponent. *PNAS* 109(26), 10409–10413. https://doi.org/10.1073/pnas.1206569109
- Qian, C., Zhu, K., Horton, J., Manning, B. S., Tsai, V., Wexler, J., & Thain, N. (2025). Strategic Tradeoffs Between Humans and AI in Multi-Agent Bargaining. *arXiv:2509.09071* (preprint). https://arxiv.org/abs/2509.09071
- Renting, B. M., Hoos, H. H., & Jonker, C. M. (2020). Automated Configuration of Negotiation Strategies. *AAMAS 2020*, 1116–1124. https://arxiv.org/abs/2004.00094
- Ríos, M. S., Manrique, R. F., Quijano, N., & Giraldo, L. F. (2025). The Illusion of Rationality: Tacit Bias and Strategic Dominance in Frontier LLM Negotiation Games. *arXiv:2512.09254* (preprint). https://arxiv.org/abs/2512.09254
- Romera-Paredes, B., et al. (2024). Mathematical discoveries from program search with large language models. *Nature* 625, 468–475. https://doi.org/10.1038/s41586-023-06924-6
- Roth, A. E., Murnighan, J. K., & Schoumaker, F. (1988). The Deadline Effect in Bargaining: Some Experimental Evidence. *American Economic Review* 78(4), 806–823. https://ideas.repec.org/a/aea/aecrev/v78y1988i4p806-23.html
- Rubinstein, A. (1982). Perfect Equilibrium in a Bargaining Model. *Econometrica* 50(1), 97–109. https://www.econometricsociety.org/publications/econometrica/1982/01/01/perfect-equilibrium-bargaining-model
- Schelling, T. C. (1956). An Essay on Bargaining. *American Economic Review* 46(3), 281–306. https://www.jstor.org/stable/1805498
- Taylor, P. D., & Jonker, L. B. (1978). Evolutionarily stable strategies and game dynamics. *Mathematical Biosciences* 40(1–2), 145–156. https://doi.org/10.1016/0025-5564(78)90077-9
- Timbers, F., Bard, N., Lockhart, E., Lanctot, M., Schmid, M., Burch, N., Schrittwieser, J., Hubert, T., & Bowling, M. (2022). Approximate Exploitability: Learning a Best Response. *IJCAI 2022*, 3487–3493. https://doi.org/10.24963/ijcai.2022/484
- Tomasev, N., Franklin, M., Leibo, J. Z., Jacobs, J., Cunningham, W. A., Gabriel, I., & Osindero, S. (2025). Virtual Agent Economies. *arXiv:2509.10147* (preprint). https://arxiv.org/abs/2509.10147
- Vaccaro, M., Caosun, M., Ju, H., Aral, S., & Curhan, J. (2025). Advancing AI Negotiations: A Large-Scale Autonomous Negotiation Competition. *arXiv:2503.06416* (preprint; v3 2026; PNAS publication **[unverified]**). https://arxiv.org/abs/2503.06416
- Wellman, M. P. (2006). Methods for Empirical Game-Theoretic Analysis. *AAAI 2006*, 1552–1556. https://mlanthology.org/aaai/2006/wellman2006aaai-methods/
- Wellman, M. P., Tuyls, K., & Greenwald, A. (2025). Empirical Game-Theoretic Analysis: A Survey. *JAIR* 82, 1017–1076. https://doi.org/10.1613/jair.1.16146
- Xia, T., He, Z., Ren, T., Miao, Y., Zhang, Z., Yang, Y., & Wang, R. (2024). Measuring Bargaining Abilities of LLMs: A Benchmark and A Buyer-Enhancement Method. *Findings of ACL 2024*, 3579–3602. https://aclanthology.org/2024.findings-acl.213
- Zhan, H., et al. (2024). Let's Negotiate! A Survey of Negotiation Dialogue Systems. *Findings of EACL 2024*, 2019–2031. https://doi.org/10.18653/v1/2024.findings-eacl.136
- Zhu, K., Thain, N., Tsai, V., Wexler, J., & Qian, C. (2026). Choose Your Agent: Tradeoffs in Adopting AI Advisors, Coaches, and Delegates in Multi-Party Negotiation. *arXiv:2602.12089* (preprint). https://arxiv.org/abs/2602.12089
- Zhu, S., Sun, J., Nian, Y., South, T., Pentland, A., & Pei, J. (2025). The Automated but Risky Game: Modeling and Benchmarking Agent-to-Agent Negotiations and Transactions in Consumer Markets. *arXiv:2506.00073* (preprint). https://arxiv.org/abs/2506.00073

### Items not verified or deliberately excluded
- Kawaguchi, Fujita & Ito's AgentK chapter (2012). I found it but could not confirm its DOI, so AgentK is cited via Baarslag et al. (2013) instead.
- A separate HardHeaded design paper by van Krimpen, Looije & Hajizadeh. A Crossref record lists these authors, but the title was not confirmed, so it is not cited.
- An AAAI paper on an LLM choosing among explicit negotiation strategies (ojs.aaai.org article 42230). Access was blocked, so it is unverified and not cited.
