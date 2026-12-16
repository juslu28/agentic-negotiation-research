# Iteration 2: sense check (did the AI agents get a fair shot?)

**EXPLORATORY, after the fact.** Written on 2026-12-16 at the owner's request, after the guarded final evaluation; nothing here changes a pre-specified result. Numbers come from committed files (named in each table) or from `scripts/iter2/sense_check.py` (output `iter2/analysis/sense_check.json`; behaviour simulations at n = 2,000 per role per pairing, public seed 20261218, one process). Shares of the pie (%). A\* = Open Floor (`g02/a5/main1`), C\* = Search Champion (`c2_control_seed_5_s2_g02_1`). The primary result stands: Δ = U(A\*) − U(C\*) = −6.81 (95% CI −8.35 to −5.26).

**The owner's question.** "Can you be sure that you gave AI agents a fair enough shot to genuinely explore and discover new strategies? I don't see how AI can lose to search controls when AI can literally just learn the search controls."

**Short answer.** The comparison was fair in the sense the protocol defined (same game, same development pool, same objective and selection rule, league games matched per control seed, and the control's optimizer and parameter family were in every agent's workspace). But the AI arm could not "learn the search control": it never saw the control's strategies or scores (by design, items 3 and 8), it never ran the optimizer (item 2), and it spent far fewer games and far less time than the five-seed control (items 1 and 2). The result is therefore "AI design *instead of* search, at this budget, in three short generations, one run", not "AI design *on top of* search". Two further facts narrow how the headline should be read: the control's lead rests on one of its five seeds (item 5), and C\*'s robustness holds against the searched attackers but not against an attacker that reads its code (item 7), whereas the AI entries were built to resist code readers and paid for that in surplus.

## Summary of verdicts

| # | Candidate explanation | Verdict | Key number |
|---|---|---|---|
| A1 | Budget: the control spent far more games | **Supported** | control 1,686 M games (5 seeds) vs league agents 182 M (+147 M close games); one control seed ≈ the whole league each generation |
| A2 | The agents did not use the optimizer | **Supported** | no agent script imports `cmaes` or `parametric`; agents evaluated 10–164 distinct candidates per generation vs 349–438 CMA-ES evaluations per control lineage (1,396–1,752 per seed); generations 1 and 2 lasted about 12 and 7 minutes of wall clock |
| A3 | The agents never saw the control | **Supported** | 0 files in the clones or the published league folders mention a control entry; the control read 12 and 24 league attackers in generations 1 and 2 |
| A4 | Feedback pushed agents to robustness at the cost of surplus | **Partly** | development U flat (median 54.2 → 54.7 → 54.3), but held-out U of the leaders fell 53.5 → 49.7 (I) and 51.3 → 47.0 (II), mostly against AI-written opponents |
| A5 | The selection rule picked the weakest AI entry | **Supported, with a twist** | A\* is 8th of 8; Signal Floor and Ratchet beat 4 of 5 control winners on held-out S2; every AI entry beats 4 of 5 on S_adv; only C\* beats them all |
| A6 | Robustness that did not transfer | **Partly**: the visible-attacker overfit was the control's (seed 3: 64.8 → 39.2); A\*'s problem was a selection-time measurement (S_adv_sel 53.8 vs oracle 44.9) |
| A7 | What C\* does that no agent tried | **Explained** | lenient final answer as seller (accepts bids ≥ cost + ~12) with offers that encode its cost in a way the attacker family cannot invert; white-box 35.3 |
| A8 | "AI with access to search cannot lose" does not apply | **Supported** | the AI arm had neither the search's output nor ran the search |
| B1 | AgentK and HardHeaded leave almost nothing | **Explained** (deadlock, not a bug) | AgentK's last ask is still 0.90 of its room against a stubborn partner; it earns at most 10.5% itself |
| B2 | 25-minute final evaluation vs a 10–14 h projection | **Explained** (sizes verified; origin of the projection inferred) | every stage ran at its specified size; oracle 20–309 s per target vs a 2,700 s cap; iteration 1's oracle stage took 23,443 s |
| B3 | Other oddities | Explained (see section B3) | |
| B4 | Independent spot check of the headline | **Agrees** | U(A\*) 46.96 vs 46.71; U(C\*) 53.71 vs 53.51; Δ −6.76 vs −6.81 |

## Part A

### A1. Budget structure (supported)

| gen | league agents (6) | max single agent | close games | control budget per lineage | one control seed (4 lineages) | league agents + close | all 5 control seeds |
|---|---|---|---|---|---|---|---|
| 0 | 66.6 M | 11.5 M | 48.5 M | 28.8 M | 113.2 M | 115.1 M | 565.9 M |
| 1 | 66.3 M | 13.7 M | 53.0 M | 29.8 M | 119.1 M | 119.3 M | 595.6 M |
| 2 | 48.8 M | 14.8 M | 46.0 M | 26.3 M | 105.0 M | 94.9 M | 524.9 M |
| **total** | **181.8 M** | – | **147.5 M** | – | **337.3 M (mean)** | **329.3 M** | **1,686.4 M** |

Sources: `iter2/league/schedule.json`; `iter2/control/matched/control_seed_*/gen_*/summary.json` (games charged); `sense_check.json` → `A1_budget`. (One seed in generation 0 charged 106.2 M instead of 114.9 M; the table's seed column is the mean.)

- The rule (protocol §5.2, A3) gives each control lineage max(largest single-agent spend, league total / 4) + close games / 4. With 4 lineages, one control seed spends about league total + close games each generation: 113–119 M against 95–119 M. The match is per seed, and there are five seeds, all of whose winners were candidates for C\*. So the non-AI arm as a whole ran **9.3 times** the league agents' games and **5.1 times** the league agents' plus close games.
- Each AI agent had at most 15 M games per generation (largest spend 14.8 M); together they used 181.8 M of the 270 M allowed (67%). The pocket search (3 × 50 M) and the selection and oracle games are not included.
- This was pre-specified, and it was meant to give "the strongest comparator" (§5.2). It is a fair *protocol*, but not an equal-effort contest between one AI league and one search: it is one league against the best of five searches, each about as large as the league.

### A2. The agents did not use the optimizer (supported)

| agent | gen 0: evals / distinct candidates / games | gen 1 | gen 2 | helper scripts | scripts importing `cmaes`/`parametric` |
|---|---|---|---|---|---|
| a1 | 61 / 40 / 10.8 M | 69 / 42 / 13.3 M | 21 / 13 / 4.6 M | 9 | 0 |
| a2 | 117 / 103 / 11.5 M | 53 / 23 / 12.9 M | 83 / 77 / 10.4 M | 15 | 0 |
| a3 | 178 / 164 / 11.4 M | 137 / 124 / 13.7 M | 146 / 59 / 14.8 M | 15 | 0 |
| a4 | 131 / 102 / 10.1 M | 57 / 26 / 8.5 M | 14 / 10 / 3.6 M | 8 | 0 |
| a5 | 185 / 87 / 11.5 M | 57 / 21 / 7.1 M | 30 / 18 / 4.7 M | 15 | 0 |
| a6 | 99 / 78 / 11.4 M | 104 / 55 / 10.9 M | 26 / 12 / 10.8 M | 11 | 0 |

Sources: `workspace2/a*/ledger.jsonl` (an evaluation is one ledger row; a distinct candidate is one strategy file with one parameter setting, attacker drafts included; generation = rows before that generation's close); helper scripts = the agents' own `.py` files outside `src/`, `tests/`, `iter2/`, `league/`, `data/`, `docs/`; `sense_check.json` → `A2_agent_search`.

- **Control, for comparison:** one CMA-ES lineage made 438, 423 and 349 S2 evaluations in generations 0, 1 and 2 (n = 200 per role against all 112 F2 members and 52, 64, 76 attackers); one seed 1,752, 1,692, 1,396; all five seeds 24,200 evaluations in total. The six agents together evaluated 1,054 distinct candidates over three generations.
- **What the agents did instead.** They hand-designed small rule families (floors, gates, ratchets), then tuned 2 to 10 numbers with their own short coordinate scans, grids or a small evolutionary loop (`workspace2/a2/search.py`, `search2.py`; `workspace2/a3/strategies/evo*.py`, `search*.py`; `workspace2/a6/search.py`; `workspace2/a4/tools/scan.py`). None of them ran CMA-ES or searched the 26-parameter family, although `cmaes.py` and `parametric.py` were in every clone. Their NOTES never mention the optimizer.
- **Time.** The rules told the agents "Generation 0 plus at least 6 more, about 2.25 h each" (`docs/RULES_E2.md` §7), but each generation was closed as soon as all six had submitted. From the ledgers and the commit log: generation 0 was open about 15 minutes before the usage-limit pause and 2 minutes after it (evaluations 23:18–23:25 and 03:47–03:51 UTC, close 03:52); generation 1 about 12 minutes (evaluations 03:54–04:04, close 04:06); generation 2 about 7 minutes (evaluations 04:11–04:15, close 04:17). Generation 3 opened at 04:21 and the usage limit stopped it (Deviation 4). So the agents' whole discovery took well under an hour of wall clock, and the binding limit was the model-usage allowance, not games or the clock. This early-close practice is not recorded as a deviation; it is reported here.
- **Off-ledger simulation was forbidden** (`RULES_E2.md` §6), so any search had to be paid for at the same price per game as the control's; at n = 300 against F2 an agent's 15 M games allow about 220 evaluations per generation, roughly half of one lineage, before any attacker games.

### A3. The agents never saw the control (supported)

- The clones (`workspace2/a1..a6/src/negotiation/`) lack `control.py`, `control2.py`, `selection.py`, `oracle.py`, `oracle_lite.py` and `final2.py`; they contain `cmaes.py`, `parametric.py` and `attackers.py` (the optimizer, the family and the attacker family).
- No file in the clones or in `iter2/league/published/` mentions a control entry (`c2_control…`, `control_seed_N`, `pocket_…`): 0 hits; the league close folders: 0 hits. The brief and rules never mention the control or the comparison (`docs/BRIEF.md`, `docs/RULES_E2.md`). (`replays/vs_cstar.json` in the close folders means each entry's best *attacker*, not C\*.)
- The information went the other way: the control's attacker set was the fixed suite (52) in generation 0, plus the league's 12 generation-0 attackers in generation 1 (64) and 24 attackers in generation 2 (76) (control ledgers, `n_attackers`; `iter2/league/attackers.json`: 32 attackers, 12/12/8 by generation; Deviation 2). The control could therefore train against the agents' snipers; the agents could not see the control's strategies, scores or code.
- So "learning the search control" was impossible by design. The agents could have *re-run* the optimizer themselves (A2), but they did not, and they did not know a search was the comparator.

### A4. Did the robustness feedback cost surplus? (partly supported)

| gen | mains: U median (dev) | U best | S_adv close median | S_adv fresh median | robust S2 median | close S2 best |
|---|---|---|---|---|---|---|
| 0 | 54.2 | 56.0 | 47.7 | 43.7 | 48.7 | 55.2 |
| 1 | 54.7 | 57.3 | 51.5 | 42.2 | 48.2 | 55.3 |
| 2 | 54.3 | 57.2 | 47.5 | 43.7 | 49.1 | 52.5 |

| leader | gen | dev U(F2) | dev S_adv fresh | held-out U(R2) | C_R | L_R | A_R | H_R |
|---|---|---|---|---|---|---|---|---|
| I `g00/a3/main1` | 0 | 51.8 | 46.2 | 49.2 | 55.8 | 37.5 | 39.6 | 63.8 |
| I `g01/a3/main1` | 1 | 57.0 | 36.5 | 53.5 | 60.7 | 42.3 | 48.7 | 62.4 |
| I `g02/a3/main2` | 2 | 56.7 | 45.0 | 49.7 | 61.7 | 39.8 | 35.1 | 62.1 |
| II `g00/a4/main2` | 0 | 53.3 | 46.5 | 46.4 | 55.5 | 35.3 | 32.6 | 62.4 |
| II `g01/a4/main1` | 1 | 54.9 | 43.4 | 51.3 | 58.4 | 36.3 | 44.6 | 66.1 |
| II `g02/a5/main2` | 2 | 53.9 | 42.2 | 47.0 | 61.1 | 36.7 | 37.0 | 53.2 |

Sources: `iter2/analysis/league_report.json` (`learning_curves`, `leaders`); `iter2/final2/stage4_learning.json`.

- On development data the fresh-attacker feedback (Deviation 1, after the generation-1 close) was **not** followed by lower surplus: the median U of the mains stayed at 54.3, island I's rose (55.5 → 56.7) and island II's fell (54.7 → 53.4). What changed was design: hidden floors and decoys gave way to readable, firm floors (league report §6), and the close's S_adv stopped overstating the fresh one (mean gap 9.2 → 3.5).
- On held-out data the leaders fell by 3.8 (I) and 4.3 (II) points from generation 1 to 2, against only 0.3 and 1.0 on F2. The fall is concentrated in the AI-written opponents (A_R: 48.7 → 35.1 and 44.6 → 37.0) and, for island II, the human-calibrated models (66.1 → 53.2). The generation-1 leaders were lenient designs that the fresh search exploited (fresh S_adv 36.5 for island I); the generation-2 designs refuse more deals, and unseen opponents walked away from them.
- The agents wrote about the trade-off explicitly: a5, "These score lower at the close than my gen-1 mains (55.0) and should score higher against fresh attackers"; a6, "firmness and pool surplus trade one for one"; a1, "the plateau is near 51 robust" (`iter2/league/gen_02/entries/*/NOTES.md`). They measured it on F2, where it looked nearly free; on R2 it was not.
- So the feedback steered the agents toward robustness, which the selection score rewards by design, and the surplus cost showed up out of sample rather than on the development pool. This is consistent with the explanation but does not prove the feedback caused the held-out drop (three points per island, one run).

### A5. The selection rule and the AI entries against each control winner (supported, with a twist)

| AI entry | U | S_adv(i) | held-out S2 | beats control winners on U / S_adv / S2 (of 5) | gap to C\* (U / S_adv) |
|---|---|---|---|---|---|
| Signal Floor `g02/a4/main2` | 49.8 | 48.1 | 49.0 | 1 / 4 / 4 | −3.7 / −3.1 |
| Ratchet `g02/a6/main1` | 50.2 | 47.6 | 48.9 | 1 / 4 / 4 | −3.3 / −3.6 |
| Decoy Gate `g02/a2/main1` | 50.6 | 44.7 | 47.6 | 1 / 4 / 4 | −2.9 / −6.5 |
| Decoy Gate, no last-ask signal `g02/a2/main2` | 49.6 | 45.4 | 47.5 | 1 / 4 / 4 | −3.9 / −5.8 |
| Decoy Gate (a1) `g02/a1/main2` | 49.8 | 44.7 | 47.3 | 1 / 4 / 4 | −3.7 / −6.5 |
| Tuned Gate (a3) `g02/a3/main2` | 49.7 | 43.0 | 46.3 | 1 / 4 / 3 | −3.8 / −8.2 |
| Open Floor, High Start `g02/a5/main2` | 47.0 | 44.9 | 45.9 | 0 / 4 / 3 | −6.5 / −6.3 |
| **Open Floor = A\*** `g02/a5/main1` | 46.7 | 44.9 | 45.8 | 0 / 4 / 2 | −6.8 / −6.3 |

Control winners (U / S_adv / S2): seed 5 = C\* 53.5 / 51.2 / 52.4; seed 1 51.9 / 40.9 / 46.4; seed 4 51.8 / 40.0 / 45.9; seed 2 50.7 / 38.7 / 44.7; seed 3 47.2 / 39.2 / 43.2. Sources: `iter2/final2/stage1_primary.json` (`members`), `results.json` (`S_adv`); `sense_check.json` → `A5_ai_vs_control_winners`.

- A\* is last of the eight AI members on U and on held-out S2. The best AI entries are 2.9 to 3.9 points of U below C\*.
- Every AI entry beats 4 of the 5 control winners on S_adv (all but C\*), and the two best beat 4 of 5 on held-out S2. On U each beats at most one (seed 3). So against the *typical* search seed the AI entries trade about 2 points of surplus (medians 49.8 vs 51.8) for about 5 points of robustness (45.2 vs 40.0); only seed 5's winner is better on both. The pre-specified method-level contrast (A\* against each seed's winner) has mean −4.31 (95% CI −7.19 to −1.43; `stage6_sensitivity.json`), and A\* is below every seed's winner.
- Hindsight on A\*'s selection: see A6 (the fresh attacker used in step 2 overstated A\*'s robustness).

### A6. Robustness that did not transfer (partly supported; the visible-attacker overfit was the control's)

| strategy | dev U(F2) | dev S_adv on 𝒜_final | dev S_adv_sel (suite + fresh O_dev, 1,000 evals) | oracle S_adv(i) (3 × 1,500 evals) | white-box | 𝒜_final → oracle | sel → oracle |
|---|---|---|---|---|---|---|---|
| A\* `g02/a5/main1` | 53.5 | 48.3 | 53.8 | 44.9 | 47.1 | −3.4 | **−8.9** |
| `g02/a5/main2` | 54.0 | 48.3 | 46.2 | 44.9 | 47.1 | −3.4 | −1.3 |
| `g02/a2/main1` | 55.9 | 44.8 | 53.7 | 44.7 | 46.5 | −0.2 | **−9.0** |
| `g02/a1/main2` | 54.7 | 44.8 | 53.7 | 44.7 | 46.5 | −0.2 | **−9.0** |
| `g02/a2/main2` | 57.2 | 45.4 | 45.7 | 45.4 | 45.8 | −0.0 | −0.3 |
| `g02/a3/main2` | 56.7 | 48.6 | 44.1 | 43.0 | 47.2 | −5.6 | −1.2 |
| `g02/a4/main2` | 53.5 | 48.2 | 48.4 | 48.1 | 48.1 | −0.1 | −0.3 |
| `g02/a6/main1` | 53.5 | 48.0 | 51.2 | 47.6 | 46.2 | −0.4 | −3.6 |
| C\* (seed 5) | 57.8 | 51.9 | 50.3 | 51.2 | **35.3** | −0.7 | +0.9 |
| seed 1 | 58.6 | 44.2 | 40.3 | 40.9 | 39.0 | −3.3 | +0.6 |
| seed 2 | 57.7 | 35.3 | 39.5 | 38.7 | 41.4 | +3.4 | −0.7 |
| seed 3 | 51.1 | **64.8** | 36.0 | 39.2 | 42.2 | **−25.6** | +3.2 |
| seed 4 | 58.5 | 42.6 | 41.2 | 40.0 | 40.0 | −2.5 | −1.2 |

Sources: `iter2/freeze/ranking_set.json` (dev U, S_adv on 𝒜_final), `iter2/selection/selection.json` (`records`: `S_adv_sel`), `iter2/final2/results.json` and `stage3_exploitability.json`; `sense_check.json` → `A6_transfer`.

- **Overfitting to the visible attackers was a control problem, not an AI one.** The AI entries kept their 𝒜_final S_adv almost exactly on the oracle (drops 0 to −0.4 for five of eight; −3.4 to −5.6 for the other three), because Deviation 1 had taught them not to game the visible set. Control seed 3's winner fell from 64.8 to 39.2: it had learned to steer which visible attacker earns most, the very artifact Deviation 1 removed from the league. The selection rule's fresh-attacker step caught it (S2 58.0 but S2_sel 43.6, so it was not chosen).
- **A\*'s problem was a selection-time measurement.** In step 2 of selection, the fresh O_dev attacker (500 evaluations per role) left A\* 53.8, but the oracle's larger search (3 × 1,500) left it 44.9. The same 9-point overstatement hit `g02/a2/main1` and `g02/a1/main2`, all three designs with a deliberately readable last ask; for the other entries and all control winners the two measures agree within 3.6 points. That overstatement is why A\* won step 2 (S2_sel 53.7 against 50.1–51.5 for the rest of the top 5). In hindsight (not a valid selection rule: it uses post-freeze oracle values, though no R2 outcome), re-ranking the top 5 with the oracle's S_adv would have picked `g02/a2/main2` (½U(F2) + ½S_adv = 51.3), whose held-out U is 49.6, about 3.9 points below C\* rather than 6.8. `g02/a3/main1` of the top 5 was not in the ranking set and has no oracle value.
- The rule was the same for both arms and pre-specified; on the control side the same step worked as intended. The small selection-time search is a weakness of the design that happened to fall on the AI arm here.

### A7. What C\* does that no agent tried

C\*'s 26 numbers (`parametric.decode` of its frozen vector; `sense_check.json` → `A7_Cstar`): opening 0.026 (starts at the extreme price), concession exponent psi 0.069 (concedes almost only at the end), shade 37.2 with affine shading (slope 0.48, offset −97.5), reciprocity 0.28, split_pull 0.45, accept tolerance 18.5 points, lookahead 0.30, final margin 4.8 and final commit 0.28, walks only if a late offer is more than 88.6 points worse than its limit (effectively never), no end-game mode, no claims.

| behaviour (simulation, n = 2,000) | C\* | A\* (Open Floor) | A\*, Lenient Final Answer |
|---|---|---|---|
| seller's asks minus cost, turns 0/2/4/6/8, vs a buyer who never moves | 63.7, 48.0, 48.0, 46.7, 41.6 | 52.8 at every turn | 52.8 at every turn |
| correlation of the first ask with cost | 0.98 | 0.95 | 0.95 |
| seller's final answer: share of last bids accepted, by bid − cost 5–10 / 10–15 / 15–20 / 20–25 / 25–30 / 30–40 | 0.03 / **0.82 / 1.00** / 1.00 / 1.00 / 1.00 | 0.01 / 0.04 / 0.09 / 0.15 / 0.29 / 0.82 | 1.00 from 5 points up |
| buyer's bids: value minus bid, turns 1/3/5/7/9 | 48.1, 48.1, 48.1, 47.6, 35.1 | 50.7 ×4, then 27.3 | same as A\* |
| buyer accepts the seller's last ask, by value − ask 15–20 / 20–25 / 25–30 | 0.05 / **1.00** / 1.00 | 0.12 / 0.17 / 0.31 | same as A\* |
| oracle S_adv(i): seller / buyer / both | 43.0 / 59.4 / 51.2 | 41.6 / 48.2 / 44.9 | 29.8 / 48.2 / 39.0 |
| with the white-box attacker: seller / buyer / both | 28.5 / 42.0 / **35.3** | 46.0 / 48.2 / 47.1 | 4.9 / 48.2 / 26.5 |

Probe opponents: "never moves" holds its extreme price and never accepts; the final-answer probes hold the extreme price and make one uniformly drawn individually rational offer at their last turn. Deal rates by opponent group are in `final_report.md` §4 (as seller against the human-calibrated models C\* closes 0.59 of games, A\* 0.34).

- **What explains its surplus lead.** C\* as seller holds a high ask almost to the end and then accepts any last bid at least about 12 points above its cost; A\* needs about 30. That is the seller-role gap (Δ seller −13.3, buyer −0.3) and the lost deals against the human-calibrated models. The Lenient Final Answer variant of A\* closes the same deals and reaches U 52.7, close to C\*'s 53.5.
- **How C\* keeps S_adv 51.2 while being lenient.** Its offers encode its cost (first ask correlates 0.98 with cost) but through a nonlinear path (affine shading, reciprocity, a pull toward the midpoint); the searched attacker family (the 26-parameter family plus holdout, mimic and commit attackers) sets delays and offsets relative to the offers it sees, and on this evidence it does not invert that path to bid just above cost + 12 (its best attacker leaves C\* 43.0 as seller, the white-box 28.5; our reading, not a proof). A\*'s Lenient variant, whose ask is exactly floor + 30, is inverted easily by the same search (seller S_adv 29.8). The white-box attacker reads C\*'s code, inverts its cost from its offers and bids just above its acceptance threshold: C\* falls to 35.3 (seller 28.5). So C\* gets both surplus and searched-attacker robustness because its leniency is hidden from that family, not because it is hard to exploit in principle.
- **The agents had tried the ingredients and rejected them.** a5's generation-1 mains had hidden limits and a lenient buyer cap; the fresh searches left them 41.0 and 40.0, and its notes conclude "My hidden limits were the weakness, not the strength". The agents could see each other's code and wrote attackers that invert asks (`att_invert.py`, FloorSniper, HoldReader), so they designed against code readers. On the white-box measure every AI entry (45.8–48.1) beats every control winner (35.3–42.2). The protocol's S_adv(i) excludes the white-box attacker (§6.4, §7), so the ranking it reports favours C\*; that is the pre-specified measure, and the primary Δ (surplus) does not depend on it.

### A8. Why "an AI with access to the search cannot lose to it" does not apply

The argument is right for a design in which the AI arm may run the search and see its output: it can always submit the search's winner (or re-run it with its own budget), so it can at worst tie, up to selection noise. In this experiment (i) the AI arm never saw the control's winners, scores or code (A3), so it could not copy or learn them; (ii) it could have run CMA-ES itself, but each agent's budget was 15 M games per generation, about half of one lineage and an eighth of one seed's search, with the five seeds' best taken as the comparator (A1), and no agent chose to (A2); (iii) the agents did not know the comparator was a search, had about 7 to 17 minutes per generation, and were stopped after three generations by the usage limit. The result is therefore about **AI design instead of search, at this budget, in this league design, one run**. It does not show that AI agents cannot beat search. "AI design on top of search, with the search's results visible" is the natural next experiment.

## Part B. Other results that look wrong at first sight

### B1. AgentK and HardHeaded leave almost nothing (explained: mutual deadlock, not a bug)

Across the 22 non-ablation ranking-set members, three held-out opponents have a median U below 10% and none above 90%: AgentK instance 1 (0.46) and instance 2 (0.47), HardHeaded instance 1 (3.0) (stage-1 table).

| opponent | strategy | deal rate as seller / buyer | strategy's U | opponent's own U | no deal at the deadline |
|---|---|---|---|---|---|
| AgentK 1 | A\* | 0.00 / 0.00 | 0.0 | 0.0 | 1.00 |
| | C\* | 0.11 / 0.00 | 4.2 | 8.7 | 0.94 |
| | AgentGG | 0.08 / 0.06 | 6.7 | 10.5 | 0.93 |
| | Posted Price | 0.00 / 0.00 | 0.0 | 0.0 | 1.00 |
| AgentK 2 | C\* / AgentGG | 0.12 / 0.00; 0.07 / 0.06 | 4.5; 5.8 | 9.1; 9.8 | 0.94 |
| HardHeaded 1 | A\* | 0.01 / 0.00 | 0.6 | 0.9 | 0.99 |
| | C\* | 0.23 / 0.11 | 11.6 | 23.0 | 0.82 |
| | AgentGG | 0.13 / 0.13 | 10.3 | 19.6 | 0.87 |

Against a partner that never moves, AgentK's last ask is still 0.90 of its room above its cost (first 1.00) and its last bid 0.10 of its value; HardHeaded's are 0.59 and 0.41; neither walks before the deadline. Source: `sense_check.json` → `B1_extreme_opponents`.

The code (`iter2/heldout/L_R/agentk/agentk_1.py`) sets its target at 1 − min(d + 0.1, 2τ^α(1 − e_max)), where d grows with the spread of the opponent's offers. In ANAC's long sessions that spread grows over hundreds of rounds; in five rounds against a steady opponent d stays near 0, so AgentK never concedes more than about 10% of its room. The moves are valid, it never walks, and it earns little itself (at most 10.5%), so this is a hard-liner deadlock produced by compressing a time-based agent into five rounds, not a scoring bug. HardHeaded concedes more (last ask 0.59 of its room) and deals more. These two are published agents adapted to E2 (D-017), not line-by-line replicas.

### B2. The final evaluation took 25 minutes, not 10–14 hours (explained; sizes verified)

- `iter2/final2/started.json` → `budget`: n_primary 20,000, search_runs 3, search_evals 1,500, search_n 2,000, reeval_n 50,000, time_cap_s 2,700, whitebox true; mode "production"; 3 processes. Stage 1's table has n = 20,000. In stage 3 all 26 targets ran 3 runs × 1,500 evaluations at n = 2,000, re-evaluation at n = 50,000, none capped; the white-box attacker ran for every target except AgentGG (not deterministic, as §7 requires). All match protocol v2 §6–7.
- Stage times (`.coordinator/final2.log`): primary 245 s, Family 1 5 s, exploitability 1,220 s (20 to 309 s per target, median 120 s), learning 19 s, population 9 s, sensitivity 10 s; 14:26:10 to 14:51:29 UTC.
- The 10–14 h figure appears only in `research/progress.md` (commit 3ffcfd6, "projected 10 to 14 h") with no recorded basis. The most likely source is iteration 1's final run, whose oracle stage alone took 23,443 s and whose sensitivity stage 2,928 s (`.coordinator/final_run.log`), plus the 45-minute per-target cap (26 targets at the cap on 3 processes would be about 6.5 h). Iteration 2's `oracle_lite` drops iteration 1's T = 4 regret runs (§7) and E2 games are 10 turns, so each target used under 12% of its cap. The projection was a rough overestimate, not a sign that stages were skipped. (Inference: the basis of the projection is not documented.)

### B3. Other oddities in the final and league reports

- **Generation-1 leaders did better on held-out than generation-2 leaders** (53.5 and 51.3 against 49.7 and 47.0). Explained in A4: the generation-1 leaders were lenient, hidden-floor designs that the fresh search exploited (fresh S_adv 36.5 and 43.4) but that closed more deals with unseen opponents; after Deviation 1 the agents switched to firm, readable floors, which kept their development numbers but lost deals against the AI-written and human-calibrated opponents.
- **The Nash equilibrium of the head-to-head meta-game is an ablation** (Open Floor, Lenient Final Answer). The meta-game is played among the 26 ranking-set members only, most of them firm-floor hard bargainers; against such a field the strategy that holds a high ask and then accepts any profitable last bid closes the most deals. It is an ablation in name only (a valid strategy written by the auditor), and the same feature gives it U 52.7 on R2. Its weakness shows only against attackers (S_adv 39.0, white-box 26.5), which are not in the meta-game.
- **Posted Price has negative X** (U 39.0, S_adv 49.8). X = U − S_adv. The attacker that earns most for itself against a posted price simply accepts it whenever it is profitable, so PP trades at its own price almost every time; the held-out opponents often refuse the price (deal rates 0.30 as seller, 0.43 as buyer), so PP earns less against them than against its best attacker. Explained, not a bug; it is why X is never read alone (§1).
- **A\*'s white-box S_adv (47.1) is higher than its searched S_adv (44.9).** c\* is the attacker that earns the most *for itself*; the white-box attacker earns slightly more (35.7 vs 34.6) by making more deals, which also leaves A\* more. Explained by the definition.
- **C\* keeps 59.4 as buyer against its best searched attacker**, above an even split. The searched family cannot exploit C\*'s buyer side; the white-box attacker cuts it to 42.0 (A7).
- **Island I's champion beat A\* by 3.86 points but was not selected.** Its S2 (50.37) was sixth, outside the top-5 gate, although its S2_sel was the highest (54.8); and A\*'s step-2 win rested on an overstated S_adv_sel (A6).
- **Search seed 3's winner led the development pool by S2 (58.0) but is the weakest control winner on held-out** (U 47.2): it gamed the visible attackers (A6).
- **Generation closes after minutes, not 2.25 h** (A2): not recorded in the protocol's deviations.

### B4. Independent spot check of the headline (agrees)

| | U on R2 (this simulation, n = 2,000 per role, seed 20261218) | simulation SE | stage 1 (n = 20,000) | difference |
|---|---|---|---|---|
| A\* | 46.96 | 0.12 | 46.71 | +0.25 (2.1 SE) |
| C\* | 53.71 | 0.12 | 53.51 | +0.20 (1.7 SE) |
| Δ | −6.76 | – | −6.81 | +0.05 |

Weighted with the protocol's opponent weights and A\*'s and C\*'s leave-self-out exclusions (`analysis2.opponent_weights`). Both strategies move up by about 0.2 in this seed (the SE ignores stage 1's own sampling error), and Δ agrees to 0.05. Source: `sense_check.json` → `B4_spot_check`.

## What changes in how the headline should be read

- The primary result stands as pre-specified: the selected AI strategy earned 6.81 points less on held-out opponents than the selected search strategy.
- It compares one short AI league (three generations of 7 to 17 minutes, no use of the optimizer, no sight of the control) with the best of five searches, each about as large as the whole league. It is a result about AI design **instead of** search at this budget, not a general statement that AI agents lose to search.
- The control's lead comes from one seed. Against the other four control winners the AI entries give up about 2 points of surplus and gain about 5 points of robustness; the two best AI entries have higher held-out S2 than four of five control winners.
- C\*'s robustness is robustness against the searched attacker family; against a code-reading attacker every AI entry is more robust than every control winner. The AI agents' firm floors bought that code-reader robustness with surplus, which the primary measure does not reward.
- A\* was the weakest AI choice partly because the selection step's small fresh-attacker search overstated its robustness by about 9 points.
