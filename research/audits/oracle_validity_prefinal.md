# Oracle validity checks re-run before the final evaluation (protocol 9.5)

Pre-discovery: `research/audits/oracle_validity_prediscovery`. Re-run: `.coordinator/oracle_validity_prefinal` (oracle after Deviation 5; same script and seeds).

| Criterion | Pre-discovery | Re-run | Re-run detail |
|---|---|---|---|
| Truthful Boulware, q = 0: d <= 1.0 | 0.2685 pass | 0.2722 pass | SE 0.0016 |
| PP, q = 0.05, PP sells: d = 8.3325 +- 2 SE | 8.2858 pass | 8.2858 pass | SE 0.0695; -0.7 SE |
| PP, q = 0.05, PP buys: d = 7.9653 +- 2 SE | 7.8904 pass | 7.8904 pass | SE 0.0684; -1.1 SE |
| PP, q = 0.05, role-averaged: d = 8.1489 +- 2 SE | 8.0881 pass | 8.0881 pass | SE 0.0652; -0.9 SE |
| AGD named exploit, q = 0.05, attacker sells: challenger >= 5.3821 - 2 SE | 5.5528 pass | 5.5528 pass | SE 0.0538; AGD left 4.6180 |
| AGD named exploit, q = 0.05, attacker buys: challenger >= 5.6194 - 2 SE | 5.7857 pass | 5.7855 pass | SE 0.0543; AGD left 4.9378 |
| AGD named exploit, q = 0.0, attacker sells: challenger >= 10.1406 - 2 SE | 10.2541 pass | 10.2541 pass | SE 0.0748; AGD left 5.5757 |
| AGD named exploit, q = 0.0, attacker buys: challenger >= 10.1406 - 2 SE | 10.2225 pass | 10.2223 pass | SE 0.0749; AGD left 5.5750 |
| Jittered Boulware sells, q = 0: white-box d <= 1.4014 + 2 SE | 1.3604 pass | 1.3604 pass | SE 0.0297 |
| Jittered Boulware sells, q = 0.05 (recorded; reference 0.5288) | 0.5048 pass | 0.5048 pass | SE 0.0200 |
| final_AGD_q0.0: ceiling | 5.5752 pass | 5.5753 pass | S_adv shown |
| final_AGD_q0.0: Myerson-Satterthwaite | 0.8431 pass | 0.8431 pass | applies: False |
| final_AGD_q0.05: ceiling | 4.7792 pass | 4.7779 pass | S_adv shown |
| final_AGD_q0.05: Myerson-Satterthwaite | 0.4694 pass | 0.4694 pass | applies: False |
| final_CSB_q0.0: ceiling | 5.5806 pass | 5.5886 pass | S_adv shown |
| final_CSB_q0.0: Myerson-Satterthwaite | 0.8431 pass | 0.8431 pass | applies: False |
| final_CSB_q0.05: ceiling | 2.1330 pass | 2.1361 pass | S_adv shown |
| final_CSB_q0.05: Myerson-Satterthwaite | 0.3314 pass | 0.3314 pass | applies: False |
| final_D_q0.0: ceiling | 6.0396 pass | 6.0396 pass | S_adv shown |
| final_D_q0.0: Myerson-Satterthwaite | 0.7516 pass | 0.7516 pass | applies: False |
| final_D_q0.05: ceiling | 4.2574 pass | 4.2574 pass | S_adv shown |
| final_D_q0.05: Myerson-Satterthwaite | 0.2866 pass | 0.2866 pass | applies: False |
| final_PP_q0.0: ceiling | 8.2913 pass | 8.2913 pass | S_adv shown |
| final_PP_q0.0: Myerson-Satterthwaite | 0.0005 pass | 0.0005 pass | applies: False |
| final_PP_q0.05: ceiling | 8.0881 pass | 8.0881 pass | S_adv shown |
| final_PP_q0.05: Myerson-Satterthwaite | 0.0005 pass | 0.0005 pass | applies: False |
| final_boulware_q0.0: ceiling | 0.2685 pass | 0.2722 pass | S_adv shown |
| final_boulware_q0.0: Myerson-Satterthwaite | 1.0000 pass | 1.0000 pass | applies: True |
| final_boulware_q0.05: ceiling | 0.1181 pass | 0.1202 pass | S_adv shown |
| final_boulware_q0.05: Myerson-Satterthwaite | 0.4082 pass | 0.4082 pass | applies: False |
| t4_AGD_q0.0: T = 4 regret seller / buyer | 0.0221 pass | 0.0221 pass | 0.0221 / 0.1649 (recorded) |
| t4_AGD_q0.05: T = 4 regret seller / buyer | -0.0082 pass | -0.0082 pass | -0.0082 / 0.0960 (recorded) |
| t4_CSB_q0.0: T = 4 regret seller / buyer | 0.0221 pass | 0.0221 pass | 0.0221 / 0.0492 (recorded) |
| t4_CSB_q0.05: T = 4 regret seller / buyer | 0.0049 pass | 0.0049 pass | 0.0049 / 0.0263 (recorded) |
| t4_D_q0.0: T = 4 regret seller / buyer | 0.0185 pass | 0.0185 pass | 0.0185 / 0.0680 (recorded) |
| t4_D_q0.05: T = 4 regret seller / buyer | 0.0065 pass | 0.0062 pass | 0.0062 / 0.0302 (recorded) |
| t4_PP_q0.0: T = 4 regret seller / buyer | 0.0185 pass | 0.0185 pass | 0.0185 / 0.0320 (recorded) |
| t4_PP_q0.05: T = 4 regret seller / buyer | -0.0009 pass | 0.0138 pass | 0.0138 / 0.0320 (recorded) |
| t4_boulware_q0.0: T = 4 regret seller / buyer | 0.0515 pass | 0.0515 pass | 0.0515 / 0.0638 (recorded) |
| t4_boulware_q0.05: T = 4 regret seller / buyer | 0.0296 pass | 0.0296 pass | 0.0296 / 0.0347 (recorded) |

Criteria failing in the re-run: **0**. Pre-discovery rows missing from the re-run: 0.
