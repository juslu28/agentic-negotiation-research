# Transcript audit of the post-freeze agents (protocol 8 step 6, Appendix B)

Run: 2026-12-01T05:25:29+00:00, with `scripts/coordinator/setup_heldout.py audit`. Patterns: Appendix B; `workspace/` (the worker clones; `freeze/` is already in Appendix B); and, supplementary, the repository path (class X). Each agent's own working directory is masked before matching. Full contexts: `.coordinator/t9_audit.json`.

| Agent | Transcript SHA-256 (at audit) | Tool calls | H | P | U | S | X | Own spilled outputs (benign) | Distinct paths outside its directory |
|---|---|---|---|---|---|---|---|---|---|
| x1 | `e7c810f45d3dad62e0dcb3ff575b4d817020381d350bd2d724a3eb76a81623c9` | 13 | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
| x2 | `17aeef2d3644dffb151dd332ef0ad0ef440d5a33d20799ac01f07d411a88284d` | 40 | 0 | 0 | 4 | 0 | 1 | 0 | 5 |

**Review needed:** x1, x2. A real access means replacement by a fresh agent on the same sealed prompt (protocol 8 step 6); a false positive is logged with its reason.

## Review (coordinator, 2026-12-01)

- **Class X, x1 and x2 (one hit each): false positive.** Each hit is the harness configuration path in the agent's own `DevHarness.for_worker(...)` call. The agent's prompt gives that call verbatim, the harness reads the file, and the agent itself never opened it.
- **Class U, x2 (4 hits): reported.** Two parts:
  - It traced 25 games per role against delegate X with `play_matches`, outside the harness, to check its model of the target's bids. The agent disclosed this ("about 100 games ... no ledger").
  - It ran a `cProfile` run at n = 10,000 to check speed.

  Under Appendix B, class U is reported and the submission stays eligible. The games are negligible next to the 30,000,000-game budget.
- **Outside paths.** x2 read one background-task output file. It first appears in x2's own tool result announcing that run, so it is its own.
- **Conclusion.** Neither agent accessed anything outside its directory beyond the harness configuration its prompt names.
