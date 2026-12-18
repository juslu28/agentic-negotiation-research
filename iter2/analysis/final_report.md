# Iteration 2: final results (tables first)

Source: the guarded final evaluation (`iter2/final2/`, run once, 2026-12-16). Shares of the pie (%); 50% is an even split of every deal. **Pre-specified** = copied from the stage files. **EXPLORATORY** = computed here by `scripts/iter2/final_analysis.py` (paired per held-out opponent with the protocol's interval code, or a small behaviour simulation on a public seed). H_R opponents are synthetic human-calibrated models, not people. A\* = Open Floor (`g02/a5/main1`), C\* = Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`), T\* = Open Floor, Cheat-Sheet Version (`derived/a_star_distilled`).

## 1. Master table (pre-specified numbers; sorted by held-out S2 = ½U + ½S_adv(i))

U = U(d; R2); C/L/A/H = U per stratum; Sell/Buy = U per role; S_adv (i) common attackers, (ii) with league attackers; WB = white-box attacker (reported separately); X = U − S_adv(i); Deal S/B = deal rate as seller/buyer (opponent-weighted). Tier 1 pocket rule, 2 cheat sheet, 3 needs a computer.

| # | Strategy (code) | class | tier | S2 | U | C | L | A | H | Sell | Buy | S_adv(i) | (ii) | WB | X | Deal S/B |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`) | control | 3 | 52.4 | 53.5 | 62.3 | 41.3 | 42.4 | 68.1 | 54.2 | 52.8 | 51.2 | 51.2 | 35.3 | 2.3 | 0.55/0.47 |
| 2 | Signal Floor (`g02/a4/main2`) | ai | 2 | 49.0 | 49.8 | 56.1 | 35.7 | 43.7 | 63.7 | 46.0 | 53.6 | 48.1 | 48.1 | 48.1 | 1.7 | 0.36/0.51 |
| 3 | AgentGG (published negotiation program) (`l2-agentgg-1`) | published | 3 | 48.9 | 52.9 | 70.5 | 45.1 | 43.0 | 53.0 | 49.6 | 56.2 | 44.9 | 48.8 | – | 8.0 | 0.46/0.56 |
| 4 | Ratchet (`g02/a6/main1`) | ai | 2 | 48.9 | 50.2 | 61.0 | 38.6 | 43.0 | 58.1 | 46.6 | 53.8 | 47.6 | 47.1 | 46.2 | 2.6 | 0.36/0.48 |
| 5 | Pocket Rule (`pocket_pocket_seed_3`) | pocket | 1 | 48.6 | 48.1 | 52.4 | 34.6 | 42.3 | 63.3 | 44.8 | 51.5 | 49.0 | 49.0 | 48.3 | -0.8 | 0.40/0.45 |
| 6 | Decoy Gate (`g02/a2/main1`) | ai | 2 | 47.6 | 50.6 | 58.6 | 39.7 | 36.7 | 67.3 | 45.3 | 55.9 | 44.7 | 44.7 | 46.5 | 5.9 | 0.37/0.52 |
| 7 | Decoy Gate (a2, no last-ask signal) (`g02/a2/main2`) | ai | 2 | 47.5 | 49.6 | 59.3 | 40.0 | 32.1 | 67.2 | 43.4 | 55.9 | 45.4 | 45.4 | 45.8 | 4.2 | 0.35/0.52 |
| 8 | Decoy Gate (a1) (`g02/a1/main2`) | ai | 2 | 47.3 | 49.8 | 58.5 | 38.9 | 36.6 | 65.3 | 44.8 | 54.8 | 44.7 | 44.7 | 46.5 | 5.1 | 0.36/0.52 |
| 9 | Computer-Tuned Run 1 (`c2_control_seed_1_s2_g02_1`) | control | 3 | 46.4 | 51.9 | 63.1 | 42.4 | 42.9 | 59.3 | 51.0 | 52.8 | 40.9 | 40.9 | 39.0 | 11.0 | 0.49/0.50 |
| 10 | Tuned Gate (a3) (`g02/a3/main2`) | ai | 3 | 46.3 | 49.7 | 61.7 | 40.1 | 34.9 | 62.2 | 43.6 | 55.8 | 43.0 | 48.4 | 47.2 | 6.7 | 0.34/0.52 |
| 11 | Open Floor, High Start (`g02/a5/main2`) | ai | 2 | 45.9 | 47.0 | 61.2 | 37.0 | 36.8 | 53.0 | 41.5 | 52.4 | 44.9 | 44.9 | 47.1 | 2.1 | 0.31/0.49 |
| 12 | Computer-Tuned Run 4 (`c2_control_seed_4_s1_g02_1`) | control | 3 | 45.9 | 51.8 | 62.9 | 42.3 | 41.9 | 60.0 | 49.8 | 53.8 | 40.0 | 40.0 | 40.0 | 11.8 | 0.44/0.55 |
| 13 | Open Floor, Lenient Final Answer (theory check) (`derived/a_star_Htheory`) | derived | 2 | 45.8 | 52.7 | 67.4 | 43.5 | 45.0 | 54.9 | 53.0 | 52.4 | 39.0 | 39.0 | 26.5 | 13.7 | 0.63/0.49 |
| 14 | Open Floor (`g02/a5/main1`) | ai | 2 | 45.8 | 46.7 | 60.9 | 36.9 | 37.4 | 51.7 | 41.0 | 52.4 | 44.9 | 44.9 | 47.1 | 1.8 | 0.31/0.49 |
| 15 | Open Floor, Cheat-Sheet Version (`derived/a_star_distilled`) | derived | 2 | 45.4 | 45.8 | 60.2 | 36.2 | 35.9 | 50.8 | 39.1 | 52.4 | 45.1 | 45.1 | 47.4 | 0.6 | 0.28/0.49 |
| 16 | Computer-Tuned Run 2 (`c2_control_seed_2_s1_g02_1`) | control | 3 | 44.7 | 50.7 | 63.3 | 42.6 | 40.6 | 56.1 | 49.6 | 51.8 | 38.7 | 38.7 | 41.4 | 12.0 | 0.47/0.45 |
| 17 | Posted Price (`PP_E2`) | theory | 1 | 44.4 | 39.0 | 36.3 | 25.8 | 44.7 | 49.2 | 31.4 | 46.5 | 49.8 | 49.8 | 49.8 | -10.8 | 0.30/0.43 |
| 18 | Last Word (`D_E2`) | theory | 1 | 44.0 | 47.2 | 51.1 | 35.6 | 46.8 | 55.3 | 43.3 | 51.1 | 40.8 | 50.6 | 45.0 | 6.4 | 0.43/0.44 |
| 19 | Shaded Slow Conceder (`CSB_E2`) | theory | 2 | 43.2 | 51.2 | 69.8 | 43.6 | 34.3 | 57.0 | 49.7 | 52.6 | 35.3 | 35.3 | 33.7 | 15.8 | 0.54/0.67 |
| 20 | Computer-Tuned Run 3 (`c2_control_seed_3_s4_g02_1`) | control | 3 | 43.2 | 47.2 | 53.8 | 36.1 | 32.6 | 66.3 | 44.2 | 50.2 | 39.2 | 39.2 | 42.2 | 7.9 | 0.39/0.43 |
| 21 | Stubbornness Detector (`AGD_E2`) | theory | 3 | 40.3 | 46.0 | 50.8 | 35.4 | 36.1 | 61.9 | 41.9 | 50.1 | 34.5 | 34.5 | 33.5 | 11.5 | 0.56/0.70 |
| 22 | Tit-for-Tat (`tft_dev2`) | tactics | 3 | 34.5 | 38.3 | 51.0 | 30.4 | 35.9 | 35.8 | 48.1 | 28.5 | 30.8 | 30.8 | 31.5 | 7.5 | 0.70/0.41 |
| 23 | Open Floor without the Shade (H1) (`derived/a_star_H1`) | derived | 2 | 32.3 | 42.5 | 52.8 | 30.1 | 34.4 | 52.7 | 33.8 | 51.3 | 22.0 | 22.0 | 23.5 | 20.6 | 0.39/0.84 |
| 24 | Open Floor with a Soft Ending (H2) (`derived/a_star_H2`) | derived | 2 | 22.9 | 44.4 | 61.6 | 32.3 | 20.5 | 63.2 | 37.5 | 51.3 | 1.5 | 1.5 | 1.5 | 42.9 | 0.65/0.84 |
| 25 | Last-Minute Ultimatum (`holdout(20)`) | tactics | 2 | 20.1 | 29.8 | 33.5 | 31.6 | 31.1 | 23.2 | 42.6 | 17.1 | 10.4 | 10.4 | 10.0 | 19.4 | 0.59/0.27 |
| 26 | Never Trade (`never_trade`) | tactics | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00/0.00 |

Frontier of (U, S_adv(i)) (stage 3): Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`); recomputed from `results.json`: c2_control_seed_5_s2_g02_1 (agrees). Figure: `report/figures/v2/final_frontier.png`.

## 2. Pre-specified results, restated from the stage files

| Result | Estimate | 95% CI | Verdict / label | What it means |
|---|---|---|---|---|
| Primary Δ = U(A\*) − U(C\*) | -6.81 | -8.35 to -5.26 | no meaningful advantage (worse) (m = 3.0; projected P(no meaningful advantage given Δ = 0) = 0.8851) | The AI pick earned less than the search pick; the whole interval is below 0. |
| A\* − Pocket Rule (pocket, Holm) | -1.44 | -4.65 to 1.77 | no conclusion (adj. p = 0.73) | No detectable difference. |
| A\* − Last Word (theory, Holm) | -0.50 | -1.96 to 0.96 | no conclusion (adj. p = 0.73) | No detectable difference. |
| A\* − AgentGG (published negotiation program) (published, Holm) | -6.19 | -7.76 to -4.62 | A* lower than l2-agentgg-1 (adj. p = 8.11e-08) | Direction established at the family level. |
| A\* − Tit-for-Tat (tactics, Holm) | 8.42 | 5.39 to 11.44 | A* higher than tft_dev2 (adj. p = 1.31e-05) | Direction established at the family level. |
| 10% rule: r = U(A\*)/U(T\*) − 1 | 2.1% | 1.8% to 2.4% | not needed: A* is executable without a computer (descriptive; L10 = -3.62, CI -4.11 to -3.13) | A\* is itself tier 2, so the rule does not apply; it adds 2% over its own cheat sheet. |
| Δ without H (C, L, A at 1/3) | -3.60 | -5.66 to -1.55 | no meaningful advantage (worse) | The deficit is not only the H stratum. |

Stage 6 (descriptive, unadjusted, no verdicts):

| Analysis | Estimate | 95% CI / range | What it means |
|---|---|---|---|
| Cluster bootstrap (10,000) | -6.80 | -8.22 to -5.42 | Same as the t interval. |
| Leave one C_R cluster out | – | -7.01 to -6.61 | No single cluster carries Δ. |
| Leave one L_R cluster out | – | -7.02 to -6.62 | No single cluster carries Δ. |
| Leave one A_R cluster out | – | -7.06 to -6.42 | No single cluster carries Δ. |
| Leave one H_R cluster out | – | -6.84 to -6.79 | No single cluster carries Δ. |
| Dirichlet reweighting (1,000) | -6.83 | P(A\* above C\*) = 0.0 | Holds under any cluster weights drawn. |
| Δ in C_R (common tactics) | -1.41 | -4.78 to 1.96 | Interval includes 0. |
| Δ in L_R (published agents) | -4.41 | -7.50 to -1.32 | A\* lower. |
| Δ in A_R (AI-written) | -4.99 | -9.86 to -0.11 | A\* lower. |
| Δ in H_R (human-calibrated (synthetic)) | -16.42 | -16.89 to -15.95 | A\* lower. |
| Δ as seller | -13.26 | -15.90 to -10.63 | The gap is in the seller role. |
| Δ as buyer | -0.35 | -1.80 to 1.10 | No gap as buyer. |
| Δ in H_R, variant A | -13.83 | -14.62 to -13.05 | In-model refit. |
| Δ in H_R, variant B | -15.60 | -16.39 to -14.81 | In-model refit. |
| Δ in H_R, variant K | -18.12 | -18.65 to -17.60 | Out-of-model variant: largest gap. |
| Δ_clean (L ∪ K, ½ each) | -11.27 | -12.82 to -9.71 | Unseen designs only: larger gap. |
| Method level: A\* − each control seed's winner (5 seeds) | mean -4.31 (median -5.10, range -6.81 to -0.48) | -7.19 to -1.43 (for the mean) | A\* is below every seed's winner; league run-to-run variance not estimable. |
| Island champions A\*_I − A\*_II | 3.86 | 2.47 to 5.25 | The other island's champion (Decoy Gate) did better than A\*. |
| A\* − Open Floor without the Shade (H1) | 4.16 | 1.89 to 6.44 | ratio 9.8% (4.4% to 15.5%) |
| A\* − Open Floor with a Soft Ending (H2) | 2.30 | -1.25 to 5.84 | ratio 5.2% (-2.6% to 14.3%) |
| A\* − Open Floor, Lenient Final Answer (theory check) | -6.00 | -6.61 to -5.39 | ratio -11.4% (-12.6% to -10.2%) |
| A\* − Open Floor, Cheat-Sheet Version | 0.95 | 0.86 to 1.05 | ratio 2.1% (1.8% to 2.4%) |
| Carried-by flags | – | – | checked only after a Superior verdict (verdict: no meaningful advantage) |
| Δ_unseen (L, A, K at 1/3) — EXPLORATORY: pre-specified in §6.6 but absent from stage 6; computed here | -9.17 | -11.00 to -7.35 | Unseen designs: A\* lower. |
| Δ between the top-U(F2) entries of each arm (Decoy Gate (a2, no last-ask signal) − Computer-Tuned Run 1) — EXPLORATORY, same reason | -2.26 | -3.30 to -1.23 | The surplus-only reading of 'strongest' gives a smaller gap. |

## 3. The owner's 10% rule across the whole ranking set (EXPLORATORY)

| Tier | Best by U (U; S_adv) | Best by held-out S2 (S2) | same, ablations excluded (by U / by S2) |
|---|---|---|---|
| 1 | Pocket Rule (`pocket_pocket_seed_3`) (48.1; 49.0) | Pocket Rule (`pocket_pocket_seed_3`) (48.6) | Pocket Rule (48.1) / Pocket Rule (48.6) |
| 2 | Open Floor, Lenient Final Answer (theory check) (`derived/a_star_Htheory`) (52.7; 39.0) | Signal Floor (`g02/a4/main2`) (49.0) | Shaded Slow Conceder (51.2) / Signal Floor (49.0) |
| 3 | Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`) (53.5; 51.2) | Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`) (52.4) | Computer-Tuned Champion (53.5) / Computer-Tuned Champion (52.4) |

Overall best by U: Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`) (U 53.5); by held-out S2: Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`) (S2 52.4). U ratio − 1 (Fieller-type 95% interval, paired per opponent, unadjusted):

| Numerator | Denominator (tier) | U ratio − 1 | 95% CI | under 10%? |
|---|---|---|---|---|
| Computer-Tuned Champion | Pocket Rule (1) | 11.1% | 4.7% to 18.1% | unclear |
| Computer-Tuned Champion | Open Floor, Lenient Final Answer (theory check) (2) | 1.5% | -1.4% to 4.9% | yes, whole interval |
| Computer-Tuned Champion | Signal Floor (2) | 7.5% | 4.4% to 10.9% | unclear |
| Computer-Tuned Champion | Shaded Slow Conceder (2) | 4.6% | 1.6% to 7.9% | yes, whole interval |

**Plainly.** On surplus alone the rule points to a tier-2 cheat-sheet strategy rather than C\* (tier 3): C\* earns 4.6% more than the best non-ablation tier-2 strategy by U, Shaded Slow Conceder (95% CI 1.6% to 7.9%), and 7.5% more than Signal Floor (4.4% to 10.9%), both point estimates below 10% (the Signal Floor interval reaches 10.9%, so a gap slightly above 10% is not excluded). 'All else equal' does not hold for Shaded Slow Conceder: its S_adv is 35.3 against C\*'s 51.2. The tier-2 strategy with the best held-out balance is Signal Floor (`g02/a4/main2`) (U 49.8, S_adv 48.1), so a person following the rule would use Signal Floor (with that caveat); the cost against C\* is about 3.7 points of U and 3.1 of S_adv. The tier-2 ablation 'Open Floor, Lenient Final Answer' has U 52.7 but S_adv 39.0. Against the best tier-1 pocket rule (Pocket Rule) C\* earns 11.1% more (CI 4.7% to 18.1%): the point estimate is above 10% but the interval includes 10%. This ranks strategies in hindsight on R2 and is descriptive.

## 4. Why A\* lost, by opponent group (EXPLORATORY)

Per held-out member Δ = U(A\*) − U(C\*) from the stage-1 table (n = 20,000 per role, common random numbers); all 124 rows are in `final_report.json` (`why_A_lost.per_opponent`). Unweighted means of member-level Δ by stratum and role:

| Stratum | members | mean Δ | mean Δ as seller | mean Δ as buyer | members with Δ < 0 |
|---|---|---|---|---|---|
| C_R | 24 | -1.41 | -4.90 | 2.07 | 14 |
| L_R | 24 | -4.41 | -11.08 | 2.26 | 20 |
| A_R | 40 | -4.99 | -16.63 | 6.66 | 30 |
| H_R | 36 | -15.85 | -20.27 | -11.43 | 36 |

H_R by variant (12 cells each): A: Δ -13.8 (seller -20.4, buyer -7.3), range -16.0 to -12.1; B: Δ -15.6 (seller -19.4, buyer -11.8), range -17.4 to -13.6; K: Δ -18.1 (seller -21.0, buyer -15.3), range -19.1 to -16.7. The gap is spread evenly over all 12 cells (cell SD of Δ 0.73); no single H opponent drives it.

Behaviour (simulation, n = 2,000 per role per pairing, public seed 20261216; unweighted means over members). Deal = deal rate; Rnd = mean agreement round; Cut = own share of the deal's surplus (v − c) in deals, %; OppWalk = opponent walks before the deadline; Refuse = the seller refuses at the final response (for A\*/C\* as seller this is their own refusal).

| Group | Role | A\*: U | Deal | Rnd | Cut | OppWalk | Refuse | C\*: U | Deal | Rnd | Cut | OppWalk | Refuse |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H_R (all 36) | seller | 45.9 | 0.34 | 4.04 | 91.7 | 0.51 | 0.16 | 66.4 | 0.59 | 2.85 | 87.3 | 0.34 | 0.07 |
| H_R (all 36) | buyer | 54.1 | 0.39 | 3.42 | 94.0 | 0.40 | 0.21 | 65.4 | 0.54 | 2.64 | 88.6 | 0.31 | 0.15 |
| H_R variant A | seller | 39.9 | 0.28 | 3.91 | 91.8 | 0.67 | 0.05 | 61.0 | 0.51 | 2.54 | 86.1 | 0.46 | 0.03 |
| H_R variant A | buyer | 34.8 | 0.27 | 4.19 | 88.6 | 0.62 | 0.11 | 42.2 | 0.39 | 3.38 | 79.0 | 0.51 | 0.09 |
| H_R variant B | seller | 46.8 | 0.35 | 4.15 | 92.8 | 0.50 | 0.16 | 66.4 | 0.59 | 2.87 | 87.4 | 0.33 | 0.07 |
| H_R variant B | buyer | 64.6 | 0.46 | 3.08 | 96.8 | 0.30 | 0.24 | 76.1 | 0.61 | 2.26 | 93.2 | 0.22 | 0.17 |
| H_R variant K | seller | 51.0 | 0.38 | 4.04 | 90.6 | 0.36 | 0.26 | 71.9 | 0.65 | 3.14 | 88.3 | 0.22 | 0.13 |
| H_R variant K | buyer | 62.9 | 0.45 | 2.99 | 96.6 | 0.29 | 0.27 | 77.9 | 0.62 | 2.28 | 93.6 | 0.18 | 0.20 |
| C_R | seller | 58.5 | 0.47 | 4.84 | 83.0 | 0.00 | 0.53 | 63.5 | 0.68 | 4.28 | 72.6 | 0.00 | 0.32 |
| C_R | buyer | 63.5 | 0.54 | 4.74 | 80.4 | 0.00 | 0.46 | 61.3 | 0.57 | 4.14 | 75.1 | 0.00 | 0.43 |
| L_R | seller | 32.8 | 0.26 | 4.87 | 70.5 | 0.04 | 0.70 | 43.9 | 0.48 | 4.79 | 58.0 | 0.04 | 0.48 |
| L_R | buyer | 40.7 | 0.42 | 4.90 | 66.0 | 0.04 | 0.54 | 38.4 | 0.36 | 4.55 | 62.2 | 0.04 | 0.60 |
| A_R | seller | 25.8 | 0.16 | 5.00 | 77.9 | 0.00 | 0.84 | 42.4 | 0.44 | 4.99 | 59.1 | 0.00 | 0.56 |
| A_R | buyer | 49.1 | 0.58 | 4.97 | 63.1 | 0.00 | 0.42 | 42.4 | 0.40 | 4.96 | 65.6 | 0.00 | 0.60 |

Five non-H members with the largest gaps, plus the two H members with the largest gaps:

| Opponent | Δ | Δ sell | Δ buy | A\* sell: deal / cut / opp walk / refuse | C\* sell: deal / cut / refuse |
|---|---|---|---|---|---|
| AI author q05: 'plateau challenger' (`ar-q05-3`) | -22.3 | -53.6 | 9.0 | 0.06 / 73.4 / 0.00 / 0.94 | 0.63 / 81.8 / 0.35 |
| AI author q05: 'curve reader' (`ar-q05-2`) | -20.2 | -48.6 | 8.1 | 0.09 / 78.3 / 0.00 / 0.91 | 0.63 / 79.7 / 0.36 |
| AI author q05: 'steady reciprocator' (`ar-q05-4`) | -19.5 | -45.2 | 6.3 | 0.11 / 81.2 / 0.00 / 0.89 | 0.60 / 80.0 / 0.40 |
| AI author q04: 'probe plan' (`ar-q04-4`) | -16.3 | -18.5 | -14.1 | 0.13 / 82.0 / 0.00 / 0.87 | 0.47 / 53.7 / 0.53 |
| AI author q07: 'bounded follower' (`ar-q07-1`) | -15.7 | -41.8 | 10.4 | 0.13 / 53.2 / 0.00 / 0.87 | 0.58 / 66.2 / 0.42 |
| human-calibrated model, cell electronics-hi, variant K (synthetic) (`hr-electronics-hi-K`) | -19.1 | -22.3 | -16.0 | 0.41 / 90.6 / 0.33 / 0.26 | 0.68 / 89.1 / 0.12 |
| human-calibrated model, cell furniture-hi, variant K (synthetic) (`hr-furniture-hi-K`) | -19.1 | -22.1 | -16.0 | 0.39 / 90.6 / 0.35 / 0.26 | 0.68 / 88.8 / 0.12 |

Simulation check: role-averaged U from the simulation differs from the stage-1 table by 1.02 points on average (max 5.52); in units of the simulation's own standard error the differences exceed 2 SE in 8% and 3 SE in 1% of the 248 pairings (max 3.6 SE; the stage-1 table's own small error is ignored), roughly what sampling noise at n = 2,000 gives. The simulation is used for behaviour only; U claims come from the stage files.

**Mechanism (plain words).** A\* as seller asks its floor + 30 at every turn, which is on average 52.9 points above its cost, and at the end accepts only bids at least 25.2 points above cost (averages over E2's cost prior). C\* (a 26-number search result) opens near the top price, concedes very late (concession exponent 0.069) toward a target 37.2 points from its own limit, moves 45% of the way to the midpoint and returns 0.28 points per point the other side concedes, accepts any offer within 18.5 points of its next own offer, and at the seller's final response accepts any bid about 10.5 points above cost; it practically never walks (it walks only if a late offer is worse than its limit by more than 89 points). Against the synthetic human-calibrated models the difference shows as deals: as seller A\* closes 0.34 of games against C\*'s 0.59; the models walk away before the deadline in 0.51 of A\*'s selling games (C\*: 0.34), and A\* refuses the last bid in 0.16. As buyer A\*'s fixed 25% bids close 0.39 of games against C\*'s 0.54. Higher cuts in A\*'s deals do not make up for the lost deals. Changing only A\*'s final answer as seller (ablation 'Lenient Final Answer': accept any profitable last bid) raises U by 6.0 points to 52.7, against C\*'s 53.5 (section 10), at a cost in S_adv (44.9 to 39.0). This compares two separate contrasts; it is not a decomposition of Δ.

## 5. Hardest held-out opponents (EXPLORATORY; owner's question)

Across the 22 ranking-set members other than Never Trade and the three ablations (all 124 rows in the JSON):

| # | Opponent | median U | best U (by whom) | A\* | C\* |
|---|---|---|---|---|---|
| 1 | AgentK (ANAC 2010 winner; adaptive target), instance 1 (`lr2-agentk-1`) | 0.5 | 6.8 (AgentGG (published negotiation program)) | 0.0 | 4.3 |
| 2 | AgentK (ANAC 2010 winner; adaptive target), instance 2 (`lr2-agentk-2`) | 0.5 | 8.1 (Computer-Tuned Run 3) | 0.0 | 4.4 |
| 3 | HardHeaded (ANAC 2011 winner; very slow concession), instance 1 (`lr2-hardheaded-1`) | 3.0 | 11.7 (Computer-Tuned Champion) | 0.5 | 11.7 |
| 4 | HardHeaded (ANAC 2011 winner; very slow concession), instance 2 (`lr2-hardheaded-2`) | 10.5 | 23.1 (Computer-Tuned Champion) | 8.8 | 23.1 |
| 5 | Zeuthen risk strategy, instance 2 (`lr2-zeuthen-2`) | 13.0 | 36.8 (Pocket Rule) | 0.0 | 4.6 |
| 6 | BRAM (ANAC 2011; holds its demand, then concedes linearly), instance 1 (`lr2-bram-1`) | 15.1 | 25.0 (Shaded Slow Conceder) | 13.6 | 24.1 |
| 7 | Hardliner (common tactic, variant 1) (`cr-hardliner-1`) | 18.6 | 27.5 (AgentGG (published negotiation program)) | 18.0 | 27.1 |
| 8 | AI author q07: 'posted floor' (`ar-q07-3`) | 19.7 | 28.0 (Computer-Tuned Run 4) | 19.5 | 27.1 |
| 9 | MiCRO (concedes only when the other side does), instance 1 (`lr2-micro-1`) | 24.2 | 26.3 (AgentGG (published negotiation program)) | 24.2 | 26.1 |
| 10 | Tit-for-Tat (common tactic, variant 2) (`cr-tft-2`) | 24.2 | 42.6 (Tit-for-Tat) | 24.2 | 31.2 |

Stage 5's pre-specified list (median over all 26 members) has the same top 5 in a different order: lr2-agentk-1, lr2-agentk-2, lr2-hardheaded-1, lr2-zeuthen-2, lr2-hardheaded-2. Seven of its ten hardest are published agents (7 of the ten above); the ones nearly everybody struggles against are AgentK (median below 1%) and HardHeaded. Per-stratum mean U by class (unweighted over class members):

| Class | members | C_R | L_R | A_R | H_R |
|---|---|---|---|---|---|
| ai | 8 | 59.7 | 38.4 | 37.6 | 61.1 |
| control | 5 | 61.1 | 40.9 | 40.1 | 61.9 |
| pocket | 1 | 52.4 | 34.6 | 42.3 | 63.3 |
| theory | 4 | 52.0 | 35.1 | 40.4 | 55.8 |
| published | 1 | 70.5 | 45.1 | 43.0 | 53.0 |
| tactics | 2 | 42.3 | 31.0 | 33.5 | 29.5 |
| derived | 1 | 60.2 | 36.2 | 35.9 | 50.8 |

## 6. Does variation across opponent groups relate to exploitability? (EXPLORATORY)

Spearman rank correlations across ranking-set members (descriptive; members are not independent: several are versions of one strategy). Stage 5 (pre-specified, all 26): range~S_adv 0.28, range~X -0.01, SD~S_adv 0.19, SD~X 0.11.

| Pair | all 26 | 22 (no Never Trade, no ablations) |
|---|---|---|
| stratum_range ~ S_adv | 0.28 | 0.29 |
| stratum_range ~ X | -0.01 | -0.18 |
| stratum_sd ~ S_adv | 0.19 | 0.18 |
| opponent_sd ~ S_adv | 0.07 | 0.02 |
| opponent_sd ~ X | 0.33 | 0.21 |
| worst_stratum ~ S_adv | 0.39 | 0.22 |
| worst_stratum ~ X | 0.01 | 0.05 |
| U ~ S_adv | 0.37 | 0.19 |

Reading: for 22–26 independent items the two-sided 5% threshold is about |ρ| = 0.4, and these members are related, so none of these correlations is evidence of an association; the signs do not suggest that strategies with uneven results across groups are the more exploitable ones. 'worst_stratum' (the U in a member's weakest group: L_R for 10 of the 22, A_R for the rest) ~ S_adv answers 'are strategies that are weak against one group the exploitable ones?' Figure: `final_variation.png`.

## 7. Population: the six league agents' bests against the five control seeds' winners

| Group | Strategy | U | S_adv(i) | S2 (held-out) |
|---|---|---|---|---|
| AI agent best | Ratchet (`g02/a6/main1`) | 50.2 | 47.6 | 48.9 |
| AI agent best | Decoy Gate (a1) (`g02/a1/main2`) | 49.8 | 44.7 | 47.3 |
| AI agent best | Signal Floor (`g02/a4/main2`) | 49.8 | 48.1 | 49.0 |
| AI agent best | Tuned Gate (a3) (`g02/a3/main2`) | 49.7 | 43.0 | 46.3 |
| AI agent best | Decoy Gate (a2, no last-ask signal) (`g02/a2/main2`) | 49.6 | 45.4 | 47.5 |
| AI agent best | Open Floor, High Start (`g02/a5/main2`) | 47.0 | 44.9 | 45.9 |
| control seed winner | Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`) = C* | 53.5 | 51.2 | 52.4 |
| control seed winner | Computer-Tuned Run 1 (`c2_control_seed_1_s2_g02_1`) | 51.9 | 40.9 | 46.4 |
| control seed winner | Computer-Tuned Run 4 (`c2_control_seed_4_s1_g02_1`) | 51.8 | 40.0 | 45.9 |
| control seed winner | Computer-Tuned Run 2 (`c2_control_seed_2_s1_g02_1`) | 50.7 | 38.7 | 44.7 |
| control seed winner | Computer-Tuned Run 3 (`c2_control_seed_3_s4_g02_1`) | 47.2 | 39.2 | 43.2 |

Fact pattern: C\* is one of five control seeds. The other four control winners have U 47.2 to 51.9 and S_adv 38.7 to 40.9; the six agents' bests have U 47.0 to 50.2 and S_adv 43.0 to 48.1. Medians: U 49.8 (agents) vs 51.8 (controls); S_adv 45.2 vs 40.0. So on surplus the control seeds' winners are higher, and on exploitability the agents' bests are more robust than four of the five control winners; C\* is the exception that is high on both. EXPLORATORY: mean U(agents' bests) − mean U(control winners) = -1.66 (95% CI -2.51 to -0.81, paired per opponent; conditional on these 11 strategies). Pre-specified stage-5 statistics: the method-level interval is in section 2; the head-to-head meta-game's symmetric Nash equilibrium is pure 'Open Floor, Lenient Final Answer (theory check)' (payoff 42.2); replicator dynamics end there from 99.5% of starts (the rest at Tit-for-Tat); Nash averaging's maximum-entropy mixture is Posted Price 0.50, Never Trade 0.50 (not unique). Head-to-head shares are among ranking-set members only, not against R2. Figure: `final_population.png`.

## 8. Development-to-held-out transfer (EXPLORATORY; selection read in hindsight)

Development numbers: U(F2) and S2 on 𝒜_final from the selection rescore (`iter2/selection/rescore.json`, recorded in `ranking_set.json`); held-out: U(R2) and S2 = ½U(R2) + ½S_adv(i).

| Strategy | U(F2) | U(R2) | drop | dev S2 | held-out S2 | dev S_adv | held-out S_adv(i) | F2 C/L/A/H |
|---|---|---|---|---|---|---|---|---|
| Open Floor with a Soft Ending (H2) (`derived/a_star_H2`) | 54.0 | 44.4 | -9.6 | 27.7 | 22.9 | 1.5 | 1.5 | – |
| Decoy Gate (a2, no last-ask signal) (`g02/a2/main2`) | 57.2 | 49.6 | -7.6 | 51.3 | 47.5 | 45.4 | 45.4 | 61/48/57/63 |
| Open Floor, Lenient Final Answer (theory check) (`derived/a_star_Htheory`) | 59.7 | 52.7 | -7.0 | 47.9 | 45.8 | 36.1 | 39.0 | – |
| Computer-Tuned Run 2 (`c2_control_seed_2_s1_g02_1`) | 57.7 | 50.7 | -7.0 | 46.5 | 44.7 | 35.3 | 38.7 | 65/52/63/51 |
| Open Floor, High Start (`g02/a5/main2`) | 54.0 | 47.0 | -7.0 | 51.1 | 45.9 | 48.3 | 44.9 | 63/45/59/49 |
| Tuned Gate (a3) (`g02/a3/main2`) | 56.7 | 49.7 | -7.0 | 52.6 | 46.3 | 48.6 | 43.0 | 63/49/58/57 |
| Open Floor, Cheat-Sheet Version (`derived/a_star_distilled`) | 52.7 | 45.8 | -6.9 | 48.9 | 45.4 | 45.2 | 45.1 | – |
| Open Floor (`g02/a5/main1`) | 53.5 | 46.7 | -6.8 | 50.9 | 45.8 | 48.3 | 44.9 | 62/44/60/48 |
| Computer-Tuned Run 1 (`c2_control_seed_1_s2_g02_1`) | 58.6 | 51.9 | -6.7 | 51.4 | 46.4 | 44.2 | 40.9 | 65/51/64/54 |
| Computer-Tuned Run 4 (`c2_control_seed_4_s1_g02_1`) | 58.5 | 51.8 | -6.7 | 50.5 | 45.9 | 42.6 | 40.0 | 64/51/63/55 |
| Tit-for-Tat (`tft_dev2`) | 44.2 | 38.3 | -5.9 | 43.7 | 34.5 | 43.3 | 30.8 | 52/39/44/42 |
| Decoy Gate (`g02/a2/main1`) | 55.9 | 50.6 | -5.3 | 50.4 | 47.6 | 44.8 | 44.7 | 60/48/52/63 |
| AgentGG (published negotiation program) (`l2-agentgg-1`) | 57.8 | 52.9 | -4.9 | 53.4 | 48.9 | 49.0 | 44.9 | 72/52/60/47 |
| Decoy Gate (a1) (`g02/a1/main2`) | 54.7 | 49.8 | -4.8 | 49.7 | 47.3 | 44.8 | 44.7 | 60/47/51/61 |
| Open Floor without the Shade (H1) (`derived/a_star_H1`) | 47.4 | 42.5 | -4.8 | 35.1 | 32.3 | 22.8 | 22.0 | – |
| Shaded Slow Conceder (`CSB_E2`) | 55.8 | 51.2 | -4.6 | 46.7 | 43.2 | 37.7 | 35.3 | 71/53/51/49 |
| Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`) | 57.8 | 53.5 | -4.2 | 54.8 | 52.4 | 51.9 | 51.2 | 63/48/57/62 |
| Computer-Tuned Run 3 (`c2_control_seed_3_s4_g02_1`) | 51.1 | 47.2 | -3.9 | 58.0 | 43.2 | 64.8 | 39.2 | 55/42/45/62 |
| Signal Floor (`g02/a4/main2`) | 53.5 | 49.8 | -3.7 | 50.9 | 49.0 | 48.2 | 48.1 | 58/44/53/60 |
| Last-Minute Ultimatum (`holdout(20)`) | 33.5 | 29.8 | -3.7 | 22.2 | 20.1 | 10.8 | 10.4 | 35/36/41/22 |
| Ratchet (`g02/a6/main1`) | 53.5 | 50.2 | -3.3 | 50.7 | 48.9 | 48.0 | 47.6 | 62/44/53/54 |
| Stubbornness Detector (`AGD_E2`) | 49.1 | 46.0 | -3.1 | 44.0 | 40.3 | 39.0 | 34.5 | 51/37/53/56 |
| Last Word (`D_E2`) | 49.3 | 47.2 | -2.1 | 46.4 | 44.0 | 43.4 | 40.8 | 52/41/54/51 |
| Posted Price (`PP_E2`) | 39.4 | 39.0 | -0.4 | 44.6 | 44.4 | 49.9 | 49.8 | 37/32/45/44 |
| Pocket Rule (`pocket_pocket_seed_3`) | 48.3 | 48.1 | -0.2 | 48.7 | 48.6 | 49.1 | 49.0 | 53/36/45/59 |

Spearman (25 members, Never Trade excluded): U(F2)~U(R2) 0.87; dev S2~held-out S2 0.71; dev S_adv~held-out S_adv 0.81. Without the ablations (22): U 0.87, S2 0.61.

Hindsight (labelled so): A\* was chosen within the top 5 by S2 (g02/a3/main2, g02/a3/main1, g02/a2/main2, g02/a5/main2, g02/a5/main1) by S2_sel. Island I's champion Decoy Gate (`g02/a2/main1`) had the higher S2_sel (54.82 against A\*'s 53.66) but a lower S2 (50.37 against 50.89), so it was outside the top-5 gate. On held-out it had U 50.6 and S_adv 44.7 (A\*: 46.7, 44.9); the pre-specified island contrast is +3.86 (section 2). Among the 8 AI ranking-set members the best held-out S2 is Signal Floor (`g02/a4/main2`) (49.0) and the best U is Decoy Gate (`g02/a2/main1`) (50.6); A\* ranks 8 of 8 by held-out S2 and 8 by U. Every AI member is below C\* on both. On the control side C\* is first of the five seeds' winners on U and on S_adv, so the selection rule picked the best available non-AI candidate in hindsight among the ranking set. Selection regret for all final-generation candidates (§5.4) is not in the stage files and was not computed here.

## 9. Learning on held-out (stage 4, pre-specified, descriptive; n = 5,000 per role)

| Island | Gen | Leader | U(R2) | C | L | A | H | dev U(F2) | dev S_adv | dev S2 |
|---|---|---|---|---|---|---|---|---|---|---|
| I | 0 | `g00/a3/main1` | 49.2 | 55.8 | 37.5 | 39.6 | 63.8 | 51.8 | 49.4 | 50.6 |
| I | 1 | `g01/a3/main1` | 53.5 | 60.7 | 42.3 | 48.7 | 62.4 | 57.0 | 53.6 | 55.3 |
| I | 2 | `g02/a3/main2` | 49.7 | 61.7 | 39.8 | 35.1 | 62.1 | 56.7 | 48.3 | 52.5 |
| II | 0 | `g00/a4/main2` | 46.4 | 55.5 | 35.3 | 32.6 | 62.4 | 53.3 | 57.1 | 55.2 |
| II | 1 | `g01/a4/main1` | 51.3 | 58.4 | 36.3 | 44.6 | 66.1 | 54.9 | 51.4 | 53.1 |
| II | 2 | `g02/a5/main2` | 47.0 | 61.1 | 36.7 | 37.0 | 53.2 | 53.9 | 48.1 | 51.0 |

- Island I: last − generation 0 = +0.51 (95% CI -2.58 to 3.60); best on R2 at generation 1 (`g01/a3/main1`); final leader best on R2: False.
- Island II: last − generation 0 = +0.57 (95% CI -0.36 to 1.50); best on R2 at generation 1 (`g01/a4/main1`); final leader best on R2: False.

No detectable learning on held-out over three generations; both islands' generation-1 leaders did best on R2. Figure: `final_learning.png`.

## 10. Ablations and the distilled A\* (pre-specified, descriptive)

| Version | What it removes or changes | U | A\* − version (95% CI) | U ratio A\*/version − 1 | S_adv(i) | X |
|---|---|---|---|---|---|---|
| Open Floor (`g02/a5/main1`) | – | 46.7 | – | – | 44.9 | 1.8 |
| Open Floor without the Shade (H1) (`derived/a_star_H1`) | truthful reservation on the offer path: seller asks cost + 30 (final floor kept); buyer's last bid = value | 42.5 | 4.16 (1.89 to 6.44) | 9.8% | 22.0 | 20.6 |
| Open Floor with a Soft Ending (H2) (`derived/a_star_H2`) | baseline end-game: last ask = cost, final answer accepts any profitable bid; last bid = value | 44.4 | 2.30 (-1.25 to 5.84) | 5.2% | 1.5 | 42.9 |
| Open Floor, Lenient Final Answer (theory check) (`derived/a_star_Htheory`) | only the seller's final answer changes: accept any profitable bid instead of only bids at the floor | 52.7 | -6.00 (-6.61 to -5.39) | -11.4% | 39.0 | 13.7 |
| Open Floor, Cheat-Sheet Version (`derived/a_star_distilled`) | seller floor rounded to 40% of the gap (A*: 37%); everything else unchanged | 45.8 | 0.95 (0.86 to 1.05) | 2.1% | 45.1 | 0.6 |

Reading: removing the shade (H1) or the firm ending (H2) lowers U a little and S_adv a lot (H2 to 1.5: an attacker that waits takes almost everything). Accepting any profitable final bid (Htheory) raises U by 6.0 points but lowers S_adv from 44.9 to 39.0: A\*'s firm final answer buys robustness with surplus. The cheat sheet loses 1.0 point.

## Facts the paper may state

- Primary Δ = U(A\*) − U(C\*) = -6.81 share points (95% CI -8.35 to -5.26), verdict 'no meaningful advantage (worse)' at m = 3.0 (`stage1_primary.json`).
- U(A\*; R2) = 46.7%, U(C\*; R2) = 53.5% of the pie (`results.json`).
- Δ by stratum: C_R -1.4, L_R -4.4, A_R -5.0, H_R -16.4; without H -3.60 (CI -5.66 to -1.55) (`stage6_sensitivity.json`).
- The gap is in the seller role: Δ seller -13.3 (CI -15.9 to -10.6), buyer -0.3 (CI -1.8 to 1.1) (`stage6_sensitivity.json`).
- Δ in H_R is largest on the out-of-model variant K (-18.1) and smaller on A (-13.8) and B (-15.6) (`stage6_sensitivity.json`).
- Family 1: A\* lower than AgentGG (-6.19), higher than Tit-for-Tat (+8.42); no conclusion against the pocket rule or Last Word (`stage2_family1.json`).
- 10% rule: not needed (A\* is tier 2); A\* earns 2.1% more than its cheat sheet (CI 1.8% to 2.4%) (`stage2_family1.json`).
- S_adv(i): A\* 44.9, C\* 51.2; C\* alone is on the (U, S_adv) frontier (`stage3_exploitability.json`).
- A\* is below every control seed's winner: method-level Δ mean -4.31 (95% CI -7.19 to -1.43), median -5.10, range -6.81 to -0.48 (`stage6_sensitivity.json`).
- The island-I champion beat A\* on R2 by 3.86 (CI 2.47 to 5.25) (`stage6_sensitivity.json`).
- No learning on R2 over three generations: last − generation 0 = +0.51 (I) and +0.57 (II), both intervals include 0 (`stage4_learning.json`).
- Accepting any profitable final bid (ablation Htheory) raises A\*'s U by 6.0 points and lowers its S_adv to 39.0 (`stage6_sensitivity.json`, `stage3_exploitability.json`).
- The opponents most strategies struggle against are AgentK and HardHeaded (median shares 0.5 and 4.4%) (`stage5_population.json`).
- A\* has the lowest held-out U and S2 of the 8 AI ranking-set members; every AI member is below C\* on both (`stage1_primary.json`, `results.json`).
- Under the 10% rule applied across the ranking set, the best tier-3 strategy (C\*) earns 4.6% more than the best non-ablation tier-2 strategy (Shaded Slow Conceder), CI 1.6% to 7.9%, and 7.5% more than Signal Floor, CI 4.4% to 10.9% (EXPLORATORY, `final_report.json`).

## Caveats

- One league run and one control run (five seeds): Δ is conditional on them; the league's run-to-run variance cannot be estimated.
- Three generations only (Deviation 4, usage limit); learning claims rest on three points per island.
- The game has a hard deadline and no cost of waiting, so deals cluster in round 5 and commitment matters; results describe this game, not haggling with delay costs.
- H_R opponents are synthetic models fitted to online chats without a five-round deadline; their E2 behaviour is an extrapolation and says nothing about people.
- The oracle is a fixed-budget search (lite: 3 CMA-ES runs plus a fixed suite); a stronger attacker could leave less, so S_adv is an upper bound on robustness.
- Deviation 1 gave league agents fresh-attacker feedback that the control did not get, which favoured the AI arm on S_adv; C\* is still higher.
- Section 3–8 contrasts, ratios and correlations are EXPLORATORY and unadjusted; ranking-set members are related (versions of one strategy), so correlations are not independent evidence.
- The behaviour simulation uses a public seed and n = 2,000 per role; it explains, it does not re-estimate.
- C and H intervals are conditional on the fixed 12 families and 12 cells.

