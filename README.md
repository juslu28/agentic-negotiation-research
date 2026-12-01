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
# discovery infrastructure (production seeds: --seeds PATH or $NEGOTIATION_SEEDS; never committed)
python -m negotiation.seeds --new /outside/git/seeds.json      # fresh seed file from OS entropy
python -m negotiation.arena run --arm ai --generation 3 --registry reg.json   # one arena generation
python -m negotiation.arena show arena/ai/gen_03                # its leaderboard
python -m negotiation.control --print-schedule --ai-ledger w1=workers/w1/ledger.jsonl ...  # matched budgets
python -m negotiation.control --seed 1 --run-to G --schedule-file control/schedule.json    # control arm
python -m negotiation.tuning --family static|adaptive           # tuned baselines (classes b, c)
python -m negotiation.selection --ai-final-gen G-1 --control-final-gen G-1                 # A*, C*, ranking set
# final evaluation (protocol 8 step 8; formats in docs/final_evaluation.md)
python scripts/final.py dry-run                  # mock R from F, TEST seeds, small n, tmp/final_dry; never commits
python scripts/final.py manifest1 | manifest2 | verify    # coordinator: freeze/manifest.json, freeze/manifest2.json
python scripts/final.py run [--resume --reason TEXT]       # PRODUCTION, runs once (guarded; commits + pushes stages)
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
- `discovery_config.py`: every constant and hyperparameter of discovery, the control arm and tuning (S weights 2/3 L_F + 1/3 H_F, n's, budgets, stopping rule, CMA-ES defaults, sensitivity configs); `seeds.py`: production seeds from a runtime JSON file.
- `pools.py`: the development pool F with strata and fingerprint, the probe battery and `behavior_hash` (behavioral identity, leave-self-out).
- `arena.py`: one arena generation (S, A, kin, leader, beaten check on a fresh re-scoring, stopping rule, LOO ranks, meta-game views, traces; refuses to overwrite).
- `ledgered.py`: `TrustedHarness` (parametric candidates, parallel opponents, entry tags) and `exact_evaluate` (exact evaluations through a ledger, charged as n = 10,000 per opponent per role).
- `final.py` + `scripts/final.py`: the guarded final evaluation (manifests, started marker, six stages, resume, dry runs); `analysis.py`: the statistics of protocol section 10 (stratified cluster-level t with Satterthwaite df, decision partition, Holm, method level, bootstrap, Dirichlet, Delta_clean, carried-by flags, power and skew projections).
- `cmaes.py`: numpy CMA-ES with random search; `control.py`: the matched-budget control arm; `tuning.py` + `comparators/relative_tft.py`: tuned baselines; `selection.py`: protocol 7; `oracle_hook.py`: adapter for `negotiation.oracle.dev_challenger`.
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

## Held-out pool R (coordinator, after Manifest 1; protocol 4.2 and 8 steps 6-7)

```bash
python scripts/coordinator/setup_heldout.py reveal          # verify sealed files (protocol 13), copy to heldout/sealed/
python scripts/coordinator/setup_heldout.py authors         # 10 isolated author kits + verbatim prompts
python scripts/coordinator/setup_heldout.py implementers    # 8 held-out literature implementer kits + prompts
python scripts/coordinator/setup_heldout.py hr_fit --seeds PATH   # HELDOUT fits of H_R (A, B, K)
python scripts/coordinator/setup_heldout.py collect [--final]     # eligibility, heldout/manifest_r.json
python scripts/coordinator/setup_heldout.py audit --transcripts agents.json   # post-freeze transcript audit
python scripts/coordinator/setup_heldout.py manifest2       # freeze/manifest2.json
```

Formats, the author kit and how each H_R member becomes a `StrategySpec` are
documented in the script's docstring. Tests use fake sealed inputs
(`tests/fixtures/heldout_fake/`).

## Demo site

Static site in `app/` (vanilla JS, same-origin only; Vercel serves it via `vercel.json`).

```bash
PYTHONPATH=src python scripts/site/build_data.py        # rebuild app/data/*.json from committed files
python -m http.server -d app 8000                       # view it
node scripts/site/smoke_test.mjs --shot /tmp/site.png   # Playwright smoke test (console must be clean)
python -m pytest -q tests/test_site_data.py tests/test_vercel_config.py
```

The final-results panel shows "pending" until `final/results.json` is committed; then rebuild the data.
