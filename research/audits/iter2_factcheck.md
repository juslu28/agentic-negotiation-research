# Iteration 2: independent fact-check of the paper, overview, README and analysis reports

> Note (2026-12-20): paper section numbers below refer to `report/report_v2.md` as it stood when each entry was
> written (before revision 3 of 2026-12-18). Mapping to the current paper: §4.6 -> §4.5; §4.7 -> §4.6; §5.2 Family 1 -> §5.3; §5.3 exploitability -> §5.6; §5.4 10% rule -> §5.7; §5.5 population view -> §5.8; §5.6 by group and role -> §5.4; §5.7 hardest opponents -> §5.9; §5.8 variation across groups -> §5.10; §5.9 transfer and selection in hindsight -> §5.11; §5.10 ablations -> §5.12; §6 discovery -> §5.13 and Appendix D; §7 strategies -> §4.8; §8 deviations -> Appendix A; §9 fair shot -> §6 Discussion; §10 limitations -> §7; §11 comparison with iteration 1 -> Appendix B; §12 future directions -> §8; §13 reproducibility -> "Reproducibility and data availability". Plain names: Search
> Champion / Search Winner, Seed k -> Computer-Tuned Champion / Computer-Tuned Run k. The entries are unedited.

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

## Final run-through (documents)

Date 2026-12-16, after the owner asked for a full run-through from the experiments to the paper and the site.
Four read-only auditors reported findings; the documents fixer checked each one against the source files before
changing anything. Site files (`app/`, `scripts/site/`, `report/strategies_v2.md`, `docs/hagglelab_data.md`) are
handled by the site fixer. No result file, frozen file or experiment was changed; no evaluation was re-run.

**Fixed.**

| Id | What was wrong | What changed |
|---|---|---|
| A-02, B-02, B-03, C-21 | Paper §9 and `sense_check.md` (A2, B3) said the early generation closes were "not recorded as a deviation", but they are Deviation 8 (protocol §11, paper §8). | The three sentences now say the sense check found the practice and that it is recorded as Deviation 8. |
| A-03, B-01 | Paper §9 and `sense_check.md` A1 gave one control seed's spend as 113–119 M games per generation; generation 2 charged 104,979,200 per seed (`iter2/control/matched/*/gen_02/summary.json`) and seed 4's generation 0 was 106.2 M. | "105–119 M against 95–119 M; seed means 113, 119 and 105 M in generations 0, 1 and 2, against 115, 119 and 95 M" (`sense_check.json` A1). |
| A-04, D-04 | Every deviation's stated time was later than the commit that first recorded it (git log -S: 155e94f 04:06, 0baffd6 11:49, 4fd988b 12:09, b43a52c 15:04, 9ca17da 15:12, 783dd26 16:14); Deviation 3's heading did not cover the dry-run fixes of 14:15–14:22 (5309423); D-020 said "no answer by 12:00 UTC" in a commit made at 11:49. | Protocol §11: a dated "Correction" sentence appended to each of Deviations 1 to 8 (headings unchanged). Paper §8: commit times, with a note that they are commit times. `decisions.md` D-020: a dated correction sentence appended. |
| A-05 | Not explained: version (ii) of S_adv (with league attackers) is higher than version (i) for three members. | Paper §5.3: Last Word 40.8 → 50.6, AgentGG 44.9 → 48.8, Tuned Gate (a3) 43.0 → 48.4 (`stage3_exploitability.json`), with the reason (S_adv uses the attacker that earns most for itself; protocol §1). |
| A-06 | "lost 3.8 and 4.3 points" was a difference of rounded values. | 3.9 and 4.4 (53.54 − 49.68; 51.35 − 46.99; `stage4_learning.json` `per_leader`). |
| A-07, D-14 | `sense_check.py`'s docstring said it writes `sense_check.md`; it writes only the JSON. | Docstring corrected; `sense_check.md` now opens with "Hand-written from `sense_check.json`". The script was re-run: `sense_check.json` is byte-identical. |
| A-08 | Not explained: `g02/a1/main1` ranked 2nd at the generation-2 close but last of the 12 mains in the selection rescore. **The auditor's proposed conclusion ("the choice of A\* is unaffected", via an upper bound on S2_sel) was not adopted**: adding attackers can raise S_adv (A-05), so no such bound holds, and without the tie rule its rescore S2 would be 52.41 (`S2_no_tie`, `rescore.json`), 2nd of 12, inside the top-5 gate in place of A\* (5th, 50.89). | `scripts/iter2/league_report.py` computes the comparison from `gen_02/close/leaderboard.json`, `selection/rescore.json` and `selection/selection.json` and writes it to `league_report.md` §1 and `league_report.json` (`close_vs_selection`), labelled EXPLORATORY; the paper's §5.9 states it. The selection followed the pre-specified tie rule; its S2_sel was never computed, so whether it would have been chosen is unknown. |
| B-04, D-15 | Paper §9 and `sense_check.md` (A7, summary table) said C\* accepts bids "about 12" above cost and A\* "about 30"; §5.3 and §5.6 say 10.5 and 25.2. | Now 10.5 (`final_report.json` `C_final_threshold_minus_cost_approx` 10.458) and A\*'s floor 25.2 on average (`A_final_floor_minus_cost_mean`), adding that A\* accepts most bids only from about 30 up (`sense_check.md` A7 table: 0.29 at 25–30, 0.82 at 30–40). |
| B-05 | Overview: "each AI agent's best strategy gave up about 2 points ... for about 5" is a comparison of medians. | Reworded as medians (49.76 vs 51.80 U; 45.17 vs 40.04 S_adv; `final_report.json` `population`). |
| B-06 | Overview: "full cheat sheets for all 26 strategies"; only the 17 tier-1 and tier-2 strategies have one. | "Descriptions of all 26 strategies, with cheat sheets for the 17 that a person can follow by hand". |
| B-07 | `sense_check.md` B3: Decoy Gate's S2 50.37 was called sixth; it was ninth of the 12 (`selection.json`). | "ninth of the 12 active entries". |
| B-08 | Paper §5.8 did not say why results differ by opponent group. | Added (EXPLORATORY) the per-class stratum means from `final_report.md` §5 and the reason (hard-liners in L_R, firm floors in A_R; the same pattern in every class). The auditor's sentence "the common tactics and the synthetic chat models concede" was left out (no source). |
| B-09 | Paper §4.6 omitted the audit results. | Added: transcript audit (no disqualifying hits, no web or GitHub tools; 4 shared-scratch hits, not disqualifying; the auditor's "no hits in any class" was corrected to this), code audit, builder audit (one `ls heldout/L_R`, no file opened). |
| B-10 | Paper §5.5 omitted Nash averaging and the 0.5% replicator basin. | Added: the rest end at Tit-for-Tat; Nash averaging's mixture is Posted Price 0.5 and Never Trade 0.5, not unique (`stage5_population.json`). |
| B-11 | Paper §6 had no learning comparison for the control arm. | Added the control seeds' best S2 by generation (rises of 0.0 to 5.5; seed 5: 55.7, 56.6, 56.9; `league_report.md` §5), with its caveats. |
| B-12 | Paper §10's list of exploratory items was incomplete. | Now lists 5.4, 5.5 (mean difference), 5.6 (mechanism, Δ_unseen, top-U(F2)), 5.8, 5.9 and 9. |
| B-13 | Paper §5.5 table caption implied "best on held-out". | Caption: best by development S2 (the ranking set's "best entry of agent"), noting a5 and a2. |
| B-14 | Figure 7 caption described one line; the figure has overall, per-group and F2 lines. | Caption corrected. |
| B-15 | Figure 5: labels beside the wrong points (C\*, seed 3; Posted Price over Tit-for-Tat). | `final_analysis.py` places each label in an empty area with a leader line to its own point; re-run: only `final_transfer.png` changed. |
| B-16 | The brief asks whether the research should be simplified further; nothing answered it. | Paper §12: the game need not be simpler; the next step is to add breakdown risk. |
| D-01 | README told readers to build the site data with `--placeholder` (fake scores). | README gives the real build: `PYTHONPATH=src python scripts/site/build_hagglelab.py`. |
| D-02 | README said iteration 1 verifies at HEAD; `verify_final.py` at HEAD reports a `core.py` mismatch. | README says eight hashed source files were extended and gives the check at commit bdb3f24 (re-run here from `git archive bdb3f24`: 65 + 77 files and 6 stage files verified). |
| D-05 (part) | AI model names in `research/progress.md` (history lines). | Replaced with neutral terms. The protocol, design and decisions parts are escalated (see below). |
| D-06 | CURRENT STATE in `progress.md` still held pre-discovery instructions as top-level bullets. | Moved under a heading "Earlier state (...): iteration-2 discovery (history, superseded)" with a one-line note. |
| D-07 | `progress.md` gave the white-box share for C\* only. | Adds A\* 47.1 (`stage3_exploitability.json` `S_adv_whitebox` 47.063). |
| D-09 | README had no commands for iteration 2's analyses and did not mention the sense check. | Added the analysis line and a command block. |
| D-10 | README test count "about 700". | "about 930" (`--collect-only -m "not slow"`: 929 of 942). |
| D-11 | README omitted `study.html`. | Added. |
| D-12 | `docs/final2_evaluation.md` said iteration 1's files are unchanged and its commands predated the run. | Corrected the sentence, added a status line with the published-seed verify command, and the full `dry-run` options (from `--help`). |
| D-13 | Paper §13 omitted the sense check and the site build. | Added both commands and a table row. |

**Escalated (not changed here).**

- D-03 (`docs/hagglelab_data.md` still calls the data file a placeholder): correct, but the file is the site's
  data contract and was being edited by the site fixer at the same time; left to the site fixer.
- D-05 (rest): model names remain in `research/protocol_v2.md` lines 141, 171 and the model row of its summary
  table, in `research/iteration2_design.md` A4/A5 and in `research/decisions.md` D-016. The protocol is fixed and
  only section 11 may receive corrections; the design and decision records are historical. Iteration 1's
  documents also name models. Whether to reword them is the owner's call.
- D-08 (`CLAUDE.md` read-first list omits the iteration-2 brief, protocol and paper): correct; `CLAUDE.md` is
  configuration, so the owner should make this change.

**Rejected.** None outright; the parts of A-08 and B-09 that were wrong were corrected as described above.

After the fixes: `scripts/iter2/final_analysis.py`, `league_report.py` and `sense_check.py` were re-run (only
`final_transfer.png`, `league_report.md` and `league_report.json` changed) and the PDFs were rebuilt with
`bash report/build_v2.sh`.

## Final verification (2026-12-16, after both fixers)

An independent check of the two fixers' commits (7934db9 site, 5bc40cf documents) against the stage files, the
selection and freeze files and the analysis JSON.

**Integrity.** `git diff --stat bdb3f24 HEAD -- final freeze heldout selection control` is empty; nothing under
`src/`, `iter2/final2/`, `iter2/freeze/`, `iter2/heldout/`, `iter2/league/`, `iter2/control/` or
`iter2/selection/` changed since ce37d60.

**Checked against the sources (all agree).** Deviation commit times (155e94f 04:06, 0baffd6 11:49, a2a17df 11:50,
4fd988b 12:09, 5309423 14:22, b43a52c 15:04, 9ca17da 15:12, 783dd26 16:14 UTC; headings later by 1 to 38
minutes); version (ii) S_adv rises (D_E2 40.8 → 50.6, l2-agentgg-1 44.9 → 48.8, g02/a3/main2 43.0 → 48.4;
stage 3); island leaders' R2 drops 3.863 and 4.355 (stage 4); per-seed control spend 113.2 / 119.1 / 105.0 M
against 115.1 / 119.3 / 94.9 M (`sense_check.json` A1); the tie-rule paragraph for g02/a1/main1 (rescore.json:
S2 48.18, rank 12 of 12; S2_no_tie 52.41, rank 2; A\* fifth at 50.89, sixth without the tie rule); Decoy Gate
ninth of 12 (50.37); Nash averaging PP 0.5 / never trade 0.5, not unique; basins 0.995 / 0.005 (Tit-for-Tat);
per-class stratum means (final_report.md §5); control seed growth 0.0 to 5.5 (league_report.md §5); audit
results in §4.6 (transcript, code and builder audits); A7 acceptance buckets (C\* 82% at 10–15, all from 15;
A\* 29% at 25–30, 82% at 30–40); Table caption of §5.5 (`ranking_set.json` roles.agent_best). Site data:
`family1`, `prespec_rule10` (2.1%, CI 1.8 to 2.4), `whitebox`, `population` (medians 49.8/51.8 and 45.2/40.0,
method-level −4.3, CI −7.2 to −1.4), `fair_shot` and `heldout_leaders`, and the A\*/C\* `after_test` notes.

**Fixed in this verification.**

| Item | Problem | Fix |
|---|---|---|
| V-1 | The documents fixer's D-12 edit changed `docs/final2_evaluation.md`, a file hashed in Manifest 1, so `scripts/final2.py verify` reported a mismatch. | Restored the file to its hashed version (ce37d60); `verify` passes again (Manifest 1: 181 files, Manifest 2: 72, 6 stage files). The status line and the iteration-1 note it carried are in the README. |
| V-2 | Paper §9 and `sense_check.md` (A5 table, A5 text, summary) said "the two best AI entries ... beat four of five control winners on held-out S2"; in fact 5 of the 8 do (`sense_check.json` `beats_on_S2`), as the site says. | Reworded to "five of the eight AI entries, led by Signal Floor and Ratchet". |
| V-3 | `sense_check.md` A7 still said the attacker family does not "bid just above cost + 12" after the fixers changed the threshold to 10.5 elsewhere. | "cost + 10.5". |
| V-4 | Paper §5.3 named the three members whose version (ii) S_adv rises, implying all others are unchanged; Ratchet's is 0.5 lower (47.6 → 47.1). | Added that clause. |
| V-5 | D-03 (escalated): `docs/hagglelab_data.md` still called the committed data file a placeholder. | Intro replaced: the committed file is the final build; `--placeholder` writes fake scores for tests. |

**Rebuild and tests.** `build_hagglelab.py` leaves the tree unchanged; PDFs rebuilt; the named test files pass
(89 passed, 1 deselected); browser smoke test passes; `final2.py verify` passes after V-1.

**Still open (owner's decisions; none changes the primary result).** D-05 (model names in the fixed protocol,
the design record and D-016), D-08 (`CLAUDE.md` read-first list), D-17 (stale test fixture), and three items from
the original audit that no fixer took: A-01 (the control-lag fallback of protocol §8.4 was not applied when
league generation 2 closed while control seeds 2–5 were still in generation 0; not recorded as a deviation),
B-17 (protocol text says O_dev 1,000 evaluations per role; the hashed code used 500) and B-18 (model name in
protocol §5.1).
