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

## Data (CraigslistBargain) and human-calibrated opponents

The raw data is never committed (no license). Details are in `research/data_audit.md`.

```bash
python scripts/download_craigslist.py            # download or verify against data/checksums/
python -m negotiation.data.split --check         # verify the committed DEV/HELDOUT post split
python -m negotiation.data.fit_human --claims --cv   # refit DEV profiles, claim rates, grouped CV
```

`negotiation.opponents.human.profile_specs()` returns the 12 DEV human-calibrated
profiles as `StrategySpec`s. HELDOUT data and profiles stay locked until
`freeze/manifest.json` exists.
