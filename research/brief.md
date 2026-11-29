# Project brief: Agentic Negotiation Research

This is the complete handoff for a new Claude Code session. It records what the
owner asked for, the decisions made so far, and the lessons from the owner's
previous project (`juslu28/biased-advice-research`, finished November 2026).
That project used the same process on a different question. Read this file in
full before doing anything.

---

## 1. What the owner wants

The owner is a college student who wants to learn how to use AI agents to
*discover* something: agents doing research, and agents interacting with each
other. The previous project used AI research agents to design receiver
strategies for a simple cheap-talk advice game.

The owner found that project's process good but its question too simple. In
one-shot advice the best strategy is essentially fixed, so the agents mostly
rediscovered textbook statistics. This project should instead get its
interesting behavior from **agent-to-agent interaction**: strategies that adapt
to *each other*.

**The chosen direction** (owner-approved): **AI delegates negotiating on
people's behalf** in a common daily-life setting, such as haggling over the
price of a used item, a car, or rent. Strategies are discovered with a
**co-evolution tournament**: research agents each design strategies, the
strategies play round-robin against everyone's strategies, and the agents see
the results and revise. Many generations follow, in the spirit of Axelrod's
tournaments, but with AI designers.

### The owner's explicit requirements

1. **One question.** Focus on ONE research question that is simple to state but
   deep. Do not spread across bargaining, Pareto efficiency, and so on: pick
   one main thing and measure it as deeply as possible. Choose either the most
   important question, or the least-studied one with the most room for
   improvement.
2. **Background before strategies.** After choosing the topic, go through the
   game theory and the literature, examine them for yourself, and apply those
   ideas to the agents.
3. **Strategy discovery is the most important step.** Research agents should
   spend a lot of time thinking up their own strategies, many and diverse
   ones. Test them, think of more based on what did well, and keep iterating
   until a winner emerges that cannot be beaten for a long time. Run a lot of
   trials.
4. **Hybrid design** (decision D-001).
   - The tournament strategies are **code**.
   - Results must be **relatable to natural-language negotiation**: map code
     moves to utterances. The demo should feature natural-language
     negotiations an audience can grasp easily.
5. **$0 budget.** No paid APIs or compute. Claude subagents in the session are
   fine; they come with the owner's subscription.
6. **Two full days of work.** Run as much in parallel as possible.
7. **Usage limits.** When one hits, stop with as much work saved as possible,
   then continue after the reset. This must be automatic where the session
   allows it (see section 8).
8. **The same deliverables as the previous project:**
   - a demo website (natural-language negotiations, plus the statistics and
     the experimental process);
   - a formal paper (source and PDF);
   - a plain-language overview PDF;
   - README, CLAUDE.md, plan, progress, and decisions files;
   - GitHub checkpoints via PRs and merges.
9. **A formal research process that a professor would approve.** All tests
   pass and everything is clear. Iterate, and double- or triple-check the plan
   and protocol *before* starting the work.
10. **Use judgment.** Add anything else that improves the project. Ask the
    owner about material changes.

### Standing rules from the owner (carried over)

- Never print credentials.
- Do not start separately billed services without asking.
- Routine commits, pushes, PRs, and merges into `main` are authorized once
  relevant checks pass.
- If permissions block an operation, preserve the work and explain the exact
  manual step needed.
- Commit concise outputs and manifests, not secrets or bulky reproducible
  data.
- Do not promise exact timed notifications or uninterrupted cloud execution.

---

## 2. Choosing the question (stage 1–2, partly done)

### Scoping reports

Three scoping agents wrote reports in `research/` (check which exist):
- `lit_scoping.md`: automated negotiation (ANAC/GENIUS/NegMAS), human
  negotiation research, LLM negotiation work, tournament and population
  evaluation, and a gap list;
- `theory_scoping.md`: bilateral bargaining under incomplete information,
  deadlines, commitment and cheap talk in bargaining, evolutionary and
  meta-game evaluation, a worked environment, and candidate questions;
- `data_scoping.md`: CraigslistBargain, Deal or No Deal, CaSiNo, other human
  bargaining data, NegMAS/GENIUS, licenses, and quick descriptives.

If any is missing, re-run that scoping task before choosing the question.

### What the scoping reports found (all three are complete and committed)

The scripts that produced the numbers below are in
`research/scoping_scripts/`. Turn the theory numbers into simulator regression
tests.

**Literature** (`lit_scoping.md`, about 60 verified references)
- **No precedent for our method.** No published study was found in which AI
  research agents write and revise negotiation *code* under tournament
  selection. The closest is a November 2026 preprint (de Avila-Armenta et al.),
  which compares many negotiator types, none AI-designed, and does not test
  exploitability. This method gap is the project's clearest novelty, but run
  your own check.
- **Pool dependence is real** (the ANAC 2011 evolutionary analysis):
  - the tournament winner, HardHeaded, was not in the stable mix that
    evolution reaches;
  - a non-winner, Gahboninho, had a 92% basin of attraction.

  Use meta-game and evolutionary evaluation, not raw averages.
- **Plain parameter search is a strong baseline:** it beat all past ANAC agents
  by 5.1%. The automated-search control must be serious.
- **Tension over toughness:** code-agent competitions favor tough agents, while
  the large 2025 LLM-agent competition (Vaccaro et al.) favored warm ones.
- **Decoupling strategy from text works:** a fixed offer program plus an LLM
  that only writes the messages raised a buyer's deal rate from 27% to 89%.
  This supports the hybrid design.
- **Top gaps:**
  1. generalization and exploitability of AI-designed strategies;
  2. the toughness arms race: do populations drift to stubborn delegates that
     destroy surplus, and which rules restore deals?
  3. a "safe default" consumer delegate with bounded worst-case loss;
  8. ranking stability across pools.

**Theory** (`theory_scoping.md`, 51 verified references)
- **Worked environment:**
  - buyer value V and seller cost C, i.i.d. uniform on {0.5, 1.5, …, 99.5};
  - integer prices 0–100;
  - 20 alternating offers, with the seller opening;
  - breakdown probability q ∈ {0, 0.05} after each rejection.
- **Benchmarks:**
  - the efficient trade rate is 49.5%, with expected surplus 16.67;
  - the Myerson–Satterthwaite second-best (exact linear program) is 14.20, or
    85.2% of the efficient surplus, with 28.7% of pairs trading;
  - Chatterjee–Samuelson: trade iff V − C ≥ 25.
- **Boulware vs Conceder:**
  - Boulware takes about 90% of the surplus against Conceder;
  - all-Boulware is the unique ESS among three strategies;
  - with q = 0.05, all-Boulware earns 3.46 each against 7.11 for all-Conceder,
    a social dilemma.
- **Above the bound means exploitable.** Strategies that concede to their true
  limit can exceed the 85.2% bound, but are exploitable. Understating your
  limit by 25 raises the payoff from 8.53 to 11.42 and cuts the deal rate from
  50.2% to 39.4%.
- **Top candidates:**
  - C1: does bluffing about outside options survive? Treatment: cheap claims
    against commitment-backed claims.
  - C2: does a tough commitment type dominate adaptive strategies (Abreu–Gul,
    Ellingsen, Compte–Jehiel)?
  - C3: do evolved populations land above or below the 85% bound, and does
    being above it signal exploitability?

**Data** (`data_scoping.md`)
- **CraigslistBargain basics:** 6,682 dialogues, 74.9% end in a deal. Buyers
  open at a median 0.70 of the listing price; sellers counter at 0.89; deals
  close at 0.84; median 7 messages.
- **Claims are rare:** "cash" appears in 16.7% of dialogues, "lowest/best I
  can" in 9.7%, "final" in 3.2%, and real "another buyer" claims in about
  1–2%.
- **Getting the data:**
  - the HuggingFace loader is broken;
  - download the raw JSON from the CodaLab links inside its loading script
    (about 25 MB);
  - the CoCoA code is MIT-licensed.
- **Caveats:**
  - **No data license.** Publish aggregate statistics with a citation and our
    own templates, never raw utterances.
  - **No reservation prices.** The seller's target equals the listing price,
    and the buyer's target does not bind (20% of deals beat it). Mapping the
    data to private values needs explicit, disclosed assumptions.
  - The dialogue acts come from a rule-based parser: 22% are "unknown", and
    the test split has none.
  - There are no participant IDs: group splits by post (1,402 posts).
- **eBay Best Offer** (NBER, public, 5.9 GB) has real-money offer sequences
  (at most 3 offers per side, no text). It is a good external check.
- **Other sources:**
  - CaSiNo (CC BY 4.0) has the best human strategy labels, but is not price
    bargaining.
  - NegMAS and the ANAC ports are AGPL-3.0.
  - "Language of Bargaining" is gated: do not accept its terms without the
    owner.

### Coordinator's recommendation, to critique before adopting

Make **robustness of AI-discovered delegates** the single question: lit Gap 1,
which matches the owner's "a winner that cannot be beaten for a long time".

> *Can AI research agents, competing in a co-evolution tournament, discover a
> haggling delegate that stays on top against held-out opponents and against
> challengers built specifically to beat it, and what makes it robust?*

- **Primary metric:** the delegate's surplus against a held-out pool:
  - human-calibrated opponents;
  - unseen AI-designed strategies, written by an isolated worker after the
    freeze;
  - literature agents.
- **Key secondary metric:** exploitability, the gain of the best challenger
  found by a fixed-budget search.
- **Move space:** include cheap-talk claims ("final offer", "another buyer"),
  so the natural-language demo is rich and bluffing (C1) can be analyzed as a
  mechanism.
- **Toughness and welfare** (C2/C3, the 85% bound) serve as explanatory
  analyses of *why* the winner wins, not as separate questions.
- **Deciding question for the critique:** is this too broad, or already
  answered? The alternative is to make C1 (bluffing) the single question. That
  is narrower and closer to the owner's last project, but risks being decided
  by environment design.

### Earlier candidates (before the scoping reports)

**A. Cheap talk in price haggling.**
- *Question:* when AI delegates can attach unverifiable claims to offers ("this
  is my final offer", "I have another buyer at $X", "my budget is $Y"), which
  claim-making and claim-reading strategies win, and does bluffing survive in a
  co-evolving population?
- *Why:* it ties directly to the owner's previous cheap-talk project. It is
  daily-life relevant, has a clear theory benchmark (Farrell & Gibbons 1989;
  commitment à la Schelling; obstinate types à la Abreu & Gul 2000), maps
  naturally to natural language, and appears understudied for AI-vs-AI
  delegates.

**B. Robustness.**
- *Question:* is there a delegate strategy that cannot be exploited by a
  co-evolving population, and what does it look like?
- *Measures:* exploitability and best-response gap.

**C. Concession timing under deadlines.**
- *Question:* when, and how fast, should a delegate concede?
- *Caveat:* this is heavily studied in ANAC, so it is less novel.

The single primary measured quantity should be simple: for example, the
delegate's **surplus** (its share of the gains from trade, including lost
deals as zero), measured against a held-out opponent population.

### Grounding data

**CraigslistBargain** (He et al. 2018, "Decoupling Strategy and Generation in
Negotiation Dialogues") is a strong fit for the hybrid design.
- *Contents:* real buyer–seller haggling over Craigslist listings, with prices
  and coarse dialogue acts (init-price, counter, insist, agree, and so on).
- *Uses:*
  - calibrate human-like opponents: first offers, concession patterns,
    acceptance, claim use;
  - build a dialogue-act-to-text mapping for the demo.
- *Check first:* the license, and whether the data download works through the
  proxy.

### Decision procedure

1. Score the candidates on importance, how little they are studied, whether
   they can be done at $0, how clear the theory benchmark is, and how well
   they demo.
2. Have an independent agent critique the top choice. Try to refute it: is it
   already answered? Is it trivial?
3. Record the choice as D-002 in `decisions.md`.
4. Tell the owner the chosen question in two or three sentences, then proceed.
   Do not wait idle for approval unless the choice is a real coin-flip.

---

## 3. The research pipeline (same stages as the previous project)

0. **Skeleton.**
   - Write the plan and README.
   - Set up the package: `pyproject.toml`, with `src/negotiation/`.
   - Set up tests (pytest) and `requirements.txt`, plus a
     `requirements-lock.txt`.
1. **Literature review** (2–3 pages, real verified citations) and a
   **references file**.
2. **Theory benchmark** for the chosen question: equilibrium predictions, a
   worked numerical example, and what repetition or population dynamics
   change. Write it in `research/theory.md`.
3. **Data audit and import.**
   - Download data with a script, checksum-verify it, and never commit raw
     files.
   - Map the data to a documented schema, and replicate published descriptives
     where possible.
   - Fit **human-calibrated opponent models**, validated with splits grouped
     by dialogue or participant.
4. **Protocol** (`research/protocol.md`), committed before discovery. It fixes:
   - the environment: value distributions, deadline or breakdown, the message
     space, and what each side observes;
   - the primary metric;
   - the development opponent pool and the **held-out** test pool;
   - the tournament and co-evolution design;
   - worker budgets and stopping rules;
   - the candidate-selection rule;
   - the comparators;
   - the analysis plan: units of analysis, intervals at the opponent level,
     multiple-comparison handling, sensitivity analyses, and validity checks.

   **Triple-check it.** At least two rounds of independent critique by fresh
   agents (methods, game theory, statistics) must happen before the protocol
   is fixed. Apply the fixes, then fix the protocol at a commit hash.
5. **Simulator and baselines.**
   - Build a fast vectorized negotiation engine and a strategy interface.
   - Add an **information firewall**: black-box tests showing a strategy's
     moves never depend on the opponent's private value, a clean-subprocess
     isolation check, and a source scan for forbidden imports or attributes.
   - Implement baselines from the literature: time-dependent Boulware and
     Conceder, tit-for-tat-style concession, split-the-difference, hardline,
     ANAC-style agents, and a human-calibrated agent.
   - Test everything.
6. **Discovery** (section 4). This is the core.
7. **Freeze.**
   - Write a manifest of file hashes for strategies, the analysis code, the
     config, and the processed data.
   - Re-run the eligibility checks (firewall, determinism, speed).
8. **Final evaluation,** run once and guarded against re-runs:
   - against the held-out pool;
   - population analysis: meta-game payoff matrix, Nash averaging or
     maximum-entropy Nash, replicator dynamics, and exploitability via a
     best-response search against the frozen winner;
   - sensitivity analyses;
   - validity checks against real human haggling data (for example, replaying
     human offer sequences).
9. **Demo website** (section 6).
10. **Paper** (6–10 pages plus appendices), PDF, plain-language overview, and
    final audit (section 7).

---

## 4. Discovery design (the owner's top priority)

Make discovery genuinely **agent-to-agent**.

- **Workers.**
  - Use several research workers (for example 3–4 background agents), each in
    its own git worktree under `.claude/worktrees/`, with branch
    `claude/discovery-wN`.
  - Give each a different initial philosophy: game-theoretic or commitment;
    adaptive or opponent-modeling; learning or evolutionary; deceptive or
    claim-focused.
- **Brainstorming first.** Each worker writes down many strategy ideas (for
  example, 15 or more) with rationales, *before* coding, in its `records.md`.
  Then it implements the most promising ones.
- **Shared arena.**
  - Every generation, all workers' current strategies, plus baselines and the
    development opponents, play a round-robin on development settings.
  - Workers see the full development payoff matrix: who beat whom, and why.
  - They revise, add counter-strategies, and retire losers.
  - Run many generations, as budgets allow.
- **Challenger rounds.** To claim a winner "cannot be beaten", repeatedly try
  to beat the current leader:
  - fresh challenger brainstorms, by a worker or a new agent told only the
    leader's observable behavior (or its code, as a separate "white-box"
    test);
  - automated best-response search: random search, CMA-ES, or a genetic
    algorithm over parameterized strategy families.

  Use a pre-specified **stopping rule**: for example, the leader stays on top,
  or within a tolerance δ of the meta-game Nash mixture, for K consecutive
  challenger rounds. Report the **exploitability** (best-response gap) honestly.
- **Intransitivity.** Rock-paper-scissors cycles are likely. Use meta-game
  tools (Nash averaging, PSRO-style double-oracle expansion, replicator
  dynamics) rather than raw average score. Pool composition biases raw
  rankings.
- **Controls.**
  - An automated search with the same evaluation budget as the AI workers
    (the previous project used random search over a family).
  - Baselines tuned with a matched budget.
  - Ablations of the winner's components.
  - A novelty check against the literature (ANAC strategies, known tactics).
- **Budget and ledger.**
  - Every development evaluation goes through a harness that appends to a
    per-worker JSONL ledger, enforces budgets, and serves exact repeats from
    the ledger, so repeats never double-count after a crash.
  - Budgets are generous, because the owner wants many trials. Still, set them
    in the protocol, so the comparison with the automated-search control is
    fair.
- **Records.**
  - Each worker keeps a `STATUS.md` (current state, remaining budget, next
    step) and a `records.md` (ideas, implementations, results, revisions).
  - Commit after every batch. This is what made the previous project survive
    two usage-limit interruptions.
- **No coordinator hints.** Do not give workers design hints mid-discovery. In
  the previous project, the coordinator's six "lessons" shaped later designs
  and had to be disclosed as a limitation. If guidance is necessary, put it in
  the protocol in advance, or log and disclose it.
- **Isolation.** Workers never see the held-out opponents, the test seeds, or
  the final results. Keep test opponents in a file that loads only after the
  freeze manifest exists. Code guards like this worked well.

---

## 5. Natural language (hybrid)

- **Moves.** A strategy's move is (price offer, optional dialogue act or
  claim), for example `counter(420)`, `claim_final(450)`,
  `claim_outside_offer(400)`, `accept`, or `walk_away`.
- **From moves to text.** Build a dialogue-act-to-text renderer from templates
  grounded in CraigslistBargain utterances, with credit and license
  respected. Every simulated negotiation can then be shown as a readable
  conversation.
- **Optional, labeled demo material.** In-session Claude subagents can role-play
  delegates that follow a strategy's moves, producing a small set of
  illustrative transcripts for the website. Label these as generated and
  illustrative, never as results. No API calls.
- **Optional exploratory study.** A small exploratory study is possible: in-session agents negotiate in
  free text against the code strategies, with a few dozen games, labeled
  exploratory. Do it only if time allows, and never let it replace the main
  study.

---

## 6. Demo website

Use a static site in `app/` (no build step), deployed on Vercel.

- **Natural-language replays.** Pick a buyer delegate and a seller delegate
  from the frozen strategies, then watch the haggle as a chat: offers, claims,
  bluffs, and the deal or the walk-away, with each side's private values
  revealed afterwards.
- **The statistics and the process:**
  - a tournament leaderboard and the meta-game, with a heatmap of who beats
    whom;
  - the evolution across generations;
  - challenger rounds and exploitability;
  - the frozen final results with intervals;
  - a clear explanation of the experimental design.
- **Labeling.** Separate the formal results panel, generated from the final
  results files only, from exploratory views.
- **Parity tests.** Any strategy re-implemented in JavaScript must reproduce
  the Python moves exactly on shared fixtures. Otherwise, replay
  Python-generated traces. The previous project did both.
- **Vercel:** see section 9 for the configuration that works.

---

## 7. Paper and audit

- **Paper.**
  - Write `report/report.md`, built to a PDF with `report/build.sh`
    (pandoc → HTML → Chromium PDF via Playwright).
  - Length: 6–10 pages of main text plus appendices.
  - Structure: introduction, background, theory, data, environment and
    protocol, the discovery process (including failures), results, discussion
    and limitations, conclusion.
- **Plain-language overview** (`report/overview.md` and `.pdf`, about 3
  pages). Have independent agents check it for facts, overclaiming, and
  clarity.
- **Before finishing:**
  1. an independent **fact-check** of the paper against the results files;
  2. an independent **code audit** of every worker's strategies (in the
     previous project, a usage limit cut off the w3 audit, so schedule audits
     early);
  3. a **fresh-clone reproduction** by an independent agent that follows the
     README;
  4. `research/final_audit.md`, answering: does each analysis answer the
     question? Are the comparisons fair? Are the transformations documented?
     Are test results separate from development? Is the website accurate? Can
     someone reproduce the results? Are the conclusions no stronger than the
     evidence?

---

## 8. Operations: parallelism, usage limits, recovery

- **Parallelism.**
  - The container has **4 CPUs**.
  - The Workflow tool caps concurrent agents at min(16, CPUs − 2), which is
    **2** here. In the previous project, an 8-agent workflow took about 110
    minutes. Use workflows for verification fan-outs, if the owner has
    enabled them.
  - For long-running workers, launch background agents with the Agent tool.
    Three or four ran concurrently fine before.
  - Workflow and some tool calls may need the owner's approval. The owner
    once interrupted a pending Workflow approval. For unattended stretches,
    prefer the Agent tool.
- **CPU.** Simulations compete for 4 CPUs. Vectorize with numpy, cache
  expensive fits, and keep per-evaluation runtime small, for example under a
  minute.
- **Usage limits.** They hit twice in the previous project. Background agents
  die at a limit.
  - Recovery that worked:
    1. each worker commits its STATUS.md, records, and ledger after every
       batch;
    2. the coordinator runs the checkpoint routine at every pause;
    3. after the reset, resume each worker with SendMessage to its agent ID
       (same session) or re-launch it from its committed STATUS.md.
  - Automatic resume:
    - Create a recurring scheduled task into this session
      (`create_trigger`, cron `0 * * * *`, initiation `human_request`). It
      reads CURRENT STATE and resumes only if work has stalled.
    - Or add a one-time `send_later` timed just after a known reset.
    - Observed resets were 3 AM US Eastern and about 1 PM US Eastern; verify,
      do not assume.
    - Delete the scheduled tasks when the project is complete.
  - Tell the owner plainly what can and cannot be guaranteed.
- **Container resets** wipe local state. Push often. Rebuild caches after a
  reset, and verify their fingerprints.
- **Secrets and disk.** Never commit secrets or bulky data. Keep the per-session
  disk allowance in mind, and delete scratch downloads.

---

## 9. Engineering lessons and gotchas (from the previous project)

**Git and GitHub**
- **Worktrees:** `git add -A` once staged worker worktrees as gitlinks. Keep
  `.claude/worktrees/` in `.gitignore` and stage paths explicitly.
- **PRs:** make them with the GitHub MCP tools; there is no `gh` CLI except for
  search. Merge method `merge`, then fast-forward the branch. Write PR and issue
  references as full links.
- **Pushes:** in shallow clones, push with `-c push.negotiate=true`.

**HTTP**
- Some servers (Dataverse) return 403 to urllib's default User-Agent. Send a
  generic User-Agent header, with no personal details.

**Correctness**
- A verification bug came from rounding values to 4 decimals before comparing
  them. Store full precision and compare with tolerances.
- A slow eligibility check was fixed by deep-copying a pristine strategy
  prototype instead of re-running factories.
- JavaScript rounding differs from numpy (`rint` uses half-to-even, and
  `rint(-0.5)` gives −0). Match numpy explicitly in JS parity code.
- The runner scripts must refuse to overwrite completed records, so that
  re-running cannot duplicate ledger entries.

**Report build**
- Pandoc needs a blank line before Markdown lists.
- Print the PDF with the preinstalled Playwright Chromium: in an ES module,
  `createRequire(import.meta.url)('playwright')`.
- Control the page count with CSS, and check pages with `pdftoppm` (the
  poppler tools are installed).
- Watch for orphaned headings and overlapping figure legends.

**Vercel**
- With a `pyproject.toml` at the repository root, Vercel auto-detects a Python
  app and fails with `PYTHON_ENTRYPOINT_NOT_FOUND`.
- **Fix:** a root `vercel.json` with `"framework": null`,
  `"installCommand": ""`, `"buildCommand": ""`, `"outputDirectory": "app"`,
  and headers (a strict same-origin CSP, cache headers for `app/data/`). Keep
  an identical `app/vercel.json`, plus a test that the two agree.
- **Testing:** verify locally with
  `npx vercel@<version> build --yes` and a `.vercel/project.json` whose
  framework is `"python"`, to simulate the auto-detection.
- **Deployment protection:** the owner's Vercel team (`cs85`) protects branch
  and deployment URLs with a login. The production domain
  (`<project>.vercel.app`) is public. The owner must import the new repository
  into Vercel; the session has no Vercel access. Once it is imported, merging
  to `main` deploys.

**Environment**
- Python 3.13, Node 22, pandoc 3.1.3, and Chromium/Playwright are preinstalled.
  Do not run `playwright install`.

---

## 10. Science lessons (from the previous project's fact-check and audit)

1. **Comparators must make the comparison informative.**
   - The previous project's pre-specified comparator was a non-learning
     decoder. The "AI advantage grows with repetition" result was therefore
     partly trivial: a simple learner gained just as much from feedback.
   - Pre-specify comparators from each relevant class (the strongest static
     strategy, *and* the strongest adaptive or learning strategy), all tuned
     with matched budgets.
2. **Report uncertainty at the right unit.**
   - Intervals over simulated games reflect only simulation noise. The
     adviser-level intervals were five to ten times wider, and the more honest
     guide.
   - Pre-specify opponent-level (or human-level) intervals as primary.
3. **The held-out set must be large enough.** Seven held-out advisers gave very
   wide intervals. Plan held-out opponents with enough distinct units: many
   held-out strategies, and many human-calibrated profiles.
4. **Test sets can differ from development** (the test advisers exaggerated
   less). Include sensitivity analyses with development-like and
   distribution-shifted opponents.
5. **Simple baselines can win in some regimes.** At the higher bias, simply
   ignoring advice beat everything for most advisers. Always include trivial
   strategies, such as hardline, never-concede, or split-the-difference.
6. **Labels.** Label exploratory analyses clearly. Say "pre-specified", never
   "pre-registered".
7. **Novelty.** The previous strategies were recombinations of known methods,
   and the paper said so. Run a novelty check here too. Agent-vs-agent
   co-evolution gives a better chance of non-obvious findings, but claim only
   what the evidence supports.
8. **Simulated advisers that never react** were a key limitation. Here,
   opponents adapt by design; make that adaptation central.
9. **Stated limitations:**
   - the coordinator saw descriptive statistics of all data before the split;
   - one held-out session shared a single target sequence.

   Avoid both here if possible: draw the split before looking, and use varied
   value draws.

---

## 11. Reusable code from the previous project

If useful, attach `juslu28/biased-advice-research` read-only with `add_repo`
and adapt these files:
- `src/biasedadvice/evaluation/dev_harness.py`: ledger, budgets, cached
  repeats, cache fingerprint;
- `src/biasedadvice/sim/firewall.py`: black-box, subprocess, and source-scan
  checks;
- `experiments/freeze/make_freeze.py` and `check_candidates.py`: freeze
  manifest and eligibility checks;
- `src/biasedadvice/evaluation/final.py`: guarded single run;
- `src/biasedadvice/export_*.py` and `app/`: site data export, parity tests,
  and the static-site pattern;
- `report/build.sh`, `print_pdf.mjs`, `style.css`, `overview.css`: report and
  overview PDFs;
- `vercel.json` and `tests/test_vercel_config.py`;
- `research/final_audit.md`: the audit checklist format.

---

## 12. Current state at handoff and first steps

- **Repository:** `juslu28/agentic-negotiation-research`. It contains the
  skeleton (plan, progress, decisions, this brief, CLAUDE.md) and the scoping
  reports, if they finished before the handoff (see `progress.md`).
- **First steps for the new session:**
  1. Read CLAUDE.md, this brief, plan, progress, decisions, and the scoping
     reports.
  2. Set up the recurring resume task (section 8).
  3. Choose the question (section 2): critique it, record D-002, and tell the
     owner briefly.
  4. Launch parallel work: literature review, theory benchmark, data audit and
     import, and the simulator skeleton.
  5. Write the protocol and run two rounds of independent critique; then fix
     it.
  6. Launch discovery workers.
- **Owner action needed later:** import the repository into Vercel (preset
  Other), once `app/` exists. The root `vercel.json` handles the rest.
