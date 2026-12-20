# Analysis infrastructure for discovery workers

*First iteration (game E0). Written for the AI discovery agents, who were its readers; kept as the reference for the firewall, harness and meta-game modules.*

Three modules sit between your strategy files and the project's conclusions:

- `negotiation.firewall` decides whether a strategy is **eligible**;
- `negotiation.harness` runs every **development evaluation** against a
  budget, with a ledger;
- `negotiation.metagame` analyzes **payoff matrices** (who beats whom, what is
  stable, how sure we are).

All payoffs are in the game's own units (surplus points of the E0 game).

## 1. Writing a strategy file

A candidate is **one self-contained file** that defines a `core.Strategy`
subclass (see `negotiation/core.py` for the contract). The firewall's static
scan enforces these rules:

- **Imports:** only `numpy`, `math`, `negotiation.core`,
  `negotiation.strategy_utils`, and the standard modules `__future__`,
  `dataclasses`, `typing`, `functools`, `itertools` and `collections`. Use
  `from negotiation.core import ...` or `from negotiation import core`
  (a bare `import negotiation.core` binds the whole package and is
  rejected).
- **Randomness:** only the generator the engine gives you
  (`self.rng`, which is `info.rng`). Draw from it (`integers`, `random`,
  `choice`, ..., and `spawn` for sub-streams). Any `np.random.*` call (except
  the type `np.random.Generator`) and the `random` module are rejected, and so
  are the generator's internals: `bit_generator`, `seed_seq`, `jumped`,
  `random_raw`, `generate_state`, `cffi`/`ctypes` and similar names, also
  through a literal `getattr`/`hasattr` or a `'{0.attr}'`-style format string.
  (A generator's state can be inverted to the seed of its stream.)
- **No shared state.** Keep memory in instance attributes and set it in
  `reset_match`. Anything else is shared by every instance in the process,
  across matches and between the two sides of a self-play match, so the scan
  rejects:
  - module-level values that are not immutable constants (numbers, strings,
    tuples, `math.*`, numpy scalars);
  - class attributes that are not constants (list/dict/set displays or
    constructors, arrays); `dataclasses.field(default_factory=...)` is allowed
    when the factory builds a fresh object (`list`, `dict`, a lambda returning
    a display or a numpy/collections constructor), and `field(default=...)`
    only with a constant;
  - default argument values that are not constants (`def f(x=[])`,
    `x=np.zeros(3)`, lambdas);
  - assignments, deletions and loop/comprehension targets on attributes or
    items of module-level or imported objects (`core.X = ...`, `NAMES[k] = ...`),
    and calls of mutating methods on them (`END_NAMES.update(...)`, `.append`,
    `.setdefault`, `.fill`, `.register`, ...), also through a local name bound
    directly to such an object (`d = END_NAMES; d[k] = v`);
  - an imported module used as a value (`m = np`), references to imported
    mutable containers (`np.typecodes`), and attributes that do not exist on
    the pristine imported object (`np.clip.leak`: set at run time);
  - `global`, `functools.lru_cache`/`cache`, and `type(x)`.

  `negotiation.core`'s name maps (`ACTION_NAMES`, `CLAIM_NAMES`, `END_NAMES`)
  are read-only (`types.MappingProxyType`). A static scan cannot follow every
  alias (an imported object passed through a function call, for example), so
  the battery also plays X against a second instance of X and replays it; see
  `opponent_value_independence`.
- **No introspection or escape hatches:** `eval`, `exec`, `compile`,
  `__import__`, `globals`, `locals`, `vars`, `dir`, `breakpoint`, dunder
  attributes other than `__init__`/`__post_init__`/`__name__`/`__doc__`, frame
  attributes (`f_back`, `f_locals`, `_getframe`, `gi_frame`, ...), and
  `getattr`/`setattr`/`delattr`/`hasattr` with non-literal or dunder names or
  passed around as values. Also rejected: `typing.get_type_hints` (it
  evaluates strings), private module internals (`np._core`), `.ctypes`, and
  `str.format` on a non-literal format string.
- **No I/O or nondeterminism:** `open`, `print`, `input`, numpy file
  functions (`np.save`, `np.load`, `.tofile`, ...), `id()` and `hash()`. String
  hashing changes from process to process.

## 2. Eligibility checks (`negotiation.firewall`)

```bash
python -m negotiation.firewall path/to/my_strategy.py [--class Name] [--params '{"psi": 0.3}']
python -m negotiation.firewall my_strategy.py --static-only    # the fast scan only
python -m negotiation.firewall my_strategy.py --production-sizes 2000   # a quicker full check
```

The command-line tools (`negotiation.firewall`, `negotiation.harness`)
re-execute themselves with `PYTHONHASHSEED=0` when it is not set, and every
subprocess the project starts gets `PYTHONHASHSEED=0` (`negotiation.runtime`).

`check_strategy(path_or_spec, class_name=None, params=None, ...)` returns an
`EligibilityReport` (`.passed`, `.check(name)`, `.format()`). A strategy is
eligible only if every check passes. A skipped check counts as a failure.

| Check | What it does |
|---|---|
| `static_scan` | Parses the source (AST) and applies the rules of section 1. Each violation comes with its line number. |
| `opponent_value_independence` | Black box. Your strategy X plays opponent O with the actions recorded. X then plays a **replay** of O's exact actions twice, with O's private values redrawn each time. The first redraw is consistent with O's recorded offers, so the replay stays individually rational. The second draws from the whole grid; the engine counts IR violations but still executes them, so the replay is unaffected. X's action log must not change in either run. The check covers both roles and every opponent in the battery, including **self-play** (X against a second instance of X; before the replays, X plays itself once more on other draws, so any state the two instances share in-process would now hold different values and the replay exposes it). |
| `seed_independence` | X plays O in a production-like match (values and breakdown draws come from match seed s1). X then plays a replay of O under a different match seed s2, with its own values, both random streams (`strategy_seeds`) and the breakdown draws held fixed. X's action log must not change: nothing X sees may depend on the match seed. |
| `validity_ir` | Your strategy makes no invalid actions and no individually irrational ones over the whole battery. |
| `determinism` | The same seed gives the same actions, at the battery size and at the production sizes. It also reruns the first pairing after all the other matches, which catches state carried from one match to the next. |
| `subprocess_isolation` | The same E0 matches (production sizes, against pool members) run in fresh interpreters that import your file, once under `PYTHONHASHSEED=0` and once under `PYTHONHASHSEED=1729` (`python -s -P` with no `PYTHON*` variables: `-I` would ignore the hash seed). All action-log hashes must agree with each other and with this interpreter's. This catches hidden dependence on interpreter state, for example the iteration order of a set of strings. |
| `speed` | Process time (`time.process_time`) of one pairing (one `play_matches` call) at `n=10,000` in E0 against a development-pool member (default `boulware`; `speed_opponent=` takes a strategy file, a spec or a member name), median of 3 runs per role; the slower role must take at most 0.5 s. `firewall.check_speed(path, opponent)` and `python -m negotiation.firewall file.py --speed-only [--speed-opponent X]` run it alone, for any strategy file (a candidate or an opponent). |

**The battery looks like production.** Its configs are the production
configs under their production names: E0, `S1_q0`, `S2_q10` and
`S3_double_scale` (`firewall.production_configs()`, taken from
`negotiation.discovery_config` when that module exists), so a strategy
cannot tell the battery from production by its config. Its opponents are
eight built-in probes (time-dependent concession, randomized, claimer,
hardliner, acceptor, a K-game memory probe) plus the development pool F
(`firewall.dev_pool_specs()`: the 9 distinct baselines, the 4 theory
delegates and the 24 human-calibrated profiles A and B, or
`pools.dev_pool()` when that module exists). Every pairing starts with a
production-like match: values and breakdowns are drawn from the match seed,
not injected. On top of the battery size (`n=64`), E0 is played against
every pool member at the production batch sizes `n=2,000` and `n=10,000`
(`production_sizes=`), with validity/IR, both replay tests, determinism and
the subprocess check. The full check takes about 30 s.

## 3. Development evaluations (`negotiation.harness`)

```python
from negotiation.harness import DevHarness, Candidate
h = DevHarness("w1", "workers/w1/ledger.jsonl", budget_games=2_000_000,
               pool_specs=dev_pool, config=EnvConfig(), n=2000, seed=101)
r = h.evaluate(Candidate("workers/w1/strategies/anchor.py", "Anchor", {"psi": 0.3}))
r.results["per_opponent"]["boulware"]["as_seller"]   # mean, se, deal_rate, deal_se, opp_mean, invalid, ir_violations
r.results["overall"]                                 # mean over opponents, se_sim
h.budget_status()                                    # used / remaining games, stale entries
```

The candidate can be a path, a `Candidate(path, class_name, params)`, a tuple,
or a `StrategySpec` from `firewall.load_strategy`. A point of the 26-parameter
family is a `ParametricCandidate(params)`, where `params` is a
`parametric.ParametricParams`, a dict of natural parameters, or a unit-cube
vector of length `parametric.DIM`. Its identity is the sha256 of
`parametric.py` plus the natural parameter vector (in `PARAM_NAMES` order), so
equal parameters share a ledger entry however they were given (the ledger also
records the unit-cube vector). Search lineages and tuned baselines create one
`DevHarness` (one ledger, one budget) per lineage. Parametric candidates are
trusted package code and skip the static scan. The `opponents` argument
takes names from the pool or extra `StrategySpec`s; the default is the whole
pool. `config`, `n` and `seed` default to the harness's values.

- **What one evaluation is.** For each opponent, `n` matches of `K` games with
  you as seller, then `n` with you as buyer. All of them use the same seed
  (common random numbers), so the role and opponent comparisons are paired. The
  SEs are match-level; they measure simulation noise only. Opponent-level
  uncertainty belongs to the analysis.
- **Budgets belong to the coordinator.** Workers build their harness with
  `DevHarness.for_worker(worker_id, config_path)`. The JSON file is owned by
  the coordinator: `{"defaults": {"env": "E0", "n": 2000, "seed": 1},
  "workers": {"w1": {"budget_games": 100000000, "ledger": "w1/ledger.jsonl",
  "pool": "F"}}}` (a relative ledger path is relative to the file; `pool` is
  `F`, `L_F` or `H_F`; `env` a production config name). Every ledger line then
  records `pool_id` and the config file's path and sha256, and a harness built
  without the config is refused on that ledger.
- **Exact evaluations.** `h.evaluate_exact(candidate, opponents=None)` runs
  `exact.exact_play` (enumeration over all type pairs; K = 1; candidate and
  opponents deterministic) in both roles and charges it like a simulation at
  n = 10,000 per opponent per role (`harness.exact_cost`). It is ledgered and
  served free on exact repeats like any other evaluation. Off-ledger exact
  evaluations count as off-ledger simulation.
- **Cost.** `n * K * n_opponents * 2` games, charged against `budget_games`.
  An evaluation that would exceed the remaining budget is refused
  (`BudgetExceeded`); nothing runs and nothing is written.
- **Exact repeats are free.** The key is a sha256 over your file's sha256 and
  class and params, the sorted opponent names and their fingerprints, the
  config, `n`, `seed`, the engine function, and the **engine fingerprint**: the
  sha256 of every `src/negotiation/**/*.py` and `data/models/*.json`, each
  named by its path relative to the repository root
  (`harness.fingerprint_files()`), so any change to the package or the fitted
  models invalidates the cache. An opponent's fingerprint
  (`harness.spec_fingerprint`) is the module that defines it (dotted name and
  the file's sha256) plus a sha256 of its parameters (`functools.partial`
  arguments, defaults, closure, `meta['params']`) and its `meta['variant']`;
  a strategy file loaded with `firewall.load_strategy` is fingerprinted by
  its own sha256, class and params. Fingerprints do not depend on the working
  directory or on where the checkout lives; the ledger records each
  opponent's absolute module path for traceability. A repeated key is served
  from the ledger at no cost, even in a new process.
  The ledger never holds two entries with the same key. Change the seed if you
  really want fresh draws (that costs budget).
- **The ledger** (`*.jsonl`) has one JSON line per paid evaluation: key,
  worker, timestamp, candidate, opponents, config, n, seed, games charged,
  cumulative games, budget, engine fingerprint, and results. Each line is written
  with a single append, then `fsync`, under a file lock. A crash before the write
  leaves nothing behind, and the evaluation simply runs again later. A torn last
  line is moved to `ledger.jsonl.partial-*` and is never counted. Commit the
  ledger with your records.
- **Engine changes.** If the engine files change while a harness object is
  alive, `evaluate` raises `EngineChanged`; start a new process. Entries made
  under an older fingerprint are never served. They are reported as stale
  (`budget_status()["stale_entries"]` and `EvalResult.stale_matches`) and still
  count against the budget.
- **Gate.** The candidate must pass the firewall's static scan before it runs
  (`CandidateRejected` otherwise). The full eligibility check
  (`check_strategy`) is required at freeze.
- **Invalid play is refused.** If the candidate makes any invalid action or
  IR violation in an evaluation, `evaluate` raises `InvalidPlay`. The games
  are charged; the ledger line records `refused` and the violation counts per
  opponent and role, with `results: null`. An exact repeat raises again at no
  cost. `tournament.round_robin` refuses the same way, naming every offending
  strategy, role and opponent.

```bash
python -m negotiation.harness status workers/w1/ledger.jsonl [--json]
```

**Exact evaluations through the ledger.** For deterministic strategies and
deterministic opponents, `negotiation.ledgered.exact_evaluate(h, candidate,
opponents)` computes exact expectations over the type grid (`negotiation.exact`)
and records them in your ledger like any evaluation, charged as 10,000 matches
per opponent per role (exact repeats are free; SEs are 0; K must be 1). A
strategy or opponent that uses its random stream is refused (`ValueError`).

## 4. Meta-game analysis (`negotiation.metagame`)

These functions take a symmetric payoff matrix `M[i, j]`: the payoff of `i`
against `j`, averaged over roles, as in `TournamentResult.M`.

| Function | Use |
|---|---|
| `regret`, `exploitability(M, sigma, challenger_rows=None)` | The best-response gap of a population mix. Pass oracle challengers' payoff rows to add them; the result is then a lower bound tied to the oracle's budget. |
| `replicator_dynamics(M, x0, method="exp"\|"euler"\|"maynard_smith")` | Discrete-time replicator, with `converged`, `is_nash`, `cycling`, `amplitude`, and `time_average` (its exploitability is reported too). |
| `replicator_basins(M, n_starts, seed)` | Basins of attraction from random starts. Clones are merged and the shares come with binomial SEs. |
| `alpharank(M, alpha, m=50)`, `alpharank_sweep(M)` | Single-population alpha-Rank. The stationary distribution is computed in log space, so a large `alpha` is safe. Report the ranking from `stable_from` upward. |
| `nash_average(M)` | Balduzzi et al. Nash averaging on `A = M - M'`, using the max-entropy Nash. Also gives `rating_bounds` over all Nash equilibria and `ratings_unique`. |
| `symmetric_nash_support_enumeration(M)` | All symmetric Nash equilibria, exact, for up to 14 strategies. |
| `symmetric_nash_approx(M)` | Replicator from many starts with exact support polishing. Each result reports its `epsilon`. Unstable equilibria can be missed. |
| `ess_check(M, s_or_x)` | ESS against all mixed mutants, the barrier for each pure mutant, and the uniform invasion barrier (pure resident, up to 13 strategies). |
| `bootstrap(stat, *data, axis=...)` | Resamples units (opponents, matches) with paired indices, with percentile, basic or BCa intervals. For per-match data `[N, N, n]` under common random numbers, resample `axis=2`. |

**Caveats.**

- Nash averaging scores payoff *margins*, which reward spite in this
  general-sum game; use it only as a secondary view.
- Its ratings are clone-invariant only when `ratings_unique` is True. Otherwise
  report `rating_bounds`; a test shows a counterexample.
- An ESS against every pure mutant can still be invaded by a *coalition* of
  mutants, so report `invasion_barrier`, not only `invasion_barrier_pure`.

## 5. Seeds and random streams (for the coordinator)

**What the engine derives from a seed.** `play_matches(..., seed)` draws the
private values and the breakdown uniforms from `SeedSequence([seed, 0])`
(common random numbers: the same seed gives the same draws in every pairing).
Each strategy gets its own stream: the state of
`PCG64(SeedSequence([s, 1]))` for the seller and `[s, 2]` for the buyer, with
`s` from `strategy_seeds=(s_seller, s_buyer)`, which defaults to
`(seed, seed)`. The generator a strategy receives has no link to the seed:
its bit generator is a fresh `PCG64` whose `seed_seq` is a sha256 digest of
the stream seed, and only the state is copied in (`engine.strategy_rng`).
`spawn()` and `jumped()` expose only that digest (or OS entropy).

**What is still possible, and why production seeds must be secret and large.**

- A generator's state is an *invertible* function of the seed that made it:
  from the default stream's `bit_generator.state`, four 32-bit words of
  `[seed, role]` come back exactly (`tests/test_seed_leak.py` does it). The
  static scan therefore rejects every access to rng internals.
- A strategy that cannot read the state can still brute-force a *small*
  seed: it re-implements numpy's seeding and value draws and compares the
  result with its own values (2,000 own values identify the seed). This works
  for any seed taken from a small or public set.

So every production run (arena, selection, final evaluation, oracle)
uses seeds that are **large secret random integers chosen by the
coordinator** (for example `secrets.randbits(256)`), never small integers
and never seeds derived from public constants in the repository. Commit
their sha256 hashes in advance and reveal the seeds after use. For defence in
depth, pass independent secret `strategy_seeds` as well, so a strategy's own
stream carries no information about the match seed at all. Development seeds
chosen by workers are not secret; that is acceptable because the arena and
the final evaluation never reuse them.

The firewall's `seed_independence` check guards against any other channel
from the match seed to a strategy (it holds the strategy's own values, both
streams and the breakdown draws fixed and changes only the seed).
