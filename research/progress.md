# Progress log

Newest entries first.

## CURRENT STATE (2026-11-29 21:05 UTC): DISCOVERY GENERATION 0 OPEN (closes by 23:40 UTC)

- **Protocol v1.0 is FIXED** at commit 4adad52. Deviation 1 (wording only) is
  logged in its section 13. The pre-discovery manifest is
  `research/prediscovery_manifest.json`.
- **Discovery workers w1–w4** were launched at 16:53 UTC with the verbatim T1
  message (logged in `research/discovery_messages.md`).
  - Clones: `workspace/wN`, no remote. The coordinator fetches them.
    They moved there at 21:05 UTC (Deviation 2): writes under `.claude/`
    need permission prompts.
  - Agent IDs and transcript paths: `.coordinator/agents.json` (private).
  - Generation 0 closes when all four submit, or at 23:40 UTC (the clock
    was extended for the usage-limit pause from 17:20 to 21:00 UTC).
- **Still building:** the oracle builder (`.claude/worktrees/oracle`,
  `claude/oracle`). The oracle must be merged, and its hash recorded in
  protocol section 13, BEFORE generation-0 results exist.
- **Closing a generation:**
  1. `NEGOTIATION_SEEDS=.sealed/seeds.json python scripts/coordinator/run_generation.py --gen G`
  2. Send T2 (`research/discovery_templates.md`) to each worker with
     SendMessage, and log it verbatim in `research/discovery_messages.md`.
  3. Launch the AI challenger agent (T6 on odd generations, T7 on even ones)
     in a fresh directory, using a copy of the base with no peer code.
  4. Run the transcript audit at each close (Appendix B regexes).
- **Usage limits:** the next wake-up is set for 02:02 UTC. After a limit,
  resume the workers with T4 (SendMessage to their IDs in
  `.coordinator/agents.json`).

## Earlier state (2026-11-29 16:15 UTC): protocol v0.4 done; infrastructure builders finishing

- **Protocol v0.4** (`research/protocol.md`, e2045d8). Critique rounds 1 and 2
  are done (Appendices D and E). It still needs three hashes in section 13,
  then gets fixed at a commit:
  - the sealed full literature library;
  - the control code and its hyperparameters;
  - `oracle.py` and `docs/oracle_spec.md`.
- **Decisions:** D-005 and D-006 record the design changes.
- **Sealed material** (`.sealed/`, gitignored, plus `/home/user/sealed/human_k`):
  - held-out author prompts (hash `9edc2509…`, 10 distinct philosophies);
  - secret seeds (`65eaea7a…`);
  - human model class K (`0e0ca1fd…`);
  - the full literature library (hash pending).
- **Builders running (resumed 16:03 UTC):**
  - `claude/arena`: pools, arena, control, selection, tuning;
  - `claude/hardening`: firewall and harness fixes, including the seed-leak
    fix;
  - `claude/oracle`: O_dev, O_B, X_200, positive controls;
  - `claude/litlib`: the dev half of the literature library.
- **Usage limits:** they hit at about 12:15 UTC (the 11:00 window lasted
  about 75 minutes with 9 agents). The next wake-up is at 21:02 UTC.
- **Next steps:**
  1. Merge the four builders and run the full test suite.
  2. Rebuild the sanitized base:
     `python scripts/coordinator/setup_discovery.py base`, then run its tests
     in a clone.
  3. Record the three hashes in section 13 and fix the protocol at a commit.
  4. Run `setup_discovery.py clones w1 w2 w3 w4`, then publish
     `.published/arena/ai/`.
  5. Launch the four workers with template T1 (research/discovery_templates.md);
     generation 0 starts.

## Earlier state (2026-11-29 11:05 UTC): protocol critique round 1 + discovery infrastructure

- **Done and merged** (integration branch at 53b4151; 410 fast tests pass):
  - D-002 (question), D-003 (environment: E0, q = 0.05, K = 1, claims off),
    D-004 (engineering);
  - engine, baselines, the 26-parameter search family (it nests the theory
    delegates), exact theory benchmarks (`research/theory.md`), theory
    delegates D, PP, CSB and AGD, the exploiters;
  - metagame, firewall and harness;
  - data split, 12 DEV human profiles × mapping variants A and B;
  - `research/literature.md` and `research/references.bib`;
  - protocol draft v0.2 (`research/protocol.md`; not yet fixed).
- **Usage limits:**
  - limits hit at about 05:45 and 08:20 UTC; resets fell on the hour (06:00,
    11:00);
  - the next wake-up is set for 16:02 UTC;
  - seven concurrent agents drained a window in about 2.3 hours, so pace the
    work;
  - Workflow launches need owner approval in this session (one stalled
    overnight), so use background agents for unattended fan-outs.
- **Running (resumed at 11:03 UTC):**
  - protocol critique round 1: four read-only reviewers (methods, game theory,
    statistics, code audit);
  - builders in worktrees:
    - `claude/litlib`: literature library, its split, and the dev half;
    - `claude/arena`: pools, arena runner, control arm, selection, tuning;
    - `claude/oracle`: O_dev, O_B, the white-box attacker, X_20, validity
      checks.
- **Next steps:**
  1. Apply the round-1 fixes to the protocol. Fill in the pilot numbers in
     section 12.
  2. Run critique round 2. Then fix the protocol at a commit, recorded in
     section 13.
  3. Merge the builders. Set up worker scaffolding (worktrees `claude/discovery-wN`,
     STATUS.md, records.md, the brief), the arena cache for black-box peers,
     and the control arm in the background.
  4. Launch discovery generation 0.

## Earlier state (2026-11-29 06:05 UTC): stage 2 critique and stage 3 builders running

- **Automatic resumption** (owner asked for unattended operation, 06:00 UTC):
  - hourly resume check (scheduled task, fires at :14 each hour into this
    session; reads this section and resumes only if work has stalled);
  - one-shot wake-up at 11:02 UTC, just after the next 5-hour usage reset;
    each wake-up schedules the next one from `get_session`'s `resetsAt`;
  - `.claude/settings.json` (committed): `autoContinueAtUsageLimit: true` and
    allow rules for the project's tools, so prompts do not block unattended
    work. The owner was told that only they can switch the session to Auto
    mode.
- **Usage limits observed:** the 5-hour window reset at 06:00 UTC; next reset
  11:00 UTC. A limit hit at about 05:45 UTC stopped every agent before any
  work was committed (nothing lost). Lesson: the binding constraint is tokens
  per window, not CPUs; agents must commit after every batch.
- **Running now:**
  1. question-critique workflow (novelty refuter, design refuter, scorer, then
     a D-002 synthesizer). When done: record D-002, tell the owner in 2-3
     sentences.
  2. builder agents in worktrees (each commits locally on its branch; the
     coordinator merges): `claude/build-engine` (engine, baselines,
     parametric family, theory regression tests, tournament),
     `claude/build-analysis` (metagame tools, firewall, dev harness),
     `claude/build-data` (CraigslistBargain download, post-level split drawn
     before looking, human-calibrated profiles fitted on DEV posts only,
     renderer templates).
- **Next steps, in order:**
  1. D-002 + owner message; then launch the literature review and theory
     benchmark (stage 1-2 deliverables) for the chosen question.
  2. Merge the three builder branches into `claude/magical-galileo-ju4w8p`
     when each reports; run a verification workflow on the engine and
     firewall; fix.
  3. Draft `research/protocol.md`; two independent critique rounds; fix it at
     a commit hash.
  4. Launch the discovery workers (`claude/discovery-wN` worktrees).
- If an agent died at a usage limit: resume it with SendMessage (same
  session) or relaunch it from its branch and committed notes. A failed
  workflow resumes with `resumeFromRunId`.

## Earlier: handoff to a new session (stage 1 complete, 2026-11-29)

- **Stage 1 is complete.** The three scoping reports are committed:
  `research/lit_scoping.md`, `research/theory_scoping.md`, and
  `research/data_scoping.md`. The scripts behind their numbers are in
  `research/scoping_scripts/`.
- **Handoff files:** `research/brief.md` is the full handoff, with the scoping
  synthesis and the coordinator's recommendation in section 2. `CLAUDE.md`
  holds the standing rules.
- **No scheduled tasks exist yet.** The new session must create its own
  recurring resume task (brief, section 8).
- **Next, in the new session:**
  1. Read CLAUDE.md, brief.md (all of it), the three scoping reports, plan.md,
     and decisions.md.
  2. Create the recurring resume task.
  3. Stage 2: score the candidate questions, critique the recommendation with
     an independent agent, record D-002, and tell the owner in two or three
     sentences.
  4. Start the parallel stage-3+ work: literature review, theory benchmark
     (regression tests from `theory_scoping.md`), data import
     (CraigslistBargain from the CodaLab raw links), and the package and
     simulator skeleton.
  5. Write the protocol, run two independent critique rounds, then fix it at a
     commit.
  6. Launch the discovery workers.
