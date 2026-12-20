# Progress log

Newest entries first.

> Note (2026-12-20): this is the unedited working log. Names and paper section numbers in each entry are those in use
> when it was written. Current names: "Computer-Tuned Champion" (was Search Champion), "Computer-Tuned Run k" (was
> Search Winner, Seed k); the site page research.html is now study.html. Paper (`report/report_v2.md`) sections
> before revision 3 (2026-12-18) and now: §4.6 -> §4.5; §4.7 -> §4.6; §5.2 Family 1 -> §5.3; §5.3 exploitability -> §5.6; §5.4 10% rule -> §5.7; §5.5 population view -> §5.8; §5.6 by group and role -> §5.4; §5.7 hardest opponents -> §5.9; §5.8 variation across groups -> §5.10; §5.9 transfer and selection in hindsight -> §5.11; §5.10 ablations -> §5.12; §6 discovery -> §5.13 and Appendix D; §7 strategies -> §4.8; §8 deviations -> Appendix A; §9 fair shot -> §6 Discussion; §10 limitations -> §7; §11 comparison with iteration 1 -> Appendix B; §12 future directions -> §8; §13 reproducibility -> "Reproducibility and data availability".

## CURRENT STATE (2026-12-18): PRESENTATION REVISION 3 DONE; THE PROJECT IS COMPLETE

- **Presentation pass (2026-12-20, PR #8 and follow-ups):** README rewritten for visitors; technical reference
  moved to `docs/DEVELOPMENT.md`; `paper/` holds byte-identical copies of `report/report_v2.pdf` and
  `overview_v2.pdf` (copied by `report/build_v2.sh`); on-site paper and overview pages at /paper and /overview.
  Follow-up cleanup: folder guides (`research/README.md`, `iter2/README.md`, `report/README.md`), `CITATION.cff`,
  wording and accuracy fixes in the docs, and dated notes at the top of this log and of
  `research/audits/iter2_factcheck.md`. No experiment was re-run; `final2.py verify` passes.
- **License and authorship (2026-12-20, D-023):** MIT for code, CC BY 4.0 for text and figures; byline
  "Justin Lu"; the paper has a section "Author contributions and use of AI"; citations of working folders
  replaced by `iter2/analysis/league_agent_ledgers.csv` and `final2_run.log`. No experiment was re-run.
- **Revision 3 (2026-12-18, D-022)** answered the owner's notes of 2026-12-17: formal paper, plain overview,
  role-specific HaggleLab (plan in the user's numbers, reasoning, origin of each strategy, ranking on the
  chosen role's numbers), American English, provenance check
  (`research/audits/iter2_provenance_check.md`). No experiment was re-run. Plain names changed:
  "Computer-Tuned Champion" (was Search Champion), "Computer-Tuned Run k".
- **Nothing is running and nothing is scheduled.** Never re-run the guarded final evaluation
  (`iter2/final2/`).
- The section below is the state before revision 3 and still holds for the results, deliverable paths,
  follow-up starting points and tests. The paper's section numbers changed: the former section 9 is now the
  Discussion (section 6), and the deviations are Appendix A.

### State at 2026-12-16 18:45 UTC: merged to main (PRs #4, #5, #6)

- **Final run-through done (18:30 UTC on Dec 16):** four independent audits, fixes and a verification
  (`research/audits/iter2_factcheck.md`, sections "Final run-through" and "Final verification"). No error
  changed a result. It added Deviations 9 and 10 and the tie-rule note in the paper's section 5.9.
  Left for the owner: AI model names remain in the fixed protocol and in two historical research notes;
  CLAUDE.md's "Read first" list does not name the iteration-2 files (this section does).
- **Nothing is running and nothing is scheduled** (the resume-check task is disabled).
- **Site deployment:** Vercel's daily deployment limit refused the production deployment of the final merge
  (PR #5) on Dec 16. The final site was deployed on 2026-12-17 by the merge that added this note.
- Never re-run the guarded final evaluation (`iter2/final2/`). Trigger id of the disabled resume check:
  `trig_01X4ys51GVPA2dFVtPzxUwGR`.
- **Result:** Delta = U(A\*) - U(C\*) = -6.81 share points (95% CI -8.35 to -5.26; margin 3.0):
  "no meaningful advantage (worse)". U: A\* 46.7, C\* 53.5. S_adv: A\* 44.9, C\* 51.2; white-box (reported
  separately, descriptive): A\* 47.1, C\* 35.3 (the ordering reverses). Recommendation for a person under the 10% rule (exploratory): Signal Floor
  (`g02/a4/main2`, tier 2). Reading of the result and the fair-shot limits: D-021, the paper's section 9,
  `iter2/analysis/sense_check.md`.
- **Deliverables:** paper `report/report_v2.md` / `.pdf`; overview `report/overview_v2.md` / `.pdf`
  (`bash report/build_v2.sh`); strategy guide `report/strategies_v2.md`; analysis in `iter2/analysis/`
  (`final_report.md`, `league_report.md`, `sense_check.md`; scripts in `scripts/iter2/`); site in `app/`
  (data: `PYTHONPATH=src python scripts/site/build_hagglelab.py`); audits in `research/audits/`; protocol v2
  section 11 holds Deviations 1 to 10; seeds published (`iter2/freeze/seeds_revealed.json`).
- **Where a follow-up project would start** (the owner decided on 2026-12-16 not to run these now):
  1. "AI design on top of search": show the agents the search winners and their development scores, tell
     them to use `cmaes.py` and `parametric.py`, give each generation real working time (not minutes) and
     more generations, and extend the control by the same number of generations. Score on R2 only as an
     exploratory result (R2 is revealed), or build a fresh held-out pool with
     `scripts/coordinator/iter2_*` for a confirmatory one.
  2. Several league runs, so that run-to-run variance can be estimated.
  3. Selection: the small selection-time attacker search overstated A\*'s robustness (53.8 against the
     oracle's 44.9); use the oracle's budget at selection.
  4. The owner's future directions: breakdown risk and risk resilience, code-reading attackers, detecting
     when no deal is possible, human participants.
- **Tests:** run file by file (the full run exceeds the background time limit). `tests/test_oracle.py` is
  slow (its white-box firewall test runs for more than 20 minutes).
- **Known stale test:** `tests/test_final2.py::test_verify_checks_stage_files` (fixture assumes an unfixed
  protocol).

### Earlier state (2026-12-15 22:00 to 2026-12-16 04:20 UTC): iteration-2 discovery (history, superseded)

Superseded: discovery ended after generation 2 (Deviation 4), the protocol was fixed at 59bcfc2, and the final
evaluation ran once. None of the instructions below is current.

- League generation 0 was launched at 23:20 UTC on Dec 15, stopped by the usage limit at about 23:35, and
  resumed at 03:50 UTC on Dec 16. Agents submit by 06:00 UTC.
  - Clones: `workspace2/a1..a6` (island I = a1, a2, a3; island II = a4, a5, a6).
  - Agent ids: a1 ae2356689ea142732, a2 a148bb45396ab785f, a3 a970e64c51afc0adf, a4 a4a1c130ee0c153be,
    a5 a7bf24731ab5c96d7, a6 a0497f2595828fab7.
  - **Close of generation G**, when all six have replied or the time is up:
    ```
    PYTHONPATH=src python -m negotiation.league --root iter2/league check --gen G --processes 2
    PYTHONPATH=src python -m negotiation.league --root iter2/league close --gen G --seeds-file .sealed/iter2/seeds.json --processes 2
    for a in a1 a2 a3 a4 a5 a6; do PYTHONPATH=src python scripts/coordinator/iter2_make_clone.py sync $a G; done
    ```
    Then commit `iter2/league`, and resume each agent with SendMessage: "Generation G is closed; results are
    in league/gen_<GG>/ of your clone; generation G+1 is open; submit by HH:MM UTC" (about 2 h 15 min later).
  - **Stop:** after 8 completed generations (0 to 7), or at 2026-12-17 09:15 UTC.
- **Control** (after each league close G): run
  `PYTHONPATH=src python -m negotiation.control2 run --seeds .sealed/iter2/seeds.json --seed-key control_seed_K --gen G`
  for K = 1..5, on 2 background processes, from the frozen checkout (do not edit `src/negotiation` during
  discovery). It reads `iter2/league/schedule.json` and the attackers as of close G−1. The pocket search runs
  after discovery.
- **Held-out side:** the authors and the implementer were launched at about 23:05 (see below). The assemble
  command is below. The R2 implementer is done; authors q01, q02, q03, q05 and q08 are done.
- **Status at 2026-12-15 22:00 UTC** (resumed 21:20 on a new model tier; usage is limited, be token-efficient):
  - **Merged into the integration branch:** tactics and pocket, control2 with the parametric E2 path, the
    league engine with a TEMPORARY score2, and protocol v2 v1.0.
  - **Protocol v2:** it passed two review rounds but is NOT yet fixed. Before generation 0:
    1. measure `control2 speed` on the real F2;
    2. record the budget B in its section 13;
    3. write the fixing commit into section 13.
  - **Builders still running.** If one died at a usage limit, resume it with SendMessage: "continue where you
    left off; check git status in your worktree". Their work is on disk in `.claude/worktrees/agent-<id>`:
    - a6869f25b532f776f: theory;
    - a8553f089c7f32caa: the L dev half;
    - a540919db7b2521c4: F2 and the clones;
    - a39bf0d0ab43cff7d: the real score2, the attackers and oracle_lite. When it lands, it replaces the
      TEMPORARY score2; keep the `exclude` argument, the tie rule and `per_attacker[name]["own"]`;
    - a2e93cf4723d735da: HaggleLab;
    - a02ae9c470f7aae59: final2.
  - **Then:**
    1. merge everything, set the league's pool, probes and suite references, and run one mock close on the
       real F2;
    2. compute the held-out C draws with the salt (sealed);
    3. launch generation 0: 6 league agents in two islands, with the brief in `docs/league_agent_brief.md`;
    4. during discovery, run the held-out authors and implementers (sealed prompts in `.sealed/iter2/`).
  - **Held-out side, launched 2026-12-15 about 23:05 UTC:**
    - Ten held-out authors and the literature implementer work in
      `/home/user/iter2_heldout_work/author_q01..q10` and `implementer_L`.
    - Launch text: read PROMPT.md in the sandbox and follow it; the project CLAUDE.md does not apply.
    - Author agent ids, q01 to q10: a6db963f85700e642, ac852efe7eb3cb909, a52b1c2c1474f56fa,
      ae018cebc0956301d, a003b8f647a2a8a81, ae5946926c1bb0473, a48a636342b49f76f, ad5a6efda03229b9a,
      af3526ef52174db97, ab524bfff5bd9c04b. Implementer: a6335c08c8df30746.
    - When all are done, run
      `PYTHONPATH=src python scripts/coordinator/iter2_setup_heldout.py assemble --processes 4`.
      Failing strategies go back to their own author (SendMessage) for repair.
    - Integration owner a540919db7b2521c4 is wiring the league and rehearsing a close.
  - **After a usage limit:** the hourly resume check (trig_01X4ys51GVPA2dFVtPzxUwGR) wakes the session.
    Re-arm the keep-alive, then resume the agents as above. League generations extend by the length of any
    pause.
- **Keep-alive:** a background task wakes the coordinator at least every 40 minutes. Never leave an
  approval-gated tool pending while a long run works.

### Earlier state (iteration 1 complete, 2026-12-02)
#### Iteration 1 final state (2026-12-02 17:15 UTC): PROJECT COMPLETE (merged to main: PR #2, 2c8d2b0)

- **Done:**
  - Final evaluation (results 477f777) and `verify_final.py` passed.
  - Paper and overview final and fact-checked (claude/paper 61beb8d).
  - Website rebuilt and fact-checked (claude/site a69a714).
  - `research/final_audit.md` complete; README updated; D-009 records the readings of the protocol.
- **Merged:** PR #2 merged into main at 2c8d2b0. The fast test suite gave 686 passed and 3 skipped (by design).
  The repository has no CI or Vercel status checks yet.
- **Owner actions:**
  - import the repository in Vercel to publish `app/`;
  - delete the scheduled task "Hourly resume check: negotiation research" (trig_012odnDhaMzPDCerRHMPjaDa) if
    the coordinator's deletion request was not approved.
- **The scheduled check, if it fires:** the project is complete. Do not restart anything.

### Earlier state (2026-12-02 16:00 UTC): final evaluation complete; deliverables being finalized

- **Final evaluation complete.**
  - Stage 5 finished at 15:46:02 (d972fdf), stage 6 at 15:48:40 (6db2311), and `results.json` and `summary.md` at 15:48:43 (477f777); the run exited with status 0.
  - `scripts/verify_final.py --seeds .sealed/seeds.json` passes: Manifest 1 65/65 (with the amendment), Manifest 2 77/77, 6/6 stage files.
  - The 23 stage 5 targets drafted from the checkpoint equal the final file field by field.
- **Key results.**
  - S_adv: A\* 3.001, C\* 2.743, the other control winners 4.711 to 4.945, w1 1.959, w2 1.344, w3 1.316, human-pooled-A 2.613 (oracle unconverged).
  - Frontier: w2, A\*, c2_s2_g04_1, theory_PP.
  - X_200 ("payoff against a uniform mix of 5 tactics"): A\* 4.971, C\* 0.175.
- **In progress** (plan in the scratchpad `final_phase_plan.md`):
  - the paper agent (a54a96e9ce70516b6) fills the last pending slots;
  - the site agent (a5ac88d01793de713) rebuilds `app/data` and runs the site tests and smoke test.
- **Then:** fact-check with three background agents, finish the audit, README, a PR to main (gh api), merge, the final report, and delete the scheduled task (that needs an approval, so do it last).

### Earlier state (2026-12-02 09:20 UTC): final evaluation at stage 5 (22 of 24 targets stored; resume 5 running, --processes 1)

- **Resume 5** started at 09:15:18 (deb49fe) after **incident 7**: the container was reclaimed while the session was blocked on a pending tool approval (a Workflow call), and w1 was lost at about 4.7 h. Expected now: w1 at about 18:45 UTC, then human-pooled-A, stage 6 and results.json at about 20:00.
- **NEVER call a tool that needs an approval while the run works** (Workflow, delete_trigger, AskUserQuestion): the turn blocks, the keep-alive cannot be re-armed and the container is reclaimed. Use background Agent calls for reviews instead.

- **Now:**
  - Stage 5 has 22 of 24 targets stored in `final/stage5_oracle.targets.jsonl`. The A* go/no-go passed (recomputed S_adv 3.001). Left: w1:w1_stahl_g4 (about 9.5 h alone: main O_B about 1.3 h, then two T = 4 regret oracles of about 4.5 h each), then human-pooled-A (OOM-killed in incident 4; 8.5 GB, so it must run alone), then stage 6 with one process.
  - **Resume 4** started at 02:22:51 on Dec 2 (d62a4fd) with `--processes 1`. Expected: w1 at about 12:00 UTC, results.json in the afternoon.
  - **Incidents 5 and 6** (`research/final_audit.md`): the container was reclaimed during idle periods (between 22:31 and 00:14, and at about 01:45), killing the run with w1 in flight twice.
  - **KEEP THE SESSION ACTIVE:** the container is reclaimed after roughly 75–90 min without session activity, even with a background task running. Keep `scratchpad/keepalive.sh 2400` armed in the background (`run_in_background`, timeout 3000000). It exits every 40 min, or on a stored target, a run exit, the stage 5 file or an OOM, so re-arm it at once each time, and after any worker restart. Never leave a tool approval pending while the run works.
  - The results scripts were checked on the dry-run output `tmp/eqf_new3/out`: `report/make_results.py` and `scripts/site/build_data.py` both handle stages 5 and 6.
  - If the run dies: `swapon /var/swapfile_oracle`, then resume by hand with the command below and `--processes 1`.
- **Final run.** Launched at 05:36:50 (`final/started.json`, 08a8367). Stages 1–4 are committed (841c2db, 7be9cb7, e3d3caf, 6651983).
  - Primary: Delta = 0.647 (95% CI 0.19 to 1.10), "Superior". Delta_clean = 0.715 (0.07 to 1.36). Families 1 and 2: every Holm contrast rejected.
  - **Incident 1.** At about 07:37 the memory cgroup (limit 14.3 GB) OOM-killed one of four stage 5 pool workers. `multiprocessing.Pool` never reschedules a lost task, so the run was stopped at 07:43 and resumed with `--processes 3` (b24e6f2). The crash log's "07:5x" is a typo for 07:43. Do not edit `final/`; note it in `research/final_audit.md`.
  - **Incidents 2 and 3.** The container restarted (before 12:14 and again before 14:41), killing the run. Only A* had finished (log at 09:32: S_adv 3.001, 6,543 s), and it was not stored.
  - **Deviation 10** (protocol section 13), in `src/negotiation/final.py`:
    - Each stage 5 and 6 target runs in a fresh forked process. Its result is appended to `final/stage5_oracle.targets.jsonl` (or `stage6_...`) as it finishes, and a resume serves the stored targets.
    - A dead child stops the run at once instead of hanging. A* and C* run first.
    - It is recorded with `scripts/final.py amend` (`final/amendments.json`).
    - **Go/no-go:** A*'s recomputed S_adv must be 3.001.
  - **After any container restart:** run `swapon /var/swapfile_oracle`. The file persists; if it is missing, recreate it with `fallocate -l 12G`, `chmod 600`, `mkswap`, `swapon`.
  - **Resume command** (NEVER start a fresh run). First stop any old run by its process group (`kill -- -PGID`; check that `pgrep -f "scripts/final.py run"` is empty). Then, detached:
    ```
    nohup setsid bash -c 'cd /home/user/agentic-negotiation-research && NEGOTIATION_SEEDS=.sealed/seeds.json PYTHONHASHSEED=0 PYTHONPATH=src python3 scripts/final.py run --resume --deviation "Deviation 10" --reason "..." --processes 3 >> .coordinator/final_run.log 2>&1; echo "exit $?" >> .coordinator/final_run.log' > /dev/null 2>&1 < /dev/null &
    ```
    Use `--processes 2` after another OOM.
  - Log: `.coordinator/final_run.log` ("O_B k/24" lines).
  - Do NOT run git commands in the main checkout while it runs, except right after a stage commit. Edit deliverables in their worktrees (`build/paper`, `build/site`).
  - Durations: stage 1 took 12 min and stage 4 49 min; one heavy O_B target takes about 1.8 h. Stage 5 needs many hours; stage 6 about 0.5–1 h.
  - The paper and site already carry stages 1–4, with stages 5 and 6 marked "pending" (`claude/paper` cc8fb7c, `claude/site` 1dabb72).
- **Done before the run:**
  - R has 92 members, all eligible (`heldout/manifest_r.json`). Manifest 2 is at 48c7f1d.
  - The isolation audit of the 18 R agents is clean (`research/audits/transcript_audit_heldout.md`). The a10 class-U event is reported there.
  - The speed recheck passes for all 27 members (`research/audits/speed_recheck.md`).
  - The oracle validity re-run passes every criterion (`research/audits/oracle_validity_prefinal.md`).
  - T9 is evaluated (`t9/results.json`; Deviation 9; audit in `research/audits/transcript_audit_t9.md`). The best white-box challenger leaves A* 1.33 and C* 3.23 points per game.
- **Next steps:**
  1. When `final/results.json` exists, resume the paper agent (a54a96e9ce70516b6). It runs `report/make_results.py final`, fills section 7 and the overview, and the coordinator writes the `.md` files from the agent's `<<<FILE>>>` reply with `scripts/coordinator/extract_agent_files.py`.
  2. Resume the site agent (a5ac88d01793de713) to rebuild `app/data` with the real `final/`.
  3. Fact-check: an independent agent checks the paper against `final/`.
  4. A fresh-clone reproduction by an independent agent.
  5. `research/final_audit.md`, then README. Run `python scripts/verify_final.py --seeds .sealed/seeds.json` once `results.json` exists: it checks the stage files against it. This post-run verifier, which is not hashed and applies `final/amendments.json`, was added on Dec 2 with `tests/test_verify_final.py`.
  6. Open a PR to main, merge it, delete the scheduled tasks, and send the final report.

### Earlier state (2026-11-30 17:25 UTC)

- **Discovery stopped after generation 4** at the 16:00 UTC deadline. Label: "deadline-stopped (leader unbeaten for 1 generation)". See D-007.
  - Final leader: w4:w4_probe_e (S = 7.702, generation-4 rescore).
  - The final generation's candidates are:
    - w1:w1_stahl_g4 (rescore 7.570);
    - w2:w2_adaptive_g3 (7.494);
    - w3:w3_g4a (7.566) and w3:w3_g3a (7.551);
    - w4:w4_probe_e.
  - The workers sent their final summaries after T5. Their branches `claude/discovery-w1..w4` are fetched and pushed.
  - Deviations 5 (the oracle never-trade fix) and 6 (AI challengers of generations 1–4 not completed) are in protocol section 13.
- **Update at 22:15 UTC:**
  - Control replicates 1, 2, 3 and 5 are complete (committed in 88b489a).
  - Replicate 4 double-charged generation 1 after the fingerprint change and hit BudgetExceeded.
    - Its directory is archived to `.coordinator/control_seed4_archive_20261130`, with ledger hashes in `LEDGER_SHA256`.
    - It is re-running from scratch under the current code (log `.coordinator/control_rep4_clean.log`).
    - Generation 0 must equal the archived generation 0; verify this when it finishes.
  - The code audit is done (`research/audits/code_audit.md`):
    - no firewall breach in any candidate;
    - heavy, permitted fingerprinting of F;
    - no handshakes or copied code;
    - H1 applies only to ProbeE;
    - Stahl takes 0.5–0.9 s per pairing against some opponents, which the official speed check (against boulware) does not test.
  - Oracle tests after Deviation 5: 16 passed (`.coordinator/pytest_oracle_dev5.log`).
  - Oracle validity re-run tooling is committed: `scripts/coordinator/oracle_validity.py OUTDIR`, then `oracle_validity_compare.py research/audits/oracle_validity_prediscovery OUTDIR`. Run it on a free CPU after the control and selection, about 45 minutes with 4 processes.
  - The builders and the code auditor were resumed at 22:03. The builders are still running.
- **Running now:**
  0. **RULE:** change NO file under `src/negotiation/` or `data/models/` while a control process runs. The harness fingerprints the whole package and raises `EngineChanged`. That includes merging `claude/final` or `claude/heldout`.
     - Incident: at 17:06–17:07 the Deviation-5 edit of `oracle.py` crashed replicates 1 and 2 in the middle of generation 3.
     - Replicate 1's partial generation-3 entries carry the old fingerprint (c43a8846).
     - `.coordinator/finish_control.sh` (log `.coordinator/finish_control.log`) waits for the runner, then re-runs replicate 1 with the original `oracle.py` (39cc382, hash 1544aaf4…), so those entries are served and not double-charged. It then restores the fixed oracle and finishes replicate 2.
     - CHECK afterwards that `git diff src/negotiation/oracle.py` is empty.
  1. **Control arm.** `.coordinator/run_control_all.sh` runs in the background, logging to `.coordinator/control_all.log`.
     - Replicates 1–5, G = 5, schedule in `control/schedule.json`. Started at 17:04 UTC.
     - If killed, re-run the same script; completed generations are skipped.
     - Commit `control/seed-k/gen_XX/summary.json` and the state files when done.
  2. **Final-evaluation builder.** Resumed at 17:04 to finish the full suite run and its final report.
  3. **Held-out pool builder.** Started 17:06. Its brief is `.coordinator/briefs/heldout_builder.md`; its worktree is `build/heldout`, branch `claude/heldout`. It builds `scripts/coordinator/setup_heldout.py` (reveal, authors, implementers, hr_fit, collect, audit, manifest2) and the A_R author kit.
  4. **The oracle test file**, re-run after Deviation 5.
- **Next steps, in protocol 8 order:**
  1. When the control finishes, run selection (`negotiation.selection.run_selection`, protocol 7): A*, C*, the ranking set, and the tie rule (O_dev at `tie_break_odev`). Re-run eligibility.
  2. Audits:
     - an independent **code audit** of the final candidates and each worker's best, against the Appendix B checklist;
     - a final **transcript audit** over the whole transcripts.
  3. Two independent **reviews of `claude/final`** (statistics; guard and code). Then merge `claude/final` and `claude/heldout` into the integration branch.
  4. Re-run the **oracle validity checks** (9.5) against `docs/oracle_spec.md` section 9.1. This needs a small script. Also the speed recheck on an unloaded machine (25% tolerance) and the power projection.
  5. **Manifest 1** (`freeze/manifest.json`): ranking-set files copied to `freeze/strategies/`, everything else per protocol 8 step 4.
  6. **Ablation auditor** (T8): implements H1–H3 for A*. Add its files to Manifest 1.
  7. **Reveal and generate R** with `setup_heldout.py`: 10 A_R authors and 8 L_R implementers as fresh isolated agents, plus the H_R fits. Then eligibility and repair, the isolation audit, and **Manifest 2**.
  8. **Final evaluation**, once: `scripts/final.py` (guarded, staged, committed and pushed per stage). Then the T9 AI challengers against A* and C*.
  9. **Deliverables:** website, paper and PDF, overview PDF, README, fact-check, final audit.
- **Wake-ups:** 22:02 UTC reset, then every 5 hours; the hourly check runs at :14.

### Earlier state (2026-11-30 13:52 UTC): generation 5 open

- **Generation 4 closed at 13:49 UTC** (all four workers submitted by 13:16; 5 strategies, all eligible). **Five generations (0–4) are now complete, so the run is not "truncated".**
  - Arena S: w4_probe_e 7.348, w1_stahl_g4 7.205, w3_g4a 7.193, w3_g3a 7.177, w2_adaptive_g3 7.135. w2 resubmitted unchanged.
  - **Leader** (rescore at n = 20,000): **w4:w4_probe_e**, S = 7.702. w1 is −0.132, w3_g4a −0.136, w2 −0.208.
  - **Beaten: no** (+0.095 against delta 0.100). The unbeaten count is 1.
  - O_dev: U(leader; c*) = 2.92, U(c*; leader) = 9.75, X_dev = 4.78. `odev_g04` is registered for generation 5.
  - Audit: `research/audits/transcript_audit_gen_04.md`, clean.
- **Generation 5 opened at 13:50 UTC** and closes at 16:00 UTC.
  - It counts only if all four workers submit before 16:00. Then close it, and G = 6.
  - The 16:01 wake-up sends T5. Label: "deadline-stopped (leader unbeaten for k generations)".
  - c04 (T7 white-box against ProbeE) is prepared; its launch is deferred.

- **Generation 3 closed at 13:03 UTC** (all four workers submitted; 5 strategies, all eligible).
  - **Leader** (rescore at n = 20,000): **w4:w4_probe_d**, S = 7.458. w1 is −0.056, w3_g3a −0.070, w2 −0.104.
  - **Beaten: yes.** It is +0.121 over ProbeC, so the unbeaten count stays 0. Generation 3 is the first counted generation.
  - The challenger `ai_c00:c00_hydra` exceeds the leader by 0.235 on the rescore. This is reported; it never resets the count.
  - O_dev: U(leader; c*) = 2.98, U(c*; leader) = 9.91, X_dev = 4.48.
  - Audit: `research/audits/transcript_audit_gen_03.md`, clean.
- **Generation 4 opened at 13:04 UTC.** Its close is 16:00 UTC, the discovery deadline.
  - If all four workers submit before 16:00, close it with `run_generation.py --gen 4`. Then G = 5 (generations 0–4), and the label is not "truncated".
  - Otherwise discovery stops after generation 3 (G = 4, "truncated").
  - The 16:01 wake-up handles both cases and sends T5.
  - Registered challenger: `odev_g03`.
  - c03 (T6 black-box against ProbeD) is prepared in `workspace/challengers/gen_03`; its launch is deferred.
- **AI challengers to launch or resume after discovery** (for the record; their results are descriptive):
  - c01: paused mid-work;
  - c02: T7 against ProbeC, prepared;
  - c03: T6 against ProbeD, prepared.

### Earlier state (2026-11-30 12:05 UTC): generation 3 open

- **Generation 2 closed at 07:53 UTC** (all four workers submitted; 5 strategies, all eligible, plus odev_g01).
  - Arena S: w4_probe_c 7.608, w3_g2a 7.598, w2_adaptive_g2 7.578, w1_stahl_g2 7.574, w3_g1a 7.423.
  - **Leader** (rescore at n = 20,000): **w4:w4_probe_c**, S = 7.537. w1 is −0.003, w2 −0.013, w3 −0.027.
  - **Beaten: no.** The best new margin over the previous leader is 0.030, against delta_beat 0.100. Generation 2 does not count toward the stopping rule, which counts from generation 3.
  - O_dev on ProbeC: U(leader; c*) = 2.03, U(c*; leader) = 11.46, X_dev = 5.51.
  - Audit: `research/audits/transcript_audit_gen_02.md`, clean.
- **Generation 3 opened at 07:53 UTC.**
  - The usage limit hit at 07:54. T4 went out at 12:02, and the close is at 15:01 UTC.
  - Registered challengers for its arena:
    - `odev_g02`;
    - `ai_c00:c00_breaker` (c00's exploiter of Stahl; 8.72 per role against it);
    - `ai_c00:c00_hydra` (white-box: Stahl's planner plus exact copies of eight F agents' rules; c00 reports S = 8.18 on seed 2026).
    - All passed production eligibility.
  - Wake-ups: T3 at 14:31, deadline close at 15:02, discovery deadline at 16:01, usage reset at 17:02, plus hourly checks at :14.
  - **If the usage limit stops the workers before they submit, generation 3 cannot complete before 16:00.** Discovery then stops after generation 2: G = 3, labelled "truncated".
- **AI challengers:**
  - c00 is done (report in the discovery log).
  - c01 (generation 1, black-box, against w2_adaptive_g1) was cut by the limit at 07:56. It is paused.
  - c02 (generation 2, T7 white-box, against w4_probe_c) is set up in `workspace/challengers/gen_02` with harness id c02. Its prompt is in `.coordinator/challenger_prompt_gen_02.txt`. It has NOT been launched; launch it when the workers are idle.
- **Control arm, generations 0–2:**
  - Running since 12:03 UTC, in the background at nice 19, with 4 lineages per replicate, replicates 1 to 5 in sequence. Log: `.coordinator/control_g0-2.log`.
  - Schedule: `control/schedule_g0-2.json`, per lineage 42.95M, 13.05M and 25.76M games. These are final and computed by `control.ai_budget_schedule`.
  - Running these generations during discovery changes nothing: their schedules are final, and the runs are deterministic given the seeds.
  - If generation 3 completes, run each replicate's generation 3 afterwards with the 4-entry schedule (`--run-to 4`).
- **The final-evaluation builder** is paused at its checkpoint (07:33 UTC; worktree `build/final`, branch `claude/final` at 8033c28, not merged). Resume it after discovery with SendMessage.
  - Done:
    - `src/negotiation/analysis.py` (section 10);
    - `src/negotiation/final.py` and `scripts/final.py` (manifests, started guard, six stages, `--resume`, dry run);
    - seed accessors;
    - `docs/final_evaluation.md`;
    - tests (`test_analysis` 41/41, `test_final` 18/18);
    - the power projection reproduces the section 12 table;
    - a full-scale mock-R dry run completed all six stages in 18 min 42 s.
  - Remaining: the full `not slow` suite run, then two independent reviews (statistics; guard and code), then merge before Manifest 1.
  - Coordinator decisions:
    1. The FIXED oracle crashes on the never-trade delegate, which is in the ranking set: `KeyError('comp_kind')` at `oracle.py:906`. Patch it as a labelled deviation before Manifest 1, then re-run the section 9.5 checks. `final.py` already records a failing target as oracle weakness.
    2. `final_oracle` takes one seed, and `oracle_runs[0]` is used. `oracle_runs[1:]` and `oracle_reeval` are unused; document this.
    3. Re-run the section 9.5 positive controls before the final run.
    4. Copy the ranking-set files into `freeze/strategies/`.
    5. Every ranking-set member needs an S value from selection.
- **Quota plan:** while a generation is open, only the four workers run. Windows last 49–70 minutes.
- **Discovery deadline: 2026-11-30 16:00 UTC** (protocol 6.6). The last completed generation counts.

### Generation 1 details (state at 22:10 UTC, still valid)

- **Generation 0 closed at 21:57 UTC** (all four workers submitted; 5
  strategies, all eligible).
  - Leader by the protocol-6.5 rescore (n = 20,000): **w1:w1_stahl**,
    S = 7.413. Runner-up w2:w2_adaptive_g0 is 0.099 lower (paired SE 0.013).
  - Arena S (n = 5,000): 7.36, 7.27, 7.17, 7.09, 7.05.
  - O_dev against the leader: U(leader; c*) = 3.02, U(c*; leader) = 9.35,
    X_dev = 4.39. The role-split challenger `odev_g00` is registered for
    generation 1 (`.coordinator/registry/challengers_gen_01.json`).
  - Public files: `arena/ai/gen_00/` and `.published/arena/ai/gen_00/`.
- **Deviations 3 and 4** (protocol section 13):
  - Deviation 3: shared-scratch isolation. A sentence was added to T2 and
    T6/T7, plus the main-CLAUDE.md sentence and a challenger CLAUDE.md.
  - Deviation 4: protocol-6.5 leader rescore (`leader_rescore.py`) and O_dev
    role-split registration (`odev_register.py`). Both are wired into
    `run_generation.py`.
  - The generation-0 transcript audit is in
    `research/audits/transcript_audit_gen_00.md`: no H/P/U hits, and one
    benign scratch collision.
- **Generation 1 opened at 22:02 UTC.** T2 went to w1–w4 and is logged in
  `research/discovery_messages.md`. It closes when all four submit, or at
  01:02 UTC (extend by any usage-limit pause).
- **Generation-0 AI challenger** (T7 white-box) was launched at 22:04 UTC in
  `workspace/challengers/gen_00` (harness id c00, 30M games). Its agent ID is
  in `.coordinator/agents.json`.
  - When it reports: check each file in `submit/` with the firewall at
    production settings (n = 2,000, speed 0.5 s at n = 10,000).
  - Add the passing files to `.coordinator/registry/challengers_gen_GG.json`
    for the next arena that closes after it finishes, as kind "file" with
    `challenger: true` and `candidate: false`.
  - Run the transcript audit.
- **Worker budgets used** (ledgers, 22:10 UTC): w1 2.4M, w2 5.8M, w3 43.0M,
  w4 3.2M of 100M each.
- **Running in parallel (not visible to workers):**
  - **Final-evaluation builder** (background agent, started 22:06 UTC; brief
    in `.coordinator/briefs/final_builder.md`):
    - worktree `build/final` (gitignored), branch `claude/final`;
    - builds `src/negotiation/analysis.py` (section 10), `final.py` plus
      `scripts/final.py` (the guard and crash rule), the seed accessors and
      tests;
    - next: two independent reviews (statistics; guard and code), then merge
      before the freeze;
    - after a usage limit, resume it with SendMessage "continue".
  - **Comparator tuning** of (b) static and (c) adaptive, started 22:08 UTC
    with `python -m negotiation.tuning --family {static,adaptive} --root tuning --processes 1 --nice 19`
    (logs in `.coordinator/tuning_*.log`):
    - after a container reset, re-run the same command; the ledger serves
      repeats;
    - output: `tuning/<family>/best.json`.
  - **Still to build, in the 02:00 UTC window:** the A_R author base. This is a
    sanitized mini-package: core, strategy_utils, the 9 baselines, and a
    harness with a baselines-only pool and a 2M budget (needs a pool id in
    `harness.resolve_pool`). Also the L_R implementer setup, the H_R fit
    runner and `heldout/manifest_r.json` (protocol 4.2, section 8 step 6).
- **Closing generation G:**
  0. If an AI challenger has finished since the last close:
     `python scripts/coordinator/register_ai_challenger.py --gen <its gen> --into G`.
     This runs the production eligibility check on its `submit/` files and
     adds the passing ones to `challengers_gen_GG.json`.
  1. `NEGOTIATION_SEEDS=.sealed/seeds.json python scripts/coordinator/run_generation.py --gen G --reason "..."`.
     This runs the eligibility checks, the arena, the leader rescore and
     O_dev, then publishes and commits.
  2. `python scripts/coordinator/audit_transcripts.py --gen G`. Review the
     hits and write `research/audits/transcript_audit_gen_GG.md`.
  3. `python scripts/coordinator/render_t2.py --gen G --reason "..." --close "<open + 3h>"`,
     then SendMessage the text of `.coordinator/T2_gen_GG.txt` unchanged to
     w1–w4.
  4. `python scripts/coordinator/setup_challenger.py --gen G` (T6 on odd G,
     T7 on even G), then launch a fresh background agent with
     `.coordinator/challenger_prompt_gen_GG.txt` verbatim.
- **Usage limits:** the next wake-up is set for 02:02 UTC, plus an hourly
  check at :14. After a limit, resume the workers with T4 and extend the
  close by the pause. Resume the challenger with "continue".

## Earlier state (2026-11-29 21:05 UTC): DISCOVERY GENERATION 0 OPEN (closes by 23:40 UTC)

- **Protocol v1.0 is FIXED** at commit 4adad52. Deviation 1 (wording only) is
  logged in its section 13. The pre-discovery manifest is
  `research/prediscovery_manifest.json`.
- **Discovery workers w1–w4** were launched at 16:53 UTC with the verbatim T1
  message (logged in `research/discovery_messages.md`).
  - Clones: `workspace/wN`, no remote. The coordinator fetches them.
    They moved there at 21:05 UTC (Deviation 2): writes under `.claude/`
    need permission prompts.
  - Agent IDs and transcript paths: `.coordinator/agents.json` (private).
  - Generation 0 closes when all four submit, or at 23:40 UTC (the clock
    was extended for the usage-limit pause from 17:20 to 21:00 UTC).
- **Still building:** the oracle builder (`.claude/worktrees/oracle`,
  `claude/oracle`). The oracle must be merged, and its hash recorded in
  protocol section 13, BEFORE generation-0 results exist.
- **Closing a generation:**
  1. `NEGOTIATION_SEEDS=.sealed/seeds.json python scripts/coordinator/run_generation.py --gen G`
  2. Send T2 (`research/discovery_templates.md`) to each worker with
     SendMessage, and log it verbatim in `research/discovery_messages.md`.
  3. Launch the AI challenger agent (T6 on odd generations, T7 on even ones)
     in a fresh directory, using a copy of the base with no peer code.
  4. Run the transcript audit at each close (Appendix B regexes).
- **Usage limits:** the next wake-up is set for 02:02 UTC. After a limit,
  resume the workers with T4 (SendMessage to their IDs in
  `.coordinator/agents.json`).

## Earlier state (2026-11-29 16:15 UTC): protocol v0.4 done; infrastructure builders finishing

- **Protocol v0.4** (`research/protocol.md`, e2045d8). Critique rounds 1 and 2
  are done (Appendices D and E). It still needs three hashes in section 13,
  then gets fixed at a commit:
  - the sealed full literature library;
  - the control code and its hyperparameters;
  - `oracle.py` and `docs/oracle_spec.md`.
- **Decisions:** D-005 and D-006 record the design changes.
- **Sealed material** (`.sealed/`, gitignored, plus `/home/user/sealed/human_k`):
  - held-out author prompts (hash `9edc2509…`, 10 distinct philosophies);
  - secret seeds (`65eaea7a…`);
  - human model class K (`0e0ca1fd…`);
  - the full literature library (hash pending).
- **Builders running (resumed 16:03 UTC):**
  - `claude/arena`: pools, arena, control, selection, tuning;
  - `claude/hardening`: firewall and harness fixes, including the seed-leak
    fix;
  - `claude/oracle`: O_dev, O_B, X_200, positive controls;
  - `claude/litlib`: the dev half of the literature library.
- **Usage limits:** they hit at about 12:15 UTC (the 11:00 window lasted
  about 75 minutes with 9 agents). The next wake-up is at 21:02 UTC.
- **Next steps:**
  1. Merge the four builders and run the full test suite.
  2. Rebuild the sanitized base:
     `python scripts/coordinator/setup_discovery.py base`, then run its tests
     in a clone.
  3. Record the three hashes in section 13 and fix the protocol at a commit.
  4. Run `setup_discovery.py clones w1 w2 w3 w4`, then publish
     `.published/arena/ai/`.
  5. Launch the four workers with template T1 (research/discovery_templates.md);
     generation 0 starts.

## Earlier state (2026-11-29 11:05 UTC): protocol critique round 1 + discovery infrastructure

- **Done and merged** (integration branch at 53b4151; 410 fast tests pass):
  - D-002 (question), D-003 (environment: E0, q = 0.05, K = 1, claims off),
    D-004 (engineering);
  - engine, baselines, the 26-parameter search family (it nests the theory
    delegates), exact theory benchmarks (`research/theory.md`), theory
    delegates D, PP, CSB and AGD, the exploiters;
  - metagame, firewall and harness;
  - data split, 12 DEV human profiles × mapping variants A and B;
  - `research/literature.md` and `research/references.bib`;
  - protocol draft v0.2 (`research/protocol.md`; not yet fixed).
- **Usage limits:**
  - limits hit at about 05:45 and 08:20 UTC; resets fell on the hour (06:00,
    11:00);
  - the next wake-up is set for 16:02 UTC;
  - seven concurrent agents drained a window in about 2.3 hours, so pace the
    work;
  - Workflow launches need owner approval in this session (one stalled
    overnight), so use background agents for unattended fan-outs.
- **Running (resumed at 11:03 UTC):**
  - protocol critique round 1: four read-only reviewers (methods, game theory,
    statistics, code audit);
  - builders in worktrees:
    - `claude/litlib`: literature library, its split, and the dev half;
    - `claude/arena`: pools, arena runner, control arm, selection, tuning;
    - `claude/oracle`: O_dev, O_B, the white-box attacker, X_20, validity
      checks.
- **Next steps:**
  1. Apply the round-1 fixes to the protocol. Fill in the pilot numbers in
     section 12.
  2. Run critique round 2. Then fix the protocol at a commit, recorded in
     section 13.
  3. Merge the builders. Set up worker scaffolding (worktrees `claude/discovery-wN`,
     STATUS.md, records.md, the brief), the arena cache for black-box peers,
     and the control arm in the background.
  4. Launch discovery generation 0.

## Earlier state (2026-11-29 06:05 UTC): stage 2 critique and stage 3 builders running

- **Automatic resumption** (owner asked for unattended operation, 06:00 UTC):
  - hourly resume check (scheduled task, fires at :14 each hour into this
    session; reads this section and resumes only if work has stalled);
  - one-shot wake-up at 11:02 UTC, just after the next 5-hour usage reset;
    each wake-up schedules the next one from `get_session`'s `resetsAt`;
  - `.claude/settings.json` (committed): `autoContinueAtUsageLimit: true` and
    allow rules for the project's tools, so prompts do not block unattended
    work. The owner was told that only they can switch the session to Auto
    mode.
- **Usage limits observed:** the 5-hour window reset at 06:00 UTC; next reset
  11:00 UTC. A limit hit at about 05:45 UTC stopped every agent before any
  work was committed (nothing lost). Lesson: the binding constraint is tokens
  per window, not CPUs; agents must commit after every batch.
- **Running now:**
  1. question-critique workflow (novelty refuter, design refuter, scorer, then
     a D-002 synthesizer). When done: record D-002, tell the owner in 2-3
     sentences.
  2. builder agents in worktrees (each commits locally on its branch; the
     coordinator merges): `claude/build-engine` (engine, baselines,
     parametric family, theory regression tests, tournament),
     `claude/build-analysis` (metagame tools, firewall, dev harness),
     `claude/build-data` (CraigslistBargain download, post-level split drawn
     before looking, human-calibrated profiles fitted on DEV posts only,
     renderer templates).
- **Next steps, in order:**
  1. D-002 + owner message; then launch the literature review and theory
     benchmark (stage 1-2 deliverables) for the chosen question.
  2. Merge the three builder branches into `claude/magical-galileo-ju4w8p`
     when each reports; run a verification workflow on the engine and
     firewall; fix.
  3. Draft `research/protocol.md`; two independent critique rounds; fix it at
     a commit hash.
  4. Launch the discovery workers (`claude/discovery-wN` worktrees).
- If an agent died at a usage limit: resume it with SendMessage (same
  session) or relaunch it from its branch and committed notes. A failed
  workflow resumes with `resumeFromRunId`.

## Earlier: handoff to a new session (stage 1 complete, 2026-11-29)

- **Stage 1 is complete.** The three scoping reports are committed:
  `research/lit_scoping.md`, `research/theory_scoping.md`, and
  `research/data_scoping.md`. The scripts behind their numbers are in
  `research/scoping_scripts/`.
- **Handoff files:** `research/brief.md` is the full handoff, with the scoping
  synthesis and the coordinator's recommendation in section 2. `CLAUDE.md`
  holds the standing rules.
- **No scheduled tasks exist yet.** The new session must create its own
  recurring resume task (brief, section 8).
- **Next, in the new session:**
  1. Read CLAUDE.md, brief.md (all of it), the three scoping reports, plan.md,
     and decisions.md.
  2. Create the recurring resume task.
  3. Stage 2: score the candidate questions, critique the recommendation with
     an independent agent, record D-002, and tell the owner in two or three
     sentences.
  4. Start the parallel stage-3+ work: literature review, theory benchmark
     (regression tests from `theory_scoping.md`), data import
     (CraigslistBargain from the CodaLab raw links), and the package and
     simulator skeleton.
  5. Write the protocol, run two independent critique rounds, then fix it at a
     commit.
  6. Launch the discovery workers.
