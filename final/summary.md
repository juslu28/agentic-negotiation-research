# Final evaluation

Mode: production. Started 2026-12-01T05:36:50+00:00, finished 2026-12-02T15:48:43+00:00. Payoffs in price points.

## Headline

Delta = U(A*; R) - U(C*; R) = 0.647 points (95% CI 0.192 to 1.101): Superior [projected P(no meaningful advantage | Delta = 0) = 0.552]. Delta_clean (K and L_R) = 0.715 (95% CI 0.065 to 1.364). No carried-by flag fires. Delegate level; conditional on one AI discovery run and on control seed 1. U(C*; R) = 6.384 points.

## Family 1 (Holm, 0.05, two-sided; directional)

- A* vs tuned_static (class b): 0.962 (95% CI 0.460 to 1.465), p = 0.0019, Holm-adjusted 0.0058: A* higher than tuned_static
- A* vs tuned_adaptive (class c): 1.075 (95% CI 0.550 to 1.600), p = 0.0013, Holm-adjusted 0.0052: A* higher than tuned_adaptive
- A* vs theory_AGD (class d): 0.918 (95% CI 0.322 to 1.514), p = 0.0051, Holm-adjusted 0.0062: A* higher than theory_AGD
- A* vs lit_optimal_stopping (class e): 0.830 (95% CI 0.358 to 1.302), p = 0.0031, Holm-adjusted 0.0062: A* higher than lit_optimal_stopping

## Family 2 (ablations; Holm, 0.05)

- A* minus H1 (w4:w4_probe_e_H1): 0.180 (95% CI 0.109 to 0.252), p = 0.0001: A* higher than w4:w4_probe_e_H1
- A* minus H2 (w4:w4_probe_e_H2): 0.907 (95% CI 0.561 to 1.252), p = 0.0001: A* higher than w4:w4_probe_e_H2
- A* minus H3 (w4:w4_probe_e_H3): 0.726 (95% CI 0.179 to 1.272), p = 0.0155: A* higher than w4:w4_probe_e_H3

## Exploitability (descriptive)

- w4:w4_probe_e: S_adv 3.001
- w1:w1_stahl_g4: S_adv 1.959
- w2:w2_adaptive_g3: S_adv 1.344
- w3:w3_g4a: S_adv 1.316
- c1_s2_g04_5: S_adv 2.743
- c2_s2_g04_1: S_adv 4.945
- c3_s1_g04_3: S_adv 4.843
- c4_s2_g04_3: S_adv 4.718
- c5_s3_g04_6: S_adv 4.711
- tuned_static: S_adv 3.314
- tuned_adaptive: S_adv 3.353
- theory_D: S_adv 4.240
- theory_PP: S_adv 8.180
- theory_CSB: S_adv 2.168
- theory_AGD: S_adv 4.833
- hardliner: S_adv 6.928
- split_difference: S_adv 0.489
- truthful_boulware: S_adv 0.125
- truthful_linear_tactic: S_adv 0.267
- truthful_conceder: S_adv 3.230
- never_trade: S_adv 0.000
- naive_acceptor: S_adv 1.633
- human-pooled-A: S_adv 2.613
- lit_optimal_stopping: S_adv 2.646

Frontier of (U(d; R), S_adv(d)): w2:w2_adaptive_g3, w4:w4_probe_e, c2_s2_g04_1, theory_PP.

## X_200, relabeled under protocol 9.3 (its power check failed before discovery): "payoff against a uniform mix of 5 tactics"

- w4:w4_probe_e: 4.971
- w1:w1_stahl_g4: 4.084
- w2:w2_adaptive_g3: 5.497
- w3:w3_g4a: 5.699
- c1_s2_g04_5: 0.175
- c2_s2_g04_1: 2.460
- c3_s1_g04_3: 3.552
- c4_s2_g04_3: 3.522
- c5_s3_g04_6: 3.529
- tuned_static: 0.993
- tuned_adaptive: 0.906
- theory_D: 4.971
- theory_PP: 1.700
- theory_CSB: 2.592
- theory_AGD: 1.793
- hardliner: 1.494
- split_difference: 0.062
- truthful_boulware: 1.651
- truthful_linear_tactic: 0.370
- truthful_conceder: 0.136
- never_trade: 0.000
- naive_acceptor: 0.370
- human-pooled-A: 0.004
- lit_optimal_stopping: 0.370

Stage files: stage1_primary.json (fd4860670ff8), stage2_family1.json (455150f52a6f), stage3_family2.json (b3b6c90b207e), stage4_sensitivity.json (4ac431be3cfa), stage5_oracle.json (dc0c0fd65356), stage6_x200.json (480aa9011c1e)
