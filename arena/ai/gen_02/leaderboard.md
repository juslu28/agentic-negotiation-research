# Arena ai, generation 2

E0, n = 5000 matches per role per ordered pairing, CRN seed 198928170279941855531272293017483994006, 46 F members. Payoffs in price points. S = 0.667 U(L_F) + 0.333 U(H_F) over all of F; A adds the non-kin peer stratum (descriptive). SEs are simulation (match-level) SEs only.

| rank S | name | author | role | new | S | SE | S seller | S buyer | U(L_F) | U(H_F) | U(peers) | A | rank A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | w4:w4_probe_c | w4 | active (candidate) | yes | 7.608 | 0.180 | 7.701 | 7.515 | 5.815 | 11.194 | 3.759 | 6.923 | 5 |
| 2 | w3:w3_g2a | w3 | active (candidate) | yes | 7.598 | 0.180 | 7.649 | 7.548 | 5.836 | 11.124 | 4.614 | 7.191 | 1 |
| 3 | w2:w2_adaptive_g2 | w2 | active (candidate) | yes | 7.578 | 0.183 | 7.468 | 7.688 | 5.835 | 11.065 | 3.312 | 6.738 | 6 |
| 4 | w1:w1_stahl_g2 | w1 | active (candidate) | yes | 7.574 | 0.181 | 7.428 | 7.721 | 5.908 | 10.907 | 4.287 | 7.034 | 4 |
| 5 | w3:w3_g1a | w3 | active (candidate) |  | 7.423 | 0.175 | 7.476 | 7.369 | 5.657 | 10.955 | 4.876 | 7.163 | 2 |
| 6 | odev_g01 | odev_g01 | challenger | yes | 5.680 | 0.141 | 5.391 | 5.969 | 4.004 | 9.032 | 8.114 | 7.050 | 3 |

## Leader

Leader (rank 1 on S among candidates): **w4:w4_probe_c** (w4), S = 7.608 (SE 0.180).

Previous leader w2:w2_adaptive_g1 (w2; retired by its author, re-evaluated as the reference): S on the fresh re-scoring 7.508. Only new candidate submissions can beat it. Beaten: **no**.

| new candidate | diff vs previous leader | SE | delta_beat | beats |
|---|---|---|---|---|
| w1:w1_stahl_g2 | 0.027 | 0.008 | 0.100 |  |
| w2:w2_adaptive_g2 | 0.017 | 0.001 | 0.100 |  |
| w3:w3_g2a | 0.002 | 0.009 | 0.100 |  |
| w4:w4_probe_c | 0.030 | 0.008 | 0.100 |  |

Challengers (never beat the leader; reported separately):

| challenger | diff vs previous leader | SE | delta_beat | exceeds |
|---|---|---|---|---|
| odev_g01 | -1.934 | 0.027 | 0.100 |  |

## Stopping rule

Consecutive unbeaten generations (counted from g = 3): 0. Stop: **no**.

## Leave-one-opponent-out (S)

Removing one of these F members changes the leader: linear -> w3:w3_g2a, conceder -> w2:w2_adaptive_g2, naive_acceptor -> w3:w3_g2a, lit_optimal_stopping -> w1:w1_stahl_g2, lit_aspiration_adaptation -> w3:w3_g2a.

## Meta-game on the active set (exploratory)

Replicator end state from the uniform mix: odev_g01 0.901, w1:w1_stahl_g2 0.099 (converged: True, Nash: True).
Nash averaging support: odev_g01 (ratings unique: True; margins reward spite, secondary view).

Elapsed 102.4 s with 4 processes.
