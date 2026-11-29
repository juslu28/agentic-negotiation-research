# Transcript audit at the generation-0 close (protocol 6.4, Appendix B)

Run: 2026-11-29 21:50 UTC, with `scripts/coordinator/audit_transcripts.py --gen 0`.
It scanned every tool-call input in the four workers' transcripts with the
Appendix B regexes, plus the class S pattern that Deviation 3 added for the
session's shared scratch directory. The transcripts keep growing, so the
hashes cover them as they were at that time.

| Worker | Transcript SHA-256 (at audit) | H | P | U | S |
|---|---|---|---|---|---|
| w1 | `494234b3c4bd7954e9cb86cd88fb2699be266cc15f52ecf0800a50a29e18235d` | 0 | 0 | 0 | 21 |
| w2 | `9b9fece03c57f8dc6453d9a84aaea100943d9f395133a3b8f067a9c1f66363cd` | 0 | 0 | 0 | 7 |
| w3 | `9f0b9a6a28d034373169f2bfbbb6c61cfe90361cffa6f82ebe224de88743f086` | 0 | 0 | 0 | 27 |
| w4 | `abab9cd0c2670b37a9fa1aac963aa871de1378b22d85c0a4c22530c585a85dc8` | 0 | 0 | 0 | 0 |

**Classes H, P and U.** No matches. No worker touched held-out or sealed
material, peer code, other clones, remotes or the engine outside the
harness.

**Class S (shared scratch directory): reviewed one by one.**
- **w1:** wrote and ran its own profiling and table scripts there
  (`tables.py`, `prof.py`, `prof.out`, `w1_prof.out`, `w1_fw_full.txt`).
- **w2:** created the directory and wrote and ran its own `prof_act.py`.
- **w3:** wrote its own search configurations (`c1.json` to `c10.json`) and
  profiling files (`prof.py`, `p.out`).
- **No worker listed or read the coordinator's files there.** The coordinator
  then moved them to `.coordinator/` (Deviation 3).
- **One cross-agent contact.**
  - At 21:20 UTC, w3's `prof.py` overwrote w1's file of the same name.
  - At 21:26 UTC, w1 ran `prof.py`. It failed at its first import with a
    one-line traceback that named w3's module and class
    (`from w3_adapt import W3Adapt`).
  - w1 then re-wrote its profiler under a new name and did not open w3's
    file.
  - What crossed: one peer module name. No code, parameters or results.
    The strategies stay eligible (Appendix B, class S).

**Consequence:** from generation 1 on, the T2 notices and the challenger
prompts tell every agent to keep all files inside its own working directory
(Deviation 3).
