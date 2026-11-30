# Arena ai, generation 1

E0, n = 5000 matches per role per ordered pairing, CRN seed 327337701312008993961224520865981329194, 46 F members. Payoffs in price points. S = 0.667 U(L_F) + 0.333 U(H_F) over all of F; A adds the non-kin peer stratum (descriptive). SEs are simulation (match-level) SEs only.

| rank S | name | author | role | new | S | SE | S seller | S buyer | U(L_F) | U(H_F) | U(peers) | A | rank A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | w2:w2_adaptive_g1 | w2 | active (candidate) | yes | 7.519 | 0.187 | 7.435 | 7.604 | 5.796 | 10.965 | 3.330 | 6.697 | 6 |
| 2 | w1:w1_stahl_g1 | w1 | active (candidate) | yes | 7.470 | 0.184 | 7.440 | 7.500 | 5.808 | 10.795 | 4.040 | 6.881 | 3 |
| 3 | w4:w4_probe_b | w4 | active (candidate) | yes | 7.412 | 0.185 | 7.525 | 7.300 | 5.696 | 10.845 | 3.963 | 6.835 | 4 |
| 4 | w3:w3_g1a | w3 | active (candidate) | yes | 7.354 | 0.179 | 7.455 | 7.254 | 5.619 | 10.826 | 4.536 | 6.994 | 2 |
| 5 | w3:w3_g0b | w3 | active (candidate) |  | 7.227 | 0.178 | 7.407 | 7.047 | 5.440 | 10.801 | 3.860 | 6.700 | 5 |
| 6 | odev_g00 | odev_g00 | challenger | yes | 5.671 | 0.130 | 5.418 | 5.923 | 3.884 | 9.243 | 9.189 | 7.439 | 1 |

## Leader

Leader (rank 1 on S among candidates): **w2:w2_adaptive_g1** (w2), S = 7.519 (SE 0.187).

Previous leader w1:w1_stahl (w1; retired by its author, re-evaluated as the reference): S on the fresh re-scoring 7.223. Only new candidate submissions can beat it. Beaten: **yes**.

| new candidate | diff vs previous leader | SE | delta_beat | beats |
|---|---|---|---|---|
| w1:w1_stahl_g1 | 0.059 | 0.007 | 0.100 |  |
| w2:w2_adaptive_g1 | 0.102 | 0.011 | 0.100 | yes |
| w3:w3_g1a | -0.059 | 0.009 | 0.100 |  |
| w4:w4_probe_b | -0.015 | 0.013 | 0.100 |  |

Challengers (never beat the leader; reported separately):

| challenger | diff vs previous leader | SE | delta_beat | exceeds |
|---|---|---|---|---|
| odev_g00 | -1.681 | 0.029 | 0.100 |  |

## Stopping rule

Consecutive unbeaten generations (counted from g = 3): 0. Stop: **no**.

## Leave-one-opponent-out (S)

Removing one of these F members changes the leader: lit_optimal_stopping -> w1:w1_stahl_g1.

## Meta-game on the active set (exploratory)

Replicator end state from the uniform mix: odev_g00 1.000 (converged: True, Nash: True).
Nash averaging support: odev_g00 (ratings unique: True; margins reward spite, secondary view).

Elapsed 304.4 s with 4 processes.
