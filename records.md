# Records (w2)

Worker w2. Starting philosophy: adaptive opponent modeling (infer the
opponent's type and reservation online, Bayesian updating, reciprocity,
classify-then-best-respond).

## Reading notes (before any code, 2026-11-29 ~17:00 UTC)

What I take from the contract, theory.md and the code of F:

* **Breakdown tax.** A deal at turn tau survives 0.95^(tau-1). Waiting for the
  deadline keeps 37.7% (0.95^19). Every 2 turns of delay cost ~10% of the
  remaining value, so "when" matters as much as "at what price".
* **Last-mover power.** The buyer offers last (t = T-1) and almost every F
  seller accepts any IR offer at its final response (exceptions: CSB, AGD and
  PP commit to a threshold; hardliner/Schelling accept only their demand). The
  seller's analogue: ask the opponent's predicted last bid at T-2 (AC_next
  agents accept it at T-1).
* **Everyone in F is individually rational**, so every opponent offer bounds
  its reservation: a seller's ask >= ceil(c), a buyer's bid <= floor(v).
* **Behavior classes in L_F (22 agents, 2/3 of S, 3.0% of S each):**
  - schedule-driven (offers depend on time only, AC_next acceptance):
    boulware, linear, conceder, naive_acceptor (accepts ANY IR offer),
    bluffer (boulware to r+-15, accepts any IR offer at the final), CSB
    (boulware to the C-S target, committed), optimal-stopping (~linear);
  - concede-to-obstinacy: AGD (Abreu-Gul concession after 3 non-conceding
    offers), Gahboninho (compromise mode if the opponent concedes < 2% of its
    room per offer, then concedes quadratically toward the opponent's best
    offer), aspiration adaptation (aspiration drops 0.1 per non-conceding
    opponent move, accepts once it falls to the opponent's offer),
    split_difference (halves the gap each turn down to its floor = reservation);
  - reward-concession: WSLS (keeps conceding 10% of its room per turn while the
    opponent concedes >= 1% of that room per turn, alternates otherwise),
    TFT absolute / relative (mirror my concessions);
  - static: hardliner (r +- 25 forever), PP (posted price forever), Nash seeker
    (constant N = r + (est - r)/2 when my offers stay outside its range),
    Schelling (focal multiple of 10 near the midpoint of the two openings);
  - deadline: D (extreme until T-1, then round(v/2); its seller side asks 100
    until the final response, then accepts any IR offer);
  - belief/stochastic: Gjerstad-Dickhaut (opens at the posted price, accepts
    anything worth >= 95% of its best expected gain), PonPoko (random
    patterns; accepts whenever its oscillating floor dips).
  - **Type leaks in the opening:** AGD and GD open at the posted price
    (c ~ 2*ask - 100; v ~ 2*bid), Nash seeker at 25 + 0.75 r (seller).
* **H_F (24 profiles, 1/3 of S, 1.4% each).** Stochastic fraction-of-gap
  conceders (median kappa ~ 0.5 of the gap per move), multinomial-logit
  accept/walk in x = gap / (seller's opening) and in their own round count.
  The walk hazard explodes after their 3rd offer (seller with a full gap:
  ~57% per turn in variant A; variant B caps it at 0.13-0.46). Acceptance at
  x = 0.1 / 0.2 / 0.3 is roughly 0.6 / 0.4 / 0.25 (when IR). Human sellers in A
  open at ~100 regardless of cost; in B they open at ~cost / 0.55-0.75
  (cost leak). Human buyers' first bid is rho1 * min(my opening, floor(v)),
  rho1 ~ 0.35-0.95, so opening at price_max keeps their first bid high and
  makes it a noisy signal of v. Against them, deals must close within ~2-3 of
  their offers.

## Ideas (at least 15, before any code)

1. **Time-dependent model inversion (TDI).** Fit the opponent's offer path to
   a Faratin tactic (a0, psi, target) by grid search over psi with the target
   solved in closed form; predict its next offers and its AC_next acceptance;
   pick the (turn, price) that maximizes surplus x 0.95^(delay).
   *Rationale:* 6-7 of the 22 L_F agents follow fixed schedules; knowing the
   target turns their late concession into near-full surplus at the best time.

2. **Firm anchor, then exploit obstinacy-sensitive opponents.** Open at the
   extreme and hold for a few own turns while watching the reply. AGD,
   Gahboninho, aspiration adaptation, split_difference and Nash seeker all move
   toward (or wait for) a firm opponent.
   *Rationale:* about a quarter of L_F concedes BECAUSE the opponent does not.

3. **Classify-then-best-respond (CTBR).** A short diagnostic phase (fixed
   probing pattern), then a soft classification into {schedule, obstinacy-
   sensitive, reciprocal, static, deadline, human-like stochastic}; each class
   has its own best response.
   *Rationale:* best responses differ in sign (deal early vs late, hold vs
   concede), so a single compromise policy leaves a lot on the table.

4. **Human-aware fast closer.** If the opponent looks human-like (large,
   irregular fraction-of-gap moves; early big concessions), close within its
   first 2-3 offers: bid/ask near its standing offer (small gap relative to the
   opening), accept moderately good offers at once.
   *Rationale:* the H_F walk hazard after their 3rd offer is 20-57% per turn;
   delay destroys most deals; 1/3 of S.

5. **IR-bound posterior over the opponent's reservation.** Uniform prior
   truncated by the IR bounds implied by every opponent offer, sharpened by the
   fitted model (idea 1) and by opening decoders (idea 10).
   *Rationale:* a tight posterior is what makes the final TIOLI offer and the
   timing decision valuable; IR bounds are model-free and always valid in F.

6. **Posterior TIOLI at the deadline (D-plus).** As buyer, make the final
   offer at T-1 at argmax (v - p) P(r_s <= p | history); as seller, ask the
   predicted last bid at T-2 or accept at T.
   *Rationale:* Stahl last-mover power; theory_D is F's ESS; adding learning
   to D's TIOLI should dominate it against schedule agents.

7. **Breakdown-aware optimal stopping.** With a predictive model of the
   opponent's future offers, accept iff the current offer beats the
   continuation value (1-q)^2 E[V_{t+2}].
   *Rationale:* the q = 0.05 tax makes "accept a decent offer now" vs "wait for
   a better one" the central trade-off, and its answer is opponent-specific.

8. **Reciprocity-aware stepping (TFT handling).** Detect mirroring (opponent
   concession ~ my last concession, absolute or relative to the gap); then
   anchor hard and use small, steady concessions to walk both sides to a
   meeting point skewed in my favour, accepting when the gap closes.
   *Rationale:* against mirrors, my own concessions are what buys theirs; the
   meeting point is set by the anchors.

9. **Micro-concession pump (concession-response bandit).** Learn online
   whether the opponent concedes more after my micro-concessions (WSLS
   "win", human reciprocity) or after my holding (aspiration "failure",
   Gahboninho compromise): a 2-armed choice {hold, concede 1 point} per turn
   judged by the opponent's next concession.
   *Rationale:* agents reward or punish concessions in opposite ways; the sign
   is cheap to learn and decisive (WSLS concedes 10% of its room per turn while
   rewarded).

10. **Opening decoders.** Recognize common opening rules (extreme price,
    optimal posted price round((hi + c)/2) / round(v/2), Nash seeker's
    25 + 0.75 r, cost-anchored human listing) and decode the private value.
    *Rationale:* theory-informed agents leak their type in the first offer.

11. **Abreu-Gul counter-obstinacy.** Commit to a demand set from the posterior
    (e.g. the opponent's estimated concession target) and concede only at a
    breakdown-calibrated hazard.
    *Rationale:* reputational bargaining: the committed side wins against
    rational concession (AGD), while the hazard avoids endless deadlocks
    against hardliners.

12. **Sequential screening against acceptors.** Against opponents that accept
    any offer past a threshold (naive acceptor, D buyer, GD, PonPoko dips),
    post a monotone sequence of take-it-or-leave-it prices optimized against
    the posterior of that threshold (Dutch auction), updating on each refusal.
    *Rationale:* one posted price gives at most Myerson's 8.33; a sequence with
    learning can extract more when refusals carry information.

13. **Development-tuned class parameters (empirical Bayes).** Keep the
    structure hand-designed but tune a handful of per-class parameters
    (thresholds, concession speeds) with harness evaluations on the relevant
    F stratum.
    *Rationale:* the control arm tunes 26 parameters by CMA-ES; structure plus
    targeted tuning should beat blind search at equal budget.

14. **Selective final-response commitment.** Seller's final response accepts
    any IR offer, except when the opponent has looked like a deadline exploiter
    (held at the extreme until the end); then use a committed threshold near
    the C-S line.
    *Rationale:* theory 7: commitment only pays against code-aware
    challengers; making it conditional keeps U high against fixed opponents
    and limits exploitability by the challengers that attack the leader.

15. **Randomized jitter against path inversion.** Add small rng-driven noise
    to the opening and concession path so that code-aware challengers cannot
    invert my offers to my reservation.
    *Rationale:* the automated challenger attacks the leader; truthful
    deterministic paths leak the reservation exactly (Boulware is left 0.10).
    Cost: exact evaluation needs determinism, so add it last, if at all.

16. **Chatterjee-Samuelson affine fallback.** When no class is identified,
    concede toward the C-S line (seller (2/3)c + 25, buyer (2/3)v + 25/3)
    instead of the true reservation.
    *Rationale:* the C-S linear equilibrium reaches 84.9% of first best and is
    a robust default against unknown, possibly strategic, opponents.

17. **Gap-fraction model for human-like opponents.** Estimate the opponent's
    fraction-of-gap concession kappa and its acceptance curve in
    x = gap / opening; choose the offer maximizing accept-probability x surplus
    plus continuation with a per-round walk hazard.
    *Rationale:* mirrors the H_F model structure (logit in gap and round).

18. **Splitter detection and floor extraction.** Detect midpoint replies
    (offer = mid(own last, my standing)); hold firm so its offers fall
    geometrically to its floor; accept when the offer repeats (= floor).
    *Rationale:* split_difference concedes to firm opponents down to its
    reservation within ~5 turns: near-full surplus with little delay.

19. **Focal-point anchoring.** Open at the extreme so the midpoint of the
    openings (and the focal price derived from it) moves my way; accept a
    stable focal price quickly.
    *Rationale:* Schelling agents fix their demand from both openings.

20. **Bayesian model averaging over a library of opponent models (experts).**
    Score each candidate model by how well it predicted the opponent's last
    offers (likelihood), act on the posterior-weighted best response, fall back
    to the robust default when no model fits.
    *Rationale:* a soft, principled version of idea 3 that degrades gracefully
    on held-out opponents that fit no model exactly.

21. **Two-stage seller screening of human buyers.** Open at price_max (keeps
    the human's first bid at rho1 * floor(v), a signal of v), then ask a price
    a small gap above that bid so that its acceptance probability is high.
    *Rationale:* the human buyer's acceptance falls fast with gap / opening and
    the IR bound is floor(v) ~ bid / rho1.

## Implementation log

### 2026-11-29 17:20 UTC: calibration of reference points (n = 2000, seed 2026, all of F)

| Reference (parametric family) | S | L_F | H_F |
|---|---|---|---|
| linear (psi 1) | 5.472 | 4.274 | 7.869 |
| conceder (psi 5) | **5.957** | 3.977 | **9.918** |
| theory_AGD | 5.359 | 4.295 | 7.485 |
| theory_D | 4.239 | 3.905 | 4.908 |
| bluffer (psi 0.2, shade 15) | 3.400 | 4.200 | 1.801 |
| boulware (psi 0.2) | 3.376 | 4.047 | 2.034 |

Lessons:
* H_F swings by 8 points between slow and fast concession (humans walk when
  the gap stays large). Human-B sellers (cost-anchored openings) are worth
  12-14 to a fast buyer.
* The conceder loses heavily to boulware/bluffer/CSB/aspiration/Gahboninho/
  linear/WSLS/split (0.1-2.6), and does well against naive, GD, Nash,
  optimal stopping, hardliner, Zeuthen.
* So the opponent's early concession pattern must decide the pace.

Plan v1 (ideas 1, 2, 4, 6, 7, 18): hold at the extreme; fit the opponent's
path to a library of concession shapes; classify "fast" (relative concession
>= kappa_fast of the gap: human-like) with a walk-hazard prior by its offer
count, "split" (exact midpoints), else schedule; accept iff the standing
offer beats the forecast continuation value; deadline: fitted TIOLI (buyer),
ask the predicted last bid at T-2 (seller), accept any IR offer at T.

### 21:20 UTC: v1 `strategies/w2_adaptive.py::W2Adaptive` (defaults)

S = **7.158** (L_F 5.244, H_F 10.986), n = 2000, seed 2026, all of F.
Strong: split 12.6, Nash 8.5, conceder 8.1, humans 8.8-13.1 (seller side
~10-12, buyer vs human-B ~13-14, buyer vs human-A ~8), schedule agents
6.3-6.7 (boulware, linear, aspiration, Gahboninho, optimal stopping, naive).
Weak: TFT abs/rel 1.5/1.3 (my holding freezes them: TFT buyers bid 5 or 10
to the end), WSLS 1.8, D 1.8 (as seller 0.06: my T-2 ask collapses to my
reservation when the opponent's path is flat at its extreme), PonPoko 2.4,
PP 3.8, Zeuthen 4.1, bluffer/CSB 4.2, AGD 4.3, GD 4.6 (AGD, GD, Zeuthen earn
7.5-8.8 against me: I accept their early offers too readily).

### 21:05-21:18 UTC: v2-v5 (same file, iterated)

| Version | Change | S | L_F | H_F |
|---|---|---|---|---|
| v2 | reciprocal mode (TFT signature: one small move then a stall -> concede to the midpoint, verify mirroring, else revert); probe ask at the fitted limit vs linear paths; flat paths hold at T-2 | 7.333 | 5.537 | 10.926 |
| v3 | probe only when the path moves (bug: flat paths made the probe ask my reservation, sold at cost to D/TFT/Boulware buyers); flat-at-extreme one-shot midpoint test (TFT buyers never make their initial move) | 7.450 | 5.712 | 10.926 |
| v4 | single sticky probe shaded 2 points | 7.452 | 5.715 | 10.926 |
| v5 | after a post-probe retraction (aspiration-like reactor) forecast with the pre-probe fit | **7.478** | 5.754 | 10.926 |

TFT-abs 1.5 -> 6.3, TFT-rel 1.3 -> 2.7, D 1.8 -> 2.6, naive 6.7 -> 10.7.
Aspiration is sensitive to any concession of mine ("success" raises its
aspiration): v2's repeated probe cost it 1.1; v5 restores 6.1.

### 21:18-21:45 UTC: v6-v7, generation 0 submission

* Hazard sweep on H_F (96K games per point): the walk-hazard prior at the
  opponent's 2nd offer (h2) matters most: 0.14 -> 10.93, 0.25 -> 11.23,
  0.40 -> 11.38, 0.55 -> 11.34, 0.85 -> 11.25. h3 and h1 barely matter.
  kappa_fast 0.10 / 0.07 / 0.05 raise H_F (11.54 / 11.63 / 11.67) but cost
  L_F far more (S 7.44 / 7.22 / 7.09 vs 7.63): linear-path agents (naive,
  linear, optimal stopping, aspiration) and Gahboninho become "fast".
  Default now h2 = 0.45, kappa_fast = 0.15 (S 7.633).
* rho_cap (cap a buyer's forecast at first bid / rho): +0.01 on H_F; off.
* Speed: the firewall measured 0.69 s per pairing (limit 0.5). Synthetic
  profiling of act() on fabricated observation arrays (no engine, no
  opponent, no outcomes) showed the matmul in the fit starting BLAS threads
  that burn process time (0.26 s vs 0.07 s single-threaded). Replaced by
  elementwise accumulation and a closed-form RSS: 0.115-0.14 s.
* v7: posted-price-opener mode (idea 10): an opening in the posted-price range
  followed by a 1-2 point step (Gjerstad-Dickhaut lowers its posted price one
  tick per rejection) -> offer the C-S target of the decoded value, hold it.
  GD 4.54 -> 6.17. S **7.683** (L_F 5.837, H_F 11.376).
* Erratic mode (offer the best-ever offer of an opponent that retracted twice,
  for PonPoko): PonPoko 2.48 -> 2.42 (more deals, worse prices). Disabled.
* Not done (analysed): AGD obstinacy exploit (bid the decoded C-S target and
  hold) gains ~+1 vs AGD but loses ~-1.8 vs PP, which looks identical early.

**Generation 0 submission:** `strategies/w2_adaptive_g0.py::W2Adaptive`
(sha256 db909f16...e10f, an exact copy of v7 with defaults), full firewall
PASS (speed 0.115 s). S = 7.683 on F (n 2000, seed 2026).

Weak spots left: WSLS 1.8 (needs a concession pump: reward each of its
concessions with a >= 1% raise so it keeps conceding), PonPoko 2.5, D 2.6,
TFT-rel 2.7, PP 3.8 (near its 4.06 ceiling), Zeuthen 4.2, CSB/bluffer 4.2
(at the deadline-TIOLI ceiling), AGD 4.3; buyer side vs human-A sellers ~8-9.

## Generation 1 (opened 22:00 UTC)

### Gen-0 arena results (published)

Leader w1:w1_stahl S 7.413 (n 20,000 rescore); mine 7.314, paired diff
-0.099 +- 0.013; w3 7.23 / 7.12, w4 7.11. My dev S (7.683 at n 2000, seed
2026) was seed-optimistic: absolute S has SE ~0.2-0.3 at these n, so only
paired comparisons on one seed are meaningful. U(peers): mine 3.15 (lowest).
O_dev challenger (CMA-ES on the parametric family) took 9.35 from the leader.

Per-opponent (published pair stats, n 5000): the leader beats me on
optimal stopping (+1.68), WSLS (+1.31), Gahboninho (+0.98), naive (+0.49),
Nash, bluffer, PonPoko (+0.4 each), linear, hardliner, Zeuthen, boulware,
CSB (+0.2-0.3). I beat it on GD (-1.32), aspiration (-0.46) and on all 24
human profiles (by 0.03-0.54), so my H_F is 10.93 vs its 10.73.

Traces (public moves) showed two flaws:
1. Reciprocity: the leader holds at 100 for 3 offers (my flat-at-extreme
   test bids the midpoint), then concedes 2 points per turn; any move
   "confirmed" reciprocity and stage 2 split the difference down to MY
   reservation (sold all the surplus). Same against WSLS (a 5-point move after
   my 48-point concession). Fix: confirm only if its response is >= 25% of my
   concession (TFT-abs 100%, TFT-rel ~50%, WSLS ~10-20%, leader ~4%). A stage-2
   stop rule (hold once it stops reciprocating) was tried and dropped: TFTs
   that hit their limit stalemate (TFT-rel 2.74 -> 1.92).
2. Probe shade: optimal stopping accepts offers worth >= ~6-8% of its room;
   my probe was shaded 2 points, so it slipped to the deadline.

### v8 (22:05 UTC)

| Change | S | L_F | H_F |
|---|---|---|---|
| v7 + recip_ratio 0.25 (stage-1 only) | 7.685 | 5.840 | 11.376 |
| + probe_rel 0.05 / 0.08 / 0.12 (shade = max(2 pts, rel * its room)) | 7.715 / 7.723 / 7.659 | | |
| + probe_m 3 (probe after 3 opponent offers) | 7.720 | | |
| probe_m 3 + rel 0.06 / 0.08 / 0.10 | 7.765 / 7.759 / 7.727 | | |
| probe_m 2 + rel 0.08 | 7.752 | | |
| **v8 defaults: probe_m 3, rel 0.07, probe_max 2** | **7.777** | 5.978 | 11.375 |

Optimal stopping 7.27 -> 10.57, naive 10.74 -> 10.75, aspiration 6.08 -> 5.88.

### v9 sweeps (22:05-22:10 UTC; then a usage-limit pause until 02:03 UTC)

All on F, n 2000, seed 2026, paired (CRN) with v8 (7.777):
* kappa_fast2 (threshold for a big SECOND move after a standstill, to stop
  treating Gahboninho's post-probe jump as human-like): 0.15 (= v8) 7.777,
  0.25 7.768, 0.35 7.758 (H_F drops more than L_F gains). Kept 0.15.
* first_frac (accept the opponent's FIRST offer if it gives >= this share of
  my maximum gain; v8 0.95 = never): 0.80 7.812, 0.75 7.827, 0.70 7.834,
  0.65 7.835, 0.60 7.832, 0.55 7.825. Set 0.67 (H_F +0.16: cheap human-B
  openings; the leader also takes good static openings at once).
* With first_frac 0.67 (S 7.835): TIOLI margin 0 -> 7.822, 2 -> 7.834;
  margin_rms 0.75 -> 7.777, 3.0 -> 7.848.

### v10 (02:03-02:08 UTC, after the pause)

* margin_rms 4.5 -> 7.845, 6.0 -> 7.841 (3.0 best: 7.848 = new default).
* Role-specific h2 for my buyer role (h2b 0.15 / 0.25 / 0.35 / 0.6 on H_F:
  11.28 / 11.43 / 11.52 / 11.49 vs 11.53 at 0.45): no gain; the tuned h2
  stands in for "the human is at its limit", for both roles. h3 0.4: H_F +0.02.
* Peers (gen-0 registry, through the harness): vs w1 4.95, w3a 2.56,
  w3b 3.06, w4 3.12, self 4.62 (mean 3.66): few deals with the holders.
* **WSLS concession pump** (idea 9): after a failed reciprocity test, if the
  opponent's moves are equal steps (WSLS concedes delta * room per move) with
  stalls, its first step bounds its limit (room in [d1/delta, (d1+1)/delta),
  delta = 0.1); start my offer just inside its range and improve it by
  1-2 points only after each of its concessions (a "win" -> it repeats the
  concession), never crossing its offer; at T-1 bid its reservation estimated
  from P(y) = r + y (hi - r) with y = 1 - delta * concessions.
  WSLS 1.76 -> 4.34 (seller 1.23 -> 3.06, buyer 2.30 -> 5.63), nothing else
  moves by more than 0.02. **S 7.927** (L_F 6.122, H_F 11.538).

### 02:08-02:20 UTC: counter-offers against humans (rejected); seed check

* counter_frac (in the human-like class, when my rule would accept, counter
  at their offer + delta = frac * price range, then accept their next offer):
  H_F 11.54 -> 10.60 / 10.55 / 10.44 / 10.33 for frac 0.05 / 0.10 / 0.15 /
  0.20. Humans are mostly at their limit by then, so a counter just costs a
  round (breakdown + their walk hazard). Disabled (code kept, default 0).
* Overfitting check, fresh seed 777 (paired, n 2000): gen-0 submission
  S 7.221 (L_F 5.570, H_F 10.524) vs v10 S 7.402 (L_F 5.798, H_F 10.609):
  +0.18 (seed 2026: +0.244). Most gains transfer; the H_F tuning gain is
  smaller on fresh draws (+0.09 vs +0.16). Absolute S differs by ~0.5 between
  seeds (the arena's secret seed gave the gen-0 version 7.27).

### 02:12-02:30 UTC: last checks and generation 1 submission

* Relative-TFT handling (concede a smaller fraction per round when the
  reciprocator returns < 80% of my concession): on TFT-abs + TFT-rel + WSLS,
  fraction 0.5 (= v10) 4.45, 0.4 4.36, 0.3 4.05, 0.2 4.04. Kept 0.5.
* h3 0.4 / 0.5: S 7.931 / 7.930 vs 7.927 (noise); kept 0.28.
* Fresh seed 777, v10 defaults S 7.402 vs single-change ablations:
  first_frac 0.95 7.371, margin_rms 1.5 7.389, old probe (rel 0, m 4, max 1)
  7.345, pump off 7.325. Every recent change also helps on fresh draws.
* Analysed, not done: Zeuthen decode + TIOLI (buyer side only, ~+0.014 S);
  D seller screening (~+0.015 S); both F-specific.

**Generation 1 submission:** `strategies/w2_adaptive_g1.py::W2Adaptive`
(sha256 c226a95e...309e, exact copy of v10 defaults), full firewall PASS
(speed 0.125 s). S 7.927 on F (seed 2026, n 2000), 7.402 on seed 777.

## Generation 2 (opened 02:47 UTC; pauses 02:52-07:03 UTC)

### Gen-1 arena results (published)

**My w2_adaptive_g1 is the leader**: S 7.519 arena, 7.325 at n 20,000;
w1_stahl_g1 7.283 (-0.042 +- 0.008), w4_probe_b 7.208, w3_g1a 7.164.
Beat the previous leader (w1_stahl, re-scored 7.223) by 0.102 (delta_beat
0.100). Leave-one-out: removing lit_optimal_stopping would make w1 the
leader. O_dev challenger vs me: it took 9.11, I got 3.22 (X_dev 4.11).
Per opponent vs w1_stahl_g1 (arena): it is better on WSLS (+0.57; its
seller side 4.56 vs my 2.84), bluffer, linear, PonPoko, naive (its seller
side 12.1 vs my 10.2), Gahboninho, boulware, CSB (+0.2-0.4); I am better on
optimal stopping (+1.74), GD (+0.54), all humans (up to +0.39), TFT-abs.
Traces (common draws): against naive buyers w1 asks the exact linear
extrapolation after two bids (95 at t=4, accepted), I waited for a third bid
and shaded 7% (88 at t=6); against WSLS buyers w1 starts pumping right after
the first move (asks 89, 87, ...).

### v11 experiments (02:48-02:52 UTC)

* Early unshaded probe at m = 2 (then the shaded one at m = 3), both roles:
  S 7.930 (+0.002): naive +1.87, OS +0.35, TFT-abs +0.32 but WSLS -1.49 and
  TFT-rel -0.44 (my early jump breaks their move-then-stall signature on the
  buyer side). **Seller role only: 7.945** (+0.018); with probe_max 3 7.951.
* Pump trigger without the reciprocity test (>= 2 equal concessions with
  stalls): 7.947 (+0.002). A first version capped every pump start at my last
  offer, which after a failed test is the generous midpoint (7.913: bug).
* WSLS alone: seller side ~2.8-3.1 in all variants (w1: 4.56).

### 07:03-07:10 UTC (after the second pause): v11 and generation 2 submission

* Diagnosis vs WSLS (seller side): deal rate 0.15 and WSLS keeps ~24 points per
  deal: in pump mode the forecast rule accepted its intermediate bids (its
  alternating path looks like a slow conceder to the shape fit).
  pump_trust (accept only a cross in pump mode): WSLS seller 2.91 -> 3.18,
  buyer 5.63 -> 6.23, but on F: L_F +0.02, H_F -0.11 (some humans trigger the
  pump: small equal moves near their limit plus stalls); with a minimum pump
  step of 3 / 5 points H_F still -0.10 / -0.07. Kept off; the 3-point
  minimum step stays as a guard (neutral on F).
* The pump starts too late on the seller side (after the reciprocity test,
  ~t = 8), so WSLS concedes only ~5 more times (final bid ~0.7 r); the
  leader-to-be pumps from t = 4. Left for later (~+0.02 S).
* **v11** = v10 + seller-only early unshaded probe (m = 2) + direct pump
  trigger + min pump step 3: S 7.945 (seed 2026, +0.018 vs g1) and 7.413
  (seed 777, +0.011 vs g1).

**Generation 2 submission:** `strategies/w2_adaptive_g2.py::W2Adaptive`
(sha256 1166ac23...a38b), full firewall PASS (speed 0.137 s).

## Generation 3 (opened 07:54 UTC; pause 07:54-12:02 UTC; closes 15:01 UTC)

### Gen-2 arena results (published)

Leader w4_probe_c S 7.537 (n 20,000); w1_stahl_g2 7.535 (-0.003), mine
(g2) 7.525 (-0.013 +- 0.008), w3_g2a 7.510. All four within 0.03; removing
single F members (linear, conceder, naive, OS, aspiration) changes the leader.
Against w4_probe_c I lose on my seller side vs every human profile (~0.4-0.6),
conceder (+0.99 for w4), naive (+1.04, incl. its buyer side), Zeuthen,
linear, boulware, CSB; I win on PonPoko, TFT-abs, split, GD, Gahboninho,
AGD, aspiration. Traces (same draws): w4 as seller asks first bid + 40 at
t = 2 instead of 100; against conceder it waits and asks near its next bid
(my human-like hazard rule took the conceder's 52 at t = 4; w4 got 62 at t = 7).

### v12 (12:05-12:30 UTC)

* ask2_delta (seller, the opponent's first bid >= 15: ask first bid + delta at
  t = 2 instead of repeating the extreme): H_F at seed 2026 +-0.01 only.
* Early probe in BOTH roles again (now with the direct pump trigger): seed
  2026 +0.009 (naive +1.06, TFT-abs +0.32, OS +0.17; WSLS -0.53, TFT-rel
  -0.44, aspiration -0.12), seed 777 +0.010.
* Three seeds (n 2000 each; S vs v11 = seller-only probe, no ask2):

| variant | 2026 | 777 | 4242 | mean gain |
|---|---|---|---|---|
| v11 | 7.945 | 7.413 | 7.519 | |
| both-roles probe | 7.955 | 7.423 | 7.538 | +0.013 |
| ask2 40 | | 7.441 | 7.564 | (+0.025 over 3 seeds) |
| both + ask2 30 | 7.959 | 7.460 | 7.585 | **+0.042** |
| both + ask2 40 | 7.958 | 7.451 | 7.583 | +0.038 |
| both + ask2 50 | | 7.446 | 7.567 | |

The H_F effect of the second ask is seed-dependent (+0.01 / +0.08 / +0.13)
but positive on every seed. **v12 = both-roles early probe + ask2 30.**

**Generation 3 submission (12:10 UTC):** `strategies/w2_adaptive_g3.py::W2Adaptive`
(sha256 75e5b2c6...c8b0, exact copy of v12 defaults), full firewall PASS
(speed 0.226 s under load). S 7.959 (seed 2026), 7.460 (seed 777), 7.585
(seed 4242); +0.042 over the gen-2 entry on average over the three seeds.
Submitted early because usage pauses have hit after about an hour of work
and a pause past the 16:00 deadline would leave the gen-2 entry active.

## Generation 4 (final; opened ~13:00 UTC, closes 16:00 UTC)

### Gen-3 arena results (published)

Leader w4_probe_d S 7.458 (n 20,000; beat the previous leader by 0.121);
w1_stahl_g3 -0.056, w3_g3a -0.070, mine (g3 = v12) -0.104 +- 0.007. My v12
gained +0.018 over the previous leader's reference on the arena seed, versus
+0.042 over v11 averaged on my three seeds (v11 was -0.013 there in gen 2).
An AI challenger (ai_c00:c00_hydra, not selectable) exceeded the previous
leader by 0.235.
Against w4_probe_d I lose on conceder (+0.88 for w4), GD (its seller side
7.08 vs my 5.41), TFT-rel (+0.54), linear (+0.44), WSLS (+0.37), Zeuthen,
boulware, PonPoko, CSB, aspiration (+0.2-0.3); I win on TFT-abs (-0.73),
split (-0.65), Gahboninho (-0.40), Schelling, optimal stopping, naive.

Quick check (seed 2026, 13:10 UTC): v12's second ask does not change GD
(5.96 / 6.38 with or without it) and costs conceder's seller side 0.14.
The conceder gap comes from the human-like hazard rule: at its second offer a
psi = 5 conceder is indistinguishable from a human (a big fraction-of-gap
move), and treating humans as patient costs far more on H_F. No change.

**Generation 4 submission:** unchanged active set, `w2_adaptive_g3`
(v12). Expected to trail the leader by ~0.1 on S; no further change could
be validated in the time left (usage pauses have cut each work session to
about an hour).

### Summary of what worked (for the study)

* Opponent modeling that paid off on F: shape fitting of the opponent's
  concession path (deadline TIOLI at the fitted limit), linear-path probes
  for acceptors (naive, optimal stopping), split detection, reciprocity
  detection with a 25% mirroring test (TFT), a concession pump for WSLS,
  posted-price decoding (GD), and a walk-hazard prior for fast,
  human-like conceders (the single most valuable rule: humans walk after
  their 2nd-3rd offer).
* What did not: counter-offers to humans, relative-TFT fractions,
  erratic-opponent mode (PonPoko), trusting the pump (humans trigger it).
* Exploitability: the O_dev challenger took 9.1 against my gen-1 entry
  (X_dev 4.11); I did not work on it.

## Generation 5 (final; opened ~13:48 UTC, closes 16:00 UTC)

Gen-4 results: w4_probe_e S 7.702 (n 20,000); w1_stahl_g4 -0.132, w3_g4a
-0.136, w3_g3a -0.151, mine (unchanged g3 = v12) -0.208 +- 0.007. Stopping
counter 1 (gen 4 unbeaten by 0.1 over the previous leader's re-score).
A 0.2 gap cannot be closed with validated changes in the remaining time
(remaining fixes are worth ~0.01-0.03 each and need multi-seed checks), so
**generation 5 submission: unchanged active set (`w2_adaptive_g3`)**, to let
the final generation close without delay. No games spent in this generation.

Note: the gen-5 submission file was committed at ~13:50 UTC, before the
coordinator announced that discovery stopped after generation 4. Generation 5
did not complete and does not count; nothing further was submitted.

# Final summary (w2, 2026-11-30)

## Outcome

| Generation | My entry | Version | Arena S (n 5,000) | Re-score (n 20,000) | Rank / gap to leader |
|---|---|---|---|---|---|
| 0 | w2_adaptive_g0 | v7 | 7.271 | 7.314 | 2nd, -0.099 |
| 1 | w2_adaptive_g1 | v10 | 7.519 | 7.325 | **1st (leader)**, w1 -0.042 |
| 2 | w2_adaptive_g2 | v11 | 7.578 | 7.525 | 3rd, -0.013 (all four within 0.03) |
| 3 | w2_adaptive_g3 | v12 | 7.095 | 7.354 | 4th, -0.104 |
| 4 | w2_adaptive_g3 (unchanged) | v12 | 7.135 | 7.494 | 5th, -0.208 |

Absolute S depends on the arena's secret seed by ~0.5 points; only rows
within one generation are comparable. Final active strategy:
`strategies/w2_adaptive_g3.py::W2Adaptive` (sha256 75e5b2c6...c8b0).
Budget used: 23.26M of 100M games (164 ledger entries, none stale).

## What I built

One file, `W2Adaptive`, in the adaptive opponent-modeling philosophy. It holds
at the own extreme price and models the opponent from its public offers:
* a least-squares shape fit of the opponent's concession path (o = A + (L - A)
  x^beta over a beta grid; a time-dependent tactic is an exact member and L
  is its limit) used to forecast its future offers and to set the deadline
  offer (buyer: take-it-or-leave-it at T-1 at L plus a margin; seller: ask the
  predicted last bid at T-2, accept any IR offer at T);
* acceptance iff the standing offer beats the breakdown-discounted
  continuation value;
* behavior classes: human-like "fast" conceders (a first move of >= 15% of the
  gap) with a walk-hazard prior by their offer count; split-the-difference
  (exact midpoints, accept at its floor); reciprocal agents (TFT signature,
  midpoint concession confirmed only if mirrored >= 25%); posted-price openers
  (decode the value from the opening, offer the Chatterjee-Samuelson target);
  win-stay-lose-shift (a concession pump that rewards each of its concessions
  so it keeps conceding); linear-path acceptors (a probe at the extrapolated
  limit, early and unshaded, then a shaded one, held to avoid feeding
  aspiration-like reactors, with a retraction detector that freezes the
  forecast if one reacts);
* first-offer acceptance when very good, and a second ask in reach of a
  substantial first bid.

## What worked (paired, same seed; three seeds for the later changes)

* The walk-hazard prior for human-like opponents was the most valuable rule:
  H_F 10.9 -> 11.4 when the hazard at their 2nd offer rose from 0.14 to 0.45
  (humans walk after their 2nd-3rd offer; a gap kept large costs them all).
* Shape-fit deadline play against schedule agents (boulware, linear, CSB,
  aspiration, Gahboninho, optimal stopping): 6-7 points each from 1-2 for a
  conceder (theory: last-mover power plus learning).
* Probes at the fitted limit: naive acceptor 6.7 -> 12.6, optimal stopping
  7.3 -> 10.6 (it accepts offers worth >= 6-8% of its room).
* Reciprocity handling: TFT-abs 1.5 -> 6.3. WSLS concession pump: 1.8 -> 4.3.
  Posted-price decoding: GD 4.5 -> 6.2. Split detection: 12.6.
* Process: CRN-paired comparisons and fresh-seed checks (777, 4242) caught
  seed-specific gains; removing a BLAS matmul (threads burned process time)
  took the speed check from 0.69 s to 0.12 s.

## What failed, and why

* Counter-offers to humans (H_F -0.9): humans are mostly at their limit when
  my rule would accept, so a counter only costs a round of walk risk.
* Smaller concessions against relative TFT (worse at every fraction);
  an erratic-opponent mode for PonPoko (more deals at worse prices);
  trusting the WSLS pump (humans near their limit trigger it, H_F -0.1);
  a stricter second-move threshold for the human class (Gahboninho's jump).
* Unresolved conceder gap (the gen-3 leader earned 0.9 more): at its second
  offer a psi = 5 conceder looks exactly like a human; patience toward both
  costs more on H_F than it gains on one L_F agent.
* Several rules are F-specific (WSLS step size 0.1 of its room, TFT and GD
  signatures, the 25% reciprocity test); they will help on held-out opponents
  only if similar agents appear there. The hazard rule and shape-fitting are
  the most general parts.
* Exploitability was not addressed: the O_dev challenger took 9.1 from my
  gen-1 entry (X_dev 4.11): holding at the extreme and accepting any IR
  offer at the seller's final response are easy to exploit by design.
* Usage pauses (about four hours after each hour of work) cost three
  generations of iteration; from gen 2 on I submitted early to protect the
  entry, which limited validation.

## Strongest strategy

`strategies/w2_adaptive_g3.py::W2Adaptive` (v12): +0.042 S over v11 averaged
over three development seeds and +0.03 on the arena seeds; in the final
arena it trails w4_probe_e by 0.208 at n 20,000.
