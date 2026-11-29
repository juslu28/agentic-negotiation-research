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
python -m negotiation.firewall my_strategy.py [--class Name]   # eligibility checks (firewall)
python -m negotiation.harness status ledger.jsonl              # dev-evaluation budget and ledger health
```

Discovery workers: see `docs/infrastructure.md` (firewall rules, dev harness,
meta-game tools).

## Package (`src/negotiation/`)

- `core.py`: the game and the strategy contract (observations, actions, firewall rules).
- `engine.py`: `play_matches`, the vectorized lockstep engine (common random numbers, validation, IR counting, traces).
- `strategy_utils.py`: helpers for strategy authors and the per-game `ScalarStrategy` adapter.
- `baselines.py`: Faratin time-dependent tactics (Boulware/Linear/Conceder), hardliner, split-the-difference, tit-for-tat, naive acceptor, truthful conceder, bluffers, credulous receiver; `baseline_specs()`.
- `parametric.py`: `ParametricDelegate`, a 26-parameter BOA-style family with a unit-cube `decode` for automated search; it nests the time-dependent tactics and the four theory delegates (`THEORY_PARAMS`).
- `theory.py`: first-best, Myerson–Satterthwaite second-best (exact LP), Chatterjee–Samuelson, Ståhl shares.
- `theory_delegates.py`: theory-derived delegates D (last-offer take-it-or-leave-it), PP (optimal posted price), CSB (C-S-shaded Boulware), AGD (Abreu–Gul obstinacy detector); `theory_specs()`, `never_trade_spec()`.
- `literature/`: the development half of the literature library (`research/literature_library.md`), one single-file strategy per family; `literature_dev_specs(instance=1)`.
- `exact.py`: exact expectations of deterministic strategies over the type grids (`exact_play`, `exact_metagame`).
- `exploiters.py`: oracle positive controls: white-box exploiters (`TimeDependentExploiter`, `CodeAwareTIOLI`) and an exact best response for small T.
- `theory_benchmark.py`: generates `research/theory_tables.md` (`python -m negotiation.theory_benchmark --out research/theory_tables.md`, about 75 s).
- `tournament.py`: `round_robin` (CRN, match-level standard errors, JSON) and replicator dynamics.
- `metagame.py`: meta-game analysis: exploitability, replicator dynamics and basins, alpha-Rank, Nash averaging (max-entropy Nash, rating bounds), symmetric Nash equilibria, ESS and invasion barriers, bootstrap.
- `firewall.py`: eligibility checks for strategy files: AST source scan, opponent-value replay test, determinism, clean-subprocess check, validity/IR, speed.
- `harness.py`: `DevHarness`, budgeted development evaluations with a per-worker JSONL ledger, cached exact repeats, crash safety, and an engine fingerprint.
- `data/`: CraigslistBargain download checks, the post-level DEV/HELDOUT split, the text-free loader, and the human-model fits (`fit_human.py`).
- `opponents/human.py`: `HumanCalibrated`, the human-calibrated opponent model; `profile_specs()`.
- `render_templates.json`: our own move-to-text templates for the demo.

## Data (CraigslistBargain) and human-calibrated opponents

The raw data is never committed (no license). Details are in `research/data_audit.md`.

```bash
python scripts/download_craigslist.py            # download or verify against data/checksums/
python -m negotiation.data.split --check         # verify the committed DEV/HELDOUT post split
python -m negotiation.data.fit_human --claims --cv   # refit DEV profiles, claim rates, grouped CV
python scripts/human_variants_table.py           # mapping variants A/B vs the 13 baselines (claims off)
```

`negotiation.opponents.human.profile_specs(variant="A")` returns the 12 DEV
human-calibrated profiles as `StrategySpec`s. `variant="B"` gives the same 12
under the alternative value mapping (cost-anchored seller opening, capped late
walking). HELDOUT data and profiles stay locked until
`freeze/manifest.json` exists.
