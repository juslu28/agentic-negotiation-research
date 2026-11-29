# Analysis infrastructure for discovery workers

Three modules sit between your strategy files and the project's conclusions:

- `negotiation.firewall` decides whether a strategy is **eligible**;
- `negotiation.harness` runs every **development evaluation** against a
  budget, with a ledger;
- `negotiation.metagame` analyses **payoff matrices** (who beats whom, what is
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
  (`self.rng`, which is `info.rng`). Any `np.random.*` call (except the type
  `np.random.Generator`) and the `random` module are rejected.
- **No state across matches.** Keep memory in instance attributes and set it in
  `reset_match`. Module-level values must be immutable constants (numbers,
  strings, tuples, `math.*`, numpy scalars). Class attributes must be constants
  too, and `dataclasses.field(default_factory=...)` is allowed. Also rejected:
  `global`, mutating imported objects, `functools.lru_cache`/`cache`, and
  `type(x)`.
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
```

`check_strategy(path_or_spec, class_name=None, params=None, ...)` returns an
`EligibilityReport` (`.passed`, `.check(name)`, `.format()`). A strategy is
eligible only if all six checks pass. A skipped check counts as a failure.

| Check | What it does |
|---|---|
| `static_scan` | Parses the source (AST) and applies the rules of section 1. Each violation comes with its line number. |
| `opponent_value_independence` | Black box. Your strategy X plays opponent O with the actions recorded. X then plays a **replay** of O's exact actions twice, with O's private values redrawn each time. The first redraw is consistent with O's recorded offers, so the replay stays individually rational. The second draws from the whole grid; the engine counts IR violations but still executes them, so the replay is unaffected. X's action log must not change in either run. The check covers both roles and every opponent in the battery. |
| `validity_ir` | Your strategy makes no invalid actions and no individually irrational ones over the whole battery. |
| `determinism` | The same seed gives the same actions. It also reruns the first pairing after all the other matches, which catches state carried from one match to the next. |
| `subprocess_isolation` | The same match runs in a fresh `python -I` interpreter that imports your file. The two action-log hashes must agree, which catches hidden dependence on interpreter state (for example string hashing or import order). |
| `speed` | Seconds per pairing at `n=1000` (default limit 2 s). |

**The battery.** Four configs: K = 1 and 3, q = 0, 0.05 and 0.1, claims on
and off, and a short horizon T = 6. The opponents are eight built-in probes
(time-dependent concession, randomized, claimer, hardliner, acceptor, a
K-game memory probe) plus `baselines.baseline_specs()`.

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
or a `StrategySpec` from `firewall.load_strategy`. The `opponents` argument
takes names from the pool or extra `StrategySpec`s; the default is the whole
pool. `config`, `n` and `seed` default to the harness's values.

- **What one evaluation is.** For each opponent, `n` matches of `K` games with
  you as seller, then `n` with you as buyer. All of them use the same seed
  (common random numbers), so the role and opponent comparisons are paired. The
  SEs are match-level; they measure simulation noise only. Opponent-level
  uncertainty belongs to the analysis.
- **Cost.** `n * K * n_opponents * 2` games, charged against `budget_games`.
  An evaluation that would exceed the remaining budget is refused
  (`BudgetExceeded`); nothing runs and nothing is written.
- **Exact repeats are free.** The key is a sha256 over your file's sha256 and
  class and params, the sorted opponent names and their source fingerprints, the
  config, `n`, `seed`, the engine function, and the **engine fingerprint** (the
  sha256 of `engine.py`, `core.py`, `strategy_utils.py` and `baselines.py`). A
  repeated key is served from the ledger at no cost, even in a new process.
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
