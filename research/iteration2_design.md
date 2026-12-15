# Iteration 2: design specification (the builders' contract)

This file turns `research/brief_iteration2.md` into concrete design decisions and interfaces. It binds every
iteration-2 builder. `research/protocol_v2.md` (the pre-specified protocol, reviewed twice before it is fixed)
is written from it. If the two disagree, the fixed protocol wins, and this file is updated to match.
Iteration 1 stays reproducible at commit `bdb3f24`; nothing here may change its files in `final/`, `freeze/`,
`heldout/`, `selection/` or `control/`.

**Spirit:** a simple game, studied in depth, finished by **2026-12-18 18:15 UTC**.

## 1. The game, E2 (`src/negotiation/e2.py`; done)

- **Values.** Two distinct points of the grid {0.5, ..., 99.5} are drawn; the buyer gets the higher one
  (`value_mode="ordered"`). The prior is common knowledge: given its own value, a seller knows the buyer's
  value is uniform above it, and a buyer knows the seller's cost is uniform below it.
- **Moves.** `T = 10` offer turns (5 rounds); the seller moves at even turns and the buyer at odd turns.
  - At each turn the mover accepts the standing offer or names a new integer price in 0–100.
  - Turn 10 is the seller's final response to the buyer's fifth price: accept or no deal.
- **No breakdown** (`q = 0`), **no cheap-talk claims**, one game per match.
- **Roles.** Each strategy plays both roles equally often. The headline is role-averaged, because the
  last-mover (buyer) advantage is structural.
- **Unit.** The **share of the pie**: 100 × U / E[v − c], where E[v − c] = 101/3 ≈ 33.67 price points
  (`expected_pie`). 50% is an even split of every deal. Price points are reported in appendices only.
- **Expected theory.** Waiting is free and the deadline is hard, so theory predicts a **deadline effect**:
  many agreements in round 5, and the buyer, who names the last price, has the upper hand.

## 2. Opponent library and the randomized split

The four opponent groups (strata), with their clusters:

| Group | What it is | Development pool F2 (workers can read the code) | Held-out pool R2 (hidden until the final evaluation) | Cluster |
|---|---|---|---|---|
| **C**, common tactics | Well-known human haggling tactics, as code (§2.1) | Every family, dev parameter draws | Every family, fresh secret parameter draws | family |
| **L**, published agents | Negotiation agents from the literature (ANAC and others), adapted to single-issue haggling | About half of about 24 families, by random split | The other half | family |
| **A**, AI-written | Strategies written by AI agents | Iteration 1's held-out authors' 40 strategies (written with only the rules and 9 baselines). Iteration 1's discovery strategies, A\* included, are excluded: they carry detection rules tuned to iteration 1's published agents, some of which are now in R2 | 10 new isolated authors × 4 strategies, same model tier as the league agents, written during discovery and sealed | author |
| **H**, human-calibrated | Models fitted to CraigslistBargain chats (synthetic, **not people**) | Iteration 1's H_F (12 cells × mappings A and B) | Iteration 1's H_R (12 cells × A, B and K; built from different chats) | cell |

- **Weights.** The primary estimand weights the four held-out strata **1/4 each**, with cluster means as in
  iteration 1.
- **Randomization (sealed; the salt's SHA-256 is committed before the split):**
  - **L:** the families are ordered by SHA-256(salt + ":" + family), and alternate positions go to R2. That
    gives a balanced 12/12 split of the roughly 24 families: iteration 1's 17 plus 7 new ones (list in §2.2).
  - **C:** the parameters of each held-out variant are drawn with `numpy.random.default_rng(SHA-256(salt +
    ":C:" + family))` from the family's public range. The dev variants use a public seed.
  - **A:** the held-out authors do not exist until discovery is under way. Their prompts are hashed before
    discovery, and their outputs are sealed.
  - **H:** the existing post-level salted split.
- **Iteration-1 knowledge.** The coordinator knows iteration 1's held-out members. Iteration-2 designers
  never see the held-out pool, its results or iteration 1's paper and site: the workers' clones are
  sanitized.

### 2.1 Common tactics (`src/negotiation/tactics/`, new)

Every tactic is individually rational: it never accepts or proposes a loss. Every tactic is deterministic
given its parameters, its value and the history.

| Family id | Plain name | Behavior | Parameters (public range) |
|---|---|---|---|
| `holdout` | Last-Minute Ultimatum | Names the extreme price until its last offer, then one take-it-or-leave-it offer at the opponent's last price ∓ delta. As seller it accepts at the final response if profitable. (The iteration-1 X_200 arm tactic, which beat C\*.) | delta ∈ [0, 20] |
| `anchor_split` | Lowballer / Highballer | Opens at an extreme anchor, then moves to the midpoint of its last offer and the opponent's | anchor ∈ [0, 0.3] of range from the extreme, accept_gap ∈ [0, 5] |
| `split` | Split the Difference | Opens moderately, then always offers the midpoint | open_frac ∈ [0.3, 0.7], accept_gap ∈ [0, 5] |
| `steady` | Steady Conceder | Linear concession from an opening to its value ± a margin by the last offer | open_frac, margin ∈ [0, 15] |
| `boulware` | Slow Conceder | Holds near its opening, concedes late (time-dependent, psi < 1) | psi ∈ [0.1, 0.5], margin |
| `conceder` | Quick Conceder | Concedes early (psi > 1) | psi ∈ [2, 8], margin |
| `tft` | Tit-for-Tat | Matches the opponent's last concession, absolute or relative | mode, initial_frac |
| `nibbler` | Nibbler | Reasonable offers; when nearly agreed, asks for a little more every time | open_frac, nibble ∈ [1, 5], accept_gap |
| `hardliner` | Hardliner | One fixed demand, never moves | margin ∈ [10, 40] |
| `fair` | Straight Shooter | Opens at a "fair" estimate (the midpoint of its value and the expected opposing value) and barely moves | step ∈ [0, 3] |
| `rusher` | Deadline Rusher | Holds until the last two rounds, then concedes most of the way | hold_frac, final_frac |
| `pushover` | Pushover | Accepts the first offer that gives it any profit; otherwise concedes fast | psi ∈ [3, 10] |

- **Variants:** 2 per family per pool. Dev uses a public seed; held-out uses the sealed salt.
- **Specification:** Python is the canonical implementation. The website's JavaScript ports must match it
  move for move, which a cross-language test checks.

### 2.2 Published agents

- **Iteration 1's 17 families:**
  - the 9 in `src/negotiation/literature/`;
  - the 8 in `heldout/L_R/`.
- **7 new families** to implement, from published descriptions (ANAC agents from 2011 to 2022) and adapted
  to single-issue haggling with sources cited. The full list is sealed in `.sealed/iter2/L_families.json`;
  its SHA-256 is in `iter2/pools/L_split_public.json`. Naming them here would reveal which half is held out.
- **Implementation timing:**
  - New families that land in F2 are implemented before discovery.
  - New families that land in R2 are implemented during discovery by isolated implementers, and sealed.
- **Instances:** 2 per family (two parameter settings).
- **E2 check:** every family is re-checked to run validly in E2 (T = 10, ordered values).

## 3. Metrics

- **Surplus:** U(d; P) is the stratum-weighted, role-averaged expected surplus against pool P, reported as a
  share of the pie (%). The other reported quantities:
  - deal rate;
  - efficiency (both sides' surplus / pie);
  - mean agreement round;
  - consistency (the worst stratum share).
- **Exploitability:** S_adv(d) is d's share against the attacker c\*(d) that earns the **most for itself**
  against d. Ties within 2 SE go to the lower U(d; c). X(d) = U(d; R2) − S_adv(d). The rules:
  - A spiteful "never trade" attacker would minimize d's share at no gain to itself, which is why the
    attacker is chosen on its own payoff.
  - X is never used alone, because never-trade has X = 0.
  - Robustness is reported only as the pair (U, S_adv).
- **Ease of execution (tier):**
  - 1 = pocket rule: at most 3 numbers; an open-loop offer schedule plus an acceptance rule.
  - 2 = cheat sheet: an offer table plus at most 2 if-then reactions.
  - 3 = computer-assisted.
  
  An auditor assigns tiers at the freeze with a written rubric, before R2 is revealed.
- **The 10% rule (practicality):** the ratio U(A\*; R2) / U(best tier-1 or tier-2 strategy; R2) − 1, with a
  95% interval. The labels:
  - "AI adds ≥ 10%" if the lower bound exceeds 10%;
  - "< 10%" if the upper bound is below 10%;
  - otherwise "inconclusive".
- **Behavioral fingerprint:** d's offer sequence and its accept or no-deal outcomes in a fixed probe set (the
  F2 common tactics, both roles, a fixed seed, n = 200 per probe). The distance is the mean absolute
  difference of aligned offers, with a penalty for unmatched game lengths. The league uses it for the
  novelty rule and for diversity statistics.

## 4. Arms

### 4.1 AI arm: the open league (`src/negotiation/league.py`, new)

- **Agents:** 6 league agents (Claude, the same tier as iteration 1's workers), in **two islands** (I, II) of
  3 agents each. Each agent starts with a different lens and may switch freely:
  - game theory and commitment;
  - opponent modeling;
  - learning and evolution;
  - probing and deception;
  - simplicity and robustness;
  - exploitation of rivals.
- **Generations:** generation 0 plus at least 6 more, about 2.25 h each, until the pre-specified deadline
  (**2026-12-17 09:15 UTC**) or 8 completed generations. Usage-limit pauses extend the open generation.
- **Submissions per agent per generation:**
  - **Main entries:** up to 2.
  - **Exploration entry:** 1. It must pass the **novelty rule**: a fingerprint distance ≥ D_min from every
    current leader and from the agent's own earlier entries. D_min is the 25th percentile of
    between-family distances among the F2 common tactics.
  - **Attacker entries (bounties):** up to 2, aimed at current leaders. Attackers are never candidates.
- **What agents see after each close (the "learn from each other" rule):**
  - **Within their island:** the full source code of every entry.
  - **Across islands:** results only (leaderboard, head-to-head matrix, replays as offer sequences), never
    code.
  
  Islands keep diversity and give two partly independent lineages, used as a replication check.
- **Anti-convergence (reported each generation):**
  - island separation;
  - the novelty rule;
  - bounties, which reward counters to the leaders;
  - a diversity statistic (mean pairwise fingerprint distance, within and between islands).
- **Rules:** the iteration-1 firewall applies (no opponent private values, no code introspection,
  deterministic given seeds, speed limit), plus **no kin recognition or handshakes** (tested). Each agent has
  a budget of **15 M games per generation**, ledgered, with exact repeats free.
- **Close (coordinator, secret seed):** every entry plays:
  - F2 (n = 5,000 per role per opponent);
  - every other current entry of both islands (the league matrix);
  - the attacker set (§5).
  
  The leaderboard shows S2 and its components. An island's leader is its top S2.
- **Learning statistics, per generation:**
  - best and median S2, U(F2) and S_adv against the **fixed** attacker suite;
  - S_adv of each island leader against a **fresh** CMA-ES attacker (O_dev, fixed budget);
  - the hall of fame: every past leader plays every new leader;
  - diversity;
  - novelty pass rates.

### 4.2 Non-AI arms

- **(b) Matched-budget search (`control.py`, extended):**
  - CMA-ES plus 20% random draws over the 26-parameter family, objective S2.
  - 4 lineages; per generation, each lineage spends the largest single-agent spend in that league generation.
  - **5 seeds.**
  - It runs pipelined with the league: control generation g starts when league generation g closes.
- **(c) Simple rules (tier 1):** CMA-ES over a 3-parameter family, `src/negotiation/tactics/pocket.py`:
  - opening fraction;
  - per-round concession fraction;
  - final margin.
  
  It accepts an offer at least as good as its next offer. 50 M games per seed, 3 seeds, objective S2.
- **(d) Theory strategies, re-derived for E2:**
  - PP, the optimal posted price under the ordered prior;
  - D, holding to the last offer and then the optimal take-it-or-leave-it price;
  - CSB and AGD, adapted.
  
  See `research/theory_e2.md`.
- **(e) Published agents:** the F2 half.
- **(f) Common tactics:** F2 variants, as contenders.

## 5. Selection score and attackers

- **Selection score:** **S2(d) = ½ U(d; F2) + ½ S_adv(d; attacker set)**, both as a share of the pie.
- **The attacker set:**
  - **Fixed suite (`src/negotiation/attackers.py`, new):**
    - every `holdout` delta in {0, 2, 4, 6, 8, 10, 15, 20};
    - anchor-and-ultimatum composites;
    - "mimic X for k turns, then holdout" composites for X in the F2 common tactics and k ∈ {2, 4};
    - the best response to a posted price.
  - **League attackers:** every attacker entry submitted so far, frozen at submission.
- **Selection.** At the end of discovery every candidate of every arm is rescored on the same final attacker
  set, with n = 20,000 per role and a secret seed.
  - **A\*** = top S2 among final-generation league entries.
  - The **island champions** are A\*_I and A\*_II.
  - **C\*** = top S2 among all non-AI candidates of classes (b) to (f).
  - Ties within 2 simulation SE go to lower exploitability against O_dev.

## 6. Final exploitability oracle (post-freeze; `src/negotiation/oracle_lite.py`, new)

- **Targets:** every ranking-set member.
- **c\*(d)** is chosen from:
  - the fixed suite;
  - all league attackers;
  - a fixed-budget search: 3 CMA-ES runs × 1,500 evaluations, n = 2,000, over the attacker family (the
    parametric family plus a holdout/mimic family);
  - a white-box menu attacker (reads d's code at design time, sees only moves at run time) where d is
    deterministic.
- **Re-evaluation:** at n = 50,000 per role on a fresh seed. Time cap 45 min per target. Per-target
  checkpoints from the start (Deviation 10 machinery).
- **Validation before discovery:** positive controls with exact answers in E2:
  - a steady conceder against the exact best response, the holdout at the right delta;
  - PP against its exact best response;
  - a hardliner.
  
  The attacker must come within 2 SE of each exact answer. Failures are oracle weaknesses and cap claims.

## 7. Freeze and final evaluation (`src/negotiation/final2.py`, new; `final2/`)

- **Freeze:**
  - Manifest 1 hashes the code, ranking set, configs, seeds and the margin m = 1.5 share points.
  - **m = 1.5 share points:** iteration 1's 0.5 points was 3% of the per-role first best; here 1.5 points is
    about 3% of the 50% even split. Final value fixed in the protocol.
- **Before the reveal:**
  - an auditor writes A\*'s ablations and its tier-2 "distilled" cheat-sheet version;
  - tiers are assigned.
- **Reveal and hash:**
  - the reveal covers the L split, the C held-out draws and the sealed A authors;
  - Manifest 2 then hashes R2.
- **Stages (run once, guarded, checkpointed; target under 4 h of compute):**
  1. **Primary:** Δ = U(A\*; R2) − U(C\*; R2), with the stratified cluster t interval and decision rule as in
     iteration 1, rescaled to share points (m = 1.5).
  2. **Family 1 (Holm):** A\* against the best member of each other non-AI class, plus the 10%-rule ratio
     against the best tier-1 or tier-2 strategy.
  3. **Exploitability (key secondary, descriptive):** S_adv and X for the ranking set, the island champions
     and the distilled A\*.
  4. **Learning on R2 (descriptive):** every generation's island leaders on R2.
  5. **Population analysis (descriptive):** the meta-game over the ranking set (Nash, replicator); the
     hardest-opponents table; per-stratum and per-cluster results; logs of which rule fires for A\*.
  6. **Sensitivity:**
     - bootstrap;
     - leave one cluster out;
     - Dirichlet weights;
     - the strata excluding H;
     - the island-champion contrast A\*_I vs A\*_II;
     - ablations and the distilled A\*.

## 8. Website, HaggleLab (`app/`; data `app/data/hagglelab.json` from `scripts/site/build_hagglelab.py`)

- **Home (`/`), the tool first:**
  - **Inputs:**
    - buying or selling;
    - your walk-away price;
    - the likely price range (low and high), which maps to the 0–100 scale;
    - who is on the other side: a typical person (C plus H), a pro or software agent (L), an AI negotiator
      (A), or not sure (all);
    - a slider from "best price" to "hard to take advantage of", which weights U and S_adv;
    - a "keep it simple" switch, which limits tiers to 1 and 2.
  - **Recommendation:** the simplest strategy within 10% of the best weighted score (the owner's 10% rule).
- **Plan page:**
  - the strategy's plain name and code name;
  - the plan in the user's own numbers, for five rounds: open at, concede to, walk away at;
  - why it works;
  - what beats it, and how to handle that;
  - a practice simulator: the user haggles against about 8 bots chosen from the common tactics and 2 to 3
    advanced strategies, with a coach that shows what the strategy would do.
- **Below the tool:** a plain summary, use cases, motivation and headline results.
- **Header:** "The research" leads to `/research/`, the detailed site. "Strategy guide" lists every named
  strategy.
- **Style:** Spliddit-like: friendly, card-based, colorful but clean, mobile-first, vanilla JS, no build step,
  strict CSP (self-hosted assets).
- **Implementation:** bots and coach strategies are JS ports of the Python tactics, checked by a
  cross-language equivalence test. Advanced bots are JS ports where feasible.

## 9. Timeline (UTC) and checkpoints

| By | Milestone |
|---|---|
| Dec 16 12:15 | Protocol v2 fixed after two review rounds; F2 built and split; league, attackers, control and pocket family built, tested and validated |
| Dec 17 09:15 | Discovery ends; the control finishes about 2 h later. Held-out authors and implementers have worked during discovery. |
| Dec 17 18:15 | Selection, audits, freeze, reveal, final evaluation |
| Dec 18 18:15 | Analysis, paper, HaggleLab, fact-checks, PR merged |

- **Keep-alive:** a background task wakes the coordinator at least every 40 minutes for the whole project.
- **Long runs:** they never wait on an approval.

## 10. File layout

- **Code:** `src/negotiation/{e2, league, attackers, oracle_lite, final2}.py`,
  `src/negotiation/tactics/`, and new literature families in `src/negotiation/literature/` (F2 only).
- **Iteration-2 artifacts:** `iter2/`, with:
  - `pools/` (manifests of F2 and R2 with hashes);
  - `league/` (generations, entries, leaderboards, ledgers);
  - `control/`;
  - `selection/`;
  - `freeze/`;
  - `heldout/`, sealed until the reveal;
  - `final2/`;
  - `analysis/`.
- **Sealed items:** they live under `.sealed/iter2/` (gitignored), with their hashes committed in the
  protocol. These are the salt, the held-out prompts and the held-out outputs before the reveal.

## 11. Amendments after the coordinator's review of 2026-12-15 (binding; they override the text above)

- **A1, walking away is a legal move.** The engine's WALK action stays: at any of its turns a player may end
  the game with no deal. The human-calibrated models use it, so toughness has a cost against them. Tactics
  and theory strategies walk only when they cannot make an individually rational move.
- **A2, commitment attackers.** In E2 the main strategic tension is commitment (a game of chicken): a seller
  who posts one price, or a buyer who makes one final offer, each takes about half the pie from an opponent
  who yields, and two committed players never trade. The fixed attacker suite therefore also contains
  `commit(f)` in both roles, for f in {0.3, 0.5, 0.7, 0.9}:
  - as seller it asks c + f × (price_max − c) at every turn and accepts only offers at or above it, also at
    the final response;
  - as buyer it bids v − f × (v − price_min) at every turn and accepts only asks at or below it.
  
  The theory note must derive this structure: PP against the last-offer strategy D, the commit/yield 2×2
  game, and the bound S_adv ≤ the optimal-mechanism share.
- **A3, matched budget.** In each generation every control seed spends at least the whole league's games:
  each of its 4 lineages gets max(the largest single-agent spend, the league total / 4).
- **A4, models.** The league agents and the held-out AI authors run on the same model, Claude Fable 5.2.
  The owner switched the project to it on 2026-12-15. Builders, reviewers and auditors may use other tiers.
- **A5, usage.** The owner's Fable usage is limited to about a week's allowance for the whole project. So:
  - mechanical builders and checkers run on cheaper tiers where quality allows;
  - reviews are batched;
  - the coordinator keeps wake-up turns minimal.
