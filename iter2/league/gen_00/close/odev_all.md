# Generation 0: every main entry against a fresh automated attacker (O_dev)

The coordinator ran 3 independent fresh attacker searches against EVERY main entry (the same search
the leaderboard reports for island leaders; the searches vary a lot from seed to seed). `S_adv (fresh)` is
the LOWEST share the entry keeps against any of them. `S2 (robust)` uses the lower of the close's S_adv
and the fresh one. (An island leader has one more search: the close's own.) Final selection re-scores the top entries against a fresh
attacker search per entry, so an S_adv that depends on WHICH visible attacker earns the most will not
survive. All numbers are shares of the pie (%).

| entry | island | U | S_adv (close) | S_adv (fresh) | S2 (close) | S2 (robust) |
|---|---|---|---|---|---|---|
| g00/a5/main1 | II | 55.5 | 53.4 | 45.2 | 54.5 | 50.4 |
| g00/a4/main2 | II | 53.3 | 57.1 | 46.5 | 55.2 | 49.9 |
| g00/a4/main1 | II | 54.6 | 48.8 | 44.9 | 51.7 | 49.7 |
| g00/a3/main1 | I | 51.8 | 49.4 | 46.2 | 50.6 | 49.0 |
| g00/a2/main2 | I | 53.7 | 47.4 | 44.1 | 50.5 | 48.9 |
| g00/a2/main1 | I | 54.1 | 46.8 | 43.4 | 50.4 | 48.7 |
| g00/a6/main2 | II | 54.7 | 46.3 | 42.5 | 50.5 | 48.6 |
| g00/a1/main2 | I | 53.8 | 44.3 | 42.9 | 49.0 | 48.4 |
| g00/a3/main2 | I | 47.8 | 47.9 | 48.0 | 47.9 | 47.9 |
| g00/a6/main1 | II | 56.0 | 39.8 | 42.2 | 47.9 | 47.9 |
| g00/a5/main2 | II | 54.3 | 51.2 | 41.3 | 52.8 | 47.8 |
| g00/a1/main1 | I | 55.4 | 36.8 | 37.2 | 46.1 | 46.1 |
