# Agentic Negotiation Research

AI research agents discover haggling strategies for **AI delegates** (software
that negotiates a price on a person's behalf) through agent-vs-agent
co-evolution tournaments. Strategies are code; their moves are rendered as
natural-language haggling for the demo.

**Status:** under construction. See `research/progress.md` (CURRENT STATE) for
where the project stands, `research/plan.md` for the plan, and
`research/decisions.md` for the decisions.

## Setup

```bash
pip install -r requirements.txt && pip install -e .
python -m pytest -q
```

## Commands

```bash
python -m pytest -q                      # all tests, incl. the N=20,000 regression tests (~20 s)
python -m pytest -q -m "not slow"        # skip the long Monte Carlo regression tests
python -m negotiation.tournament --demo  # baseline meta-game on E0 (q=0.05); --help for options
python scripts/bench_engine.py           # engine speed (seconds per pairing)
```

## Package (`src/negotiation/`)

- `core.py`: the game and the strategy contract (observations, actions, firewall rules).
- `engine.py`: `play_matches`, the vectorized lockstep engine (common random numbers, validation, IR counting, traces).
- `strategy_utils.py`: helpers for strategy authors and the per-game `ScalarStrategy` adapter.
- `baselines.py`: Faratin time-dependent tactics (Boulware/Linear/Conceder), hardliner, split-the-difference, tit-for-tat, naive acceptor, truthful conceder, bluffers, credulous receiver; `baseline_specs()`.
- `parametric.py`: `ParametricDelegate`, a 16-parameter BOA-style family with a unit-cube `decode` for automated search.
- `theory.py`: first-best, Myerson–Satterthwaite second-best (exact LP), Chatterjee–Samuelson, Ståhl shares.
- `tournament.py`: `round_robin` (CRN, match-level standard errors, JSON) and replicator dynamics.
