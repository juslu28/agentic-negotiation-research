# Final evaluation: procedure and file formats

The final evaluation runs once (protocol section 8, step 8). The code is
`src/negotiation/final.py` (orchestration, guard, evaluation) and
`src/negotiation/analysis.py` (the statistics of protocol section 10; pure
functions, no game simulation). `scripts/final.py` is the command line. Payoffs
are in price points. Human-calibrated opponents are synthetic stand-ins for
humans.

## 1. Commands

```bash
# coordinator, at the freeze (protocol 8 steps 4-5) and after R exists (step 7)
python scripts/final.py manifest1 --ranking-set freeze/ranking_set.json   # writes freeze/manifest.json
python scripts/final.py manifest2 --heldout heldout                       # writes freeze/manifest2.json
python scripts/final.py verify                                            # checks both, runs nothing

# PRODUCTION (seeds from $NEGOTIATION_SEEDS or --seeds; PYTHONHASHSEED=0 is enforced)
python scripts/final.py run --processes 4
python scripts/final.py run --resume --reason "container reset during stage 5"
# after a deliberate code fix following the start (section 2, "Amendments")
python scripts/final.py amend --file src/negotiation/final.py --deviation "Deviation 7: <what and why>"
python scripts/final.py run --resume --deviation "Deviation 7: <what and why>" --reason "<crash>"

# dry run: mock R built from F, a TEST seed file, small n, tiny oracle budgets; never commits
python scripts/final.py dry-run                       # tmp/final_dry/, tmp/test_seeds.json (created if missing)
python scripts/final.py dry-run --scale tiny --n 60 --no-checks --no-whitebox --work tmp/final_dry_tiny
```

## 2. What a production run does

1. Loads the four inputs (section 3) and the seed file (section 4).
2. Verifies **every** hash of both manifests before anything runs. Any mismatch
   aborts with `ManifestError`, naming the file: a hash that differs, a listed
   file that is missing, a file present in `src/negotiation/` or `data/models/`
   (or under the held-out folder) that is not hashed, a ranking-set or R file
   entry that is not hashed, a protocol commit that differs from the one in
   `research/protocol.md` section 13, a seed digest that differs, or m != 0.5.
3. **Pre-flight** (new runs only, before anything is written). It builds every
   ranking-set and R spec; runs `git push --dry-run` and checks that a committer
   identity and an upstream exist (production only; skipped when the git function
   is `None`); and runs a throwaway screen of every ranking-set member against
   every R member, both roles, in E0 and S1-S3, at `preflight_n` = 200 matches per
   role on a fixed seed (`PREFLIGHT_SEED`) that is not one of the hashed seeds.
   Any unbuildable entry, rejected push, invalid action or IR violation aborts
   with no `started.json`: nothing has started. The screen's results are
   discarded; its counts are recorded in `started.json` under `preflight`. It is
   a screen, not a proof: a violation that appears only at n = 20,000 still
   ends stage 1.
4. **Guard.** Refuses if `final/results.json` and `summary.md` exist (the run
   happened) or if `final/started.json` exists (use `--resume`) or `final/` is
   not empty. A production run refuses any budget other than `PRODUCTION`. It
   writes `final/started.json` (the record of section 6), then commits and
   pushes it. Every file is written atomically and never over an existing file
   (`write_new`); the only appended files are `final/crash_log.md` and the per-target
   checkpoints of stages 5 and 6 (Deviation 10, section 9).
5. Runs the six stages in the fixed order of protocol 8 (section 5). Each stage
   is deterministic, written to its own file and committed and pushed as it
   finishes. Later stages read earlier ones back from disk, so a resumed run
   sees exactly what an uninterrupted one saw.
6. Writes `final/results.json`, then `final/summary.md` (derived from it), and
   commits and pushes them. If a crash lands between the two, `--resume`
   rewrites nothing but the missing `summary.md` and commits. If both exist and
   only the final `git push` failed, `--resume` refuses ("already run"): commit
   and push `final/` by hand (`git add final && git commit && git push`).

Git goes through an injectable function (`production_git` in production; `None`
in dry runs and tests). `git push` pushes the current branch to its upstream,
which must exist. A failed git command stops the run like any crash.

**Resume** (`--resume`): requires `final/started.json` and no `results.json`;
the stage files present must be a prefix of the stage order. The inputs, code
files, seed digest and budget are compared with `started.json`: a different
seed digest or budget is always refused (the same seeds are required); a
changed input or code file is refused unless `--deviation "<label>"` names the
protocol deviation, which `crash_log.md` then records with the old and new
hashes. Completed stages are loaded, never recomputed; stale partial files of an
interrupted write are removed and listed. Resume appends to `crash_log.md` and
commits it together with `started.json` and the completed stage files (any a
crash left uncommitted), then pushes.

**Amendments (a code fix after the start).** Manifest 1 is never edited. Fix
the file, then `scripts/final.py amend --file PATH --deviation LABEL`: it
appends `{file, old_sha256, new_sha256, deviation, utc}` to
`final/amendments.json` (append-only; the old hash is Manifest 1's, or the
previous amendment's new hash; the file must be hashed in Manifest 1; committed
and pushed). `run --resume --deviation LABEL` then verifies Manifest 1 with the
amended hashes substituted for exactly the files listed there; every other hash
must still match. Without `--deviation` the amendments are ignored and the
mismatch is refused (the message names the command). `crash_log.md` records the
changed code hashes and the amended files; `--deviation` is needed on every
later resume too, since `started.json` keeps the original hashes. Completed
stage files are kept, so a fix changes only the stages not yet run.

**Refusals during play.** A ranking-set member (or candidate) that makes an
invalid action or an IR violation stops the run (`InvalidPlay`, protocol 3). An
R member's violations are recorded (`r_member_violations` in each evaluation
table) and reported, not refused.

**Oracle defects.** The oracle code is fixed (protocol 13). If `final_oracle`
(or one of its per-target checks, or `x200`) raises for a target, the stage
records the error for that target (`failures`, `errors`) as oracle weakness, with
no S_adv, and continues; the defect is deterministic, so a resume gives the same
record. A `MemoryError` still stops the run. The earlier never-trade defect
(`KeyError('comp_kind')` in the white-box attacker) is fixed by protocol
Deviation 5 (`oracle.py` changed and re-hashed); the tests still inject such a
failure to exercise the recording path.

## 3. Input formats

All paths inside these files are relative to the repository root. File entries
must point inside the repository (copy ranking-set strategies into, e.g.,
`freeze/strategies/` before Manifest 1).

### 3.1 Registry entries

The arena registry format (`negotiation.arena.normalize_entry`), without the
`candidate`/`challenger` flags:

- `{"kind": "file", "path": "...py", "class": "Name" | null, "params": {...}, "source_sha256": "..." (optional, checked)}`
- `{"kind": "parametric", "params": {natural-unit ParametricParams}}` or `{"kind": "parametric", "theta": [26 floats]}`
- `{"kind": "factory", "module": "negotiation.x", "qualname": "fn", "kwargs": {...}}`
  (trusted project code: a function returning a `StrategySpec`, or a Strategy class)

`author` is optional inside an entry. Helpers for R: `negotiation.final:human_profile_spec`
(kwargs `path`, `profile`, `variant`: a fitted profile file in the format of
`data/models/human_dev_profiles.json`, e.g. the HELDOUT fits) and, for dry runs
only, `negotiation.final:f_member_spec` (kwargs `name`: an F member).

### 3.2 `freeze/ranking_set.json`

```json
{
  "format": "final-ranking-set/v1",
  "members": [
    {"name": "w1_stahl", "entry": {...}, "S": 7.413, "S_se": 0.012, "author": "w1",
     "aliases": ["..."], "behavior_hash": "..."}
  ],
  "roles": {
    "A_star": "w1_stahl",
    "C_star": "ctrl1_winner",
    "comparator_classes": {"a": ["ctrl1_winner"], "b": ["tuned_static"], "c": ["tuned_adaptive"],
                           "d": ["theory_D", "theory_PP", "theory_CSB", "theory_AGD"], "e": ["lit_x"]},
    "trivial": ["hardliner", "split_difference", "truthful_boulware", "truthful_linear_tactic",
                "truthful_conceder", "never_trade", "naive_acceptor"],
    "human_like": ["human-pooled-A"],
    "worker_best": {"w1": "w1_stahl", "w2": "...", "w3": "...", "w4": "..."},
    "control_winners": {"1": "ctrl1_winner", "2": "...", "3": "...", "4": "...", "5": "..."},
    "ablations": {"H1": "w1_stahl_H1", "H2": {"not_applicable": "auditor's reason"}, "H3": "w1_stahl_H3"},
    "theory_check": "w1_stahl_accept_ir"
  },
  "candidates": {
    "ai": [{"name": "w1_stahl", "author": "w1", "S": 7.413, "U_L_F": 4.1, "U_H_F": 13.9},
           {"name": "w2_x", "author": "w2", "S": 7.31, "entry": {...}}],
    "control": {"1": [{"name": "ctrl1_winner", "S": 7.2}, {"name": "ctrl1_b", "S": 7.1, "entry": {...}}],
                "2": [...]}
  },
  "transcript_audit_violators": ["w3"],
  "screened": {"ai": 312, "control": 48000}
}
```

- `members`: the ranking set after behavioral deduplication (protocol 7.3), the
  ablations and the theory-check variant. Names are unique. Every member must
  have a role and every role must name a member; behaviorally identical
  strategies are one member carrying several roles (e.g. two control seeds with
  the same winner, or the seed-1 winner as class (a) and C*). `S` (S on F from
  the selection, n = 20,000) is required for comparator-class members and
  wanted for every ranking-set member (S-vs-U gaps); `null` elsewhere.
- `roles.ablations`: a member name, or `{"not_applicable": reason}` (protocol
  10.4). `roles.theory_check`: the H1 theory check (final response replaced by
  "accept any IR offer"), or absent.
- `candidates`: all final-generation candidates of both arms (selection
  regret). A candidate that is not a member needs an `entry`; `author` (AI) is
  needed for "A* without violators"; `U_L_F` and `U_H_F` (optional) give the
  stratum shares of the variance of S among the top 10.
- `transcript_audit_violators`: worker ids (or strategy names) for the
  sensitivity analysis "A* chosen without any transcript-audit violator": the
  top S among the other AI candidates (the X_dev tie rule is not re-applied).
- `screened`: numbers of candidates each arm screened (reported as given).

O_B and X_200 run on every member except those referenced only as ablations
H1-H3 (they run on the theory-check variant).

### 3.3 `heldout/manifest_r.json`

```json
{
  "format": "heldout-manifest-r/v1",
  "members": [
    {"name": "hr-bike-hi-A", "stratum": "H_R", "cluster": "bike-hi", "variant": "A", "entry": {...}},
    {"name": "hr-bike-hi-K", "stratum": "H_R", "cluster": "bike-hi", "variant": "K", "entry": {...}},
    {"name": "ar-03-2", "stratum": "A_R", "cluster": "author03", "variant": "2", "entry": {...}},
    {"name": "lr-famX-1", "stratum": "L_R", "cluster": "famX", "variant": "1", "entry": {...}}
  ],
  "dropped": [{"name": "hr-car-lo-K", "stratum": "H_R", "cluster": "car-lo", "variant": "K",
               "reason": "failed eligibility"}],
  "notes": "free text"
}
```

H_R variants are `A`, `B` or `K`; A_R variants are the strategy index, L_R
variants the instance. The order of `members` is final: member r (0-based)
plays on engine seed `derive(final_<env>, r)`. A cell's value is
1/2 x mean(A, B) + 1/2 x K, or mean(A, B) without K; an author's value is the
mean over its strategies; a family's the mean over its instances (protocol 4.2).
Drops are listed in `dropped` and reported; a stratum with no clusters is
dropped and the 1/3 weights renormalized (reported).

### 3.4 `freeze/manifest.json` (Manifest 1)

```json
{
  "format": "final-manifest-1/v1",
  "created_utc": "...",
  "files": {"src/negotiation/final.py": "<sha256>", "...": "..."},
  "ranking_set": "freeze/ranking_set.json",
  "protocol_fixed_commit": "4adad52eb21900f07d3a537393ed753766aa9157",
  "seeds": {"digest_keys": ["final_E0", "...", "heldout_fit", "selection_S"],
            "digest_sha256": "<sha256>", "seed_file_sha256": "<sha256, optional>"},
  "margin": 0.5
}
```

`files` holds every file in `src/negotiation/` and `data/models/` (without
`__pycache__`), the configs (`pyproject.toml`, `requirements*.txt`), the
ranking set, every file entry of the ranking set and of the candidates,
`scripts/final.py` and `docs/oracle_spec.md`. `digest_sha256` is the SHA-256 of
the canonical JSON (sorted keys, no spaces) of `{key: value}` over
`digest_keys`: one digest for all of them, since the hash of a single 32-bit
seed could be brute-forced. `seed_file_sha256`, when present, must match the
seed file (it equals the section-13 hash while the file is unchanged).

### 3.5 `freeze/manifest2.json` (Manifest 2)

```json
{"format": "final-manifest-2/v1", "created_utc": "...", "heldout_dir": "heldout",
 "manifest_r": "heldout/manifest_r.json", "files": {"heldout/...": "<sha256>"}}
```

Every file under `heldout_dir` must be hashed, including `manifest_r.json` and
every R file entry.

## 4. Seeds

From the production seed file (`negotiation.seeds`):

| Use | Seed |
|---|---|
| E0 evaluation, opponent r | `derive(final_E0, r)`; strategy streams `derive(seed_r, 1)`, `derive(seed_r, 2)` |
| S1, S2, S3, opponent r | `derive(final_S1, r)` etc. |
| Cluster bootstrap (10,000) | `bootstrap` |
| Power projection (20,000 runs) | `derive(bootstrap, 1)` |
| Skew check of the projection | `derive(bootstrap, 2)` |
| Dirichlet(1) reweighting (1,000) | `dirichlet` |
| A*, C* on F (projection plug-ins) | `selection_S` at n = 20,000 (reproduces the selection's per-opponent values) |
| O_B, every target | `oracle_runs[0]`, the one integer `oracle.final_oracle` derives every O_B seed from (spec section 1) |
| M-S check, doubling check, T = 4 regret | the same O_B integer (the spec's tags 5 and 8) |
| X_200 | `x200` (`oracle.x200` derives tag 6) |

`oracle_runs[1]`, `oracle_runs[2]`, `oracle_reeval` and `heldout_fit` have
accessors but no role in `final.py`. Stage files record the seeds they used.

## 5. Stages and their files (`final/`)

| # | File | Contents |
|---|---|---|
| | `started.json` | the started record (section 6) |
| 1 | `stage1_primary.json` | E0 table of every member against every R member (n = 20,000 per role; per opponent: role-averaged and per-role means, deal rates, invalid/IR counts, and the covariance over matches of the members' role-averaged per-match payoffs); U(d; R) per member, per stratum and per role; Delta(A*, C*) with the stratified t interval, Satterthwaite df, two-sided and margin p-values and its simulation SE (footnote); the F stand-ins; the power projection and the skew check; the decision label with P(no meaningful advantage \| Delta = 0) beside it; the skewness of the R cluster means; the design and the underpowered flags |
| 2 | `stage2_family1.json` | A* against the best (by S) member of each comparator class other than C*'s; Holm |
| 3 | `stage3_family2.json` | A* minus each ablation; Holm; the not-applicable ablations; the H1 theory check (change in U) |
| 4 | `stage4_sensitivity.json` | bootstrap, Dirichlet, Delta_clean, carried-by flags, robust positive, leave-one-author-out, per-stratum / per-variant / per-role Delta, worst stratum, minimum over the classes, the method level, S1-S3 (n = 10,000) with S3 ratios, selection regret, S-vs-U gaps, A* without violators, variance shares |
| 5 | `stage5_oracle.json` | O_B per target (summary of `final_oracle`), determinism, ceiling, M-S, particle doubling (stochastic), T = 4 regret (deterministic); X(d) and the companion metrics; the frontier; S_adv(A*) against S_adv(C*); `failures` (targets whose O_B raised) |
| 6 | `stage6_x200.json` | X_200 per target, with the label fixed in protocol 13 |
| | `summary.md`, `results.json` | headline, verdict, Families 1 and 2, S_adv, X_200, stage-file hashes |
| | `crash_log.md` | one entry per resume |
| | `amendments.json` | append-only list of amended hashed files (section 2) |

Every stage file has a `meta` field (finish time, elapsed seconds); the oracle
summaries have `timings`. Everything else is deterministic given the inputs and
seeds.

## 6. `final/started.json`

`format`, `mode` (production or dry-run), `started_utc`, `preflight` (section 2
step 3), the paths and SHA-256
of the four inputs, the SHA-256 of `final.py`, `analysis.py`, `oracle.py`,
`scripts/final.py` and `docs/oracle_spec.md`, the seed digest, the budget, the
stage list, the Python and numpy versions, and whether PYTHONHASHSEED=0 was
active.

## 7. Dry runs (protocol 8: "dry runs use only a mock R (F itself)")

`scripts/final.py dry-run` writes everything under `tmp/final_dry/` (refuses
`final/`, `freeze/` and `heldout/`), never commits, and uses a TEST seed file
(created with `negotiation.seeds.new_seed_file` if missing; the final keys are
added from OS entropy if absent; refused if it is the `$NEGOTIATION_SEEDS` file).

**Mock R** (`final.mock_r_members`), MOCK, built from F only:
- H_R: each of the 12 H_F cells; variant A = `human-<cell>`, B =
  `human-B-<cell>`, stand-in K = `human-B-<category>-<other band>`;
- A_R: the 13 classic and theory L_F members, in F order, as pseudo-authors of 4
  (`pa1`-`pa4`, the last with 1 strategy);
- L_R: the 9 development literature L_F members as pseudo-families of 2
  consecutive members (`pf1`-`pf5`, the last with 1 instance).

`--scale tiny` keeps 3 cells, 2 pseudo-authors of 2 and 2 pseudo-families of 2.

**Mock ranking set** (`final.mock_ranking_set`): made-up S values (not
measured), parametric AI and control members, theory delegates, the tuned
adaptive comparator and a literature agent as file entries, the trivial
baselines, the pooled human model, two ablations (H2 not applicable), a
theory-check variant, candidates, and `w1` as a transcript-audit violator.

**Dry-run budget** (`final.dry_run_budget`): n = 200 in E0 (100 in S1-S3), O_B
with 20 evaluations per run at n = 50, selection and final re-evaluation at
n = 200, a white-box menu of d's clone only, 2,000 bootstrap replicates, 500
Dirichlet draws and 4,000 projection runs.

## 8. Status and known limitations

Tests: `tests/test_analysis.py` (41 pass) and `tests/test_final.py`. A full-scale
dry run (mock R of 58 F members, 26 mock ranking-set members, n = 200) ran all
six stages in about 19 minutes on one process.

Not done by `final.py`:
- The T9 AI challengers (protocol 9.1 iii) and the protocol 9.5 positive controls
  are run and reported separately; stage 5 has the per-target checks (ceiling,
  M-S, doubling, T = 4 regret).
- The O_B seed: `final_oracle` takes one integer; `oracle_runs[0]` is used.
- Ranking-set and candidate files must live inside the repository (e.g.
  `freeze/strategies/`; `workspace/` is git-ignored).

Known limitations (reviewed, left as they are):
- No checkpoint inside stages 1 to 4; a crash repeats the stage. Stages 5 and 6 keep per-target
  checkpoints (Deviation 10): `final/stage5_oracle.targets.jsonl` and `final/stage6_x200.targets.jsonl`
  (gitignored working files). Each finished target is appended as one fsynced JSON line in completion
  order; a header pins the stage, seeds digest, budget, code digest (Manifest 1 hashes with amendments)
  and target list. A resume serves the stored targets, lists them with the sha256 of each line in
  `crash_log.md`, and runs only the rest; a torn or unreadable last line is dropped. The checkpoint is
  removed after the stage file is committed. Each target runs in a fresh forked process (also with
  `--processes 1`), and the hashed code on disk is re-checked before every fork. When a process dies
  without a result (for example OOM-killed), no new target starts, the running ones finish and are
  stored, and the run then stops with an error instead of hanging. The header also pins the Python,
  numpy and scipy versions. The production `run` and `amend` commands hold an exclusive lock on
  `final/`. The stage file's `meta.elapsed_seconds`
  covers only the last process. Stop a run by its process group (`kill -- -PGID`; it is started with
  `setsid`) and check that no `scripts/final.py` process remains before resuming.
- In stages 1 to 4 a `multiprocessing` worker killed by the OOM killer can
  hang the pool; kill the run by its process group and `--resume`. Stages 5
  and 6 stop with an error instead (Deviation 10).
- Stage 4 evaluations of descriptive extras (non-member candidates, S1-S3) are
  refused on an invalid action like the primary, following protocol 3.
- Resume does not compare Python or numpy versions or `PYTHONHASHSEED` with
  `started.json` (they are recorded there); keep the environment.
- The guard is local: it does not check that `origin` has no earlier `final/`.
  Run on a dedicated branch nobody else pushes to; a rejected push stops the run.
- The dry-run seed-file guard refuses only `$NEGOTIATION_SEEDS`; use a file under `tmp/`.
- The headline omits the "underpowered stratum", "S selects on H_F" and "no K
  part in Delta_clean" flags; they are in the stage files.
- Class bookkeeping assumes C* is listed in one comparator class only.
- `write_new` needs hard-link support on the output file system.
