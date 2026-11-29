# Literature review

*Stage 1 deliverable (brief §3), written 2026-11-29, organised around the research
question in D-002 (`research/decisions.md`).*

**Conventions.** "Preprint" means arXiv-only, not peer reviewed. A dagger (†)
marks a claim checked only against an abstract or a conference listing. E0
numbers are in price points and are our own computations
(`research/theory_scoping.md` §4), not published results. Every cited work is in
`research/references.bib`.

The question: when AI research agents co-evolve haggling delegates as code, does
the delegate they select earn its user more surplus against unseen opponents than
the best non-AI delegate at the same evaluation budget, and how much of that
surplus survives challengers built to exploit it? Section 7 states what is and
is not new.

## 1. Automated negotiation agents and ANAC

Faratin, Sierra and Jennings (1998) define the standard tactics, which set each
offer as a function of time, resources or the opponent's behaviour. In the
time-dependent family one exponent separates *Boulware* agents, which hold firm
until near the deadline, from *Conceders*. The BOA architecture splits an agent
into a bidding strategy, an opponent model and an acceptance condition;
recombining the components of competition agents beat the originals (Baarslag et
al. 2014). Matos, Sierra and Jennings (1998) already evolved mixtures of tactics
with a genetic algorithm, and the best mixture depended on the opponents.

The Automated Negotiating Agents Competition (ANAC) has run every year since 2010
(Baarslag et al. 2015). Its winners combined slow concession with some reading of
the opponent. HardHeaded (2011) conceded slowly along a tuned curve and used its
opponent model only to choose, among bids equally good for itself, the one best
for the opponent; Gahboninho tested whether the opponent was learning from its
concessions and exploited concessive opponents (Baarslag et al. 2013). The
organisers concluded that no strategy beats all others in all scenarios and that
"it does not pay to be too nice" (Baarslag et al. 2015); tough agents did better
and simple opponent models worked best (Jonker et al. 2017†).

The central prior result is **pool dependence**. Re-analysing the 2011 finalists
as an empirical game, Baarslag et al. (2013) found that Gahboninho won the
qualifying round but HardHeaded won the final, which had fewer opponents and
other scenarios. No strategy was a best reply to itself, and the non-winning
Gahboninho had a 92% basin of attraction under evolutionary dynamics: the most
robust strategy need not win. Renting, Hoos and Jonker (2020) then tuned one
parameterised agent by automated algorithm configuration. In an ANAC-style
tournament it beat every past competitor, scoring 5.1% more than the next best,
whereas without it the top agent led by 0.01%. Margins at the top are tiny, and
plain parameter search is a strong, cheap competitor: the non-AI control must be
a serious search at a matched budget.

## 2. Bargaining theory: what a robust delegate should look like

**Mover advantage.** With complete information, infinite-horizon alternating
offers have a unique subgame-perfect equilibrium: immediate agreement, with
shares set by patience (Rubinstein 1982). In Ståhl's (1972) finite-horizon
version without discounting, the last proposer takes almost everything at a hard
deadline, and with a breakdown risk q after each rejection the first proposer's
share oscillates toward Rubinstein's 1/(2 − q). In E0 (20 offers, seller first,
q = 0.05) the complete-information equilibrium gives the seller about one third.
The protocol alone favours one role, so every delegate plays both.

**Unavoidable inefficiency.** When the buyer's value and the seller's cost are
private and their ranges overlap, no incentive-compatible, individually rational,
budget-balanced mechanism is always efficient (Myerson and Satterthwaite 1983).
By the revelation principle this binds every bargaining protocol played in
Bayesian equilibrium. With uniform values, the linear equilibrium of Chatterjee
and Samuelson's (1983) sealed-bid double auction attains the second best, but the
same game also has far worse equilibria, including no trade (Leininger, Linhart
and Radner 1989). In E0 the second best is 85.2% of the first-best surplus. So
some failed deals are unavoidable, deal rate alone misleads, and code pairs that
beat the bound in self-play are out of equilibrium and hence exploitable.

**Commitment and obstinacy.** Schelling (1956) recast bargaining as a contest to
commit, and delegating to an agent with tied hands is one way to bind oneself
(Fershtman, Judd and Kalai 1991); incompatible commitments cause disagreement
(Crawford 1982). Abreu and Gul (2000) add a small chance of obstinate types to
alternating offers, which turns the unique equilibrium into a war of attrition in
which rational players concede at a rate fixed by the demands and priors. A
frozen code delegate is such a type. Outside options neutralise obstinacy (Compte
and Jehiel 2002), and evolution can favour obstinate demands (Ellingsen 1997).
The gains from commitment are capped: a seller who can commit and meets buyers
with private values does best by posting a take-it-or-leave-it price and holding
firm (Riley and Zeckhauser 1983). So against a best-responding opponent, no
committed delegate beats the optimal posted price for its role: that is the
ceiling on the gains from toughness.

**The toughness social dilemma.** Toughness wins each match but destroys surplus
when both sides are tough. In E0 with q = 0.05, Boulware takes about 90% of the
realised gains against a Conceder and is the unique evolutionarily stable
strategy (ESS) of a three-strategy meta-game, yet an all-Boulware population
earns 3.46 points per game against 7.11 for all-Conceder. A robust delegate must trade
toughness against breakdowns, and the right balance depends on the opponents,
which is what the project measures.

## 3. Evaluating strategies in populations

Axelrod's (1980) prisoner's-dilemma tournaments and their ecological follow-up
(Axelrod and Hamilton 1981) made round robins a standard tool and exposed their
caveat: scores depend on the field. Strategies trained by search later beat more
than 170 opponents in standard tournaments (Harper et al. 2017), so search can win
the pool it trained on. An ESS cannot be invaded by a rare mutant (Maynard Smith
and Price 1973) and is asymptotically stable under the replicator dynamics
(Taylor and Jonker 1978). Yet in the repeated prisoner's dilemma no pure strategy
is an ESS (Boyd and Lorberbaum 1987). An absolutely "best" delegate may not
exist.

Empirical game-theoretic analysis (EGTA) estimates a meta-game's payoff matrix by
simulation and analyses its equilibria (Wellman 2006; survey: Wellman, Tuyls and
Greenwald 2025). Nash averaging rates agents against the maximum-entropy Nash
equilibrium, so adding copies of an agent cannot inflate ratings, but it is built
on a zero-sum meta-game (Balduzzi et al. 2018). α-Rank ranks strategies by the
stationary distribution of an evolutionary process and handles general-sum games
(Omidshafiei et al. 2019). Real games often look like "spinning tops", cycling
among middling strategies (Czarnecki et al. 2020), so mid-table ranks are
unstable.

The double oracle algorithm repeatedly adds each player's best response to the
equilibrium of a restricted game (McMahan, Gordon and Blum 2003). Policy-Space
Response Oracles (PSRO) extend it to learned policies and measure overfitting to
co-trained opponents (Lanctot et al. 2017); JPSRO extends it to general-sum games
with correlated-equilibrium meta-solvers (Marris et al. 2021). In large games,
exploitability is estimated with a learned best response, which gives only a
lower bound that depends on the oracle's strength (Timbers et al. 2022).

**General-sum bargaining needs extra care.** A best response maximises the
challenger's own surplus, not the delegate's loss; the two coincide only in
zero-sum games. A delegate that never trades cannot be exploited but earns
nothing, and no-trade profiles can be equilibria. Exploitability is meaningful
only beside level metrics, so D-002 defines it from the user's side,
X(d) = U(d; held-out) − S_adv(d), reports it with the levels and the oracle's
budget, and treats it as a lower bound.

## 4. AI systems that write code under selection

LLM-guided program search pairs a model that proposes programs with an automatic
evaluator. FunSearch found new cap-set constructions and bin-packing heuristics
this way (Romera-Paredes et al. 2024), and AlphaEvolve generalised the loop into
an evolutionary coding agent (Novikov et al. 2025, white-paper preprint). Our
evaluator is instead a tournament whose population keeps changing.

That step has been taken in adversarial games. Code-Space Response Oracles
(CSRO) make an LLM the best-response oracle inside PSRO, writing each policy as
code. In repeated rock-paper-scissors and Leduc poker, both two-player zero-sum,
the policies were scored against 43 hand-written competition bots and a CFR+
strategy and were competitive with the baselines (Hennes et al. 2026, AAMAS
extended abstract). Digital Red Queen has an LLM evolve a sequence of Core War
programs, each meant to beat all its predecessors; the programs grew more general
against held-out human-written ones, and independent runs converged in behaviour
(Kumar et al. 2026, preprint†). FAMOU co-evolves LLM-written code with its own
opponent pool in a capture-the-flag game and reports a 61.7% win rate against
unseen opponents (Li et al. 2026, preprint†). In CodeClash, coding agents edit
codebases between tournament rounds in six competitive arenas, and top models
lost every round to expert human-written bots (Yang et al. 2026).

General-sum and negotiation work is thinner. Willis et al. (2025, preprint) had
LLMs describe iterated prisoner's-dilemma strategies, converted them to Python,
and ran Moran-process dynamics; each model's biases affected whether aggressive
or cooperative strategies prevailed. LLMs also write programs for open-source games
(Sistla and Kleiman-Weiner 2025†) and Python policies refined against a Hall of
Fame in evolutionary tournaments (Li and Wang 2026, workshop†). Closest in
domain, Gemp et al. (2024, preprint) used an LLM as the approximate best-response
oracle in PSRO, proposing natural-language instructions for fruit trading,
meeting scheduling and debate. OASE has LLM agents revise natural-language
"skills" under co-evolving opponents in first-price auctions and private-cost
Cournot competition (Zhang et al. 2026, preprint). Neither produces frozen code,
tests held-out opponents, or studies bilateral price bargaining.

Comparisons between evolutionary searches are also fragile: rankings change with
how a fixed budget is split between seeds and iterations (Oved et al. 2026,
preprint†), which supports a multi-seed, matched-budget control.

## 5. LLM negotiators and AI delegates

This literature is mostly 2025–2026 preprints. In more than 180,000 negotiations
between prompt-designed LLM agents, warmth was consistently linked to better
outcomes, dominance helped claim value, and AI-specific tactics such as prompt
injection appeared (Vaccaro et al. 2025, preprint†). This reverses the ANAC
lesson that toughness pays, again pointing to population dependence.
Separating strategy from language helps: pairing a deterministic offer generator
with an LLM that only wrote the messages raised an LLM buyer's deal rate from
26.7% to 88.9% (Xia et al. 2024). In bilateral trade with private information,
with binding offers kept apart from free text, fine-tuning roughly doubled LLMs'
surplus share but lowered deal rates (Bergemann et al. 2026, preprint†).

For delegation, agent-to-agent deal-making is "inherently imbalanced": agents get
very different deals for their users and sometimes overspend or accept
unreasonable deals (Zhu et al. 2025, preprint†). Every model in a simulated
marketplace showed a strong first-proposal bias (Bansal et al. 2025, preprint),
and Bayesian agents extracted more surplus than cautious LLMs but were rejected
more often (Qian et al. 2025, preprint). A freight-market tournament of
rule-based, search, optimisation, imitation-learning, reinforcement-learning and
LLM negotiators found no architecture leading in every condition and role. One
learned agent's match rate fell from 62% to 16% when the scarce side flipped, and
nine LLMs lost to the two strongest engines in 32 of 36 comparisons (de
Avila-Armenta et al. 2026, preprint†). This is the closest prior work in
evaluation style, but none of its agents is AI-designed and no challenger is
built against them.

LLM negotiators are also exploitable. In an empirical meta-game of LLM
bargaining, a rigid "Tough" heuristic exposed weaknesses in some models
(Smithline et al. 2025, workshop†). An opponent trained only to maximise its own
profit consistently exploited agents that looked strong against static
baselines, discovering anchoring and deceptive commitments unprompted (Wang et
al. 2026, preprint†). That is D-002's consumer-centric exploitability test,
applied to LLM agents rather than frozen code.

## 6. Human haggling data

CraigslistBargain holds 6,682 human buyer–seller chats over real listings. Its
authors parsed utterances into coarse dialogue acts, let a manager choose the
next act and a generator render it, and found that this decoupling of strategy
from language beat end-to-end models (He et al. 2018). Our import reproduces its
descriptives exactly (`research/data_audit.md`): 74.9% of chats end in a deal,
buyers open at a median 0.70 of the listing price, and deals close at 0.84. It
has no reservation prices and no stated licence, so mapping it to private values
needs disclosed assumptions (A1–A10 in `data_audit.md`), and we publish only
aggregates. eBay's Best Offer data cover millions of real-money bargaining
sequences without text; about a third of interactions end in immediate agreement,
and gradual, reciprocal concessions and split-the-difference play are common
(Backus et al. 2020†). The data are public through NBER (NBER n.d.), but the
server now refuses automated downloads, so we do not use them (D-004). Human data
enter the project only as calibrated opponent profiles and validity checks.

## 7. Gap and contribution

**Not new.** Each ingredient has precedent: LLM-written code improved under
tournament or co-evolutionary selection and tested against held-out opponents
(Hennes et al. 2026; Kumar et al. 2026; Li et al. 2026; Yang et al. 2026);
LLM-written strategies in general-sum games (Willis et al. 2025; Sistla and
Kleiman-Weiner 2025; Zhang et al. 2026) and negotiation dialogue games (Gemp et
al. 2024);
profit-driven challengers (Wang et al. 2026); empirical game analysis of
negotiation agents (Baarslag et al. 2013); and strong parameter-search baselines
(Renting et al. 2020). The general-sum setting alone does not distinguish this
project.

**New, to our knowledge.** A dozen targeted searches (2023–2026) and checks of
about 20 candidate papers, on top of the scoping reviews' searches, found no
study that combines (i) AI-written *code*
delegates co-evolved for bilateral price bargaining with private values; (ii) a
frozen winner tested once, under a pre-specified protocol, against held-out pools
of human-calibrated profiles, unseen AI-written strategies and literature agents;
(iii) post-freeze best-response challengers that measure exploitability from the
user's side; and (iv) a matched-budget, multi-seed non-AI search control plus
theory-derived delegates. Searches cannot prove absence, and the field moves
monthly, so the claim must be re-checked before the paper is written.

**The open question.** Zero-sum preprints report that LLM code search moves
toward more general programs (Kumar et al. 2026) and can reach low exploitability
within its population (Hennes et al. 2026). Whether this carries over to
bargaining is open: there, exploitability has no natural zero, toughness trades
off against breakdowns, and robust and winning strategies can differ (Baarslag et
al. 2013). With one AI run, the answer is a case study of one discovery process.

**Corrections to D-002.** The novelty claim stands, narrowed: call the three
precedents "zero-sum or win–loss competitive" (only CSRO's games are stated to be
zero-sum); cite the general-sum neighbours above, so that novelty rests on
private-value price bargaining and the evaluation design; and call the zero-sum
result preprint evidence from a few games, not an established finding.
