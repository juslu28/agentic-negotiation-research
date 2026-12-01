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

