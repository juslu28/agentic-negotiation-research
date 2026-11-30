# Records (w1)

Starting philosophy: game-theoretic and commitment (equilibrium reasoning,
commitment and obstinacy, reservation shading, end-game play).

## Ideas (at least 15, before any code)

Written 2026-11-29 ~17:05 UTC, after reading `worker_brief.md`, `core.py`,
`docs/infrastructure.md`, `research/theory.md`, `theory_tables.md` and the code
of every member of F (baselines, theory delegates, the 9 literature agents,
the human-calibrated model and its profile constants). No games run yet.

Key structural facts used below (from the code, E0):
* The buyer makes the last offer (t = T-1 = 19); the seller's final response
  (t = 20) is accept/walk. 15 of the 22 L_F members accept ANY individually
  rational (IR) offer at their final response (all Faratin tactics incl. the
  bluffer, naive, split, both TFTs, D, WSLS, GD, OS, AA, Zeuthen, Nash, and
  Gahboninho in its compromise mode). Exceptions: hardliner, PP, CSB, AGD
  (committed), Schelling (focal F), PonPoko (pattern threshold).
* Most L_F members' offers are a deterministic function of (t, own
  reservation) as long as MY offers are "non-serious" (beyond their
  reservation, so their clipped utility of my offers is 0): Faratin tactics
  (psi 0.2/1/5, shade 0 or 15), OS (= linear path), AA (A = 1 - 0.1k), WSLS
  (alternating concede/hold), Gahboninho compromise mode (quadratic).
  Their reservation can therefore be inverted from their offer path.
* Breakdown tax: a deal at turn tau survives with prob 0.95^(tau-1); a
  deadline deal keeps 37.7%.
* Human-calibrated opponents (H_F, 1/3 of S) are impatient: their walk logit
  jumps after their 2nd and 3rd own offers (walk prob ~25-40% per turn from
  their 3rd offer), acceptance is a logistic function of the relative gap
  x = gap / (seller's opening), and they never accept or offer beyond IR.

1. **Ståhl deadline buyer (last-offer TIOLI with inference).** As buyer, keep
   bids non-serious, infer the seller's reservation from its offer path with a
   model bank, then make the last offer at t = 19 at the highest reservation
   consistent with the path. Rationale: last-proposer power (Ståhl); most L_F
   sellers accept any IR final offer, so this captures the whole surplus at
   survival 0.377 instead of a small share earlier.

2. **Model-bank inversion of the opponent's reservation.** For each model m
   and each integer reservation r on the price grid, predict the opponent's
   offer at turn t; keep an [n, R] consistency mask per model and AND it with
   each observed offer. Exact for deterministic non-adaptive paths, cheap
   (vectorized), and it generalizes to held-out members of the same families
   when the bank covers parameter ranges (psi grid, shading grid).

3. **Optimal stopping on a predicted path (lock-in with AC_next).** Once a
   model and r are identified, predict the opponent's future offers and pick
   the turn maximizing (own surplus) x 0.95^(tau-1), including the deadline
   TIOLI option. Lock in a predicted price p_tau by offering exactly p_tau one
   turn earlier: AC_next opponents accept an offer at least as good as their
   own next counter, which saves one breakdown draw versus accepting later.

4. **Seller mirror: the penultimate ask.** As seller, ask high (non-serious),
   infer the buyer's planned final bid (its shaded reservation for Faratin
   buyers, r for AA, ...), and at t = 18 ask exactly that; AC_next buyers
   accept at t = 19 (survival 0.397). Otherwise accept the t = 19 bid at t = 20.

5. **Committed final response (C-S commitment) against code-aware TIOLI.**
   As seller, accept at the final response only offers at least a committed
   threshold above cost (between the C-S line (2/3)c + 25 and ceil(c)), so a
   challenger that infers c and bids ceil(c) at t = 19 gets nothing.
   Rationale: theory section 7 (CSB committed keeps 5.6 vs 0.44 uncommitted).
   Cost against fixed opponents: only buyers whose last bid lands in
   [c, threshold). Tune the threshold; possibly commit only when the buyer
   looked like a deadline player (bids ~ lo until t = 19).

6. **Reservation concealment (pooling offers).** Make my offer path
   independent of my own value until late (value-independent opening and
   schedule, separating only when IR binds), so neither an inferring opponent
   nor a challenger can invert my reservation. Equilibrium logic: information
   is bargaining power under incomplete information.

7. **Abreu–Gul obstinacy exploitation.** Against opponents that concede to
   obstinate players (AGD; also AA, WSLS, Gahboninho in their own ways), hold
   a fixed demand at the opponent's minimum acceptable price. AGD's opening is
   its posted price, which reveals c and hence its committed C-S target; a
   bid held exactly there triggers its AG concession after ~3 own turns plus
   the hazard (deal around t = 10-12, survival ~0.57 vs 0.377 at the deadline).

8. **Clipped-utility toughness.** AA, Gahboninho and OS measure my concessions
   in their utility clipped to [0, 1]; offers beyond their reservation have
   utility 0, so being non-serious keeps them in their softest modes (AA:
   A falls 0.1 per turn; Gahboninho: compromise mode with u_best = 0, final
   threshold 0; OS: low acceptance threshold). Make the default early offers
   non-serious against algorithmic opponents.

9. **OS quick-close.** OS accepts any offer with own utility >= a_k, and a_k is
   small (~0.04) once my offers are all utility 0 (sd floor 0.05). It plays the
   linear path, so once r is roughly known (t ~ 4-8) an offer at
   r + 0.05 (room) is accepted at once: survival ~0.8 with a small premium,
   much better than the deadline. Distinguish OS from linear by a probe offer.

10. **Fixed-demand detection → immediate acceptance.** Hardliner, PP, Nash,
    Schelling (after F is set), Zeuthen (holds at ~rhat - 1) and TFT stuck
    states never move. When the opponent repeats an offer (or its opening fits
    the hardliner/posted-price formula) and its final-response rule is the
    same demand, every round of waiting only costs 5%: accept immediately if
    IR and better than the deadline-TIOLI alternative (which is available
    against Zeuthen/Nash/TFT, not against hardliner/PP/Schelling).

11. **Schelling-focal anchoring.** The Schelling agent's focal point is the
    multiple of 10 nearest the midpoint of the two openings. An extreme
    opening (seller: price_max; buyer: price_min at t = 1) moves F to the
    midpoint of the range in my favour; then take F at the first chance.

12. **Coasian descending asks against non-revealing acceptors.** Against
    buyers that accept any ask below a private threshold w and reveal nothing
    (D: w = round(v/2) at any time; naive: w = floor(v)), screen with an
    optimal descending ask schedule (dynamic program over the prior of w with
    discount 0.95^2 per round), and take the t = 19 bid at t = 20 as the last
    resort. Use the opponent's bids to update the prior of w when they carry
    information (naive's linear bids reveal v within 19/t points).

13. **Human-calibrated fast close.** Detect human-like play (substantial first
    counter = rho1 x min(opening, v); random concession fractions; non-schedule
    offers) and close within 1-2 rounds: open at the extreme (it sets the
    reference R of the human's relative gap x = gap / R, so a high R makes
    a given gap in points look smaller), then offer the price maximizing
    surplus x P(accept | x) using the pooled DEV logit (development knowledge),
    and accept their counter when its surplus beats the discounted value of
    continuing given the rising walk hazard.

14. **Breakdown-aware acceptance (AC_continuation).** Accept the standing
    offer iff its surplus >= 0.95^2 x the expected surplus of the best
    continuation under the current model (or a generic estimate when no model
    fits). Replaces AC_next, which ignores the breakdown tax and over-holds
    against opponents that never move.

15. **Equilibrium fallback: C-S-shaded Boulware with AG concession.** For
    unknown opponents, a robust default: a Boulware-ish curve toward a
    Chatterjee–Samuelson shaded target with an Abreu–Gul concession to
    obstinate opponents (AGD is the best theory delegate at q = 0.05), but
    with breakdown-aware acceptance (14).

16. **TFT handling by one big concession.** TFT-absolute mirrors my concession
    in points; one jump to the midpoint of the openings makes it jump too,
    meeting near 48 (seller 95 after its initial 5). Compare with the
    deadline TIOLI (TFT accepts any IR final offer but hides r while stuck).

17. **Split-the-difference floor detection.** Split converges geometrically
    toward my firm offer until its floor (= reservation, margin 0) binds;
    detect the binding floor (offer differs from the predicted midpoint) and
    accept at its floor, or take it at the deadline (its final rule accepts any
    offer at least its floor).

18. **WSLS acceleration.** WSLS repeats CONCEDE after a "win" (my offer moved
    >= 1% of its room toward it, in clipped utility). Steady small concessions
    in its positive-utility region make it concede 10% of its room every turn
    instead of every other turn. Evaluate whether this beats non-serious play.

19. **Randomized commitment.** Draw the final-response threshold (and the
    deadline TIOLI margin) from a small distribution via self.rng so a
    code-aware challenger cannot pin the exact acceptance boundary; Myerson's
    bound allows randomized code to beat deterministic adapted surplus.
    (Costs exact-evaluation eligibility; use sparingly.)

20. **Generalization guard (model-consistency fallback).** Every exploit
    branch is gated on its model staying consistent with each new observation;
    on any mismatch fall back to the robust default (15). Keeps the strategy
    sane against held-out opponents that resemble but are not F members.

21. **Peer robustness (later generations).** Use the published black-box peers
    and challengers to test whether my reservation can be inferred and
    exploited; tighten concealment/commitment if so.

Prioritization for generation 0 (time box ~3 h): 2 + 1/3/4 (model bank and
end game), 8/10/11 (cheap special cases), 13/14 (human branch and
breakdown-aware acceptance), 5 (mild commitment) as a variant. Later:
7, 9, 12, 16-19.

## Generation 0 log

### Implementation: `strategies/stahl.py`, class `Stahl` (ideas 1-4, 8, 10, 13, 14, 20)
* Model bank of 21 deterministic opponent models (Faratin psi 0.2/1/5, bluffer
  shade 15, naive, CSB, AGD, PP, hardliner, AA, WSLS, OS, Gahboninho, Zeuthen,
  Nash, Schelling, split, TFT abs/rel, D, GD), each giving the opponent's
  offer and acceptance threshold at every turn for every value on the public
  grid, under the assumption that my offers sit at my extreme price
  ("non-serious"). Per game and model I keep the interval of opponent values
  consistent with all offers and rejections (thresholds and offers are
  monotone in the value; lookup tables make updates O(1) per game).
* Planner: accept now vs offer now (candidate prices: sure prices of the two
  heaviest models + 7 threshold quantiles of the heaviest model's interval,
  EV = d*gain*P(accept) + (1-P)*0.85*V_wait) vs wait (perfect-information
  value of the best later lock-in or the deadline TIOLI; current-uncertainty
  value for non-revealing models).
* Human-like fallback when P(human | offers) > 0.5 (likelihood of the
  gap-fraction concession model with pooled DEV kappa quantiles): one-step
  lookahead over 16 candidate offers with the pooled DEV accept/walk logit,
  IR uncertainty (cost below the minimum ask; buyer value from rho1 * min(R,
  v)), continuation = expected counter. Mixture "responsive human vs stubborn
  holder" updated by Bayes after rejections, concessions and repeats.
* Speed: 0.42 s per pairing (limit 0.5 s) after restricting the planner to
  alive (game, model) pairs with weight > 1e-4, flat gathers, and at most 4
  future turns.

### Results on F (harness, n = 2000, seed 2026, both roles; S = 2/3 U_L + 1/3 U_H)
| version | U_L | U_H | S | notes |
|---|---|---|---|---|
| v1 sure-price candidates only | 5.342 | 11.166 | 7.283 | TFT abs 0.13, TFT rel 0.24, D 0.87 |
| + EV-optimal quantile candidates, continuation 0.85*V_wait | 5.998 | 11.150 | 7.715 | naive 11.4, OS 8.7, TFT abs 6.0, D 2.7 |
| per-pair continuation (adaptive 0.3) | 5.773 | 11.168 | 7.571 | AA/WSLS up, naive/OS down: rejected |
| optimistic continuation minus adaptive penalty | 5.911 | 11.168 | 7.663 | rejected |
| v2 = 0.85*V_wait + stubborn/human mixture | 6.047 | 11.227 | 7.774 | PP 3.8, Nash 9.0, Zeuthen 4.4 |

Weak spots of v2: TFT-relative 2.05, WSLS as seller 1.88, D 2.70 (seller
1.82), PonPoko 2.81, PP 3.81, CSB/AGD 4.40, bluffer 4.58 (inherently
ambiguous with Boulware at r+15), GD 4.80.
| v2 + dynamic TFT tracking + reciprocal mode (relative TFT) | 6.065 | 11.228 | 7.786 | TFT rel 2.83 (buyer 4.08) |
| human_cut 0.3 / 0.7 (variants) | 5.937 / 6.195 | 11.370 / 10.711 | 7.748 / 7.700 | cut trades U_L vs U_H; keep 0.5 |
| h_cont 0.6 / 0.95 (variants) | 6.101 / 6.034 | 11.049 / 11.241 | 7.750 / 7.770 | keep 0.8 |
| clamp-aware human-seller cost belief | 6.065 | 11.225 | 7.785 | neutral; default off |
| speedups: exact offer-now skip, top-6 models/game, 4 candidates | 6.060 | 11.224 | 7.781 | speed 0.273 s (was 0.55 under load) |

Notes
* The exact skip: offering now can beat waiting only if d * max_gain > V_wait
  (EV = d*gain*P + (1-P)*lam*V_wait <= max(d*gain, V_wait)); max_gain uses the
  most favourable threshold over alive (model, value) pairs.
* Ledger: ~2.4M games used of 100M.
* Shared scratchpad: another process overwrote a profiling script I kept in
  the session scratchpad (I saw only an import line in a traceback and did
  not open it). All my tools now live in this clone (`tools/`).

Submission gen 0: `strategies/stahl.py::Stahl` (S = 7.781 on F at n = 2000,
seed 2026; full eligibility check run before submitting).

Next ideas (gen 1+): WSLS as seller (1.88; win-path concessions), AA as buyer
(4.2; model AA's state dynamically instead of killing it after a serious
bid), D as seller (Coasian screening), PonPoko (2.8), buyer side against
variant-A humans (8-9 vs 10-12 as seller), Faratin psi/shade grid for
held-out time-dependent agents, final-response commitment variant for
exploitability, AG obstinacy exploitation of AGD.

## Generation 1 log

Gen-0 arena (n = 5,000, secret seed): w1_stahl leader, S 7.356 (rescore at
n = 20,000: 7.413, +0.099 over w2, paired SE 0.013). O_dev challenger (CMA-ES
over the 26-parameter family) holds me to 3.02 and earns 9.35: X_dev = 4.39.
Per-opponent comparison with the other workers: I lose mostly on the human
stratum as SELLER (10.59 vs 10.96 for w2: w2 sells at higher prices), GD
(4.61 vs 6.66), conceder, Zeuthen, AA. Traces: (1) against a human-like seller
opening at 97 I accepted at t = 1 (P(human) just under 0.5, planner ignored the
human hypothesis); (2) peers send one-shot probe offers and revert.

| change | U_L | U_H | S (seed 2026) | notes |
|---|---|---|---|---|
| gen-0 submission | 6.060 | 11.224 | 7.781 | seed 7: S 7.102 |
| blended accept rule (accept only if it beats P(h) EV_human + (1-P(h)) EV_models) | 6.053 | 11.321 | 7.809 | human stratum +0.10 |
| + exact GD acceptance thresholds (prefix/suffix maxima) | 6.096 | 11.347 | 7.846 | GD 4.80 -> 5.69; seed 7: 7.147 (+0.045 vs gen 0) |
| human-stratum only: h_cont 1.0 / 1.15 / 1.3 (both roles) | | 11.296 / 10.815 / 10.188 | | seller up at 1.0, buyer down |
| seller-only continuation weight h_cont_s 0.9 / 1.0 / 1.05 | | 11.391 / ~11.39 / 11.392 | | seller 11.20 -> 11.29; buyer unchanged; default h_cont_s = 1.0 |
| WSLS-buyer "win" mode (me seller): from t = 4, ask 0.99 r_lo and lower by ceil(1.05% r_hi) per turn (every turn a win -> it concedes 10% per turn); last ask <= 0.9 r_lo | 6.134 | 11.396 | 7.888 | WSLS seller 1.88 -> 4.89 |

Gen-1 submission: `strategies/stahl.py::Stahl` (blended accept rule, exact
GD thresholds, seller continuation weight 1.0, WSLS win mode); S = 7.888 on
F (seed 2026, n = 2,000) vs 7.781 for the gen-0 version on the same seed.

Exploitability notes (for gen 2): the O_dev challenger (26-parameter family)
earns 9.35 against me. Hypothesis: shaded concession curves (fake
reservations) that my inference trusts, with quick concession so that I lock
in early at the fake reservation, in both roles. Capping my lock-in prices
(e.g. at the C-S bid/ask) would cost roughly 1 point of S on F, so not done
yet; once odev_g00 is in a peer registry, measure which role it exploits and
look for cheap partial defenses (e.g. require extra evidence before trusting
a quick-concession model, or cap only very early lock-ins).

Next ideas: dynamic AA tracking (AA as seller 4.2: my serious bids make it
"succeed" and its path leaves the table), Faratin psi/shade grid for held-out
time-dependent agents (measure the S cost of extra ambiguity), D-buyer
screening, PonPoko.

## Generation 2 log

Gen-1 arena: w2_adaptive_g1 leads (rescore 7.325); w1_stahl_g1 7.283 (-0.042,
paired SE 0.008); my g1 beat my g0 by only 0.059 (< delta_beat 0.1).
Leave-one-out: dropping lit_optimal_stopping flips the lead to me.
Largest gaps to w2 (w2 - w1, role mean): OS +1.74 (my buyer side 7.26 vs
10.31), GD +0.54, w3 peer, humans +0.1..+0.4 per profile (seller side vs
"lo" profiles, buyer side vs B profiles), TFT-abs +0.29 (seller side), AA
+0.19 (buyer side). I lead on WSLS, bluffer, linear, naive, PonPoko.
odev_g00 as an active challenger: S 5.67 on F but 9.19 against peers.
New O_dev challenger vs w2: X_dev 4.11.

| change | U_L | U_H | S (seed 2026) | notes |
|---|---|---|---|---|
| gen-1 submission | 6.134 | 11.396 | 7.888 | |
| top-3 sure prices + quantiles of the 2 heaviest models as candidates | 6.171 | 11.395 | 7.912 | OS buyer 7.83 -> 8.82, naive up; AA buyer down to 3.59 |
| lam 0.92 / 0.97 | 6.169 | 11.370 / 11.363 | 7.902 / 7.900 | keep 0.85 |
| dynamic AA tracking (window of 24 values; AA no longer killed by my serious bids) | 6.243 | 11.396 | 7.960 | AA buyer 3.59 -> 6.66 |
| (gen 2 submitted: S 7.960 seed 2026 / 7.230 seed 7) | | | | |

## Generation 3 log

Gen-2 arena rescore (n = 20,000): w4_probe_c 7.537, w1_stahl_g2 7.535 (-0.003,
SE 0.009), w2 7.525, w3 7.510 -- a near-tie. I have the best U_L (5.908) but
the worst U_H (10.907 vs 11.194 for w4). Role breakdown vs humans: as SELLER I
sell at ~66 with deal rate 0.31; w4 at 62 with 0.36 (+0.6 per game); buyer
side equal. Black-box peers (n = 2,000): odev_g01 holds me to 6.47 / 4.53
(seller / buyer); w3_g2a and w4_probe_c exploit me (my payoffs 2.5-3.1 and
2.9 as seller).

| change | U_L | U_H | S | notes |
|---|---|---|---|---|
| h_cont_s 0.5 / 0.65 / 0.8 / 1.0 (H_F only, seed 7) | | 10.296 / 10.409 / 10.450 / 10.435 | | not the lever |
| seller-only human cutoff 0.2 / 0.3 / 0.4 (seeds 2026 / 7) | 6.105-6.159 / 5.524-5.564 | 11.41-11.42 / 10.44-10.47 | 7.877-7.908 / 7.171-7.190 | worse than 0.5 |
| IR-capped human continuation (expected counter = E[min(value, b + k(p - b))] under my belief; mirror for buyer) | 6.273 / 5.654 | 11.547 / 10.632 | 8.031 / 7.313 | seller side vs humans +0.35..0.38; consistent on both seeds |

Diagnosis: at t = 2 I asked 95-98 (others 65-83) because the one-step
lookahead credited a high ask with a high human counter, ignoring that a
human never bids above its own value.
| (gen 3 submitted: S 8.031 seed 2026 / 7.313 seed 7) | | | | |

## Generation 4 log

Gen-3 rescore: w4_probe_d 7.458 (leader), w1_stahl_g3 7.402 (-0.056, SE 0.008),
w3 7.388, w2 7.354; an AI challenger (c00_hydra) scored 7.276 in the arena.
Arena gaps to w4 (w4 - w1, role mean): GD +0.87 (my seller side 4.51 vs 7.08),
naive +0.86 (buyer 9.06 vs 10.92; w4 probes with low bids at t = 3), OS +0.74,
conceder +0.73; I lead on AA, Gahboninho, WSLS, split, bluffer, TFT-abs.
Trace: against the GD buyer I end up in (sticky) human mode after its
posted-price first bid and keep asking 67-68 while it raises its bid by one
point per turn; my responsive-vs-stubborn update counted any move as
responsiveness.

| change | U_L | U_H | S (seed 2026 / 7) | notes |
|---|---|---|---|---|
| gen-3 version | 6.273 / 5.654 | 11.547 / 10.632 | 8.031 / 7.313 | |
| responsiveness needs a concession >= max(2, 0.1 gap) | 6.264 / 5.648 | 11.568 / 10.663 | 8.032 / 7.320 | GD seller 5.24 (seed 2026); kept |
| same with 0.2 | 6.255 / 5.642 | 11.582 / 10.678 | 8.031 / 7.321 | same as 0.1 |

## Final summary (discovery stopped after generation 4)

### Arena record (rescore at n = 20,000 on a fresh secret seed; S = 2/3 U(L_F) + 1/3 U(H_F))
| gen | my entry | my S | leader | leader S | my rank among candidates |
|---|---|---|---|---|---|
| 0 | w1_stahl | 7.413 | w1_stahl | 7.413 | 1 |
| 1 | w1_stahl_g1 | 7.283 | w2_adaptive_g1 | 7.325 | 2 |
| 2 | w1_stahl_g2 | 7.535 | w4_probe_c | 7.537 | 2 (diff -0.003, SE 0.009) |
| 3 | w1_stahl_g3 | 7.402 | w4_probe_d | 7.458 | 2 |
| 4 | w1_stahl_g4 | 7.570 | w4_probe_e | 7.702 | 2 (diff -0.132, SE 0.009) |
Absolute S values differ by seed; within a generation the comparisons are paired
(common random numbers). Uncertainty above is simulation-level only; there are
no opponent-level intervals here.

Budget used: 8.94M of 100M development games (60 ledger entries).

### What I built
One strategy file throughout, `strategies/stahl.py::Stahl`, refined each generation:
1. Non-serious early play (own extreme price) so that most opponents' offers are a
   deterministic function of (turn, their reservation).
2. A bank of 21 opponent models (Faratin psi 0.2/1/5 and shade 15, naive, CSB,
   AGD, PP, hardliner, AA, WSLS, OS, Gahboninho, Zeuthen, Nash, Schelling, split,
   TFT abs/rel, D, GD) with offer and acceptance-threshold tables over the
   opponent's value grid; per game, the interval of consistent values per
   model; TFT and AA tracked on the actual offer history.
3. A planner: accept now vs offer now (candidate prices from the heaviest
   models' thresholds, EV including a continuation) vs wait (best later
   lock-in or the last-offer take-it-or-leave-it), all discounted by the
   breakdown survival.
4. A human-like fallback (pooled DEV logit, gap-fraction concessions, IR beliefs
   from the opening/first counter) used when the human likelihood dominates; a
   blended accept rule when it does not.
5. Special modes: reciprocal concessions against relative TFT; "every turn a
   win" asks against a WSLS buyer.

### What worked (development S, seed 2026, n = 2,000; second seed where measured)
* Expected-value candidate prices instead of "sure" prices: 7.283 -> 7.715
  (TFT abs 0.1 -> 6.0, D 0.9 -> 2.7, naive and OS much higher).
* Blended accept rule (human vs model hypotheses): +0.03 (fixed accepting a
  human's opening of 97 with value 99.5).
* Exact GD acceptance thresholds (prefix/suffix maxima): +0.04 (GD 4.8 -> 5.7).
* WSLS win mode as seller: WSLS seller side 1.9 -> 4.9.
* Top-3 candidates and dynamic AA tracking: 7.888 -> 7.960 (AA buyer 3.6 -> 6.7).
* IR-capped continuation in human mode (a human's counter never crosses its own
  reservation): +0.07 / +0.08 on two seeds; it closed my human-stratum gap
  (seller side +0.35).
* Engineering: exact skip of the offer-now evaluation, top-6 models per game and
  flat gathers kept the speed at 0.2-0.3 s per pairing (limit 0.5 s).

### What failed or did not help (and why)
* Per-pair rejection continuation and adaptive-model penalties: they undervalued
  probing, so naive/OS gains vanished.
* Human cutoffs other than 0.5 (both roles or seller only): they trade U_L
  against U_H one for one or worse.
* Larger/smaller human continuation weights, a clamp-aware cost belief, a
  cost-anchored listing belief: neutral or worse; the real issue (found from
  traces) was the uncapped continuation.
* Remaining losses to the leader in gen 4 (w4_probe_e minus me, role mean): GD
  +2.4, naive +1.1, OS +1.0, TFT abs +1.0, conceder +0.9 (together about +0.135
  in S); the human stratum was equal. Cause: my early probing is too timid
  when the first offers leave several models plausible (the planner's
  perfect-information value of waiting dominates), and GD's thresholds go stale
  after my serious offers because GD is not tracked on the actual history.

### Exploitability (key caveat)
My strategy is exploitable. The gen-0 O_dev challenger (CMA-ES over the
26-parameter family) held it to 3.02 while earning 9.35 (X_dev = 4.39); the
black-box peers w3_g2a and w4_probe_c held it to 2.5-3.1 as seller. The model
bank trusts inferred reservations, so an opponent that fakes a reservation
(shaded concession curves) or posts a fixed price is accepted on its terms. I
did not add commitment (e.g. C-S-bounded lock-ins) because it would have cost
roughly a point of S on F.

### Generalization caveat
The bank replicates F's exact code paths; against held-out families the
strategy relies on the Faratin models (fixed psi set) and the human-like
fallback. I did not measure out-of-sample performance (no held-out access),
so I make no claim about it.

### Strongest strategy
`strategies/stahl.py::Stahl` as submitted in generation 4 (`w1_stahl_g4`,
commit 980669a): best development S (8.032 / 7.320 on seeds 2026 / 7) and the
second-highest rescored S in gen 4 (7.570, 0.132 below w4_probe_e).
