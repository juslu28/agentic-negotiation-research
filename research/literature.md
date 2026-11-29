# Literature review

*Stage 1 deliverable (brief §3), written 2026-11-29. It is organised around the
single research question in D-002 (`research/decisions.md`).*

**Conventions.** "Preprint" means arXiv-only, not peer reviewed. A dagger (†)
marks a claim checked only against the abstract or a conference listing, not the
full text. Numbers for our environment E0 are in price points; they are our own
computations (`research/theory_scoping.md` §4), not published results. Every work
cited is in `research/references.bib`.

The question is whether AI research agents that co-evolve haggling delegates as
code select a delegate that earns its user more surplus against unseen opponents
than the best non-AI delegate at the same evaluation budget, and how much of that
surplus survives challengers built to exploit it. Six literatures bear on it. A
final section states what is and is not new.

## 1. Automated negotiation agents and ANAC

Automated negotiation has a standard toolkit. Faratin, Sierra and Jennings (1998)
define tactics that set each offer as a function of time, resources or the
opponent's behaviour. In the time-dependent family one exponent separates
*Boulware* agents, which hold firm until near the deadline, from *Conceders*. The
BOA architecture splits an agent into a Bidding strategy, an Opponent model and an
Acceptance condition; most competition agents fit it, and recombined components
beat the originals (Baarslag et al. 2014). Matos, Sierra and Jennings (1998)
evolved mixtures of tactics with a genetic algorithm and found that the best
mixture depended on the opponents.

The Automated Negotiating Agents Competition (ANAC) has run every year since 2010
(Baarslag et al. 2015). Its winners combined slow concession with some reading of
the opponent. AgentK (2010) set its target from the opponent's past offers and the
time left. HardHeaded (2011) conceded slowly along a tuned curve and used its
opponent model only to pick, among bids equally good for itself, the one best for
the opponent. Gahboninho tested whether the opponent was learning from its
concessions and exploited concessive opponents (all three: Baarslag et al. 2013).
The organisers concluded that no single strategy beats all others in all
scenarios and that "it does not pay to be too nice" (Baarslag et al. 2015); tough
agents did better and simple opponent models worked best (Jonker et al. 2017†).

The central prior result is **pool dependence**. Baarslag et al. (2013)
re-analysed the 2011 finalists as an empirical game. Gahboninho won the
qualifying round, but HardHeaded won the final, which had fewer opponents and
other scenarios. No strategy was a best reply to itself, the best-reply cycle
excluded the winner, and the non-winning Gahboninho had a 92% basin of attraction
under evolutionary dynamics: the most robust strategy need not win. Renting, Hoos
and Jonker (2020) then tuned one parameterised agent by automated algorithm
configuration. In an ANAC-style tournament it beat every past competitor, scoring
5.1% more than the next best, whereas without it the top agent led by only 0.01%.
Two design lessons follow. Margins at the top are tiny, so the primary contrast
needs uncertainty at the opponent level. And plain parameter search is a strong,
cheap competitor, so the non-AI control must be a serious search at a matched
budget, not a fixed baseline.

## 2. Bargaining theory: what a robust delegate should look like

**Mover advantage.** With complete information, infinite-horizon alternating
offers have a unique subgame-perfect equilibrium with immediate agreement, and
shares depend on patience (Rubinstein 1982). Ståhl's (1972) finite-horizon
version is solved backwards: with a hard deadline the last proposer takes almost
everything, and with a breakdown risk q after each rejection the first
proposer's share oscillates toward Rubinstein's 1/(2 − q). In E0 (20 offers,
seller first, q = 0.05) the seller's equilibrium share is about one third. The
protocol alone favours one role, so every delegate must play both.

**Unavoidable inefficiency.** When the buyer's value and the seller's cost are
private and their ranges overlap, no incentive-compatible, individually rational,
budget-balanced mechanism is always efficient (Myerson and Satterthwaite 1983).
By the revelation principle the bound holds for every bargaining protocol played
in Bayesian equilibrium. With uniform values, the linear equilibrium of
Chatterjee and Samuelson's (1983) sealed-bid double auction attains this second
best, but the same game also has far worse equilibria, including no trade at all
(Leininger, Linhart and Radner 1989). In E0 the second best is 85.2% of the
first-best surplus. So some failed deals are unavoidable, deal rate alone is a
misleading metric, and code pairs that beat the bound in self-play are out of
equilibrium and therefore exploitable. Linking many decisions can relax such
incentive constraints (Jackson and Sonnenschein 2007), one reason E0 plays one
game per match (D-003).

**Commitment and obstinacy.** Schelling (1956) recast bargaining as a contest to
commit: a party that credibly binds itself to a demand forces the other to accept
it, and delegating to an agent with tied hands is one way to bind. Observable
delegation contracts can support any Pareto-optimal outcome (Fershtman, Judd and
Kalai 1991), and incompatible commitments cause disagreement (Crawford 1982).
Abreu and Gul (2000) add a small chance of obstinate types to alternating offers;
the unique equilibrium becomes a war of attrition in which rational players
concede at a rate set by the demands and the priors. A frozen code delegate is
such a commitment type. Outside options neutralise obstinacy (Compte and Jehiel
2002), and evolution can favour obstinate demands (Ellingsen 1997). What
commitment can buy is capped. A seller who can commit and meets buyers with
private values does best by posting a take-it-or-leave-it price and holding firm
(Riley and Zeckhauser 1983), so against a best-responding opponent the optimal
posted price is the ceiling on the gains from toughness. Unverifiable claims,
by contrast, are cheap talk: every cheap-talk game has an uninformative
equilibrium, and claims that every type wants believed carry no information
(Crawford and Sobel 1982). This is why claims are off in E0 (D-003).

**The toughness social dilemma.** Toughness wins each match but destroys surplus
when both sides are tough. In E0, Boulware takes about 90% of the realised gains
against a Conceder and is the unique evolutionarily stable strategy of a
three-strategy meta-game. Yet with q = 0.05, an all-Boulware population earns
3.46 points per game against 7.11 for all-Conceder. A robust delegate must trade
the gains from toughness against breakdowns, and the right balance depends on the
opponents, which is what the project measures.

## 3. Evaluating strategies in populations

Axelrod's (1980) prisoner's-dilemma tournaments, with their ecological follow-up
(Axelrod and Hamilton 1981), made round robins a standard way to compare
strategies and exposed the caveat that scores depend on the field. Strategies
trained by search later beat more than 170 opponents in standard tournaments
(Harper et al. 2017): search can win the pool it trained on. Evolutionary
stability makes robustness precise. An evolutionarily stable strategy (ESS)
cannot be invaded by a rare mutant (Maynard Smith and Price 1973) and is
asymptotically stable under the replicator dynamics (Taylor and Jonker 1978). Yet
in the repeated prisoner's dilemma no pure strategy is an ESS (Boyd and
Lorberbaum 1987), so an absolutely "best" delegate may not exist.

Empirical game-theoretic analysis (EGTA) estimates a meta-game's payoff matrix by
simulation and analyses its equilibria (Wellman 2006; survey: Wellman, Tuyls and
Greenwald 2025). Nash averaging rates agents against the maximum-entropy Nash
equilibrium, so adding copies of an agent cannot inflate ratings, but it is built
on a zero-sum meta-game (Balduzzi et al. 2018). α-Rank ranks strategies by the
stationary distribution of an evolutionary process and also handles general-sum
games (Omidshafiei et al. 2019). Real games often look like "spinning tops", with
cycles among middling strategies (Czarnecki et al. 2020), so mid-table ranks are
unstable.

The double oracle algorithm repeatedly adds each player's best response to the
equilibrium of a restricted game (McMahan, Gordon and Blum 2003). Policy-Space
Response Oracles (PSRO) extend it to learned policies and measure how much
policies overfit to the opponents they were trained with (Lanctot et al. 2017);
JPSRO extends it to general-sum games with correlated-equilibrium meta-solvers
(Marris et al. 2021). In large games, exploitability is estimated with a learned
best response, which gives only a lower bound that depends on the oracle's
strength (Timbers et al. 2022).

**General-sum bargaining needs extra care.** A best response maximises the
challenger's own surplus, which is not the same as minimising the delegate's; the
two coincide only in zero-sum games. A delegate that never trades cannot be
exploited but earns nothing, and no-trade profiles can be equilibria (Section 2).
Exploitability is therefore meaningful only next to level metrics. D-002 defines
it from the user's side, X(d) = U(d; held-out) − S_adv(d), reports it with the
levels and the oracle's budget, and treats it as a lower bound.

## 4. AI systems that write code under selection

LLM-guided program search pairs a language model that proposes programs with an
automatic evaluator. FunSearch found new cap-set constructions and bin-packing
heuristics this way (Romera-Paredes et al. 2024), and AlphaEvolve turned the loop
into a general evolutionary coding agent (Novikov et al. 2025, white-paper
preprint). In our project the evaluator is a tournament whose population keeps
changing.

That step has been taken in adversarial games, all in 2025–2026 work.
Code-Space Response Oracles (CSRO) make an LLM the best-response oracle inside
PSRO, writing each policy as code. In repeated rock-paper-scissors and Leduc
poker, both two-player zero-sum, the policies were scored against 43 hand-written
competition bots and a CFR+ strategy, with performance competitive with the
baselines (Hennes et al. 2026, AAMAS extended abstract). Digital Red Queen has an
LLM evolve a sequence of Core War programs, each meant to beat all its
predecessors; the programs grew more general against held-out human-written
ones, and independent runs converged in behaviour (Kumar et al. 2026,
preprint†). FAMOU co-evolves LLM-written code with its own opponent pool in a
capture-the-flag game and reports a 61.7% win rate against unseen opponents (Li
et al. 2026, preprint†). In CodeClash, coding agents edit codebases between
tournament rounds in six competitive arenas, and top models lost every round to
expert human-written bots (Yang et al. 2026). Related loops co-evolve LLM-written
programs against instance or environment generators, framed as two-player
zero-sum games (Ke et al. 2026; Sygkounas et al. 2026; both preprints†).

General-sum and negotiation work is thinner. Willis et al. (2025, preprint) had
LLMs describe iterated prisoner's-dilemma strategies, converted them to Python,
and ran Moran-process dynamics; each model's biases changed whether aggressive or
cooperative strategies prevailed. Sistla and Kleiman-Weiner (2025†) study
open-source games, where LLMs submit programs instead of moves, and Li and Wang
(2026, workshop†) run an evolutionary tournament in which an LLM writes Python
policies refined against a Hall of Fame. Closest in domain, Gemp et al. (2024,
preprint) used an LLM as the approximate best-response oracle in PSRO, proposing
natural-language instructions for fruit trading, meeting scheduling and debate.
OASE has LLM agents revise natural-language "skills" under co-evolving opponents
in first-price auctions and private-cost Cournot competition (Zhang et al. 2026,
preprint). Neither of the last two produces frozen code, tests held-out
opponents, or studies bilateral price bargaining.

Comparisons between evolutionary searches are fragile: method rankings change
with how a fixed budget is split between seeds and iterations (Oved et al. 2026,
preprint†). This supports a matched-budget, multi-seed non-AI control and
treating the single AI run as a case study (D-002).

## 5. LLM negotiators and AI delegates

Most of this literature is in 2025–2026 preprints. In a competition of more than
180,000 negotiations between prompt-designed LLM agents, warmth was consistently
linked to better outcomes, dominance helped claim value, and AI-specific tactics
such as prompt injection appeared (Vaccaro et al. 2025, preprint†). Warmth
winning reverses the ANAC lesson that toughness pays, which again points to
dependence on the opponent population. Separating strategy from language helps.
LLM buyers did poorly on real product prices, and a deterministic offer generator
paired with an LLM that only wrote the messages raised the buyer's deal rate from
26.7% to 88.9% (Xia et al. 2024). Bergemann et al. (2026, preprint†) also
separate binding offers from free text, in bilateral trade with private
information: strong LLM strategies price-discriminated through sequential offers,
and fine-tuning roughly doubled surplus share but lowered deal rates.

For delegation, agent-to-agent deal-making is "inherently imbalanced": agents
achieve very different deals for their users and sometimes overspend or accept
unreasonable deals (Zhu et al. 2025, preprint†). In a simulated marketplace
every model showed a strong first-proposal bias (Bansal et al. 2025, preprint),
and LLMs made cautious offers while Bayesian agents extracted more surplus but
were rejected more often (Qian et al. 2025, preprint). A tournament of rule-based,
search, optimisation, imitation-learning, reinforcement-learning and LLM
negotiators in a freight market found no architecture leading in every condition
and role. One learned agent's match rate fell from 62% to 16% when the scarce
side flipped, and nine LLMs lost to the two strongest engines in 32 of 36
comparisons (de Avila-Armenta et al. 2026, preprint†). This is the closest prior
work in evaluation style, but none of its agents is AI-designed and no
challenger is built against them.

LLM negotiators are also exploitable. In an empirical meta-game of LLM
bargaining, a rigid "Tough" heuristic exposed weaknesses in some models
(Smithline et al. 2025, workshop†). LLM negotiators over-concede and follow
anchors under strategic pressure (Dakhmouche 2026, workshop†). An opponent
trained only to maximise its own profit consistently exploited agents that
looked strong against static baselines, and discovered anchoring and deceptive
commitments unprompted (Wang et al. 2026, preprint†). That profit-driven
challenger is the consumer-centric exploitability test of D-002, applied there to
LLM agents rather than frozen code.
