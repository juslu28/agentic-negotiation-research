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
