# Selection (protocol 7)

S at n = 20000 per role per opponent, CRN seed 8442198995942028637014908766937819760, weights {'L_F': 0.6666666666666666, 'H_F': 0.3333333333333333}. Simulation SEs only.

## AI winner A*

Winner **w4:w4_probe_e** (top S 7.749; tied within 2.0 SE: w4:w4_probe_e; tie-break: none needed).
LOO leader changes: none.

## Strongest non-AI comparator C*

Winner **c1_s2_g04_5** (top S 6.643; tied within 2.0 SE: c1_s2_g04_5; tie-break: none needed).
LOO leader changes: none.

- control seed 1: c1_s2_g04_5 (S 6.643, tie-break: none needed)
- control seed 2: c2_s2_g04_1 (S 6.621, tie-break: none needed)
- control seed 3: c3_s1_g04_3 (S 6.623, tie-break: none needed)
- control seed 4: c4_s2_g04_3 (S 6.633, tie-break: lowest X_dev among tied)
- control seed 5: c5_s3_g04_6 (S 6.646, tie-break: lowest X_dev among tied)

## Ranking set

- w4:w4_probe_e: A*
- w1:w1_stahl_g4: best of w1
- w2:w2_adaptive_g3: best of w2
- w3:w3_g4a: best of w3
- c1_s2_g04_5: control winner seed 1
- c2_s2_g04_1: control winner seed 2
- c3_s1_g04_3: control winner seed 3
- c4_s2_g04_3: control winner seed 4
- c5_s3_g04_6: control winner seed 5
- tuned_static: comparator class (b)
- tuned_adaptive: comparator class (c)
- theory_D: comparator class (d)
- theory_PP: comparator class (d)
- theory_CSB: comparator class (d)
- theory_AGD: comparator class (d)
- hardliner: trivial baseline
- split_difference: trivial baseline
- truthful_boulware: trivial baseline
- truthful_linear_tactic: trivial baseline
- truthful_conceder: trivial baseline
- never_trade: trivial baseline
- naive_acceptor: trivial baseline
- human-pooled-A: human-like policy (pooled DEV model, variant A; synthetic)
