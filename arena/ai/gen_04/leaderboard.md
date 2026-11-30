# Arena ai, generation 4

E0, n = 5000 matches per role per ordered pairing, CRN seed 211268658188770521309046803957196103694, 46 F members. Payoffs in price points. S = 0.667 U(L_F) + 0.333 U(H_F) over all of F; A adds the non-kin peer stratum (descriptive). SEs are simulation (match-level) SEs only.

| rank S | name | author | role | new | S | SE | S seller | S buyer | U(L_F) | U(H_F) | U(peers) | A | rank A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | w4:w4_probe_e | w4 | active (candidate) | yes | 7.348 | 0.179 | 7.276 | 7.420 | 5.755 | 10.534 | 3.543 | 6.611 | 5 |
| 2 | w1:w1_stahl_g4 | w1 | active (candidate) | yes | 7.205 | 0.174 | 7.113 | 7.296 | 5.552 | 10.510 | 4.304 | 6.788 | 2 |
| 3 | w3:w3_g4a | w3 | active (candidate) | yes | 7.193 | 0.176 | 7.218 | 7.169 | 5.564 | 10.452 | 4.488 | 6.835 | 1 |
| 4 | w3:w3_g3a | w3 | active (candidate) |  | 7.177 | 0.176 | 7.186 | 7.169 | 5.561 | 10.410 | 4.393 | 6.788 | 3 |
| 5 | w2:w2_adaptive_g3 | w2 | active (candidate) |  | 7.135 | 0.176 | 6.996 | 7.273 | 5.482 | 10.441 | 3.304 | 6.409 | 6 |
| 6 | odev_g03 | odev_g03 | challenger | yes | 5.370 | 0.128 | 5.109 | 5.632 | 3.666 | 8.780 | 7.839 | 6.762 | 4 |

## Leader

Leader (rank 1 on S among candidates): **w4:w4_probe_e** (w4), S = 7.348 (SE 0.179).

Previous leader w4:w4_probe_d (w4; retired by its author, re-evaluated as the reference): S on the fresh re-scoring 7.607. Only new candidate submissions can beat it. Beaten: **no**.

| new candidate | diff vs previous leader | SE | delta_beat | beats |
|---|---|---|---|---|
| w1:w1_stahl_g4 | -0.038 | 0.009 | 0.100 |  |
| w3:w3_g4a | -0.041 | 0.008 | 0.100 |  |
| w4:w4_probe_e | 0.095 | 0.001 | 0.100 |  |

Challengers (never beat the leader; reported separately):

| challenger | diff vs previous leader | SE | delta_beat | exceeds |
|---|---|---|---|---|
| odev_g03 | -1.951 | 0.032 | 0.100 |  |

## Stopping rule

Consecutive unbeaten generations (counted from g = 3): 1. Stop: **no**.

## Leave-one-opponent-out (S)

Removing any single F member leaves the leader unchanged.

## Meta-game on the active set (exploratory)

Replicator end state from the uniform mix: odev_g03 0.929, w1:w1_stahl_g4 0.071 (converged: True, Nash: True).
Nash averaging support: odev_g03 (ratings unique: True; margins reward spite, secondary view).

Elapsed 234.4 s with 4 processes.
