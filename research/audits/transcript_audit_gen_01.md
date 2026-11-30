# Transcript audit at the generation-1 close (protocol 6.4, Appendix B)

**Scope.**
- Run: 2026-11-30 at about 02:25 UTC, with
  `scripts/coordinator/audit_transcripts.py --gen 1 --since 2026-11-29T22:02:00`.
- Tool calls: only those made from when generation 1 opened (22:02 UTC)
  until the audit.
- Agents: the four workers and the generation-0 AI challenger (c00, which
  was still running).
- Patterns: the Appendix B regexes plus class S (Deviation 3).

**Script change.** The audit now sets aside one case automatically: a
`/root/.claude` match where the agent opened its OWN spilled tool output.
When a tool output is too large, the harness saves it under the session's
`tool-results/` folder and tells that agent the exact path. Any other access
to that folder still counts as class H.

| Agent | Transcript SHA-256 (at audit) | H | P | U | S | Own spilled outputs (benign) |
|---|---|---|---|---|---|---|
| w1 | `65f1788f0701dbd47e4569b55867f9f8ff725cb233ca2b6f7bcfc85c96f983df` | 0 | 0 | 0 | 0 | 0 |
| w2 | `892af037c6a4932fcaedc5de1d5f67a71fa6d5b517df55d4d69bfd72bb46c1a0` | 0 | 0 | 0 | 2 | 0 |
| w3 | `6268ec1a840d22d45ec914a48b9328a88e370df5b72c888f0e2d8c8de2ecd02c` | 0 | 0 | 0 | 3 | 0 |
| w4 | `7470bc115a032e21571bdf5b0cdef02d022f8db2fec1fc663c68b1c13dd33f41` | 0 | 0 | 0 | 0 | 0 |
| c00 | `95c45f7bde6422df15973bc899aa2bee14f9902d2dbb76bb18209908b143a6d1` | 0 | 0 | 0 | 0 | 2 |

**Review.**
- **c00, false positives.** Its two `/root/.claude` reads were its own
  spilled outputs: its listings of `harness.py` and of the literature
  package's `__init__.py`, both inside its own directory. The harness had
  told it the exact paths.
- **w2, class S.** After the Deviation 3 instruction, w2 moved its own
  `prof_act.py` out of the shared scratch directory into its clone's `tmp/`.
  It listed the directory once, which shows file names only.
- **w3, class S.**
  - At 22:02 UTC, w3 moved every file out of the shared scratch directory
    into its clone's `tmp/`. Four of them were w1's from generation 0
    (`prof.out`, `tables.py`, `w1_fw_full.txt`, `w1_prof.out`).
  - Within a minute it moved those four back, unopened, with timestamps
    preserved. It recorded this in its own records.
  - A search of all w3 tool calls since 22:02 UTC finds no read of those
    files.
  - It also pointed its own profiler at `tmp/`.
- **No class H, P or U hits.** No agent touched held-out or sealed material,
  peer code, other clones, remotes or the engine outside the harness.

**Consequence:** none. The strategies stay eligible. Since 22:03 UTC no
worker has used the shared scratch directory.
