# Generation 1: every main entry against a fresh automated attacker (O_dev)

The coordinator ran 3 independent fresh attacker searches against EVERY main entry (the same search
the leaderboard reports for island leaders; the searches vary a lot from seed to seed). `S_adv (fresh)` is
the LOWEST share the entry keeps against any of them. `S2 (robust)` uses the lower of the close's S_adv
and the fresh one. (An island leader has one more search: the close's own.) Final selection re-scores the top entries against a fresh
attacker search per entry, so an S_adv that depends on WHICH visible attacker earns the most will not
survive. All numbers are shares of the pie (%).

| entry | island | U | S_adv (close) | S_adv (fresh) | S2 (close) | S2 (robust) |
|---|---|---|---|---|---|---|
| g01/a1/main1 | I | 57.1 | 48.7 | 45.2 | 52.9 | 51.2 |
| g01/a3/main2 | I | 57.3 | 53.1 | 42.3 | 55.2 | 49.8 |
| g01/a1/main2 | I | 53.9 | 46.9 | 44.7 | 50.4 | 49.3 |
| g01/a4/main1 | II | 54.9 | 51.4 | 43.4 | 53.1 | 49.2 |
| g01/a2/main1 | I | 53.1 | 47.0 | 44.7 | 50.1 | 48.9 |
| g01/a5/main1 | II | 55.8 | 50.1 | 41.0 | 52.9 | 48.4 |
| g01/a5/main2 | II | 56.1 | 50.1 | 40.0 | 53.1 | 48.1 |
| g01/a2/main2 | I | 52.7 | 56.8 | 43.2 | 54.8 | 48.0 |
| g01/a4/main2 | II | 53.6 | 52.0 | 42.0 | 52.8 | 47.8 |
| g01/a6/main2 | II | 54.5 | 51.5 | 40.5 | 53.0 | 47.5 |
| g01/a6/main1 | II | 54.6 | 51.6 | 39.1 | 53.1 | 46.9 |
| g01/a3/main1 | I | 57.0 | 53.6 | 36.5 | 55.3 | 46.8 |
