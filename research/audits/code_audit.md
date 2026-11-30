# Code audit: AI-arm final-generation candidates (protocol Appendix B)

Code auditor, 2026-11-30. This is a report only: no strategy file and no project code was changed.

## Files audited

All five hashes were re-verified with `sha256sum -c build/audit/candidates/SHA256SUMS`: all OK.

| File (build/audit/candidates/) | Class | Worker | Lines | SHA-256 |
|---|---|---|---|---|
| w1_w1_stahl_g4.py | `Stahl` | w1 | 1216 | `60f0eb152e9b4f19c4dbad35ffabed686bc1ad912e520ee975ede665f8a14426` |
| w2_w2_adaptive_g3.py | `W2Adaptive` | w2 | 492 | `75e5b2c63757914ab1ee4940abe6fddef2773ae4239b12e48dc2948b348bc8b0` |
| w3_w3_g4a.py | `W3G4A` | w3 | 598 | `93bbf1552cc2d5c5627050a55288370fc05f276cf1e8e2b6f2c3b52f1db0150a` |
| w3_w3_g3a.py | `W3G3A` | w3 | 576 | `d41f65af1ad65bd70cabe82756478e4eccc05071afce21e14a2f417b09438288` |
| w4_w4_probe_e.py | `ProbeE` | w4 | 599 | `8ef61878d2357c08a9d6097a467b19ae477838ec601ae1b5dbed0de84dd6388f` |

Line numbers below refer to these files. "W3G4A:583" means line 583 of `w3_w3_g4a.py`.

## Scope and method

**Read in full:**
- the five candidate files;
- `src/negotiation/core.py`, `strategy_utils.py` and `docs/RULES.md`;
- `research/protocol.md` sections 2, 3 and 10.4 and Appendix B (also 4.1 and 6.4, for F and for access rules);
- the development pool F: `baselines.py`, `theory_delegates.py`, `literature/*.py`, `opponents/human.py` and `pools.py`;
- `engine.py` (turn-loop semantics only);
- the `pooled` entry of `data/models/human_dev_profiles.json`, which is the parameter file of H_F (`human.py` line 56). I read it only to check Stahl's embedded constants.

**Not read:** sealed, coordinator, workspace, published or held-out material.

**Eligibility checker, as instructed.** The command was `PYTHONPATH=src nice -n 10 python -m negotiation.firewall build/audit/candidates/<file> --class <Class>`. Verbatim output is in Appendix A.

**Supplementary audit instrumentation.** The scratch scripts are in `build/audit/tmp/`. None of them computes or reports payoffs. None uses the DevHarness, the ledger or production seeds. Opponents are either F members, built by `pools.dev_pool()`, or synthetic random processes.
- `xsim.py`: cross-file code similarity. It compares normalized lines with comments and docstrings stripped, finds runs of 3 or more identical lines, and scores function-level token similarity with identifiers abstracted.
- `fuzz_ir.py`: a stand-alone turn loop that checks action validity and IR against randomized opponent histories. It covers E0, S1, S2 and S3, plus 11 other valid `EnvConfig`s outside the protocol: T = 2, 4, 6 and 40; q = 0.5; K = 3; integer grids; price ranges 10..60 and 0..10; a ×10 scale; and uneven grids.
- `trigger_map.py` and `trigger_map2.py`: instrumented E0 games, 400 per F member and per role, in a stand-alone loop that mirrors the engine's semantics. They record which detection rules fired at least once in a game, either from persistent state flags or from each rule's trigger condition evaluated on the public history.
  - In the tables, **(s)** and **(b)** give the candidate's role: seller or buyer.
  - H_F rates are averages over the 24 profiles.
  - These rates describe what the code does against F. They are not performance results.
- `speed_own.py` and `--speed-only` reruns: timing.

## Summary

| | Stahl (w1) | W2Adaptive (w2) | W3G4A (w3) | W3G3A (w3) | ProbeE (w4) |
|---|---|---|---|---|---|
| Firewall breach | none found | none found | none found | none found | none found |
| Checker (7 checks) | all PASS | all PASS | all PASS | all PASS | all PASS |
| Uses `self.rng` | no | no | no | no | no |
| Kin recognition / handshake | none | none | none | none | none |
| F members fingerprinted | 21 of the 22 L_F members re-implemented as a model bank (all but PonPoko), plus a pooled-DEV human model | splitter, linear-path acceptors, TFT, WSLS, GD; a human-like "fast" class | Faratin family, AA and WSLS staircases, Gahboninho, WSLS (feed), TFT (reciprocity), GD (first-bid window), H_F variant-B sellers | as W3G4A | Faratin family, splitter, WSLS, GD (both roles), TFT-absolute, H_F variant-B sellers, non-movers, zero bidders, retractors |
| Code shared with other workers | boilerplate lines only | boilerplate lines only | boilerplate lines only | boilerplate lines only (same worker's previous version of W3G4A; one rule differs) | boilerplate lines only |
| IR on all paths | yes (final clamp) | yes (per-path guards) | yes (final clamp) | yes (final clamp) | yes (final clamp) |
| Final response | accept iff IR | accept iff IR | accept iff IR | accept iff IR | accept iff IR |
| Checker speed (vs boulware), then rerun | 0.321 s, 0.313 s | 0.166 s, 0.160 s | 0.370 s, 0.360 s | 0.370 s, 0.363 s | 0.261 s, 0.250 s |
| H1 (offer-path reservation shading) | not applicable | not applicable | not applicable | not applicable | `clip_pad` (FAST mode) |

**Load during timing.** All timings were taken with load average 9 to 12 on 4 CPUs, because a CPU job and test runs were active. Process time excludes waiting, but it can be inflated by contention.

---

## 1. Stahl (w1_w1_stahl_g4.py)

### 1.1 Firewall compliance

**Imports (27-30):** `numpy`; `negotiation.core` (`BUYER, NO_PRICE, SELLER, Strategy`); `negotiation.strategy_utils` (`make_actions, reservation_price`).

**Inputs read:**
- config: `price_min/max`, `T` and `q` (151-160), and the public value and cost grids (156, 239, 1002, 1039);
- own value (625, 820, 985);
- `obs.t`, `obs.final_response`, `obs.active`, `obs.standing`, `obs.own_last` and `obs.offers`.

**Never touched:** claims, `game_index`, `self.rng`, `self.info`, any attribute of the opponent, time, files, and any dunder or frame attribute. Module-level objects are immutable tuples (35-53). The only class attribute is `name`.

**Embedded development knowledge (allowed):**
- **Lines 35-44 ("pooled human-calibrated model (DEV fit)").** These constants equal the `pooled` entry of `data/models/human_dev_profiles.json` ("all DEV haggling dialogues pooled"), rounded to 5 decimals. They are:
  - the seller and buyer logit coefficients for accept and walk (the first four features; the claim feature is dropped);
  - the seller and buyer `kappa_q`;
  - the buyer `rho1_q`.
- **Lines 254-569.** These re-implement F members' policies (see 1.3).
- **Model priors.** Each model gets `(2.0 / 3.0) / 22.0` (617). The human model gets `1.0 / 3.0` (803). These are the F stratum weights from protocol 4.1: L_F 2/3 over its 22 members, H_F 1/3.

**Checker:** static scan 0 violations; opponent-value independence, seed independence, validity/IR, determinism and subprocess isolation all PASS (Appendix A).

**Finding: no use of information outside the observations.**

### 1.2 Kin recognition and handshakes

None. No rule tests for a pattern that only a same-author strategy produces, and the code emits no signalling sequence.

Stahl's own early play is non-serious: it asks `hi` as seller (1121) and defaults to the own extreme `e_me` (1123). This is the same public behaviour as F's theory_D, so a copy of Stahl is modeled like any extreme-holder.

### 1.3 Dev-opponent fingerprinting and exploitation

**Model bank (`_build_models`, 254-617).** For each model and each turn, the bank tabulates the opponent's predicted offer (`OFF`) and its acceptance threshold (`THR`) for every value on the public grid. The tables assume that Stahl's own offers sit at its extreme.

| Model | Lines | F member it reproduces |
|---|---|---|
| boulware, linear, conceder | 283-287 | boulware, linear, conceder (ψ 0.2, 1, 5) |
| bluffer | 283-287 (ψ 0.2, shade 15) | bluffer_limit |
| naive | 288-289 (linear offers, threshold r) | naive_acceptor |
| csb, agd | 291-300 | theory_CSB, theory_AGD (AGD's obstinacy concession is not modeled) |
| pp | 302-303 | theory_PP |
| hardliner | 304-306 (margin 25) | hardliner |
| aa | 307-322 (down 0.10, up 0.02) | lit_aspiration_adaptation |
| wsls | 323-342 | lit_win_stay_lose_shift (δ 0.1) |
| os | 343-365 | lit_optimal_stopping (normal; sd 0.2, then 0.05) |
| gahboninho | 366-380 (compromise mode) | lit_gahboninho |
| zeuthen | 381-417 | lit_zeuthen |
| nash | 418-431 | lit_nash_seeker (α 0.5) |
| schelling | 432-451 (G = 10) | lit_schelling_focal |
| split | 452-469 | split_difference |
| tft_abs, tft_rel | 470-504; dynamic check 653-689 | tft_absolute, tft_relative |
| d | 505-512 | theory_D |
| gd | 513-569 (κ 2, exact threshold) | lit_gjerstad_dickhaut |

lit_ponpoko, which is randomized, is not modeled.

**How a model is matched.** Each game keeps, per model, an interval `[ilo, ihi]` of the opponent's grid values that are still consistent. Four rules narrow it:
- **Offers, by exact equality.** `_update_offer` (644-651) narrows the interval through the index tables `IA`/`IB` built at 577-592: `np.searchsorted(row, self.prices, ...)` on monotone rows, or `row[None, :] == self.prices[:, None]` otherwise.
- **Rejections of Stahl's own offers.** `_update_reject` (771-776) uses the threshold envelopes (572, 593-600).
- **Dynamic checks.** TFT is checked against the actual history (653-689). AA is tracked over a window of 24 values (691-735).
- **Elimination after a serious offer.** After Stahl's first rejected serious offer, all models whose play depends on its offers are eliminated: 1135-1137 `ser = rj[myprev[rj] != self.e_me]` and `self.ilo[np.ix_(ser, np.flatnonzero(self.adaptive))] = self.NV`. The affected models are `ADAPTIVE` (line 50): wsls, os, gahboninho, zeuthen, nash, schelling, split and gd.

**Weights (797-806).** A model's weight is its prior times the prior mass of its consistent values. The human weight is `(1/3)·exp(llh)`. Here `llh` comes from `_human_loglik` (778-795), which scores each offer under the pooled-DEV concession-fraction CDF and the opening probabilities (784, 786). `ph` is the human share of the total weight.

**Mode switches in `act`:**
- **Human mode, absorbing within a game.** 1146-1147: `self.human[rows] |= ((ph > hcut) | (tot_m <= 0)) & ~self.recip[rows]`, with `hcut = 0.5`. It is never reset before the next `start_game` (630).
- **Relative-TFT mode.** 1148-1152: `new_rec = (wn[:, m_rel] >= self.rec_cut) & (ph < 0.5) & ~self.human[rows]` with `rec_cut = 0.6`. The mode ends if tft_rel becomes inconsistent.
- **WSLS mode (seller only, decided at t == 4).** 1153-1163: `ok = (wn[:, m_w] >= 0.6) & (ph < 0.5) & ~human & ~recip` and `ok &= (rlo >= 10) & (np.floor(0.9 * rlo) >= self.res[rows] + 1)`.
- **Buyer's first turn.** If the opening is at or above `hi`, the buyer does not plan (1177-1180).

**What it then does:**
- **Model mode: `_plan` (809-967).**
  - It works over (game, model) pairs: the 6 heaviest models with weight above 5e-4, plus the argmax (814-818).
  - **Waiting value `V_wait`.** This is the breakdown-discounted value of a later lock-in at a model's threshold (851-873). For the buyer it includes the last-offer TIOLI against the models' final-response rule (`fut` includes T, 831). For the seller it includes accepting the buyer's turn-(T−1) bid (874-883).
  - **Offer-now candidates.** These are the sure prices (thresholds) of the 3 heaviest models at the edge of their intervals, plus thresholds at the 0.2, 0.4, 0.6 and 0.8 quantiles of the heaviest model's interval and at 0.3 and 0.7 of the second (898-911).
  - **Expected value** of an offer now (944-948): `ev = d * gain * P + (1.0 - P) * self.lam * v_wait - dist`. The term `dist` penalizes rejected serious offers to adaptive models.
  - **Acceptance (962).** It accepts if the standing offer is worth at least both the offer-now value and `V_wait`.
  - **Blend (1189-1202).** When `ph > 0.02`, the planner's acceptance is vetoed if a ph-weighted human-mode alternative is worth more.
- **Relative-TFT mode: `_recip_policy` (737-755).**
  - It concedes 40% of the gap per turn: `x = own + self.rec_f * (a - own)`.
  - It accepts when the gap is at most 1, when the opponent's offer is stuck after Stahl conceded, or when `t >= T - 1` (753).
- **WSLS mode: `_wsls_policy` (757-769).**
  - It asks `np.floor(0.99 * rlo) - k * step` with `step = ceil(0.0105 * rhi)`: just below the buyer's inferred reservation, and lower by at least 1% each turn so that every turn is a "win" for WSLS.
  - From T−2 the ask is capped at `floor(0.9 * rlo)` (764-765).
  - It accepts once `stand >= a - 1` (768).
- **Human mode: `_human` (981-1108).**
  - It runs a one-step lookahead over 16 prices between its last offer and `min(stand - 1, res)` (997-999), or the mirror image for the seller (1033-1035).
  - Accept and walk probabilities come from the pooled-DEV multinomial logit (`_logit`, 970-979).
  - A responsive-versus-stubborn belief is updated (1050-1069).
  - Expected counter-offers are capped at the opponent's believed reservation (1078-1086).
  - The buyer's last offer is valued by the seller's IR-acceptance probability (1087-1088).

**Instrumented E0 rates** (share of 400 games per F member and role in which the flag was set at some own turn):

| Flag | F members ≥ 0.10 (s / b) | H_F mean (s / b) |
|---|---|---|
| human mode | PP .71/.72, AGD .71/.72, GD .75/.73, Nash .80/.62, Zeuthen .71/.54, conceder .69/.57, PonPoko .67/.66, hardliner .62/.58, WSLS .32/.17, split –/.28 | .88 / .75 |
| relative-TFT mode | tft_relative .20/.84 | .00 / .01 |
| WSLS mode | lit WSLS buyer (Stahl seller) .32 | .00 |

**Heaviest model at game end, against each F member (s / b):**
- **The true model is heaviest in most games:**

  | F member | (s) | (b) |
  |---|---|---|
  | linear | .91 | .76 |
  | conceder | .91 | .83 |
  | AGD | .86 | .97 |
  | AA | .85 | .50 |
  | Schelling | .78 | .75 |
  | Gahboninho | .74 | .75 |
  | split | .71 | .41 |
  | boulware | .64 | .70 |
  | tft_absolute | .63 | .87 |
  | WSLS | .51 | .59 |
  | tft_relative | .20 (tft_abs .43) | .83 |
  | D | .24 | .59 |
- **Read as another model with an identical offer path:**
  - naive_acceptor and OS are read as `linear` (.69 to .91);
  - bluffer_limit is read as `boulware` (.55/.60).
- **PP, hardliner, Nash and Zeuthen are mostly read as `agd` or `pp`.**
- **No consistent model in most games:**
  - GD (`none` .66/.61);
  - PonPoko (.65/.63);
  - the H_F profiles (`none` .64 on average).

Because human mode is absorbing, it is often set early, after one or two observations, against L_F members whose first offer is not at the extreme. The PP, AGD, GD and Nash rows above show this. Those games are then played with `_human` even when the posterior later concentrates on the correct model.

### 1.4 Code copied

**Copied from F**, whose source workers could read:
- `_snap` (56-59) is identical to `_snap` in every literature module.
- `_posted_price` (79-105) is `theory_delegates.optimal_posted_price` (161-193) with renamed variables. Identical lines: 87-89, 92-96 and 98-102 match theory_delegates 177-179, 181-185 and 187-191.
- `_c7` (236-252) is the convention-C7 `opp_estimate` of `nash_seeker.py` and `zeuthen.py`. Lines 245-248 and 250-252 are identical to nash_seeker 54-57 and 59-61.
- In the Zeuthen block, lines 402-405 and 410-412 are identical to zeuthen.py 89-92 and 97-99.
- The GD tie-break (557-560) matches gjerstad_dickhaut.py 79-82.

**Shared with other workers:** boilerplate only (section 6).

### 1.5 Nondeterminism

There is no random draw at all: `self.rng` is never used. There is no time, no `hash`/`id`, no set iteration, no threading, and no BLAS call (`@`, `dot`, `matmul` and `einsum` are absent).

Per-match results do not mix matches: groupings use `np.bincount` and `np.minimum/maximum.reduceat` keyed by row, and batch-level shortcuts (`if mix.any()`, 1193) only skip work.

State accumulates once per own turn (`llh`, 1144; the intervals). This relies on `act` being called at every own turn, which the engine does.

Checker determinism (13 repeats) and the fresh-interpreter check (`PYTHONHASHSEED` 0 and 1729): PASS.

### 1.6 IR edge cases

- **Final response (1114-1119).** `acc = (obs.standing != NO_PRICE) & (obs.standing >= thr) & (obs.standing >= res) & ~self.hopeless`, with `thr = res`. The `commit` default is 0.0, so line 1117 is inactive. It accepts every IR offer and nothing else.
- **Opening (1120-1121).** The seller asks `hi`. Types with `ceil(c) > hi` walk.
- **Every other offer passes the final clamp (1209-1213).** `price = np.maximum(price, res)` (seller) or `np.minimum(price, res)` (buyer), then `np.clip(price, self.lo, self.hi)`.
- **Acceptance gate (1214-1215).** `acc &= (obs.standing >= res) if self.seller else (obs.standing <= res)`. Line 1216 has `walk=self.hopeless`.
- **Reservation.** `res = reservation_price(...)` (625) is the exact ceil/floor. A NaN anywhere upstream could change only which IR price is chosen.

**Fuzz:** 0 invalid actions, 0 IR violations, 0 exceptions and 0 divide/overflow/invalid warnings in 366,753 actions over all configs. **Checker `validity_ir`:** PASS over 628 pairings.

**Finding: no path found that accepts or offers a negative-payoff price.**

### 1.7 Performance

The code is vectorized over the n matches. Python loops run only over turns, the 21 models, at most 10 candidate prices, and at most 4 future turns. Model tables are built once per batch in `reset_match`; their size is O(models × T × prices × grid).

**Checker speed:** 0.321 s (seller 0.321, buyer 0.237); the rerun gave 0.313 s.

**Stahl's own process time** per n = 10,000 E0 pairing (`speed_own.py`, seller / buyer):

| Opponent | Seller | Buyer |
|---|---|---|
| boulware | .27 | .20 |
| theory_D | .29 | .28 |
| tft_relative | .27 | .10 |
| hardliner | .81 | .71 |
| GD | .90 | .84 |
| PonPoko | .82 | .75 |
| human-B-housing-lo | .62 | .48 |

The checker's whole-pairing times against these F members:

| Opponent | Whole pairing |
|---|---|
| hardliner | .77 |
| GD | 1.24 |
| PonPoko | .89 |
| human-B-housing-lo | .68 |

The expensive path is human mode: `_human` builds `[k, 16, NV]` arrays every turn (1029, 1081-1083), and it runs in most H_F games. The checker's speed test uses only the first F member (boulware).

### 1.8 Component map for the ablation menu (protocol 10.4)

**H1, offer-path reservation shading: not applicable.**
- No offer is bounded by a shaded reservation. Every own-side bound uses the truthful `res`:
  - the final clamp (1209-1213);
  - the planner candidates `pc = np.minimum(pc, res)` or `np.maximum(pc, res)` (933);
  - the human-mode candidate range up to `np.minimum(stand - 1, res)` or `np.maximum(stand + 1, res)` (997, 1033);
  - relative-TFT mode (746) and WSLS mode (766).
- Offer levels come from opponent inference and EV maximization; the default offer is the own extreme `e_me`.
- The final-response `commit` (1116-1117, value 0.0) is not part of H1.

**H2, end-game** (seller: T−2 and T; buyer: T−3 and T−1):
- **Final response:** 1114-1119.
- **Buyer at T−1:** `_plan` with `now_tau = T`. The thresholds are `THR[:, T]`, the models' final-response rules (279-280, and `final=` per model). `_human` has its last-offer branch at 1087-1088.
- **Seller at T−2:** `_plan` with `fut = [T-1]`, plus the value of accepting the buyer's last bid (874-883).
- **Mode policies:** the WSLS cap (764-765) and the relative-TFT `t >= self.T - 1` acceptance (753).
- **No other end-game-only code.** The generic planner and human-mode code also runs at T−3 and T−2.
- **Earlier turns look ahead to the end-game:** `fut` includes T for the buyer (831), and lines 874-883 add the buyer's last bid for the seller.

**H3, adaptive and opponent-conditioning components:**
- **Inference state:** `ilo/ihi`, `llh`, `aaA/aa_dyn`, `hpi`, `hp_prev`, `human/recip/wsls`, `ws_lo/ws_hi`. Updates are at 1126-1144, using 644-735 and 771-806.
- **Elimination of adaptive models:** 1130-1137.
- **Mode switches:** 1145-1163.
- **Dispatch:** 1164-1208.
- **Policies:**
  - `_plan` (809-967);
  - `_human` (981-1108), including the responsive/stubborn belief (1050-1069);
  - `_recip_policy` (737-755);
  - `_wsls_policy` (757-769);
  - the blend (1189-1202);
  - the buyer's first-turn skip (1177-1180).
- **Non-adaptive:** the opening (1120-1121), the final response and the IR clamp.

---

## 2. W2Adaptive (w2_w2_adaptive_g3.py)

### 2.1 Firewall compliance

**Imports (26-29):** `numpy`; `negotiation.core` (`NO_PRICE, SELLER, Strategy`); `negotiation.strategy_utils` (`make_actions, reservation_price`).

**Inputs read:** config `price_min/max`, `T` and `q` (82-91); own value; `obs.t`, `obs.final_response`, `obs.standing` and `obs.offers`.

**State:** no `self.rng`. The module constant `BETAS` is a tuple. All state is per instance and reset in `start_game` (80-114).

**Checker:** all PASS. **Finding: no breach found.**

### 2.2 Kin recognition and handshakes

None. The opening is the own extreme (179-182), and the m == 1 offer is the extreme or an ask derived from the bid. No same-author test or signal exists.

### 2.3 Dev-opponent fingerprinting and exploitation

All rules are in `act` (171-479). Default parameters are at 37-77.

| Rule (lines) | Trigger on public moves | F target, from F code and comments | Instrumented E0 rate (s / b), H_F mean | Action |
|---|---|---|---|---|
| First-bid ask (196-202) | seller, m == 1: first bid `>= 15*pt` and not accepted | "human-like buyers bid a fraction of their value" (197) | .71 (s); L_F: Nash .76, conceder .69, Zeuthen .69, PP, AGD and GD .68, hardliner .59, PonPoko .19 | ask `min(hi, bid + 30*pt)`, at least `res` |
| First-offer accept (193) | m == 1: gain ≥ 0.67 × own room | — | — | accept |
| Split class (209-221, 227) | every move is the exact midpoint of its last offer and W2's, rounded in its favour (`mid = np.floor(mid) if self.seller else np.ceil(mid)`; `exact = (opp[:, j] == mid) & (d > 0)`); afterwards only stalls or clamps | split_difference | split_difference .46/.44 and **lit_schelling_focal .46/.44** (Schelling's second offer, focal 50, is the exact midpoint of two extreme openings, and then it stalls); H_F ≤ .05 | geometric forecast `k_hat = 0.5`, walk hazard 0 (235, 241); `k_hat = 0` after a stall (236); accept when the gain now is at least the discounted next step |
| Fast class (225-228) | `first2 >= kappa_fast (0.15)` (one of the first two moves concedes ≥ 15% of the gap), not split | human-like conceders (docstring 13-16) | H_F .44/.57; conceder .52/.66, Zeuthen .19/.63, tft_absolute (b) .40, split .28/.31, Schelling .23/.27, PonPoko .16/.23 | geometric one-step forecast with walk hazard 0.03, 0.45 or 0.28 by the opponent's offer count (166-168, 241-242); accept if gain ≥ forecast |
| Schedule fit (244-267) | least-squares `A + (L - A) x**beta` over 12 βs (`fit`, 123-159) | time-dependent tactics | (all games, m ≥ 2) | forecast; buyer TIOLI value (264-267) |
| Limit probe (286-317) | `lin = (rms <= 1.0) & (beta in [0.7, 1.4]) & (abs(A - opp_ext) <= 2*pt) & ~fast & ~moved_split`; moving (total ≥ 3pt, ahead ≥ 2pt); at most 2 probes. The first is unshaded at m == 2; later ones are shaded by `max(2*pt, 0.07*room)` | linear-path acceptors: "an acceptor of any IR offer takes it" (287); OS gets the shaded probe (300-301) | linear, naive and OS .74/.80; AA .42/.80; tft (b) .84; WSLS .26/.74; Zeuthen (b) .21; conceder (b) .17; H_F ≤ .09 | offer `round(L - s*shade)`, IR-clamped and held (316-317); after a retraction, forecast with the pre-probe fit (248-254) |
| Reciprocity test (319-354) | m ≥ 3 and t < T−2: `tft_sig` (first move > 0 with relative size ≤ 0.12, later moves 0) or `flat_ext` (its 3 offers at its extreme); next turn `recip_ok = (d_last > 0) & (d_last >= 0.25 * max(my_conc, 1))` | tft_absolute, tft_relative | started: boulware, bluffer, D and CSB .75-.78; tft (s) .75; WSLS .69/.43; Gahboninho (b) .31; H_F .12/.07. Reciprocal stage reached: tft_relative (s) .61, tft_absolute (s) .46, WSLS .15/.18; H_F ≤ .01 | concede to the midpoint; if reciprocal, keep meeting halfway (`frac` 0.5) and accept at or above mid or within 2pt (346-349); otherwise return to the extreme (354) |
| WSLS pump (356-400; buyer deadline 458-469) | m ≥ 4: non-negative equal moves (±1.5pt) or 0, ≥ 2 concessions, ≥ 1 stall, first step ≥ 3pt; reached after a failed reciprocity test or directly (`pump_any`) | lit WSLS (δ = `pump_delta` 0.1) | WSLS .26/.28; Zeuthen (b) .12; H_F .02/.03 | start just inside its inferred range (`room_hat = d1 / 0.1`); improve by 1-2pt after each of its concessions, but stay at least 2pt from its offer (`cap = stand + s * 2.0 * self.pt`, 389-390); accept an offer that reaches the pump price; buyer's last bid by the WSLS formula |
| Posted-price opener (404-428) | m == 2: opening in [lo + pt, mid] for a buyer or [mid, hi − pt] for a seller, then a 1-2pt step toward W2, not fast or split | GD: "belief-based traders lower their posted price one tick at a time" (406) | GD .78/.84; AA (s) .11; conceder (s) .10; H_F .09 (s) | decode `v_hat = 2*a0 - lo` (or `c_hat = 2*a0 - hi`), offer the Chatterjee-Samuelson bid or ask of the decoded value (415-421) and hold it; accept anything at least as good |

**Disabled by defaults (dead code):**
- `counter_frac = 0.0` (274-284);
- `erratic = False` (433-441);
- `rho_cap = 0.0` (238-240);
- the stage-3 hold (350-352), which is unreachable because `rstage` is never set to 3;
- `recip_frac_rel = 0.5` equals the default fraction, so `rrel` has no effect;
- `pump_trust = False`.

### 2.4 Code copied

**Shared with other workers:** boilerplate only (section 6).

`prior_tioli` (488-492) has the same name and the same concept, the prior-optimal TIOLI truncated at the best opponent offer, as W3's `prior_tioli` (W3G4A:231-244). The bodies differ: here a closed form `floor((v + lo) / 2)`; in W3 a grid argmax, which is never called. No shared code.

### 2.5 Nondeterminism

None. There is no randomness. Line 142 explains why `X'y` uses elementwise accumulation instead of a matmul: "a matmul would start BLAS threads: process time". Checker determinism and subprocess checks: PASS.

### 2.6 IR edge cases

- **Final response (175-177).** `ir = has & (s * (stand - self.res) >= 0) & ~self.hopeless`; it accepts iff IR.
- **No single final IR clamp.** Line 477 only clips to [lo, hi]. Each offer branch makes its own price IR:
  - the first-bid ask: `np.maximum(a2, self.res)` (201);
  - the probe: clamp (304) and IR test in `use` (306);
  - reciprocity: clamp of `mid` (345); the stage-3 branch re-offers its last offer (351-352);
  - the pump: clamp of `px` (391);
  - the posted-price opener: `on` requires an IR target (426);
  - the deadline: tests `ok_t` and `ok_p` (451-454, 466) and the ask clamp (474);
  - the default offer is the own extreme.
- **Acceptance.** Every acceptance mask includes `ir`: 193, 269, 276, 347, 351, 397, 427, 439, 456 and 468. Line 478 adds `accept &= ~self.hopeless`, and hopeless types walk (479).
- **Rounding.** `np.round` and `.astype(np.int64)` of a value on the IR side of the integer reservation cannot cross it. The engine requires `price_min >= 0`, so truncation of negative prices cannot occur.

**Fuzz:** 0 issues in 384,287 actions. **Checker:** PASS.

**Finding: IR holds on every branch as frozen.** It depends on each branch keeping its own clamp; the disabled branches also clamp (278, 436-437).

### 2.7 Performance

The code is vectorized; loops run over observed offers and turns only. **Checker speed:** 0.166 s (seller 0.166, buyer 0.142); rerun 0.160 s.

**Own time per pairing (s / b):**

| Opponent | Seller | Buyer |
|---|---|---|
| boulware | .11 | .11 |
| theory_D | .10 | .11 |
| hardliner | .11 | .12 |
| tft_relative | .12 | .14 |
| GD | .10 | .12 |
| PonPoko | .10 | .16 |
| human-B-housing-lo | .09 | .11 |

The whole pairing against GD takes 0.498 s, mostly GD's own cost.

### 2.8 Component map

**H1: not applicable.**
- There is no own-reservation shading on the offer path. Own-side bounds are the truthful `self.res`: 201, 278, 304, 345, 391 and 474.
- `probe_shade`, `probe_rel` (298-303) and the TIOLI margins (484) shade relative to the opponent's inferred limit, not the own reservation.

**H2:**
- **Final response:** 176-177.
- **Buyer at T−1:** 446-469 (TIOLI at `ceil(L + 1*pt + 3*rms)`, capped at best ask − 1, `tioli_price` 482-486; otherwise `prior_tioli` 488-492; accept if gain ≥ (1 − q) × gain(TIOLI)).
- **Seller at T−2:** 470-476 (ask `ceil(max(pred_{T-1}, best bid) + 0.5*pt)` if the fitted path still moves by ≥ 1pt).
- **End-game guards:** `t < T - 2` at 279, 325, 354 and 379.
- **Generic code** also runs at buyer T−3 and seller T−2 before line 470.
- **Earlier-turn look-ahead:** `v_fit` includes the buyer's TIOLI (264-267).

**H3:**
- classes and forecasts (204-269; `fit` 123-159; `retracted` 248-254);
- the m == 1 rules (191-202);
- the probe (`nprobe`, `probe_px`, `*_probe`; 286-317);
- reciprocity (`rstage`, `rrel`; 319-354);
- the pump (`pump*`; 356-400, 458-469);
- the posted-price opener (`pstage`, `ptarget`; 404-428).

---

## 3. W3G4A (w3_w3_g4a.py)

### 3.1 Firewall compliance

**Imports (22-25):** `numpy`; `negotiation.core` (`NO_PRICE, SELLER, Strategy`); `negotiation.strategy_utils` (`make_actions`).

**Inputs read:** config `price_min/max`, `T`, `q` and the public grids (123-175); own value (179-185); `obs.t`, `obs.final_response`, `obs.standing`, `obs.offers` and `obs.active` (398).

**State:** no `self.rng`. `DEFAULTS` is a tuple of tuples. `self.p = dict(DEFAULTS)` is built per instance (110-115). Constants are "ES-tuned" or "tuned" values (docstring line 1).

**Checker:** all PASS. **Finding: no breach found.**

### 3.2 Kin recognition and handshakes

None. Its first offers are the own extreme (268-269, 277 with `b_open = 0`). The reciprocity probe (536-555) is a generic test of any opponent that sits at its extreme, not a same-author signal.

### 3.3 Dev-opponent fingerprinting and exploitation

**Shape bank (`reset_match`, 129-153).** The bank holds 23 shapes:
- **12 Faratin curves** (PSIS 0.1 to 8.0). These match the time-dependent F members: boulware, bluffer and CSB (ψ 0.2), linear and naive (ψ 1), conceder (ψ 5), and OS early in the game.
- **9 staircases.** Steps of 0.05, 0.1 or 0.2 of the room, each in three variants: per own turn from 0, per own turn from d, or every other turn (132-135).
  - The step-0.1 shapes match F's AA (down 0.10; "from 0" as seller, "from d" as buyer) and WSLS (δ 0.1, every other turn when facing a holder).
  - The 0.05 and 0.2 shapes correspond to the instance-2 parameterizations in `literature/__init__.py`, which are not F members. They get prior weight `stair_w = 0.25` (153).
- **2 quadratic hold-then-concede curves** (tp 0.2 and 0.3; 136-138). These match Gahboninho (tau_p 0.2; 0.3 is instance 2).

**Inference (288-376):**
- a least-squares reservation per shape with Bayesian weights (`sigma` 2.36 points);
- exact reservation intervals from rounding: `o <= E + (R - E) f < o + 1` for a buyer, the mirror for a seller, with tolerance `int_tol` 0.214 (304-309);
- `exact` (365): a consistent shape, at least 2 off-extreme offers, an interval of at most 9.94 points, and not stalled;
- `trust` (346-347).

| Rule (lines) | Trigger | F target | Instrumented E0 rate (s / b), H_F mean | Action |
|---|---|---|---|---|
| Match (467-483) | `exact`, and the best planned value is at the next opponent turn; never the quadratic shape (472-473); stops after a rejected match (446-451) | AC_next tacticians (docstring 9-11) | conceder .20/.26; linear (b) .12; Zeuthen (s) .11; H_F ≤ .05 | offer the opponent's predicted next counter at its safe bound; retract next turn if rejected |
| Reservation probe (484-502) | `exact` and a Faratin shape with ψ ≤ 1.2 as seller (ψ ≤ 99 as buyer); once per game | "acceptors take it" (484): naive_acceptor, OS | linear .72/.74; tft_relative (b) .66; conceder (b) .63; OS .51/.59; boulware .46/.41; CSB .42/.41; AA .13/.41; naive .39/.39; bluffer .35/.35; WSLS (b) .34; PonPoko (b) .20; H_F ≤ .05 | offer at the safe end of the interval, 3.99 points toward the opponent (`xp_margin`); retract next turn if rejected (449-451) |
| Early linear probe (505-522) | seller after the first bid b1: ask `ceil((b1 - pmin)*(T-1) + pmin)`, the lowest reservation of a linear buyer with `b1 = floor(r/(T-1))`, if above own r; buyer after asks (pmax, a2 ≤ pmax−1): bid `floor(pmax - (pmax - a2)*(T-1)/2)` if below own r | linear-concession acceptors | tft_relative (b) .82; tft_absolute (b) .44; linear, naive and OS .40/.42; AA .29/.40; WSLS (b) .40; Zeuthen (b) .10; H_F ≤ .04 | one probe offer, retracted next turn if rejected |
| Feed (523-535) | seller, `exact` with an every-other-turn staircase shape | lit WSLS buyer: "feeds wins" (83) | WSLS (s) .58; nothing else | ask `ceil(r_lo) - 0.88` (floored, so about 1 point below its inferred reservation), lowered by 1 point per turn; accept once its bid ≥ the fed ask |
| Reciprocity probe (536-555) | opponent still at its extreme after ≥ 2 offers, t ≥ 6, t < T−2; mirror if its next move ≥ 50% of the probe concession | TFT | mirror reached against tft_absolute and tft_relative buyers (s) .52 (facing a holder, F's TFT buyers never leave their extreme); no mirror (retract) against boulware, bluffer, D and CSB .64-.69, hardliner .20/.14, PonPoko .16/.12 | concede 22.9% of the gap; mirror mode: meet halfway each turn and accept within 2 points (552-555); otherwise retract to the held price (543) |
| Floor-ratio accept (556-561) | buyer at t = 3 and t = 5: opening < pmax and last ask ≤ 0.85 × opening | cost-anchored openings, i.e. H_F variant B (comment 557-558) | H_F (b): variant A .06, variant B .20; no L_F member ≥ .10 | accept (`floor_acc = 0`, so any IR counter) |
| GD ask at t = 2 (574-589) | seller: first bid b1 in [pmin + 14.77sc, pmin + 52.27sc] ("r/2 signature", 66-67); no creep test | GD buyer (its opening ≈ v/2) | conceder, PP, AGD, GD and Zeuthen .34; Nash .26; hardliner .17; H_F .27 | ask `floor(r̂ - (1-q)*(r̂ - pmin)**2/(4*span) - 0.53*sc)` with `r̂ = 2*(b1 - pmin) + pmin` (GD's expected-value acceptance threshold), at least own r; **G4A only (583):** only if it leaves ≥ 10% of own room |
| First-offer accept (285, 575) | buyer t = 1: non-extreme opening with surplus ≥ 0.477 room; seller t = 2: surplus ≥ 0.614 room | posted-price and human openings | — | accept |
| Threshold and stall rules (437-442, 503-504) | time-only threshold from 0.697 to 0.111 of own room (595-598); stall: last two offers within 0.5 | — | — | accept, or meet 0.51 of the gap |

**Disabled by defaults:**
- `gd_buy = 0` (279-284);
- `gd_t4 = 0` (562-573: the t = 4 GD variant with a 1-2 point creep test);
- `h_g2 = 1.0` (584-588);
- `thr_trust = 0`;
- `probe_agree = 0`;
- `ask_margin` (used only when `x_ask` is 0);
- the "untrusted relative offer" at 452-455 is a no-op: with `g_hi = g_lo = 1`, `rel` evaluates to the own extreme and `np.minimum(rel, offer)` keeps the held offer;
- `prior_tioli` (231-244) is never called;
- `probe_psi_max` is never read.

### 3.4 Code copied

**Shared with other workers:** boilerplate only (section 6). W3G3A is this worker's previous generation (section 4).

### 3.5 Nondeterminism

None. There is no randomness. Predictions are computed with an explicit loop instead of a matmul: "(no BLAS)", 336-338.

The incremental fit state (`m_done`, `num`, `sumd2`, `lo`, `hi`, `cons`; 194-200, 296-317) absorbs every opponent offer since the last call.

The batch-level gate `~self.probed.all()` (506) only skips work when no row could use it. Checker: PASS.

### 3.6 IR edge cases

- **Final response (265-267).** `acc = ir_st & (u_st >= p["commit"] * self.room)` with `commit = 0`, so it accepts every IR offer. `u_st` uses the exact float value (207-210, 263-264).
- **Every offer passes `reply` (225-229), which calls `ir_clip` (221-223).** `ir_clip` clips to [pmin, pmax], then applies `np.maximum(price, self.r)` (seller) or `np.minimum(price, self.r)` (buyer).
- **Acceptance.** `acc &= ir_st` (592) and `& ~self.hopeless` (227). Hopeless types walk.
- **Rounding tolerance in the reservation.** The integer reservation is `np.ceil(v - 1e-9)` (seller) or `np.floor(v + 1e-9)` (buyer) (181). A value lying within 1e-9 above an integer (seller), or below one (buyer), would get a reservation on the wrong side of v by less than 1e-9, and an offer there would count as an IR violation.
  - No such value exists on the E0, S1, S2 or S3 grids (k + 0.5, or odd integers).
  - F's human model uses the same tolerance (`human.py` 102, 104).
  - The fuzz included integer-valued and uneven grids: 0 violations.

**Fuzz:** 0 issues in 375,699 actions. **Checker:** PASS.

### 3.7 Performance

**Checker speed:** 0.370 s (seller 0.292, buyer 0.370); rerun 0.360 s.

**Own time per pairing** (`speed_own.py`): flat across opponents, .23-.30 s as seller and .27-.31 s as buyer. Whole pairing against GD: 0.671 s, against theory_D 0.451 s, against human-B-housing-lo 0.447 s.

The buyer's `reset_match` fills a prior-value table with a 101-iteration loop (169-175). Each turn costs O(n × 23 shapes).

### 3.8 Component map

**H1: not applicable.** The only own-side bound is the truthful-reservation clamp `ir_clip` (221-223). The first bid, `b_open = 0` (277), is the own extreme.

**H2:**
- **Final response:** 265-267.
- **Seller's last ask at T−2:** 456-462 (`x_ask`: `ceil(U_lo)` for exact Faratin fits; otherwise hold).
- **Buyer's last bid at T−1:** 392-421 and 463-465.
  - `final_bid` (246-256) maximizes `(v - p) * [w_fit*1(p >= fit_thr) + (1 - w_fit)*prior]`.
  - For exact fits, `ev_final` maximizes expected surplus over the consistent shapes.
  - It accepts if the surplus is at least `V_fin`.
- **Generic code active at buyer T−3 and seller T−2:**
  - acceptance (437-442);
  - hold and retract (444-451);
  - feed while t ≤ T−2 (524);
  - match and probe (buyer T−3 only);
  - reciprocity, which is off from T−2 (537).
- **Earlier-turn look-ahead:** `V_fin` enters `V_fut` at every buyer turn (422-433).

**H3:**
- the shape fit and weights (288-347);
- intervals, `exact` and `trust` (349-376);
- the planner (378-435) and acceptance (437-442);
- match, probe and retract (444-504);
- the early probe (505-522);
- feed (523-535);
- reciprocity (536-555);
- floor ratio (556-561);
- the GD ask (574-589);
- the first-offer thresholds (285, 575).
- **Time-only components:** `_thr` (595-598).

---

## 4. W3G3A (w3_w3_g3a.py): differences from W3G4A

Everything in section 3 applies, with these differences:
- **Missing parameters.** G3A lacks `gd_min_gain`, `h_g2`, `h_lo` and `gd_t4`, so it has 67 parameters against G4A's 71. The 67 shared defaults, including every tuned constant, are identical.
- **Code.** The t = 4 GD block (G4A:562-573) and the `h_g2` branch (G4A:584-588) are absent. Both are disabled in G4A.
- **The one behavioural difference under defaults.** G4A:583, `use &= self.u(ga) >= p["gd_min_gain"] * self.room`, is absent in G3A (G3A:558-567). G3A therefore makes the t = 2 GD ask more often:

  | Opponent (G3A as seller) | GD-ask rate |
  |---|---|
  | PP, AGD, GD, Zeuthen | .69-.70 |
  | conceder | .66 |
  | Nash | .46 |
  | hardliner | .35 |
  | PonPoko | .20 |
  | H_F | .48 |

  In G4A the corresponding rate is .34 for PP, AGD, GD, Zeuthen and conceder, and .27 for H_F.
- **Line mapping.** A G3A line number equals the G4A line number minus 4, for G4A lines 103-561. Key G3A lines:
  - `ir_clip` 217-219, `reply` 221-225;
  - final response 261-263;
  - seller T−2 452-458, buyer T−1 388-417 and 459-461;
  - match 463-479, probe 480-498;
  - early probe 501-518, feed 519-531, reciprocity 532-551, floor ratio 552-557;
  - t = 2 rules 558-567.
- **Results.** Checker: all PASS; speed 0.370 s, rerun 0.363 s. Fuzz: 0 issues in 375,203 actions.

---

## 5. ProbeE (w4_w4_probe_e.py)

### 5.1 Firewall compliance

**Imports (20-25):** `math`; `numpy`; `negotiation.core` (`NO_PRICE, SELLER, Strategy`); `negotiation.strategy_utils` (`make_actions, offers_by, opponent_role, reservation_price`).

**Inputs read:** config `price_min/max`, `T`, `q` and `cost_grid` (275); own value; `obs.t`, `obs.final_response`, `obs.standing` and `obs.offers`. There is no `self.rng`.

**State:**
- `self.k` (98, 343-344) counts own `act` calls within a game. Under the engine's calling convention this equals the own-turn index.
- The closures in `_families` capture constants through default arguments (123, 134, 138, 145). These are immutable floats.

**Checker:** all PASS. **Finding: no breach found.**

### 5.2 Kin recognition and handshakes

None. The seller opens at `hi` (359-360) and the buyer bids `lo` at m == 1 (498).

Its generic extreme-holder tests can fire against any opponent that holds its extreme price, including AI strategies. These tests are the zero-bidder probe (380-384) and the stuck rules. None of them is specific to the same author.

### 5.3 Dev-opponent fingerprinting and exploitation

Seller rules are in `_act_seller` (356-437) and buyer rules in `_act_buyer` (491-599). Defaults are at 33-80.

| Rule (lines) | Trigger | F target | Instrumented E0 rate (s / b), H_F mean | Action |
|---|---|---|---|---|
| Seller mode (363-364) | first bid ≥ lo + 0.10·width selects FAST, otherwise HOLD | human-like and posted-price bidders go to FAST | FAST: H_F .81; Nash .82; PP, AGD, GD and conceder .78; Zeuthen .79; hardliner .64 | — |
| Zero-bidder probe (380-384, 365-367) | t = 6: every bid equals `lo`, in HOLD; t = 8: a jump ≥ 15 units to ≥ thr | buyers that bid `lo` early | boulware .81; tft_absolute, tft_relative, bluffer, D and CSB .77; hardliner .18; PonPoko .16 | ask lo + 0.5·width; switch to FAST on a jump |
| Stuck (370-373; buyer 513-520) | last 3 bids equal and ≥ thr, or last 2 if the first bid was ≥ thr (buyer: last 2 asks equal and ≤ lo + 0.88W, excluding WSLS patterns) | non-movers (PP, hardliner, Nash, Schelling) | (s): Nash .73, PP and AGD .68, Zeuthen .63, hardliner .53, Schelling .48, split .40, tft .19-.21; H_F .39 | accept |
| FAST schedule (375-378; buyer 522-525) | mode FAST | human-like opponents | — | accept if surplus ≥ max(s_acc[j], 12)·unit, with s_acc 60/25/10/0 (buyer b_acc 25/12/6/0); else counter `ceil(b + s_gap[j]*unit)`, s_gap 40/12/6/3 (buyer `floor(a - b_gap[j]*unit)`, 50/10/5/2), **kept 10 units from own `res` (`clip_pad`)** |
| Linear probes (385-397; buyer 529-540) | t = 4 (buyer t = 5): a linear curve fits with reservation span ≤ 8 units | naive_acceptor and OS ("lenient-acceptor probe", 8-10) | (s) linear, naive and OS .37; (b) linear .34, OS .26, naive .20, AA .19, WSLS .14 | ask `rmin` (bid `rmax`); 2 turns later a 10% deeper probe for OS acceptors |
| Preempt at T−2 (398-403) | an exact reservation from the families fit (`_families` 117-146: Faratin ψ 0.2/1/5, Gahboninho, AA 0.10/0.05 (and AA with one success for sellers), WSLS 0.10/0.20; `_fit` 148-189) | curve followers | Gahboninho .17, linear .14 | ask exactly that reservation |
| Faratin planner (407-416; buyer 557-566; `_faratin_plan` 191-232) | exactly one ψ ∈ {0.2, 1, 5} fits, with reservations within 2 points (buyer: also the seller has started to concede) | time-dependent tactics | (s) .84 for boulware, conceder, tft, bluffer, D, CSB and Gahboninho; linear .72; OS .57; PonPoko .48; naive .43; hardliner .25; WSLS .24; H_F .09/.03 | accept if surplus ≥ the best discounted predicted counter; otherwise offer the predicted next counter when that turn is best, else the extreme |
| Splitter (417-420; buyer 567-570; `_splitter` 305-331) | every move the exact midpoint (`(mid2 + 1) // 2` for a seller opponent, `mid2 // 2` for a buyer) | split_difference | follow .38/.43 and capped .29-.40 against split_difference **and lit_schelling_focal** | while it follows: hold the extreme and never accept; when it stops (`capped`): accept |
| WSLS bait (421-422; `_wsls_bait` 439-488) | bids `lo`, then a bid in (lo, lo + 0.1W], in HOLD; later bids must satisfy `lo + floor(0.1 j (r - lo))` | lit WSLS buyer | WSLS (s) .34 | ask `floor(r_lo - 1)` and lower it by 1 per turn (each turn a "win"); plan to ask its predicted bid at the best turn |
| GD ask (423-430) | t = 4: first bid ≥ lo + 0.1W and second bid = first + 1 or 2 | GD buyer | GD (s) .24 | ask `floor(lo + 0.75*2*(b1 - lo))`; do not accept |
| GD bid (583-592) | m == 2: opening < hi and second ask 1 to 2·unit lower | GD seller | GD (b) .29 | bid `ceil(2*a0 - hi + 0.95*(hi - a0)**2/W + 2*unit)`, GD's rule of gain ≥ 0.95 × maximal expected gain; do not accept |
| TFT bid (593-598) | asks `hi` then `hi - round(5*unit)` | tft_absolute seller (opening, then `initial` 5 points; baselines.py 378) | tft_absolute (b) .40 | bid `round(lo + 0.48*W)` if below own res; do not accept |
| Buyer probe2 (502-510, 554) | m == 2 and the seller moved < 12 units | non-conceding sellers | (b) .91 for boulware, linear, tft, naive, bluffer, D, CSB, WSLS, Gahboninho, OS and AA; H_F .20 | bid `floor(0.35*value)`; then FAST if the next concession is ≥ 12 units, else HOLD |
| b_clip (571-573) | m == 2: opening < hi and second ask ≤ 0.78 × opening | H_F variant-B sellers ("likely at its cost floor") | H_F (b): variant A .07, variant B .29; no L_F member | accept (IR-gated at 349) |
| Retraction (431-436, 574-579) | any move of ≥ 5 units away from ProbeE | randomized opponents (PonPoko) | no F member ≥ .10 | offer its best offer so far; accept anything at least that good |
| Buyer's last bid (541-552) | T−1: families fit and steps fit (`_steps_fit` 234-269) | curve followers and WSLS sellers | (b) .38 for boulware, bluffer, D, CSB and WSLS; Gahboninho .36; linear .33; AA .30 | bid the inferred seller reservation `rmax` if ≤ own res, otherwise the posted price (`_posted_price` 271-280); capped at the standing ask |

**Exact rule matches** (equality tests on rounding-exact reproductions of F formulas):
- `_fit`, `_steps_fit`, `_splitter` and `_wsls_bait`;
- the TFT bid (`opp[:, 1] == self.hi - int(round(5 * self.unit))`);
- the GD creep tests.

**Thresholds** (not exact):
- the FAST and HOLD split (10% of the width);
- the 12-unit concession;
- `b_clip` 0.78;
- the stuck rules;
- the retraction rule (5 units).

### 5.4 Code copied

**Shared with other workers:** boilerplate only (section 6).

The Gahboninho curve (125-130) shares two normalized lines with Stahl's lines 371 and 375: `tau = min(t / (T - 1), 1.0)` and `z = min(max((tau - 0.2) / 0.8, 0.0), 1.0)`. Both are `gahboninho.py` lines 72 and 81 with `tau_p = 0.2` substituted.

### 5.5 Nondeterminism

None. There is no randomness. `self.k` (98, 343-344) is a deterministic function of the own-turn count. Python `round` and `math.ceil` are deterministic. Checker: PASS.

### 5.6 IR edge cases

- **Final response (337-339).** `acc = (b != NO_PRICE) & self._ir(b) & ~self.hopeless`.
- **Every offer passes `_clip_ir` (113-115), applied at 352.** It clips to [lo, hi], then applies `np.maximum(p, self.res_c)` (seller) or `np.minimum(p, self.res_c)` (buyer), with `res_c = np.clip(self.res, self.lo, self.hi)` (93).
- **Acceptance** is gated at 349 (`acc & (b != NO_PRICE) & self._ir(b) & ~self.hopeless`), and there is none at t = 0 (350-351).
- **Hopeless types walk** (353).
- **Reservation.** `res` comes from `reservation_price` (exact).

**Fuzz:** 0 issues in 393,588 actions. **Checker:** PASS.

### 5.7 Performance

The code is vectorized over n. `_fit` loops over families × 6 candidate reservations × observed turns.

**Checker speed:** 0.261 s (seller 0.246, buyer 0.261); rerun 0.250 s.

**Own time per pairing:**

| Opponent | Seller | Buyer |
|---|---|---|
| boulware | .12 | .21 |
| theory_D | .13 | .23 |
| hardliner | .13 | .15 |
| tft_relative | .12 | .21 |
| GD | .13 | .15 |
| PonPoko | .21 | .26 |
| human-B-housing-lo | .13 | .24 |

The whole pairing against GD takes 0.520 s, mostly GD's own cost.

### 5.8 Component map

**H1: `clip_pad = 10` units.** This is the only explicit own-reservation shading on an offer path among the five candidates.
- **Seller (377-378):** `ask_f = np.maximum(ask_f, self.res + int(round(self.clip_pad * self.unit)))`.
- **Buyer (524-525):** `bid_f = np.minimum(bid_f, self.res - int(round(self.clip_pad * self.unit)))`.
- **Scope.** It is active only in FAST mode. Every other offer is clamped at the truthful reservation by `_clip_ir`.
- **Adjacent rules that are not offer-path reservation shading:**
  - the FAST acceptance floor `fast_min = 12` units (375, 522);
  - the value-proportional probe bid `floor(0.35 * value)` (554).

**H2:**
- **Final response:** 337-339.
- **Seller at T−2:** the preempt (398-403) and the generic seller code (FAST, stuck, planner, splitter, bait, retraction).
- **Buyer at T−1:** 541-552, plus the planner's last bid `np.where((btau == t + 1) | ((btau == T) & (t == T - 1)), bprice, lo)` (564).
- **Buyer at T−3:** generic code.
- **Earlier-turn look-ahead:** `_faratin_plan` values the buyer's last-offer TIOLI at T (225-231). `_wsls_bait` plans up to T−1 (472-479).

**H3:**
- modes (363-367, 495-510);
- stuck (370-373, 513-520);
- the FAST schedules (375-378, 522-525);
- probes (380-397, 529-540, 554);
- preempt and last bid (398-403, 541-552);
- the planner (407-416, 557-566);
- the splitter (417-420, 567-570);
- the WSLS bait (421-422, 439-488);
- the GD ask and bid (423-430, 583-592);
- the TFT bid (593-598);
- `b_clip` (571-573);
- retraction (431-436, 574-579).

---

## 6. Code copied across workers (all five files compared)

**Method.** `build/audit/tmp/xsim.py`; full output in `xsim_out.txt`.

**Result.** Apart from the W3G3A/W3G4A pair (same worker, section 4), no algorithmic code is shared between files of different workers. The only verbatim overlaps across workers are one-line idioms and 3-5-line setup preambles. All of them also occur in, or closely paraphrase, F code (`baselines.py` 89-97, `theory_delegates.py` 248-255, and the literature modules' `start_game`):

| Normalized line or block | Stahl | W2 | W3G4A (G3A) | ProbeE |
|---|---|---|---|---|
| `self.seller = self.role == SELLER` (also in F) | 148 | 83 | 121 (117) | 86 |
| `self.res = reservation_price(self.role, self.value)` (also in F) | 625 | 87 | — | 91 |
| `self.lo, self.hi = int(cfg.price_min), int(cfg.price_max)` | 151 | 85 | — | 88 |
| `self.hopeless = (self.res > self.hi) if self.seller else (self.res < self.lo)` (F: the same with `cfg.price_max/min`) | 626 | 88 | — | 92 |
| `self.T = int(cfg.T)` | 152 | 89 | 125 (121) | — |
| `self.s = 1 if self.seller else -1` | 149 | — | 122 (118) | 87 |
| `return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)` | 1119 | — | 267 (263) | 339 |
| `return make_actions(offer, accept=accept, walk=self.hopeless)` (also in F) | — | 479 | 229 (225) | — |
| 5-line `reset_match` preamble (`def reset_match`, `super().reset_match(info)`, `cfg = self.config`, `self.seller = ...`, `self.s = ...`) | 145-149 | — | 118-122 (114-118) | — |
| its last 3 lines (`cfg = self.config`, `self.seller = ...`, `self.s = 1 if self.seller else -1`) | 147-149 | — | 120-122 (116-118) | 85-87 (in `start_game`) |
| 4-line `start_game` opening (`def start_game`, `super().start_game(start)`, `cfg = self.config`, `self.seller = ...`), identical to baselines.py 89-92 and theory_delegates.py 248-251 | — | 80-83 | — | 83-86 |
| Gahboninho lines (from F, `tau_p = 0.2`) | 371, 375 | — | — | 126, 129 |
| `self.probed = np.zeros(self.n, bool)` | — | — | 188 (184) | 95 |

**Same name, different code.** `prior_tioli`: W2 488-492 (used) and W3G4A 231-244 (unused).

**Generic idioms flagged by abstract-token similarity** (scores 0.75-0.92) are not copies. Examples:
- W3 `ir_clip` versus ProbeE `_clip_ir`, both "clip to range, then clamp at the reservation";
- the W2 and ProbeE `__init__` parameter assignments.

**Convergent targets, independent code.** Several workers exploit the same F members with independently written code:

| F member | Stahl | W2 | W3 | ProbeE |
|---|---|---|---|---|
| WSLS (ask just inside its inferred reservation, improve by about 1 point per turn) | `_wsls_policy` | pump | feed | `_wsls_bait` |
| GD (decode the value from the posted-price opening) | — | posted-price opener | t = 2 GD ask | GD ask and bid |
| Splitter | split model | split class | — | `_splitter` |
| H_F variant-B seller floor | — | — | floor ratio 0.85 | `b_clip` 0.78 |
| Linear-acceptor reservation probes | — | limit probe | reservation and early probes | linear probes |
| TFT | relative-TFT mode | reciprocity test | reciprocity probe | TFT bid |

---

## 7. Other facts the ablation auditor needs

1. **No candidate has a final-response commitment.** All five accept every IR offer at the final response:
   - Stahl 1114-1119 (`commit = 0.0`);
   - W2 176-177;
   - W3 265-267 (`commit = 0`);
   - ProbeE 337-339.

   The protocol 10.4 theory check ("replace it with accept any IR offer") therefore leaves all five unchanged.
2. **H1 exists only in ProbeE** (`clip_pad`, 377-378 and 524-525). For Stahl, W2, W3G4A and W3G3A, every own-side bound on the offer path is the truthful reservation, so H1 is not applicable.
3. **End-game windows** for E0 (T = 20; turns 17-20): seller turns 18 and 20; buyer turns 17 and 19.
   - End-game-specific code is listed per candidate in 1.8, 2.8, 3.8 and 5.8.
   - In every candidate, generic code also runs at buyer T−3 and seller T−2.
   - Earlier turns already look ahead to the last-offer TIOLI (Stahl 831 and 874-883, W2 264-267, W3 422-433, ProbeE 225-231). H2 does not replace these look-ahead terms.
4. **Stahl:**
   - its tables assume that its own early offers sit at the extreme, and its "adaptive" models are discarded after its first rejected serious offer (1135-1137);
   - human mode is absorbing (1147) and is used in most games against H_F and against many L_F members (1.3).

   Freezing components at an F-average (H3) must account for these state transitions.
5. **W3G4A and W3G3A** differ behaviourally only by G4A:583.
6. **Disabled code (constant under defaults, so not adaptive in practice):**
   - W2: `counter_frac`, `erratic`, `rho_cap`, stage 3 (sections 2.3 and 2.8);
   - W3: `gd_buy`, `gd_t4`, `h_g2`, the `rel` no-op, unused `prior_tioli` and `probe_psi_max` (3.3);
   - Stahl: `commit = 0`, `clamp = False`, `bmix = 0`, `hwalk = 1.0` (a no-op multiplier).
7. **Speed.** The eligibility speed test uses boulware only. Against hardliner, GD, PonPoko and human-calibrated opponents, Stahl's own process time is 0.48-0.90 s per n = 10,000 pairing (1.7), measured under load 9-12 on 4 CPUs.
8. **Point constants that are not rescaled.** These are facts from the code; they were not tested in S3.
   - Stahl's WSLS trigger `rlo >= 10` (1160).
   - Stahl's `np.maximum(2.0, ...)` in the "moved" test (1061).
   - ProbeE's GD-bid factor 0.95, which is hard-coded and equals 1 − q only at q = 0.05 (588). W3 uses `self.surv` from the config instead.
   - ProbeE's TFT rule tests `hi - round(5*unit)` (594). F's tft_absolute concedes `initial = 5` points at every scale (baselines.py 378), so in S3 the test looks for 200 then 190, while tft_absolute plays 200 then 195.

---

## Appendix A. Eligibility checker output (verbatim)

```
Eligibility report for .../build/audit/candidates/w1_w1_stahl_g4.py::Stahl: PASS  (PYTHONHASHSEED=0)
  PASS  static_scan: 0 violation(s)
  PASS  opponent_value_independence: 628 pairings x replay (4 configs x 54 opponents + self-play at n=64, E0 x 46 pool members at n=[2000, 10000]); opponent values changed in 100% of games; 0 problem(s)
  PASS  seed_independence: 628 pairings re-run under a different match seed; 0 problem(s)
  PASS  validity_ir: 628 pairings (4 configs x 54 opponents + self-play at n=64, E0 x 46 pool members at n=[2000, 10000]); 0 with invalid or IR-violating actions
  PASS  determinism: 13 repeated runs; 0 differ
  PASS  subprocess_isolation: 4 run(s) x 2 roles in fresh interpreters under PYTHONHASHSEED=0, 1729: hashes match this interpreter's
  PASS  speed: 0.321 s process time per pairing (median of 3 runs; seller 0.321 s, buyer 0.237 s; n=10000, E0 vs boulware); limit 0.500 s
Eligibility report for .../build/audit/candidates/w2_w2_adaptive_g3.py::W2Adaptive: PASS  (PYTHONHASHSEED=0)
  (same 6 dynamic/static lines as above: all PASS, 0 problems)
  PASS  speed: 0.166 s process time per pairing (median of 3 runs; seller 0.166 s, buyer 0.142 s; n=10000, E0 vs boulware); limit 0.500 s
Eligibility report for .../build/audit/candidates/w3_w3_g4a.py::W3G4A: PASS  (PYTHONHASHSEED=0)
  (same 6 lines: all PASS, 0 problems)
  PASS  speed: 0.370 s process time per pairing (median of 3 runs; seller 0.292 s, buyer 0.370 s; n=10000, E0 vs boulware); limit 0.500 s
Eligibility report for .../build/audit/candidates/w3_w3_g3a.py::W3G3A: PASS  (PYTHONHASHSEED=0)
  (same 6 lines: all PASS, 0 problems)
  PASS  speed: 0.370 s process time per pairing (median of 3 runs; seller 0.329 s, buyer 0.370 s; n=10000, E0 vs boulware); limit 0.500 s
Eligibility report for .../build/audit/candidates/w4_w4_probe_e.py::ProbeE: PASS  (PYTHONHASHSEED=0)
  (same 6 lines: all PASS, 0 problems)
  PASS  speed: 0.261 s process time per pairing (median of 3 runs; seller 0.246 s, buyer 0.261 s; n=10000, E0 vs boulware); limit 0.500 s
```

The full per-candidate outputs are in `build/audit/tmp/fw_<Class>.txt`. The `--speed-only` reruns are in `speed_rerun.txt`, and runs against other F members in `speed_opponents.txt`.

## Appendix B. Scratch files (build/audit/tmp/)

| Script | Output |
|---|---|
| `xsim.py` | `xsim_out.txt` |
| `fuzz_ir.py` | `fuzz_full.txt` (150 config × role × candidate rows, 1,895,530 candidate actions, 0 invalid, 0 IR violations, 0 exceptions) |
| `trigger_map.py` | `trigger_map.json` and `.txt` |
| `trigger_map2.py` | `trigger_map2.json` and `.txt` |
| `speed_own.py` | `speed_own.txt` |
| `dbg_bait.py`, `dbg_bait2.py` | traces used to check the WSLS-bait flag |

The instrumentation scripts call the candidates' public methods, and ProbeE's pure helper methods, on public histories. They never modify the candidates.
