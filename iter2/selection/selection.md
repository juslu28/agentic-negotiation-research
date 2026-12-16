# Selection (protocol v2 5.4), league close 2

Shares of the pie (%). Step 1: the top 5 of each pool by S2 on A_final (`rescore.md`). Step 2: S2_sel = U(F2)/2 + S_adv(fixed suite + one fresh O_dev attacker built against the candidate)/2; O_dev = 2,000,000 search games at n = 2,000, re-evaluated at n = 20,000, seed derived from `selection_tiebreak` and the candidate's name. Tie rule: within 2 paired simulation SE of the top on S2_sel (U and S_adv(c*) re-evaluated on `selection_tiebreak`, n = 20,000) the lower X_dev = U - S_adv(c*) wins.

Games: 357,840,000 (67,680,000 this run); 62 s.

## A* (every active main and exploration entry)

Pool size 12. **Winner: g02/a5/main1**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| g02/a3/main2 | 52.6 | 50.4 | 56.7 | 44.1 | odev_vs_g02/a3/main2 | 44.0 | 3.24 | 0.06 | no | 12.9 |
| g02/a3/main1 | 51.5 | 51.4 | 56.7 | 46.1 | odev_vs_g02/a3/main1 | 46.4 | 2.25 | 0.06 | no | 11.0 |
| g02/a2/main2 | 51.3 | 51.5 | 57.2 | 45.7 | odev_vs_g02/a2/main2 | 44.9 | 2.18 | 0.07 | no | 12.1 |
| g02/a5/main2 | 51.1 | 50.1 | 54.0 | 46.2 | odev_vs_g02/a5/main2 | 45.9 | 3.55 | 0.06 | no | 8.3 |
| g02/a5/main1 | 50.9 | 53.7 | 53.5 | 53.8 | odev_vs_g02/a5/main1|holdout(20) | 52.3 | 0.00 | 0.00 | yes | -0.0 |

## island I

Pool size 6. **Winner: g02/a2/main1**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| g02/a3/main2 | 52.6 | 50.4 | 56.7 | 44.1 | odev_vs_g02/a3/main2 | 44.0 | 4.40 | 0.07 | no | 12.9 |
| g02/a3/main1 | 51.5 | 51.4 | 56.7 | 46.1 | odev_vs_g02/a3/main1 | 46.4 | 3.41 | 0.06 | no | 11.0 |
| g02/a2/main2 | 51.3 | 51.5 | 57.2 | 45.7 | odev_vs_g02/a2/main2 | 44.9 | 3.34 | 0.07 | no | 12.1 |
| g02/a2/main1 | 50.4 | 54.8 | 55.9 | 53.7 | odev_vs_g02/a2/main1|holdout(20) | 44.5 | 0.00 | 0.00 | yes | 2.6 |
| g02/a1/main2 | 49.7 | 54.2 | 54.7 | 53.7 | odev_vs_g02/a1/main2|holdout(20) | 44.4 | 0.62 | 0.00 | no | 1.3 |

## island II

Pool size 6. **Winner: g02/a5/main1**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| g02/a5/main2 | 51.1 | 50.1 | 54.0 | 46.2 | odev_vs_g02/a5/main2 | 45.9 | 3.55 | 0.06 | no | 8.3 |
| g02/a5/main1 | 50.9 | 53.7 | 53.5 | 53.8 | odev_vs_g02/a5/main1|holdout(20) | 52.3 | 0.00 | 0.00 | yes | -0.0 |
| g02/a4/main2 | 50.9 | 51.0 | 53.5 | 48.4 | extrapolating_holdout(3) | 44.4 | 2.68 | 0.03 | no | 5.5 |
| g02/a4/main1 | 50.8 | 50.8 | 52.5 | 49.0 | extrapolating_holdout(3) | 46.4 | 2.89 | 0.05 | no | 3.7 |
| g02/a6/main1 | 50.7 | 52.3 | 53.5 | 51.2 | extrapolating_holdout(2)|odev_vs_g02/a6/main1 | 50.5 | 1.33 | 0.07 | no | 2.4 |

## C* (classes b-f)

Pool size 60. **Winner: c2_control_seed_5_s2_g02_1**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| c2_control_seed_3_s4_g02_1 | 58.0 | 43.6 | 51.1 | 36.0 | odev_vs_c2_control_seed_3_s4_g02_1 | 36.0 | 10.45 | 0.09 | no | 15.4 |
| c2_control_seed_5_s2_g02_1 | 54.8 | 54.0 | 57.8 | 50.3 | odev_vs_c2_control_seed_5_s2_g02_1|holdout(20) | 42.3 | 0.00 | 0.00 | yes | 7.5 |
| l2-agentgg-1 | 53.4 | 52.9 | 57.8 | 47.9 | odev_vs_l2-agentgg-1|holdout(20) | 36.5 | 1.17 | 0.06 | no | 9.9 |
| c2_control_seed_1_s2_g02_1 | 51.4 | 49.5 | 58.6 | 40.3 | pp_br(last)|odev_vs_c2_control_seed_1_s2_g02_1 | 40.2 | 4.55 | 0.06 | no | 18.4 |
| l2-agentgg-2 | 50.9 | 50.1 | 57.1 | 43.1 | odev_vs_l2-agentgg-2|holdout(20) | 38.1 | 3.93 | 0.06 | no | 14.0 |

## class control

Pool size 5. **Winner: c2_control_seed_5_s2_g02_1**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| c2_control_seed_3_s4_g02_1 | 58.0 | 43.6 | 51.1 | 36.0 | odev_vs_c2_control_seed_3_s4_g02_1 | 36.0 | 10.45 | 0.09 | no | 15.4 |
| c2_control_seed_5_s2_g02_1 | 54.8 | 54.0 | 57.8 | 50.3 | odev_vs_c2_control_seed_5_s2_g02_1|holdout(20) | 42.3 | 0.00 | 0.00 | yes | 7.5 |
| c2_control_seed_1_s2_g02_1 | 51.4 | 49.5 | 58.6 | 40.3 | pp_br(last)|odev_vs_c2_control_seed_1_s2_g02_1 | 40.2 | 4.55 | 0.06 | no | 18.4 |
| c2_control_seed_4_s1_g02_1 | 50.5 | 49.9 | 58.5 | 41.2 | odev_vs_c2_control_seed_4_s1_g02_1 | 40.4 | 4.18 | 0.06 | no | 17.4 |
| c2_control_seed_2_s1_g02_1 | 46.5 | 48.6 | 57.7 | 39.5 | pp_br(last)|odev_vs_c2_control_seed_2_s1_g02_1 | 39.7 | 5.44 | 0.07 | no | 18.4 |

## class pocket

Pool size 3. **Winner: pocket_pocket_seed_3**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| pocket_pocket_seed_3 | 48.7 | 48.7 | 48.3 | 49.1 | anchor_ultimatum(0.15,hold,10)|extrapolating_holdout(0.75) | 52.5 | 0.00 | 0.00 | yes | -0.6 |
| pocket_pocket_seed_1 | 48.6 | 48.6 | 48.8 | 48.4 | anchor_ultimatum(0.15,hold,10)|extrapolating_holdout(0.75) | 48.3 | 0.09 | 0.03 | no | 0.5 |
| pocket_pocket_seed_2 | 48.1 | 48.2 | 47.2 | 49.1 | anchor_ultimatum(0.15,hold,10)|extrapolating_holdout(0.5) | 48.9 | 0.56 | 0.05 | no | -1.6 |

## class theory

Pool size 4. **Winner: D_E2**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| CSB_E2 | 46.7 | 45.6 | 55.8 | 35.5 | odev_vs_CSB_E2|extrapolating_holdout(1) | 35.1 | 2.36 | 0.11 | no | 20.5 |
| D_E2 | 46.4 | 48.0 | 49.3 | 46.6 | odev_vs_D_E2|anchor_ultimatum(0.15,hold,10) | 46.3 | 0.00 | 0.00 | yes | 2.9 |
| PP_E2 | 44.6 | 44.8 | 39.4 | 50.3 | anchor_ultimatum(0.15,hold,10)|extrapolating_holdout(0.25) | 50.0 | 3.14 | 0.08 | no | -10.3 |
| AGD_E2 | 44.0 | 41.9 | 49.1 | 34.6 | holdout(20)|extrapolating_holdout(1) | 37.8 | 6.10 | 0.12 | no | 14.7 |

## class published

Pool size 24. **Winner: l2-agentgg-1**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| l2-agentgg-1 | 53.4 | 52.9 | 57.8 | 47.9 | odev_vs_l2-agentgg-1|holdout(20) | 36.5 | 0.00 | 0.00 | yes | 9.9 |
| l2-agentgg-2 | 50.9 | 50.1 | 57.1 | 43.1 | odev_vs_l2-agentgg-2|holdout(20) | 38.1 | 2.76 | 0.05 | no | 14.0 |
| l2-the_fawkes-1 | 46.1 | 46.3 | 52.8 | 39.8 | odev_vs_l2-the_fawkes-1|extrapolating_holdout(1) | 40.9 | 6.53 | 0.08 | no | 13.2 |
| l2-the_fawkes-2 | 45.2 | 42.2 | 54.1 | 30.2 | extrapolating_holdout(3)|extrapolating_holdout(0.5) | 34.1 | 10.69 | 0.11 | no | 24.0 |
| l2-aspiration_adaptation-2 | 44.5 | 48.4 | 48.1 | 48.6 | odev_vs_l2-aspiration_adaptation-2|extrapolating_holdout(3) | 35.7 | 4.50 | 0.05 | no | -0.4 |

## class tactics

Pool size 24. **Winner: tft_dev2**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| tft_dev1 | 45.3 | 39.4 | 41.4 | 37.4 | mimic(tft_dev1,k=4,d=4)|odev_vs_tft_dev1 | 35.1 | 3.27 | 0.07 | no | 4.3 |
| tft_dev2 | 43.7 | 42.7 | 44.2 | 41.2 | odev_vs_tft_dev2|mimic(conceder_dev1,k=4,d=4) | 30.4 | 0.00 | 0.00 | yes | 3.2 |
| boulware_dev2 | 41.0 | 36.2 | 54.4 | 18.0 | odev_vs_boulware_dev2|holdout(10) | 26.9 | 6.53 | 0.13 | no | 36.5 |
| boulware_dev1 | 40.6 | 36.7 | 55.4 | 18.0 | extrapolating_holdout(3)|holdout(10) | 27.4 | 6.02 | 0.13 | no | 37.5 |
| hardliner_dev2 | 39.0 | 39.0 | 36.1 | 41.8 | anchor_ultimatum(0.15,hold,10)|extrapolating_holdout(0.25) | 41.9 | 3.72 | 0.10 | no | -5.4 |

## best holdout variant

Pool size 8. **Winner: holdout(20)**.

| candidate | S2 (A_final) | S2_sel | U | S_adv_sel | c* (sel) | S_adv vs O_dev alone | gap | paired SE | tied | X_dev |
|---|---|---|---|---|---|---|---|---|---|---|
| holdout(20) | 22.2 | 22.0 | 33.5 | 10.6 | odev_vs_holdout(20)|pp_br(last) | 10.9 | 0.00 | 0.00 | yes | 22.9 |
| holdout(15) | 20.8 | 20.7 | 34.6 | 6.8 | odev_vs_holdout(15)|pp_br(last) | 6.8 | 1.33 | 0.02 | no | 27.8 |
| holdout(10) | 20.4 | 20.4 | 36.8 | 3.9 | odev_vs_holdout(10)|pp_br(last) | 3.9 | 1.66 | 0.03 | no | 32.9 |
| holdout(8) | 20.3 | 20.3 | 37.5 | 3.0 | odev_vs_holdout(8)|pp_br(last) | 3.0 | 1.74 | 0.03 | no | 34.5 |
| holdout(6) | 19.8 | 19.8 | 37.3 | 2.3 | odev_vs_holdout(6)|pp_br(last) | 2.3 | 2.21 | 0.04 | no | 35.0 |
