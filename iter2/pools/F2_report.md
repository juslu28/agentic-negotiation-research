# F2 development pool: groups A and H in E2

Generated 2026-12-15 22:15 UTC by `scripts/coordinator/iter2_build_f2.py check`. Descriptive only (not a ledgered evaluation). Units: share of the pie (%), role-averaged; 50% is an even split of every deal.

## Contents

- **A** (AI-written): iteration 1's 40 strategies by 10 isolated authors (cluster = author). Iteration 1's four discovery workers' strategies are deliberately not in F2 (their detection rules were tuned to published agents that are now held out).
- **H** (human-calibrated, synthetic, not people): the 12 DEV cells x value mappings A and B (cluster = cell).
- **C** and **L** enter the manifest when the tactics and literature builders merge (manifest status: {'A': 'loaded', 'C': "pending: negotiation.tactics is not merged yet (No module named 'negotiation.tactics')", 'L': "pending: negotiation.literature.registry_e2 is not merged yet (No module named 'negotiation.literature.registry_e2')", 'H': 'loaded'}).

## E2 eligibility

Single-strategy firewall checks in E2 (negotiation.firewall_e2.check_strategy_e2(level='full'): E2 battery n=2000 vs the 8 probes, the 9 iteration-1 baselines and F2 (groups present) + self-play; E2 production size n=10000 vs F2; subprocess under PYTHONHASHSEED 0 and 1729; speed n=10000 limit 0.5 s). A: every check required. H (package code, no single source file): validity_ir, determinism, seed_independence and speed required, as in iteration 1.

Result: 64 of 64 passed. Excluded: none.

## Per member in E2 (n = 5,000 per role, seed 20261215)

Deal rate and share against itself, iteration 1's `linear` and `boulware` baselines. In self-play the share is half the efficiency.

| Member | Group | Cluster | E2 check | Deal self | Share self | Deal vs linear | Share vs linear | Deal vs boulware | Share vs boulware |
|---|---|---|---|---|---|---|---|---|---|
| `A_a01_s01_steady_closer` | A | a01 | pass | 0.69 | 45.6 | 0.84 | 60.3 | 0.84 | 52.5 |
| `A_a01_s02_quick_deal` | A | a01 | pass | 0.84 | 49.2 | 0.90 | 51.2 | 0.92 | 35.9 |
| `A_a01_s03_patient_holder` | A | a01 | pass | 0.55 | 40.2 | 0.77 | 69.6 | 0.77 | 63.7 |
| `A_a01_s04_adaptive_hurry` | A | a01 | pass | 0.81 | 48.5 | 0.88 | 62.8 | 0.91 | 45.0 |
| `A_a02_a02_guarded` | A | a02 | pass | 0.67 | 45.9 | 0.84 | 61.5 | 0.84 | 45.8 |
| `A_a02_a02_patient` | A | a02 | pass | 0.79 | 48.4 | 0.90 | 66.4 | 0.90 | 49.3 |
| `A_a02_a02_quick` | A | a02 | pass | 0.79 | 48.4 | 0.90 | 57.3 | 0.90 | 43.6 |
| `A_a02_a02_steady` | A | a02 | pass | 0.84 | 49.2 | 0.92 | 59.6 | 0.92 | 41.4 |
| `A_a03_a03_bayes_hold` | A | a03 | pass | 0.91 | 50.2 | 0.96 | 90.0 | 0.93 | 83.8 |
| `A_a03_a03_bayes_sniper` | A | a03 | pass | 0.79 | 48.4 | 0.93 | 89.1 | 0.94 | 86.9 |
| `A_a03_a03_curve_fit` | A | a03 | pass | 0.93 | 50.3 | 0.97 | 75.3 | 0.95 | 70.2 |
| `A_a03_a03_sniper_curve` | A | a03 | pass | 0.90 | 50.1 | 0.96 | 50.7 | 0.95 | 30.6 |
| `A_a04_adaptive_haggler` | A | a04 | pass | 0.92 | 49.9 | 0.96 | 44.3 | 0.98 | 22.2 |
| `A_a04_bazaar_anchor` | A | a04 | pass | 0.83 | 48.4 | 0.89 | 57.2 | 0.95 | 38.5 |
| `A_a04_patient_closer` | A | a04 | pass | 0.87 | 48.9 | 0.90 | 62.7 | 0.97 | 38.8 |
| `A_a04_ritual_midpoint` | A | a04 | pass | 0.87 | 49.2 | 0.95 | 47.4 | 0.99 | 18.7 |
| `A_a05_a05_balanced` | A | a05 | pass | 0.74 | 47.0 | 0.95 | 72.0 | 0.92 | 63.3 |
| `A_a05_a05_brisk` | A | a05 | pass | 0.80 | 48.8 | 0.96 | 74.2 | 0.92 | 65.8 |
| `A_a05_a05_firm` | A | a05 | pass | 0.65 | 42.6 | 0.95 | 83.9 | 0.92 | 81.4 |
| `A_a05_a05_patient` | A | a05 | pass | 0.70 | 45.1 | 0.95 | 77.8 | 0.92 | 72.6 |
| `A_a06_a06_bafo` | A | a06 | pass | 0.60 | 42.4 | 0.80 | 48.8 | 0.80 | 43.0 |
| `A_a06_a06_benchmark` | A | a06 | pass | 0.63 | 44.1 | 0.82 | 46.8 | 0.75 | 39.3 |
| `A_a06_a06_closer` | A | a06 | pass | 0.62 | 43.5 | 0.82 | 50.8 | 0.75 | 46.7 |
| `A_a06_a06_patient` | A | a06 | pass | 0.51 | 38.2 | 0.78 | 54.3 | 0.75 | 52.4 |
| `A_a07_a07_fair_even` | A | a07 | pass | 0.96 | 50.5 | 0.98 | 59.8 | 0.98 | 35.3 |
| `A_a07_a07_fair_firm` | A | a07 | pass | 0.91 | 50.0 | 0.95 | 58.5 | 0.96 | 33.3 |
| `A_a07_a07_fair_guard` | A | a07 | pass | 0.98 | 50.6 | 0.99 | 60.6 | 0.99 | 35.3 |
| `A_a07_a07_fair_recip` | A | a07 | pass | 0.98 | 50.6 | 0.99 | 66.1 | 0.99 | 42.7 |
| `A_a08_a08_fair` | A | a08 | pass | 0.92 | 50.3 | 0.96 | 38.0 | 0.96 | 23.7 |
| `A_a08_a08_mirror` | A | a08 | pass | 0.90 | 50.1 | 0.95 | 48.7 | 0.95 | 30.8 |
| `A_a08_a08_steady` | A | a08 | pass | 0.85 | 49.3 | 0.92 | 51.4 | 0.92 | 36.7 |
| `A_a08_a08_swift` | A | a08 | pass | 0.92 | 50.3 | 0.96 | 37.1 | 0.96 | 23.2 |
| `A_a09_a09_closer` | A | a09 | pass | 0.71 | 46.2 | 0.86 | 52.2 | 0.86 | 67.7 |
| `A_a09_a09_poker` | A | a09 | pass | 0.66 | 44.1 | 0.82 | 57.2 | 0.83 | 71.0 |
| `A_a09_a09_shark` | A | a09 | pass | 0.69 | 45.2 | 0.81 | 65.7 | 0.83 | 72.9 |
| `A_a09_a09_trickster` | A | a09 | pass | 0.69 | 44.7 | 0.83 | 58.1 | 0.84 | 69.2 |
| `A_a10_a10_bayes` | A | a10 | pass | 0.86 | 49.4 | 0.95 | 97.9 | 0.92 | 92.9 |
| `A_a10_a10_commit` | A | a10 | pass | 0.79 | 45.8 | 0.95 | 98.1 | 0.92 | 94.9 |
| `A_a10_a10_hardball` | A | a10 | pass | 0.78 | 47.3 | 0.96 | 97.8 | 0.92 | 94.1 |
| `A_a10_a10_sniper` | A | a10 | pass | 0.83 | 49.3 | 0.90 | 79.9 | 0.93 | 56.0 |
| `human-bike-hi` | H | bike-hi | pass | 0.81 | 43.7 | 0.77 | 15.0 | 0.52 | 3.0 |
| `human-bike-lo` | H | bike-lo | pass | 0.70 | 38.9 | 0.68 | 16.3 | 0.38 | 2.9 |
| `human-car-hi` | H | car-hi | pass | 0.64 | 36.4 | 0.65 | 12.8 | 0.37 | 2.0 |
| `human-car-lo` | H | car-lo | pass | 0.66 | 37.5 | 0.63 | 15.3 | 0.30 | 2.1 |
| `human-electronics-hi` | H | electronics-hi | pass | 0.73 | 40.6 | 0.69 | 14.2 | 0.40 | 2.5 |
| `human-electronics-lo` | H | electronics-lo | pass | 0.73 | 40.5 | 0.71 | 18.0 | 0.43 | 3.9 |
| `human-furniture-hi` | H | furniture-hi | pass | 0.78 | 42.5 | 0.75 | 14.6 | 0.48 | 2.8 |
| `human-furniture-lo` | H | furniture-lo | pass | 0.74 | 41.3 | 0.72 | 16.9 | 0.47 | 3.3 |
| `human-housing-hi` | H | housing-hi | pass | 0.72 | 40.1 | 0.70 | 13.3 | 0.42 | 2.3 |
| `human-housing-lo` | H | housing-lo | pass | 0.70 | 39.0 | 0.70 | 15.9 | 0.43 | 2.9 |
| `human-phone-hi` | H | phone-hi | pass | 0.79 | 42.7 | 0.75 | 14.3 | 0.46 | 2.5 |
| `human-phone-lo` | H | phone-lo | pass | 0.75 | 41.5 | 0.73 | 16.7 | 0.48 | 3.4 |
| `human-B-bike-hi` | H | bike-hi | pass | 0.92 | 47.0 | 0.85 | 6.5 | 0.64 | 1.7 |
| `human-B-bike-lo` | H | bike-lo | pass | 0.83 | 43.7 | 0.77 | 8.8 | 0.51 | 1.7 |
| `human-B-car-hi` | H | car-hi | pass | 0.87 | 45.1 | 0.74 | 6.0 | 0.46 | 1.3 |
| `human-B-car-lo` | H | car-lo | pass | 0.79 | 42.4 | 0.72 | 8.0 | 0.41 | 1.2 |
| `human-B-electronics-hi` | H | electronics-hi | pass | 0.89 | 45.7 | 0.79 | 6.7 | 0.53 | 1.5 |
| `human-B-electronics-lo` | H | electronics-lo | pass | 0.82 | 43.3 | 0.80 | 9.7 | 0.58 | 2.1 |
| `human-B-furniture-hi` | H | furniture-hi | pass | 0.91 | 46.6 | 0.83 | 6.2 | 0.60 | 1.5 |
| `human-B-furniture-lo` | H | furniture-lo | pass | 0.85 | 45.2 | 0.81 | 10.1 | 0.59 | 2.3 |
| `human-B-housing-hi` | H | housing-hi | pass | 0.90 | 46.0 | 0.79 | 5.7 | 0.53 | 1.3 |
| `human-B-housing-lo` | H | housing-lo | pass | 0.85 | 44.5 | 0.79 | 7.8 | 0.56 | 1.6 |
| `human-B-phone-hi` | H | phone-hi | pass | 0.91 | 47.0 | 0.82 | 6.1 | 0.59 | 1.4 |
| `human-B-phone-lo` | H | phone-lo | pass | 0.87 | 46.0 | 0.82 | 9.9 | 0.61 | 2.3 |

## H models: dynamics in E2 against iteration 1's E0

Self-play of each H model (n = 5,000, seed 20261215), pooled over the 12 cells of each mapping. E0 is iteration 1's game (T = 20 turns, 10 rounds, breakdown q = 0.05, independent values, so some E0 games cannot trade). Round k = turns 2k-2 and 2k-1; the final response counts in the last round. Opening ratios: the seller's first ask / 100 and the buyer's first counter / the seller's ask (medians).

**Mapping A**

| Game | Deal rate | Walk-away rate | Mean agreement round | Seller opening / 100 | Buyer first counter / ask | Agreements by round |
|---|---|---|---|---|---|---|
| E2 | 0.73 | 0.27 | 2.94 | 1.00 | 0.49 | 1: 0.01, 2: 0.32, 3: 0.48, 4: 0.14, 5: 0.06 |
| E0 | 0.30 | 0.49 | 2.89 | 1.00 | 0.35 | 1: 0.01, 2: 0.34, 3: 0.47, 4: 0.13, 5: 0.03, 6: 0.01 |

**Mapping B**

| Game | Deal rate | Walk-away rate | Mean agreement round | Seller opening / 100 | Buyer first counter / ask | Agreements by round |
|---|---|---|---|---|---|---|
| E2 | 0.87 | 0.13 | 2.43 | 0.44 | 0.68 | 1: 0.07, 2: 0.53, 3: 0.32, 4: 0.06, 5: 0.02 |
| E0 | 0.38 | 0.41 | 2.38 | 0.76 | 0.47 | 1: 0.08, 2: 0.54, 3: 0.31, 4: 0.05, 5: 0.01 |

## Validity note

The H models were fitted to CraigslistBargain chats that had **no 5-round limit** (no fixed deadline at all), then mapped onto iteration 1's 10-round E0 game; E2 cuts the game to 5 rounds without refitting. They neither know nor react to the deadline, so the deadline effect that theory predicts for strategic players is absent from their own play: in E2 self-play 79% (mapping A) and 85% (B) of their agreements come in rounds 2-3 and only 6% and 2% in round 5, much as in E0. The cut therefore rarely binds in their own play, but it would against an opponent that stalls. The bigger change is the values: in E2 a deal is always possible, so every walk-away (fitted hazard, unchanged) destroys surplus; 27% (A) and 13% (B) of their self-play games end that way. Against tough opponents they walk or concede a lot (see their low shares against `boulware` above). The models also never saw ordered values. Treat H as a synthetic stress test calibrated to human openings, concession sizes and walk-away rates, not as a prediction of how people would play a five-round game.
