# Research plan — Agentic Negotiation Research

## Goal

Use AI research agents to discover negotiation strategies for **AI delegates**:
software agents that negotiate on a person's behalf in a common, everyday
setting (for example, haggling over the price of a used item). Strategies are
discovered through **agent-vs-agent tournaments**: research agents design
strategies, the strategies play each other, and the agents revise in response.
This repeats until a strategy stays on top against new challengers.

The project focuses on **one** research question, chosen after a scoping review
(stage 1) and recorded in `decisions.md`. Everything else serves that question.

## Constraints

- **Budget: $0.** No paid APIs, no paid compute, no live LLM calls inside
  simulations.
- **Strategies are code.** Natural-language negotiation appears only as:
  - a mapping from code-level moves (offers, dialogue acts) to text;
  - a small, clearly labeled set of transcripts written by in-session agents for
    the demo.
- **Human-data grounding** comes from public datasets where licenses allow.
- **Pre-specification and freeze.** The protocol is fixed in the repository
  before discovery, and the final evaluation runs once on held-out opponents.
  Final test outcomes are kept from strategy-development workers.

## Stages

0. **Skeleton:** plan, progress log, decisions, tests, CI-free reproducibility.
1. **Scoping review, run in parallel:**
   - (a) the automated-negotiation and LLM-negotiation literature;
   - (b) the game theory of bargaining, cheap talk, commitment, and evolutionary
     or tournament evaluation;
   - (c) public datasets and platforms.
2. **Question selection.** Candidate questions are scored on importance, how
   little they are studied, whether they can be done at $0, and how well they
   demo. An independent critique follows, then the choice is recorded in
   `decisions.md`.
3. **Theory benchmark** for the chosen question: equilibrium predictions and a
   worked example.
4. **Data audit and opponent models** fitted to human data (where possible),
   with grouped validation.
5. **Protocol (pre-specified):**
   - the environment and payoff;
   - the primary metric;
   - the tournament design;
   - the held-out opponent pool;
   - the selection rule;
   - the analysis and uncertainty methods;
   - stopping rules for discovery.

   Independent reviewers check the protocol at least twice before it is fixed.
6. **Simulator and baselines:**
   - the negotiation engine;
   - strategy interface and information firewall;
   - classic baselines from the literature;
   - tests.
7. **Discovery: the core of the project.** Several research workers brainstorm
   many strategies, implement them, and play round-robin and evolutionary
   tournaments against everyone's strategies. They revise over many generations,
   with exploitability checks: a fresh "challenger" round tries to beat the
   leader. Controls: random or automated search over a parameterized strategy
   family, and a time-matched baseline-tuning effort.
8. **Freeze and final evaluation:**
   - a single run against held-out opponents (human-calibrated models, unseen
     AI strategies, stress tests);
   - population-level evaluation (meta-game and Nash averaging, plus
     evolutionary dynamics).
9. **Demo website:** natural-language negotiations rendered from the strategies,
   plus the statistics and the experimental process.
10. **Paper** (source and PDF), a plain-language overview, and a final audit.

## Checkpoints

After each stage:
1. commit and push;
2. update `research/progress.md`, whose CURRENT STATE section is the resume
   point;
3. record important choices in `research/decisions.md`.

When a usage limit hits: stop at a safe point, commit everything, write exact
next steps, and resume after the reset.
