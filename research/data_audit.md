# Data audit: CraigslistBargain import and human-calibrated opponents

Stage 3 of `research/brief.md`. Written 2026-11-29 on branch `claude/build-data`.
Every number below was produced by the committed code listed in section 12.
Nothing in this file reproduces raw utterances, listing text or images.

## 1. Sources and licenses

- **CraigslistBargain** (He, Chen, Balakrishnan & Liang, EMNLP 2018): 6,682
  human–human haggling chats over Craigslist items, collected on Mechanical Turk.
  Downloaded from the three CodaLab bundles that the HuggingFace loader
  `stanfordnlp/craigslist_bargains` points to (URLs in `scripts/download_craigslist.py`).
- **License: none stated.** The HuggingFace card says `unknown`, CodaLab says `None`.
  Practice in this repository:
  - the raw JSON lives only in `data/raw/` (gitignored) and is re-created by script;
  - we commit only aggregates, fitted parameters, post IDs, and our own templates.
- **eBay Best Offer** (Backus, Blake, Larsen & Tadelis, QJE 2020; NBER): optional
  check, see section 10.

## 2. Download and checksums

- `python scripts/download_craigslist.py` streams the three files with a generic
  User-Agent into `data/raw/craigslist/`.
- On the first download it recorded each file's SHA-256 and size in the committed
  `data/checksums/craigslist.json`. Every later run verifies the files against that
  record, and makes no request when verified copies exist. A mismatch stops the run
  with an error naming the expected and observed hash, and deletes the partial file.
- Every read in `negotiation.data.raw.read_raw` re-verifies the hash.

| File | Bytes | SHA-256 (prefix) |
|---|---|---|
| `train_parsed.json` | 20,148,723 | `34033ff87565b9fc…` |
| `dev_parsed.json` | 2,287,054 | `03b35dc18bd90d87…` |
| `test.json` | 2,937,841 | `c802f15f80ea3066…` |

## 3. The DEV / HELDOUT split (drawn before looking)

- **Unit:** the Craigslist post (`scenario.post_id`): 1,402 posts across all three
  original splits. Every dialogue of a post shares its partition, so the split is
  grouped, never by random rows.
- **Rule** (`src/negotiation/data/split.py`): with the fixed salt
  `anr-craigslist-split-v1`,
  u = first 64 bits of SHA-256(salt + "|" + post_id) / 2^64, and the post is DEV if
  u < 0.5, else HELDOUT.
- **Order of events.** The salt and rule were committed (`a43c1f2`) right after the
  checksum commit and before the assignment was computed. The assignment
  (`data/splits/craigslist_posts.json`, post IDs only) followed in `6318652`. Only
  partition sizes were computed in between, and no fitting.

| Partition | Posts | Dialogues |
|---|---|---|
| DEV | 714 | 3,389 (2,655 original train, 296 dev, 438 test) |
| HELDOUT | 688 | 3,293 |

- **HELDOUT guard.** `load_dialogues("heldout")` and `load_dialogues("all")` raise
  `HeldoutAccessError` unless `allow_heldout=True` is passed AND
  `freeze/manifest.json` exists. The same guard protects `read_processed` and
  `fit_heldout_profiles`. Tests check that all of these fail today.
- **What touched HELDOUT.** Only two things did:
  1. counting partition sizes;
  2. the full-corpus import check in section 5, which recomputes only aggregates
     the scoping report had already published.

  All fitting, the claim calibration and the phrasing study used DEV only.

## 4. Schema (text-free)

`src/negotiation/data/craigslist.py` maps raw JSON to `Dialogue` and `Event`
records. Utterance text is read only to compute claim tags, then dropped.

- **Dialogue:** `dialogue_id`, `post_id`, `scenario_id`, `category`,
  `listing_price`, `buyer_target`, `seller_target`, `orig_split`, `partition`,
  `events`, `deal`, `final_price_ratio` (deal price / listing), and `end`
  (deal / rejected / quit / none).
- **Event:** `role`, `action` (message / offer / accept / reject / quit), and
  `price_ratio`. For messages, `price_ratio` is the rule-based parser's price
  divided by the listing; for structured offers it is the offered price divided
  by the listing.
- **More event fields:**
  - `intent`: the parser's dialogue act. It is machine-generated, and the
    original test split has none.
  - `claims`: claim tags from the scoping regular expressions (final, lowest,
    firm, outside_broad, outside_strict, cash, budget, walkaway).
- **Processed cache.** The processed DEV cache (`data/processed/`, gitignored)
  is JSON lines. Its SHA-256 is committed in `data/checksums/processed.json`
  (`a6908a08…`, 3,389 dialogues).

## 5. Import check: published and scoping descriptives replicated

`import_check_descriptives()` runs on the full corpus. Tests in
`tests/test_craigslist_replication.py` skip when the raw data is absent. The
aggregates are in `data/aggregates/craigslist_import_check.json`.

| Quantity | Published / scoping | This import |
|---|---|---|
| Dialogues | 6,682 | 6,682 |
| By original split | 5,247 / 597 / 838 | 5,247 / 597 / 838 |
| Scenarios; posts | 4,072; 1,402 | 4,072; 1,402 |
| Deal share | 74.9% | 74.9% (0.7490) |
| Ends: deal / rejected / quit / none | 5,005 / 463 / 579 / 635 | same |
| Buyer named the first price | 2,602 | 2,602 |
| Median buyer first offer / listing | 0.70 | 0.700 |
| Median seller counter / listing | 0.89 | 0.889 |
| Median final price / listing (deals) | 0.84 | 0.840 (n = 5,005) |
| Median messages per dialogue | 7 | 7 |

**No discrepancy.**

## 6. Mapping CraigslistBargain to environment E0 (assumptions)

CraigslistBargain (CB) has no reservation prices and runs as a free chat. E0 has
binding private values and strict alternating offers: the seller opens, T = 20
offers, prices 0–100. The mapping keeps the model's behavior a function of
**observable dynamics**:

- ratios to the seller's opening;
- fractions of the current gap;
- round counts;
- the opponent's claims.

The model's own value acts only as a hard limit. The assumptions below repeat the
module docstring of `src/negotiation/data/fit_human.py`.

- **A1. Anchor.**
  - CB's listing price is the seller's public ask, and in E0 the seller's opening
    offer plays that role.
  - CB prices are ratios to the seller's *effective* opening. That is the seller's
    standing price when the buyer first moves: the listing, or a lower price the
    seller named first. It is 1.0 in 85% of dialogues.
- **A2. Human seller's opening.**
  - The level is not identified, because CB has no seller cost.
  - The seller opens at omega × 100, where omega is drawn from the profile's
    effective-opening distribution (median 1.0). In effect it opens at the top
    of the public price range, the analogue of a posted price that does not
    reveal cost.
  - The opening is raised to ceil(cost) if needed.
- **A3. Human buyer's opening.**
  - The buyer counters at rho1 × min(R, floor(v)), where R is the seller's
    opening and rho1 is drawn from the profile.
  - When its value is below the ask, the buyer anchors on its value, as CB buyers
    anchor on their private target. So it never opens at its own limit.
- **A4. Values bind only as limits.**
  - CB targets do not bind (20% of deals beat the buyer's target), so they are
    not mapped to E0 values.
  - The model never offers or accepts a price with a negative payoff for itself.
    When its limit binds, it holds there.
- **A5. Alternation.**
  - Consecutive same-side proposals are merged; the latest stands.
  - A proposal or structured offer at or beyond the opponent's standing price is
    an ACCEPT. Any other structured offer is an OFFER.
  - Quit and reject count as WALK, and "agree" messages are ignored.
  - A chat with no formal ending is censored.
- **A6. Concessions.**
  - Each concession is a fraction kappa of the current gap, with 0 meaning
    insist. Kappa is drawn from the profile's empirical distribution.
  - Reciprocity: kappa shifts by beta × (the opponent's last kappa minus its
    mean). Beta is fitted on all DEV decisions: 0.08 for sellers and 0.15 for
    buyers, so reciprocity is weak.
- **A7. Responses.**
  - At each response the model chooses ACCEPT, OFFER or WALK by a multinomial
    logit in four features: gap / opening, own offers ≥ 2, own offers ≥ 3, and
    whether the opponent's standing offer carried a claim.
  - The buyer's first response has its own probabilities.
  - At turn T, the seller accepts if and only if the price is individually
    rational. CB has no analogue for this.
- **A8. Claims.** Claim probabilities come from the keyword rates in section 9,
  which are upper bounds.
  - CLAIM_FINAL comes from "final" or "firm".
  - CLAIM_LIMIT comes from "lowest/highest/bottom/best I can" or "budget/afford".
  - CLAIM_OUTSIDE comes from the strict outside-option pattern.
  - The model attaches claims separately for its first offer and later offers.
  - LIMIT and OUTSIDE state the offered price.
- **A9. No memory across games** of a match. CB dialogues are single games.
- **A10. Data used for the dynamics.**
  - Fits use DEV dialogues that have parser metadata (original train and dev
    splits) and at least one parsed price proposal: 2,180 dialogues from 629
    posts.
  - Parsed prices outside [0.2, 1.5] × listing are treated as parser noise, and
    the stored distributions are winsorized at 2.5% and 97.5%.
  - 25% of the dialogues with metadata have no parsed proposal; their structured
    offers sit near the final price, so the parser missed the haggling. They are
    left out, which is why the modeled deal rate is about 92%, against 75% for
    all of CB.

## 7. The opponent model and the profiles

**Implementation.** `src/negotiation/opponents/human.py`, `HumanCalibrated(Strategy)`:

- It plays both roles and is vectorized over the batch.
- It draws three uniforms per match per call from `info.rng`, so play is
  deterministic given the seed.
- `profile_specs()` returns one `StrategySpec` per profile, with family
  `human-calibrated`.

**Fitting.** `src/negotiation/data/fit_human.py`:

- A pooled DEV fit, plus one fit per profile cell, shrunk toward the pooled fit:
  - an L2 pull of 5 on the logit coefficients;
  - 50 pseudo-observations for quantile functions and opening probabilities;
  - 200 pseudo-observations for claim rates.
- Fitted parameters are in `data/models/human_dev_profiles.json`, along with a
  pooled reference profile.
- A test checks that re-fitting reproduces the committed file exactly.
- After the freeze, `fit_heldout_profiles(allow_heldout=True)` fits the same
  cells on HELDOUT posts, with the HELDOUT pooled fit as the prior, and writes
  `human_heldout_profiles.json`. It has not been run.

**Profiles.** There are 12, one per item category × buyer-target band. The band
is "lo" when the buyer target is at most 0.7 of the listing, and "hi" above that.
Cells are scenario features fixed before any fitting.

In the table:

- n counts haggling dialogues / posts.
- "Opens" is the buyer's median first counter as a fraction of the seller's ask.
- "Concession" is the median fraction of the gap conceded, buyer / seller.
- The last two columns come from the profile playing itself in the CB
  situation, with no binding limits.

| Profile | n | Opens | Concession (B / S) | Deal rate | Final / opening |
|---|---|---|---|---|---|
| bike-lo | 205 / 98 | 0.63 | 0.50 / 0.42 | 0.90 | 0.80 |
| bike-hi | 179 / 107 | 0.81 | 0.50 / 0.48 | 0.97 | 0.88 |
| car-lo | 142 / 71 | 0.66 | 0.50 / 0.41 | 0.88 | 0.81 |
| car-hi | 109 / 74 | 0.82 | 0.45 / 0.48 | 0.94 | 0.90 |
| electronics-lo | 153 / 64 | 0.63 | 0.44 / 0.38 | 0.90 | 0.78 |
| electronics-hi | 122 / 77 | 0.80 | 0.50 / 0.48 | 0.94 | 0.89 |
| furniture-lo | 337 / 152 | 0.62 | 0.46 / 0.43 | 0.91 | 0.78 |
| furniture-hi | 234 / 147 | 0.83 | 0.50 / 0.49 | 0.95 | 0.89 |
| housing-lo | 268 / 107 | 0.68 | 0.50 / 0.42 | 0.92 | 0.83 |
| housing-hi | 173 / 107 | 0.85 | 0.46 / 0.48 | 0.95 | 0.91 |
| phone-lo | 158 / 63 | 0.67 | 0.45 / 0.47 | 0.93 | 0.80 |
| phone-hi | 100 / 66 | 0.80 | 0.52 / 0.47 | 0.96 | 0.89 |

**How the profiles differ.**

- Mostly in the buyer's opening (0.62–0.68 for "lo" against 0.80–0.85 for "hi")
  and therefore in the final price and the deal rate.
- Concession fractions, acceptance and walk hazards are similar across
  categories, so the profiles are distinct but not radically different.
  CB humans are fairly homogeneous on these dynamics.

**In E0 with binding values** (pooled profile vs itself, 20,000 games, q = 0):

- deal rate 35%, where gains from trade exist in 49.8% of pairs;
- 78% of first-best surplus;
- seller 10.0 points per game, buyer 3.2;
- 5.6 offers per game.

The seller's advantage follows from A2: the human seller anchors at the top of
the range.

**Against the 13 baselines on the real engine** (integration branch; q = 0.05;
2,000 games per pairing and role; every profile against every baseline, in both
roles):

- zero invalid actions and zero individual-rationality violations on the human
  side, and play is deterministic given the seed (`tests/test_human_model.py`,
  which also covers K = 3 and claims disabled);
- the human profiles rarely reach a deal with patient strategies: 3% against
  Boulware and 1% against the bluffers. Their walk hazard rises after two
  rounds, an extrapolation beyond CB's usual 1–3 rounds per side, so they leave
  before a late conceder moves;
- they reach the most deals with the naive acceptor (39%) and the conceder (30%).

Impatience is the profiles' defining weakness and strength as opponents. It
deserves a sensitivity check (for example, capping the round-3+ walk hazard). With the parallel engine (branch `claude/build-engine`, q = 0.05,
bike-hi seller vs furniture-lo buyer), 20,000 games ran in 0.23 s with no invalid
actions and no individual-rationality violations.

## 8. Validation: grouped 5-fold cross-validation by post within DEV

Folds are assigned by a salted hash of the post (`anr-cv-fold-v1`), giving
394–499 test dialogues per fold. No post appears in both the training and the
test folds, and this is asserted in the code.

For each fold, the procedure:

1. fits the pooled model and the 12 cells on the other four folds;
2. simulates the fitted model playing itself in the CB situation (opening as
   drawn, no binding limits, no exogenous breakdown);
3. compares the simulated dialogue-level statistics with the held-out fold's CB
   statistics.

Both sides use the same E0-analog definitions (A5). Results are in
`data/aggregates/human_model_cv.json`.

**Pooled model, held-out fold vs model** (mean over 5 folds):

| Statistic | Held-out CB (fold SD) | Model | Mean abs. error |
|---|---|---|---|
| Deal rate (haggling dialogues with an ending) | 0.918 (0.017) | 0.928 | 0.019 |
| Buyer accepts the opening outright | 0.082 (0.015) | 0.083 | 0.015 |
| Buyer first counter / opening, quartiles | 0.588 / 0.715 / 0.858 | 0.593 / 0.714 / 0.856 | 0.017 (median) |
| Seller's first counter / opening, quartiles | 0.805 / 0.883 / 0.942 | 0.794 / 0.888 / 0.960 | 0.013 (median) |
| Buyer step / opening (non-zero), quartiles | 0.050 / 0.096 / 0.158 | 0.046 / 0.089 / 0.150 | — |
| Seller step / opening (non-zero), quartiles | 0.068 / 0.120 / 0.195 | 0.060 / 0.121 / 0.210 | — |
| Insist share (zero steps): buyer / seller | 0.086 / 0.141 | 0.085 / 0.164 | 0.039 / 0.026 |
| Buyer offers per game: 0 / 1 / 2 / 3+ | 0.09 / 0.60 / 0.28 / 0.04 | 0.09 / 0.59 / 0.29 / 0.03 | 0.054 (mean) |
| Seller counters per game: 0 / 1 / 2 / 3+ | 0.37 / 0.50 / 0.11 / 0.01 | 0.35 / 0.52 / 0.11 / 0.01 | 0.043 (mean) |
| Final price / opening, quartiles | 0.756 / 0.859 / 0.922 | 0.743 / 0.853 / 0.930 | 0.007 (median) |
| Final position between the openings, quartiles | 0.00 / 0.27 / 0.50 | 0.00 / 0.28 / 0.51 | 0.018 (median) |
| Walk rate: buyer / seller | 0.038 / 0.043 | 0.034 / 0.038 | 0.009 / 0.011 |

"Final position" is (final − buyer's first offer) / (opening − buyer's first
offer): 0 at the buyer's opening, 1 at the seller's.

**Decision level, held-out** (per-decision log-loss of accept/offer/walk, 5 folds):

| Role | Decisions | Model | Constant-rate baseline |
|---|---|---|---|
| Seller | 2,700 | 0.647 | 0.775 |
| Buyer | 1,651 | 0.723 | 0.837 |

**Profiles on held-out cells.** These are 58 cell × fold units with at least 15
test dialogues. "Corr." is the correlation of profile predictions with the
held-out values. The MAE columns compare the profile model with the pooled model.

| Statistic | Corr. | MAE, profile | MAE, pooled |
|---|---|---|---|
| Buyer first counter (median) | 0.94 | 0.038 | 0.107 |
| Final price / opening (median) | 0.92 | 0.023 | 0.059 |
| Seller first counter (median) | 0.85 | 0.022 | 0.043 |
| Buyer offers per game | 0.62 | 0.103 | 0.138 |
| Final position (median) | 0.60 | 0.081 | 0.102 |
| Deal rate | 0.53 | 0.047 | 0.056 |

**Where the model fails or is untested.**

1. **Acceptance at very small gaps is underpredicted.** At gap < 0.05 of the
   opening, predicted acceptance is 0.65 against 0.76 observed for sellers, and
   0.74 against 0.80 for buyers. The logit in the gap is too flat there.
2. **Sellers insist slightly too often** in simulation (0.164 against 0.141).
3. **Deal rate, final position and round counts vary by cell** only moderately
   predictably (r ≈ 0.5–0.6). Profile differences in those dynamics are partly
   noise.
4. **The deal rate fits the haggling population (92%), not all of CB (75%).**
   Quits before any price talk and abandoned chats are not modeled (A10).
5. **Untested by construction:**
   - behavior when the private limit binds, because CB has no binding limits;
   - behavior after 3+ rounds per side. CB has few such decisions (13 seller
     decisions at round 3+), so the walk hazard there is extrapolated.
   - the final response at turn T, which is assumed.
6. **The claim effect is confounded.** The opponent-claim coefficient (more
   walking after a claim) partly reflects claims coming late in long chats.

## 9. Claim-use calibration (DEV; upper-bound keyword rates)

Results are in `data/aggregates/claim_rates_dev.json` (`claim_rates()`).
Keyword matches over-count genuine claims: spot checks during scoping found the
patterns 50–70% precise. Every rate is therefore an **upper bound**.

In the table:

- "Dialogues" is the share of dialogues where that role uses the keyword at
  least once.
- "1st / later prop." are per-proposal rates.
- "Late half" is the share of uses in the second half of the dialogue.

| Keyword | Role | Dialogues | 1st / later prop. | Late half |
|---|---|---|---|---|
| final | buyer | 1.4% | 0.2% / 2.0% | 84% |
| final | seller | 2.0% | 0.4% / 3.5% | 88% |
| lowest/highest/best I can | buyer | 3.4% | 0.6% / 3.8% | 63% |
| lowest/highest/best I can | seller | 7.0% | 4.9% / 7.8% | 82% |
| firm | buyer | 0.7% | 0.05% / 0.3% | 48% |
| firm | seller | 1.2% | 0.8% / 0.7% | 48% |
| outside option (strict) | buyer | 0.1% | 0.05% / 0.1% | 25% |
| outside option (strict) | seller | 0.6% | 0.3% / 0.2% | 58% |
| budget/afford | buyer | 11.7% | 9.1% / 5.3% | 57% |
| budget/afford | seller | 1.6% | 0.9% / 0.8% | 41% |

"Cash" (buyer 13.5% of dialogues) has no E0 analogue and is not used.

**Probabilities the pooled model attaches to its offers** (E0 offers, with the
attachment rule of A8; per-profile values are shrunk toward these):

| Role, offer | FINAL | LIMIT | OUTSIDE |
|---|---|---|---|
| Buyer, first offer | 1.4% | 14.2% | 0.05% |
| Buyer, later offers | 2.3% | 8.9% | 0.13% |
| Seller, opening | 1.1% | 2.8% | 0.14% |
| Seller, later offers | 3.2% | 9.0% | 0.54% |

**Timing.** "Final" claims come late, while budget claims come early and in the
middle of the chat. Sellers make most limit and outside-option claims; buyers make
most budget claims.

## 10. eBay Best Offer comparison (optional)

**Not done, deliberately.**

- `www.nber.org/bargaining/*` now redirects to `data.nber.org`. With our generic
  User-Agent, that host answered 403 with a notice that NBER has "disallowed
  'bots' from downloading datasets" and asks anyone with a legitimate need to
  contact them.
- We did not work around this notice by changing the User-Agent. In the same
  diagnostic command that showed the notice, one request with curl's default
  agent returned a 64 KB range. It was deleted unread, and nothing from it was
  used.
- **To do this check:** the owner can download `anon_bo_threads.csv.gz` and
  `anon_bo_lists.csv.gz` manually, or contact NBER as the notice asks. The
  planned comparison has five measures:
  - buyer first offer / Buy-It-Now price;
  - seller counter / Buy-It-Now price;
  - acceptance and decline rates of buyers' first offers;
  - offers per thread;
  - final price / Buy-It-Now price.

  It would run on a streamed prefix of one or two categories.

## 11. Render templates: provenance

- `src/negotiation/render_templates.json` holds our **own original templates**.
  There are at least six per move type for each role, covering opening offer,
  counter, insist, accept, walk away, and the final / limit / outside claims.
  Each has a `{price}` or `{value}` slot.
- They are informed only by aggregate phrasing patterns in CraigslistBargain
  (He et al. 2018), specifically counts of the opening words of DEV messages per
  dialogue act and role. Examples: "how about" and "would you take" for buyer
  counters; "the lowest I can" for seller limits; "I'm asking" for seller
  openings.
- No utterance was copied. `tests/test_render_templates.py` checks that no
  template equals any DEV utterance after normalization (case, punctuation,
  numbers). Ten short, generic templates that matched a DEV utterance after
  normalization were rephrased.

## 12. Limitations

- **Role-play stakes.** No money changed hands, effort varies, and 25% of
  dialogues with metadata show no parsed haggling.
- **No reservation prices.** Every link between CB behavior and E0 values rests on
  assumptions A1–A4. The level of the human seller's opening (A2) is not
  identified, and it drives the seller's advantage in E0 play. It is a natural
  sensitivity dimension for the protocol.
- **Parser noise.** Prices and acts come from a rule-based parser: years and
  mileage are read as prices, and some prices are missed. We drop implausible
  ratios, winsorize, and ignore dialogues without parsed proposals. The
  original test split has no acts.
- **No participant IDs.** Splits are grouped by post. The same workers likely
  appear in many posts, so leakage between DEV and HELDOUT, and between CV folds,
  through shared workers cannot be ruled out.
- **The coordinator saw full-corpus aggregates during scoping**, before the
  split. So did this import check (it recomputed exactly those numbers). No new
  statistic was computed on HELDOUT.
- **Cells are coarse.** Profiles differ mainly in the buyer's opening. The
  12 profiles are distinct opponent units, but they are not 12 independent
  human populations.
- **Claims are keyword rates,** which are upper bounds. The model's response to
  opponent claims is a confounded association, not a causal effect.

## 13. Reproduce

```bash
pip install -r requirements.txt && pip install -e .
python scripts/download_craigslist.py                 # download or verify (checksums)
python -m negotiation.data.split --check              # verify the committed post split
python -m negotiation.data.craigslist --write-processed   # import check + processed DEV cache
python -m negotiation.data.fit_human --claims --cv    # DEV profiles, claim rates, 5-fold CV
python -m pytest -q                                   # includes replication + refit tests
```

After the freeze only (guarded):
`python -c "from negotiation.data.fit_human import fit_heldout_profiles as f; f(allow_heldout=True)"`.
