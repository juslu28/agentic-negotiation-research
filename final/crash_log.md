## Resume 2026-12-01T07:43:35+00:00

- First incomplete stage: oracle
- Completed stages kept, never recomputed: primary, family1, family2, sensitivity
- Reason: Stage 5 (oracle): the memory cgroup limit (14.3 GB) OOM-killed one of the four multiprocessing.Pool workers at about 07:37 UTC (pid 28448, 5.5 GB resident). Pool does not reschedule a lost task, so the stage could never finish; no stage 5 result had been produced or seen. The run was stopped at 07:5x UTC and resumed with --processes 3 (from 4) and a 12 GB swap file as a memory safety net. Same seeds and budget; completed stages 1-4 are kept.
- Same seeds (digest a01cef0ee3634f76...) and budget

