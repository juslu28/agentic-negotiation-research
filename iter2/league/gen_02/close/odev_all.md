# Generation 2: every main entry against a fresh automated attacker (O_dev)

The coordinator ran 3 independent fresh attacker searches against EVERY main entry (the same search
the leaderboard reports for island leaders; the searches vary a lot from seed to seed). `S_adv (fresh)` is
the LOWEST share the entry keeps against any of them. `S2 (robust)` uses the lower of the close's S_adv
and the fresh one. (An island leader has one more search: the close's own.) Final selection re-scores the top entries against a fresh
attacker search per entry, so an S_adv that depends on WHICH visible attacker earns the most will not
survive. All numbers are shares of the pie (%).

| entry | island | U | S_adv (close) | S_adv (fresh) | S2 (close) | S2 (robust) |
|---|---|---|---|---|---|---|
| g02/a2/main2 | I | 57.2 | 44.9 | 44.8 | 51.0 | 51.0 |
| g02/a3/main2 | I | 56.7 | 48.3 | 45.0 | 52.5 | 50.8 |
| g02/a1/main1 | I | 57.0 | 47.3 | 43.9 | 52.1 | 50.5 |
| g02/a4/main1 | II | 52.5 | 48.5 | 47.9 | 50.5 | 50.2 |
| g02/a2/main1 | I | 55.9 | 44.5 | 43.4 | 50.2 | 49.6 |
| g02/a3/main1 | I | 56.7 | 45.7 | 41.6 | 51.2 | 49.1 |
| g02/a4/main2 | II | 53.5 | 47.9 | 44.6 | 50.7 | 49.1 |
| g02/a1/main2 | I | 54.7 | 44.5 | 42.5 | 49.6 | 48.6 |
| g02/a5/main1 | II | 53.4 | 48.1 | 43.3 | 50.8 | 48.4 |
| g02/a6/main2 | II | 50.5 | 46.2 | 45.7 | 48.3 | 48.1 |
| g02/a5/main2 | II | 53.9 | 48.1 | 42.2 | 51.0 | 48.0 |
| g02/a6/main1 | II | 53.4 | 47.6 | 35.3 | 50.5 | 44.4 |
