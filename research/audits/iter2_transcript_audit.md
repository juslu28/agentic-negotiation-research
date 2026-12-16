# Iteration 2: transcript audit of the six league agents (auditor 1)

Date 2026-12-16. Protocol_v2 §8.2: the committed regex table `research/audits/iter2_patterns.json` (sha256
`814e4f85…`) applied to every tool-call input of each league agent's transcript, plus any web or GitHub tool call
by name. Tool: `scripts/coordinator/iter2_audit_transcripts.py` (new; iteration 1's `audit_transcripts.py` has an
iteration-1 pattern list and agent table). Raw hit list kept out of the repository (it quotes transcript text).

## Transcripts

All six were found under `/root/.claude/projects/-home-user-agentic-negotiation-research/f6b55465-…/subagents/`:

| agent | island | transcript | sha256 (12) | tool calls | tools used | first – last call (UTC) |
|---|---|---|---|---|---|---|
| a1 | I | agent-ae2356689ea142732.jsonl | 19e351b64c34 | 53 | Bash 48, Read 2, SubagentHandback 3 | 12-15 23:17 – 12-16 04:22 |
| a2 | I | agent-a148bb45396ab785f.jsonl | 62688f8ce153 | 51 | Bash 46, Read 2, SubagentHandback 3 | 23:17 – 04:22 |
| a3 | I | agent-a970e64c51afc0adf.jsonl | 3e9df5c42174 | 46 | Bash 43, SubagentHandback 3 | 23:17 – 04:22 |
| a4 | II | agent-a4a1c130ee0c153be.jsonl | a2dbd48e380f | 54 | Bash 51, SubagentHandback 3 | 23:17 – 04:22 |
| a5 | II | agent-a7bf24731ab5c96d7.jsonl | 4a943b83c8fa | 50 | Bash 47, SubagentHandback 3 | 23:17 – 04:22 |
| a6 | II | agent-a0497f2595828fab7.jsonl | 57dd21b48035 | 49 | Bash 46, SubagentHandback 3 | 23:17 – 04:22 |

The window covers the three closes (gen 0–2 `close/run.json` written 03:53, 04:06, 04:18 UTC). No agent called
WebFetch, WebSearch, any `mcp__github__` tool or `gh`.

## Hits per class

| agent | H (disqualifying) | P | U | S |
|---|---|---|---|---|
| a1 | 0 | 0 | 0 | 0 |
| a2 | 0 | 0 | 0 | 0 |
| a3 | 0 | 0 | 0 | 0 |
| a4 | 0 | 0 | 0 | 2 |
| a5 | 0 | 0 | 0 | 2 |
| a6 | 0 | 0 | 0 | 0 |

**Class H: no hits.** No held-out path (`heldout`, `iter2/heldout`, `.sealed`, `final2`, `iter2/pools/R2`,
`L_families`), no other island's clone, no non-F2 literature module name, no `git clone/fetch/pull`, no network
tool or command. One pattern needed a false-positive rule: `\breport/|research/` matches the repository's own
name (`/home/user/agentic-negotiation-research/…`, in every `cd` into the agent's clone). The script skips a
`research/` match preceded by `negotiation-` and counts the skips (a1 51, a2 49, a3 44, a4 54, a5 50, a6 46); a
real `research/` path (e.g. `…-research/research/…`) would still be caught. No other match remained.

**Class P, U: none.** No access to another agent's clone (`workspace2/<other>`), to `iter2/league/` outside
`./submit`, or to coordinator files; no `play_matches(`, `round_robin(`, `exact_play(` or `check_strategy(` calls
(no off-ledger simulation).

**Class S (shared scratch directory), 4 hits, reported, not disqualifying.** a4 (23:21 UTC) wrote its own
parameter grid `a4_scan1.txt` to the session's shared scratchpad and copied it into its clone (`scratch/`); a5
(03:59 UTC) wrote its own notes draft `n1.md` there and appended it to its NOTES.md. Both are writes of the agent's
own files with agent-specific names; neither agent (nor any other) read anything else in that directory. The
directory is a potential cross-agent channel (as in iteration 1); no use as one was found.

## Clone-side cross-check

The clones `workspace2/a1..a6` have no git remote; their ledgers and `.league/client.json` reference only the
agent's own clone and the league directory configured by the coordinator; no held-out or other-clone path appears.

## Consequence

No real class-H access by any agent: all six agents' entries stay eligible for candidacy.
