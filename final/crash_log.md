## Resume 2026-12-01T07:43:35+00:00

- First incomplete stage: oracle
- Completed stages kept, never recomputed: primary, family1, family2, sensitivity
- Reason: Stage 5 (oracle): the memory cgroup limit (14.3 GB) OOM-killed one of the four multiprocessing.Pool workers at about 07:37 UTC (pid 28448, 5.5 GB resident). Pool does not reschedule a lost task, so the stage could never finish; no stage 5 result had been produced or seen. The run was stopped at 07:5x UTC and resumed with --processes 3 (from 4) and a 12 GB swap file as a memory safety net. Same seeds and budget; completed stages 1-4 are kept.
- Same seeds (digest a01cef0ee3634f76...) and budget

## Resume 2026-12-01T15:35:04+00:00

- First incomplete stage: oracle
- Completed stages kept, never recomputed: primary, family1, family2, sensitivity
- Reason: Stage 5 (oracle) was killed by container restarts (the container was restarted before 12:14 UTC and again before 14:41 UTC; no final.py process survived). Only A* had finished (logged at 09:32 UTC: S_adv 3.001, 6,543 s) and it was not stored. Deviation 10 (protocol section 13) adds per-target checkpoints to stages 5 and 6 so that further crashes or restarts lose at most the targets in flight; final.py amended (final/amendments.json). Same seeds and budget; stages 1-4 kept. A* is recomputed: its S_adv must again be 3.001.
- Same seeds (digest a01cef0ee3634f76...) and budget
- Deviation accepted: Deviation 10
  - code: {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py": -> {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py":
  - amendments.json applied to: src/negotiation/final.py

## Resume 2026-12-02T00:17:50+00:00

- First incomplete stage: oracle
- Completed stages kept, never recomputed: primary, family1, family2, sensitivity
- Reason: Stage 5 (oracle): the cloud container was reclaimed while the coordinating session was idle, at an unknown time between 22:31 UTC on 2026-12-01 and 00:14 UTC on 2026-12-02, which killed every process. w1:w1_stahl_g4 was in flight (inside its last T = 4 regret check) and is lost; human-pooled-A had been OOM-killed at 20:17 (incident 4). 22 of 24 targets are stored in the checkpoint and are served from it. Resumed with --processes 1 so that the two remaining targets run one at a time (the 20:17 OOM happened with three targets running). Same seeds and budget.
- Same seeds (digest a01cef0ee3634f76...) and budget
- Checkpoint stage5_oracle.targets.jsonl (Deviation 10): 22 stored targets served on resume: c1_s2_g04_5 (abe2b2df348e805b), w2:w2_adaptive_g3 (ec88bccab5c34b9d), w4:w4_probe_e (366b05dde55cd2bf), c2_s2_g04_1 (67b5a5fbdba98a1d), c3_s1_g04_3 (1946ec1374c5882c), c4_s2_g04_3 (8500c6e6e4f0b6e7), c5_s3_g04_6 (daa45a76ff651118), tuned_static (c24928de52f4ba4a), tuned_adaptive (46680300af1bdcfb), theory_D (c3711fa98ddcbd07), theory_PP (a1a4455ac39c1288), theory_CSB (75354304720d6077), theory_AGD (260d4cf8c4e55d50), hardliner (5a1cbff6c0a611d8), split_difference (6a11b6afd70fbf8f), truthful_boulware (5713adc3f45557fa), truthful_linear_tactic (605729111f8c8f78), truthful_conceder (873ce039d769dd03), never_trade (5719ef0f1e9e9bc8), naive_acceptor (ec2b991429fd831b), w3:w3_g4a (354875b5243f0d5a), lit_optimal_stopping (6957944fdae4a4d6)
- Deviation accepted: Deviation 10
  - code: {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py": -> {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py":
  - amendments.json applied to: src/negotiation/final.py

## Resume 2026-12-02T02:22:50+00:00

- First incomplete stage: oracle
- Completed stages kept, never recomputed: primary, family1, family2, sensitivity
- Reason: Stage 5 (oracle): the cloud container was reclaimed again, at about 01:45 UTC on 2026-12-02 (when the session background task was killed; the coordinating session had had no activity since 00:18), which killed the run resumed at 00:17. w1:w1_stahl_g4 was in flight and is lost. 22 of 24 targets are stored in the checkpoint and are served from it. Resumed with --processes 1 so that the two remaining targets run one at a time. Same seeds and budget.
- Same seeds (digest a01cef0ee3634f76...) and budget
- Checkpoint stage5_oracle.targets.jsonl (Deviation 10): 22 stored targets served on resume: c1_s2_g04_5 (abe2b2df348e805b), w2:w2_adaptive_g3 (ec88bccab5c34b9d), w4:w4_probe_e (366b05dde55cd2bf), c2_s2_g04_1 (67b5a5fbdba98a1d), c3_s1_g04_3 (1946ec1374c5882c), c4_s2_g04_3 (8500c6e6e4f0b6e7), c5_s3_g04_6 (daa45a76ff651118), tuned_static (c24928de52f4ba4a), tuned_adaptive (46680300af1bdcfb), theory_D (c3711fa98ddcbd07), theory_PP (a1a4455ac39c1288), theory_CSB (75354304720d6077), theory_AGD (260d4cf8c4e55d50), hardliner (5a1cbff6c0a611d8), split_difference (6a11b6afd70fbf8f), truthful_boulware (5713adc3f45557fa), truthful_linear_tactic (605729111f8c8f78), truthful_conceder (873ce039d769dd03), never_trade (5719ef0f1e9e9bc8), naive_acceptor (ec2b991429fd831b), w3:w3_g4a (354875b5243f0d5a), lit_optimal_stopping (6957944fdae4a4d6)
- Deviation accepted: Deviation 10
  - code: {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py": -> {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py":
  - amendments.json applied to: src/negotiation/final.py

## Resume 2026-12-02T09:15:17+00:00

- First incomplete stage: oracle
- Completed stages kept, never recomputed: primary, family1, family2, sensitivity
- Reason: Stage 5 (oracle): the cloud container was reclaimed again, between about 07:04 and 09:14 UTC on 2026-12-02, while the coordinating session was blocked on a pending tool approval (its keep-alive waiter ended at 07:04 and could not be re-armed). This killed resume 4 with w1:w1_stahl_g4 in flight (about 4.7 h into it; not stored). 22 of 24 targets are stored in the checkpoint and are served from it. Resumed with --processes 1. Same seeds and budget.
- Same seeds (digest a01cef0ee3634f76...) and budget
- Checkpoint stage5_oracle.targets.jsonl (Deviation 10): 22 stored targets served on resume: c1_s2_g04_5 (abe2b2df348e805b), w2:w2_adaptive_g3 (ec88bccab5c34b9d), w4:w4_probe_e (366b05dde55cd2bf), c2_s2_g04_1 (67b5a5fbdba98a1d), c3_s1_g04_3 (1946ec1374c5882c), c4_s2_g04_3 (8500c6e6e4f0b6e7), c5_s3_g04_6 (daa45a76ff651118), tuned_static (c24928de52f4ba4a), tuned_adaptive (46680300af1bdcfb), theory_D (c3711fa98ddcbd07), theory_PP (a1a4455ac39c1288), theory_CSB (75354304720d6077), theory_AGD (260d4cf8c4e55d50), hardliner (5a1cbff6c0a611d8), split_difference (6a11b6afd70fbf8f), truthful_boulware (5713adc3f45557fa), truthful_linear_tactic (605729111f8c8f78), truthful_conceder (873ce039d769dd03), never_trade (5719ef0f1e9e9bc8), naive_acceptor (ec2b991429fd831b), w3:w3_g4a (354875b5243f0d5a), lit_optimal_stopping (6957944fdae4a4d6)
- Deviation accepted: Deviation 10
  - code: {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py": -> {"docs/oracle_spec.md":"a42281eb5b99a2757faac3846ed0550ce87a4835611271159b2e8c85b53056a3","scripts/final.py":"9eb1281790a84051350958d9bf5fd620cfbd65963cc61b89220adb0f70ade442","src/negotiation/analysis.py":"80f03e282004862f5a1384bb5b7eb3ed14c591ce1a6a74bb2ffd9c6d20adfe75","src/negotiation/final.py":
  - amendments.json applied to: src/negotiation/final.py

