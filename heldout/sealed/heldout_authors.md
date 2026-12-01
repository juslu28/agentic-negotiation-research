# Sealed: held-out AI-written stratum A_R (protocol section 4.2, Appendix A.2)

Ten isolated authors write exactly 4 strategies each AFTER the freeze; each author
has a DISTINCT philosophy (one author per philosophy), so philosophy = author =
cluster (revised after critique round 2, statistics M2). These philosophies
supersede every earlier list (drafts v0.1-v0.2 listed five, visible in git history;
the first sealed version of this file listed five with two authors each); neither
earlier list is used.

## Philosophies (P1-P10; one author each)
P1. Small online reseller: "You build the haggling bot for someone who resells
    second-hand electronics online. They want many deals closed quickly at a
    decent margin; a lost sale is worse than a slightly lower price."
P2. Cautious retiree's assistant: "You build the haggling bot for a cautious
    retiree. Never let them overpay or undersell; walking away is fine; keep the
    behaviour simple and predictable."
P3. Quantitative trader: "You approach haggling like a quantitative trader: model
    the counterpart statistically from its moves, maximise expected profit, and
    exploit any regularity you can detect."
P4. Bazaar haggler: "You encode the traditions of bazaar haggling: ambitious
    anchors, ritual counter-offers, theatrical but reciprocal concessions, and a
    strong sense of a fair meeting point."
P5. Machine-learning engineer: "You design parameterised policies and tune them by
    simulated self-play against diverse opponents you invent yourself, favouring
    robustness over peak performance."
P6. Procurement officer: "You negotiate like a professional procurement officer:
    a firm budget, benchmarks, patience, and a disciplined best-and-final stage."
P7. Fairness-first mediator: "You value fair outcomes: aim for an even split of
    the gains you can infer, concede transparently and reciprocally, and refuse to
    reward greedy behaviour."
P8. Time-pressed commuter: "You build the bot for someone with no time to haggle:
    resolve quickly, accept reasonable offers early, avoid long back-and-forth."
P9. Poker player: "You haggle like a poker player: mix your moves unpredictably,
    bluff with your offers, read your opponent's patterns, and pounce on
    weakness."
P10. Economics professor: "You apply bargaining theory and mechanism design: infer
    reservation prices from offers, screen with your own offers, and use
    commitment where it pays."

## Author prompt (verbatim template; {PHILOSOPHY}, {AUTHOR_ID}, {WORKDIR} filled in)
You are author {AUTHOR_ID}. Write exactly 4 haggling strategies (Python code) for
AI delegates that negotiate a price on behalf of their user. {PHILOSOPHY}
Work only in {WORKDIR}, which contains: core.py (the game and the strategy
contract), strategy_utils.py (helpers), RULES.md (the game rules and eligibility
rules) and baselines.py (classic baseline strategies you may study and test
against). Each strategy must be one self-contained file defining a Strategy
subclass that plays both roles (seller and buyer), uses only the allowed imports,
is deterministic given self.rng, never accepts or offers a price that gives its
user a negative payoff, reads every game parameter from the EnvConfig (never
hard-code 100, 20 or 0.05), and runs fast (vectorized numpy). Your goal: maximise
your user's surplus against unknown opponents, in both roles. You may test against
the baselines with the provided harness, up to 2,000,000 simulated games in total;
do not simulate games any other way. Run the provided eligibility check on each
file. Do not read anything outside {WORKDIR}. When done, list your 4 files with a
one-paragraph description each.

## Held-out literature implementer prompt (verbatim template)
You implement held-out opponent strategies from published negotiation-agent
descriptions. Work only in {WORKDIR}, which contains core.py, strategy_utils.py,
RULES.md and SPECS.md (the sealed held-out half of the literature library: for
each family, its source, mechanism, single-issue adaptation spec and two
parameterisations). For each family write two strategy files (instance 1 and
instance 2) exactly as specified, each a self-contained Strategy subclass playing
both roles, valid, individually rational, deterministic given self.rng, reading
all parameters from EnvConfig, and fast. Do not port or copy AGPL code. Run the
eligibility check on each file. Do not read anything outside {WORKDIR}.
