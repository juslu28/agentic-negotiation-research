# League, generation 0

All numbers are **shares of the pie** (%): 50 means an even split of every deal. Each strategy plays both roles equally.

- **S2** = ½ U + ½ S_adv (the selection score).
- **U**: surplus against the development pool (4 groups weighted equally; n = 5,000 games per role per opponent).
- **S_adv**: what the strategy keeps against the attacker that earns the most for itself against it (c*; every attacker screened at n = 2,000, the top 3 re-scored at n = 10,000). **S_adv fixed** uses the fixed attacker suite only.
- An entry's S_adv never counts attackers written by its own agent. **S_adv (no tie)** drops the 0.5-point tie rule (c* = the attacker with the highest own share).
- Deal rate, efficiency (both sides' surplus / pie) and the mean agreement round (1 to 5).

| rank | entry | island | slot | S2 | U | S_adv | c* | S_adv (no tie) | S_adv fixed | worst group | deal rate | efficiency | mean round |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | g00/a4/main2 | II | main | 55.2 | 53.3 | 57.1 | g00/a2/attack1|mimic(conceder_dev1,k=4,d=4) | 57.1 | 61.7 | 43.0 | 0.44 | 0.67 | 3.88 |
| 2 | g00/a5/main1 | II | main | 54.5 | 55.5 | 53.4 | g00/a2/attack1|holdout(20) | 53.4 | 61.9 | 46.2 | 0.46 | 0.68 | 4.52 |
| 3 | g00/a5/main2 | II | main | 52.8 | 54.3 | 51.2 | g00/a2/attack1|holdout(20) | 51.2 | 60.9 | 44.4 | 0.45 | 0.66 | 4.50 |
| 4 | g00/a4/main1 | II | main | 51.7 | 54.6 | 48.8 | g00/a2/attack2|g00/a5/attack1 | 48.8 | 61.8 | 44.4 | 0.47 | 0.69 | 3.87 |
| 5 | g00/a3/main1 | I | main | 50.6 | 51.8 | 49.4 | g00/a4/attack1|g00/a4/attack2 | 49.4 | 47.9 | 40.5 | 0.51 | 0.71 | 4.15 |
| 6 | g00/a6/main2 | II | main | 50.5 | 54.7 | 46.3 | g00/a5/attack1 | 46.3 | 55.7 | 45.9 | 0.49 | 0.71 | 4.35 |
| 7 | g00/a2/main2 | I | main | 50.5 | 53.7 | 47.4 | extrapolating_holdout(2)|extrapolating_holdout(3) | 47.4 | 47.4 | 45.3 | 0.46 | 0.69 | 3.97 |
| 8 | g00/a2/main1 | I | main | 50.4 | 54.1 | 46.8 | g00/a4/attack1|g00/a5/attack1 | 46.8 | 57.0 | 45.2 | 0.46 | 0.69 | 3.97 |
| 9 | g00/a1/main2 | I | main | 49.0 | 53.8 | 44.3 | g00/a4/attack1 | 44.3 | 59.1 | 47.0 | 0.47 | 0.68 | 4.61 |
| 10 | g00/a3/main2 | I | main | 47.9 | 47.8 | 47.9 | g00/a4/attack1 | 47.9 | 47.9 | 36.1 | 0.43 | 0.65 | 4.04 |
| 11 | g00/a6/main1 | II | main | 47.9 | 56.0 | 39.8 | g00/a5/attack1|g00/a2/attack1 | 39.8 | 57.3 | 47.5 | 0.51 | 0.72 | 4.37 |
| 12 | g00/a1/main1 | I | main | 46.1 | 55.4 | 36.8 | g00/a4/attack1|g00/a2/attack1 | 36.8 | 58.9 | 48.9 | 0.50 | 0.70 | 4.61 |

## Island leaders

- Island I: **g00/a3/main1**; against a fresh automated attacker (O_dev) it keeps 47.6%
- Island II: **g00/a4/main2**; against a fresh automated attacker (O_dev) it keeps 47.5%

## Bounties

An attacker's bounty is the share it takes from a top-3 leader minus what the best fixed-suite attacker takes from that leader. Positive means it beats the fixed suite.

| attacker | g00/a4/main2 | g00/a5/main1 | g00/a5/main2 | mean bounty |
|---|---|---|---|---|
| g00/a5/attack1 | 20.8 (+3.1) | 28.2 (+3.3) | 25.9 (+1.2) | +2.5 |
| g00/a2/attack1 | 20.5 (+2.8) | 24.3 (-0.7) | 22.3 (-2.4) | -0.1 |
| g00/a4/attack1 | 23.3 (+5.6) | 22.5 (-2.5) | 19.4 (-5.3) | -0.7 |
| g00/a4/attack2 | 21.3 (+3.5) | 22.1 (-2.9) | 18.4 (-6.3) | -1.9 |
| g00/a2/attack2 | 16.6 (-1.1) | 19.2 (-5.7) | 16.2 (-8.4) | -5.1 |
| g00/a6/attack2 | 8.9 (-8.8) | 22.4 (-2.6) | 20.0 (-4.7) | -5.4 |
| g00/a3/attack2 | 3.5 (-14.2) | 17.9 (-7.1) | 17.8 (-6.8) | -9.4 |
| g00/a1/attack1 | 12.7 (-5.0) | 12.9 (-12.0) | 12.7 (-12.0) | -9.7 |
| g00/a6/attack1 | 5.5 (-12.2) | 16.6 (-8.3) | 14.4 (-10.3) | -10.3 |
| g00/a3/attack1 | 2.2 (-15.5) | 10.1 (-14.9) | 10.1 (-14.6) | -15.0 |
| g00/a1/attack2 | 2.4 (-15.4) | 5.9 (-19.0) | 5.9 (-18.8) | -17.7 |
| g00/a5/attack2 | 1.5 (-16.2) | 6.1 (-18.8) | 6.1 (-18.6) | -17.9 |

Best fixed-suite attacker per leader: g00/a4/main2: mimic(conceder_dev1,k=4,d=4) (17.7); g00/a5/main1: holdout(20) (25.0); g00/a5/main2: holdout(20) (24.7).

## Diversity and novelty

D_min = 15.43 price points (behavioral distance).
- main entries: mean distance 9.89, between islands 10.42, within I 10.09, II 8.43; clusters at D_min: 1.
- all entries, attackers included: mean distance 10.91, between islands 10.99, within I 11.27, II 10.40; clusters at D_min: 1.
- Exploration entry g00/a1/explore: NOT novel (nearest own g00/a1/main2 at 1.72; S2 - vs floor -).
- Exploration entry g00/a2/explore: NOT novel (nearest own g00/a2/main1 at 11.15; S2 - vs floor -).
- Exploration entry g00/a3/explore: NOT novel (nearest own g00/a3/main2 at 13.04; S2 - vs floor -).
- Exploration entry g00/a4/explore: NOT novel (nearest own g00/a4/main2 at 12.01; S2 - vs floor -).
- Exploration entry g00/a5/explore: NOT novel (nearest own g00/a5/main1 at 7.91; S2 - vs floor -).
- Exploration entry g00/a6/explore: NOT novel (nearest own g00/a6/main1 at 7.78; S2 - vs floor -).

## Not admitted

- g00/a1/explore: novelty rule failed (nearest own g00/a1/main2 at 1.72 < D_min 15.43)
- g00/a2/explore: novelty rule failed (nearest own g00/a2/main1 at 11.15 < D_min 15.43)
- g00/a3/explore: novelty rule failed (nearest own g00/a3/main2 at 13.04 < D_min 15.43)
- g00/a4/explore: novelty rule failed (nearest own g00/a4/main2 at 12.01 < D_min 15.43)
- g00/a5/explore: novelty rule failed (nearest own g00/a5/main1 at 7.91 < D_min 15.43)
- g00/a6/explore: novelty rule failed (nearest own g00/a6/main1 at 7.78 < D_min 15.43)
