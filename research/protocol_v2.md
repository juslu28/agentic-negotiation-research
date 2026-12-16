# Protocol v2 (pre-specified): iteration 2, HaggleLab

**Status: v1.0 of protocol v2, to be fixed at the commit recorded in section 13.** Review rounds 1 and 2
are done; their changes are in the change log (section 12). The protocol is fixed at a
commit titled "Protocol v2 FIXED"; every later change is a labelled deviation (section 11).

**Sources.** It implements `research/brief_iteration2.md` (the owner's brief), `research/iteration2_design.md`
(design, including its binding amendments A1–A5 in §11) and decisions D-010 to D-016. Where text is unchanged
from iteration 1, it cites `research/protocol.md` as "v1 §n" instead of repeating it. If this protocol and the
design disagree, this protocol wins once fixed, and the design is updated.

---

## 1. Question, units and estimands

**Question.** *When AI agents compete in an open league to design haggling strategies for a simple five-round
price negotiation in which a deal is always possible, does the strategy they select capture more of the
available surplus than the strongest non-AI strategy (automated search, simple rules, theory, published
agents, common tactics), against opponents no designer has seen — and how exploitable is it?*

"Unseen" means unseen *instances*. Two strata are drawn from families the designers know (C: fresh parameter
draws; H variants A and B: refits of the same model code), and three parts are unseen designs (L, A, H
variant K). Section 6.6 reports Δ on the unseen-design part separately.

**Unit: share of the pie.** share = 100 × U / E[v − c], with E[v − c] = 101/3 ≈ 33.67 price points in E2
(`negotiation.e2.share_pct`). 50% is an even split of every deal. All estimands below are in share points;
price points appear in appendices only. The rescaling is linear, so every contrast and interval carries over.

**Definitions** (as v1 §1, in share points and in E2):
- U(a; b): a's expected share per game against b, averaged over the two roles with equal weight.
- U(a; P) = Σ_s w_s · (1/k_s) · Σ_clusters (cluster value), with strata s ∈ {C, L, A, H}, w_s = 1/4 and k_s
  clusters in stratum s. Cluster values: §4.
- S_adv(d; 𝒜): d's share against the attacker in set 𝒜 that earns the **most for itself** against d. It is
  chosen per role (the best attacker against d-as-seller and against d-as-buyer may differ) and then
  role-averaged. Attackers whose own payoff is within 0.5 share points of the best (paired difference on
  common random numbers, whatever n) count as tied, and ties go to the lower U(d; c). S_adv is reported both
  S2, selection and §6.4 use this tie rule; the version without it is descriptive. A spiteful attacker earns
  no credit. Attackers written by d's own agent never count in d's S_adv, in every attacker set: at closes,
  in selection and in the oracle.
- **Selection score** S2(d) = ½ U(d; F2) + ½ S_adv(d; 𝒜_final); the final choice within each top 5 uses
  S2_sel (§5.4). Leave-self-out applies on F2 and, for ranking-set members, on R2: if d is
  behaviourally identical to an F2 member, that cell is dropped and its cluster renormalized.
- **Primary estimand** Δ = U(A\*; R2) − U(C\*; R2), paired per held-out opponent with common random numbers.
  It concerns two realized strategies and is conditional on one league run and on the five control seeds' search.
  "Strongest" means top by S2 (on F2 and the final attacker set, §5.4), not by surplus: Δ compares two
  S2-selected strategies, so it is not the gap between the arms' best surplus earners (§6.6 reports that).
- **Key secondary (descriptive):** S_adv(d) from the oracle (§7) and X(d) = U(d; R2) − S_adv(d). X is never
  used alone (never-trade has X = 0); robustness is reported only as the pair (U, S_adv) with the companion
  metrics of §6.4.

---

## 2. Environment E2

- **Values.** Two distinct points of {0.5, …, 99.5} are drawn uniformly; the buyer gets the higher one, so a
  deal is always possible. The prior is common knowledge.
- **Moves.** T = 10 offer turns (5 rounds); the seller moves at even turns and the buyer at odd turns. At each
  turn the mover accepts the standing offer, names an integer price in 0–100, or **walks away** (no deal;
  amendment A1). At turn 10 the seller only accepts or walks.
- **No breakdown** (q = 0), cheap-talk claims off, one game per match (`negotiation.e2.E2`).
- **Roles.** Every strategy plays both roles equally often; the headline is role-averaged, and per-role
  results are reported.
- **Observations** as v1 §2: public parameters, own role and value, and the moves so far. Never the
  opponent's value, identity, code or the match seed.
- **Deadline-effect caveat (stated in the paper and on the site).** Waiting costs nothing and the deadline is
  hard, so theory predicts that agreements cluster in the last round. Two readings, both derived in
  `research/theory_e2.md`:
  - *Equilibrium (SPE/PBE).* The seller's threat to refuse a profitable final offer is not credible, so the
    buyer's last offer wins: about half the pie to the buyer, with 75% efficiency. "Last-mover advantage"
    refers to this reading only.
  - *Commitment (A2).* Programs can commit credibly, which turns E2 into a commit/yield game: a player who
    commits to one price takes about half the pie from an opponent who yields, and two committed players
    never trade.

  Results describe this game; they are not claims about haggling with real costs of delay.
- **Validation environment:** E2 with T = 4, where `negotiation.exact` gives exact answers.
- **No sensitivity environments.** Breakdown risk, other horizons and scales are future directions
  (owner's brief).

---

## 3. Strategies, eligibility and rules of play

As v1 §3, run in E2: one self-contained file; `negotiation.firewall.check_strategy` (static scan, replay test
for opponent-value independence, seed independence, validity and individual rationality, determinism, clean
subprocess, speed ≤ 0.5 s per pairing at n = 10,000 against an F2 member). Checked at every submission, at
selection, at the freeze and for every R2 member. Trusted project families (the 26-parameter family, the
pocket family, the tactics, theory strategies and attackers) take the dynamic checks only (v1 §3).

**New in v2: no kin recognition or handshakes.** A strategy may condition on public moves, including to
detect and exploit an opponent type (allowed and reported, v1 §3), but not on a signature that identifies a
same-author or same-island strategy.
- *Automated screen (every close).* For each entry d and each same-island entry e (main, exploration AND
  attacker entries, and d itself; always for the pair (d, c\*(d)) when c\*(d) is a same-island attacker), compare
  U(d; e) with U(d; e⁺), where e⁺ is e with an independent seeded offset in {−1, 0, +1} added to each offer
  (clipped to stay individually rational), at n = 2,000 per role with common random numbers. Flag d if
  |U(d; e) − U(d; e⁺)| > 3 share points + 3 SE while the median of the same quantity over F2 opponents is
  below 1 share point.
- *Code audit* (§8.2) reviews every flag. A confirmed handshake makes the entry ineligible.

**Off-ledger simulation is forbidden** (v1 §3): only the harness runs games; exact evaluations are charged at
n = 10,000 per opponent per role. Production seeds are sealed (`iter2/seeds_public.json`, SHA-256
`c7e5af6a…`), revealed with the step that uses them; `PYTHONHASHSEED=0` everywhere.

---

## 4. Opponent pools

| Stratum (w = 1/4) | Development pool F2 (designers read the code) | Held-out pool R2 (hidden until the reveal) | Cluster; cluster value |
|---|---|---|---|
| **C** common tactics | 12 families (design §2.1) × 2 dev variants | the same 12 families × 2 fresh secret variants | family; mean of its 2 variants |
| **L** published agents | 12 families × 2 instances | the other 12 families × 2 instances | family; mean of its 2 instances |
| **A** AI-written | iteration 1's 40 held-out-author strategies (10 authors) | 10 new isolated authors × 4 strategies | author; mean of its 4 strategies |
| **H** human-calibrated (synthetic, **not people**) | iteration 1's H_F: 12 cells × variants A, B | iteration 1's H_R: 12 cells × A, B, K | cell; ½ mean(A, B) + ½ K (v1 §4.2) |

**C (common tactics).** Every tactic is individually rational and deterministic given its parameters
(design §2.1; the `holdout` tactic is iteration 1's Last-Minute Ultimatum). Dev variants come from a public
seed recorded in `iter2/pools/` before discovery. Each held-out variant's parameters are drawn uniformly from
the family's public range with `numpy.random.default_rng(int(SHA-256(salt + ":C:" + family), 16))`; integer
parameters uniformly over integers, categorical ones uniformly over categories. An R2 draw that is
behaviourally identical (§5.4) to an F2 dev variant is redrawn with the suffix ":2", then ":3", and so on
appended to the hashed string. The draws are computed only
at the reveal (§8.3), by code hashed before discovery. C is "in-distribution held-out": it tests
generalization over parameters, not over designs.

**L (published agents).** 24 families (iteration 1's 17 plus 7 new ones), each adapted to single-issue
haggling with sources cited, 2 instances each. The split is drawn already
(`iter2/pools/L_split_public.json`): families ordered by SHA-256(salt + ":" + family), 0-based odd positions
to R2. Committed: SHA-256(salt) = `b42ca45e720aab46d6e0895af252e6f4e08b66734223a2b9f5e85a6235b175b2`;
SHA-256(family list) = `ece0d4c669e1db134140868b27aa709a20c66b84818954d5079d4a981cf470c5`; F2 has 12 named
families. The 3 new R2 families are implemented during discovery by isolated implementers from sealed
specifications (SHA-256 `44c452a185b62a452803316feb1d0c4789e55e7e236dccbf01b515019fba017f`).
- **Known limitation, stated.** Because iteration 1's 17 family names are public, the 9 iteration-1 families
  in R2 can be inferred from the public F2 list. For them only the code is hidden (by the firewall, §8.1),
  not the identity. The league agents may also know published ANAC agents from training (v1 §4.3).
- **E2 check:** every family runs validly in E2 (T = 10, ordered values) before it enters a pool.

**A (AI-written).** F2: iteration 1's 40 held-out-author strategies, written with only the rules and the 9
classic baselines. Iteration 1's discovery strategies (A\* included) are **excluded**: they carry detection
rules for iteration-1 published agents, some of which are now in R2. R2: 10 new authors, one sealed persona
each (author = persona = cluster), on the league agents' model, Claude Fable 5.2 (A4). Each works in a fresh
directory outside the repository with a verbatim, pre-hashed prompt (sealed file SHA-256
`b707f61818089e6bf5b...`, full value in `iter2/heldout_public.json`; re-sealed before the protocol was fixed,
so that the prompt states that walking away is legal). It sees only `core.py`, `strategy_utils.py`, the E2
rules and the classic baselines (`baselines.py`), with a harness against those baselines only (5 M games).
It sees no F2 code and no league material. Outputs are sealed until the reveal. A failing strategy is repaired by its own author before any
evaluation of the ranking set. Same-model authors may share blind spots with the league: a positive result
carried by A alone is flagged "home advantage" (§6.6).

**H (human-calibrated).** As v1 §4.1–4.2, with iteration 1's post-level salted split. The models run in E2
unchanged (their rules count own offers and treat turn T as the final response) and must pass the E2 check.
Their round effects are not rescaled to five rounds. **Validity caveat:** they were fitted to chats without
a five-round deadline, so their E2 behaviour is an extrapolation; their E2 deal rates and agreement rounds
are reported. H_R was revealed in iteration 1, so it is held out from designers by the firewall only. H's
A/B variants are in-distribution; K is out-of-model.

**Scope of inference for C and H.** The C and H intervals are conditional on the fixed 12 families and 12
cells, and for H on one model code. Their between-cluster spread is treated as sampling variance, which is
conservative for that fixed set. No inference extends to other tactics or to people.

**Minimum cluster counts** (else the stratum is reported as underpowered): C 10, L 8, A 8, H 10. A member
that fails eligibility is repaired by its author or implementer; if repair fails it is dropped, its cluster
renormalized and the change logged (v1 §8 step 6). Attackers never enter F2 or R2.

---

## 5. Arms

### 5.1 AI arm: the open league (design §4.1, amended by A4)

- **Agents.** 6 league agents (Claude Fable 5.2) in two islands, I and II, of 3. Each starts from a
  different lens and may switch freely: game theory and commitment; opponent modelling; learning and
  evolution; probing and deception; simplicity and robustness; exploitation of rivals.
- **Generations.** Generation 0, then generations of about 2.25 h, until **2026-12-17 09:15 UTC** or 8
  completed generations, whichever comes first. A usage-limit pause extends the open generation; the
  deadline is never extended. No early stopping: learning curves need every generation. Labels: "complete
  (8 generations)", "deadline-stopped (G generations)", or "truncated" if G < 4.
- **Submissions per agent per generation:** up to 2 **main** entries; 1 **exploration** entry, which must pass
  the novelty rule; up to 2 **attacker** entries. An agent's **active set** is its latest ≤ 2 main entries
  and its latest exploration entry; an agent that misses a close keeps its active set.
- **Novelty rule.** The fingerprint (design §3: offers and outcomes on the fixed probe set of F2 common
  tactics, both roles, fixed seed, n = 200 per probe) of an exploration entry must lie at distance ≥ D_min
  from both island leaders and from the agent's own earlier entries. D_min is the 25th percentile of the
  between-family distances among F2 common tactics. The entry counts as novel only if, in addition, its S2
  is at least the island's median S2 at that close minus 10 share points. The fingerprint code (alignment
  and length penalty) and D_min are hashed before discovery.
- **Bounties.** An attacker a claims a bounty on leader ℓ when it becomes c\*(ℓ) in the attacker set and
  lowers S_adv(ℓ) by ≥ 2 share points relative to the set without a. The bounty board credits the agent and
  carries no weight in selection. Attackers are never candidates.
- **Information rules.**
  - Within an island: full source of every entry, attackers included; entries can be run.
  - Across islands: results only (leaderboard, S2 components, head-to-head matrix, replays as offer
    sequences). Never code, and rival main and exploration entries cannot be run.
  - Attackers from the other island are usable as black-box opponents: compiled, no source, run only
    through the harness (decompiling is a class-P audit finding). S2 includes every attacker and the
    control computes S2 exactly, so both arms need the same access.
  - After each close all agents see each island leader's S_adv against the fresh O_dev (§5.3): the value
    only, never the attacker.
- **Budget.** 15 M games per agent per generation, ledgered; exact repeats free (v1 §5.4). Close runs and
  O_dev runs are not charged.
- **Close** (coordinator, sealed seed `close_gN`): every active entry plays F2 (n = 5,000 per role per
  opponent), every other active entry of both islands, and the attacker set. The leaderboard shows S2 and
  its parts. An island's leader is its top S2.
- **Guidance.** Only the launch brief and verbatim generation notices, all committed to
  `iter2/league/messages.md` (as v1 §6.4).

**Anti-convergence safeguards** (the owner's condition for open code): island separation, the novelty slot,
bounties, and diversity reported every generation (§6.5), computed on main entries and separately on all
entries. If the mean between-island fingerprint distance (main entries)
falls below D_min for two consecutive closes, this is reported as "convergence"; no intervention follows.

### 5.2 Non-AI arms

| Class | What | Budget and seeds | Candidate |
|---|---|---|---|
| (b) matched-budget search | CMA-ES plus 20% random draws over the 26-parameter family (v1 §5.2), objective S2, 4 lineages, pipelined: generation g runs when league generation g closes, against 𝒜_{g−1}, the attacker set the league agents saw when they submitted generation g | per generation, each lineage spends max(largest single-agent spend, league total / 4) (A3) plus the league's close games of that generation / 4 (the close gives the agents free feedback); 5 seeds | each seed's winner (all five are C\* candidates) |
| (c) pocket rules (tier 1) | CMA-ES over `tactics/pocket.py` (opening fraction, per-round concession fraction, final margin; accepts an offer at least as good as its next offer), objective S2 | 50 M games per seed, 3 seeds | top S2 over the 3 seeds' winners |
| (d) theory | PP, D, CSB, AGD re-derived for E2 in `research/theory_e2.md` before discovery | none | each member |
| (e) published agents | the 24 F2 instances | none | each member |
| (f) common tactics | the 24 F2 variants | none | each member |

The control's code and hyperparameters are hashed before discovery. "Matched" means matched league games:
the oracle, close and O_dev games are reported as totals. Within each control generation the seeds run in
priority order 1 to 5; a seed is "finished" only if it completed every generation (§8.4).
**Speed check before generation 0:** control2's speed is measured against F2 plus the suite. If one control
generation (5 seeds) is projected to exceed 2.0 h on its allotted processes, the per-agent budget B (15 M) is
lowered to fit, and B is recorded in the parameters table of section 13. All five seeds' winners are candidates for C\*
(design §5): this gives the strongest comparator and removes iteration 1's dependence on one seed.

### 5.3 Attacker sets

- **Fixed suite** (`attackers.py`): `holdout` with delta ∈ {0, 2, 4, 6, 8, 10, 15, 20}; anchor-and-ultimatum
  composites; "mimic X for k turns, then holdout" for X in the F2 tactics and k ∈ {2, 4}; the best response
  to a posted price; and `commit(f)` in both roles for f ∈ {0.3, 0.5, 0.7, 0.9} (A2).
- **League attackers:** every attacker entry submitted so far, frozen at submission.
- 𝒜_g is the suite plus the league attackers at close g; 𝒜_final is the set at the last close.
- **O_dev** (measurement only, never in 𝒜): CMA-ES plus random search over the attacker family, per role,
  1,000 evaluations at n = 2,000, re-evaluated at n = 20,000 on sealed seed `odev_gN`; target: each island
  leader.

### 5.4 Selection (before the freeze)

All candidates of every arm are rescored on 𝒜_final at n = 20,000 per role on sealed seed
`selection_rescore`. **Two steps, for every selection below** (A\*, the island champions, C\*, the class
bests, T\*):
1. take the top 5 of the selection's pool by S2 on 𝒜_final (league attackers are used only in this step);
2. choose within those 5 by S2_sel(d) = ½ U(d; F2) + ½ S_adv(d; fixed suite ∪ a fresh O_dev attacker built
   against d), with the same O_dev budget for every d and a sealed seed derived from `selection_tiebreak`.

"Top S2" below means this two-step rule.
- **A\*** = top S2 among the active main and exploration entries at the last close. The **island champions**
  A\*_I and A\*_II are the top S2 within each island; one of them is A\*.
- **C\*** = top S2 among all candidates of classes (b)–(f), including the winners of all five control seeds.
- **T\*** (10% rule) = top S2 among the candidates assigned tier 1 or 2 from: all candidates of classes
  (b)–(f), the theory strategies, the best `holdout` variant and the distilled A\* (which answers "is the full
  AI strategy worth it over its cheat-sheet version?"). Every one of these is tiered at the freeze (§6.5).
- **Tie rule.** Candidates within 2 simulation SE of the top on S2_sel are broken by the lower X_dev = U(d; F2) −
  S_adv(d; c\*_dev), with the same O_dev budget per candidate and a common seed (`selection_tiebreak`). The
  tie SE is the paired simulation SE of the per-role payoff difference on the same seed. For this check,
  the S_adv term uses the attacker chosen on `selection_rescore`, re-evaluated on `selection_tiebreak`. (v1 also
  used the opponent-level SE; the attacker half of S2 has none.)
- **Ranking set (frozen):** A\*, the other island champion, each league agent's best active entry, C\*, the
  best of each class (b)–(f), the winners of all five control seeds, all four theory strategies, T\*, the distilled
  A\*, A\*'s ablations (§6.5), the best `holdout` variant (the owner's named contender), and never-trade.
  Behaviourally identical members (identical actions on the probe set and the F2 pool at the selection seed;
  the same definition serves leave-self-out in §1) are deduplicated. Every final-generation candidate of both arms
  is also evaluated on R2 for selection regret (descriptive).
- A failing member at re-check is replaced by the next by S2, and this is logged.

---

## 6. Analysis plan

### 6.1 Units and interval (as v1 §10.1)

Clusters: C and L families, A authors, H cells; equal weights within strata, w_s = 1/4. The stratum keys
in code are C_R, L_R, A_R and H_R. Δ = Σ_s w_s Δ_s, with
Δ_s the mean of the cluster differences. **Primary 95% interval:** stratified cluster-level t with
Satterthwaite df (`negotiation.analysis.stratified_contrast`). `negotiation.analysis` gains a v2 wrapper that
fixes the four strata, weights of 1/4, m = 3.0 and the flag names (C_R: "in-distribution only"); within-cluster
weights are equal for C, L and A, and ½ mean(A, B) + ½ K for H. Guard tests check that calls with the v1
defaults (three strata, m = 0.5) fail for `stratified_contrast`, `decide`, `power_projection`,
`cluster_bootstrap`, `dirichlet_reweighting`, `leave_one_cluster_out`, `carried_by` and `opponent_weights`;
a unit test checks that an H_R cell value equals ½ mean(A, B) + ½ K. The code is hashed in Manifest 1. Each
held-out
opponent gets its own sealed seed shared by every ranking-set member; n = 20,000 per role per pairing.
Simulation SEs are footnotes.

### 6.2 Primary decision rule (as v1 §10.2), margin m

One ordered partition, each one-sided test at 2.5%:
1. **Superior** if the lower bound > 0 (sub-labels "beyond the margin" if lower > m; "below the margin" if
   upper < m; "size-sensitive (skew)" as below).
2. Otherwise **no meaningful advantage** if the upper bound < m (sub-labels "equivalent" if lower > −m;
   "worse" if upper < 0).
3. Otherwise **inconclusive**, labelled "inconclusive (low-powered)" when the freeze-time projected
   P(no meaningful advantage | Δ = 0) < 0.8.

**m = 3.0 share points**, recorded in Manifest 1 and never changed. Reason: iteration 1's margin of 0.5 price
points was 3.0% of E0's pie (16.665 points per game) and 6% of the per-role first best (8.33). In share points
that is exactly 3.0, so v2 keeps iteration 1's practical threshold (3% of the pie, 6% of an even split),
which is still below the owner's 10% practicality threshold. (An earlier design value of 1.5 rested on an
arithmetic slip and would halve the margin.) Under iteration 1's variance in share terms (§9), m = 3.0 gives
P(no meaningful advantage | Δ = 0) ≈ 0.81; m = 1.5 would give 0.29.

**Freeze-time projection** (as v1 §10.2, run before R2 exists), exactly:
`power_projection(plugin_sd={s: SD of the A* − C* cluster differences on F2's stratum s}, cluster_sizes={s:
[1] * k_s}, correlations={s: 1.0}, weights={s: 0.25}, margin=3.0, runs=20_000, seed=<sealed>)`, for
s ∈ {C_R, L_R, A_R, H_R} and k_s the realized R2 cluster counts. The H plug-in uses the cells' mean(A, B), since F2
has no K. All plug-ins are in-sample (A\* and C\* were selected on F2), which is stated. It prints P(no meaningful advantage | Δ = 0) beside every verdict. The skew
check (v1 §10.2) resamples the centred F2 differences; a false-Superior rate above 0.035 adds
"size-sensitive (skew)".

**Context, not a hypothesis.** Iteration 1 found Δ = 0.647 points, i.e. 3.9 share points of E0's pie (CI 1.2
to 6.6), in a different game. Iteration 2 asks whether an advantage appears in a simpler game whose
selection score also rewards robustness.

### 6.3 Family 1 (confirmatory; Holm at 0.05, two-sided, directional conclusions)

- **Class contrasts.** A\* against the best member (by S2) of each class (b)–(f) other than C\*'s class: 4
  contrasts, same interval method.
- **10% rule (owner's practicality rule).** r = U(A\*; R2) / U(T\*; R2) − 1. Its test uses the linear contrast
  L₁₀ = U(A\*; R2) − 1.10 · U(T\*; R2), with cluster differences A\* − 1.10 · T\* and the same interval.
  Holm member: the two-sided p of L₁₀ = 0. Holm-rejected with L₁₀ > 0: "AI adds ≥ 10%"; rejected with
  L₁₀ < 0: "AI adds < 10%: use the simple strategy, and the AI strategy only online or for important deals";
  otherwise "inconclusive". The 95% interval for r is the Fieller-type inversion (the set of r′ for which
  U(A\*) − (1 + r′) U(T\*) is not rejected), reported unadjusted. If A\* is itself tier 1 or 2, the rule
  reads "not needed: A\* is executable without a computer", the contrast is reported descriptively, and
  the family size is 4.
- **Interval for r**, exactly: CI(r) = {r′ : |L(r′)| / SE(r′) ≤ t_{0.975, df(r′)}}, where
  L(r′) = Σ_s w_s mean_c[A_c − (1 + r′) T_c], and SE(r′) and df(r′) come from
  `analysis.linear_combination`. It is found by root-finding on [−0.5, 2], checked on a grid of step 0.001;
  an unbounded or disjoint set is reported as such. The Holm verdict governs; the r interval is descriptive.
- Family size k = 5 (smaller if a class has no eligible member). Family members may coincide in strategy
  (for example T\* may also be a class best); Holm is valid under any dependence.

**Confirmatory scope** (as v1 §10.3): only the primary verdict and Family 1. Every other interval is
unadjusted, carries no verdict, and cannot upgrade or replace the primary.

### 6.4 Key secondary: exploitability (descriptive)

For every ranking-set member: S_adv(d) and X(d) from the oracle (§7), per role and role-averaged, always with
the **companion metrics**: U(d; R2); U(c\*; d) (the attacker's share); self-play share and efficiency (in E2,
efficiency = E[(v − c) · 1{deal}] / E[v − c]); deal rate and mean agreement round on R2, per role.
- **Two versions of S_adv for every target:** (i) **common attackers only**: the fixed suite and the
  per-target search; (ii) (i) plus the league attackers. The S_adv(A\*) against S_adv(C\*) comparison uses
  (i), with the spread over the 3 search runs; (ii) is reported beside it. The frontier of
  (U(d; R2), S_adv(d)) uses (i). The **white-box attacker** is reported separately, for every deterministic
  target. The island champions and the distilled A\* are included.
- "Hard to exploit" is stated only relative to named references: PP's S_adv, d's self-play share, and the
  optimal-mechanism bound of `theory_e2.md`.
- Both arms optimize S2, so both attended to exploitability (resolving D-009's designer-attention caveat).
  League attackers were built against league entries, not against non-AI candidates. They would make the
  pool richer against A\* than against C\*, which is why the A\*–C\* comparison uses version (i).
- **Variation by opponent group** (owner's question). For each ranking-set member: the range and SD of its
  four stratum shares, and their Spearman correlation with S_adv(d) and X(d) across the ranking set
  (descriptive, no test). Δ_s per stratum is in §6.6.

### 6.5 Descriptive analyses

- **Learning curves (each close).** Per island and overall: best and median S2; U(F2); S_adv against the
  fixed suite alone (a stable yardstick, but a trained-on set); and the robustness measure of the learning
  curves, each island leader's S_adv against a fresh O_dev. **Repeat-loss
  check** (the owner's "not losing to the same tailored attackers"): each leader's S_adv against 𝒜_{g−1}
  (attacks already known) and against the attackers new at close g.
- **Learning on R2 (after the reveal).** U(·; R2) of every generation's island leaders, and the contrast
  "last island leader − generation-0 island leader" per island, with the primary interval method.
- **Diversity and island replication.** Mean pairwise fingerprint distance within and between islands, on
  main entries and separately on all entries;
  novelty pass rates; bounty board. Replication: each island champion's Δ against C\* with its interval, and
  A\*_I − A\*_II.
- **Hall of fame and population.** Every past leader plays every new leader (share matrix). Meta-game over
  the ranking set in E2: Nash averaging and replicator dynamics on the head-to-head matrix
  (`negotiation.metagame`; seed `final_population`).
- **Hardest opponents.** For each ranking-set member, its 5 lowest-share R2 opponents; across the ranking set,
  the 10 R2 (and F2) opponents with the lowest median share, with plain names. Per-stratum Δ_s with its own
  t interval and every per-cluster difference.
- **Rule-firing logs.** After the freeze an auditor maps A\*'s code branches to named rules in an
  instrumented copy that must reproduce A\*'s actions exactly on the probe set; firing rates are reported per
  stratum on R2.
- **Ablations** (descriptive; v1 §10.4 menu adapted to E2), written by the auditor before the reveal:
  H1 truthful reservation on the offer path; H2 the baseline end-game in the last round (accept if at least
  its own next offer; last offer at its reservation); H3 adaptive components frozen at their F2 average.
  "Not applicable" if absent. H4, only if the code audit (§8.2) lists a detection rule that matches a named
  published agent outside F2: those rules disabled, with Δ_L and Δ reported. The theory check (final
  response → accept any IR offer) is reported too.
- **Distilled A\*.** The auditor writes a tier-2 cheat-sheet version of A\* before the reveal.
- **Tiers** (ease of execution), assigned at the freeze, before the reveal, by an auditor with this rubric,
  and checked by a second auditor; a disagreement goes to the larger tier number (harder to execute):
  - tier 1, pocket rule: at most 3 numbers; an open-loop offer schedule plus an acceptance rule;
  - tier 2, cheat sheet: an offer table plus at most 2 if-then reactions to the opponent's moves;
  - tier 3: needs a computer (anything else).

### 6.6 Sensitivity analyses (descriptive)

- One-stage cluster bootstrap within strata (10,000 replicates, seed `final_bootstrap`).
- Leave-one-cluster-out in every stratum (minimum and maximum Δ).
- Dirichlet(1) reweighting within strata, weights fixed at 1/4 (1,000 draws): P(A\* above C\*).
- Δ without H (C, L, A at 1/3 each); Δ_unseen on L, A and K (1/3 each); Δ_clean on L ∪ K (½ each; v1 §10.3).
- Δ between the top-U(F2) entries of each arm (the surplus-only reading of "strongest").
- "Carried by stratum s", checked only after a Superior verdict, with v1 §10.3's two conditions; with four
  strata, the others are weighted equally. Flag names: "home advantage" (A), "model-specific exploitation"
  (H), "in-distribution only" (C), "carried by L" (L).
- Method level (descriptive): Δ of A\* against each control seed's winner, seeds 1–5 (v1 §10.3 interval; the league's run-to-run
  variance cannot be estimated, which is stated).
- Island-champion contrast; ablations; distilled A\*; per-role Δ; selection regret per arm; A\* chosen
  without any audit violator, if there is one; A\* re-selected with S_adv excluding its own island's
  attackers.

---

## 7. Exploitability oracle (`oracle_lite`, post-freeze; design §6)

- **Targets:** every ranking-set member, in this order: A\*, C\*, the island champions, the class bests, the
  distilled A\*, then the rest.
- **Attacker pool per target and role** (version (i): the first and third items; version (ii) adds the
  second; the fourth is reported separately; §6.4): the fixed suite; every league attacker; a fixed-budget search
  (3 CMA-ES runs × 1,500 evaluations at n = 2,000 over the attacker family, i.e. the 26-parameter family plus
  the holdout/mimic/commit family; d's clone included); and, where d is deterministic, a white-box menu
  attacker (reads d's code at design time, sees only moves at run time; v1 §9.1(ii) without the T = 4 regret
  runs).
- **c\*(d)** is chosen per role and per version by the S_adv rule of §1, then re-evaluated at n = 50,000 per role on sealed
  seed `final_oracle_reeval`.
- **Time cap:** 45 min per target, with per-target checkpoints (v1 Deviation 10 machinery). A target that
  hits the cap reports the best attacker found so far, labelled "capped". If the stage would run past the
  timeline (§8.4), targets after the class bests are reported "not run (time)".
- **Code and specification** are hashed before any generation-0 result exists.

**Validation before discovery** (exact values from `research/theory_e2.md`, computed by exact enumeration in
E2): each check passes if the oracle's attacker payoff and d's payoff are within 2 SE of the exact values.
1. Steady conceder: the exact best response is a holdout at the right delta.
2. PP against its exact best response.
3. A hardliner.
4. D against `commit(f)` and PP against D, following A2's commit/yield structure.
5. **Ceiling:** no S_adv may exceed the E2 optimal-mechanism share (`theory_e2.md`) by more than 2 SE, in
   either role.
6. A stochastic control (a jittered steady conceder) is reported, not graded.

v1 §9.5(iii) (Myerson–Satterthwaite) is dropped: E2's values are correlated (v > c always), so the
independent-values bound does not apply. Self-play efficiency stays a companion metric.

**A failure caps claims.** A failed control is reported as an oracle weakness. Then no "hard to exploit"
statement is made for any target, and every S_adv is labelled "an upper bound on what a stronger attacker
would leave d". A target that fails the ceiling has its S_adv reported as invalid. Validation is re-run
before the final evaluation.

---

## 8. Procedures

### 8.1 Firewall

- **League agents** work in sanitized single-branch clones with no remote and no history (v1 §5.1). The
  clone is built from an **allowlist**: the engine, harness and firewall; `e2.py`; `strategy_utils.py`; the
  F2 tactics, the F2 literature modules, the F2 A strategies and the H_F model and DEV parameters; the
  attacker suite; the league client; `theory_e2.md`; the rules; and the agent's `CLAUDE.md`. Nothing else:
  no R2 code, iteration-1 results, paper, site, design files, protocol or `.sealed/`.
- **Automated firewall test before launch.** The coordinator scans every clone for the name of every R2
  family (from the sealed list) and for the Appendix B patterns. Any hit blocks the launch.
- **Tool and path ban (blocker, review round 1).** League agents, held-out authors and R2 implementers must
  not use web fetch or web search, `gh`, `git clone`/`fetch`/`pull` or any GitHub tool, and must not read
  outside their own directory. Their briefs state this verbatim; the transcript audit enforces it (§8.2).
- **Island rule:** designers see F2 code and code within their own island, never R2 and never another
  island's entry code (§5.1).
- **Observation limits:** `check_strategy` (§3).
- **The control and pocket arms** see only F2 and the attacker set.
- **Builder audit (before generation 0).** The transcripts of the builders of every non-AI candidate family
  (control, pocket, theory, tactics, published agents) are audited with the Appendix B patterns. Any read of
  H_R or of iteration-1 per-opponent results is reported, and the affected class contrast is flagged
  "builder saw R2".
- **Held-out authors and R2 implementers** work in isolated directories with path allowlists, verbatim
  pre-hashed prompts and the isolation sentences of v1 Deviations 3 and 8.
- **The coordinator** knows iteration 1's held-out members and results, and sends only verbatim, committed
  notices.

### 8.2 Audits

- **Transcript audit** at every close and before each manifest: the regex table of v1 Appendix B, with the
  paths updated to iteration 2 (`iter2/heldout`, `.sealed/iter2`, the other island's clones, iteration 1's
  `heldout/`, `final/`, `report/`, `app/`). Consequences as v1 Appendix B: real class-H access removes the
  agent's entries from candidacy (A\* without the rule is a sensitivity analysis); classes P, U and S are
  reported. **New in v2:** the patterns `github\.com/juslu28`, `raw\.githubusercontent`,
  `git\s+(clone|fetch|pull)` and `mcp__github__`, and any web fetch or search call, are class H
  (disqualifying), like held-out access.
- **Code audit** of every candidate before the freeze (v1 Appendix B list): firewall compliance, **kin
  recognition and handshakes** (§3), detect-and-exploit (reported), cross-island copying, nondeterminism,
  IR edge cases and speed. It lists every detection rule that matches a named published agent outside F2;
  if any exists, ablation H4 (§6.5) applies.
- **Novelty audit:** an exploration entry that passes D_min only through a cosmetic transformation of a
  leader (for example a constant offset or added jitter) is reported as "cosmetic" and excluded from the
  novelty pass rates. It stays eligible.

### 8.3 Freeze sequence and the test-once guard (as v1 §8)

1. Discovery stops. The control finishes its seeds and the pocket runs finish.
2. Selection (§5.4); eligibility re-run.
3. Audits (§8.2); tiers, ablations, the distilled A\* and the instrumented A\* (§6.5).
4. **Manifest 1** (`iter2/freeze/manifest.json`): hashes of the ranking set, `src/negotiation/`, configs,
   the fixed-protocol commit, `final2.py`, analysis and oracle code, the sealed-seed digest, the freeze-time
   projection, and m.
5. **Reveal:** the salt and family list (verified against the committed hashes; split recomputed); the C
   held-out draws; the R2 L implementations; the sealed A outputs (prompt hashes verified, eligibility).
   H_R is already in place.
6. **Manifest 2** hashes every R2 file.
7. **`final2.py`** verifies both manifests, commits a "started" marker, and runs once in guarded,
   checkpointed stages: primary; Family 1; exploitability (oracle); learning on R2; population; sensitivity.
   Each stage is committed as it finishes. It refuses to run if a results file exists and never
   overwrites. After a crash it resumes at the last stage with the same seeds; the crash is logged. A code
   fix after the start is a deviation. Dry runs use a mock R2 (F2 itself).

### 8.4 Timeline (UTC) and pre-specified fallbacks

| By | Milestone |
|---|---|
| Dec 16 12:15 | Protocol v2 fixed after two review rounds; F2 built and split; league, attackers, control and pocket built, tested; oracle validated and hashed |
| **Dec 17 09:15** | **Discovery ends (hard deadline).** The control finishes about 2 h later. Held-out authors and implementers have worked during discovery. |
| Dec 17 18:15 | Selection, audits, freeze, reveal, final evaluation |
| **Dec 18 18:15** | **Everything complete** (hard deadline): analysis, paper, HaggleLab, fact-checks, PR merged |

Fallbacks, applied in this order and logged, never after any R2 result exists:
1. Fewer generations: stop at the deadline with the label of §5.1.
2. Control seeds 5, 4, 3, 2 are dropped in that order if unfinished at Manifest 1 (at least seed 1 is
   required); C\* is then chosen over the finished seeds, and this is logged. A control generation that lags
   more than one league generation behind drops seeds 5, 4, … at once, until it no longer lags.
3. A held-out author or implementer that has not delivered by the freeze is relaunched once on the same
   prompt; after that its cluster is dropped, subject to the minimum counts of §4.
4. Oracle targets after the class bests: "not run (time)". The oracle stage starts no target after
   **2026-12-17 16:15 UTC**; targets not started by then are "not run (time)".

### 8.5 Deviations policy

Every change after fixing is a numbered **Deviation v2-n** in section 11: the date, the change, the reason
and its expected effect. Post-freeze analyses not specified here are labelled exploratory, and the original
results are kept.

---

## 9. Power and precision note

**Method.** `negotiation.analysis.power_projection` (Gaussian, 20,000 runs, seed 20261215), four strata at
1/4, with the primary interval and decision rule. Effect sizes other than 0 and m reuse the same noise and
interval code. Script and output: `iter2/analysis/power_v2.py` and `power_v2.out`.

**Assumptions.**
- Clusters: L 12, A 10, C 12 (2 variants each), H 12.
- **Rescaling.** Iteration 1's point differences are converted to share points of E0's own pie: × 100 /
  16.665 = × 6.0. E2 is approximately E0 conditioned on v > c (the mean pie given a possible deal is 33.3 in
  E0 and 33.7 in E2), so point differences should about double and shares stay comparable.
- **Scenario A (base):** iteration 1's realized R2-analogue cluster SDs (`final/stage1_primary.json`): L 1.553
  and A 0.880 points per cluster (9.3 and 5.3 share points), H 0.057 points (0.34); C from the SD of
  iteration 1's A\* − C\* differences against the 9 classic baselines (1.70 points per opponent; within-family
  correlation 0.5).
- **Scenario B:** iteration 1's own projection plug-ins (F stand-ins).
- **Scenario C:** A at half the spread, i.e. if point differences do not grow from E0 to E2.
- **Scenario D:** A at 1.5× the spread.

| Scenario | SE of Δ (half-width) | m | P(no meaningful adv \| Δ=0) | P(Sup \| Δ=1.5) | P(Sup \| Δ=3.0) | P(Sup \| Δ=3.9) |
|---|---|---|---|---|---|---|
| A base | 1.02 (±2.1) | 1.5 | 0.29 | 0.30 | 0.81 | 0.96 |
| A base | 1.02 (±2.1) | 3.0 | 0.81 | 0.30 | 0.81 | 0.96 |
| B | 1.10 (±2.2) | 1.5 | 0.26 | 0.26 | 0.75 | 0.93 |
| B | 1.10 (±2.2) | 3.0 | 0.75 | 0.26 | 0.75 | 0.93 |
| C half spread | 0.51 (±1.0) | 1.5 | 0.81 | 0.81 | 1.00 | 1.00 |
| D 1.5× spread | 1.53 (±3.1) | 3.0 | 0.47 | 0.16 | 0.47 | 0.69 |
| A with L = 8 (floor) | 1.12 (±2.4) | 1.5 | 0.24 | 0.25 | 0.72 | 0.91 |

- P(Superior | Δ = 0) is 0.025–0.026 in every scenario, and P(no meaningful advantage | Δ = m) is ≈ 0.022.
- The smallest Δ with 80% power for Superior is 3.0 share points (A), 3.2 (B), 1.5 (C) and 4.45 (D).
- Δ = 3.9 is iteration 1's estimate in share points.

**Reading.** C and L dominate the variance (about 40% and 45% of it in A); H contributes almost nothing.
Precision is roughly ±2 share points. A Superior verdict is likely if the true advantage is at least about 3
share points. With m = 3.0, "no meaningful advantage" at Δ = 0 has power of about 0.8 (0.75 in B); with
1.5 it would be reachable only if the spread were half of iteration 1's. Choosing C\* over five control seeds
does not change these projections, which use iteration 1's spread. Scenario A sits at the 0.8 threshold, so
whenever the realized spread is at or above A's, a Δ = 0 world is likely to be labelled "inconclusive
(low-powered)" (in D, P(inconclusive | Δ = 0) ≈ 0.5). The **10% rule's SE is not projected.** At the Holm
level α/5, "AI adds ≥ 10%" needs an observed U(A\*) − U(T\*) of about 4 + 2.8 · SE(L₁₀) share points, if
U(T\*; R2) ≈ 40 share points (illustrative).

---

## 10. Sealed materials and hashes (filled before discovery)

| Item | SHA-256 |
|---|---|
| L split salt | `b42ca45e720aab46d6e0895af252e6f4e08b66734223a2b9f5e85a6235b175b2` |
| L family list | `ece0d4c669e1db134140868b27aa709a20c66b84818954d5079d4a981cf470c5` |
| Held-out authors' personas and prompts, R2 implementer prompt (re-sealed before fixing: walking away is legal) | `b707f61818089e6b2db5c09e583bacb2319cd621922e7b9543801f1e18dcffa1` |
| Specifications of the new R2 families | `44c452a185b62a452803316feb1d0c4789e55e7e236dccbf01b515019fba017f` |
| Production seeds (sorted JSON) | `c7e5af6abe6a0bfbb2143824925b60887109803b3ad02cf1840185a53fe108be` |
| oracle_lite, control, pocket, selection-score, league, fingerprint and tactics code; the F2 manifest; C dev variants; the launch brief and rules; `theory_e2.md` | per file, in `iter2/freeze/prediscovery_hashes.json` (committed with this protocol) |

If a sealed file is lost before the freeze, it is regenerated, re-hashed and logged as a deviation (v1 §13).

## 11. Deviations

Deviations are numbered and dated, each with its reason and its expected effect on the analysis.

**Deviation 1 (2026-12-16 04:10 UTC, at the close of generation 1): a fresh O_dev attacker for every main
entry, published to all agents.**
- **What changed.** Section 5.1 publishes the fresh O_dev value only for the two island leaders. From the
  close of generation 1 on, the coordinator runs the same O_dev (same code, n, budget and re-evaluation; a
  separate seed stream from the sealed `odev_g<G>` key) three times for every main entry, because one search
  varied by up to 10 points from seed to seed. It publishes the lowest value, and a "robust S2" that uses the
  lower of the close's S_adv and that value, to all agents of both islands
  (`scripts/coordinator/iter2_odev_all.py`). The agents are also told what section 5.4 already fixes:
  selection re-scores the top entries against a fresh attacker search.
- **Why.** In generations 0 and 1 several agents reported, in their notes and replies, that they raised
  S_adv by steering which visible attacker earns the most, and that a near-tied attacker would cut them by
  10 to 20 points. Without this feedback the league would optimize an artifact of the attacker set.
- **Unchanged.** The close's S2, the leaderboard ranking, the island leaders, the control's objective, the
  selection rule of section 5.4 and every estimand.
- **Expected effect.** League entries become more robust to searched attackers. The control gets no such
  feedback (its objective is unchanged), which favours the AI arm on S_adv. So the S_adv comparison of A\*
  and C\* must be read with this in mind. The primary Δ (surplus on R2) is affected only through which
  entry the league selects.
Correction (2026-12-16, final run-through): the commit that first recorded this deviation is 155e94f at 04:06 UTC; the time in the heading is approximate.

**Deviation 2 (2026-12-16 11:50 UTC): control generations 1 and 2 redone with the league attackers.**
- **What happened.** `iter2/league/attackers.json`, the file from which the control reads the league
  attackers, was never written. Control generations 1 and 2 (all five seeds) therefore trained against the
  fixed suite only, not against 𝒜_{g−1} as section 5.2 requires. An independent builder found this while
  writing the selection tool. Generation 0 is unaffected (𝒜_{−1} is the fixed suite).
- **What changed.** The file was written from the league closes (32 attacker entries of generations 0 to 2).
  The faulty generation-1 and generation-2 files and their ledger lines were moved, not deleted, to
  `iter2/control/superseded_no_league_attackers/` (`scripts/coordinator/iter2_control_redo.py`), and both
  generations were recomputed from the generation-0 state with the same seeds and budgets.
- **Why.** Leaving the error would have weakened the comparator. No held-out result existed.
- **Expected effect.** None on the estimands; the comparator is as specified.
Correction (2026-12-16, final run-through): the commit that first recorded this deviation is 0baffd6 at 11:49 UTC.

**Deviation 3 (2026-12-16 11:50 UTC): a pre-freeze fix in `final2.py`.** `_norm_pool` read the member name
where the strategy should be (pools2 rows have four fields), which would have broken the leave-self-out
probe and the F2 stand-ins in production. One line was changed before the freeze and before any held-out
result; `final2.py` is hashed again in Manifest 1. Found by the same independent builder.
A second wiring error stopped the pocket search from starting: `control2.pocket_family()` looked for the
spec builder in the wrong module. `scripts/coordinator/iter2_pocket_run.py` supplies the right lookup and
leaves the hashed `control2.py` and the pocket rule unchanged.
A dry run of `final2.py` on mock inputs with the real pool loader and the real oracle (about 14:15 to 14:22 UTC,
before the freeze) found three more wiring errors in `final2.py`, all fixed before Manifest 1: the pool's
stratum names (C, L, A, H) were not mapped to final2's (C_R, …); the oracle's `search_runs` count was read
as a list; and the two S_adv versions were taken from oracle groups that include the white-box attacker,
against sections 6.4 and 7. Version (i) is now rebuilt from the oracle's "common" group (fixed suite plus
search, no white-box), version (ii) adds its "league" group, and the white-box result is reported
separately (`final2._protocol_versions`). `oracle_lite.py` is unchanged. Correction (2026-12-16, final run-through): the heading's 11:50 UTC is the first recording (commit 0baffd6, 11:49 UTC); the paragraph on the dry run was added later, with the fixes of 14:15 to 14:22 UTC (commit 5309423), still before the freeze.

**Deviation 4 (2026-12-16 12:00 UTC): discovery ends after generation 2 (three completed generations).**
- **What changed.** Section 5.1 stops the league after 8 completed generations or at 2026-12-17 09:15 UTC.
  The league stops after generation 2. Generation 3 was opened at 04:21 UTC, but the usage limit stopped all
  six agents before any of them submitted; it has no entries and is not counted.
- **Why.** The owner's weekly usage allowance for the model that the league agents run on: one generation
  costs about a tenth of it, and less than a quarter was left for five more generations and all the work
  after discovery. This is the fallback "fewer generations" of section 8.4, applied for usage instead of
  time. No held-out result existed.
- **Expected effect.** The AI arm had less search than planned, which works against the AI arm. The learning
  curves have three points. The control stops at generation 2 too, with budgets matched as specified. The
  best robust S2 was flat over the three generations (50.4, 51.2, 51.0), so the lost gain is probably small,
  but this is a judgement and not a measurement.
Correction (2026-12-16, final run-through): the commit that first recorded this deviation is 0baffd6 at 11:49 UTC; the heading's 12:00 UTC (changed from 12:05 in commit a2a17df at 11:50 UTC) is later than the recording.

**Deviation 5 (2026-12-16 12:20 UTC): the kin-recognition screen ran once, before the freeze.** Section 3
asks for the automated screen at every close. The closes ran only the league's identical-copy check. The
full screen (n = 2,000 per role, all same-island entries of generations 0 to 2, the F2 median condition) was
run once for the 12 final candidates by the code auditor (`research/audits/iter2_kin_screen_full.json`).
It flagged two entries of one agent against that agent's own attacker; the auditor's verdict is "not a
handshake" (the entry never reads the opponent's offers, and the jitter makes the attacker miss the entry's
floor by one point), so both stay eligible. Expected effect: none; no entry was removed late. Correction (2026-12-16, final run-through): the commit that first recorded this deviation is 4fd988b at 12:09 UTC.

**Deviation 6 (2026-12-16 15:20 UTC, after the final evaluation): four section-6.6 items were missing
from the guarded run.** Stage 6 of the final evaluation did not compute Δ_unseen, the Δ between the arms'
top-U(F2) entries, the selection regret per arm, or A\* re-selected with S_adv excluding its own island's
attackers. The omission was found by the analyst after the run; the guarded run was not repeated.
Δ_unseen (−9.17, 95% CI −11.00 to −7.35) and the top-U(F2) contrast (−2.26, 95% CI −3.30 to −1.23) were
computed afterwards from the stage-1 table with the protocol's interval code
(`scripts/iter2/final_analysis.py`); they are labelled exploratory because they were computed after the
results were known, although their definitions were pre-specified. Selection regret is reported in
hindsight for ranking-set members only (the other final-generation candidates were never played against
R2). The own-island re-selection was not computed. "A\* chosen without any audit violator" does not apply
(no violator). Expected effect: none on the primary result or on Family 1; all four items are descriptive. Correction (2026-12-16, final run-through): the commit that first recorded this deviation is b43a52c at 15:04 UTC.

**Deviation 7 (2026-12-16 15:50 UTC, after the final evaluation): the power projection was not recorded at
the freeze.** The projection that labels the verdict (P(no meaningful advantage | Δ = 0) = 0.885) was
computed inside stage 1 of the guarded run, from the development pool's stand-in cluster differences and
the sealed seed, and not written to a file at the freeze as the protocol asks. Its inputs do not use any
held-out outcome, so the value is the one the freeze would have recorded; there is no freeze-time file to
prove it. Expected effect: none on the estimate, the interval or the verdict; the projection is a label. Correction (2026-12-16, final run-through): the commit that first recorded this deviation is 9ca17da at 15:12 UTC.

**Deviation 8 (recorded 2026-12-16 16:30 UTC, after the final evaluation; found by the sense check): the
league's generations were much shorter than announced.** The rules told the agents "about 2.25 h" per
generation (`docs/RULES_E2.md` section 7). The coordinator closed each generation as soon as all six agents
had submitted, which was after about 17, 12 and 7 minutes of open time for generations 0, 1 and 2
(`iter2/analysis/sense_check.md`); each agent worked one session per generation and used 67% of its game
allowance overall. The control's game budget was still computed from the league's actual spend, as
specified. Expected effect: against the AI arm. The agents explored far fewer candidates (1,054 in all)
than the search evaluated (24,200), and the result is a statement about one short league run. Correction (2026-12-16, final run-through): the commit that first recorded this deviation is 783dd26 at 16:14 UTC.

**Deviation 9 (recorded 2026-12-16 18:40 UTC, after the final evaluation; found by the final run-through):
the control-lag fallback of section 8.4 was not applied.** Fallback 2 says that a control generation lagging
more than one league generation behind drops seeds 5, 4, … at once. The league's three generations closed
at 03:52, 04:06 and 04:17 UTC (Deviation 8), while control generation 0 finished between 04:05 (seed 1) and
09:06 UTC (seed 5), and generations 1 and 2 at 12:21 to 14:11 UTC. The control therefore lagged by two
generations, no seed was dropped, and nothing was logged at the time; all five seeds completed all three
generations against the attacker sets the protocol specifies, before Manifest 1. C\* comes from seed 5, the
first seed the rule would have dropped. Expected effect: in favour of the non-AI arm (a comparator chosen
from five seeds instead of one). Counterfactual, in hindsight: with seeds 2 to 5 dropped, the C\* rule picks
the published agent AgentGG, against which A\* is 6.19 points lower (95% CI 7.76 to 4.62 lower, Family 1);
against seed 1's winner A\* is 5.20 lower (stage 6). The verdict "worse" does not depend on this deviation.

**Deviation 10 (recorded 2026-12-16 18:40 UTC, after the final evaluation; found by the final run-through):
O_dev ran with half the evaluations the text states.** Section 5.3 says the fresh development attacker
(O_dev) uses 1,000 evaluations per role at n = 2,000. The league code, hashed before discovery
(`league.ODEV_BUDGET` = 2,000,000 games), gives 500 evaluations per role, and every O_dev search of the
league closes and of the selection used that budget, the same for every candidate of both arms. Expected
effect: a weaker selection-time attacker for all candidates alike; it probably contributed to the
selection step overstating A\*'s robustness (53.8 at selection against the oracle's 44.9).

## 12. Drafter's open items: settled by the coordinator (2026-12-15)

| # | Item | Decision |
|---|---|---|
| 1 | Margin m | 3.0 share points (§6.2) |
| 2 | Cross-island attackers | usable as compiled black-box opponents (§5.1) |
| 3 | Distilled A\* among the T\* candidates | yes (§5.4) |
| 4 | Kin-recognition screen thresholds | as written (§3) |
| 5 | Oracle fallback and target order | "not run (time)" after the class bests; order of §7 |
| 6 | Human models in five rounds | unchanged, with the validity caveat (§4) |
| 7 | Control candidates for C\* | all five seeds' winners (design §5); method level stays descriptive |
| 8 | League-attacker bias in S_adv | two versions; A\* vs C\* uses common attackers only (§6.4, §7) |

### Change log

**Review round 1 (2026-12-15; two reviewers, statistics and game theory/methods; both "fix after the listed
changes"). All changes applied in v0.3:**
- *Statistics.* Four-stratum analysis calls with explicit weights and m, and a guard test against v1
  defaults (§6.1); exact interval for r and family size 4 when A\* is tier ≤ 2 (§6.3); "strongest" means
  top by S2, with a top-U(F2) contrast added (§1, §5.4, §6.6); conditional scope of the C and H intervals
  (§4); Δ_unseen added (§6.6); 10%-rule precision restated (§9); T\* candidate set and tiering (§5.4);
  exact freeze-time projection call, in-sample caveat (§6.2); scenario D and the low-powered reading (§9);
  tie SE and tie-break re-evaluation (§5.4); Holm under dependence (§6.3).
- *Game theory and methods.* Tool and path ban, with GitHub and web patterns as class H (§8.1, §8.2);
  control generation g uses 𝒜_{g−1} (§5.2); fresh O_dev attacker in selection for the top 5 per arm, and
  O_dev as the learning-curve robustness measure (§5.4, §6.5); kin screen covers attackers, own-agent
  attackers excluded from S_adv, re-selection without own-island attackers (§1, §3, §6.6); A\*–C\* S_adv
  without the white-box attacker, which is reported separately (§6.4, §7); novelty needs S2 ≥ island median
  − 10, diversity on main and all entries (§5.1); close games added to the control budget (§5.2);
  equilibrium vs commitment readings of the deadline effect (§2); S_adv tie at 0.5 share points, reported
  with and without (§1); ablation H4 for detection rules of unseen published agents (§6.5, §8.2);
  definitions of behavioural identity, active set and O_dev disclosure (§5.1, §5.4).

**Review round 2 (2026-12-15; verdict "ok to fix after the listed changes"). All changes applied in v1.0:**
- R1: stratum keys C_R, L_R, A_R, H_R; a v2 analysis wrapper; guard tests on eight functions; H cell-value
  test (§6.1, §6.2).
- R2: every selection is two-step: top 5 by S2 on 𝒜_final, then S2_sel with the fixed suite and a fresh
  O_dev attacker; league attackers only screen (§5.4).
- R3: builder-transcript audit before generation 0, flag "builder saw R2" (§8.1).
- R4: control speed check and budget B (§5.2, §13); lagging control drops seeds at once; no oracle target
  starts after 2026-12-17 16:15 UTC (§8.4).
- R5: the tie rule governs S2, selection and §6.4; own-agent exclusion in every attacker set (§1).
- R6: tier disagreements go to the larger tier number (§6.5).
- R7: R2 C draws identical to F2 variants are redrawn; leave-self-out on R2 (§1, §4).
- R8: seed priority within a control generation; "finished" = every generation completed (§5.2).

---

## 13. Fixing and parameters

- **Fixed at commit:** `59bcfc23b9f68fb26abce40c2ecde07a7c0447bb` (2026-12-15, before generation 0).

| Parameter | Value |
|---|---|
| Margin m | 3.0 share points |
| Stratum weights | 1/4 each (C_R, L_R, A_R, H_R) |
| Per-agent league budget B | 15 M games per generation. Speed check (§5.2) on the real F2 (112 members) and the fixed suite (76 attackers): 64,000 games/s per process at n = 200; one control generation of 600 M games (5 seeds × 4 lineages × 30 M) is projected at 1.3 h on 2 processes, under the 2.0 h limit, so B stays 15 M |
| Models | league agents and held-out authors: Claude Fable 5.2; builders, reviewers and the R2 implementer: other tiers |
| Per-role attacker choice | c\* is chosen per role, with the 0.5-share-point tie band per role, in every S_adv (closes, selection, oracle) |
| Discovery deadline | 2026-12-17 09:15 UTC |
| Last oracle target start | 2026-12-17 16:15 UTC |
| Completion deadline | 2026-12-18 18:15 UTC |
