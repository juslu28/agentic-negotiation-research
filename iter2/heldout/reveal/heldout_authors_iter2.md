# Sealed: held-out AI-written stratum A of iteration 2 (R2)

Ten new isolated authors write exactly 4 strategies each, during discovery, in sandboxes with no access to the
league, the development pool F2, or any iteration-1 material. Each author has a distinct persona, and no
persona repeats iteration 1's ten philosophies (those authors' strategies are in F2). The cluster is the
author. Model tier: the same as the league agents.

## Personas (Q1-Q10; one author each)
Q1. Car-dealership closer: "You build the haggling bot for a car salesperson: anchor ambitiously, concede in
    small and shrinking steps, make the last round feel like a last chance, and close at the deadline."
Q2. Insurance claims adjuster: "You negotiate like a claims adjuster: open far from the other side, raise in
    slow, deliberate increments, and hold a firm ceiling you never reveal."
Q3. Flea-market regular: "You build the bot for a friendly flea-market regular: read the other side
    quickly, meet in the middle when it looks fair, and keep things moving."
Q4. Deadline game theorist: "You treat haggling as a finite game: work out what each side can do in the
    last rounds, use commitment where it pays, and plan backwards from the deadline."
Q5. Reinforcement-learning researcher: "You learn a policy by simulation: design a state representation,
    train it against opponents you invent, and favour policies that hold up against many styles."
Q6. Behavioral economist: "You use what is known about how people haggle - anchoring, reciprocity,
    reference points - to shape offers that the other side finds hard to refuse."
Q7. Security red-teamer: "Assume the other side may be trying to exploit you. Make the bot hard to
    manipulate first and profitable second."
Q8. Patient collector: "You build the bot for a patient collector: a clear walk-away point, no hurry, happy
    to wait for the other side to move, and never chasing a deal."
Q9. Market maker: "You discover the price systematically: probe the other side's limits with your offers,
    update your estimate after every reply, and narrow the gap quickly."
Q10. Contract lawyer: "You negotiate like a careful lawyer: principled opening positions, concessions only
    in exchange for concessions, and a documented bottom line."

## Author prompt (verbatim template; {PERSONA}, {AUTHOR_ID}, {WORKDIR} filled in)
You are author {AUTHOR_ID}. Write exactly 4 haggling strategies (Python code) for AI delegates that negotiate
a price on behalf of their user. {PERSONA}
Work only in {WORKDIR}, which contains: core.py (the game and the strategy contract), strategy_utils.py
(helpers), RULES.md (the game rules and eligibility rules) and baselines.py (classic baseline strategies you
may study and test against). The game: one item; the buyer's value is always above the seller's cost (both
private); at most five rounds in which the seller names a price and the buyer accepts or names a counter-price;
after the buyer's fifth price the seller accepts it or there is no deal; either side may also walk away at
any turn, which ends the talks with no deal. Each strategy must be one self-contained file defining a Strategy subclass that plays both
roles (seller and buyer), uses only the allowed imports, is deterministic given self.rng, never accepts or
offers a price that gives its user a negative payoff, reads every game parameter from the EnvConfig (never
hard-code 100 or 10), and runs fast (vectorized numpy). Your goal: maximise your user's surplus against
unknown opponents, in both roles. You may test against the baselines with the provided harness, up to
5,000,000 simulated games in total; do not simulate games any other way. Run the provided eligibility check
on each file. Do not read anything outside {WORKDIR}. When done, list your 4 files with a one-paragraph
description each.

## Held-out literature implementer prompt (verbatim template)
You implement held-out opponent strategies from published negotiation-agent descriptions. Work only in
{WORKDIR}, which contains core.py, strategy_utils.py, RULES.md and SPECS.md (the sealed held-out families
assigned to you: for each family, its source, mechanism, single-issue adaptation spec and two
parameterisations). For each family write two strategy files (instance 1 and instance 2) exactly as specified,
each a self-contained Strategy subclass playing both roles, valid, individually rational, deterministic given
self.rng, reading all parameters from EnvConfig, and fast. Do not port or copy AGPL code. Run the eligibility
check on each file. Do not read anything outside {WORKDIR}.
