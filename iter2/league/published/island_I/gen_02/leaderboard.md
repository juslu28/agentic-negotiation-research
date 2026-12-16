# League, generation 2

All numbers are **shares of the pie** (%): 50 means an even split of every deal. Each strategy plays both roles equally.

- **S2** = ½ U + ½ S_adv (the selection score).
- **U**: surplus against the development pool (4 groups weighted equally; n = 5,000 games per role per opponent).
- **S_adv**: what the strategy keeps against the attacker that earns the most for itself against it (c*; every attacker screened at n = 2,000, the top 3 re-scored at n = 10,000). **S_adv fixed** uses the fixed attacker suite only.
- An entry's S_adv never counts attackers written by its own agent. **S_adv (no tie)** drops the 0.5-point tie rule (c* = the attacker with the highest own share).
- Deal rate, efficiency (both sides' surplus / pie) and the mean agreement round (1 to 5).

| rank | entry | island | slot | S2 | U | S_adv | c* | S_adv (no tie) | S_adv fixed | worst group | deal rate | efficiency | mean round |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | g02/a3/main2 | I | main | 52.5 | 56.7 | 48.3 | g01/a5/attack1|g01/a5/attack2 | 48.3 | 39.8 | 48.5 | 0.48 | 0.71 | 4.21 |
| 2 | g02/a1/main1 | I | main | 52.1 | 57.0 | 47.3 | g00/a4/attack1 | 47.3 | 41.5 | 48.0 | 0.50 | 0.73 | 4.01 |
| 3 | g02/a3/main1 | I | main | 51.2 | 56.7 | 45.7 | g00/a4/attack1 | 45.7 | 40.2 | 47.8 | 0.48 | 0.71 | 4.20 |
| 4 | g02/a2/main2 | I | main | 51.0 | 57.2 | 44.9 | g00/a4/attack1 | 44.9 | 39.5 | 47.6 | 0.49 | 0.72 | 3.94 |
| 5 | g02/a5/main2 | II | main | 51.0 | 53.9 | 48.1 | g01/a2/attack2 | 48.1 | 53.3 | 44.8 | 0.44 | 0.66 | 4.53 |
| 6 | g02/a5/main1 | II | main | 50.8 | 53.4 | 48.1 | g01/a1/attack2|g01/a2/attack2 | 48.1 | 53.3 | 43.9 | 0.44 | 0.66 | 4.49 |
| 7 | g02/a4/main2 | II | main | 50.7 | 53.5 | 47.9 | extrapolating_holdout(3) | 47.9 | 47.9 | 43.4 | 0.46 | 0.69 | 3.90 |
| 8 | g02/a6/main1 | II | main | 50.5 | 53.4 | 47.6 | holdout(15)|g01/a5/attack2 | 47.6 | 57.7 | 43.9 | 0.45 | 0.66 | 4.47 |
| 9 | g02/a4/main1 | II | main | 50.5 | 52.5 | 48.5 | extrapolating_holdout(3) | 48.5 | 48.5 | 42.4 | 0.44 | 0.67 | 3.87 |
| 10 | g02/a2/main1 | I | main | 50.2 | 55.9 | 44.5 | g01/a3/attack1|g02/a5/attack1 | 44.5 | 53.2 | 47.4 | 0.49 | 0.71 | 3.94 |
| 11 | g02/a1/main2 | I | main | 49.6 | 54.7 | 44.5 | g01/a2/attack2|g02/a5/attack1 | 44.5 | 53.2 | 46.4 | 0.48 | 0.71 | 3.97 |
| 12 | g02/a6/main2 | II | main | 48.3 | 50.5 | 46.2 | extrapolating_holdout(2)|holdout(8) | 49.3 | 46.2 | 37.7 | 0.45 | 0.68 | 4.21 |

## Island leaders

- Island I: **g02/a3/main2**; against a fresh automated attacker (O_dev) it keeps 46.1%
- Island II: **g02/a5/main2**; against a fresh automated attacker (O_dev) it keeps 42.2%

## Bounties

An attacker's bounty is the share it takes from a top-3 leader minus what the best fixed-suite attacker takes from that leader. Positive means it beats the fixed suite.

| attacker | g02/a3/main2 | g02/a1/main1 | g02/a3/main1 | mean bounty |
|---|---|---|---|---|
| g00/a4/attack1 | 29.9 (+10.4) | 30.5 (+10.7) | 29.9 (+10.2) | +10.4 |
| g01/a5/attack2 | 36.0 (+16.4) | 26.7 (+6.8) | 26.4 (+6.6) | +10.0 |
| g00/a4/attack2 | 28.9 (+9.3) | 30.2 (+10.3) | 29.0 (+9.3) | +9.6 |
| g02/a1/attack1 | 28.8 (+9.2) | 29.5 (+9.6) | 28.8 (+9.1) | +9.3 |
| g02/a1/attack2 | 28.4 (+8.8) | 29.5 (+9.6) | 28.5 (+8.8) | +9.1 |
| g01/a5/attack1 | 33.7 (+14.2) | 26.7 (+6.8) | 25.6 (+5.8) | +9.0 |
| g01/a1/attack2 | 28.3 (+8.8) | 28.5 (+8.7) | 28.2 (+8.5) | +8.6 |
| g01/a1/attack1 | 27.3 (+7.8) | 23.9 (+4.0) | 28.7 (+9.0) | +6.9 |
| g02/a3/attack2 | 28.0 (+8.4) | 21.4 (+1.5) | 30.5 (+10.7) | +6.9 |
| g01/a4/attack1 | 28.3 (+8.7) | 21.7 (+1.9) | 29.6 (+9.8) | +6.8 |
| g02/a4/attack1 | 28.3 (+8.7) | 21.7 (+1.9) | 29.6 (+9.8) | +6.8 |
| g00/a2/attack1 | 25.8 (+6.2) | 27.1 (+7.3) | 25.9 (+6.2) | +6.6 |
| g01/a3/attack2 | 29.4 (+9.9) | 21.4 (+1.5) | 27.2 (+7.4) | +6.3 |
| g01/a2/attack2 | 26.6 (+7.1) | 23.0 (+3.1) | 28.0 (+8.3) | +6.1 |
| g01/a3/attack1 | 29.9 (+10.3) | 21.4 (+1.5) | 26.1 (+6.4) | +6.1 |
| g02/a3/attack1 | 32.0 (+12.5) | 21.4 (+1.5) | 23.1 (+3.4) | +5.8 |
| g00/a5/attack1 | 23.9 (+4.4) | 24.6 (+4.7) | 24.9 (+5.1) | +4.7 |
| g01/a6/attack1 | 32.3 (+12.8) | 17.8 (-2.1) | 23.1 (+3.4) | +4.7 |
| g02/a5/attack1 | 22.9 (+3.4) | 23.3 (+3.4) | 24.5 (+4.8) | +3.9 |
| g00/a2/attack2 | 22.6 (+3.1) | 24.3 (+4.4) | 22.8 (+3.1) | +3.5 |
| g01/a4/attack2 | 22.7 (+3.2) | 17.8 (-2.1) | 28.1 (+8.4) | +3.2 |
| g02/a4/attack2 | 22.7 (+3.2) | 17.8 (-2.1) | 28.1 (+8.4) | +3.2 |
| g01/a2/attack1 | 31.1 (+11.6) | 17.8 (-2.1) | 17.7 (-2.0) | +2.5 |
| g02/a5/attack2 | 19.4 (-0.1) | 19.5 (-0.3) | 21.3 (+1.5) | +0.4 |
| g01/a6/attack2 | 15.1 (-4.4) | 20.2 (+0.3) | 17.6 (-2.1) | -2.1 |
| g00/a6/attack2 | 13.6 (-5.9) | 17.8 (-2.1) | 17.9 (-1.8) | -3.3 |
| g00/a6/attack1 | 8.1 (-11.5) | 17.1 (-2.8) | 10.1 (-9.6) | -8.0 |
| g00/a1/attack1 | 13.2 (-6.4) | 7.9 (-12.0) | 10.0 (-9.8) | -9.4 |
| g00/a1/attack2 | 14.3 (-5.2) | 4.0 (-15.9) | 1.9 (-17.8) | -13.0 |
| g00/a3/attack2 | 4.7 (-14.8) | 7.2 (-12.7) | 6.6 (-13.1) | -13.5 |
| g00/a3/attack1 | 3.8 (-15.7) | 5.5 (-14.3) | 4.7 (-15.0) | -15.0 |
| g00/a5/attack2 | 2.7 (-16.8) | 4.9 (-15.0) | 3.0 (-16.7) | -16.2 |

Best fixed-suite attacker per leader: g02/a3/main2: pp_br(last) (19.5); g02/a1/main1: commit(0.3) (19.9); g02/a3/main1: pp_br(last) (19.7).

## Diversity and novelty

D_min = 15.43 price points (behavioral distance).
- main entries: mean distance 7.80, between islands 9.09, within I 4.28, II 8.23; clusters at D_min: 1.
- all entries, attackers included: mean distance 7.23, between islands 7.28, within I 6.26, II 8.12; clusters at D_min: 1.
- Exploration entry g02/a1/explore: NOT novel (nearest own g01/a1/explore at 6.47; S2 - vs floor -).
- Exploration entry g02/a3/explore: NOT novel (nearest own g01/a3/explore at 4.14; S2 - vs floor -).
- Exploration entry g02/a6/explore: NOT novel (nearest own g02/a6/main2 at 2.95; S2 - vs floor -).

## Hall of fame (new leaders against past leaders)

| new leader | past leader (gen, island) | new share | past share |
|---|---|---|---|
| g02/a3/main2 | g00/a3/main1 (0, I) | 22.5 | 19.4 |
| g02/a3/main2 | g00/a4/main2 (0, II) | 12.2 | 13.9 |
| g02/a3/main2 | g01/a3/main1 (1, I) | 21.9 | 21.3 |
| g02/a3/main2 | g01/a4/main1 (1, II) | 12.2 | 14.3 |
| g02/a5/main2 | g00/a3/main1 (0, I) | 20.8 | 17.3 |
| g02/a5/main2 | g00/a4/main2 (0, II) | 10.6 | 11.7 |
| g02/a5/main2 | g01/a3/main1 (1, I) | 20.2 | 19.1 |
| g02/a5/main2 | g01/a4/main1 (1, II) | 10.7 | 12.0 |

## Not admitted

- g02/a1/explore: novelty rule failed (nearest own g01/a1/explore at 6.47 < D_min 15.43)
- g02/a3/explore: novelty rule failed (nearest own g01/a3/explore at 4.14 < D_min 15.43)
- g02/a6/explore: novelty rule failed (nearest own g02/a6/main2 at 2.95 < D_min 15.43)
