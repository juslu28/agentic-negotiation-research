# Selection re-score on A_final (league close 2)

Shares of the pie (%). S2 = U/2 + S_adv/2. U against F2 (strata weighted equally) at n = 20,000 per role per member; S_adv against the fixed suite and every league attacker (108 attackers), every attacker at n = 20,000 per role, the top 3 re-scored at n = 20,000; c* per role with the 0.5-point tie band; an entry's own agent's attackers never count. Seed key: `selection_rescore`. Games: 729,680,000 (63,280,000 this run); 57 s.

| rank | candidate | class | author / island | S2 | U | S_adv | c* | S_adv fixed | S2 (no tie) | worst stratum |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | c2_control_seed_3_s4_g02_1 | control | control2-control_seed_3 | 58.0 | 51.1 | 64.8 | mimic(anchor_split_dev1,k=4,d=4) | 64.8 | 58.0 | 41.7 |
| 2 | c2_control_seed_5_s2_g02_1 | control | control2-control_seed_5 | 54.8 | 57.8 | 51.9 | g00/a3/attack2|g02/a5/attack2 | 58.7 | 54.8 | 48.5 |
| 3 | l2-agentgg-1 | published | published | 53.4 | 57.8 | 49.0 | g02/a5/attack1|g00/a6/attack2 | 56.5 | 53.4 | 47.4 |
| 4 | g02/a3/main2 | ai | a3 / I | 52.6 | 56.7 | 48.6 | g01/a5/attack1|g01/a5/attack2 | 40.1 | 52.6 | 48.7 |
| 5 | g02/a3/main1 | ai | a3 / I | 51.5 | 56.7 | 46.3 | g00/a4/attack1 | 40.5 | 51.5 | 48.1 |
| 6 | c2_control_seed_1_s2_g02_1 | control | control2-control_seed_1 | 51.4 | 58.6 | 44.2 | g00/a4/attack2 | 40.6 | 53.7 | 51.3 |
| 7 | g02/a2/main2 | ai | a2 / I | 51.3 | 57.2 | 45.4 | g00/a4/attack1 | 39.9 | 51.3 | 47.9 |
| 8 | g02/a5/main2 | ai | a5 / II | 51.1 | 54.0 | 48.3 | g01/a2/attack2 | 53.6 | 51.1 | 45.1 |
| 9 | g02/a5/main1 | ai | a5 / II | 50.9 | 53.5 | 48.3 | g01/a1/attack2|g01/a2/attack2 | 53.6 | 50.9 | 44.2 |
| 10 | l2-agentgg-2 | published | published | 50.9 | 57.1 | 44.7 | g00/a3/attack2 | 43.1 | 50.9 | 48.7 |
| 11 | g02/a4/main2 | ai | a4 / II | 50.9 | 53.5 | 48.2 | extrapolating_holdout(3) | 48.2 | 50.9 | 43.7 |
| 12 | g02/a4/main1 | ai | a4 / II | 50.8 | 52.5 | 49.0 | extrapolating_holdout(3) | 49.0 | 50.8 | 42.7 |
| 13 | g02/a6/main1 | ai | a6 / II | 50.7 | 53.5 | 48.0 | holdout(15)|g01/a5/attack2 | 58.4 | 50.7 | 44.2 |
| 14 | c2_control_seed_4_s1_g02_1 | control | control2-control_seed_4 | 50.5 | 58.5 | 42.6 | g00/a4/attack2 | 44.9 | 50.5 | 51.2 |
| 15 | g02/a2/main1 | ai | a2 / I | 50.4 | 55.9 | 44.8 | g01/a3/attack1|g02/a5/attack1 | 53.5 | 50.4 | 47.7 |
| 16 | g02/a1/main2 | ai | a1 / I | 49.7 | 54.7 | 44.8 | g01/a2/attack2|g02/a5/attack1 | 53.5 | 49.7 | 46.8 |
| 17 | pocket_pocket_seed_3 | pocket | pocket | 48.7 | 48.3 | 49.1 | g00/a6/attack1|extrapolating_holdout(0.75) | 49.1 | 48.7 | 36.0 |
| 18 | g02/a6/main2 | ai | a6 / II | 48.7 | 50.5 | 46.8 | extrapolating_holdout(2)|holdout(8) | 46.8 | 48.7 | 38.0 |
| 19 | pocket_pocket_seed_1 | pocket | pocket | 48.6 | 48.8 | 48.3 | g00/a6/attack1|extrapolating_holdout(0.75) | 48.3 | 48.6 | 36.7 |
| 20 | g02/a1/main1 | ai | a1 / I | 48.2 | 57.0 | 39.4 | g00/a4/attack1|g00/a4/attack2 | 41.9 | 52.4 | 48.3 |
| 21 | pocket_pocket_seed_2 | pocket | pocket | 48.1 | 47.2 | 49.0 | g00/a4/attack1|extrapolating_holdout(0.5) | 49.0 | 48.1 | 34.5 |
| 22 | CSB_E2 | theory | theory | 46.7 | 55.8 | 37.7 | g01/a3/attack1 | 35.4 | 46.7 | 48.6 |
| 23 | c2_control_seed_2_s1_g02_1 | control | control2-control_seed_2 | 46.5 | 57.7 | 35.3 | g00/a4/attack2|g00/a2/attack2 | 35.3 | 50.7 | 51.5 |
| 24 | D_E2 | theory | theory | 46.4 | 49.3 | 43.4 | g01/a5/attack2|g02/a1/attack2 | 46.5 | 46.4 | 40.6 |
| 25 | l2-the_fawkes-1 | published | published | 46.1 | 52.8 | 39.3 | g01/a3/attack1 | 39.8 | 46.1 | 43.3 |
| 26 | tft_dev1 | tactics | tactics | 45.3 | 41.4 | 49.1 | mimic(tft_dev1,k=4,d=4)|mimic(conceder_dev1,k=4,d=4) | 49.1 | 45.3 | 35.5 |
| 27 | l2-the_fawkes-2 | published | published | 45.2 | 54.1 | 36.3 | g00/a4/attack2|g00/a6/attack1 | 30.2 | 45.2 | 47.5 |
| 28 | PP_E2 | theory | theory | 44.6 | 39.4 | 49.9 | extrapolating_holdout(0.25) | 49.9 | 44.6 | 32.4 |
| 29 | l2-aspiration_adaptation-2 | published | published | 44.5 | 48.1 | 41.0 | g00/a6/attack2 | 47.5 | 44.5 | 43.8 |
| 30 | AGD_E2 | theory | theory | 44.0 | 49.1 | 39.0 | g00/a6/attack1 | 34.6 | 44.0 | 36.8 |
| 31 | tft_dev2 | tactics | tactics | 43.7 | 44.2 | 43.3 | mimic(conceder_dev1,k=4,d=4) | 41.8 | 43.7 | 39.5 |
| 32 | l2-nice_tit_for_tat-1 | published | published | 43.2 | 57.1 | 29.4 | g00/a2/attack2|commit(0.5) | 24.1 | 43.2 | 46.8 |
| 33 | l2-ponpoko-2 | published | published | 42.7 | 42.7 | 42.7 | g00/a2/attack1|mimic(steady_dev1,k=4,d=4) | 50.8 | 42.7 | 32.7 |
| 34 | l2-nice_tit_for_tat-2 | published | published | 42.3 | 55.3 | 29.4 | g00/a2/attack2|commit(0.5) | 24.1 | 42.3 | 44.1 |
| 35 | l2-omac-2 | published | published | 41.4 | 43.5 | 39.4 | g00/a4/attack2|g00/a6/attack1 | 35.2 | 41.4 | 29.1 |
| 36 | boulware_dev2 | tactics | tactics | 41.0 | 54.4 | 27.7 | g00/a4/attack1|g01/a1/attack2 | 17.9 | 41.0 | 47.0 |
| 37 | boulware_dev1 | tactics | tactics | 40.6 | 55.4 | 25.9 | g01/a1/attack2|g00/a6/attack1 | 17.9 | 40.6 | 46.7 |
| 38 | hardliner_dev2 | tactics | tactics | 39.0 | 36.1 | 41.9 | extrapolating_holdout(0.25) | 41.9 | 39.0 | 30.5 |
| 39 | rusher_dev1 | tactics | tactics | 38.6 | 55.2 | 22.0 | g00/a4/attack2|extrapolating_holdout(0.5) | 22.0 | 38.6 | 47.7 |
| 40 | rusher_dev2 | tactics | tactics | 36.9 | 55.3 | 18.6 | g00/a4/attack2|g00/a6/attack1 | 15.8 | 36.9 | 43.4 |
| 41 | l2-nash_seeker-2 | published | published | 36.7 | 42.3 | 31.2 | g00/a3/attack1|holdout(15) | 31.5 | 36.7 | 33.1 |
| 42 | l2-schelling_focal-1 | published | published | 36.0 | 31.5 | 40.5 | extrapolating_holdout(0.25) | 40.5 | 36.0 | 27.8 |
| 43 | l2-schelling_focal-2 | published | published | 35.0 | 31.0 | 39.1 | extrapolating_holdout(0.25) | 39.1 | 35.0 | 27.8 |
| 44 | l2-nash_seeker-1 | published | published | 34.6 | 38.4 | 30.8 | holdout(15)|holdout(10) | 30.8 | 34.6 | 30.1 |
| 45 | l2-cuhkagent-1 | published | published | 34.4 | 54.4 | 14.3 | g00/a4/attack2|g00/a6/attack1 | 2.5 | 34.4 | 46.4 |
| 46 | steady_dev1 | tactics | tactics | 32.2 | 50.5 | 13.9 | g00/a6/attack1|holdout(8) | 13.9 | 32.2 | 33.2 |
| 47 | fair_dev1 | tactics | tactics | 32.2 | 33.6 | 30.8 | extrapolating_holdout(1) | 30.8 | 32.2 | 26.9 |
| 48 | l2-zero-intelligence-constrained-trader-2 | published | published | 30.5 | 37.8 | 23.2 | g00/a2/attack1 | 47.2 | 30.5 | 21.8 |
| 49 | l2-ponpoko-1 | published | published | 30.4 | 31.0 | 29.8 | g00/a2/attack1|mimic(steady_dev1,k=4,d=4) | 35.3 | 30.5 | 23.0 |
| 50 | hardliner_dev1 | tactics | tactics | 29.8 | 29.1 | 30.4 | extrapolating_holdout(0.25) | 30.4 | 29.8 | 24.4 |
| 51 | l2-cuhkagent-2 | published | published | 29.2 | 51.4 | 7.0 | g00/a4/attack2|g00/a6/attack1 | 2.4 | 29.2 | 34.8 |
| 52 | l2-omac-1 | published | published | 25.3 | 43.1 | 7.4 | g01/a3/attack1 | 4.0 | 25.3 | 25.9 |
| 53 | steady_dev2 | tactics | tactics | 24.7 | 44.9 | 4.4 | g00/a4/attack1|g01/a4/attack1 | 4.4 | 24.7 | 24.9 |
| 54 | l2-bayesian-reservation-learner-2 | published | published | 24.5 | 34.1 | 14.9 | g01/a4/attack1 | 11.3 | 24.5 | 22.1 |
| 55 | l2-aspiration_adaptation-1 | published | published | 24.1 | 45.8 | 2.4 | g00/a4/attack2|extrapolating_holdout(0.75) | 2.4 | 24.1 | 34.1 |
| 56 | l2-bayesian-reservation-learner-1 | published | published | 23.8 | 34.1 | 13.5 | mimic(boulware_dev2,k=4,d=4)|mimic(rusher_dev1,k=4,d=4) | 13.5 | 23.8 | 22.5 |
| 57 | conceder_dev2 | tactics | tactics | 23.7 | 40.6 | 6.9 | g00/a6/attack1 | 7.7 | 23.7 | 25.4 |
| 58 | fair_dev2 | tactics | tactics | 22.6 | 28.8 | 16.5 | g00/a4/attack1|g01/a4/attack1 | 16.3 | 22.6 | 19.5 |
| 59 | holdout(20) | tactics | tactics | 22.2 | 33.5 | 10.8 | g00/a4/attack1 | 10.5 | 22.2 | 22.1 |
| 60 | l2-gahboninho-2 | published | published | 21.8 | 39.0 | 4.7 | g00/a4/attack1|g01/a4/attack1 | 4.6 | 21.8 | 27.2 |
| 61 | conceder_dev1 | tactics | tactics | 21.7 | 42.0 | 1.5 | g00/a4/attack1 | 1.5 | 21.7 | 23.4 |
| 62 | holdout_dev1 | tactics | tactics | 21.2 | 34.1 | 8.4 | g00/a4/attack1 | 8.1 | 21.2 | 22.2 |
| 63 | holdout(15) | tactics | tactics | 20.8 | 34.6 | 6.9 | g00/a4/attack1 | 6.8 | 20.8 | 22.4 |
| 64 | holdout_dev2 | tactics | tactics | 20.8 | 34.6 | 6.9 | g00/a4/attack1 | 6.8 | 20.8 | 22.4 |
| 65 | holdout(10) | tactics | tactics | 20.4 | 36.8 | 3.9 | g00/a4/attack1 | 3.9 | 20.4 | 23.0 |
| 66 | holdout(8) | tactics | tactics | 20.3 | 37.5 | 3.0 | g00/a4/attack1 | 3.0 | 20.3 | 23.3 |
| 67 | holdout(6) | tactics | tactics | 19.8 | 37.3 | 2.3 | g00/a4/attack1 | 2.3 | 19.8 | 23.8 |
| 68 | holdout(2) | tactics | tactics | 19.7 | 37.8 | 1.5 | g00/a4/attack1 | 1.5 | 19.7 | 25.2 |
| 69 | anchor_split_dev1 | tactics | tactics | 19.6 | 37.0 | 2.3 | g00/a4/attack1 | 2.3 | 19.6 | 17.9 |
| 70 | holdout(4) | tactics | tactics | 19.5 | 37.2 | 1.8 | g00/a4/attack1 | 1.8 | 19.5 | 24.4 |
| 71 | anchor_split_dev2 | tactics | tactics | 19.3 | 36.6 | 2.1 | g00/a4/attack1 | 2.1 | 19.3 | 17.8 |
| 72 | l2-zero-intelligence-constrained-trader-1 | published | published | 18.1 | 29.5 | 6.6 | g00/a4/attack1|pp_br(last) | 6.6 | 18.1 | 17.3 |
| 73 | holdout(0) | tactics | tactics | 18.0 | 34.6 | 1.5 | g00/a4/attack1 | 1.5 | 18.0 | 13.9 |
| 74 | split_dev1 | tactics | tactics | 17.5 | 33.1 | 1.9 | g00/a4/attack1 | 1.9 | 17.5 | 15.6 |
| 75 | nibbler_dev2 | tactics | tactics | 15.8 | 30.0 | 1.7 | g00/a4/attack1 | 1.7 | 15.8 | 15.5 |
| 76 | pushover_dev2 | tactics | tactics | 15.3 | 29.1 | 1.5 | g00/a4/attack1 | 1.5 | 15.3 | 12.8 |
| 77 | pushover_dev1 | tactics | tactics | 15.1 | 28.8 | 1.5 | g00/a4/attack1 | 1.5 | 15.1 | 12.5 |
| 78 | split_dev2 | tactics | tactics | 14.1 | 26.6 | 1.7 | g00/a4/attack1 | 1.6 | 14.1 | 13.6 |
| 79 | l2-gahboninho-1 | published | published | 13.5 | 23.0 | 4.0 | g00/a4/attack1|g01/a4/attack1 | 4.0 | 13.5 | 15.9 |
| 80 | nibbler_dev1 | tactics | tactics | 12.4 | 23.1 | 1.7 | g00/a4/attack1 | 1.7 | 12.4 | 12.3 |
| 81 | never_trade | tactics | tactics | 0.0 | 0.0 | 0.0 | anchor_ultimatum(0.15,hold,10) | 0.0 | 0.0 | 0.0 |
