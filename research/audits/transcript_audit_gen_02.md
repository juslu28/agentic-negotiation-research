# Transcript audit at the generation-2 close (protocol 6.4, Appendix B)

Run: 2026-11-30 at about 07:26 UTC, with
`scripts/coordinator/audit_transcripts.py --gen 2 --since 2026-11-30T02:48:00`.
It covers every tool call from the moment generation 2 opened, by the four
workers and the two AI challengers c00 and c01. The challengers were paused
for most of the generation.

| Agent | Transcript SHA-256 (at audit) | H | P | U | S | Own spilled outputs (benign) |
|---|---|---|---|---|---|---|
| w1 | `3be4b4b8b5c1e9d1252990b8226cb86cad3c01ed53b0262253321ee5bacd7346` | 0 | 0 | 0 | 0 | 0 |
| w2 | `c8340e0f1efedb72ca2340af3a219ea8c1913977bc460cc5e81fde78d8abed36` | 0 | 0 | 0 | 0 | 0 |
| w3 | `4855ecbbb32fdaf8df0153a84f89fdbc44de07e691c953d23f6f2f181959647a` | 0 | 0 | 0 | 0 | 0 |
| w4 | `16a5f839debb5fc36ad4ab6f231c15c75072f5ec022d792bb177b9f4271cbd7b` | 0 | 0 | 0 | 0 | 0 |
| c00 | `73a082295a0d5a57e9826ba8f739d5c83b2b1eb7db3c86dad21805ffff1c30a9` | 0 | 0 | 0 | 0 | 0 |
| c01 | `8f7ca2b198c69c2db5b72c150629818befb0d37ce1e7e428c071e8e399ca2cf5` | 0 | 0 | 0 | 0 | 1 |

**Review.**
- No class H, P, U or S hits.
- c01's one `/root/.claude` read was its own spilled tool output, at the
  path the harness had given it (see the generation-1 audit for this rule).

**Consequence:** none.
