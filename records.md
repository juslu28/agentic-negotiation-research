# Records (w3)

Starting philosophy: learning and evolutionary design (strategy families plus
search, ensembles, meta-strategies). All payoffs are in E0 surplus points,
role-averaged. S = 2/3 * mean over L_F (22 opponents) + 1/3 * mean over H_F
(24 human-calibrated profiles).

## Ideas (at least 15, before any code)

Written 2026-11-29 ~17:00 UTC after reading the brief, `core.py`,
`docs/infrastructure.md`, `research/theory.md` and every member of F
(baselines, theory delegates, literature agents, human model).

Observations from reading F that drive the ideas:
- Most F members accept an offer at least as good as their OWN NEXT counter
  (AC_next): time-dependent tactics, CSB/AGD, WSLS, aspiration, Gahboninho,
  Nash seeker. Their offers are deterministic functions of (clock, own value)
  and therefore predictable once a few offers are seen.
- Breakdown risk (q = 0.05 per rejection) makes every extra round cost ~5% of
  the remaining deal value; a deal at turn tau survives 0.95^(tau-1).
- The seller's opening (t = 0) is free: no breakdown draw precedes the
  buyer's answer at t = 1.
- Several opponents reveal their private value in their opening (hardliner
  r +/- 25, PP and AGD posted price, GD's EV-maximizing ask, Nash seeker,
  human variant B lists at cost/theta, human buyers counter at rho*min(R, v)).
- Humans (H_F, 1/3 weight) accept with a logit probability that falls with the
  gap relative to the seller's opening R, and walk with a hazard that rises by
  round: they reward firm, early, near-limit offers.

1. **PRED-MATCH (predict the opponent's next counter and offer exactly it).**
   Against AC_next opponents an offer equal to their next counter is accepted
   one turn earlier than waiting for that counter, saving a breakdown draw; and
   by predicting the whole future path I can choose the deal turn tau that
   maximizes (1-q)^(tau-1) * surplus. Rationale: converts predictability of
   the most common acceptance rule into surplus.

2. **INFER-R (fit a Faratin curve to the opponent's offers).** Two moving
   offers identify (psi, r) of a0 + (r - a0) * clock^(1/psi) with a0 the
   extreme. Knowing r gives the opponent's reservation; as buyer I can then
   make the final take-it-or-leave-it offer at T-1 exactly at r when the
   opponent is truthful at the deadline (generalized white-box exploiter),
   but only when that beats earlier trade after the breakdown discount.
   Rationale: robust to any psi / shading, not a fingerprint of F's psi values.

3. **SCREEN (dynamic posted pricing against acceptors).** Opponents that
   accept any IR offer (naive acceptor) or an IR threshold reveal their value
   through counter-offers. Run a descending-price schedule: open at the
   Myerson posted price for the prior, update the posterior on the opponent's
   counter, re-price. Rationale: sequential screening beats a single posted
   price when each round costs only 5%.

4. **GD-THRESHOLD (exploit expected-value acceptors).** The Gjerstad-Dickhaut
   trader accepts an offer whose gain is at least (1-q) times the EXPECTED
   value of its best own offer, which is far below its own ask (e.g. a seller
   with c = 21 asks 60 but accepts ~36). Detect the signature (opening near
   the Myerson posted price, belief-driven moves) and bid just above the
   EV-acceptance threshold. Rationale: large, specific gain on one L_F member;
   the mechanism (EV acceptance) is generic to belief traders.

5. **FIRM-HOLD (let decaying aspirations come to me).** Aspiration adaptation,
   WSLS and Gahboninho treat my concessions as "success" (raising their
   aspiration) and my firmness as "failure" (lowering it). Holding a fixed
   demand makes their aspiration decay until they accept my standing offer.
   Rationale: non-concession is a best response to reinforcement-style
   opponents; their own concessions also reveal their reservation.

6. **HUMAN-GAP (exploit the human logit).** Open at the extreme (sets the
   reference R and the smallest gap fraction), infer the human's value from
   its first counter (b1 = rho * min(R, v), rho quantiles in the profile
   file), then hold a firm offer just inside the inferred limit so the
   accept probability is high while the deal stays early (walk hazard rises
   by round). Rationale: H_F is a third of S and these agents accept MY
   standing offer probabilistically.

7. **CLASSIFY-SWITCH (meta-strategy: opponent classifier + specialists).**
   Use the first one or two opponent offers (equal to the extreme? a posted-
   price signature round((100 + c)/2)? a stall at price_min? a jump size?)
   to classify the opponent into behavioral clusters and route to a
   specialist policy (ideas 1-6, 8, 13, 14). Tune routing thresholds and the
   specialists by search. Rationale: F is heterogeneous; no single static
   policy best-responds to all of it.

8. **DEADLINE-POWER (Stahl last-offer advantage, used selectively).** As buyer
   against stubborn opponents that accept any IR final offer (D seller,
   Boulware-like tactics) wait and make the final TIOLI at T-1; as seller
   against the D buyer (bids price_min until T-1) simply wait and accept its
   final bid. Rationale: the last proposer takes most of a known surplus, but
   breakdowns cut deals to 37.7% by T, so use it only where early trade is
   impossible or worse.

9. **POSTED-HOLD (robust fallback).** Open at the Myerson posted price,
   concede Boulware-like toward a Chatterjee-Samuelson-shaded target, accept
   AC_next. Rationale: a safe default for unrecognized opponents, low
   exploitability, anchor of the ensemble.

10. **EVO-FAMILY (my own richer family + evolutionary search).** Build a
    30-40 parameter family that contains the modules above with continuous
    switches (offer curve, inference, matching, holding, screening, timing)
    and run CMA-ES / (mu, lambda)-ES on S through the harness with common
    random numbers, then re-score the winners on a fresh seed at larger n to
    remove the winner's curse. Rationale: the control arm searches the
    26-parameter family; a strictly richer family plus the same search should
    dominate it.

11. **RACING (successive halving for candidate selection).** Score many
    candidates cheaply (small n, then full n only for survivors) with common
    random numbers; budget goes where the decision is close. Rationale: 100M
    games is ~540 full evaluations at n = 2,000; racing multiplies that.

12. **EXACT-TUNE (noise-free tuning on deterministic opponents).** My
    deterministic candidates can be scored exactly against the 21
    deterministic L_F members (`evaluate_exact`), so small parameter changes
    can be compared without simulation noise; simulation is then needed only
    for H_F and PonPoko. Rationale: removes noise from the 2/3-weight stratum.

13. **TFT-STEER (mirroring opponents).** Absolute TFT mirrors my concessions
    point for point and relative TFT mirrors gap fractions; both converge near
    the midpoint of the two openings. Open at the extreme, concede in a way
    that makes the mirrored concession large relative to mine (e.g. one early
    concession then firmness), and accept their mirrored offers. Rationale:
    reciprocity opponents can be steered by the shape of my concessions.

14. **FOCAL-ANCHOR (midpoint-based opponents).** Schelling focal point (midpoint
    of the openings rounded to G), split-the-difference (midpoint of the last
    offers), Nash seeker (midpoint of reservations estimated from the IR-
    consistency of MY offers) and Zeuthen all reward an extreme opening and
    low revealed offers. Keep my offers uninformative (extreme) until I can
    accept or match their focal demand. Rationale: anchoring shifts the
    midpoint in my favour at no cost.

15. **COMMIT-SWITCH (conditional final-response commitment).** Accept any IR
    final offer by default (dominant against fixed opponents), but commit to a
    shaded threshold when the buyer has stalled at non-serious offers (the
    deadline-TIOLI signature of code-aware challengers). Rationale: near-ties
    in S are broken by exploitability, and challengers attack the leader.

16. **FREE-OPENING (seller opening as a screening device).** The seller's
    t = 0 ask costs no breakdown draw; acceptor-type buyers take it at t = 1.
    Choose the opening to maximize immediate acceptance value plus the
    continuation value (posted-price-like for acceptors, extreme for anchoring
    opponents) - a learned trade-off. Rationale: free information/option.

17. **ROBUST-POOL (generalization checks with my own perturbed opponents).**
    Besides F, evaluate finalists against my own perturbed opponents (other
    psi, other shading, noisier human-like agents) passed as extra specs to
    the harness, so the selected strategy does not depend on exact F
    fingerprints. Rationale: the study's question is held-out surplus.

18. **PEER-COEVOLVE (after generation 0).** Play candidates against the
    published black-box peers and challengers through the harness; check that
    the recognizer does not misroute peers and that the leader cannot be
    cheaply exploited; use replicator dynamics on the published matrix.
    Rationale: co-evolution, exploitability tie-break.

19. **ENSEMBLE-BY-ROLE (asymmetric policies).** The buyer has the last offer,
    the seller the free first offer; tune separate parameter vectors per role
    (S averages the roles, so each role can be optimized independently).
    Rationale: doubles the policy space at no cost in robustness.

## Plan

Implement first a model-based adaptive delegate that combines ideas 1, 2, 5,
6, 8, 9, 14, 16 behind a light classifier (7), with tunable parameters (10,
19); calibrate with exact evaluations on deterministic L_F (12) and
simulation on H_F; tune by evolutionary search with racing (11).

## Log

### 2026-11-29, generation 0 (all evaluations through the ledgered harness; S = 2/3 L_F + 1/3 H_F)

Note: the clone moved to workspace/w3 at 21:03 UTC (coordinator). All numbers
below are role-averaged surplus points. Absolute S depends strongly on the
evaluation seed (all opponents share the same value draws), so candidates are
compared on the SAME seed (common random numbers) and winners are re-scored on
a fresh seed.

**Implementation: `strategies/w3_adapt.py` (W3Adapt)**, ideas 1, 2, 3, 8, 14, 16:
- opens at the own extreme; fits a family of curves to the opponent's offers
  `o_j = E + (R - E) F_kj` by least squares (12 Faratin curves psi in
  0.1..8, later also staircases with steps 0.05/0.1/0.2 per own turn or per two
  own turns), Bayesian weights over shapes (Gaussian residuals, sigma);
- trust the fit only with >= 2 off-extreme offers, small RMS residual, a minimum
  move and no stall;
- planner: accept now vs. match the predicted offer at each future opponent
  turn (an AC_next opponent accepts its own next counter), discounted by
  (1 - q) per rejection; buyer's final take-it-or-leave-it valued from the fit;
- untrusted: acceptance threshold (fraction of own room, falling with the
  clock); stall rule (accept a stuck non-extreme offer, or meet halfway);
- buyer's last bid: argmax of (v - p) * [w * 1(p >= R_hat + m) + (1 - w) *
  P(r_s <= p | r_s <= min ask)] (mixture of fit belief and truncated prior).

Results (n = 400, seed 11 unless noted):
- v1 (hold snapped back to the extreme): S 4.88 at n = 100. Bugs: retractions
  that TFT mirrors (0 deals as seller vs TFT), threshold rule overriding the
  planner, probe margin with the wrong sign.
- v2 (planner-only when trusted, monotone offers, fixes): S 6.297
  (L 4.82, H 9.26). Per-turn reservation probe: +3.2 naive acceptor, +1.7
  optimal stopping, but -4.9 aspiration (each probe is a concession that
  raises its aspiration).
- reciprocity probe (idea 13) for opponents stuck at their extreme: first
  version had the mirror-check sign reversed (no effect); fixed: TFT-absolute
  2.62 -> 5.17, TFT-relative 1.85 -> 2.94; S 6.41. Probe-once (probe = 2): S
  6.449 (aspiration 0.71 -> 3.42, naive 9.69 -> 8.86).
- ES (idea 10), 3 x 12 at n = 400: S 6.45 -> 6.68 on the search seed;
  confirmed 6.656 on fresh seed 31 (n = 1000). Gains are mostly H_F (lower
  acceptance thresholds: humans walk from their 3rd response on).
- v3/v4: probe retraction (a held high probe bid was later accepted by
  Boulware-type opponents when their curve passed it): +0.065 S (Boulware
  3.99 -> 4.92, CSB 2.65 -> 3.15, bluffer 2.45 -> 3.04). Relative concession
  schedule (g < 1): worse (-0.07 to -0.2), left off. Staircase shapes and a
  match-failure flag: no measurable effect on aspiration/WSLS.
- Speed: the firewall measures process time; BLAS matrix products ran
  multithreaded and inflated it ~4x (1.43 s). Removing them: 0.222 s. v4 passes
  the full firewall.
- ES on v4, 8 x 14 at n = 1000, seed 41: 7.098 -> 7.189. Fresh seed 51,
  n = 2000: start 7.271, top1 7.339, top2 7.332, top3 7.333, top1 with
  plan_w = 1: 7.240 (L +0.05, H -0.40).
- Gen-0 candidate `strategies/w3_g0a.py` (W3G0A) = v4 with top1 baked in:
  S 7.339 (L 5.526, H 10.964) on seed 51, n = 2000. Weak cells (seed 51):
  WSLS 1.80, PonPoko 2.41, D 2.57, TFT-relative 3.05, aspiration 3.69, PP 3.79,
  bluffer 4.0, CSB 4.09, AGD 4.09, Zeuthen 4.17, GD 4.97.
- v5 (`strategies/w3a_v5.py`): (a) separate planner weight for exact fits
  (RMS <= 1 point and >= 3 off-extreme offers: deterministic opponents)
  so deterministic curve-followers get plan_w ~ 1 while noisy (human) fits keep
  the ES-tuned plan_w ~ 0.85; (b) idea 4, expected-value acceptors: from GD's
  code, its first bid ~ r/2 implies it accepts asks >= r - (1-q) * max EV
  (~ r - 0.95 r^2/400). As seller, ask that at t = 2 when 10 <= b1 <= ~48.
  Same-seed (51) test: gd_sell +0.031 (GD 4.97 -> 6.64, Zeuthen 4.17 -> 4.57,
  H -0.08), exact branch +0.022 (linear 5.94 -> 6.23, conceder +0.24), both
  7.391 vs 7.341. Without the lower bound on b1, gd_sell wrecked `linear`
  (its first bid floor(r/19) looks like r/2 of a tiny r): 5.94 -> 2.90.
  The buyer-side analogue (first bid at the GD threshold implied by the
  opening) gains +2.6 on GD but costs H -0.36 (human-B sellers concede less
  to a higher first bid): left off.
- v6 (last-turn acceptance only by the final-offer value): no gain
  (7.382 vs 7.392); WSLS unchanged at 1.81. Ablations vs WSLS only: removing
  the threshold/stall acceptance raises it 1.81 -> 2.36; probe off raises the
  buyer role 1.98 -> 3.14 but lowers the seller role. WSLS still takes most of
  the surplus (opp_mean 6.5 when I buy): open problem for generation 1.
- ES on v5 (6 x 14, n = 1000, seed 61): 7.420 -> 7.452. Fresh seed 71,
  n = 2000: W3G0A-equivalent 7.220, v5 start 7.286, v5top1 7.318, top2 7.318,
  top3 7.312.
- Sensitivity configs (v5top1, n = 500, seed 93): E0 7.18, S1 (q = 0) 10.09,
  S2 (q = 0.10) 5.98, S3 (double scale) 14.92 = 2.08 x E0 (scale-invariant).
- v7 (a one-step pause explained by an exact fit is not a stall): worse
  (7.228 vs 7.318, seed 71); WSLS unchanged. Rejected.
- Second ES round on v5 (6 x 14, n = 1000, seed 81): 7.769 -> 7.805 (plan_w
  pushed to its 0.8 bound). Fresh seed 91, n = 2000: v5top1 7.375, b_top1
  7.408, b_top2 7.399, b_top3 7.396, b_top1 with plan_w 0.75: 7.411 (within
  noise; trades L for H).

**Generation 0 submission**
- `strategies/w3_g0b.py` W3G0B (main): v5 with b_top1 baked in. Seed 91,
  n = 2000: S 7.408 (L 5.517, H 11.190; seller 8.66, buyer 8.30). L_F cells:
  split 11.84, naive 8.96, Nash 8.89, OptStop 8.65, conceder 8.22, GD 6.75,
  hardliner 6.73, Schelling 6.37, TFT-abs 5.99, linear 5.71, Gahboninho 5.63,
  Boulware 5.50, Zeuthen 4.61, AGD 4.04, PP 3.88, CSB 3.61, bluffer 3.52,
  aspiration 3.28, TFT-rel 2.87, PonPoko 2.53, D 2.28, WSLS 1.49.
  H_F: variant B 11.6-13.4, variant A 9.1-10.8.
- `strategies/w3_g0a.py` W3G0A (second): v4 with the first ES optimum
  (about 0.1-0.19 lower S than W3G0B on common seeds); kept for arena contrast.
- Budget used so far: ~43M of 100M games (all through the ledger).

Open problems for generation 1: WSLS (opponent takes most of the surplus),
D buyer (descending ask schedule), TFT-relative (meet point far from the
midpoint), aspiration (probe conflict), PP/AGD/CSB/bluffer (early
acceptance and endgame), a human-vs-deterministic detector so thresholds and
plan weights can differ by opponent type.

### 2026-11-29 22:02 UTC, housekeeping (audit note)
Following the coordinator's instruction to keep all files inside the clone, I
moved my helper files from the session scratchpad into `tmp/`. The scratchpad
turned out to be shared: the move also caught four files I did not create
(`prof.out`, `tables.py`, `w1_fw_full.txt`, `w1_prof.out`). I did not open or
read them and moved them back unchanged (timestamps preserved) within a
minute. From now on every file I create stays in this clone (`tmp/`, `runs/`).

### Generation 1 (opened 2026-11-29 ~22:00 UTC; usage-limit pause 22:10-02:03 UTC; closes 04:55 UTC)

Gen-0 arena (n = 5000, secret seed): w1:w1_stahl 7.356 (leader; rescore
n = 20000: 7.413), w2 7.271 (7.314), w3_g0b 7.173 (7.225), w3_g0a 7.094,
w4 7.046. The O_dev challenger (CMA-ES over the 26-parameter family) cut the
leader to 3.02 (X_dev 4.39). Per-opponent comparison with the leader (my
W3G0B vs w1): I lose on naive acceptor as seller (8.56 vs 12.17), on
time-dependent sellers when I buy (Boulware 4.70 vs 5.98, linear 4.98 vs
6.18, bluffer 3.25 vs 4.20), aspiration as seller (3.24 vs 5.96), WSLS as
buyer (1.57 vs 4.26), Gahboninho (-1.0); I win on GD (+2.1), conceder
(+0.6), Zeuthen, TFT-relative.

Trace analysis (published traces, my own games):
1. Matching bug: the planner chose "match the opponent's next offer" by
   comparing matching options only, ignoring the final take-it-or-leave-it
   option, so late in the game it offered up to my own value (e.g. bid 59 =
   floor(v) vs Boulware at t = 17).
2. Shape-averaged reservation estimates are biased (naive buyer with r = 99:
   my probe ask 78, the leader asked 95).
3. Aspiration buyers concede at their first bid (0.1r, 0.2r, ...): a
   staircase starting at d was missing from the shape family.
4. Probes and the seller's last ask are concessions that raise
   reinforcement opponents' aspiration (aspiration buyer's final bid fell);
   the leader simply holds and makes precise final offers.

v8 (`strategies/w3a_v8.py`): consistent-interval estimation. For each
shape, the opponent's offers bound its target R through its rounding
(buyer rounds down, seller up; tolerance int_tol); the best consistent shape
(min SSE) gives [R_lo, R_hi]; "exact" if narrower than int_w with >= 2
informative offers. Exact fits: probe at the safe end (+ margin, Faratin
shapes only), match only at the safe predicted offer and only if it beats
every other option including the final offer, final bid at the interval's
upper end, seller's last ask only for exact Faratin fits. Off-by-one
staircases added.
Same-seed tests (seed 91, n = 2000; W3G0B = 7.408):
- v8 all on: 7.417 (Boulware +0.84, naive +2.6, bluffer/CSB/aspiration up;
  optimal-stopping -2.6, linear -0.85, WSLS -0.67).
- probe margin 1.5: 7.444; 3.0: 7.481 (optimal stopping rejects offers with
  zero utility for it but accepts small positive utility early).
- Union of all consistent shapes' intervals everywhere: 7.24 (intervals too
  wide). Cause of the linear loss: a 0.1-per-turn staircase with a rescaled
  target reproduces a linear seller's path exactly (r = 30 linear == staircase
  with R ~ 26.5), so the best-fit choice is arbitrary and a final bid at the
  staircase's R is rejected. Fix: union only for the final bid and the
  seller's last ask, best shape elsewhere: **7.5175** (L 5.673, H 11.206;
  linear 5.86, OptStop 8.96, naive 10.91, Boulware 6.11).
- v9 (`strategies/w3a_v9.py`): the least-squares sums and the consistent
  intervals are updated incrementally (one new opponent offer per turn),
  identical results to v8 (S 7.5175 on seed 91), speed 0.419 -> 0.292 s.
- Against the gen-0 peers (black box, n = 2000, seed 121): v9 vs w1_stahl
  5.98 (W3G0B 5.61), vs w2 3.52, vs w4 2.89; self-play of my holders is poor
  (2.2, deals only at the deadline), which matters for A only.
- WSLS ablations (v9, seed 91): the exact final bid is what hurts WSLS
  (x_final 0: buyer role 1.06 -> 2.72), but x_final is net positive over F
  (+0.012 S). Unresolved; WSLS stays the largest single gap (leader 3.00).
- Human per-role comparison (gen-0 arena): my main human gap is the buyer
  role vs human-B sellers (13.09 vs w1 13.65). Traces: humans drop to their
  floor and then walk at their third response (round-3 walk hazard); every
  worker missed e.g. asks 87, 74, 53 (c = 52.5) followed by a walk. A
  human-aware acceptance rule before the walk-prone responses is the next
  idea.
- ES on v9 (6 x 14, n = 1000, seed 101): +0.03. Fresh seed 111, n = 2000:
  v9 with W3G0B parameters 7.078, top1 7.112, **top2 7.114**, top3 7.111;
  W3G0B itself 6.967 on the same seed.

**Generation 1 submission**: `strategies/w3_g1a.py` W3G1A (v9 + top2
defaults; S 7.114 vs W3G0B 6.967 on fresh seed 111, n = 2000), plus W3G0B
kept active for contrast. W3G0A retired.

### Generation 2 (opened ~02:48 UTC; usage-limit pause 02:52-07:03; closes 09:59 UTC)

Gen-1 arena: w2_adaptive_g1 7.519 (rescore 7.325, new leader; beat w1 by
0.102 > 0.1), w1_stahl_g1 7.283, w4_probe_b 7.208, my W3G1A 7.354 arena /
7.164 rescore (4th), W3G0B 7.031. O_dev challenger: X_dev(w2) = 4.11.
Gaps vs the best other worker (role-avg): WSLS -3.6, aspiration -1.7, naive
-1.2, optimal stopping -1.0, split -1.0, Gahboninho -0.9, linear -0.6; humans
"-lo" profiles as seller ~-0.5, human-B as buyer ~-0.6. Pair statistics: vs
WSLS I pay 65.6 on average as buyer (others ~42) and sell at 22 (others
43-55); vs aspiration I sell at 44 around t = 15 (others 62-67 at t ~ 19-20).

v10 (`strategies/w3a_v10.py`): determinism detector (some shape explains all
offers within rounding): explained pauses are not stalls, plan weight for
deterministic opponents, no human threshold rule for them, two-step probe.
Fresh seed 131, n = 2000: W3G1A 6.897; v10 all on 6.787 (H -0.27: with 2-3
offers human paths often fit some shape exactly, so humans lose their
tuned treatment); det_inf 3: 6.886; two-step probe: naive +1.0 but optimal
stopping -1.6. Aspiration unchanged by every variant: my diagnosis was
wrong. Rejected.

Diagnostics (`w3tools/diag.py`): my candidate is evaluated through the
ledgered harness against an instrumented copy of an F member that only
records the public offer path, its own value and the outcome (end_game); its
behavior is unchanged and every game is budgeted.
- Instrumented traces vs aspiration: with only 2-3 offers a Faratin curve
  (psi = 1.5 or linear) and the aspiration staircase are both exactly
  consistent but imply different reservations (e.g. 24-28 vs 21), and the
  best-fit pick chose the Faratin shape, so I probed at a wrong price (asked
  21 from a buyer with r = 39; bid 33 to a seller with r = 21); each probe
  is also a concession that raises its aspiration.
- WSLS (unit test on a recorded history): two staircases are both exactly
  consistent with WSLS's path, "0.1 of room per two turns, r = 60" (true) and
  "0.2 per two turns, r = 80" (step size and reservation trade off). The safe
  union bid took the upper end (80), so I accepted its 80 ask instead of
  bidding 60.
- v11: buyer's last bid maximizes expected surplus over the consistent
  shapes (each shape: integer reservations uniform on its interval; prior
  weight 1 for Faratin curves and 0.1-step staircases, stair_w for other
  step sizes). Seed 131: 6.932 vs W3G1A 6.897 (WSLS 0.80 -> 1.98). Gating
  probes on shape agreement (union narrow) or on "no staircase consistent"
  kills the naive/optimal-stopping probes (9.77 -> 7.3): rejected.
- v12 (rejected): never-retracting probes (H -0.03); a drop bonus lowering
  the human threshold after a big concession (humans +0.03 H, but split
  -1.0 because its 50% halving looks like a big concession).
- v13: win-stay feeding. WSLS repeats its last move after a "win" (my offer
  improved for it by >= 1% of its room). As seller against an
  every-other-turn staircase buyer, ask just below its inferred reservation
  (0.1-step reading) and lower one point per turn (sticky once detected).
  WSLS 1.98 -> 3.24, S +0.038 (seed 131), no side effects.
- Fresh seed 151 (n = 2000): W3G1A 6.978; v13 with W3G1A parameters 7.051;
  v13 with the v11-ES parameters 7.080.
- v14: Gahboninho's concession curve (hold the extreme until clock 0.2 or 0.3,
  then 1 - (1 - z)^2) added to the shapes; its code tracks the utility of my
  best offer and requires at least that at the end, so matching offers above
  its reservation made my exact final bid fail: no matching against that
  shape. Gahboninho 5.37 -> 6.11; S 7.101 (seed 151). Seller-only probe gate
  psi <= 1.2 (aspiration's first-two-bid ratio 2 vs linear 3): +0.003.
- v15: human-B floor rule. Human-B sellers open at about cost/theta
  (theta 0.55-0.75); if a seller opened below the top of the range and its
  counter fell to <= 0.85 of its opening, it is probably at its floor, so
  the buyer accepts at t = 3 (and t = 5) before the walk-prone responses.
  Seed 151: H +0.13, S +0.044, L_F unchanged.
- ES on v14 (5 x 14, n = 1000, seed 161): 7.685 -> 7.720.
- Fresh seed 171, n = 2000: W3G1A 6.874; v15 start + floor 7.004; **v15
  ES-top1 + floor 7.012**; ES-top1 without the floor rule 6.973.

**Generation 2 submission**: `strategies/w3_g2a.py` W3G2A (v15 + ES-top1 +
floor rule): S 7.012 vs W3G1A 6.874 on fresh seed 171 (+0.138), with W3G1A
kept active. W3G0B retired.

### Generation 3 (opened ~07:54 UTC; usage-limit pause 07:54-12:02; closes 15:01 UTC; discovery ends 16:00)

Gen-2 arena: w4_probe_c 7.608 (rescore 7.537, leader), w3_g2a 7.598
(rescore 7.510, -0.027), w2_adaptive_g2 7.578 (7.525), w1_stahl_g2 7.574
(7.535), w3_g1a 7.423 (7.341). All four new candidates within 0.03 of each
other on the rescore; none beat the previous leader (w2_g1, rescore 7.508)
by 0.1. W3G2A has the best L_F in the arena except w1 (5.836 vs 5.908) and
the best A (7.191). O_dev challenger vs the leader: X_dev 5.51.
Gen-2 gaps to the best other worker (role-avg): aspiration -2.07, naive
-1.63 (seller side 10.60 vs w4 12.68: w4 asks exactly the lower end of the
interval, 76 and 57, where I ask 71 and 52 because of the tolerance/F
amplification and the 3-point probe margin), split -0.76, WSLS -0.72,
linear -0.53. Published traces: as seller vs aspiration I accepted its rising
bids early (45 at t = 12, 41 at t = 14) while w1 held and received the full
reservation at t = 20.
- Unit test on that history: at t = 12 the consistent shapes are the
  "staircase from d" with steps 0.1 (true, r = 76) and 0.05 (degenerate,
  reservation ~152); the tie went to the 0.05 row, whose reservation was then
  clipped to 100, so the predicted future bids were too low.
- v16: (a) a shape is inconsistent if its implied reservation lies outside
  the opponent's feasible range (public value grid); (b) best shape =
  argmin SSE + prior_tb * (1 - prior) (ties go to the higher prior).
  Fresh seed 181, n = 2000: W3G2A 7.435, **v16 7.496** (+0.060; aspiration
  3.95 -> 5.20, linear 6.02 -> 6.39); without (a) 7.486, without (b) 7.491.
  Tolerance 0 / smaller probe margins trade naive (+0.4 to +1.0) against
  optimal stopping (-0.8 to -1.8): rejected.
- v17: early linear-hypothesis probe. After the first informative offer a
  linear concession curve pins the reservation (seller: first bid
  floor(r/19) => r >= 19 b1, ask that at t = 2; buyer: second ask
  ceil(100 - (100 - r) 2/19) => bid the implied upper bound at t = 3).
  Rejected probes are retracted. Seed 181: +0.042 (naive 10.48 -> 12.12,
  optimal stopping +0.17, humans -0.008 H; the buyer-side part costs WSLS
  -0.6 because a bid above its reservation is a "win" that breaks its
  staircase, net +0.024). Planning value of the final offer from the
  best-shape interval instead of the union: no gain (rejected).
- ES on v16 (4 x 12, n = 1000, seed 191): 7.694 -> 7.706 (noise level).
- Fresh seed 201, n = 2000: W3G2A 7.235; v17 with W3G2A parameters 7.310;
  v17 + ES-top1 7.310; **v17 + ES-top2 7.321** (+0.086).

**Generation 3 submission**: `strategies/w3_g3a.py` W3G3A (v17 + ES-top2):
S 7.321 vs W3G2A 7.235 on fresh seed 201 (n = 2000); W3G2A kept active.

### Generation 4 (opened ~13:03 UTC; closes 16:00 UTC = discovery deadline)

Gen-3 arena (rescore n = 20000): w4_probe_d 7.458 (new leader, beat the
previous leader by 0.121), w1_stahl_g3 7.402, **W3G3A 7.388** (-0.070),
w2_adaptive_g3 7.354, W3G2A 7.306. An AI challenger (c00_hydra) scored 7.276
arena S. W3G3A improved on W3G2A by +0.082 on the rescore (fresh-seed dev
estimate was +0.086).
Gen-3 gaps to the leader w4 (role-avg, w4 - me): L_F net +0.37 summed over
22 opponents (WSLS +0.69, conceder +0.38, AGD +0.35), H_F net +2.81 summed
over 24 (mostly the "-lo" human buyers, my seller side). Published traces:
"-lo" human buyers open low (~0.65 v), inside my GD window; the GD ask fell
below my own cost and the IR clip turned it into an ask at my reservation
(sold at 60 with c = 59.5) while w4 asked ~bid + 40 and sold at 74-81.
- v18: the GD ask must leave >= gd_min_gain of my room. Seed 211: 0.1 ->
  +0.012 (0.02: +0.011, 0.2: +0.012); dropping the GD ask entirely: H +0.08
  but GD -2.5 (net -0.06). A relative ask (bid + g (100 - bid)) for first
  bids outside the GD window: no gain. Moving the GD ask to t = 4 behind a
  GD signature (second bid = first + 1-2): humans recover but GD/Zeuthen
  lose most of their gain (net -0.04). Kept only the margin rule.
- Final ES on v18 (3 x 12, n = 1000, seed 221): 7.408 -> 7.419 (noise level).
- Fresh seed 231, n = 2000: W3G3A 7.526, v18 start (W3G3A parameters +
  gd_min_gain 0.1) 7.539, ES-1 7.540, ES-2 7.541. The margin rule's gain
  replicates on two fresh seeds (+0.012, +0.013); the ES differences are
  noise, so the simplest version is submitted.

**Generation 4 submission**: `strategies/w3_g4a.py` W3G4A (v18 = W3G3A's
mechanism and parameters + positive-margin GD ask), with W3G3A kept active.

Open problems at the end of discovery: the GD-vs-human trade-off at the
seller's t = 2 (no early signature separates GD buyers from low-opening
human buyers), WSLS as buyer (disrupted by the buyer-side early probe),
conceder and AGD (about -0.35 each vs the leader), and the remaining
"-lo" human gap on the seller side.

## Final summary (discovery stopped after generation 4)

Final arena standing (gen-4 rescore, n = 20000): w4_probe_e 7.702 (leader),
w1_stahl_g4 7.570, **W3G4A 7.566** (-0.136), W3G3A 7.551, w2_adaptive_g3
7.494. W3G4A ranked 1st on the arena score A (which adds the peer stratum).
Budget used: 96.3M of 100M games, all through the ledgered harness (956
entries, 0 stale). Rescored S of my main entry by generation: W3G0B 7.225,
W3G1A 7.164, W3G2A 7.510, W3G3A 7.388, W3G4A 7.566 (each arena used a new
secret seed, so cross-generation levels are not comparable; within a
generation my new entry gained 0.08-0.15 over its predecessor).

**Strongest strategy: W3G4A (`strategies/w3_g4a.py`)**: W3Adapt v18 with
tuned defaults. It is my best on every common-seed comparison (+0.013 over
W3G3A on two fresh seeds; W3G3A was +0.082 over W3G2A on the arena rescore).

**What I tried and what worked (approximate S gains on common seeds):**
1. A model-based adaptive delegate (W3Adapt): open at the extreme; fit a
   family of concession shapes (12 Faratin curves, step staircases,
   Gahboninho-type quadratics) to the opponent's offers; plan accept-now vs.
   match-its-next-offer vs. final take-it-or-leave-it with the breakdown
   discount. First working version: S 4.9 -> 6.3 at n = 400.
2. Reciprocity probe for opponents stuck at their extreme (TFT), probe
   retraction, monotone offers: TFT 2.6 -> 5.2, Boulware/CSB/bluffer +0.5-0.9.
3. Evolution strategies over the thresholds (mainly lower acceptance
   thresholds against walk-prone human models): +0.2 to +0.3 early, then only
   +0.01 to +0.03 per round.
4. Exact consistent-interval estimation of the opponent's reservation from
   its rounding (v8/v9): +0.11, with the union of all consistent shapes for
   bids that must be accepted.
5. Expected-value final bid over the consistent shapes (v11), win-stay
   feeding for WSLS buyers (v13), best-tracking quadratic shape with no
   matching for Gahboninho (v14), a floor rule for cost-anchored human sellers
   (v15, H +0.13), range-consistent shapes with a prior tie-break (v16,
   aspiration +1.25), an early linear-hypothesis probe (v17, naive +1.6), a
   positive-margin expected-value-acceptor ask (v18).
6. Diagnostics were the turning point: published traces, instrumented copies
   of F members evaluated through the ledger, and unit tests replaying
   recorded histories through act() revealed concrete bugs (matching that
   ignored the final option, mis-signed mirror check, zero-surplus asks
   caused by the IR clip) that parameter search could not fix.

**What failed and why:**
- Relative concession schedules, last-turn-only acceptance, stall-trust,
  a determinism detector (v10: human paths of 2-3 offers fit some shape
  exactly, so humans lost their tuned treatment), probe gating by shape
  agreement (kills the naive/optimal-stopping probes), a drop bonus for big
  concessions (split's 50% halving triggers it), a relative t = 2 ask, and
  moving the GD ask behind a t = 4 signature.
- Root causes: (a) degeneracies: with few offers, step size trades off
  against reservation (staircases), and linear curves mimic 0.1-staircases;
  (b) F members that behave identically early but respond differently to the
  same move (naive vs optimal stopping, GD buyers vs low-opening humans,
  aspiration vs linear sellers); (c) ES gains shrank to noise once the
  structure was fixed.
- Process: usage-limit pauses cost about 12 hours of wall time.

**Caveats for held-out performance:** several gains exploit F-specific
mechanisms read from F's code (GD's expected-value acceptance, WSLS's
win-stay rule, Gahboninho's best-offer tracking, cost-anchored human-B
openings, 0.1-step staircases). The generic core (shape fitting with
consistency intervals, planner, expected-value final bid) should transfer
better; robustness was checked only on the public sensitivity configurations
(gen 0: q = 0, q = 0.10 and double scale were all sane and scale-invariant).
No novelty is claimed.
