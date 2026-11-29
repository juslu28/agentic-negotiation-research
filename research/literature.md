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
