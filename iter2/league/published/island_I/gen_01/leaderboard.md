# League, generation 1

All numbers are **shares of the pie** (%): 50 means an even split of every deal. Each strategy plays both roles equally.

- **S2** = ½ U + ½ S_adv (the selection score).
- **U**: surplus against the development pool (4 groups weighted equally; n = 5,000 games per role per opponent).
- **S_adv**: what the strategy keeps against the attacker that earns the most for itself against it (c*; every attacker screened at n = 2,000, the top 3 re-scored at n = 10,000). **S_adv fixed** uses the fixed attacker suite only.
- An entry's S_adv never counts attackers written by its own agent. **S_adv (no tie)** drops the 0.5-point tie rule (c* = the attacker with the highest own share).
- Deal rate, efficiency (both sides' surplus / pie) and the mean agreement round (1 to 5).

| rank | entry | island | slot | S2 | U | S_adv | c* | S_adv (no tie) | S_adv fixed | worst group | deal rate | efficiency | mean round |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | g01/a3/main1 | I | main | 55.3 | 57.0 | 53.6 | g01/a1/attack1|g00/a6/attack2 | 53.6 | 52.3 | 48.3 | 0.52 | 0.73 | 4.10 |
| 2 | g01/a3/main2 | I | main | 55.2 | 57.3 | 53.1 | g01/a1/attack1|g00/a6/attack2 | 53.1 | 52.6 | 48.8 | 0.54 | 0.75 | 3.95 |
| 3 | g01/a2/main2 | I | main | 54.8 | 52.7 | 56.8 | holdout(20) | 56.8 | 56.8 | 41.6 | 0.43 | 0.66 | 3.95 |
| 4 | g01/a4/main1 | II | main | 53.1 | 54.9 | 51.4 | g01/a6/attack2|g01/a5/attack2 | 51.4 | 63.2 | 44.8 | 0.47 | 0.70 | 3.91 |
| 5 | g01/a5/main2 | II | main | 53.1 | 56.1 | 50.1 | g01/a2/attack2 | 50.1 | 58.8 | 47.5 | 0.47 | 0.69 | 4.55 |
| 6 | g01/a6/main1 | II | main | 53.1 | 54.6 | 51.6 | g01/a2/attack2|g01/a5/attack2 | 51.6 | 62.7 | 45.7 | 0.47 | 0.69 | 4.29 |
| 7 | g01/a6/main2 | II | main | 53.0 | 54.5 | 51.5 | anchor_ultimatum(0.15,hold,10)|g01/a5/attack2 | 51.5 | 60.6 | 44.8 | 0.48 | 0.70 | 4.25 |
| 8 | g01/a1/main1 | I | main | 52.9 | 57.1 | 48.7 | g00/a4/attack1 | 48.7 | 42.6 | 48.5 | 0.51 | 0.73 | 4.01 |
| 9 | g01/a5/main1 | II | main | 52.9 | 55.8 | 50.1 | g01/a2/attack2 | 50.1 | 58.8 | 46.8 | 0.47 | 0.68 | 4.52 |
| 10 | g01/a4/main2 | II | main | 52.8 | 53.6 | 52.0 | g01/a6/attack2|g01/a5/attack1 | 52.0 | 61.4 | 43.4 | 0.45 | 0.67 | 3.93 |
| 11 | g01/a1/main2 | I | main | 50.4 | 53.9 | 46.9 | g01/a3/attack1 | 46.9 | 46.9 | 46.7 | 0.48 | 0.70 | 3.98 |
| 12 | g01/a2/main1 | I | main | 50.1 | 53.1 | 47.0 | g01/a1/attack1 | 47.0 | 58.2 | 42.1 | 0.43 | 0.66 | 3.96 |
| 13 | g01/a5/explore | II | explore | 45.2 | 40.0 | 50.4 | extrapolating_holdout(0.25) | 50.4 | 50.4 | 33.3 | 0.41 | 0.62 | 3.37 |

## Island leaders

- Island I: **g01/a3/main1**; against a fresh automated attacker (O_dev) it keeps 36.5%
- Island II: **g01/a4/main1**; against a fresh automated attacker (O_dev) it keeps 47.9%

## Bounties

An attacker's bounty is the share it takes from a top-3 leader minus what the best fixed-suite attacker takes from that leader. Positive means it beats the fixed suite.

| attacker | g01/a3/main1 | g01/a3/main2 | g01/a2/main2 | mean bounty |
|---|---|---|---|---|
| g01/a2/attack2 | 32.3 (+7.9) | 34.0 (+8.8) | 28.3 (+2.7) | +6.5 |
| g00/a6/attack2 | 34.5 (+10.2) | 35.8 (+10.6) | 22.0 (-3.6) | +5.7 |
| g01/a3/attack2 | 31.4 (+7.0) | 32.2 (+7.0) | 19.2 (-6.4) | +2.5 |
| g01/a3/attack1 | 31.4 (+7.0) | 32.2 (+7.0) | 17.5 (-8.0) | +2.0 |
| g00/a5/attack1 | 28.3 (+3.9) | 29.9 (+4.7) | 21.2 (-4.3) | +1.4 |
| g00/a2/attack1 | 28.9 (+4.5) | 30.4 (+5.2) | 19.4 (-6.2) | +1.2 |
| g01/a1/attack2 | 28.9 (+4.5) | 29.4 (+4.3) | 19.9 (-5.7) | +1.0 |
| g01/a5/attack2 | 29.7 (+5.3) | 25.3 (+0.1) | 20.7 (-4.8) | +0.2 |
| g01/a5/attack1 | 28.7 (+4.3) | 25.8 (+0.6) | 20.3 (-5.3) | -0.1 |
| g01/a1/attack1 | 30.2 (+5.8) | 31.6 (+6.4) | 9.7 (-15.8) | -1.2 |
| g01/a6/attack1 | 27.1 (+2.7) | 29.3 (+4.2) | 14.7 (-10.8) | -1.3 |
| g00/a4/attack1 | 25.3 (+1.0) | 26.0 (+0.8) | 19.7 (-5.8) | -1.3 |
| g00/a2/attack2 | 27.2 (+2.9) | 29.4 (+4.3) | 14.2 (-11.3) | -1.4 |
| g00/a4/attack2 | 25.3 (+0.9) | 26.3 (+1.1) | 18.9 (-6.6) | -1.5 |
| g01/a4/attack1 | 25.4 (+1.0) | 26.1 (+0.9) | 12.2 (-13.4) | -3.8 |
| g01/a6/attack2 | 24.5 (+0.1) | 26.2 (+1.0) | 10.7 (-14.8) | -4.6 |
| g00/a3/attack2 | 18.2 (-6.2) | 19.1 (-6.0) | 18.7 (-6.9) | -6.4 |
| g00/a6/attack1 | 19.0 (-5.3) | 19.4 (-5.7) | 13.7 (-11.9) | -7.6 |
| g01/a4/attack2 | 17.0 (-7.4) | 17.0 (-8.1) | 11.0 (-14.6) | -10.0 |
| g01/a2/attack1 | 17.0 (-7.4) | 17.0 (-8.2) | 10.4 (-15.1) | -10.2 |
| g00/a3/attack1 | 9.5 (-14.9) | 9.9 (-15.2) | 10.2 (-15.4) | -15.1 |
| g00/a5/attack2 | 8.5 (-15.9) | 12.1 (-13.1) | 6.4 (-19.2) | -16.1 |
| g00/a1/attack1 | 5.6 (-18.7) | 5.6 (-19.5) | 9.6 (-15.9) | -18.1 |
| g00/a1/attack2 | 2.7 (-21.7) | 2.7 (-22.5) | 5.3 (-20.3) | -21.5 |

Best fixed-suite attacker per leader: g01/a3/main1: holdout(20) (24.4); g01/a3/main2: holdout(20) (25.2); g01/a2/main2: holdout(20) (25.6).

## Diversity and novelty

D_min = 15.43 price points (behavioral distance).
- main entries: mean distance 8.44, between islands 8.97, within I 7.59, II 8.03; clusters at D_min: 1.
- all entries, attackers included: mean distance 10.00, between islands 9.99, within I 9.01, II 10.91; clusters at D_min: 2.
- Exploration entry g01/a1/explore: NOT novel (nearest leader g00/a3/main1 at 15.33; S2 - vs floor -).
- Exploration entry g01/a2/explore: NOT novel (nearest leader g00/a3/main1 at 20.57; S2 42.6 vs floor 42.9).
- Exploration entry g01/a3/explore: NOT novel (nearest leader g00/a4/main2 at 7.17; S2 - vs floor -).
- Exploration entry g01/a4/explore: NOT novel (nearest own g00/a4/explore at 13.20; S2 - vs floor -).
- Exploration entry g01/a5/explore: novel (nearest leader g00/a3/main1 at 15.58; S2 45.2 vs floor 43.0).
- Exploration entry g01/a6/explore: NOT novel (nearest leader g00/a3/main1 at 13.54; S2 - vs floor -).

## Hall of fame (new leaders against past leaders)

| new leader | past leader (gen, island) | new share | past share |
|---|---|---|---|
| g01/a3/main1 | g00/a3/main1 (0, I) | 25.1 | 23.0 |
| g01/a3/main1 | g00/a4/main2 (0, II) | 15.0 | 17.9 |
| g01/a4/main1 | g00/a3/main1 (0, I) | 21.6 | 18.0 |
| g01/a4/main1 | g00/a4/main2 (0, II) | 7.8 | 8.0 |

## Not admitted

- g01/a1/explore: novelty rule failed (nearest leader g00/a3/main1 at 15.33 < D_min 15.43)
- g01/a3/explore: novelty rule failed (nearest leader g00/a4/main2 at 7.17 < D_min 15.43)
- g01/a4/explore: novelty rule failed (nearest own g00/a4/explore at 13.20 < D_min 15.43)
- g01/a6/explore: novelty rule failed (nearest leader g00/a3/main1 at 13.54 < D_min 15.43)
- g01/a2/explore: novelty rule failed (S2 42.6 < island median - 10 = 42.9)
