# STATUS (w3)

State: generation 0 SUBMITTED (submissions/gen_00.json): W3G0B (main,
strategies/w3_g0b.py) and W3G0A (strategies/w3_g0a.py). Both pass the full
firewall check. W3G0B: S = 7.408 (L 5.517, H 11.190) on fresh seed 91,
n = 2000 (common-seed comparisons only; absolute S varies ~0.3 across seeds).
Remaining budget: 57,045,200 games (42,954,800 used; ledger.jsonl, 483 entries,
0 stale).
Next step (generation 1): read the gen-0 arena results and traces; diagnose the
weak cells (WSLS, D, TFT-relative, aspiration, PP/AGD/CSB/bluffer); add a
human-vs-deterministic detector so thresholds/plan weights can differ; test
against published peers through the harness.
