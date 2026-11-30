# Transcript audit at the generation-3 close (protocol 6.4, Appendix B)

Run: 2026-11-30 at about 12:30 UTC, with
`scripts/coordinator/audit_transcripts.py --gen 3 --since 2026-11-30T07:53:00`.
It covers every tool call from the moment generation 3 opened, by the four
workers and the challengers c00 and c01.

| Agent | Transcript SHA-256 (at audit) | H | P | U | S | Own spilled outputs (benign) |
|---|---|---|---|---|---|---|
| w1 | `ff2f7944e361c6881643cefffe8fa359332c76fdecfb891c3ec40bda4579fd89` | 0 | 0 | 0 | 0 | 0 |
| w2 | `4acf42a8869e27479b06c05308843fd83f801d4888d0ae1caed2d72d4338800d` | 0 | 0 | 0 | 0 | 0 |
| w3 | `1ef492db96651238b2a281a36c58c412d80d3a8185753a94b02cb3e0c72dfc83` | 0 | 0 | 0 | 0 | 0 |
| w4 | `a95eb9e8da6cfabda755944c6048dbb25ba532d113aaf83eaa06798e8ae94c13` | 0 | 0 | 0 | 0 | 0 |
| c00 | `b81acad9b294622565b0e613b1a6a4f2e6db4821137b96a3be9a2f15ce4a669d` | 0 | 0 | 0 | 0 | 0 |
| c01 | `b01d7a72dd078f69d395a539b1ae77b694af6f8f05f0a62be6c14415a87f2ae2` | 0 | 0 | 0 | 0 | 0 |

**Review:** no matches in any class.

**Consequence:** none.
