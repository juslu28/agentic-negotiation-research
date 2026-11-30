# Arena ai, generation 0

E0, n = 5000 matches per role per ordered pairing, CRN seed 303844940147664586222087007100548926494, 46 F members. Payoffs in price points. S = 0.667 U(L_F) + 0.333 U(H_F) over all of F; A adds the non-kin peer stratum (descriptive). SEs are simulation (match-level) SEs only.

| rank S | name | author | role | new | S | SE | S seller | S buyer | U(L_F) | U(H_F) | U(peers) | A | rank A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | w1:w1_stahl | w1 | active (candidate) | yes | 7.356 | 0.174 | 7.238 | 7.475 | 5.669 | 10.730 | 5.484 | 7.294 | 1 |
| 2 | w2:w2_adaptive_g0 | w2 | active (candidate) | yes | 7.271 | 0.179 | 7.256 | 7.287 | 5.443 | 10.928 | 3.151 | 6.507 | 4 |
| 3 | w3:w3_g0b | w3 | active (candidate) | yes | 7.173 | 0.174 | 7.304 | 7.041 | 5.372 | 10.774 | 4.033 | 6.726 | 2 |
| 4 | w3:w3_g0a | w3 | active (candidate) | yes | 7.094 | 0.174 | 7.202 | 6.987 | 5.251 | 10.780 | 3.363 | 6.465 | 5 |
| 5 | w4:w4_probe_a | w4 | active (candidate) | yes | 7.046 | 0.172 | 7.075 | 7.018 | 5.152 | 10.835 | 3.775 | 6.587 | 3 |

## Leader

Leader (rank 1 on S among candidates): **w1:w1_stahl** (w1), S = 7.356 (SE 0.174).

## Stopping rule

Consecutive unbeaten generations (counted from g = 3): 0. Stop: **no**.

## Leave-one-opponent-out (S)

Removing any single F member leaves the leader unchanged.

## Meta-game on the active set (exploratory)

Replicator end state from the uniform mix: w1:w1_stahl 0.537, w4:w4_probe_a 0.463 (converged: True, Nash: True).
Nash averaging support: w3:w3_g0b (ratings unique: True; margins reward spite, secondary view).

Elapsed 20.9 s with 4 processes.
