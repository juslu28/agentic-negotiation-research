# Iteration 2: independent fact-check of the paper, overview, README and analysis reports

Date: 2026-12-16. Checked: `report/report_v2.md`, `report/overview_v2.md`, the iteration-2 part of `README.md`,
`iter2/analysis/final_report.md`, `iter2/analysis/league_report.md`, `report/strategies_v2.md` (working-tree
version, which the website agent is editing). Ground truth: `iter2/final2/*.json` and `summary.md` (never
re-run; `python scripts/final2.py verify --seeds iter2/freeze/seeds_revealed.json` passes: Manifest 1 181 files,
Manifest 2 72 files, 6 stage files match), `iter2/freeze/`, `iter2/selection/`, `iter2/league/` closes and
NOTES, `research/protocol_v2.md` (section 11, Deviations 1 to 7), `research/decisions.md`, the strategy code,
and iteration 1's `report/report.md`.

About 500 claims were checked (every number in the paper and overview against the stage, selection, league
or analysis files; every effect direction and label; every strategy description against its code; commit
hashes with `git log`; the verify command by running it). Both analysis scripts were re-run before any change:
`scripts/iter2/final_analysis.py` and `scripts/iter2/league_report.py` reproduced their committed outputs
(Markdown, JSON and all figures) byte for byte.

## Discrepancies and fixes

| # | Document | Where | Claim | Source value | Fix applied |
|---|---|---|---|---|---|
| 1 | `final_report.md` | §2, method-level row; Facts | "median −5.10 … | −7.19 to −1.43" | the interval belongs to the five-seed **mean** −4.31 (`stage6_sensitivity.json` `method_level.centre`, `.ci`) | script now prints "mean −4.31 (median −5.10, range …) | −7.19 to −1.43 (for the mean)"; Facts line likewise; regenerated |
| 2 | `final_report.md` | §5 | "has the same top 5 in the same order" | stage 5 order: agentk-1, agentk-2, hardheaded-1, **zeuthen-2, hardheaded-2**; the 22-member list has hardheaded-2 4th, zeuthen-2 5th | script computes the comparison: "the same top 5 in a different order"; regenerated |
| 3 | `final_report.md`; paper §5.7 | §5; §5.7 | "Eight of the ten hardest are published agents" | 7 of 10 in both lists (Hardliner and Tit-for-Tat are common tactics, `ar-q07-3` AI-written) | script counts them ("Seven …"); paper "Seven of the ten" |
| 4 | `final_report.md` | §3 "Plainly"; Facts | 7.5% over Signal Floor (4.4% to 10.9%), "both below 10%" | the interval reaches 10.9% (`final_report.json` `ten_percent_descriptive`) | "both point estimates below 10% (the Signal Floor interval reaches 10.9%, so a gap slightly above 10% is not excluded)"; recommendation "(with that caveat)"; Facts line gains the interval |
| 5 | paper | §8, §5.1 | "Six deviations followed"; the power projection "Also noted, not a numbered deviation" | protocol §11 has Deviation 7 (15:50 UTC: projection not recorded at the freeze) | "Seven deviations"; Deviation 7 paragraph in protocol wording; §5.1 cites "(Deviation 7)" |
| 6 | overview | "Where to read more" | "all six departures from the plan" | seven | "all seven" |
| 7 | paper | §10 table | iteration 1: "Superior", "below the margin" | Δ = 0.647 is above the 0.5 margin; the **interval** straddles it (`report/report.md` abstract, §9) | "\"Superior\"; the interval straddles the 0.5-point margin" |
| 8 | paper | §7 table, Open Floor | "Fixed ask at a hidden floor + 30" | ask = floor + 30, so the floor is readable (`open_floor.py` docstring: "Nothing is hidden"); §5.3 calls it a readable-floor strategy | "Fixed ask at its floor + 30, so the floor can be read" |
| 9 | paper | Abstract | Signal Floor named as best-balanced tier-2 strategy, no caveat | C\* over Signal Floor 7.5% (4.4% to 10.9%) | caveat added: "a gap above 10% is not excluded" |
| 10 | paper | §4.1 | published agents and H_R presented as unseen without the protocol's stated limitation | protocol §4: 9 of 12 R2 published families are iteration-1 families with public names (only the code hidden); H_R was revealed in iteration 1 (firewall only) | one sentence added |
| 11 | paper | §5.9 | "entered the overall top 5 by S2" | the top 5 is the league pool's (`selection.md`, A\* table) | "the league's top 5" |
| 12 | paper | §4–6 | undefined terms for a first-time reader (CMA-ES, Holm, Fieller, ablation, fingerprint distance, replicator dynamics) | — | short glosses at first use |
| 13 | overview | callout | Signal Floor "is the best strategy here that a person can carry out with a cheat sheet" | best by held-out balance only (tier-2 by U: Shaded Slow Conceder 51.2, Lenient Final Answer 52.7); after-the-fact | "has the best balance of gains and robustness among … (an after-the-fact finding)" |
| 14 | overview | Signal Floor, seller note | "The two step-downs are each a quarter of the gap … here 7 points" | round 4 asks floor + 4 steps (92, a drop of 2 from 94), round 5 floor + 3 steps (85) (`signal_floor.py`) | note rewritten: "Your round-4 ask is your floor plus four steps (64 + 28 = 92) and your round-5 ask your floor plus three steps (85)" |
| 15 | overview | Signal Floor, buyer | low bid (8) and round-4 bid (15) given without a rule | C − 4D and C − 3D, D = (C − L)/4 rounded down, L = 10% of value | rule added; rounding rule ("in your favour") added for both roles |
| 16 | overview | Pocket Rule | "Open … 3% of the way toward your limit [= floor]. Each round, move 18% of the remaining distance" | code opens toward the walk-away price (cost rounded up / value rounded down), and the schedule is F + (x0 − F)·0.82^k from the unrounded figure (`tactics/pocket.py`); as written it matches the code in 8–9% of games | rewritten; the new text matches the code in 100% of games (below) |
| 17 | overview | "What is not known" | "three generations, not the eight planned" | protocol: up to 8 generations or the deadline | "out of up to eight allowed" |

No error was found in `league_report.md` (all quotes found in the agents' NOTES.md; novelty, hall-of-fame and
search-effort figures match the close files) or in the iteration-2 part of `README.md` (numbers, commits
59bcfc2, da068bc, 7e0c316 and the verify command checked). Rule compliance: "pre-specified" only (no
"pre-registered"); no novelty claim; H opponents always called synthetic models; no money values; no model
names or IDs in the iteration-2 documents (the protocol itself names the model, which is outside this check);
uncertainty is opponent-level; the negative primary result comes first and is not softened; exploratory items
are labelled.

### `report/strategies_v2.md`: open (generated by the website agent's script from `app/data/strategy_names_v2.json`, not edited here)

| # | Entry | Problem (from the simulation below) | Suggested fix |
|---|---|---|---|
| S1 | Pocket Rule | opens "toward your floor" (code: toward the walk-away price) and reads as "18% of the gap from the rounded ask"; 8.2% (seller) / 9.3% (buyer) of games agree | use the overview's new wording (100%) |
| S2 | Ratchet (buyer) | "44% of B", "94% of B": code uses 7/16 and 15/16 (43.75%, 93.75%); 88.4% of buyer games agree | "7/16 of B; 3/4 of B; 15/16 of B" (100%) |
| S3 | Shaded Slow Conceder | "Ask 100 in rounds 1-3" (round 3 is often 99), 13%/55% and 5%/29% are rounded fractions; 46.4% / 66.3% | seller rounds 2–5: 0.05%, 1.7%, 13.2%, 55.5% of the way; buyer rounds 3–5: 5.3%, 28.5%, 100% (100%) |
| S4 | Decoy Gate (a2 main1) | missing: never ask below the best bid so far, never bid above the lowest ask so far; round-5 seller acceptance (bid ≥ the lower of its ask and cost + 90% of the room) and accepting a bid of 100 in round 1; 99.0% / 89.1% | add the three rules (99.95% / 100%) |
| S5 | Decoy Gate (a1) | buyer lacks the lowest-ask rule; 99.9% / 94.3% | add it (100%) |
| S6 | Decoy Gate (a2, no last-ask signal) | as S4, plus the round-5 floor ask when the best bid is far below; 98.5% / 89.1% | as S4 |
| S7 | Open Floor, Decoy Gate | described as keeping a "hidden floor"; the paper and league report call these readable-floor strategies (last ask = floor + 30) | align the wording |

The random opponents used below ask below the buyer's bids far more often than real opponents do, so S4–S6
overstate how often the missing rules matter in practice.

## Cheat-sheet agreement (simulation)

`research/audits/iter2_factcheck_cheatsim.py` (`PYTHONPATH=src`, one process, about 5 s): the real strategy plays
2,000 games per role against each of two random opponents (uniform individually rational prices; one accepts
12% and walks 1% of the time, one never accepts); at every turn the cheat sheet, coded as written, is asked
for its action in the same state. Agreement = same action and, for offers, the same price. Games that end
before the strategy moves are not counted (seller 4,000 games, buyer 3,975).

| Cheat sheet (document) | Strategy | Seller: games / decisions agreeing | Buyer: games / decisions |
|---|---|---|---|
| Signal Floor (overview; `strategies_v2.md`) | `g02/a4/main2` | 100% / 100% | 100% / 100% |
| Open Floor (`strategies_v2.md`; paper §5.6) | `g02/a5/main1` | 100% / 100% | 100% / 100% |
| Open Floor, Cheat-Sheet Version | `derived/a_star_distilled` | 100% / 100% | 100% / 100% |
| Open Floor, High Start | `g02/a5/main2` | 100% / 100% | 100% / 100% |
| Last-Minute Ultimatum | `holdout(20)` | 100% / 100% | 100% / 100% |
| Last Word | `D_E2` | 100% / 100% | 100% / 100% |
| Posted Price | `PP_E2` | 100% / 100% | 100% / 100% |
| Pocket Rule, as written in `strategies_v2.md` and the old overview | `pocket_pocket_seed_3` | 8.2% / 49.8% | 9.3% / 42.6% |
| Pocket Rule, opening fixed only | same | 90.4% / 98.2% | 91.5% / 98.2% |
| Pocket Rule, new overview wording | same | 100% / 100% | 100% / 100% |
| Ratchet (`strategies_v2.md`) | `g02/a6/main1` | 100% / 100% | 88.4% / 97.5% |
| Ratchet with 7/16, 3/4, 15/16 | same | 100% / 100% | 100% / 100% |
| Decoy Gate (a2 main1) | `g02/a2/main1` | 99.0% / 99.8% | 89.1% / 97.6% |
| Decoy Gate (a1) | `g02/a1/main2` | 99.9% / 99.98% | 94.3% / 98.6% |
| Decoy Gate (a2, no last-ask signal) | `g02/a2/main2` | 98.5% / 99.7% | 89.1% / 97.6% |
| Shaded Slow Conceder | `CSB_E2` | 46.4% / 88.2% | 66.3% / 92.6% |
| Shaded Slow Conceder, exact fractions | same | 100% / 100% | 100% / 100% |

The ablation and Never Trade cheat sheets were checked by reading the code only.

## Claims not verified

- C\*'s plain-language behaviour beyond its decoded parameters ("partly mirrors", "practically never walks";
  "about 10.5 points above cost" is the mean over the cost prior, 10.5, and is lower for costs above about 62
  where its target is capped at 100); the descriptions of the Search Winners for seeds 1–4, AgentGG, AGD and
  Tuned Gate in `strategies_v2.md` and paper §7 (tier 3, no simulation).
- The agents' paraphrased lessons in paper §6 beyond the quoted sentences (the quotes were found).
- Literature statements in paper §2 (carried over from iteration 1's review; not re-checked against sources).
- "The audit found no cross-island copying" and the kin-screen verdict (taken from the audit files).

## Verdict

The headline numbers of every document match the guarded final evaluation exactly: Δ = −6.81 (−8.35 to −5.26),
"no meaningful advantage (worse)", U 46.7 against 53.5, the Family 1 table, S_adv, the white-box values, the
strata and roles, and the learning results. The negative primary result is stated first and plainly, and
the exploratory items are labelled. The errors found were secondary: a mispaired interval and two wrong
statements in the analysis script (fixed and regenerated), a missing seventh deviation, one wrong count, a
loose description of iteration 1's verdict, one "hidden floor" that contradicted the paper's own reading,
missing caveats on the Signal Floor recommendation in the abstract, the analysis and the overview callout, and
overview cheat-sheet text that did not let a reader reproduce the strategy (the Signal Floor step note and the
Pocket Rule, the latter matching the code in under 10% of games as written; both now 100%). The generated
strategy guide still has inexact cheat sheets for the Pocket Rule, Ratchet, Shaded Slow Conceder and the three
Gate entries (S1–S7); they are left for the website agent because the guide is generated from files outside
this check. With those fixes made there, the documents can be relied on.

## Follow-up (after the website agent's commit 91b5f03)

**Cheat sheets re-checked.** I encoded each sheet again from the text in `report/strategies_v2.md` (generated from
`app/data/strategy_names_v2.json`) without reading the site agent's test: `research/audits/iter2_factcheck_cheatsim2.py`,
2,000 games per role against each of 2 random opponents, same method as above. Results are given as the share of
games matched and the share of decisions matched:

| Sheet | Seller | Buyer |
|---|---|---|
| Signal Floor (`g02/a4/main2`) | 100% / 100% | 100% / 100% |
| Open Floor (`g02/a5/main1`) | 100% / 100% | 100% / 100% |
| Pocket Rule (`pocket_pocket_seed_3`) | 100% / 100% | 100% / 100% |
| Ratchet (`g02/a6/main1`) | 100% / 100% | 100% / 100% |
| Shaded Slow Conceder (`CSB_E2`) | 100% / 100% | 100% / 100% |
| Decoy Gate (`g02/a2/main1`) | 100% / 100% | 100% / 100% |
| Decoy Gate (a1) (`g02/a1/main2`) | 100% / 100% | 100% / 100% |
| Decoy Gate (a2, no last-ask signal) (`g02/a2/main2`) | 100% / 100% | 100% / 100% |

This closes items S1–S7. No change to `strategy_names_v2.json` or `tests/test_cheat_sheets.py` was needed.

**Site text** (`index.html`, `plan.html`, `guide.html`, `study.html`, the strings in `ui.js` and `recommend.js`,
and `research.findings` in `hagglelab.json`).

All numbers match `final_report.md`/`.json` and the stage files:
- U 46.7 against 53.5, Δ −6.8 (CI −8.4 to −5.3), 124 opponents, S_adv 44.9 against 51.2;
- without H, −3.6 (CI −5.7 to −1.5);
- the 10% rule at 7.5% (4.4% to 10.9%), labelled EXPLORATORY, and Pocket Rule at 11.1% (4.7% to 18.1%);
- the hardest opponents, AgentK 0.5, HardHeaded 4.4 and Zeuthen 7.5;
- Signal Floor's 49.8 / 48.1.

The negative result is the first finding shown. The site contains no model names, no "pre-registered" and no money
values for payoffs.

Fixed:
1. `index.html` lede and meta description: "tested in thousands of AI-versus-AI haggles" was wrong. The final test
   alone was millions of simulated games, and the opponents are computer programs, only some of them AI-written.
   It now reads "millions of simulated haggles between computer programs".
2. `index.html` and the `study.html` caption: "models of human hagglers" now reads "synthetic models … (not people)".
3. `ui.js`, the 10%-rule finding:
   - The title now says "within about 10%".
   - The text now says the interval reaches above 10%, so the margin is not certain.
4. `ui.js`: "published negotiation agents from research competitions" was wrong, because Zeuthen is a classic
   concession model, not a competition agent. It now says the first two won international competitions.
5. `ui.js`: the robust score is now worded as in the analysis: half surplus, half the share kept against the
   toughest attacker, freshly searched attackers included.
6. `ui.js`: "is the best plan a person can follow by hand" was an overclaim. It now says "best balance … (worked
   out after the test, exploratory)".
7. `plan.html` had no "not advice" label. Its footer now says the plans come from a simulation of one simple game,
   were not tested on people, and are not advice for real deals.

**Playwright check** (local static server).
- The default flow recommends **Signal Floor**: buyer, walk-away 9,500, range 8,000–11,000, every other control
  left at its default.
- The plan page's five rounds match the Python strategy, run through the engine against an opponent that never
  moves, at the same scaled value:

| Example | Scaled value | Python prices (0–100) | Site prices | Agreement |
|---|---|---|---|---|
| Signal Floor buyer | 50 | 6, 6, 6, 12, 30 | $8,180, 8,180, 8,180, 8,360, 8,900 | exact |
| Signal Floor seller, bike example (walk-away 150, range 140–260) | 8.33 | 91, 91, 91, 89, 78 | $249, 249, 249, 247, 234 | exact |
| Car example ("pro" opponents), which recommends Ratchet, buyer | 50 | 0, 10, 18, 23, 25 | $8,000, 8,300, 8,540, 8,690, 8,750 | exact |

- `scripts/site/smoke_test.mjs` passes. Its screenshots were not committed.

**Tests.** `pytest tests/test_hagglelab_data.py tests/test_hagglelab_js.py tests/test_vercel_config.py
tests/test_cheat_sheets.py`: 55 passed.
