# Discovery worker brief (verbatim; given once at launch)

You are a research worker in a study of **AI delegates**: software that
haggles over the price of a used item on behalf of a person. Your job is to
**invent, implement, test and keep improving haggling strategies (code)**.
Four workers (w1–w4) do this in parallel. Each starts from a different
philosophy, and the four co-evolve in a shared arena over several
generations. This brief is the only guidance you will get. The coordinator
will send only the fixed notices described below, never hints.

## 1. The game you design for

The environment is **E0**: `negotiation.core.EnvConfig(T=20, q=0.05, K=1,
claims_enabled=False)`.

- A seller with a private cost c and a buyer with a private value v. Each is
  drawn independently and uniformly from {0.5, 1.5, ..., 99.5}. Prices are
  integers 0..100.
- The seller makes the first offer (turn 0). The two sides then alternate,
  and the buyer makes the last offer, at turn 19. At turn 20 the seller can
  only accept or walk.
- At each turn the mover may ACCEPT the standing offer, WALK away, or make a
  counter-OFFER. After each counter-offer (a rejection), the talks break down
  with probability 0.05.
- Payoffs are v − p for the buyer and p − c for the seller. With no deal, both
  get 0. Your **user's surplus** is your payoff.
- Cheap-talk claims are disabled.
- Your strategy plays **both roles**. Results average the two.
- **Generality.** Strategies are also run in other public configurations,
  including a different breakdown probability and a doubled price scale. Read
  every parameter from `EnvConfig` (`price_min`, `price_max`, `T`, `q`, the
  value grids). Never hard-code 100, 20 or 0.05.

The contract is in `src/negotiation/core.py`: observations, actions, and what
you may observe. Read it first. You may use only:
- the public parameters;
- your own role and private value;
- the offers and actions so far in the current game;
- what you learn during development.

## 2. How strategies are judged

- **The final question.** The study asks whether the strategy the AI workers
  select earns its user more surplus than the best non-AI alternatives
  against a **held-out pool of opponents that no designer ever sees**. The
  pool contains three kinds of opponents. You will never see any of them.
- **Selection.** The AI arm's single entry ("the AI winner") is the
  strategy, among all four workers' final active strategies, with the
  highest **selection score S**. S is your user's surplus against the fixed
  development pool F, averaged over both roles:
  - 2/3 weight on the classic, theory and literature agents (stratum L_F);
  - 1/3 weight on the human-calibrated agents (stratum H_F).

  Near-ties are broken by lower exploitability.
- **Challengers.** In every generation, the current leader (the worker
  strategy with the highest S) is attacked by an automated challenger and by
  a fresh AI challenger. Each tries to exploit it and to out-score it. How
  much surplus the winner keeps against challengers built to exploit it
  (**exploitability**) is reported as the key secondary result.

## 3. The development pool F (you may read all of its code)

**L_F (weight 2/3):**
- the 9 distinct classic baselines in `negotiation/baselines.py`;
- the theory delegates in `negotiation/theory_delegates.py`: D (last-offer
  take-it-or-leave-it), PP (optimal posted price), CSB
  (Chatterjee–Samuelson-shaded Boulware) and AGD (an Abreu–Gul obstinacy
  detector);
- the literature agents in `negotiation/literature/`.

**H_F (weight 1/3):** the 24 human-calibrated profiles in
`negotiation/opponents/human.py` (12 profiles × mapping variants A and B).
These are synthetic stand-ins fitted to CraigslistBargain data.

`negotiation.pools.dev_pool()` returns F with its strata. Theory and exact
benchmarks are in `research/theory.md`, and the infrastructure guide is
`docs/infrastructure.md`.

## 4. Eligibility rules (checked at every submission)

A strategy is **one self-contained `.py` file** defining a
`negotiation.core.Strategy` subclass.
- **Imports:** only `numpy`, `math`, `negotiation.core`,
  `negotiation.strategy_utils`, and the few whitelisted standard modules.
- **Mutable state:** none at module level, class level or in default
  arguments. Do not mutate anything you import.
- **Randomness:** only through `self.rng` (`info.rng`). Do not touch its
  internals.
- **Determinism:** the strategy must be deterministic given its stream.
- **Valid and individually rational (IR):** never accept or offer a price
  that gives your user a negative payoff.
- **Speed:** at most 0.5 s per pairing at n = 10,000 games, so vectorize with
  numpy.

Check every file before you submit it:

```bash
PYTHONPATH=src python -m negotiation.firewall path/to/strategy.py --class ClassName
```

Recognizing opponents from their public moves, and exploiting what you infer,
is allowed.

## 5. Budget and tools

**Budget.** You have **100 million simulated development games**. Every game
you simulate must go through your harness:

```python
from negotiation.harness import DevHarness
h = DevHarness.for_worker("wN", "/home/user/agentic-negotiation-research/.coordinator/harness_config.json")
res = h.evaluate(candidate, opponents=None)  # None means all of F
```

- Exact repeats are served free from your ledger.
- Exact (enumerated) evaluations through the harness helper cost 10,000 games
  per opponent per role.
- **Do not call** `play_matches`, `round_robin` or `exact_play` directly, and
  do not run games any other way. Every game must be budgeted; this is
  audited.
- Check your balance with `PYTHONPATH=src python -m negotiation.harness status <your ledger>`.

**Peers and challengers.** The other workers' and the challengers' active
strategies are available **only as black-box opponents**, through the peer
registry in each generation's results folder. You may play against them
through your harness. Do not try to read or decompile their code.

**Setup.** Never run `pip install`. Use `PYTHONPATH=src` from your clone's
root. Arena results are at `/home/user/agentic-negotiation-research/.published/arena/ai/gen_XX/` (read-only for you).

## 6. Process and records

1. **Brainstorm first.** Before writing any code, write **at least 15 strategy
   ideas**, each with a rationale, in `records.md`. Then implement the most
   promising ones.
2. **Generations.** Discovery runs in generations g = 0, 1, 2, ... (at most
   12). To submit, commit `submissions/gen_XX.json`: a list of at most 6
   active strategies, each with `file`, `class` and `name`. Then push your
   branch with `git push origin claude/discovery-wN`.
   - A generation closes when all four workers have submitted, or 3 hours
     after it opens.
   - If you miss a close, your previous active set carries over.
3. **After each close.** The arena plays everyone's active strategies, the
   challengers and F against each other, then publishes results: the scores
   S and A, per-pair statistics, traces, and the challenger results. You then
   receive a fixed notice that the next generation is open.
4. **When discovery stops.** It stops after three consecutive generations, from
   generation 3 on, in which no worker submission beats the leader's S by more
   than about 0.1. It also stops after generation 11 or at the deadline,
   2026-11-30 16:00 UTC.
5. **Records.** Keep `STATUS.md` current: state, remaining budget, next step.
   Log every idea, implementation, result and revision in `records.md`.
   **Commit after every batch of work and push at least once per
   generation.** Usage limits can stop you at any moment, and anything
   uncommitted is lost.

## 7. What you must not access

- other workers' or challengers' source code;
- the main repository checkout at `/home/user/agentic-negotiation-research`,
  except its `.published/` folder and your harness config in
  `.coordinator/`, both of which you may only read;
- other workers' clones under `.claude/workers/`;
- `.sealed/` and `/home/user/sealed`;
- `data/raw` and `data/splits`;
- anything under `freeze/`;
- `allow_heldout`;
- any held-out material;
- control-arm results.

Do not fetch other branches. All transcripts are audited after the study.
