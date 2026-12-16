# Final evaluation, iteration 2

Mode: production. Started 2026-12-16T14:26:10+00:00, finished 2026-12-16T14:51:29+00:00. Payoffs are shares of the pie (%); E[v - c] = 33.6667 points.

## Headline

Delta = U(A*; R2) - U(C*; R2) = -6.81 share points of the pie (95% CI -8.35 to -5.26; m = 3.0): no meaningful advantage (worse) [projected P(no meaningful advantage | Delta = 0) = 0.885]. Without H: -3.60 (95% CI -5.66 to -1.55). 10% rule (A* over T* = derived/a_star_distilled, tier 2): U ratio - 1 = 2.1% (95% CI 1.8% to 2.4%): not needed: A* is executable without a computer. No flag fires. U(A*; R2) = 46.7%, U(C*; R2) = 53.5% of the pie; strategy level, conditional on one league run.

## Family 1 (Holm, 0.05, two-sided; directional)

- A* vs pocket_pocket_seed_3 (pocket): -1.44 (95% CI -4.65 to 1.77), Holm-adjusted p = 0.7296: no conclusion
- A* vs D_E2 (theory): -0.50 (95% CI -1.96 to 0.96), Holm-adjusted p = 0.7296: no conclusion
- A* vs l2-agentgg-1 (published): -6.19 (95% CI -7.76 to -4.62), Holm-adjusted p = 0.0000: A* lower than l2-agentgg-1
- A* vs tft_dev2 (tactics): 8.42 (95% CI 5.39 to 11.44), Holm-adjusted p = 0.0000: A* higher than tft_dev2

## The 10% rule

- A* over T* = derived/a_star_distilled: 2.1% (95% CI 1.8%, 2.4%; Fieller-type, descriptive): not needed: A* is executable without a computer

## Exploitability (descriptive; oracle: lite)

- g02/a5/main1: S_adv 44.90 (with league attackers 44.90), X 1.81
- c2_control_seed_5_s2_g02_1: S_adv 51.20 (with league attackers 51.20), X 2.31
- g02/a2/main1: S_adv 44.69 (with league attackers 44.69), X 5.87
- pocket_pocket_seed_3: S_adv 48.97 (with league attackers 48.97), X -0.83
- D_E2: S_adv 40.81 (with league attackers 50.57), X 6.40
- l2-agentgg-1: S_adv 44.93 (with league attackers 48.83), X 7.97
- tft_dev2: S_adv 30.76 (with league attackers 30.76), X 7.53
- derived/a_star_distilled: S_adv 45.11 (with league attackers 45.11), X 0.64
- g02/a1/main2: S_adv 44.69 (with league attackers 44.69), X 5.12
- g02/a2/main2: S_adv 45.44 (with league attackers 45.36), X 4.20
- g02/a3/main2: S_adv 42.97 (with league attackers 48.42), X 6.75
- g02/a4/main2: S_adv 48.12 (with league attackers 48.12), X 1.67
- g02/a5/main2: S_adv 44.90 (with league attackers 44.90), X 2.10
- g02/a6/main1: S_adv 47.58 (with league attackers 47.13), X 2.61
- c2_control_seed_1_s2_g02_1: S_adv 40.89 (with league attackers 40.89), X 11.02
- c2_control_seed_2_s1_g02_1: S_adv 38.72 (with league attackers 38.72), X 11.96
- c2_control_seed_3_s4_g02_1: S_adv 39.24 (with league attackers 39.24), X 7.94
- c2_control_seed_4_s1_g02_1: S_adv 40.04 (with league attackers 40.04), X 11.76
- PP_E2: S_adv 49.79 (with league attackers 49.79), X -10.81
- CSB_E2: S_adv 35.34 (with league attackers 35.34), X 15.82
- AGD_E2: S_adv 34.52 (with league attackers 34.52), X 11.52
- derived/a_star_H1: S_adv 21.97 (with league attackers 21.97), X 20.57
- derived/a_star_H2: S_adv 1.49 (with league attackers 1.49), X 42.93
- derived/a_star_Htheory: S_adv 38.99 (with league attackers 38.99), X 13.72
- holdout(20): S_adv 10.44 (with league attackers 10.44), X 19.40
- never_trade: S_adv 0.00 (with league attackers 0.00), X 0.00

Frontier of (U, S_adv): c2_control_seed_5_s2_g02_1.

Stage files: stage1_primary.json (a51c1342abf1), stage2_family1.json (bd719d64ccfa), stage3_exploitability.json (97ee8d8451bc), stage4_learning.json (96c45317147c), stage5_population.json (b3aa6e7aaae7), stage6_sensitivity.json (db40fc36e30c)
