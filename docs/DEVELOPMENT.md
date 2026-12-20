# Developer guide

This page is the technical reference: setup, commands, the package layout, how the outputs are regenerated,
and the procedures used to run each iteration.
Sections are labeled by iteration: the second iteration (game E2, under `iter2/`) is the published study; the
first (game E0, in the top-level `final/`, `freeze/` and related folders) is kept for the record.
For what the project is and what it found, start with the [README](../README.md). All paths are relative to
the repository root.

Two rules matter before anything else:

- Never run `scripts/final2.py run` or `scripts/final.py run`. Each final evaluation was run once by design and
  the scripts refuse to run again. Use the `verify` commands below to check the stored results.
- The folders `final/`, `freeze/`, `heldout/`, `selection/`, `control/`, `arena/`, `tuning/`, `t9/` and `data/`
  (first iteration) and `iter2/final2/`, `iter2/freeze/`, `iter2/heldout/`, `iter2/selection/`, `iter2/control/`,
  `iter2/league/`, `iter2/pools/` (second iteration) are the frozen record of the experiments. Do not edit them.
  Every file in `src/negotiation/` and `iter2/pools/`, and `pyproject.toml`, `requirements.txt` and
  `requirements-lock.txt`, is hashed in a freeze manifest, so editing any of them makes `verify` fail.

## Setup

Python 3.11 or later (the results were produced with Python 3.13.18 and numpy 2.5.3).

```bash
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements-lock.txt && pip install -e .   # exact versions of the final evaluation
```

`requirements-lock.txt`, `requirements.txt` and `pyproject.toml` are hashed in Manifest 1 of both iterations
and are kept as frozen. One pin there,
`pillow==13.0.0.post1`, is no longer on the package index. If pip cannot find it, install the lock with
that line changed to `pillow==13.0.0`; pillow is used only for figures. `pip install -r requirements.txt`
also works but installs newer versions (for example numpy 2.5.5).

## Second iteration: regenerate the outputs

Regenerate iteration 2's outputs (committed files only):

```bash
python scripts/final2.py verify --seeds iter2/freeze/seeds_revealed.json   # both manifests and the stage files
PYTHONPATH=src python scripts/iter2/final_analysis.py   # iter2/analysis/final_report.* and report/figures/v2/final_*
PYTHONPATH=src python scripts/iter2/league_report.py    # iter2/analysis/league_report.* and report/figures/v2/league_*
PYTHONPATH=src python scripts/iter2/sense_check.py      # iter2/analysis/sense_check.json (small simulations, public
                                                        # seed); sense_check.md is written by hand
PYTHONPATH=src python scripts/site/build_hagglelab.py   # app/data/hagglelab.json and report/strategies_v2.md
bash report/build_v2.sh                                 # report_v2.pdf and overview_v2.pdf
```

The scripts in `scripts/iter2/` take no options and rewrite their outputs. Never run `scripts/final2.py run`
(it refuses when results exist). Procedure and formats: `docs/final2_evaluation.md`.

## First iteration: status and verification

**Status:** the one-time final evaluation is complete. All six stages, `final/results.json` and
`final/summary.md` were committed on 2026-12-02 at 15:48 UTC, and `python scripts/verify_final.py --seeds
PATH` checks them. Headline: Δ = 0.647 price points (95% CI 0.192 to 1.101), "Superior"; Δ_clean 0.715
(0.065 to 1.364); exploitability and X_200 are descriptive (first-iteration paper, `report/report.md` section 7.5). See
`research/progress.md` (CURRENT STATE) for where the project stands, `research/protocol.md` for the
pre-specified protocol and its deviations (section 13), `research/decisions.md` for the decisions and
`research/final_audit.md` for the audit of the final evaluation. The paper is `report/report.pdf`, the
plain-language overview `report/overview.pdf`.

Iteration 2 extended eight source files hashed in Manifest 1 (`core.py`, `engine.py`, `exact.py`, `harness.py`,
`oracle.py`, `parametric.py`, `literature/aspiration_adaptation.py`, `literature/gahboninho.py`; iteration 1's
behavior is unchanged, D-011), so verify iteration 1 from its own commit:
`git worktree add ../iter1 bdb3f24 && cd ../iter1 && PYTHONPATH=src python scripts/verify_final.py`
(65 Manifest 1 files with the final.py amendment, 77 Manifest 2 files, 6 stage files). At HEAD,
`verify_final.py` reports a mismatch for `core.py`.

## Commands (tests; the first iteration's discovery and final evaluation)

```bash
python -m pytest -q -m "not slow"        # about 980 tests; run file by file (tests/test_oracle.py alone takes over 20 min)
python -m pytest -q                      # also the 13 slow Monte Carlo regression tests (4 processes)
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
                                                 # verify needs the sealed seed file (--seeds PATH or $NEGOTIATION_SEEDS),
                                                 # which is not in the repository; see the note below on amendments
python scripts/final.py run [--resume --deviation LABEL --reason TEXT]   # PRODUCTION, runs once (guarded)
python scripts/verify_final.py [--seeds PATH]    # both manifests with final/amendments.json applied, and the
                                                 # stage files against final/results.json; without the sealed
                                                 # seed file, everything but the seed digest is checked
```

Discovery workers: see `docs/infrastructure.md` (firewall rules, dev harness,
meta-game tools).

**Manifests after Deviation 10.** `src/negotiation/final.py` was amended during the final evaluation
(protocol section 13, Deviation 10). Its new hash is recorded in `final/amendments.json`, so check
Manifest 1 with that amendment applied: at commit bdb3f24, every other Manifest 1 hash and all 77 Manifest 2
hashes match. `scripts/final.py verify` predates the amendment record and reports the
amended file as a mismatch; the hashed `final.py` cannot change after the run, so use
`python scripts/verify_final.py`, which applies the amendment chain (`run --resume --deviation LABEL` applies
it too).

## First iteration: regenerate the published outputs (committed files only)

```bash
python report/make_results.py final            # report/results_tables.md and report/figures/fig_strata.png
python report/make_figures.py                  # report/figures/fig_arena_s.png and .svg (the SVG embeds a date)
python report/build_strategy_descriptions.py   # report/strategy_descriptions.json from report/strategies.md
python scripts/site/build_data.py --out DIR    # compare DIR with app/data/ (without --out it overwrites app/data)
bash report/build.sh                           # the PDFs; needs pandoc, Node, Playwright and Chromium
```

An independent fresh-clone check regenerated `report/results_tables.md`, `report/figures/fig_strata.png` and `fig_arena_s.png`, the strategy
notes and every `app/data/*.json` byte for byte from the committed files (`research/final_audit.md`).

## Coordinator scripts

Scripts in `scripts/coordinator/` are the run-time orchestration and audit tools of the original study. Some
keep the absolute paths of the sandbox they ran in (held-out work folders outside the repository, and the
coordinator's scratch directory, matched as an audit pattern). They are kept as the provenance record and are
not needed to verify or rebuild results. Steps already run that are not listed in the sections below:

- `iter2_close_gen.sh G`: closes league generation G (eligibility check, close with the sealed seed, clone
  sync, fresh-attacker table of protocol v2 Deviation 1).
- `iter2_control_redo.py`: moved the faulty control generations to `iter2/control/superseded_no_league_attackers/`
  (protocol v2 Deviation 2).
- `iter2_reveal.py`: one-time reveal of the held-out pool R2 (protocol v2 section 8.3 step 5).
- `oracle_validity_criteria.py`, `oracle_validity_resume.py`: apply the oracle validity criteria of
  `docs/oracle_spec.md` and finish an interrupted validity run (first iteration).
- `speed_recheck.py`: the speed recheck at the first iteration's freeze (`research/audits/speed_recheck.md`).

## Second iteration: development pool F2 and the league (coordinator)

```bash
python scripts/coordinator/iter2_build_f2.py manifest        # iter2/pools/F2.json (C, L, A, H; group A copied to A_dev/)
python scripts/coordinator/iter2_build_f2.py check           # E2 eligibility -> F2_eligibility.json, F2_report.md
python -m negotiation.league --root iter2/league init --island I=a1,a2,a3 --island II=a4,a5,a6 \
    --pool negotiation.pools2:league_members --probes negotiation.pools2:league_probes \
    --fixed-suite negotiation.pools2:league_fixed_suite      # done: iter2/league/league.json
python scripts/coordinator/iter2_make_clone.py base          # orphan allowlisted branch claude/iter2-league-base
                                                             # (a local branch used to build the clones; not pushed)
python scripts/coordinator/iter2_make_clone.py clone a1 I --lens game_theory   # done for a1..a6 (workspace2/)
python scripts/coordinator/iter2_make_clone.py verify workspace2/a1
python scripts/coordinator/iter2_make_clone.py patterns      # research/audits/iter2_patterns.json
```

Each generation G (agents register entries themselves with `./submit`, which calls `league.add_entry`
into `iter2/league/gen_<GG>/entries/<agent>/<slot>/`; no import step):

```bash
python -m negotiation.league --root iter2/league check --gen G --processes 2
python -m negotiation.league --root iter2/league close --gen G --seeds-file SEALED.json --processes 2   # ledgers from league.json
for a in a1 a2 a3 a4 a5 a6; do python scripts/coordinator/iter2_make_clone.py sync $a G; done
# sync publishes each island's view once (iter2/league/published/island_<I>/gen_<GG>/), copies it to the
# clone's league/gen_<GG>/, opens G+1 and sets the budget to used + 15 M
python scripts/coordinator/iter2_make_clone.py fetch a1      # collect an agent's branch (claude/league-a1)
```

Agents read `docs/RULES_E2.md` and their brief (rendered from `docs/league_agent_brief.md`); they evaluate
with `negotiation.league_client` (`harness()`, `attackers()`, `s2()`) and submit with `./submit`.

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

Second iteration (game E2):

- `e2.py`: the five-round game E2 and its scale; `theory_e2.py`: exact theory for E2;
  `theory_delegates_e2.py`: the theory strategies re-derived for E2.
- `firewall_e2.py`: the eligibility checks run in E2.
- `pools2.py`: the development pool F2 and the league's pools; `peers.py`: black-box peer opponents.
- `score2.py`: scoring shared by the league and the conventional arm (the balanced score S2);
  `attackers.py`: the fixed attacker suite.
- `league.py` and `league_client.py`: the open league and the client each league agent runs in its clone.
- `control2.py`: the conventional arm's tuning and short-rule search.
- `oracle_lite.py`: the final attacker search (worst-case share).
- `analysis2.py`: the statistics of protocol v2 section 6; `final2.py` with `scripts/final2.py`: the guarded
  final evaluation.
- `runtime.py`: interpreter settings for reproducible runs; `parallel.py`: a small parallel map.

## First iteration: data (CraigslistBargain) and human-calibrated opponents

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
walking). HELDOUT data and profiles were locked until
`freeze/manifest.json` existed (it now does).

## First iteration: held-out pool R (coordinator, after Manifest 1; protocol 4.2 and 8 steps 6-7)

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

## Website: HaggleLab

Static site in `app/` (vanilla JS, no build step, same-origin only, self-hosted font; Vercel serves it via
`vercel.json`). HaggleLab is the tool-first public site: `index.html` (the tool: role, walk-away price, likely range, opponent
and priority), `plan.html` (a buyer-only or seller-only plan in the user's numbers, why it works, why we recommend
it, where it came from, what beats it, and a practice simulator), `guide.html` (the 14 strategies the site uses
and the practice bots, one role at a time; all 26 finalists are in `report/strategies_v2.md`) and `study.html`
(the study: question, result, limits and links to the paper and data; its figures are lay versions drawn by
`scripts/site/site_figures.py` from `iter2/analysis/final_report.json`). The game logic is in
`app/js/hagglelab/` (`model.js` E2 rules, `bots.js` JS ports of the common tactics, `recommend.js`, `simulate.js`).
Its data contract is `docs/hagglelab_data.md`. The builder takes plain names, ideas, the reasoning for each role
and cheat-sheet notes from `app/data/strategy_names_v2.json`, and the origins and closest published ideas from
`app/data/provenance_v2.json` (checked against `research/audits/iter2_provenance_check.md`).

```bash
PYTHONPATH=src python scripts/site/build_hagglelab.py   # app/data/hagglelab.json (status final, from iter2/final2/) and report/strategies_v2.md
python -m http.server -d app 8000                       # view it
python scripts/site/site_figures.py                     # study-page figures in app/img/research/ (plotting only)
node scripts/site/hagglelab_selftest.mjs                # game-logic self-test (also run by pytest)
node scripts/site/smoke_test.mjs                        # Playwright smoke test of every page, desktop and mobile;
                                                        # screenshots in report/hagglelab/screenshots/
python -m pytest -q tests/test_site_data.py tests/test_vercel_config.py tests/test_hagglelab_data.py tests/test_hagglelab_js.py
```

### Iteration 1 research site

Iteration 1's research site lives at `app/research/` and reads `app/data/*.json`. Its final-results panel shows
all six stages, rebuilt from the committed `final/` (before `final/results.json` existed it showed stages 1–4 as
interim results).

```bash
PYTHONPATH=src python scripts/site/build_data.py        # rebuild the research page's app/data/*.json
```
