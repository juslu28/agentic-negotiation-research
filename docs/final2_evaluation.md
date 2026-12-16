# Final evaluation, iteration 2: procedure and file formats

The iteration-2 final evaluation runs once (protocol v2 §8.3 step 7). The code is `src/negotiation/final2.py`,
with the statistics in `src/negotiation/analysis2.py`; `scripts/final2.py` is the command line. It reuses
iteration 1's machinery in `src/negotiation/final.py`:
- atomic writes that never overwrite;
- the started marker and the guard;
- a git commit and push per stage;
- the per-target checkpoints and fork-per-target map of Deviation 10;
- the output lock, the crash log and amendments.

Iteration 1's result files (final/, freeze/, heldout/, selection/, control/) and its behaviour (value_mode
"independent") are unchanged; eight of its hashed source files were extended, so verify iteration 1 at commit
bdb3f24.

All payoffs are **shares of the pie** (%): 100 × U / E[v − c], with E[v − c] = 101/3 points in E2.
Human-calibrated opponents are synthetic models, not people.

## 1. Commands

Status: the production run finished once on 2026-12-16 (14:26 to 14:51 UTC; results commit 7e0c316). The seeds
are published: `python scripts/final2.py verify --seeds iter2/freeze/seeds_revealed.json`.

```bash
# coordinator, at the freeze and after the reveal
python scripts/final2.py manifest1 --seeds .sealed/iter2/seeds.json   # writes iter2/freeze/manifest.json
python scripts/final2.py manifest2                                    # writes iter2/freeze/manifest2.json
python scripts/final2.py verify --seeds .sealed/iter2/seeds.json      # both manifests (+ stage files once done)

# PRODUCTION (PYTHONHASHSEED=0 enforced; holds a lock on iter2/final2/)
python scripts/final2.py run --seeds .sealed/iter2/seeds.json --processes 3 [--oracle-deadline 2026-12-17T13:00:00+00:00]
python scripts/final2.py run --seeds ... --resume --reason "container reset in stage 3"
python scripts/final2.py amend --file src/negotiation/X.py --deviation "Deviation N: what and why"
python scripts/final2.py run --seeds ... --resume --deviation "Deviation N: ..." --reason "..."

# dry run: MOCK inputs, mock R2 from F2, TEST seeds; never commits, refuses production paths and .sealed/
python scripts/final2.py dry-run [--work DIR] [--seeds PATH] [--scale full|tiny] [--n 200] [--processes 2] [--oracle auto|mock|lite] [--f2 auto|pools2|iter1] [--resume]
```

## 2. Statistics: `analysis2` (v2's values, fixed)

`negotiation.analysis` (iteration 1) hard-codes three strata at 1/3, m = 0.5 and three flag names, and its
cluster helpers refuse other strata. `analysis2` wraps it and fixes v2's values:
- strata `C_R`, `L_R`, `A_R` and `H_R`, at w = 1/4 each;
- **m = 3.0 share points**;
- within-cluster weights: equal for C, L and A; an `H_R` cell counts ½ mean(A, B) + ½ K;
- the flag names of protocol v2 §6.6 (`C_R`: "in-distribution only").

Every call passes the weights and the margin explicitly. Tests check that no call made by final2 or analysis2
reaches iteration 1's defaults.

## 3. What a run does

1. **Verify.** It loads the inputs (section 4) and verifies every hash of both manifests. Any mismatch raises
   `ManifestError`, naming the file. Manifest 1 must also match these:
   - every file present under `src/negotiation/`, `data/models/` and `iter2/pools/`;
   - the configs, `scripts/final2.py` and this document;
   - the ranking set, and every file read by its members, its learning file and its attackers file;
   - the protocol v2 commit (required in production);
   - the seed digest;
   - m = 3.0;
   - E2.
2. **Pre-flight** (new runs only, before anything is written). It:
   - builds every spec;
   - in production, checks `oracle_lite.run_target` and `pools2.load_pool("F2")`;
   - runs `git push --dry-run`;
   - runs a throwaway screen of every member against every R2 member and every member, at n = 200 on a fixed
     unhashed seed.
3. **Guard.** The run refuses if results exist, if a started marker exists (use `--resume`), or if the output
   folder is not empty. A production run accepts only the `PRODUCTION` budget, `oracle_lite` and `pools2`'s F2.
4. **Stages.** The six stages run in order, each written to its own file and committed. Stages 1, 3, 4 and 5
   checkpoint per target (`*.targets.jsonl`, gitignored), with Deviation 10's rules:
   - each target runs in a fresh forked process;
   - each result is one fsynced line;
   - a resume serves the stored targets and logs each one, with the sha256 of its line;
   - a torn last line is dropped;
   - a header mismatch refuses.
5. `results.json`, then `summary.md`, then a commit.

**Resume.**
- The same seeds, budget and sources are required. The sources are the oracle, F2 and the oracle deadline.
- A changed code or input file needs `--deviation` (with `amend` first).
- Completed stages are never recomputed.

## 4. Input formats

### 4.1 `iter2/freeze/ranking_set.json`

```json
{"format": "final2-ranking-set/v1",
 "members": [{"name": "...", "plain_name": "...", "entry": {...}, "class": "ai|control|pocket|theory|published|tactics|derived",
              "tier": 1, "S2": 41.2, "island": "I", "author": "agent3"}],
 "roles": {"A_star": "...", "C_star": "...", "island_champions": {"I": "...", "II": "..."},
           "class_best": {"control": "...", "pocket": "...", "theory": "...", "published": "...", "tactics": "..."},
           "T_star": "...", "ablations": {"H1": "...", "H3": "..."}, "distilled": "...",
           "control_winners": {"1": "...", "2": "...", "3": "...", "4": "...", "5": "..."}},
 "learning": "iter2/league/learning.json",
 "attackers": "iter2/league/attackers.json"}
```

- `tier` is required. `class: derived` marks the ablations and the distilled A\*.
- The optional roles default as follows:
  - `class_best` is the top S2 of each class, and C\*'s class is represented by C\*;
  - `T_star` is the top S2 among tier-1 and tier-2 members other than A\*; the distilled A\* is a candidate.
- A member's `author` is its agent. It drives the own-agent exclusion of league attackers.
- `learning`, a leader file, has one of these shapes:
  - `{"generations": [{"generation": g, "leaders": {"I": {name, entry, S2?, U_F2?, S_adv?}, "II": {...}}}]}`;
  - a hall of fame, `[{name, entry, generation, island}]`.
- `attackers` is the league attackers, `[{name, entry, author}]`.

### 4.2 `iter2/heldout/manifest_r2.json`

```json
{"format": "heldout2-manifest-r2/v1",
 "members": [{"name": "...", "stratum": "C_R|L_R|A_R|H_R", "cluster": "family|author|cell", "variant": "1|A|B|K",
              "entry": {...}}],
 "dropped": [], "notes": "..."}
```

The member order is final: R2 member r plays on `derive(final_primary, r)`, shared by every member (common
random numbers).

### 4.3 Manifests

- **Manifest 1** (`final2-manifest-1/v1`) holds:
  - `files`, `ranking_set` and `protocol_fixed_commit`;
  - `seeds` (`keys`, one `digest_sha256`, `seed_file_sha256`);
  - `margin` 3.0, `unit`, `expected_pie` and `game`;
  - optionally `freeze_projection`, from `build_manifest1(..., projection=...)`. When present, the decision
    uses its `p_no_meaningful_advantage_at_0` and `false_superior_rate`; stage 1 also records its
    recomputation.
- **Manifest 2** (`final2-manifest-2/v1`) hashes every file under `iter2/heldout/`, `manifest_r2.json`, and
  every file an R2 entry reads (for example iteration 1's H_R fits under `heldout/`).

## 5. Seeds (sealed iteration-2 file; keys in `iter2/seeds_public.json`)

| Use | Seed |
|---|---|
| Stage 1, R2 member r | `derive(final_primary, r)`; strategy streams `derive(seed_r, 1)`, `derive(seed_r, 2)` |
| Leave-self-out probe (F2 pool, both roles) | `selection_rescore` if in the file, else `derive(final_primary, 900002)` |
| F2 stand-ins (projection), F2 member j | `derive(final_primary, 900001, j)` |
| Power and skew projections | `derive(final_bootstrap, 1)`, `derive(final_bootstrap, 2)` |
| Oracle, every target | `final_oracle_select`, `final_oracle_reeval` |
| Stage 4, R2 member r | `derive(final_learning, r)` |
| Stage 5, pair {i, j} | `derive(final_population, 0, min, max)`; Nash `(.., 1)`; basins `(.., 2)` |
| Bootstrap, Dirichlet | `final_bootstrap`, `final_sensitivity` |

`final_family1` is unused: every Family-1 member is in the stage-1 table. The run records whether the seed
file matches the committed public hash, but never refuses on it.

## 6. Stages (`iter2/final2/`)

| # | File | Contents |
|---|---|---|
| 1 | `stage1_primary.json` | **Per member and R2 member:**<br>• share, per role, and the opponent's share per role<br>• **deal rates and walk rates** (by the member and by the opponent; amendment A1)<br>• efficiency, agreement-round histograms (round 1–5), invalid and IR counts<br>• covariance over matches<br>**Leave-self-out on R2:** a member with identical actions to an R2 member against the F2 pool has that member left out of its cluster values. The cluster is renormalized; a cluster emptied this way is dropped from that member's contrasts.<br>**Per member:** U(d; R2) (share and points), per stratum and cluster, consistency (worst stratum).<br>**Δ(A\*, C\*):** with the simulation SE.<br>The F2 stand-ins, the projections and the decision (m = 3.0). |
| 2 | `stage2_family1.json` | Holm over:<br>• A\* against the best of each class other than C\*'s;<br>• L₁₀ = U(A\*) − 1.10 U(T\*).<br>The 10%-rule label comes from the Holm row of L₁₀. "Not needed" if A\* is tier 1 or 2 (then k = 4). r = U(A\*)/U(T\*) − 1 has the CI {r′ : \|L(r′)\|/SE(r′) ≤ t(df(r′))}, found by root-finding on [−0.5, 2] and checked on a 0.001 grid. An empty, disjoint or bracket-bounded set is reported as such. |
| 3 | `stage3_exploitability.json` | **Per target:**<br>• **S_adv with the tie rule** (attackers within 0.5 share points of the best own payoff tie, and go to the lower U(d; c)), with `S_adv_no_tie` beside it;<br>• version (i), common attackers, and version (ii), plus league attackers. **An agent's own attackers never count against its entries;**<br>• X, per-role S_adv, U(c\*; d), c\*, the capped flag and the search-run spread;<br>• deal, walk and round on R2.<br>The frontier and A\* against C\* use (i). Order: A\*, C\*, the champions, the class bests, the distilled A\*, then the rest. After `--oracle-deadline`, no target beyond A\*, C\*, the champions and the class bests starts: "not run (time)". |
| 4 | `stage4_learning.json` | Every island leader on R2 (n = 5,000). Curves, slope, and last minus generation 0 per island, with the primary interval. Failures are recorded and the stage goes on. |
| 5 | `stage5_population.json` | Meta-game matrix, symmetric Nash (exact up to 14 members), Nash averaging, replicator and basins.<br>Self-play share and efficiency.<br>Hardest clusters; each member's 5 lowest R2 opponents; the 10 lowest-median R2 opponents.<br>A\* and C\* tables.<br>Stratum range and SD against S_adv and X (Spearman). |
| 6 | `stage6_sensitivity.json` | Bootstrap, leave-one-cluster-out in each stratum, Dirichlet.<br>Δ without H, and Δ_clean (L_R ∪ K).<br>Per stratum, per role and per H variant.<br>Carried-by flags, method level, island champions.<br>The ablations and the distilled A\* against A\*, with their ratios.<br>S2 against U. |
| | `results.json`, `summary.md` | headline, verdict, Family 1, the 10% rule, S_adv (tie rule; version (ii)), X, frontier, flags, stage hashes |

**Headline:**
- Δ with its interval and the decision (with the projected power);
- Δ without H;
- the 10% rule;
- the flags: underpowered strata (fewer clusters than C 10, L 10, A 8, H 10), and the carried-by flags after
  a Superior verdict.

## 7. Interfaces with other modules

- **`oracle_lite.run_target(spec, **kw)`.** final2 passes only the keywords the function accepts. They are
  `config`, `select_seed`, `reeval_seed`, `budget`, `league_attackers` (already filtered of the target's own
  agent) and `time_cap_s`. `budget` holds `search_runs`, `search_evals`, `search_n`, `reeval_n`,
  `time_cap_s` and `whitebox`.
  - **Return:** either `{"common": V, "with_league": V}` (also accepted: `i`/`ii`, or both inside `versions`),
    or one flat V, which is taken as version (i).
  - **V** holds `S_adv` (tie rule, chosen per role, role-averaged) and optionally `S_adv_no_tie`, `S_adv_se`,
    `S_adv_seller`, `S_adv_buyer`, `U_cstar`, `efficiency`, `cstar`, `attackers`, `search_runs` (`[{S_adv}]`)
    and `capped`.
  - **Failures.** An exception is recorded as oracle weakness for that target.
- **`pools2.load_pool("F2")`** gives `[(stratum, cluster, spec)]`, or objects with those attributes. It is used
  for the projection stand-ins, the leave-self-out probe and the dry-run mock R2.
- **`score2` is not used.** Stage 1 needs per-opponent tables with common random numbers and covariances.

## 8. Dry runs and runtime

Mock inputs:
- the ranking set has made-up S2 values;
- the mock R2 is F2 itself;
- the MOCK oracle has a small common menu and d's clone, applies the tie rule and re-evaluates. It stands in
  for `oracle_lite` until that module exists;
- the `iter1` F2 maps iteration 1's development pool onto the four strata. It stands in for `pools2`.

**Measured.** A full-scale dry run (12 members × 67 R2 members, n = 2,000, 2 processes) took 52 s. Stage 1
took 35 s, including the leave-self-out probe.

**Production estimate on 3 processes, at the measured 8 to 21 µs of CPU per game:**

| Stage | Hours |
|---|---|
| Stage 1 (24 members × 130 R2 × 2 × 20,000) | 0.1 to 0.26 |
| Oracle (design budget) | 0.35 to 0.85 |
| Stages 4 and 5 | under 0.06 |
| **Total** | **0.5 to 1.2** |

The estimate scales linearly with the strategies' per-game cost. AI-written strategies 5 to 10 times slower
would push the oracle to 2 to 5 h. The 45-minute cap bounds the oracle at 6 h for 24 targets; the deadline
fallback keeps the core targets.

## 9. Known limitations

- Selection regret, "A\* without an audit violator", the F2 hardest-opponents view and the rule-firing logs
  (protocol v2 §6.5 and §6.6) are not in final2. They need candidate lists, F2 tables and the instrumented
  A\*.
- The simulation-SE footnotes use the full design's weights, even for a member with leave-self-out
  exclusions.
- Stage 6's method level uses the clusters without leave-self-out, because it needs identical clusters.
