# Iteration 2: audit of the non-AI builders before generation 0 (protocol v2, section 8.1)

Run on 2026-12-15 at 23:20 UTC, before any league agent was launched. The tool calls of the builders of every
non-AI candidate family were scanned for reads of the held-out human-calibrated models (`heldout/H_R`), of
iteration 1's held-out published agents (`heldout/L_R`), of iteration 1's per-opponent results (`final/`,
`report/`, `app/data/final.json`), and of `.sealed/`.

| Builder | Candidate family | Matches |
|---|---|---|
| Common tactics and pocket rules | classes (c) and (f) | none |
| Theory strategies | class (d) | none |
| Control (`control2`, `parametric` E2 path) | class (b) | one `ls heldout/L_R` (a directory listing of file names; no file was opened) |

No builder read held-out code, held-out results or sealed files. No class contrast is flagged "builder saw R2".
The published-agent builder (class e) was told to read three iteration-1 held-out families that are in F2 in
iteration 2, as its task required; it was told to open no other held-out family.

Note: the ten held-out authors and the implementer were launched at about 23:05 UTC, 11 minutes before the
protocol's fixing commit (59bcfc2). Their prompts had been sealed and hashed earlier, and they have no access
to the protocol, the league or the repository.
