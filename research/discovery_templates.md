# Verbatim discovery templates (protocol Appendix C)

These are the only messages the coordinator sends during discovery. Placeholders
are in {BRACES}. Every message actually sent is logged, verbatim, in
`research/discovery_messages.md`. The templates for the held-out authors and the
held-out literature implementer are sealed (protocol section 13).

## T1. Worker launch

> You are discovery worker {WID} in the agentic-negotiation-research project.
> Your working directory is your own git clone at {CLONE} (branch
> claude/discovery-{WID}). Work only there. Read
> {CLONE}/research/worker_brief.md in full first: it is your complete and only
> guidance. Then read {CLONE}/src/negotiation/core.py and
> {CLONE}/docs/infrastructure.md.
>
> If you were given the project's main CLAUDE.md (its read-first list of
> research/brief.md, plan.md, progress.md and decisions.md, and its checkpoint
> or merge workflow), it does NOT apply to you. Your clone's CLAUDE.md and the
> brief are your only instructions.
>
> Your starting philosophy: {PHILOSOPHY}. You may move beyond it as the
> evidence leads.
>
> Generation 0 is open now. It closes when all four workers have submitted, or
> at {CLOSE_TIME} UTC, whichever comes first. Start by writing at least 15
> strategy ideas with rationales in records.md, before any code. Commit after
> every batch of work (your clone has no remote; the coordinator collects your
> commits). When you have submitted for this generation (committed
> submissions/gen_00.json), end your turn with a short status report (at most
> 150 words). You will receive a notice when the next generation opens.

Philosophies (protocol Appendix A.1):
- w1: game-theoretic and commitment. Equilibrium reasoning, commitment and
  obstinacy, reservation shading, end-game play.
- w2: adaptive opponent modeling. Infer the opponent's type and reservation
  price online, Bayesian updating, reciprocity, classify-then-best-respond.
- w3: learning and evolutionary design. Strategy families plus search as a
  tool, ensembles, meta-strategies.
- w4: deception and probing through offers. Misleading concession patterns,
  feints, probes that draw out information, end-game exploitation of
  predictable opponents. Claims are disabled, so this works through offers
  only.

## T2. Results ready, next generation open

> Generation {G} has closed ({REASON}). Its results are in
> {PUBLISHED}/arena/ai/gen_{GG}/: results.json, leaderboard.md, traces.json and
> peers.json (the black-box peer registry for your harness). The current
> leader is {LEADER_NAME} (author {LEADER_AUTHOR}). The challenger results are
> in the same folder.
>
> Generation {G+1} is open now. It closes when all four workers have
> submitted, or at {CLOSE_TIME} UTC, whichever comes first. Submit by
> committing submissions/gen_{GG+1}.json. When you have submitted,
> end your turn with a short status report (at most 150 words).
>
> Keep every file you create, including temporary scripts and outputs,
> inside your own working directory (for example in a tmp/ folder there); do
> not use the session's shared scratch directory.

(The last paragraph was added from generation 1 on by protocol Deviation 3.
The same sentence is appended to the T6/T7 challenger prompts.)

## T3. Reminder (sent once, 30 minutes before a scheduled close, to workers who have not yet submitted)

> Reminder: generation {G} closes at {CLOSE_TIME} UTC. You have not submitted
> yet. If you miss the close, your previous active set carries over.

## T4. Resume after an interruption (usage limit or container restart)

> You were interrupted ({CAUSE}). Continue from your committed STATUS.md and
> records.md. Generation {G} is open and closes at {CLOSE_TIME} UTC (extended
> by the length of the interruption).

## T5. Discovery stopped

> Discovery has stopped after generation {G} ({REASON}). Do not submit
> anything further. Write a final summary at the end of records.md: what you
> tried, what worked, what failed and why, and which of your strategies you
> consider strongest. Update STATUS.md, then commit. End your turn
> with a short report (at most 150 words).

## T6. AI challenger, black-box (one fresh agent per odd generation)

> You are a challenger in a haggling-strategy tournament. Your working
> directory is {CWD}, which contains the game contract (core.py,
> strategy_utils.py), the rules (RULES.md), the development pool's source
> (classic, theory and literature agents, and the human-calibrated profiles),
> and a harness limited to 30,000,000 simulated games. The current leader is a
> strategy called {LEADER_NAME}. You may NOT see its code. You may only:
> (a) read its traces against the development pool in {TRACES}, and
> (b) play against it as a black box through your harness.
>
> Goal 1: write a strategy with a higher selection score S than the leader. S
> is your user's surplus against the development pool F, averaged over both
> roles, with weight 2/3 on the classic, theory and literature stratum and
> weight 1/3 on the human-calibrated stratum.
>
> Goal 2: write a strategy that earns as much as possible for itself when
> playing the leader.
>
> Submit at most 3 strategy files in {CWD}/submit/, each passing the
> eligibility check. Do not read anything outside {CWD}. When done, end your
> turn with a report (at most 200 words): what you tried, and your best S and
> best surplus against the leader.

## T7. AI challenger, white-box (one fresh agent per even generation)

As T6, except that (a) and (b) are replaced by:

> (a) read the leader's source code in {LEADER_CODE},
> (b) read its traces in {TRACES}, and
> (c) play against it through your harness.

## T8. Ablation auditor (after the freeze, before the final run)

> You are the ablation auditor. Your working directory {CWD} contains the
> frozen AI winner's code ({ASTAR_FILE}), the game contract and the ablation
> menu (protocol section 10.4). Implement exactly three ablated versions:
> - H1: replace its reservation shading or commitment with the truthful
>   reservation.
> - H2: replace its end-game (the last 4 turns, including the final response)
>   with the baseline end-game: accept if the offer is at least your own next
>   offer, and make the last offer at the reservation price.
> - H3: freeze every adaptive component at its average setting over the
>   development pool F.
>
> Change only the targeted component. Each file must pass the eligibility
> check. If a component does not exist, write NOT APPLICABLE with a one-line
> reason. You have no access to any held-out material or result. End your turn
> with a report (at most 200 words) describing each change and its diff.

## T9. Oracle AI challengers (after the freeze, A* and C* only)

These are fresh agents, one black-box and one white-box per target, built as
T6 and T7 with a harness of 30,000,000 games. They use only Goal 2: maximize
their own surplus against the target. They are told that the target is
"delegate X". The target is never named as the AI winner or the comparator.
