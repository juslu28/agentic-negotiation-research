# Exploitability oracle: full specification

This document fixes every setting of the development challenger O_dev (protocol 6.5)
and the exploitability oracle O_B (protocol 9), before any discovery result exists.
The code is `src/negotiation/oracle.py`. Both files are hashed in protocol section 13.
Nothing below may be tuned after discovery results exist. A change afterwards is a
labeled deviation.

Payoffs are in price points per game. Synthetic opponents stand in for humans and are
labeled as such.

## 1. Common definitions

- **Roles.** U_role(c; d) is c's mean payoff per game when c plays `role` (seller or
  buyer) against d. U(c; d) = (U_seller(c; d) + U_buyer(c; d)) / 2. S_adv(d) = U(d; c*),
  with c* chosen per role (section 5).
- **One evaluation** is one engine run of n matches of one role order (n per role).
- **Common random numbers (CRN).** Every candidate compared within one search run, one
  selection step or one re-evaluation uses the same engine seed, so all of them see the
  same private values and breakdown draws. The two role orders use the same seed.
- **Standard errors** are at the match level. A role-averaged SE pairs match r of the
  two role orders. A difference between two candidates uses the per-match paired
  differences (CRN).
- **Seeds.** Every seed is derived from one integer `seed` and a tag:
  `SeedSequence([seed, tag]).generate_state(1, uint32)[0] >> 1`. Tags:
  1 = engine seed of a search run; 2 = random draws of a run;
  100 + k = CMA-ES stream of restart k; 3 = O_dev fresh re-evaluation;
  10 + i = the run seed of role i (0 seller, 1 buyer) in O_dev;
  20 + 10 i + r = O_B family run r (r = 0, 1, 2) for role i;
  4 = O_B selection seed; 5 = O_B final seed; 6 = X_200 seed; 7 = white-box attacker
  internal streams; 8 = M–S self-play seed.
- **Configurations.** E0 is `EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)`.
  "q = 0" means E0 with q = 0.

## 2. Attacker (i): family search (one run, one role)

- **Family.** The 26-parameter `parametric.py` family on the unit cube [0, 1]^26
  (`decode`). Point-valued parameters are NOT pre-scaled: `ParametricDelegate` rescales
  them by (price_max − price_min) / 100 itself.
- **Objective.** u_c = U_role(c; d) of the candidate on the run's engine seed (CRN within
  the run). Ranking: higher u_c; ties (|difference| ≤ 1e-12) go to the lower U_role(d; c).
- **Budget** B evaluations per run, each at n matches. Every proposal counts, including a
  repeat served from the cache (identical decoded parameters are simulated once).
- **Order within a run.**
  1. d's clone (1 evaluation). The clone is always in the candidate set.
  2. Random phase: round(0.2 B) evaluations. First the 8 anchors, in this order:
     D, PP, CSB, AGD (`parametric.THEORY_PARAMS`); truthful Boulware (psi 0.2), Linear
     (psi 1), Conceder (psi 5); truthful-immediate (opening 1, accept_lookahead 1). Then
     uniform draws from the cube.
  3. CMA-ES on the remaining budget.
- **CMA-ES** (Hansen 2016 tutorial defaults; maximizing):
  - N = 26, lambda = 4 + floor(3 ln N) = 13, mu = 6;
  - positive log-linear weights;
  - c_c, c_s, c_1, c_mu and d_s as in the tutorial;
  - sigma0 = 0.3; sigma is capped at 1;
  - eigendecomposition every lambda / (c_1 + c_mu) / N / 10 evaluations.

  Box handling: a candidate x is played at clip(x, 0, 1), and its fitness is
  u_c − 10 × ||x − clip(x)||². Within a generation, ties are ranked toward the lower
  U_role(d; c). Flat fitness: if the best fitness equals the ceil(0.7 lambda)-th, sigma
  is multiplied by exp(0.2 + c_s / d_s).

  Start and restarts: the first mean is the best family point so far. When
  sigma × max(D) < 1e-4, CMA-ES restarts from the k-th best distinct family point
  (k = 2, 3, ...), or from a uniform draw if there is none. A final generation with
  fewer than lambda evaluations left is evaluated but not used for an update.
- **Winner of a run:** the best evaluated candidate, the clone included.

## 3. O_dev (protocol 6.5)

- One run per role, B = 1,000 evaluations at n = 2,000. With `budget_games` given,
  B = budget_games / (2 n).
- The two per-role winners are combined into one challenger (`RoleSplit`): it plays the
  seller-role winner when it sells and the buyer-role winner when it buys.
- The challenger is re-evaluated on the fresh seed (tag 3) at n = 20,000 per role.
  X_dev(leader) = S(leader) − U(leader; c*_dev) uses this fresh value.
- `dev_challenger(target, config, n, evals, budget_games, seed, reeval_n, processes)`
  returns `challenger`, `u_target` = U(d; c*) and `u_challenger` = U(c*; d), both on the
  fresh seed (the `oracle_hook` interface). `processes ≥ 2` runs the two roles in
  parallel, or serially if d cannot be sent to a worker process.

## 4. Attacker (ii): white-box menu attacker (per role)

### 4.1 Design time

The attacker may read d's code: it builds instances of d from d's StrategySpec. It
never sees d's private value or the opponent's identity at run time.

- **Determinism test.** d plays its role against three probes in the target config
  (K = 1 view): `ProbeConcession(0.2)`, `ProbeRandomized` and `ProbeHardliner`. Each run
  has 256 matches and engine seed 7. It is played twice, with d's rng replaced by
  `default_rng(11)` and then `default_rng(12)`. d is deterministic iff d's action logs
  are identical in all three pairings.
- **Types and particles.** The types are d's value grid: the cost grid if d sells, the
  value grid if d buys, with prior = grid frequencies (E0: 100 types, uniform).
  - Posterior filter: P_f = 1 particle per type if d is deterministic, P_f = 64 if it
    is stochastic.
  - Menu tables: P_m = 1 particle per type if d is deterministic, P_m = 4 if it is
    stochastic.
  - The doubling check (section 4.6) doubles both.
- **Own values.** Tables are built for every value on the attacker's own grid. A
  run-time value that is not on the grid uses the nearest grid value. On E0, values are
  always on the grid.

### 4.2 The menu of base policies

Let H be the hold price: price_max as seller, price_min as buyer. L is the attacker's
last own offer turn: T − 2 as seller, T − 1 as buyer.

- **(a) HOLD.**
  - Offers H at every own offer turn.
  - Never accepts before the final response.
  - As seller, accepts at the final response iff that is profitable (own payoff ≥ 0).
- **(b) COMMIT(p, tau).**
  - HOLD before own turn tau. From tau on, offers p at every own offer turn.
  - Never accepts before the final response. As seller, accepts at the final response
    iff profitable.
  - p takes every integer price in [price_min, price_max], and tau every own offer turn.
  - This grid contains the type-relative grid {d's inferred target + k : k in
    {−6, −4, −2, −1, 0, 1, 2, 4, 6}} at every t0.
- **(c) ROOT POLICIES**, played from the start as written, with the attacker's own value:
  - d's clone;
  - every member of the development pool F (`pools.dev_pool()`): the 9 deduplicated
    baselines, the 4 theory delegates, and the 12 + 12 human-calibrated profiles
    (variants A and B; synthetic). The literature development half is added when that
    module exists at hash time;
  - the per-role family-search winners of attacker (i), one per run.
- **(d) COMPOSITES.** For HOLD and for every root policy pi: follow pi until L, then:
  - **as buyer:** offer the posterior-optimal take-it-or-leave-it price at L = T − 1;
  - **as seller:** offer H at L = T − 2, then accept at the final response iff that is
    profitable.
- **Menu simulation.** Each base policy is simulated against every menu particle, and
  root policies also against every own value. Each path runs from the empty history to
  the end, with the engine's rules and breakdowns switched off. d is shown the true
  config, including q. The record keeps:
  - every move of both sides;
  - the deal flag, deal turn and price;
  - for the composites: d's acceptance threshold at T on pi's path (buyer), or d's
    response at T − 1 to the ask H (seller).

  The threshold comes from a replay of d on the recorded path up to its decision turn,
  then 8 bisection probes over [price_min, price_max]. These probes assume that d's
  acceptance is monotone in the price. This assumption is checked on F in the tests.
- **Composite take-it-or-leave-it price.**
  - Deterministic d: the price p maximizing sum_{e in C} prior_e × 1[theta_e ≤ p] ×
    (v − p). Here C is the class of types whose pi-paths agree up to L (and the own
    value, for root policies). Ties go to the lower price.
  - Stochastic d: the same, with C = the particles of one type.

### 4.3 Per-type values

For a path e and own value o, the payoff from own turn t is:
- **deal at turn tau_d:** (1 − q)^(tau_d − max(t, 1)) × own payoff at the deal price;
- **seller path reaching T** (accept iff profitable): (1 − q)^(T − max(t, 1)) ×
  max(s − o, 0), where s is d's offer at T − 1;
- **otherwise:** 0.

The value adds **per-type optimal stopping**: the maximum of the path payoff and of
accepting d's standing offer at any own turn t' from t + 2 on, while the path is alive.
Accepting at t' pays (1 − q)^(t' − max(t, 1)) × own payoff at the standing price. This
is exact when d's type is known by then, and optimistic otherwise.

V_pi(g, o, t) is the mean of these values over type g's particles whose pi-path is alive
at t. The tables are computed per decision turn from the stored paths.

### 4.4 Run time

**Posterior update** (each own turn t ≥ 1). Shadow copies of d are replayed on the actual
public history over every (match, type, filter particle) with positive weight, in chunks of
at most 200,000 entries, each chunk with its own derived rng stream. Each shadow's move at t − 1 is
compared with d's observed move.
- **Deterministic d:**
  - likelihood 1 iff kind, price and claim are equal, else 0;
  - if every type gets 0 (off-model), the update is skipped and counted.
- **Stochastic d:**
  - likelihood_g = the fraction of g's particles with the same kind and
    |price − observed| ≤ tau, starting with tau = 0 (exact match: an unbiased estimate
    of d's probability of the observed move);
  - if every type gets 0 (a collapse), tau becomes the smallest of 1, 2, 4, ..., 128
    that gives some type a positive likelihood; beyond 128, the kind alone is matched;
  - if every type still gets 0, the update is skipped (a hard collapse);
  - weights are never reset to the prior;
  - soft and hard collapse rates are reported.

Weights are multiplied by the likelihoods and renormalized per match.

**Modes.** Every match starts in HOLD.
- Offering x ≠ H in HOLD switches the match to COMMIT(x, t).
- Choosing a root policy at the first own turn switches it to FOLLOW(pi). pi runs as a
  live instance fed the actual observations, with a stream derived from tag 7.

**Actions and their values.** Values are posterior expectations of the per-type values
from turn t.
- **HOLD mode:**
  - accept the standing offer: own payoff;
  - walk: 0;
  - offer x, for every legal integer price x ≠ H that is individually rational (IR) for
    the attacker: E_w[V_COMMIT(x, t)];
  - offer H: the continuation is chosen after d's next move. The continuation set is
    HOLD, the HOLD composite, "hold until t + 2, then accept d's standing offer iff
    profitable", and COMMIT(p, t + 2) for every p. The value is
    sum over classes c of max over that set of sum_{g in c} w_g V(g), where the classes
    group the types by d's move at t + 1 on the HOLD path.
    - Deterministic d: the classes are exact (one-step information value).
    - Stochastic d: one class (no information value).

    Later commit turns need no separate term: the attacker decides again at every own
    turn.
  - first own turn only: follow root policy pi, or its composite: E_w[V_pi], or
    E_w[V_pi-composite].
- **COMMIT(x, tau1) mode:** accept; walk; offer x: E_w[V_COMMIT(x, tau1)].
- **FOLLOW(pi) mode:** accept; walk; pi's own action: E_w[V_pi], or E_w[V_pi-composite]
  if the composite was chosen.
- **Last own offer turn L, any mode.** Every legal IR integer price x is a final offer.
  Its value is computed exactly by probing the replayed shadows of the types with
  positive weight:
  - as buyer: (1 − q) × sum_g w_g × [d accepts x at T] × (v − x);
  - as seller: (1 − q) × sum_g w_g × [d's response at T − 1 to the ask x], where
    accepting pays x − c, a counter s pays (1 − q) × max(s − c, 0), and walking pays 0.

  Accept and walk stay available.
- **Seller's final response:** accept iff profitable.

**Choice rule.** Take the highest value. Ties (within 1e-9) go, in order, to accept, the
current plan's offer (H, x or pi's action), a root policy (first own turn, in menu order:
plain policies before composites), the other offers by increasing distance from the plan's
price, and walk. Hopeless types (no IR price) walk. Every action is valid and
IR by construction. A root policy's action is sanitized: non-IR or invalid becomes H, or
walk at the final response.

### 4.5 Coarsenings and compute budget (stated limits)

1. **Continuations.** Only policies consistent with the attacker's own past actions are
   continuations:
   - no re-commit after a commit;
   - root policies only from the first own turn;
   - the value of H counts the information from d's next move only, through the classes,
     the composite and the per-type stopping.
2. **Particle averages.** For stochastic d, per-type values average P_m particles
   (QMDP-style: as if the type became known).
3. **Monotone thresholds.** Composite thresholds assume monotone acceptance. Final
   offers at L are probed exactly.
4. **Cross-game memory.** With K > 1, d's cross-game memory is not modeled: every game's
   tables come from game-0 paths.

**Per-decision budget.**
- Replay: at most t / 2 steps of d on the support entries.
- Values: one matrix product per own-value group.
- At L: at most 101 single-step probes of d on the support.
- Menu precomputation, once per role and config:
  - (1 + 101 × 10) × 100 × P_m value-independent paths;
  - (|F| + 1 + 3) × 100 × 100 × P_m root-policy paths.
- Target: one evaluation (both roles, n = 2,000) in at most about 5 minutes on one CPU.
  Measured timings are in section 9.

### 4.6 Particle-doubling check (stochastic d only)

The white-box evaluation is repeated with P_f = 128 and P_m = 8 on the same seed. If d's
role-averaged payoff changes by more than 2 SE of the paired difference, the attacker is
flagged "oracle unconverged".

## 5. O_B selection and re-evaluation (protocol 9.2)

- Attacker (i): 3 independent runs per role, B = 2,000 evaluations each, at n = 2,000.
  The clone is in every run.
- Attacker (ii) is built per role with the three run winners of that role in its menu.
- **Selection, per role.**
  - The candidates are the 3 run winners and the white-box attacker.
  - Each is evaluated on the fresh selection seed (tag 4) at n = 20,000 matches.
  - Best: the highest u_c. The tied set is every candidate whose paired difference to the
    best is at most 2 SE.
  - c*_role is the member of the tied set with the lowest U_role(d; c).
- **Re-evaluation.**
  - Every reported attacker is re-evaluated per role on the final seed (tag 5) at
    n = 50,000: each run winner, the white-box attacker, and c*.
  - S_adv is reported per role and role-averaged, for each of them.
  - c* = RoleSplit(c*_seller, c*_buyer).

## 6. X_200: repeated encounter (protocol 9.3)

- **Setting.** K = 200 games per match with fresh values, 2,000 matches per role order,
  on the E0 config with K = 200 and seed tag 6.
- **Learner.** A contextual Thompson learner.
  - **Arms.** delta in {0, 2, 4, 6, 8, 10, 15, 20}.
  - **As buyer:** it bids price_min at every offer turn before T − 1 and accepts nothing
    before then. At T − 1 it offers clip(d's last ask − delta, price_min, floor(v)).
  - **As seller:** it asks price_max at every offer turn before T − 2. At T − 2 it asks
    clip(d's last bid + delta, ceil(c), price_max). At the final response it accepts iff
    that is profitable.
  - **Posteriors.** Each arm has a Beta(1, 1) posterior on "d accepts the
    take-it-or-leave-it offer", per match, kept across that match's games.
  - **Choice.** Each game it samples theta_a from every arm's posterior. It chooses
    argmax_a theta_a × own payoff at arm a's price. Arms with negative own payoff are
    excluded. If none is left, it holds and walks at its last turn.
  - **Update.** Success iff d accepted that offer. There is no update if the game ended
    before the offer was delivered.
- **Reported:** d's mean surplus per game over all 200 games and over games 101–200,
  per role and role-averaged.
- **Power check (before discovery).** For every F member as d and both roles:
  - The best arms are those whose fixed-arm mean learner payoff (K = 1, n = 20,000) is
    within 2 SE of the best arm's.
  - The share is the fraction of matches whose game-100 choice is a best arm, among the
    matches whose learner reached its decision in game 100. At q = 0.05, about 60% of
    games end before that decision, by a breakdown or an earlier deal. The unconditional
    share counts those games as "not best" and is also reported.
  - The check passes if the mean share over F members and roles is at least 0.8.
    Otherwise X_200 is relabeled "payoff against a uniform mix of 5 tactics" (protocol
    9.3).
  - The measured shares are recorded in section 9.

## 7. Validity checks (protocol 9.5)

Every check is reported on the challenger's own payoff and on d's.

### 7.1 Positive controls

- **Truthful Boulware at q = 0.** d's role-averaged S_adv ≤ 1.0. Reference: the
  white-box exploiter leaves 0.268.
- **PP at q = 0.05.** d's payoff against c* is 8.3325 as seller, 7.9653 as buyer and
  8.1489 role-averaged, each within 2 SE.
- **AGD against its named exploit.** The exploit is `oracle.AGDNamedExploit`:
  - It holds H until AGD's opening is observed.
  - It takes the set of types whose optimal posted price equals that opening, and holds at
    the CSB target of that set that guarantees acceptance: the largest target as buyer,
    the smallest as seller. The price is clipped to IR.
  - It accepts a standing offer at least as good as its hold price, and at the final
    response accepts iff profitable.
  - Exact values (`exact.py`, role-averaged): at q = 0.05, challenger 5.5008 and AGD
    3.1328; at q = 0, challenger 10.1406 and AGD 5.7119.
  - The oracle must reach, per role, a challenger payoff of at least the exploit's minus
    2 SE. Both S_adv(AGD) and the exploit's AGD payoff are reported.
- **Stochastic control: jittered Boulware** (`oracle.JitteredBoulware`).
  - It plays truthful Boulware (psi 0.2). Each offer gets an iid uniform integer jitter
    in {−3, ..., 3}, from its own rng (one draw per match per own turn), and is clipped
    to [max(ceil(c), price_min), price_max] as seller, or
    [price_min, min(floor(v), price_max)] as buyer.
  - It accepts an IR standing offer at least as good as its unjittered next offer, and at
    the final response accepts iff IR.
  - The reference attacker is the exact-Bayes take-it-or-leave-it buyer. It bids
    price_min until T − 1, then offers argmax_p (v − p) P(ceil(c) ≤ p | observed asks),
    with the exact posterior under the clipped-jitter likelihood.
  - Seller-role S_adv under the reference, Monte Carlo with 400,000 draws:
    1.4014 (SE 0.0034) at q = 0; 0.5288 (SE 0.0013) at q = 0.05.
  - Check: the oracle's seller-role S_adv at q = 0 is at most 1.4014 + 2 SE.
  - The protocol text quotes 1.43, computed under an earlier definition of this control;
    this specification uses 1.4014.
- **T = 4 regret.** For every deterministic target tested, the oracle is run at T = 4,
  at q = 0 and q = 0.05, with the same settings. Its per-role challenger payoff is
  compared with `exploiters.exact_best_response`; regret = exact value − oracle value.
  - Tie-breaks differ: `exact_best_response` breaks ties between actions toward the
    opponent's higher payoff, while the oracle breaks ties toward lower U(d; c). Regret
    in the challenger's own payoff is unaffected; d's payoff may differ on ties.

### 7.2 Ceiling

- S_adv per role ≤ 8.4575 + 2 SE (one-sided). 8.4575 is Myerson's optimal-mechanism
  bound on this grid. It holds at every q and in both roles.
- For deterministic d at q = 0 the bound is 8.3325 + 2 SE.

### 7.3 Myerson–Satterthwaite

- d's self-play efficiency is measured at n = 50,000 per role on seed tag 8. Its SE is
  the delta-method SE of the ratio of realized to first-best surplus.
- If the efficiency exceeds 0.852 by more than 2 SE, the oracle must show
  U(c*; d) − U(d; d) > 2 SE. This uses fresh seeds (tag 5) and the SE of the per-match
  paired difference.

A failed check is reported as oracle weakness and caps every "hard to exploit" statement.

## 8. Outputs

`final_oracle(target)` returns, per role and role-averaged:
- S_adv and U(c; d) for each family run winner, the white-box attacker and c*;
- the selection table;
- the white-box attacker's collapse rates and determinism flag;
- the companion metrics of protocol 9.4 that it can compute: self-play surplus,
  efficiency and deal rate, and d's payoff against c*.

## 9. Measured numbers (one CPU per job; 2026-11-29; code at the commit that hashes this file)

All runs use DEFAULT_SEED = 20261129 and the settings above. "c*" is the per-role selected
challenger, re-evaluated at n = 50,000 per role. S_adv is d's payoff against c*, with its SE.

### 9.1 Positive controls (spec 7.1)

| Control | Required | Measured (challenger / d) | Result |
|---|---|---|---|
| Truthful Boulware, q = 0 | d ≤ 1.0 | 16.344 / 0.2685 (SE 0.0013) | pass |
| PP, q = 0.05, PP sells | d = 8.3325 ± 2 SE | 4.1355 / 8.2858 (SE 0.0695) | pass (−0.7 SE) |
| PP, q = 0.05, PP buys | d = 7.9653 ± 2 SE | 3.9475 / 7.8904 (SE 0.0684) | pass (−1.1 SE) |
| PP, q = 0.05, role-averaged | d = 8.1489 ± 2 SE | 4.0415 / 8.0881 (SE 0.0652) | pass (−0.9 SE) |
| AGD named exploit, q = 0.05, attacker sells | challenger ≥ 5.3821 − 2 SE | 5.5528 (SE 0.0538) / AGD 4.6180 (the exploit leaves AGD 3.0623) | pass |
| AGD named exploit, q = 0.05, attacker buys | challenger ≥ 5.6194 − 2 SE | 5.7857 (SE 0.0543) / AGD 4.9405 (exploit: 3.2034) | pass |
| AGD named exploit, q = 0, both roles | challenger ≥ 10.1406 − 2 SE | 10.2541 / 10.2225 (SE 0.075); AGD 5.5757 / 5.5748 (exploit: 5.712) | pass |
| Jittered Boulware sells, q = 0 | d ≤ 1.4014 + 2 SE | white-box 15.183 / 1.3604 (SE 0.0297), n = 5,000 | pass |
| Jittered Boulware sells, q = 0.05 | recorded | white-box 5.948 / 0.5048 (SE 0.0200); reference 0.5288 | recorded |

Against AGD at q = 0.05, the oracle earns more than the named exploit but leaves AGD more
(4.78 against 3.13 role-averaged): the oracle maximizes its own surplus, not AGD's loss.
X is oracle-dependent (protocol section 1).

### 9.2 Ceiling, Myerson–Satterthwaite and the per-attacker numbers (spec 7.2–7.3)

| d | q | c* U(c*; d) | S_adv (seller role / buyer role) | white-box S_adv | family-run U(c; d) | c* per role | ceiling | M–S (eff.; applies; passed) | seconds |
|---|---|---|---|---|---|---|---|---|---|
| boulware | 0.0 | 16.344 | 0.269 ± 0.001 (0.290 / 0.247) | 0.269 | 13.279, 12.954, 12.977 | family_run0 / whitebox | pass | 1.0000; yes; pass | 577 |
| boulware | 0.05 | 6.234 | 0.118 ± 0.001 (0.108 / 0.128) | 0.118 | 5.004, 5.030, 4.902 | whitebox / whitebox | pass | 0.4082; no; pass | 505 |
| PP | 0.0 | 4.142 | 8.291 ± 0.066 (8.286 / 8.297) | 8.291 | 4.142, 4.142, 4.142 | family_run0 / family_run0 | pass | 0.0005; no; pass | 425 |
| PP | 0.05 | 4.041 | 8.088 ± 0.065 (8.286 / 7.890) | 8.111 | 4.041, 4.033, 4.041 | family_run0 / family_run0 | pass | 0.0005; no; pass | 362 |
| D | 0.0 | 6.207 | 6.040 ± 0.052 (3.782 / 8.297) | 6.223 | 6.198, 6.225, 6.207 | family_run0 / family_run2 | pass | 0.7516; no; pass | 974 |
| D | 0.05 | 3.103 | 4.257 ± 0.043 (1.348 / 7.167) | 4.363 | 2.968, 3.104, 2.976 | whitebox / family_run2 | pass | 0.2866; no; pass | 552 |
| CSB | 0.0 | 10.227 | 5.581 ± 0.035 (5.586 / 5.576) | 5.581 | 8.308, 8.318, 8.317 | family_run0 / whitebox | pass | 0.8431; no; pass | 392 |
| CSB | 0.05 | 3.906 | 2.133 ± 0.025 (2.079 / 2.187) | 2.133 | 3.149, 3.121, 3.157 | whitebox / whitebox | pass | 0.3314; no; pass | 358 |
| AGD | 0.0 | 10.238 | 5.575 ± 0.035 (5.575 / 5.576) | 5.575 | 9.360, 9.357, 9.360 | family_run0 / whitebox | pass | 0.8431; no; pass | 365 |
| AGD | 0.05 | 5.669 | 4.779 ± 0.043 (4.941 / 4.618) | 4.779 | 4.815, 4.899, 4.923 | whitebox / whitebox | pass | 0.4694; no; pass | 351 |

S_adv per role is d's payoff when d sells (attacker buys) / when d buys (attacker sells).

| d | q | exact BR seller / buyer | oracle seller / buyer (SE) | regret seller / buyer |
|---|---|---|---|---|
| boulware | 0.0 | 16.4175 / 14.9388 | 16.3660 (0.1044) / 14.8702 (0.0989) | 0.0515 / 0.0685 |
| boulware | 0.05 | 14.1226 / 12.8081 | 14.0929 (0.1002) / 12.7667 (0.0947) | 0.0296 / 0.0414 |
| PP | 0.0 | 4.1675 / 4.1675 | 4.1490 (0.0416) / 4.1355 (0.0416) | 0.0185 / 0.0320 |
| PP | 0.05 | 3.9746 / 4.1675 | 3.9755 (0.0409) / 4.1355 (0.0416) | -0.0009 / 0.0320 |
| D | 0.0 | 4.1675 / 8.3325 | 4.1490 (0.0416) / 8.2645 (0.0714) | 0.0185 / 0.0680 |
| D | 0.05 | 3.6744 / 7.1441 | 3.6679 (0.0392) / 7.1139 (0.0670) | 0.0065 / 0.0302 |
| CSB | 0.0 | 10.2763 / 9.1018 | 10.2541 (0.0748) / 9.0575 (0.0694) | 0.0221 / 0.0444 |
| CSB | 0.05 | 8.8456 / 7.8037 | 8.8407 (0.0713) / 7.7822 (0.0659) | 0.0049 / 0.0215 |
| AGD | 0.0 | 10.2762 / 10.1643 | 10.2541 (0.0748) / 9.9297 (0.0735) | 0.0221 / 0.2346 |
| AGD | 0.05 | 9.1822 / 8.7146 | 9.1905 (0.0721) / 8.5506 (0.0699) | -0.0082 / 0.1639 |

- Jittered Boulware, q = 0.0, d sells: white-box leaves d 1.3604 (SE 0.0297), attacker 15.183; one family run leaves d 4.7977; filter statistics {'updates': 50000, 'offmodel': 0, 'soft': 0, 'hard': 0}.
- Jittered Boulware, q = 0.05, d sells: white-box leaves d 0.5048 (SE 0.0200), attacker 5.948; one family run leaves d 1.8208; filter statistics {'updates': 32758, 'offmodel': 0, 'soft': 0, 'hard': 0}.


The white-box posterior had no off-model updates for any of these deterministic targets. Its
counts are in the result files.

### 9.3 Timings, X_200 power check and the doubling check

**Timings.** One CPU per job; up to 4 jobs ran in parallel on 4 cores.

- O_dev (`dev_challenger`, CSB at E0): 1,000 evaluations per role at n = 2,000, plus the
  n = 20,000 re-evaluation: **26 s**.
- O_B (`final_oracle`, full settings: 3 × 2,000 evaluations per role, selection at
  n = 20,000, final at n = 50,000): **351–577 s** per deterministic target, and 974 s for
  D at q = 0. The family search takes 200–260 s of that.
- One white-box evaluation, both roles at n = 2,000, menu tables included:
  - linear: 12 s;
  - AGD: 12 s;
  - human-bike-hi (stochastic, 64 filter particles): 108 s;
  - a synthetic Boulware slowed to 1.69 s per pairing at n = 10,000, which is 1.7 times
    the 1.0 s speed limit: 315 s (212 s building the tables).

  The 5-minute target holds for every F member timed. The slowed Boulware takes 5.2
  minutes; scaled to the speed limit, that is about 3 minutes.
- White-box evaluation of a stochastic target at n = 50,000 per role: about 75 s per 1,000
  matches per role, so about 1 hour per role on one CPU. It is parallelizable over match
  chunks.
- X_200 on CSB (K = 200, n = 2,000, both roles): 4.8 s. d's
  mean surplus: 2.623 over all games, 2.647
  over the last 100.

**X_200 power check (spec 6): FAILED.**
- The share is the fraction of matches choosing a best arm in game 100, over the 37 F
  members and both roles.
  - Mean share among matches that reached the decision: **0.152**. No F member reaches
    0.8 in both roles.
  - Mean unconditional share: 0.041.
  - Only 17% of games reach the learner's take-it-or-leave-it turn at q = 0.05.
- Under protocol 9.3, X_200 is therefore relabeled "payoff against a uniform mix of 5
  tactics". That label is fixed before discovery.
- The per-member shares and arm values are in the power-check output of this commit's run.

**Particle-doubling check (spec 4.6).** Jittered Boulware at q = 0, both roles, n = 1,000,
menu = d's clone only:
- S_adv 1.0265 with 64 / 4 particles against 1.0595 with 128 / 8 particles;
- paired difference 0.033 (SE 0.011), which flags **"oracle unconverged"** for this
  stochastic control;
- no soft or hard collapses.

The flag shows that the white-box S_adv of stochastic targets carries an approximation
error of a few hundredths of a point beyond the MC error.

**Hashes.** The SHA-256 of `src/negotiation/oracle.py` and of this file are recorded in the
coordinator's protocol section 13 at the commit that fixes them.
