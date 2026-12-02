# Variant K: a sealed human-calibrated opponent model

**Sealed.** This folder lives outside git, and discovery workers must never see
it. It holds a third human-calibrated opponent family for the held-out human
stratum. K is structurally different from the repository's variants A and B
(`negotiation.opponents.human`). That way, an exploit of A or B found by
reading `opponents/human.py` does not carry over to the held-out stratum by
construction.

- Created 2026-11-29.
- Repository package used read-only at commit `239a51f` (the fit) and `245b433`
  (validation). Between the two, nothing changed in `core`, `engine`, `data`,
  `opponents`, `baselines`, `theory_delegates` or `data/`.
- DEV CraigslistBargain posts only. HELDOUT stays locked.

## 1. Design

K differs from A and B in both the behavioral model class and the
value-to-price level mapping.

| | Variants A / B (repository) | Variant K (sealed) |
|---|---|---|
| Response policy | Parametric: multinomial logit for accept/offer/walk in gap, round and claims; concession drawn from a fitted quantile function, plus a linear reciprocity shift | Empirical case-based resampling. The decision state goes to a fixed grid, and the policy replays one of the k = 30 nearest DEV human decisions: action, plus concession fraction for counters |
| Reciprocity | Additive shift beta × (opponent's last concession − mean) | Implicit: the opponent's last concession is a state coordinate |
| Late rounds | A: fitted round-3 hazard at any gap; B: walk probability capped at the round-3 level | Neighbors at round 3+ mix with nearby round-2 decisions (smoothing). No parametric extrapolation |
| Seller opening | A: omega × price_max; B: omega × cost / theta, theta fixed (0.63) | cost × (omega / b), redrawn each game from a DEV scenario: a randomized markup |
| Buyer opening | rho1 × min(seller's ask, own value) | value × (CB first counter / listing), redrawn each game; anchored on its own value only |
| Final response at T | accept iff individually rational | replay the neighbor's action: walk → walk, otherwise accept iff individually rational |
| Claims | rates fitted (ignored when claims are off) | never made, never read |

### 1.1 Decision state and policy (assumptions K1–K5)

- **K1. Data.**
  - The data are DEV dialogues with parser metadata and at least one valid
    parsed proposal: 2,180 dialogues, 629 posts.
  - They are converted into alternating E0-analog moves. The listing is the
    seller's turn-0 offer, and same-side proposals merge. A price at or beyond
    the opponent's standing price is an ACCEPT, and quit or reject is a WALK.
    Parsed prices outside [0.2, 1.5] × listing are parser noise.
  - `kdata.py` is K's own conversion. It does not import the repository's
    human-model code.
- **K2. State.** At each response to a standing opponent offer the state has
  four parts:
  - the relative gap x = |own last − opponent's standing| / the seller's
    opening;
  - the round r = own offers so far (1, 2, 3+), where the seller's opening
    counts;
  - the opponent's last concession fraction, or "none yet";
  - the own cumulative concession / opening.
- **K3a. Policy (case-based).**
  - The state space is a fixed grid: x in 10 bins, r in 3, the opponent's
    concession in 5 (none / 4 bins), and the own cumulative concession in 4.
    That makes 600 grid cells per role.
  - For every grid cell, the k = 30 nearest DEV decisions are precomputed under
    a scaled Euclidean distance. The scales are x 0.08, r 0.67, opponent
    concession 0.25 (with "none" coded as −0.3), and own concession 0.15.
  - Decisions from the profile's own category × target-band cell are preferred
    through a penalty of 1.0, in squared units, on records from other cells.
    The pooled DEV data are the fallback.
  - During play the model draws one of the 30 neighbors uniformly, using its
    own random stream, and replays that human's action. For a counter, it also
    replays that human's concession fraction of the gap (0 = insist).
- **K4. Feasibility.**
  - Individually rational always. A replayed ACCEPT that would lose money
    becomes a hold at its current offer (or at its limit), and counters are
    clipped at the limit.
  - A counter that would reach or cross the opponent's offer becomes an ACCEPT.
  - Prices are integers in [0, 100].
- **K5. Buyer's first response.**
  - The buyer replays a random DEV first response from its cell: accept the
    opening (8%), walk (under 1%), or counter.
  - A counter is placed by the level mapping (K6). If that counter would be at
    or above the ask, the buyer accepts the ask (when individually rational).

### 1.2 Level mapping (assumption K6: the scenario zone)

CraigslistBargain scenarios define a bargaining zone. The top is the listing L
(the seller's public ask, also the seller's target). The bottom is the buyer's
private target b × L, which the dataset's designers set at 0.5–0.92 of the
listing. K maps E0's private values onto the two ends of a randomly drawn DEV
scenario from the profile's cell:

- **Seller.** Its cost sits at the zone's bottom (b × L), so it "lists" at
  cost / b and opens at omega × cost / b. Here omega is that scenario's
  effective opening (/ listing), redrawn each game. The markup omega / b has a
  pooled median of 1.43, p10 1.09 and p90 2.00. The opening is raised to
  ceil(cost) if needed and is capped at 100.
- **Buyer.** Its value sits at the zone's top (L), so its first counter is
  value × (a DEV buyer's first counter / listing). That ratio has a median of
  0.71, and it is redrawn each game, independently of the seller's draw.

**Why.**

- It uses a CB quantity that A and B do not use: the scenario's designed zone.
- It is symmetric: each side's private value sits at its own end of the zone.
- It is randomized per game, so an opening is only a noisy signal of the value.
- A buyer anchored on its own value never opens at its limit.

**Known inconsistency.** In 20% of CB deals the price was below the buyer's
target. Under K6, those sellers would have sold below cost; in E0 they hold at
their cost instead.

**Explored and rejected: "values at the deal price".** Here the seller opens
at cost × opening/deal and the buyer at value × first offer/deal. It gives
tighter markups (median 1.17) and an even more buyer-favorable split in
self-play (seller 2.3, buyer 14.6). It was rejected because it places every CB
human at zero surplus.

### 1.3 What K keeps from the repository

- the engine and the strategy contract (`negotiation.core`);
- the post-level DEV/HELDOUT split;
- the 12 category × buyer-target-band cells (band "lo" when the buyer target
  is at most 0.7 of the listing);
- the parser-noise filter.

K does not import `negotiation.opponents.human` or `negotiation.data.fit_human`,
except in `validate_k.py`, which computes A's held-out log-loss for reference.

**Properties.** Individually rational and valid always. Deterministic given
`info.rng`, with three uniforms per match per call. Vectorized: neighbor tables
are precomputed per profile and role. Claims are ignored entirely. There is no
memory across games of a match.

## 2. Files

| File | Content |
|---|---|
| `kdata.py` | CB to E0-analog moves, decision records, first responses, level ratios |
| `human_k.py` | `HumanK(Strategy)`, neighbor tables, `k_profile_specs()` (12 specs `human-K-<cell>`) |
| `fit_k.py` | `fit("dev")` writes `profiles/human_k_dev.json`; `fit("heldout", allow_heldout=True)` writes `profiles/human_k_heldout.json` |
| `validate_k.py` | grouped 5-fold CV (`--cv`) and the comparison with A and B (`--compare`) |
| `test_k.py` | 54 tests: validity, individual rationality, determinism, claims ignored, randomized markup, HELDOUT guard, engine integration |
| `profiles/human_k_dev.json` | DEV records and hyperparameters (2,700 seller and 1,651 buyer decisions; 12 cells) |
| `results/cv_k.json`, `results/compare_k.json` | validation and comparison aggregates |
| `hash_folder.py`, `MANIFEST.sha256` | deterministic tar hash; per-file SHA-256 |

**HELDOUT guard.** `fit_k.fit("heldout", ...)` raises unless `allow_heldout=True`
is passed AND the repository's `freeze/manifest.json` exists. The repository
loader enforces the same guard again. The call produces the same 12 cells from
HELDOUT posts with identical code and hyperparameters. It has not been run.

## 3. Validation: 5-fold CV grouped by post within DEV

- **Folds.** The repository's (salted hash of the post, "anr-cv-fold-v1").
  For each fold, K's records are rebuilt from the other four folds.
- **Simulation.** The pooled K policy plays itself in the CraigslistBargain
  situation on the repository engine:
  - `level="listing"`: the seller opens at omega × 100, and the buyer counters
    at rho1 × the ask;
  - no binding limits, q = 0, claims off, 4,000 games per fold.
- **Comparison.** Held-out statistics use the same definitions as the
  repository's validation of A.

| Statistic (mean of 5 folds) | Held-out CB | K |
|---|---|---|
| Deal rate (ended games) | 0.918 (fold SD 0.017) | 0.922 |
| Buyer accepts the opening | 0.082 | 0.085 |
| Buyer first counter / opening, quartiles | 0.588 / 0.715 / 0.858 | 0.596 / 0.715 / 0.860 |
| Seller's first counter / opening, quartiles | 0.805 / 0.883 / 0.942 | 0.818 / 0.894 / 0.960 |
| Buyer step / opening (non-zero), quartiles | 0.050 / 0.096 / 0.158 | 0.050 / 0.098 / 0.161 |
| Seller step / opening (non-zero), quartiles | 0.068 / 0.120 / 0.195 | 0.068 / 0.117 / 0.186 |
| Final price / opening, quartiles | 0.756 / 0.859 / 0.922 | 0.751 / 0.856 / 0.927 |
| Final position between the openings, quartiles | 0.00 / 0.27 / 0.50 | 0.00 / 0.27 / 0.50 |
| Buyer offers per game | 1.266 | 1.306 |
| Seller counters per game | 0.771 | 0.798 |
| Walk rate: buyer / seller | 0.038 / 0.043 | 0.035 / 0.043 |
| Insist share: buyer / seller | 0.086 / 0.141 | 0.111 / 0.195 |

**Held-out decision log-loss** (accept / counter / walk; K uses its neighbor
shares smoothed with +0.5):

| Role | n | K | A (logit) | Constant baseline |
|---|---|---|---|---|
| Seller | 2,700 | 0.673 | 0.647 | 0.775 |
| Buyer | 1,651 | 0.719 | 0.723 | 0.837 |

**Profiles on held-out cells.** These are 58 cell × fold units with at least 15
test dialogues. "Corr." is the correlation of profile predictions with the
held-out values; the MAE columns compare the profile with the pooled model.

| Statistic | Corr. | MAE, profile | MAE, pooled |
|---|---|---|---|
| Buyer first counter (median) | 0.95 | 0.029 | 0.108 |
| Final price / opening (median) | 0.92 | 0.019 | 0.059 |
| Seller first counter (median) | 0.83 | 0.021 | 0.043 |
| Buyer offers per game | 0.61 | 0.114 | 0.139 |
| Deal rate | 0.57 | 0.047 | 0.054 |
| Final position (median) | 0.51 | 0.093 | 0.104 |

**Where K fails.**

1. **Repeated prices are overpredicted**, as with A: the insist share is 0.195
   against 0.141 for sellers, and 0.111 against 0.086 for buyers. Small
   concession fractions round to zero on the integer 0–100 scale.
2. **Seller decisions fit worse than A's logit** (0.673 against 0.647), though
   much better than the baseline. A 30-neighbor average is coarser than a
   smooth parametric fit for sellers.
3. **Late walking is underpredicted.** At round 3+ the predicted walk rate is
   0.17 against 0.25 observed for sellers, and 0.20 against 0.26 for buyers.
   Neighbor smoothing borrows from round-2 decisions, so K is more patient than
   the data there; B, by design, is similar.
4. **The level mapping K6 cannot be validated against CB,** which has no
   values, and it contradicts 20% of CB deals (section 1.2).
5. **Cell-level deal rate, final position and round counts** are only
   moderately predictable (r ≈ 0.5–0.6), as for A.

## 4. How differently K plays: K vs A vs B

- E0, claims off, q = 0.05, 20,000 games per pairing, the same seed for every
  pairing (common random numbers).
- Every profile plays each opponent in both roles. The opponents are the 9
  distinct baselines (protocol deduplication) and the 4 theory delegates.
- "Sells" / "buys" is the human's mean payoff in points per role, over the 12
  profiles. "Deal" averages both roles. "Opp" is the opponent's role-averaged
  payoff.

| Opponent | A sells | A buys | A deal | A opp | B sells | B buys | B deal | B opp | K sells | K buys | K deal | K opp |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| boulware | 0.02 | 0.02 | 0.03 | 1.45 | 0.03 | 0.03 | 0.05 | 2.21 | 0.04 | 0.06 | 0.08 | 2.88 |
| linear | 0.61 | 0.53 | 0.14 | 6.28 | 0.15 | 0.54 | 0.18 | 8.42 | 0.20 | 0.61 | 0.19 | 8.62 |
| conceder | 5.45 | 4.41 | 0.31 | 7.53 | 2.13 | 4.41 | 0.37 | 11.57 | 1.73 | 4.27 | 0.37 | 11.88 |
| hardliner | 4.14 | 4.72 | 0.17 | 4.38 | 2.09 | 4.75 | 0.23 | 8.13 | 1.59 | 6.47 | 0.25 | 8.94 |
| split_difference | 2.45 | 1.69 | 0.23 | 6.91 | 0.14 | 1.69 | 0.22 | 7.54 | 0.33 | 1.86 | 0.25 | 8.23 |
| tft_absolute | 3.63 | 0.82 | 0.20 | 6.08 | 0.00 | 0.83 | 0.08 | 3.10 | 0.00 | 0.78 | 0.08 | 2.92 |
| tft_relative | 1.25 | 0.26 | 0.09 | 3.29 | 0.00 | 0.27 | 0.04 | 1.65 | 0.00 | 0.28 | 0.05 | 1.56 |
| naive_acceptor | 5.85 | 6.23 | 0.40 | 8.14 | 3.73 | 6.24 | 0.46 | 11.03 | 3.05 | 5.99 | 0.45 | 11.47 |
| bluffer_limit | 0.02 | 0.02 | 0.03 | 1.31 | 0.02 | 0.03 | 0.04 | 1.99 | 0.03 | 0.05 | 0.06 | 2.58 |
| theory_D | 1.14 | 0.01 | 0.07 | 3.19 | 0.98 | 0.01 | 0.13 | 6.04 | 0.80 | 0.04 | 0.15 | 6.34 |
| theory_PP | 1.98 | 2.82 | 0.14 | 4.84 | 1.28 | 2.84 | 0.20 | 8.27 | 0.98 | 3.52 | 0.22 | 8.87 |
| theory_CSB | 0.02 | 0.02 | 0.03 | 1.31 | 0.02 | 0.02 | 0.04 | 1.98 | 0.04 | 0.04 | 0.06 | 2.51 |
| theory_AGD | 2.01 | 2.85 | 0.17 | 5.40 | 1.30 | 2.87 | 0.24 | 9.06 | 1.02 | 3.58 | 0.24 | 9.54 |

**Self-play** (each profile against itself, same settings):

| Variant | Seller | Buyer | Deal | Efficiency | Opening − cost | corr(opening, cost) | Value − first counter | Mean end turn |
|---|---|---|---|---|---|---|---|---|
| A | 8.75 | 2.69 | 0.31 | 0.68 | 48.6 | 0.05 | 14.3 | 4.9 |
| B | 2.20 | 11.29 | 0.39 | 0.80 | 15.7 | 0.96 | 21.8 | 4.9 |
| K | 2.53 | 13.37 | 0.43 | 0.94 | 12.6 | 0.96 | 12.6 | 4.7 |

**Reading.**

- K is far from A: the mean absolute difference in the human's role-averaged
  payoff across the 13 opponents is 0.61 points.
- K is close to B in aggregate (0.16 points). Both anchor the seller's opening
  on its cost, so in aggregate both favor buyers.
- K differs from B in mechanism:
  - its buyer anchors on its own value, not on the ask, and opens closer to its
    value (12.6 against 21.8 below it);
  - its markups vary by game;
  - its responses are replayed human decisions.
- K deals somewhat more with patient strategies: 8% against Boulware (A 3%,
  B 5%) and 15% against D.
- In self-play, K reaches 94% of first-best surplus. Its value-anchored,
  cost-anchored openings make most profitable pairs agree early.

## 5. Reproduce

```bash
cd /home/user/sealed/human_k
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/home/user/agentic-negotiation-research/src:/home/user/sealed/human_k
python fit_k.py                                       # DEV profiles (deterministic)
python validate_k.py --cv                             # results/cv_k.json (about 20 s)
python validate_k.py --compare                        # results/compare_k.json (about 90 s)
python -m pytest -q -p no:cacheprovider test_k.py     # 54 tests
python hash_folder.py                                 # SHA-256 of the sealed folder (deterministic tar)
# after the freeze only:
python -c "import fit_k; fit_k.fit('heldout', allow_heldout=True)"
```
