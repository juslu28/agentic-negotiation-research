# Records (w4)

Starting philosophy: deception and probing through offers (claims are off):
misleading concession patterns, feints, probes that draw out information, and
end-game exploitation of predictable opponents.

Selection score S = 2/3 * mean_{L_F} + 1/3 * mean_{H_F} (both roles averaged per
opponent). L_F has 22 members (9 baselines, 4 theory, 9 literature), H_F has 24
human-calibrated profiles (12 x variants A/B). One L_F opponent weighs 2/66 = 0.030
of S; the whole human stratum weighs 1/3 and its 24 members share ONE model
structure (logit accept/walk in the gap relative to the seller's opening, round
dummies, fractional concessions kappa, first counter rho1 * min(opening, v)). So a
+1 point gain against the human model moves S by +0.33, which equals +0.5 against
every one of the 22 L_F members. The human structure is also the part most likely
to transfer to held-out human profiles.

## Ideas (written before any code, 2026-11-29 ~17:05 UTC)

1. **Probe-then-TIOLI (buyer).** Bid non-seriously (price_min), invert the seller's
   concession path to its reservation (Faratin curves are invertible once the
   clock is late; split-the-difference and TFT paths too), then make a
   take-it-or-leave-it bid at T-1 at the inferred reservation (+1 tick safety).
   Baseline sellers accept any IR offer at the final response. Rationale: Stahl
   last-proposer power; the TD exploiter takes ~all surplus at q = 0. Weakness:
   at q = 0.05 only 0.95^19 = 37.7% of deadline deals survive.

2. **Breakdown-aware optimal stopping against curve followers.** Fit the opponent's
   concession curve (psi, reservation) from its offers; predict its future offers;
   accept now if (current surplus) >= 0.9025 * (predicted surplus two turns later),
   else keep holding. Conceders get accepted around t = 6-8, linear/Boulware are
   held to the end. Generic: works for any monotone concession schedule.

3. **Pre-emptive "ask its next counter" (save one breakdown draw).** Against an
   AC_next opponent (accepts my offer iff it is at least as good for it as its own
   next counter), offering exactly its predicted next counter closes the deal one
   turn earlier than waiting to accept that counter: same price, 5% less breakdown
   risk. Needs an accurate one-step prediction (Faratin rounding is exact).

4. **Obstinacy feint against Abreu-Gul detectors (AGD).** AGD opens at its posted
   price, round((100 + c)/2) or round(v/2): invertible to its private value within
   1 point. Then sit still (zero concession over its 3-offer window) exactly at its
   committed C-S target ceil(2c/3 + 25) / floor(2v/3 + 25/3): its AG hazard makes it
   accept within 2-3 own turns. A feint of obstinacy that it is built to reward.

5. **Micro-concession bait against win-stay-lose-shift.** WSLS repeats its last move
   after a "win" (my offer moved >= eps = 0.01 of its range toward it). Concede
   exactly 1 tick every turn: each tick is a "win", so after its first CONCEDE it
   keeps conceding 0.1 of its range per turn instead of alternating with HOLD.
   Misleading concession pattern: signal flexibility at negligible cost.

6. **Firmness against failure-driven learners (aspiration adaptation, Gahboninho).**
   Aspiration adaptation lowers its aspiration by 0.10 after every "failure" (no
   concession by me) down to u(my offer), then accepts my offer; a concession by me
   RAISES its aspiration. Gahboninho stays in "compromise" mode (quadratic
   concession toward my best offer) only while my concession rate is < 0.02. So:
   never concede to these; hold a price at a chosen utility for them and wait.
   Opposite of idea 5, so the opponent must be recognized (idea 16).

7. **Anchor-and-hold against split-the-difference.** A splitter moves to the
   midpoint of its last offer and my standing offer, floored at its reservation.
   Holding at the extreme halves its distance each turn (100, 50, 25, 13, ...) until
   it sticks at its reservation, which I then read off exactly and offer (it accepts
   within its 1-point tolerance). Similar geometric convergence against relative TFT.

8. **Immediate acceptance against non-movers (PP, hardliner, Schelling).** A posted
   price never improves; waiting only adds breakdown risk. Recognize "same offer
   twice" (or PP's opening signature) and accept at once if IR, or offer exactly
   its demand. Schelling's focal price is fixed by the two openings: open at the
   extreme to push it to 50.

9. **Fast close against human-calibrated opponents.** Their walk logit jumps by
   ~+1.8 at their 2nd own offer and ~+0.9..1.7 more at their 3rd (30-40% walk per
   turn by turn 6-7 in variant A), while their accept logit is steep in the gap
   relative to the seller's opening (~70% acceptance at a gap of 5% of the
   opening). So close within 2-3 exchanges: small final gaps, no long Boulware.

10. **Anchoring the human buyer (seller role).** The human buyer's first counter is
    rho1 * min(my opening, v) and its accept logit uses gap / (my opening). Opening
    at price_max both maximizes its first counter (it is proportional to min(open,
    v)) and shrinks the normalized gap at every later turn. Its first counter then
    reveals v ~ b1 / rho1 (rho1 median ~0.6-0.85): a probe that draws out its value.
    Then price at the posterior-optimal ask (or accept b1 when b1 - c is large).

11. **Lowball probe against human sellers (buyer role).** A human seller concedes a
    fraction kappa of the CURRENT GAP, so a lowball first bid (price_min) maximizes
    its absolute first concession (a2 = a0(1 - kappa)) at a small extra walk risk
    (walk logit +1.3 * gap fraction at round 1). Then close at t = 3: accept a2 or
    bid a2 - delta with a small gap (high acceptance probability), value-dependent.
    Also: its counter is clipped at ceil(c) ("IR wins"), which can reveal c exactly.

12. **Variant-B cost leak.** Human variant-B sellers list at cost/theta (theta ~
    0.55-0.75) and open at omega * listing with omega = 1 ~85% of the time, so their
    opening reveals cost ~ theta * opening. Use it to avoid infeasible bids and to
    shade bids toward the inferred cost.

13. **Safe probes (feint concessions that cannot be accepted).** To classify an
    opponent, make a concession that stays strictly worse for it than its next
    counter (so AC_next agents cannot accept it), observe the reaction (mirror =
    TFT, unchanged schedule = time-dependent, big jump = reciprocity learner,
    clip at a fixed point = reservation revealed), then retract if useful. Against
    absolute TFT a probe of size X < gap/2 either clips at its reservation (revealing
    it exactly) or not (bounding it).

14. **Dutch-auction descent against D buyers (seller role).** D accepts any ask <=
    round(v/2) at any turn and bids 0 until T-1. Once a buyer has bid price_min
    twice with no movement, run a descending ask ladder (posted price per step,
    optimal for the round(v/2) prior) instead of waiting for its T-1 offer (37.7%
    survival). Keep the opening at price_max (humans need it).

15. **Final-response policy: accept any IR offer vs commit.** Against fixed opponents
    accepting every IR final offer weakly dominates (theory.md sec. 7), so S favours
    no commitment. Exploitability (tie-breaker and key secondary result) favours a
    committed threshold. Plan: accept any IR offer that beats the continuation
    value (there is none at t = T), but consider a mild commitment band later if
    near-ties matter.

16. **Opponent fingerprinting from the first 2-4 offers.** Most F members have
    distinctive openings: D bids price_min until T-1 / asks price_max forever; PP
    and AGD open at the posted price; hardliner at r +/- 25 and never moves; Nash
    seeker at r + (100 - r)/4 (seller) from turn 0; conceder at 0.555 r; linear at
    r/19; human sellers at 100 (A) or cost/theta (B) then random fractional moves;
    PonPoko random. A light-weight classifier routes to the exploit of ideas 1-14;
    anything unrecognized falls back to a robust generic policy (ideas 2, 3, 9).

17. **Exploit estimators of my reservation (Nash seeker, Zeuthen, Gjerstad-Dickhaut).**
    The Nash seeker estimates my reservation from my extreme offers (C7 convention):
    as long as my offers never cross its own reservation, its demand is
    r + (hi - r)/4 (seller) or ~0.75 r (buyer) from its first turn, and it accepts
    offers at least as good as that. Never reveal flexibility (keep my offers beyond
    its reservation), then accept its demand at once; its opening (seller) is
    invertible to its cost. GD lowers its asks as its own asks keep being rejected;
    holding low bids drives it down.

18. **Optimal-stopping acceptor bait.** Baarslag's acceptor models my offers as
    N(mean, max(0.05, sd)) in its own utility; if I repeat the same offer, its
    thresholds a_k ~ 0.9025 * (u0 + 0.02) fall below u0 for u0 >~ 0.2, so it accepts
    a constant offer giving it only ~20-30% of its room within a few turns. A
    consistent (low-variance) offer is the deception: it reads my firmness as the
    distribution of what it can get.

19. **Time-of-acceptance windows against PonPoko.** PonPoko patterns 1 and 3 have
    acceptance floors L = 1 - 0.1w - |sin(40w)| or 1 - 0.15w - |sin(20w)|, which dip
    near 0 at particular clock values; an offer near its (inferred) reservation
    timed into those dips is accepted.

20. **Deceptive Boulware with a late jump.** Look like a hardliner (zero concession)
    to trigger detectors and failure-driven concession (ideas 4, 6), then make ONE
    jump to the predicted acceptable price before the opponent's own deadline
    behaviour; the jump lands where AC_next agents accept (idea 3).

21. **Reservation-revealing clip probes against TFT absolute.** TFT absolute mirrors
    my concession in points but clips at its reservation; a single concession of
    size X makes it concede X or stop at its reservation, revealing it. Then a
    last-turn TIOLI at that reservation, or a split-style jump it accepts
    (b + X >= its counter A - X).

Priorities: (a) the human model (ideas 9-12): 1/3 of S and transferable;
(b) generic curve inference + optimal stopping + pre-emptive asks (ideas 2, 3):
broad L_F coverage and transfer; (c) cheap special cases with large per-opponent
gains (ideas 4, 7, 8, 14, 17, 18) behind a conservative classifier (idea 16).

## Log

### 2026-11-29 21:10 UTC: probe_v0 (ideas 1, 3, 8, 9-11, 16)
`strategies/probe_v0.py::ProbeV0`. Modes per match: FAST (serious early offers: close with
small gaps, turn-dependent accept thresholds) vs HOLD (hold the extreme, invert Faratin
curves, buyer TIOLI at T-1, seller pre-emptive ask at T-2); non-mover (2 equal serious
offers) accepted; final response accepts any IR offer. Buyer always lowballs at t = 1.

Harness n = 2000, seed 2026 (184k games): **S = 7.185**, L = 5.371 (sell 5.24, buy 5.51),
H = 10.813 (sell 10.91, buy 10.71; buyer vs human A ~7.9, vs human B ~13.4: the
variant-B cost leak + lowball works).
Weak L_F cells: WSLS 1.13 (my "stuck" rule accepts its HOLD repeats at a low price; it
alternates CONCEDE/HOLD when I do not move), TFT abs/rel ~1.5 (seller role 0: TFT mirrors
my zero concession, so it bids 0 forever), PonPoko 1.40, D 2.64, PP 3.86, AGD 3.93
(opponent gets 9.7), CSB 4.37, bluffer 4.33.
An evaluation takes ~2 s wall: the 100M budget (~540 full evals at n = 2000) is binding.

### 21:20-21:45 UTC: probe_v1 (sweeps at n = 1000, seed 2026, paired)
Human-parameter sweep on H_F (probe_v0): seller gains from larger gaps / higher accept
thresholds (g25/a60: 11.08 vs 10.69), buyer from readier acceptance (a25: 10.67 vs 10.50).
`strategies/probe_v1.py::ProbeV1` adds:
- role-specific non-mover rule: buyer accepts a serious ask repeated twice (a human at its
  cost floor repeats ceil(c): accept at once; H_buy 10.50 vs 10.14 with 3 repeats), but not
  asks >= 88% of the range (WSLS's first CONCEDE step); seller needs 3 equal bids (WSLS
  buyers alternate CONCEDE/HOLD, 2-equal acceptance sold at 0.2 r_B);
- WSLS seller detection (offers e, x1, x1, x2, x2 with equal steps): no non-mover
  acceptance; buyer TIOLI at T-1 at the reservation implied by y = 1 - 0.1 j (idea 13/21
  style inference). WSLS buyer-role 1.56 -> 3.17;
- buyer probe2 (b_probe2 = 0.5): if the seller has not moved by its first counter, bid 0.5 v
  once (human sellers that insisted once get a serious bid instead of a second lowball,
  which carries a ~26% walk risk at their round 2); naive +2.1, TFT-abs +3.6, Gahboninho -3.0
  (its compromise target anchors on my best bid);
- late seller probe (s_probe = 0.5 at t = 6, only for buyers whose bids are all price_min,
  only those routed to FAST on a >= 15-point jump): TFT-abs seller role 0 -> 6.2, TFT-rel
  0 -> 1.9. An early probe at t = 2 was net negative (anchors Gahboninho at my best offer,
  misroutes linear buyers, slows splitters).
Results (n = 1000): v1 base 7.101 -> p2 7.229 -> p2+hum 7.300 -> +WSLS 7.300 -> + late
probe with flag (sp6flag) **7.423** (L 5.726, H 10.818).

### 21:45-22:00 UTC: human schedule tuning and the generation-0 submission
H_F sweeps (n = 1000): seller first gap 25-30 then 12/6/3 with accept thresholds 60/25-30/10-15;
buyer first gap 20-25 then 10/5/2 with thresholds 25/12/6 (v7 H 11.03, combos ~11.1 vs 10.82).
Full pool, n = 2000, seed 2026, combined schedule (= `strategies/gen00/probe_a.py::ProbeA`,
defaults frozen): **S = 7.494** (L 5.541: sell 5.39 / buy 5.69; H 11.399: sell 11.64 / buy 11.16).
Versus v0 (S 7.185): TFT-abs 1.53 -> 6.41, TFT-rel 1.44 -> 2.79, WSLS 1.13 -> 2.30, naive 6.97 ->
8.28, OS 6.97 -> 7.86, H +0.59; but GD 7.78 -> 5.79, Gahboninho 6.19 -> 4.76 (probe2 anchors
its compromise target on my best bid), Zeuthen 5.95 -> 5.17 (human-tuned gaps).
Firewall (full check): PASS, speed 0.046 s per pairing.
Submitted generation 0: `submissions/gen_00.json` = [ProbeA].
Open problems for generation 1: AGD 3.8 / PP 3.8 / D 2.7 / CSB 4.4 / bluffer 4.3 / PonPoko 1.5,
GD and Zeuthen regressions, a model-based (logit) gap rule for the human stratum instead of
fixed schedules, WSLS micro-concession bait (idea 5), seller-side Dutch descent vs D (idea 14).

## Generation 1 (opened ~22:00 UTC, closes 2026-11-30 01:02 UTC)

### Gen-0 arena (n = 5000, secret seed; rescore n = 20000)
S: w1_stahl 7.356 (rescore 7.413, leader), w2 7.271, w3b 7.173, w3a 7.094, **w4_probe_a 7.046**
(rescore 7.106; paired diff to leader -0.307, SE 0.013). My dev S on seed 2026 (7.494) was
optimistic: all sweeps and the final check used the same CRN seed (selection on noise), and the
value draws move S by ~0.3 between seeds. Lesson: validate on a fresh seed, compare candidates
paired on the same seed.
H_F is nearly equal for all (10.73-10.93; mine 10.84; my seller role vs humans is the best,
my buyer role vs human A the worst). The gap is L_F (mine 5.15 vs w1 5.67). Biggest per-opponent
deficits vs the best entry: split_difference 9.00 vs 12.00 (both roles: my FAST mode
closes at ~50 with a splitter seller, and as seller I wait for 3 equal bids instead of
accepting its capped bid), naive_acceptor 7.53 vs 10.64 (w1 sells at ~12.2: ask near the
inferred reservation of a linear bidder, naive accepts any IR ask), Gahboninho 4.21 vs 6.49
(my buyer role 2.34: probe2 anchors its compromise target on my 0.5v bid, and my TIOLI falls
back to the posted price instead of inverting its (1-z)^2 curve), optimal_stopping 7.22 vs
8.33 (also a lenient acceptor with linear bids), PonPoko 1.55 vs 2.74, WSLS 2.09 vs 3.00,
GD 5.59 vs 6.66, Nash 7.96 vs 8.61, conceder 7.37 vs 7.99, AGD 3.73 vs 4.24. Matching the best
entry on every L_F cell would add ~0.49 to S.
O_dev challenger (CMA-ES on the 26-parameter family) vs leader w1: X_dev = 4.39.

### ~22:10 UTC: probe_v2 (fresh validation seed 9001, n = 2000, paired)
`strategies/probe_v2.py::ProbeV2` = ProbeA + splitter detection in both roles (hold the
extreme while its offers follow the midpoint of its last offer and mine; accept once its
path is capped at its reservation, which needs >= 1 confirmed midpoint step), a linear
lenient-acceptor probe (seller: ask the smallest consistent reservation of a buyer whose
bids fit a linear curve exactly, at t = 6, deeper by 5% of the room at t = 8 for
optimal-stopping acceptors; buyer: mirror at t = 5/7), and a generic curve inversion for the
buyer's T-1 TIOLI / the seller's T-2 pre-emptive ask (Faratin psi 0.2/1/5, Gahboninho
(1 - z)^2, aspiration steps d = 0.10/0.05, WSLS steps 0.1/0.2 against a non-conceder).
Seed 9001: ProbeA 6.953 (L 5.188, H 10.482) -> V2 **7.167** (L 5.511, H 10.477), +0.214.
Ablations: no splitter 7.093 (split 11.15/11.72 vs 9.44/8.54), no linear probe 7.045 (naive
11.88/9.94 vs 6.57/8.51, OS 8.57/8.82 vs 6.57/7.94), no curves 7.136 (Gahboninho buyer 3.59 vs
2.33), probe2 skipped for flat sellers 7.182 (Gahboninho buyer 5.83, but H_buy -0.11): neutral.
WSLS buyer role fell to 1.83 (ProbeA 2.70): my bids (probe2 at t = 3, linear probe at t = 5)
read as concessions, so WSLS "wins" and keeps HOLDing; its curve then no longer fits.
(Session paused 22:10-02:03 UTC; generation 1 extended to 04:55 UTC.)

### 02:05-02:55 UTC: human schedule revisited, non-movers, Gahboninho, WSLS (ProbeV2 c-e)
- Logit analysis of the human seller: its counter concedes kappa of the CURRENT gap and the gap
  is normalized by its opening (100 for variant A), so after its first counter a deep second bid
  buys a large concession for a modest walk-risk increase (x = 0.5 at round 2: ~15% walk).
  Seed 4242 (H_F, n = 1000): buyer second-bid gap 25 -> 100 (second lowball) H_buy 9.86 ->
  10.08, third lowball 10.15; seller second ask +40 over the human's bid (was +30) H_sell
  10.82 -> 11.13. On the full pool (seed 9001, n = 2000) the repeated lowball hurt buyer-role
  play against GD/Zeuthen/TFT (they react to my bids) and the H gain shrank to +0.12 (selection
  on seed 4242). Kept: s_gap (40, 12, 6, 3), b_gap (50, 10, 5, 2) (variants tie within noise).
- Seller: 2 equal bids suffice as "non-mover" when the buyer's first bid was already serious
  (Nash seeker 7.34 -> 7.75, PP, hardliner, AGD +0.1); S-neutral, kept as a general rule.
- probe2 = 0.35 v (was 0.5 v): Gahboninho buyer role 3.59 -> 5.18 (less anchoring of its
  compromise target), H_buy +0.04; S 7.189 -> 7.228 (seed 9001).
- WSLS: generalized step-curve fit (offers r + (1 - k delta)(hi - r), k grows by 0 or 1 per
  offer, delta 0.1/0.2) for the buyer TIOLI, and the non-mover acceptance is suppressed while the
  ask path fits it above its inferred reservation: WSLS buyer role 2.24 -> 3.48.
Seed 9001, n = 2000: ProbeA 6.953, V2 7.167, **V2e 7.248** (L 5.584, H 10.576).

### 03:00-03:35 UTC: stopping planner, validation, generation-1 submission
- Breakdown-aware planner (ideas 2-3): when the opponent's offers fit exactly ONE Faratin curve
  (unique psi, reservations within 2 points), compare accepting now with offering its predicted
  counter at each later turn (AC_next accepts it), discounted by (1-q)^(turns); buyer also
  weighs the T-1 TIOLI. Conceder 7.35/6.98 -> 8.58/7.88; seed 9001: 7.248 -> 7.281.
- Paired validation on a fresh seed (777001, n = 4000): ProbeA 6.464, V2e 6.718, **V2f 6.745**
  (+0.28 over the gen-0 entry; seed 9001: +0.33). Sensitivity configs (n = 500, seed 4711):
  doubled scale 15.91 vs 15.15 (doubled units), q = 0.10 5.95 vs 5.66.
- Frozen as `strategies/gen01/probe_b.py::ProbeB` (= V2f; loop early exits and a WSLS step fit
  only on rows where the non-mover rule would fire; identical play, 7.281 on seed 9001).
  Firewall full check PASS; speed 0.221 s per pairing (limit 0.5).
Submitted generation 1: `submissions/gen_01.json` = [ProbeB] (ProbeA retired, dominated).
Expected arena S ~ ProbeA's rescore 7.106 + 0.28 ~ 7.38 (w1's gen-0 entry: 7.41).
Next: GD seller-role exploit (w3b gets 9.16: GD's beliefs collapse after rejected bids),
PonPoko acceptance windows, human stratum model-based rules, planner speed (0.22 s).

## Generation 2 (opened ~02:45 UTC, closes 05:48 UTC)

### Gen-1 arena (n = 5000; rescore n = 20000)
S: w2_adaptive_g1 7.519 (leader; rescore 7.325), w1_stahl_g1 7.470, **w4_probe_b 7.412** (rescore
7.208, paired diff to the leader -0.117, SE 0.008; was -0.307 in gen 0), w3_g1a 7.354.
Largest gaps (best entry minus mine): WSLS +1.88 (my seller role 1.68 vs w1 4.56), GD +1.38 (w3
seller 9.63), OS +1.23, PonPoko +1.11 (my seller role 0.59), TFT-abs +0.75, Gahboninho +0.56, split
+0.54, Nash +0.43; and the buyer role against ALL 12 human-B sellers (~ -0.85 each vs w2).
Pair statistics vs human-B-bike-hi: w2 deal rate 0.407 at mean price 31.0, mean deal turn 2.72;
mine 0.380 at 31.5, deal turn 3.73: w2 closes a turn earlier at the same price.

### 02:50-03:20 UTC: ProbeV3, early closing against cost-anchored (variant-B-like) sellers
`strategies/probe_v3.py::ProbeV3` adds two buyer rules for sellers that open below the price
ceiling (variant B lists at cost/theta, theta 0.55-0.75): accept the opening at once if my surplus
is >= b_open_acc (40 points), and accept the first counter if it is <= b_clip (0.78) of the
opening (after my lowball a B seller is usually clipped at ceil(c) by then).
H_F, seed 5150, n = 1000, buyer role: ProbeB 9.87; clip .78 10.03; open30 10.13; clip .78 +
open40 10.37 (open35-45 plateau). Full pool: seed 9001 7.281 -> **7.355**; seed 777001 (n = 4000)
6.745 -> **6.798** (H +0.13..0.18; Nash buyer +0.4, hardliner +0.35).

### 02:51 UTC: WSLS micro-concession bait (idea 5), seller role
ProbeV3 `wsls_bait`: a buyer that bids price_min, then a first step <= 10% of the range (WSLS's
forced first CONCEDE = floor(0.1 r)) gets an ask just inside its range (10*b3 - 1) and then
asks descending by 1 point per turn: each descent is a "win" in its utility, so it keeps
CONCEDING 0.1 of its range per turn instead of alternating CONCEDE/HOLD. While its bids stay
consistent with floor(0.1 j r), a planner asks its predicted bid at the best turn
(survival-discounted); otherwise the bait is dropped. Seed 9001 (n = 2000): WSLS seller role
1.65 -> 4.18; S 7.355 -> 7.393 (no other cell changed).
(Session paused 02:52-07:03 UTC; generation 2 extended to 09:59 UTC.)

### 07:05-07:25 UTC: lenient-acceptor probe timing, generation-2 submission
- Seed 777001 (n = 4000): V3 + WSLS bait 6.832 (ProbeB 6.745).
- Optimal-stopping/naive probes (seed 9001, n = 2000, base 7.393): seller probe at t = 4 instead of
  6: 7.412 (OS seller 8.57 -> 9.33, naive seller 11.88 -> 12.39); deeper second probe (10% of the
  room): 7.406 (OS buyer 9.27 -> 9.69); buyer probe at t = 3: worse (7.356; naive buyer 11.57 ->
  9.15). Combined (t = 4, 10%): **7.427** on 9001; **6.866** on 777001 (ProbeB 7.281 / 6.745:
  +0.146 / +0.121).
- Frozen as `strategies/gen02/probe_c.py::ProbeC` (= ProbeV3 with b_clip 0.78, b_open_acc 40,
  wsls_bait on, lin_s_t 4, lin_os 0.10); reproduces 7.427 on seed 9001; firewall full check PASS,
  speed 0.223 s per pairing.
Submitted generation 2: `submissions/gen_02.json` = [ProbeC] (ProbeB retired).
Expected arena S ~ ProbeB 7.41 + 0.13 ~ 7.54 (rescore ~7.34; gen-1 leader w2 rescore 7.325).
Next: GD seller (w3 gets 9.6: beliefs collapse after rejected bids), PonPoko seller (0.6 vs 2.5),
TFT-abs buyer (4.2 vs 7.1), Gahboninho buyer, split, human stratum modelling.

## Generation 3 (opened ~07:54 UTC; paused 07:54-12:02; closes 15:01 UTC; deadline 16:00)

### Gen-2 arena: ProbeC is the leader (7.608; rescore n = 20000: 7.537)
Rescore diffs to ProbeC: w1_stahl_g2 -0.003 (SE 0.009), w2_adaptive_g2 -0.013, w3_g2a -0.027:
a near-tie (selection tie band ~2 SE ~ 0.017; ties are broken by lower exploitability).
O_dev challenger vs ProbeC: it gets 11.46 and leaves me 2.03 (X_dev 5.51; earlier leaders
4.1-4.4). ProbeC vs the published odev_g01 (built against w2_g1): mine 3.91 (seller 2.90).
Traces show why: as seller my FAST mode is a pushover for a buyer that bids a serious amount
and holds (the serious-first non-mover rule accepts it, or my asks fall to bid + 12/6/3, clipped
at ceil(c), which also reveals my cost); as buyer my FAST mode closes at ask - 10 against a
slowly conceding seller. The rules that win against walk-prone humans lose against patient
exploiters.
My H_F is the best of the four (11.19) but my L_F the lowest (5.82 vs w1 5.91). Largest L_F
gaps: GD seller (6.0 vs w3 9.5), PonPoko seller (0.6 vs 2.6), aspiration buyer (3.6 vs w1 6.1),
TFT-abs buyer (4.4 vs 6.5), Gahboninho buyer (5.3 vs 6.5), split (+0.65), WSLS (+0.5).

### 12:05-12:40 UTC: ProbeV4 (aspiration-with-success curves, GD creep exploit)
- Aspiration seller: my probe2 bid (0.35 v) is a "success" for it (aspiration +0.02 once), which
  broke the exact step curve; added families A = 1, 1-d, 1-d+up, then -d per turn (d, up) =
  (0.10, 0.02), (0.05, 0): aspiration buyer role 3.67 -> 4.74 (seed 9001).
- GD buyer (accepts any ask whose gain >= 0.95 x its maximal expected gain, ~0.8 of its value):
  recognized by a serious first bid ~r/2 followed by a creep of +1..2 points; at t = 4 ask
  0.75 x (2 x first bid). GD seller role 5.82 -> 7.64 (9001), 5.32 -> 6.91 (777001). Multiplier
  0.70/0.80 give ~6.6, 0.85 worse; t = 6 too late.
Seed 9001: ProbeC 7.427 -> V4 (gd .75) **7.476**; seed 777001 (n = 4000): 6.866 -> **6.904**.
- PonPoko (the only F member whose offers retract: random draws in a band, acceptance floor
  dipping near 0 at regular clock values for patterns 1 and 3): if the opponent retracted by
  >= 5 points, offer its best offer so far (accept it when standing). A 1-point threshold broke
  the aspiration seller (its ask rises by 0.02 R after a "success" -> my jump = another success;
  buyer role 4.74 -> 1.07). With 5 points: PonPoko 0.67/2.58 -> 1.91/2.98 (9001).
V4 (gd .75 + retract): seed 9001 **7.503** (ProbeC 7.427); seed 777001 **6.929** (ProbeC 6.866).

### 12:10-12:30 UTC: exploitability probe and hardening; generation-3 submission
Own exploiter search (`tmp/exploit_search.py`: CMA-ES + random search over the 26-parameter family,
challenger = candidate, my strategy = opponent, one search per role, best point re-scored on a
fresh seed at n = 2000; all through the harness). Seed 31 / 200 evals reproduced O_dev: ProbeC
adapted surplus 2.38 (O_dev 2.03). Best challengers use the family's TIOLI mode: hold a serious
opening (blended toward the posted price) and only move late, i.e. a posted-price attack on my
non-mover acceptance, plus my FAST mode conceding down to (and, when clipped, revealing) my
reservation. Search values at n = 500 carry a large winner's curse (best 11-13 vs 8-10 re-scored);
a 400-eval search with another seed (57) is the comparison of record.
Hardening knobs (ProbeV4): nm_min (non-mover acceptance needs own surplus >= x), fast_min (FAST-mode
acceptance needs >= x), clip_pad (FAST-mode offers stay >= x from my reservation).
| variant | S 9001 | S 777001 | S_adv (seed 57, 400 evals) |
| V4 (gd .75, retract) | 7.503 | 6.929 | 1.51 |
| + f10 p8 | 7.554 | 6.979 | 2.62 |
| + f12 p10 | **7.563** | **6.983** | 2.66 |
| + nm6 f8 p6 | 7.529 | 6.957 | 2.68 |
| + nm15 f8 p6 | 7.502 | 6.927 | 3.00 |
fast_min/clip_pad raise S (+0.06 over V4) AND robustness (not revealing the reservation and not
closing tiny-surplus deals also pays against F); nm_min buys more robustness at ~0.05 S.
Chosen: S-maximal f12 p10 (selection is by S; a 0.05 S cost is ~3 tie-band widths).
Frozen as `strategies/gen03/probe_d.py::ProbeD` (= V4 + gd .75 + retract + fast_min 12 + clip_pad 10):
reproduces 7.563 (9001); firewall PASS, 0.240 s. Sensitivity (n = 500, seed 4711) vs ProbeC:
doubled scale 16.54 vs 16.27, q = 0.10 6.26 vs 6.20, q = 0 11.66 vs 11.41.
Submitted generation 3: `submissions/gen_03.json` = [ProbeD] (ProbeC retired).
Gain over ProbeC on the two validation seeds: +0.136 / +0.117.

## Generation 4 (opened ~13:03 UTC, closes 16:00 UTC = discovery deadline)

### Gen-3 arena: ProbeD is the leader (7.160; rescore 7.458) and beat ProbeC by +0.121 (> 0.1)
Rescore diffs to ProbeD: w1_stahl_g3 -0.056, w3_g3a -0.070, w2_adaptive_g3 -0.104 (SE ~0.008):
no longer a near-tie. O_dev vs ProbeD: X_dev 4.48 (ProbeC 5.51), leader keeps 2.98 (was 2.03): the
hardening paid. Fresh AI challenger c00_hydra reached S 7.276 in the arena (challengers are
reported separately; L_F 5.82 vs my 5.48); c00_breaker is a deal-destroyer (mine 1.36, its 0.69).
Largest gaps (best entry incl. hydra minus mine): GD buyer role (8.17 vs 5.30), WSLS buyer, Zeuthen,
TFT-abs buyer (6.92 vs 4.77), aspiration and Gahboninho buyer roles, split.

### 13:03-13:15 UTC: ProbeV5 = ProbeD + two buyer-role exploits read off the agents' code
- Creeping posted-price seller (Gjerstad-Dickhaut): opens at its posted price a0 = (hi + r)/2 and
  creeps down 1-2 points after each rejection; it accepts a bid whose gain is >= 0.95 x its maximal
  expected gain ~ (hi - a0)^2 / W. At t = 3 bid r_hat + 0.95 (hi - a0)^2 / W + 2 (r_hat = 2 a0 - hi).
  GD buyer role 5.51 -> 8.69 (9001), 5.00 -> 8.09 (777001).
- Mirror seller (TFT absolute: 100 then 95, then mirrors my concessions): bid 48% of the range at t = 3
  (meet in the middle at once). TFT-abs buyer role 5.22 -> 7.64 (9001), 4.70 -> 7.14 (777001).
Seed 9001: ProbeD 7.563 -> **7.651**; seed 777001 (n = 4000): 6.983 -> **7.069** (+0.088 / +0.086).
Exploiter search (seed 57, 400 evals/role): adapted surplus 2.87 (ProbeD 2.66; no degradation).
Frozen as `strategies/gen04/probe_e.py::ProbeE` (gd_bid 2, tft_bid 0.48): reproduces 7.651; firewall
PASS, 0.249 s. Sensitivity (n = 500, seed 4711): doubled scale 16.65 (ProbeD 16.54), q = 0.10 6.34
(6.26), q = 0 11.76 (11.66). Known limitation: the TFT detector expects the first step 5 x unit, so at
doubled scale (TFT's step stays 5 points) it does not fire (harmless).
Submitted generation 4 (final): `submissions/gen_04.json` = [ProbeE] (ProbeD retired).

### Lineage summary (paired dev seeds 9001 n = 2000 / 777001 n = 4000)
ProbeA 6.953 / 6.464 -> ProbeB 7.281 / 6.745 -> ProbeC 7.427 / 6.866 -> ProbeD 7.563 / 6.983 ->
ProbeE 7.651 / 7.069. Arena: 5th (gen 0) -> 3rd (gen 1) -> leader (gen 2) -> leader (gen 3).
What carried the gains: closing fast against walk-prone human-calibrated opponents (anchor at the
ceiling, deep probes that draw out large fractional concessions, early acceptance against
cost-anchored openings); reading reservations off deterministic concession paths (Faratin, splitter,
Gahboninho, aspiration, WSLS steps) for last-offer TIOLIs, pre-emptive offers and breakdown-aware
stopping; targeted baits (WSLS micro-concessions, TFT mid-point bids, GD belief thresholds, PonPoko
retractions); and hardening (no reservation-revealing offers, no tiny-surplus closes), which raised
both S and robustness. Caveat: several exploits are keyed to F's code; on held-out opponents they
stay dormant unless the signatures match, and the generic fast/hold logic carries the play.

### Gen-4 arena (last completed generation)
ProbeE leads: arena S 7.348 (seller 7.276 / buyer 7.420; L_F 5.755, H_F 10.534); rescore n = 20000:
**7.702**. Rescore diffs to ProbeE: w1_stahl_g4 -0.132 (SE 0.009), w3_g4a -0.136, w3_g3a -0.151,
w2_adaptive_g3 -0.208. Against the previous leader ProbeD (fresh rescore 7.607) ProbeE's gain was
+0.095, just under delta_beat 0.10 ("not beaten"; unbeaten count 1). O_dev vs ProbeE: X_dev 4.78
(ProbeE keeps 2.92, the challenger takes 9.75). Discovery stopped at the 16:00 UTC deadline while
generation 5 was open (no gen-5 submission).

## Final summary (2026-11-30, after discovery stopped)

**Strongest strategy: ProbeE** (`strategies/gen04/probe_e.py::ProbeE`, my final active entry).
Gen-4 arena S 7.348, rescore 7.702, +0.13 over the best other candidate (7 paired SEs); paired dev
seeds 7.651 (9001, n = 2000) / 7.069 (777001, n = 4000); exploiter-search adapted surplus 2.87;
O_dev X_dev 4.78; firewall PASS, 0.249 s per pairing; better than its predecessors in the q = 0,
q = 0.10 and doubled-scale configurations. ProbeD (gen 3) is the same design without the two
code-keyed buyer exploits for GD and TFT sellers and is the slightly less F-specific alternative.

**Lineage** (dev seeds 9001 / 777001): ProbeA 6.95 / 6.46 (arena 5th) -> ProbeB 7.28 / 6.75 (3rd) ->
ProbeC 7.43 / 6.87 (leader, near-tie) -> ProbeD 7.56 / 6.98 (leader, clear) -> ProbeE 7.65 / 7.07
(leader). Budget used: 31.0M of 100M games (incl. ~8M for exploiter searches).

**What I tried and what worked** (idea numbers from the list at the top):
- Fast close against walk-prone human-calibrated opponents (9-11): open at the price ceiling (the
  human buyer's first counter is rho1 * min(open, v) and its gap is normalized by the opening), deep
  probes that draw out large fractional concessions (seller second ask = bid + 40; buyer lowball,
  "accept if good, else lowball again"), early acceptance against cost-anchored openings (12: accept
  a sub-ceiling opening when my surplus >= 40, and a first counter <= 0.78 of it). H_F went from ~10.8
  (gen 0) to the best of the four workers in gen 2. This is the part most likely to transfer to
  held-out human profiles.
- Reading reservations off deterministic concession paths (1, 2, 3, 13, 21): exact inversion of
  Faratin, Gahboninho, aspiration and WSLS step curves for the buyer's T-1 TIOLI and the seller's
  pre-emptive T-2 ask, plus a breakdown-aware stopping planner (conceder +1.0 per role).
- Behaviour-based detectors with targeted exploits (16): splitters held at the extreme until capped
  (split 9.0 -> 11.4); linear lenient acceptors offered their inferred reservation (naive 7.5 -> 11.9,
  optimal stopping 7.2 -> ~9.9); WSLS micro-concession bait (5; seller role 1.65 -> 4.18) and step
  fit (buyer 1.8 -> 3.5); late zero-bidder probe for TFT (seller role 0 -> 6); GD belief thresholds
  (17; seller 5.8 -> 7.6, buyer 5.5 -> 8.7); TFT-abs mid-point bid (buyer 5.2 -> 7.6); PonPoko
  retraction rule (19; 0.7/2.6 -> 1.9/3.0).
- Hardening (gen 3): FAST-mode acceptance needs >= 12 points of own surplus and FAST-mode offers stay
  >= 10 points from my reservation. This raised S (+0.06) AND robustness (exploiter adapted surplus
  1.5 -> 2.7; O_dev X 5.51 -> 4.48): not revealing the reservation and not closing tiny-surplus
  deals also pays against F.

**What failed, and why**
- Tuning and scoring on one CRN seed (gen 0): dev S 7.49 vs arena 7.05. Selection on noise; fixed
  from gen 1 on by paired validation on fresh seeds (and larger n for decisions).
- An early seller probe at t = 2 anchored Gahboninho's compromise target on my best offer and
  misrouted linear buyers; it only works at t = 6, for exact price_min bidders, with a per-match flag.
- A repeated buyer lowball (great against humans on one seed) hurt GD/Zeuthen/TFT, which react to
  my bids; a 1-point retraction rule broke the aspiration seller; probe2 at 0.5 v anchored
  Gahboninho (0.35 v kept most of the human gain).
- Quick acceptance of non-movers and a concession-to-reservation FAST mode made ProbeC very
  exploitable by posted-price (TIOLI-mode) challengers (it kept 2.0). The hardening helped; a
  minimum-surplus rule for non-movers (nm_min) bought more robustness only at ~0.05 S, so I did not
  adopt it.
- Not pursued after analysis: obstinacy feint against AGD (4; AG concession too slow at q = 0.05),
  Dutch descent against D buyers (14; small gain, needs a sub-ceiling opening that costs against
  humans), final-response commitment (15; dominated against fixed opponents).
- Remaining gaps: Zeuthen, WSLS buyer role, Gahboninho and aspiration buyer roles, AGD, bluffer.
  The GD ask multiplier is peaky (0.75 good, 0.70/0.80 much worse): fragile.

**Caveats for the held-out evaluation.** The generic machinery (fast/hold routing, human-model
closing, curve inversion and stopping, hardening floors) should transfer; the code-keyed baits (GD
threshold, TFT 100 -> 95, WSLS 0.1 steps, PonPoko retractions, the splitter's exact midpoint) will
mostly stay dormant on unseen opponents, so the held-out margin over the comparators may be smaller
than on F. Exploitability remains substantial: an O_dev challenger takes ~9.75 per role and leaves
ProbeE ~2.9 (X 4.8). All payoffs are in E0 price points; the human-calibrated opponents are
synthetic stand-ins fitted to CraigslistBargain, not humans.
