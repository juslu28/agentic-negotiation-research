# CLAUDE.md: standing instructions

**Project.** Agentic Negotiation Research: AI research agents discover
negotiation strategies for AI delegates through agent-vs-agent tournaments.

**Read first, in this order:**
1. `research/brief.md`: the full brief, with the owner's preferences and the
   lessons from the previous project;
2. `research/plan.md`;
3. `research/progress.md`: its CURRENT STATE section is the resume point;
4. `research/decisions.md`.

## Rules that protect the science

- **One question.** The project studies ONE research question (`decisions.md`).
  Ask the owner before any addition that materially changes the project.
- **Fix the protocol first.** Write `research/protocol.md` and commit it before
  strategy discovery. Independent reviewers check it at least twice before it
  is fixed. Afterwards, changes are labeled deviations with reasons.
- **Freeze, then test once.** Freeze strategies with file hashes before the
  final evaluation. Run the final evaluation once, and guard the code against
  re-runs. Label post-freeze analyses as exploratory and keep the original
  result.
- **Firewall the workers.** Strategy-development workers never see held-out
  opponents or final test outcomes.
- **Limit what strategies observe.** A strategy may use only public game
  parameters, its own private value, the offers and messages exchanged so far,
  and knowledge from development data. Never the opponent's private value or
  code internals. Enforce this with automated firewall tests.
- **Group validation splits** by dialogue, participant, or opponent strategy,
  never by random rows.
- **Never edit raw data** (`data/raw/`, re-created by script). Never fabricate
  data or measurements, and say so whenever synthetic data stand in for human
  data.
- **No overclaiming.** Say "pre-specified", not "pre-registered". Report
  uncertainty at the opponent level, not only the simulation level. Claim no
  novelty without a check against the literature.
- **$0 budget.** No paid APIs or compute, and no live LLM calls inside
  simulations. Natural-language transcripts written by in-session agents are
  demo material and are labeled as such.
- **Units.** Report payoffs in the game's own units (price points or surplus),
  with no invented money values.

## Workflow

- **Branches and merges.** Develop on the branch the session's system prompt
  assigns. Merge milestones to `main` via PRs made with the GitHub MCP tools
  (`create_pull_request`, then `merge_pull_request` with merge method `merge`),
  then fast-forward the working branch to `origin/main`. Before merging, check
  the PR's status (`pull_request_read` with `get_status`; Vercel posts one).
- **Checkpoint routine,** after every milestone and before any pause:
  1. commit in each worker worktree;
  2. push worker branches;
  3. merge them into the integration branch, then push;
  4. update CURRENT STATE in `progress.md` (worker budgets from the ledgers, and
     exact next steps).
- **Evaluation ledger.** Never re-run ledgered evaluations: the harness serves
  exact repeats from the ledger and enforces budgets. After a container reset,
  rebuild any caches and verify their fingerprints.
- **Decisions.** Record important choices in `research/decisions.md`
  (D-001, ...).

## Commands

```bash
pip install -r requirements.txt && pip install -e .
python -m pytest -q
```

Further commands are listed in `README.md` as they are added.

## Owner's standing working preferences (never drop these, including after a context reset or a model switch)

- **Reports:** concise but detailed progress reports about every 5 hours. No frequent short updates; keep
  end-of-turn text minimal between reports.
- **Professor's review:** periodically step back and review the work as a professor would. Check that you
  agree with the decisions, and change course when you don't.
- **Pace:** thorough but efficient. Run independent work in parallel, and checkpoint and push often.
- **Usage limits:** continue automatically through them.
- **Long runs:**
  - keep a background task that wakes the coordinator at least every 40 minutes (the container is reclaimed
    when the session is idle);
  - never leave an approval-gated tool pending while a long run works;
  - use per-target checkpoints.
- **Owner's briefs:** the setup prompts are `research/brief.md`, plus `research/brief_iteration2.md` for the
  final iteration (deadline 2026-12-18 18:15 UTC). They and this section always apply. After any context
  reset, re-read this file, both briefs and CURRENT STATE in `research/progress.md` before acting.
