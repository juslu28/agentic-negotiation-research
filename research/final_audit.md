# Final audit of the one-time final evaluation

Coordinator's record of how the guarded final evaluation (`scripts/final.py run`, protocol section 8 step 8)
was run. It lists every incident, every change made after the start, and every check behind the published
numbers. Times are UTC on 2026-12-01 unless stated otherwise.

**Status: complete.** The run finished at 15:48:43 UTC on 2026-12-02, with `final/results.json` written, and
the deliverables were fact-checked against the committed `final/` (section 5).

## 1. Timeline of the guarded run

| Time | Event | Commit |
|---|---|---|
| 05:36:50 | Production run launched (`final/started.json`, mode `production`, seeds digest `a01cef0ee3634f76...`, Python 3.13.18, numpy 2.5.3). Both manifests were verified, and a pre-flight screen of every ranking-set member against every R member in E0 and S1–S3 passed before the marker was written. | 08a8367 (05:38:06) |
| 05:49:39 | Stage 1 (primary) complete. | 841c2db |
| 05:49:41 | Stage 2 (Family 1) complete. | 7be9cb7 |
| 05:49:43 | Stage 3 (Family 2) complete. | e3d3caf |
| 06:38:31 | Stage 4 (sensitivity) complete. | 6651983 |
| ~07:37 | Incident 1: a stage 5 pool worker was OOM-killed (section 2). | |
| 07:43:35 | Resume 1 at stage 5, `--processes 3`. | b24e6f2 |
| 09:32 | A* finished stage 5 in 6,543 s (logged, S_adv 3.001; not stored). | |
| before 12:14; before 14:41 | Incidents 2 and 3: container restarts killed the run (section 2). | |
| 15:34:55 | Amendment of `src/negotiation/final.py` recorded (Deviation 10). | f710213 |
| 15:35:04 | Resume 2 at stage 5 with `--deviation "Deviation 10"`, `--processes 3`. | 13a9ba1 |
| 20:17:50 | Incident 4: the process of one stage 5 target was OOM-killed; the run began to drain (section 2). | |
| between 22:31 and 00:14 (Dec 2) | Incident 5: the container was reclaimed while the coordinating session was idle; the run was killed with w1:w1_stahl_g4 in flight (section 2). | |
| 00:17:50 (Dec 2) | Resume 3 at stage 5, `--processes 1`. | 7065a11 |
| about 01:45 (Dec 2) | Incident 6: the container was reclaimed again; the run was killed with w1:w1_stahl_g4 in flight (section 2). | |
| 02:22:51 (Dec 2) | Resume 4 at stage 5, `--processes 1`. | d62a4fd |
| between 07:04 and 09:14 (Dec 2) | Incident 7: the container was reclaimed while the coordinating session was blocked on a pending tool approval; the run was killed with w1:w1_stahl_g4 in flight (section 2). | |
| 09:15:18 (Dec 2) | Resume 5 at stage 5, `--processes 1`. | deb49fe |
| 15:46:02 (Dec 2) | Stage 5 (oracle) complete: 23,442.8 s in resume 5 (w1:w1_stahl_g4 21,881 s, human-pooled-A 1,560 s). | d972fdf |
| 15:48:40 (Dec 2) | Stage 6 (X_200) complete (158.5 s). | 6db2311 |
| 15:48:43 (Dec 2) | `results.json` and `summary.md` written; the run exited with status 0. | 477f777 |

The resume records are in `final/crash_log.md`, and the amendment chain is in `final/amendments.json`. At
each start and resume the program verified Manifest 1 (65 files; at resume 2 with the one amended hash) and
Manifest 2 (77 files). It also required the same seeds digest and budget, and loaded completed stages from
their files without recomputing them.

## 2. Incidents

1. **Out of memory (about 07:37).**
   - What happened: the memory cgroup of the session (limit 14.3 GB) OOM-killed one of the four stage 5
     `multiprocessing.Pool` workers (5.5 GB resident; another worker had peaked at 7.8 GB).
     `multiprocessing.Pool` never reschedules a lost task, so the stage would have waited forever. No stage 5
     output had been produced.
   - Response: the run was stopped at 07:43 and resumed with `--processes 3`. A 12 GB swap file
     (`/var/swapfile_oracle`, outside the repository) was added as a memory safety net.
   - Erratum: the resume reason in `crash_log.md` says "stopped at 07:5x UTC". That is a typo for 07:43 UTC,
     and the file is left unedited.
2. **Container restarts (incidents 2 and 3).**
   - What happened: the cloud container was restarted twice, at an unknown time between 09:32 and 12:14,
     and again shortly before 14:41. Each restart killed every process, including the run; the files on
     disk survived.
   - Loss: only A* had finished stage 5 (logged at 09:32: S_adv 3.001, 6,543 s). That result existed
     only in the log, so several hours of compute were lost.
3. **Coordinator saw one stage 5 value before a code change.** The coordinator read A*'s logged S_adv (3.001)
   before writing Deviation 10. Deviation 10 changes no computation (section 3), so it cannot depend on that
   value. As a pre-specified go/no-go check, the recomputed A* value had to equal 3.001. Outcome: **passed**. The
   recomputation after resume 2 logged S_adv 3.001 (4,763 s), equal to the pre-restart value at the log's
   precision of three decimals.
4. **Out of memory during resume 2 (20:17:50).**
   - What happened: three targets were running (w1:w1_stahl_g4, human-pooled-A and lit_optimal_stopping) when
     the memory cgroup (limit 14.3 GB) OOM-killed the process of human-pooled-A (kernel log: "Memory cgroup out
     of memory: Killed process 14086 (python3) ... anon-rss:8523284kB"). Its result had not been stored.
   - Response, as Deviation 10 specifies: no new target started, and the targets still running were allowed to
     finish and were stored (lit_optimal_stopping at 21:24; w1:w1_stahl_g4 was still running at 22:30, inside its
     T = 4 regret check). The run would then have stopped with an error, and a coordinator script outside the
     repository (`.coordinator/auto_resume.sh`) was set to resume it once with `--processes 2`. Incident 5
     killed both before that happened.
   - Loss: only the compute already spent on human-pooled-A.
5. **Container reclaimed while the session was idle (between 22:31 on Dec 1 and 00:14 on Dec 2).**
   - What happened: the cloud container was reclaimed at an unknown time in this window, while the
     coordinating session had no turn and no background task running. The restart killed every process: the
     draining run, with w1:w1_stahl_g4 in flight, and the auto-resume script. w1 had run for about 7 h and
     was in its last T = 4 regret check (a non-pausing `py-spy dump` at 22:25). Its result had not been stored.
   - Response: resume 3 at 00:17:50 on Dec 2 with `--processes 1`, so that the two remaining targets run one at
     a time. 22 targets were served from the checkpoint.
   - Loss: about 7 h of compute on w1.
6. **Container reclaimed again (about 01:45 on Dec 2).**
   - What happened: the coordinating session's worker process restarted at about 00:18, and the session then
     had no activity. Its background task was killed at 01:45:07, the probable time of the reclaim, and the run
     resumed at 00:17 was killed with w1 in flight.
   - Response: resume 4 at 02:22:51 with `--processes 1`. From then on the coordinator keeps a background task
     that wakes the session at least every 40 minutes. The evidence: each of the four restarts (incidents 2, 3,
     5 and 6) fell inside a period of 87 minutes or more without session activity. The run survived from 15:35
     to 22:31 on Dec 1, when the session had activity at least every 55 minutes, and the container also survived
     one earlier 72-minute gap.
   - Loss: about 1.5 h of compute on w1.
7. **Container reclaimed while the session was blocked (between 07:04 and 09:14 on Dec 2).**
   - What happened: at about 06:24 the coordinator called a tool that needs the owner's approval, and the
     session waited on that approval. The keep-alive task ended at 07:04, as scheduled, but could not be
     re-armed while the turn was blocked. The container was then reclaimed at an unknown time before 09:14.
     The restart killed resume 4, with w1:w1_stahl_g4 in flight for about 4.7 h; a non-pausing stack dump at
     04:24 had shown it in its first T = 4 regret oracle. Its result had not been stored.
   - Response: resume 5 at 09:15:18 with `--processes 1` (deb49fe); 22 targets were served from the checkpoint.
     From then on the coordinator calls no tool that needs an approval while the run works.
   - Loss: about 4.7 h of compute on w1.

## 3. Changes after the start: Deviation 10

Deviation 10 (protocol section 13; `docs/final_evaluation.md` section 9) changed only how stages 5 and 6 are
executed.

- **Process per target.** Every target runs in a fresh forked process. A process that dies without a result
  stops the run with an error instead of hanging it. When that happens, the targets still running are allowed
  to finish and are stored first.
- **Checkpoint.** Each result is appended to `final/stage5_oracle.targets.jsonl` (or the stage 6 file) as soon
  as it finishes, one fsynced line each. The header pins the stage, the seeds digest, the budget, a code
  digest, the Python/numpy/scipy versions and the target list.
- **Resume.** A resume serves the stored targets, and its crash-log entry lists each one with the sha256 of
  its line.
- **Execution order.** A* and C* run first. Results stay in target order.
- **Safeguards.** The hashed code is re-checked before every fork, and `run` and `amend` lock `final/`.

Evidence that no number changed:

- **Dry runs.** Dry runs on the full mock ranking set (24 targets; white-box attacker, T = 4 regret and
  particle doubling on; n = 60; two processes) used the original code and each of the three versions of the
  amended code. All gave stage files 1–6 identical apart from `meta` and timings.
- **Tests.** The tests (31 in `tests/test_final.py`) cover several cases:
  - two crashes and two resumes inside stage 5, with a torn checkpoint line;
  - a killed child, a failing consumer and a code change before a fork;
  - the lock and the loading rules;
  - order and process independence of the O_B and X_200 task results.
- **Reviews.** Two independent reviews (crash safety; equivalence and protocol) found one blocking defect in
  the first version. Results reached the checkpoint in dispatch order, behind the slowest target; this was
  fixed. An adversarial re-review then judged the revision "ok to resume", and its minor findings were
  addressed before the amendment.
- **Go/no-go:** A*'s recomputed S_adv must again be 3.001. Passed: 3.001 at the log's precision.

## 4. Checks before the run

- **Speed recheck:** all 27 ranking-set members pass at the freeze (`research/audits/speed_recheck.md`).
- **Oracle validity:** the oracle validity criteria were re-run before the final evaluation, and none fails
  (`research/audits/oracle_validity_prefinal.md`).
- **R members:** all 92 R members are eligible (`heldout/eligibility.json`) and hashed in Manifest 2
  (`freeze/manifest2.json`). The isolation audit of the 18 held-out authoring agents is clean
  (`research/audits/transcript_audit_heldout.md`; one reported class-U event by a10, a profiling run that
  read no payoffs).
- **T9:** T9 (Deviation 9) was run, evaluated and audited before the final evaluation (`t9/results.json`,
  `research/audits/transcript_audit_t9.md`).

## 5. Checks of the deliverables

- **Fact-check.** An independent fact-check of the paper, overview and website against the committed sources
  ran with five checkers and five adversarial verifiers. It confirmed 60 corrections (32 in the paper, 15 in
  the overview, 13 on the website), all applied, and rejected one claimed defect. The corrections include the
  abstract's missing Δ_clean and power statement (protocol 10.2 and 10.3), several rounding and range errors,
  and wording that overstated certainty.
- **Fresh-clone reproduction** (independent agent, 2026-12-01 at about 16:00–16:35, commit f13b87c, stages 1–4).
  - Clone and install: the HTTPS clone and `pip install -r requirements.txt && pip install -e .` worked.
    `pip install -r requirements-lock.txt` fails only because `pillow==13.0.0.post1` is no longer on the
    package index. The lock is hashed in Manifest 1 and is left as frozen; the README gives the
    workaround (`pillow==13.0.0`).
  - Regenerated outputs: byte-identical to the committed copies. This covers `report/results_tables.md`,
    all eight `app/data/*.json`, `fig_strata.png`, `fig_arena_s.png` and `strategy_descriptions.json`.
    `fig_arena_s.svg` differs only in its embedded date and matplotlib's random element IDs.
  - Hashes: Manifest 2, 77 of 77 match. Manifest 1, 64 of 65 match; the one difference,
    `src/negotiation/final.py`, equals the new hash in `final/amendments.json`. The `started.json` input
    hashes and the stage file hashes recorded in `app/data/final.json` match. The seed digest needs the
    sealed seed file, which is deliberately not in the repository.
  - Defects found:
    - `scripts/final.py verify` does not apply `final/amendments.json`. The hashed `final.py` cannot be
      amended after the run (`amend` refuses once `results.json` exists). A separate script that is not hashed,
      `scripts/verify_final.py`, applies the amendment chain through the frozen verification functions. It
      checks the stage files against `results.json` and reports when the seed digest is not checked. It has
      tests in `tests/test_verify_final.py`. On 2026-12-02 it verified 65 of 65 Manifest 1 files (with the
      amendment) and 77 of 77 Manifest 2 files.
    - Six tests still assumed that the freeze had not happened. They now test the held-out guard against a
      temporary manifest path, so they pass whatever the freeze state.
    - The README's setup instructions and test-time claim were out of date and have been corrected.
  - Tests: 614 of 697 collected passed in the clone, 6 failed (the stale guard tests), 11 were skipped by
    design (raw data absent) and 36 deselected (slow or multi-process). Another 30 were not reached within
    the checker's 10-minute per-file limit.
- **Fact-check of the stage 5 and 6 numbers (2026-12-02, after the run).** Three independent checkers worked
  read-only, each checking the deliverables against the committed `final/`.
  - The first fact-checked the paper's numbers. It made 774 scripted comparisons, covering every cell of the
    stage 5 and 6 tables and 140 prose values, and found 9 defects.
  - The second checked fidelity to the protocol and found 9 defects.
  - The third checked the overview and the website and found 10 defects.
  - The coordinator verified every finding against the code and data before applying it, and all were applied.
    - The most important finding: the X_200 opponent has eight arms. It is a Thompson learner over
      take-it-or-leave-it offers (`docs/oracle_spec.md` §6). The deliverables had described it as five tactics,
      following the pre-specified label "payoff against a uniform mix of 5 tactics". That label is now quoted
      only as a name (D-009).
    - Other corrections: frontier membership rests on point estimates, with exploratory intervals for the
      pairwise level contrasts (D-009); "4.71 to 4.94", where double rounding had given 4.95; the full T = 4
      regret list; the human-pooled-A attacker details; and the Figure C2 labels.
  - An earlier round of three reviewers, on the draft from the checkpoint, had found 24 defects. All were
    verified and applied.
  - Before any number was filled in, the 23 stage 5 targets drafted from the checkpoint were compared with the
    final file field by field: there were 0 differences.

## 6. Results (pointer)

The primary verdict and every confirmatory result come from stages 1–3, which were completed before any
incident and never recomputed. `report/results_tables.md` lists every published number with its source field.
Stage 5 (`final/stage5_oracle.json`) has all 24 targets and no failure. The ceiling check passes for all of
them, and the Myerson-Satterthwaite check applies to none. One target carries an oracle-weakness flag:
human-pooled-A, which is stochastic, is "oracle unconverged (particle doubling)" (S_adv 2.029 against 2.174
with doubled particles, difference 0.145, SE 0.059). Stage 6 (`final/stage6_x200.json`) carries the label
fixed before discovery, "payoff against a uniform mix of 5 tactics". Before the paper was filled in, the
coordinator compared the 23 stage 5 targets drafted from the checkpoint with the final file field by field
and found 0 differences. After the run, `python scripts/verify_final.py --seeds .sealed/seeds.json` verified
Manifest 1 (65 of 65, with the amendment), Manifest 2 (77 of 77) and all 6 stage files against the hashes in
`results.json`.
