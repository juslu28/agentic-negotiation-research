# Arena ai, generation 3

E0, n = 5000 matches per role per ordered pairing, CRN seed 327608216372293101504663687100099643824, 46 F members. Payoffs in price points. S = 0.667 U(L_F) + 0.333 U(H_F) over all of F; A adds the non-kin peer stratum (descriptive). SEs are simulation (match-level) SEs only.

| rank S | name | author | role | new | S | SE | S seller | S buyer | U(L_F) | U(H_F) | U(peers) | A | rank A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ai_c00:c00_hydra | ai_c00 | challenger | yes | 7.276 | 0.176 | 7.232 | 7.321 | 5.817 | 10.195 | 3.627 | 6.546 | 4 |
| 2 | w4:w4_probe_d | w4 | active (candidate) | yes | 7.160 | 0.176 | 7.213 | 7.107 | 5.475 | 10.529 | 3.588 | 6.531 | 5 |
| 3 | w1:w1_stahl_g3 | w1 | active (candidate) | yes | 7.126 | 0.174 | 7.036 | 7.216 | 5.456 | 10.466 | 3.207 | 6.377 | 6 |
| 4 | w3:w3_g3a | w3 | active (candidate) | yes | 7.110 | 0.175 | 7.186 | 7.034 | 5.459 | 10.412 | 3.957 | 6.609 | 2 |
| 5 | w2:w2_adaptive_g3 | w2 | active (candidate) | yes | 7.095 | 0.176 | 7.011 | 7.179 | 5.374 | 10.536 | 3.041 | 6.317 | 7 |
| 6 | w3:w3_g2a | w3 | active (candidate) |  | 7.026 | 0.173 | 7.072 | 6.981 | 5.317 | 10.445 | 3.908 | 6.556 | 3 |
| 7 | odev_g02 | odev_g02 | challenger | yes | 5.359 | 0.133 | 5.082 | 5.635 | 3.665 | 8.746 | 7.741 | 6.717 | 1 |
| 8 | ai_c00:c00_breaker | ai_c00 | challenger | yes | 1.787 | 0.062 | 2.517 | 1.057 | 2.190 | 0.981 | 1.845 | 1.672 | 8 |

## Leader

Leader (rank 1 on S among candidates): **w4:w4_probe_d** (w4), S = 7.160 (SE 0.176).

Previous leader w4:w4_probe_c (w4; retired by its author, re-evaluated as the reference): S on the fresh re-scoring 7.337. Only new candidate submissions can beat it. Beaten: **yes**.

| new candidate | diff vs previous leader | SE | delta_beat | beats |
|---|---|---|---|---|
| w1:w1_stahl_g3 | 0.065 | 0.008 | 0.100 |  |
| w2:w2_adaptive_g3 | 0.018 | 0.007 | 0.100 |  |
| w3:w3_g3a | 0.051 | 0.008 | 0.100 |  |
| w4:w4_probe_d | 0.121 | 0.002 | 0.100 | yes |

Challengers (never beat the leader; reported separately):

| challenger | diff vs previous leader | SE | delta_beat | exceeds |
|---|---|---|---|---|
| ai_c00:c00_breaker | -5.417 | 0.063 | 0.126 |  |
| ai_c00:c00_hydra | 0.235 | 0.009 | 0.100 | yes |
| odev_g02 | -1.814 | 0.029 | 0.100 |  |

## Stopping rule

Consecutive unbeaten generations (counted from g = 3): 0. Stop: **no**.

## Leave-one-opponent-out (S)

Removing any single F member leaves the leader unchanged.

## Meta-game on the active set (exploratory)

Replicator end state from the uniform mix: odev_g02 0.812, w2:w2_adaptive_g3 0.188 (converged: True, Nash: True).
Nash averaging support: odev_g02 (ratings unique: True; margins reward spite, secondary view).

Elapsed 315.6 s with 4 processes.
