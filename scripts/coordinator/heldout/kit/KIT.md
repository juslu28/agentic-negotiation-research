# Author kit

This directory is your whole working environment. It contains:

- `docs/RULES.md`: the game and the eligibility rules.
- `src/negotiation/core.py` and `src/negotiation/strategy_utils.py`: the strategy
  contract and its helpers. A strategy file imports only these, `numpy`, `math`
  and the standard modules listed in the rules.
- `src/negotiation/baselines.py`: the source of the classic baselines. The harness
  plays the 9 behaviorally distinct ones: boulware, linear, conceder, hardliner,
  split_difference, tft_absolute, tft_relative, naive_acceptor and bluffer_limit
  (with claims disabled, truthful_linear and credulous play like linear, and the
  three bluffers play alike).
- `src/negotiation/engine.py`: the game engine, used by the harness and the checker.
- `src/negotiation/firewall.py`: the eligibility checker.
- `src/negotiation/harness.py`: the development harness. It plays only those 9
  baselines and has a budget of 2,000,000 games, recorded in `ledger.jsonl`.
- `negotiation` (here, in `submit/` and in `tmp/`): links to `src/negotiation`, so
  that Python started in these folders finds this kit's package.
- `harness_config.json`: the harness configuration (harness id `{AGENT_ID}`).
{SPEC_LINE}- `submit/`: your strategy files go here.
- `tmp/`: your scratch files.

Do not edit `src/`, `harness_config.json` or `ledger.jsonl`.

## Commands

Run every command from this directory with `PYTHONPATH=src`:

```bash
PYTHONPATH=src python -m negotiation.firewall submit/my_strategy.py          # eligibility check
PYTHONPATH=src python -m negotiation.harness evaluate submit/my_strategy.py  # 9 baselines, both roles
PYTHONPATH=src python -m negotiation.harness evaluate submit/my_strategy.py --opponents boulware,hardliner --n 5000 --seed 7
PYTHONPATH=src python -m negotiation.harness status                          # games used and remaining
```

From Python (a script in this directory, run with `PYTHONPATH=src`):

```python
from negotiation.harness import author_harness, Candidate
h = author_harness()
r = h.evaluate("submit/my_strategy.py")                  # or Candidate(path, "ClassName", {"k": 1})
r.results["overall"]["mean"]                             # mean own surplus per game, both roles
r.results["per_opponent"]["boulware"]["as_buyer"]        # mean, se, deal_rate, opp_mean, ...
h.budget_status()
```

## The harness

- One evaluation plays `n` matches per opponent in each role (default
  `n` = 2,000, environment E0), all on the same seed, and costs
  `n` x opponents x 2 games. An exact repeat is free.
- An evaluation that would exceed the remaining budget is refused before
  anything runs.
- A strategy that fails the static scan is refused. If it makes an invalid or
  individually irrational move, the evaluation is refused and its games are
  charged.
- Run simulated games only through this harness.
- `--env` takes E0, S1_q0 (q = 0), S2_q10 (q = 0.10) or S3_double_scale
  (prices 0 to 200).

## Strategy files

- One file per strategy, defining exactly one `Strategy` subclass. To use a
  class with parameters, or several classes from one file, list your strategies
  in `submit/submission.json`:
  `{"strategies": [{"file": "a.py", "class": "Name", "params": {"k": 1}}]}`.
  Without that file, every `.py` file in `submit/` is one strategy, in file-name
  order.
- The eligibility check takes about 20 seconds. The coordinator re-runs the same
  checks with `--n 2000`, against additional opponents.
