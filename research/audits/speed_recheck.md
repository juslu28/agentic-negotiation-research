# Speed recheck at the freeze (protocol 8)

Run 2026-12-01T05:03:09Z: one member at a time, process time, E0, n = 10,000 matches per pairing, the median of 3 runs per role, against the default speed opponent. Limit 0.625 s (0.5 s + 25%). 1-minute load average 3.55 at the start and 2.98 at the end.

| Member | Result | Details |
|---|---|---|
| w4:w4_probe_e | pass | 0.231 s process time per pairing (median of 3 runs; seller 0.163 s, buyer 0.231 s; n=10000, E0 vs boulware); limit 0.625 s |
| w1:w1_stahl_g4 | pass | 0.317 s process time per pairing (median of 3 runs; seller 0.317 s, buyer 0.256 s; n=10000, E0 vs boulware); limit 0.625 s |
| w2:w2_adaptive_g3 | pass | 0.118 s process time per pairing (median of 3 runs; seller 0.112 s, buyer 0.118 s; n=10000, E0 vs boulware); limit 0.625 s |
| w3:w3_g4a | pass | 0.384 s process time per pairing (median of 3 runs; seller 0.264 s, buyer 0.384 s; n=10000, E0 vs boulware); limit 0.625 s |
| c1_s2_g04_5 | pass | 0.041 s process time per pairing (median of 3 runs; seller 0.041 s, buyer 0.040 s; n=10000, E0 vs boulware); limit 0.625 s |
| c2_s2_g04_1 | pass | 0.045 s process time per pairing (median of 3 runs; seller 0.044 s, buyer 0.045 s; n=10000, E0 vs boulware); limit 0.625 s |
| c3_s1_g04_3 | pass | 0.045 s process time per pairing (median of 3 runs; seller 0.044 s, buyer 0.045 s; n=10000, E0 vs boulware); limit 0.625 s |
| c4_s2_g04_3 | pass | 0.047 s process time per pairing (median of 3 runs; seller 0.042 s, buyer 0.047 s; n=10000, E0 vs boulware); limit 0.625 s |
| c5_s3_g04_6 | pass | 0.045 s process time per pairing (median of 3 runs; seller 0.045 s, buyer 0.045 s; n=10000, E0 vs boulware); limit 0.625 s |
| tuned_static | pass | 0.029 s process time per pairing (median of 3 runs; seller 0.029 s, buyer 0.029 s; n=10000, E0 vs boulware); limit 0.625 s |
| tuned_adaptive | pass | 0.034 s process time per pairing (median of 3 runs; seller 0.034 s, buyer 0.033 s; n=10000, E0 vs boulware); limit 0.625 s |
| theory_D | pass | 0.029 s process time per pairing (median of 3 runs; seller 0.029 s, buyer 0.029 s; n=10000, E0 vs boulware); limit 0.625 s |
| theory_PP | pass | 0.030 s process time per pairing (median of 3 runs; seller 0.030 s, buyer 0.029 s; n=10000, E0 vs boulware); limit 0.625 s |
| theory_CSB | pass | 0.031 s process time per pairing (median of 3 runs; seller 0.031 s, buyer 0.030 s; n=10000, E0 vs boulware); limit 0.625 s |
| theory_AGD | pass | 0.033 s process time per pairing (median of 3 runs; seller 0.033 s, buyer 0.032 s; n=10000, E0 vs boulware); limit 0.625 s |
| hardliner | pass | 0.029 s process time per pairing (median of 3 runs; seller 0.029 s, buyer 0.029 s; n=10000, E0 vs boulware); limit 0.625 s |
| split_difference | pass | 0.030 s process time per pairing (median of 3 runs; seller 0.030 s, buyer 0.029 s; n=10000, E0 vs boulware); limit 0.625 s |
| truthful_boulware | pass | 0.030 s process time per pairing (median of 3 runs; seller 0.030 s, buyer 0.030 s; n=10000, E0 vs boulware); limit 0.625 s |
| truthful_linear_tactic | pass | 0.030 s process time per pairing (median of 3 runs; seller 0.030 s, buyer 0.029 s; n=10000, E0 vs boulware); limit 0.625 s |
| truthful_conceder | pass | 0.029 s process time per pairing (median of 3 runs; seller 0.029 s, buyer 0.029 s; n=10000, E0 vs boulware); limit 0.625 s |
| never_trade | pass | 0.004 s process time per pairing (median of 3 runs; seller 0.003 s, buyer 0.004 s; n=10000, E0 vs boulware); limit 0.625 s |
| naive_acceptor | pass | 0.028 s process time per pairing (median of 3 runs; seller 0.028 s, buyer 0.028 s; n=10000, E0 vs boulware); limit 0.625 s |
| human-pooled-A | pass | 0.045 s process time per pairing (median of 3 runs; seller 0.042 s, buyer 0.045 s; n=10000, E0 vs boulware); limit 0.625 s |
| lit_optimal_stopping | pass | 0.231 s process time per pairing (median of 3 runs; seller 0.227 s, buyer 0.231 s; n=10000, E0 vs boulware); limit 0.625 s |
| w4:w4_probe_e_H1 | pass | 0.216 s process time per pairing (median of 3 runs; seller 0.145 s, buyer 0.216 s; n=10000, E0 vs boulware); limit 0.625 s |
| w4:w4_probe_e_H2 | pass | 0.216 s process time per pairing (median of 3 runs; seller 0.153 s, buyer 0.216 s; n=10000, E0 vs boulware); limit 0.625 s |
| w4:w4_probe_e_H3 | pass | 0.046 s process time per pairing (median of 3 runs; seller 0.030 s, buyer 0.046 s; n=10000, E0 vs boulware); limit 0.625 s |

All passed: **True**.
