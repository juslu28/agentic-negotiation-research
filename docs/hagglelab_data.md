# HaggleLab data contract (`app/data/hagglelab.json`)

The HaggleLab pages (`app/index.html`, `plan.html`, `guide.html`, `study.html`) read one file,
`app/data/hagglelab.json`. `scripts/site/build_hagglelab.py` writes it and `scripts/site/hagglelab_schema.py`
validates it (also run by `tests/test_hagglelab_data.py`). The committed file is the final build (`status`
`"final"`), made by `PYTHONPATH=src python scripts/site/build_hagglelab.py` from `iter2/final2/` (section "Real
build" below). `--placeholder` still writes a placeholder file with fake repeated-digit scores (44.44, 22.22,
...) for tests and previews; every page that uses scores shows a banner whenever `status` is not `"final"`.

All scores are a **share of the pie** in percent, role-averaged unless `by_role` is given (`research/iteration2_design.md` §1).

## Top level

| Field | Type | Meaning |
|---|---|---|
| `schema` | `"hagglelab/1"` | Contract version |
| `status` | `"placeholder"`, `"preliminary"` or `"final"` | `placeholder`: fake numbers. `preliminary`: development data. `final`: from the final evaluation. Only `final` shows headline numbers on the home page. |
| `note` | string | Provenance in one sentence. For a placeholder file it must contain `PLACEHOLDER`. |
| `game` | object | `{rounds: 5, unit, expected_pie_points}` (information only) |
| `tiers` | list | `[{tier: 1, 2 or 3, name, short}]`: Simple (pocket rule), Moderate (cheat sheet), Needs a computer |
| `groups` | list | Exactly the ids `people` (C + H), `pro` (L), `ai` (A), `all`, with `name`, `pools` and `description` |
| `strategies` | list | The strategies the tool can recommend (below). The guide lists them all. |
| `bots` | list | The practice opponents, 6 to 10 (about 8: common tactics plus 2 or 3 advanced) |
| `headline` | object | `{summary, items: [{id, title, value (null while pending), unit, detail}]}` |

## `strategies[]`

| Field | Meaning |
|---|---|
| `id` | Unique id (also unique against bot ids) |
| `name`, `code_name` | Plain name ("Posted Price") and research code name ("commit(0.5) / PP") |
| `tier` | 1, 2 or 3 (`research/iteration2_design.md` §3, assigned by the auditor at the freeze) |
| `description`, `why` | One plain sentence each: what it does, why it works (shown as "Strengths" in the guide) |
| `plan_template` | `{seller: T, buyer: T}`, each a template (below) |
| `scores` | `{people|pro|ai|all: {U, S_adv, deal_rate, by_role?: {seller: {...}, buyer: {...}}}}`. U is the surplus share against that group; S_adv the share against the strategy's best attacker. |
| `weaknesses` | `[{opponent_id, opponent_name, why, counter}]`: the test opponents it did worst against; `why` is what it kept against each, `counter` names the ranked strategy that kept the most against that opponent (no advice beyond what the data show) |
| `js_impl` | `null` or `{family, params}` naming a family in `app/js/hagglelab/bots.js`. With `null` the coach plays the template. |
| `recommendable` | optional; `false` keeps a strategy in the guide but out of the recommender |
| `placeholder` | `true` on every strategy of a placeholder file |

### Plan template `T`

Prices are fractions in [0, 1] of a **basis**:

- `"room"` (the default in the placeholder): 0 = your walk-away price, 1 = your end of the likely range (the high
  end for a seller, the low end for a buyer). On the 0–100 scale: `w + s·f·|E − w|`.
- `"range"`: 0 = the low end of the range, 1 = the high end.

| Field | Meaning |
|---|---|
| `basis` | `"room"` or `"range"` |
| `open` | Round-1 price; must equal `targets[0]` |
| `targets` | 5 numbers: your price in rounds 1 to 5 (if the other side does not move) |
| `accept` | `{next: bool, at_least: f or null}`. `next`: accept a price at least as good as the price you would name now (AC_next). `at_least`: accept any price at least that good. |
| `final` | `{at_least: f or null}`: the seller's yes/no after the buyer's fifth price (default: anything at least as good as the walk-away rule) |
| `walk_away` | `{room: m}`: never agree past the walk-away price moved `m` of the room in your favor (0 = the walk-away itself) |
| `reactions` | at most 2 `{if, then}` plain-language if-then reactions (tier 2), shown under the round table |

Prices are rounded in the user's favor and never pass the walk-away rule. The coach plays the same template
(family `plan`), so the table and the coach always agree.

## `bots[]`

`{id, name, code_name, difficulty: easy|medium|hard, kind: common|advanced, description, tip, js_impl}`.
`js_impl` is required. The bot's hidden walk-away price is drawn from E2's prior given the user's: uniform over
the grid points above a seller's cost or below a buyer's value.

## Mapping a user's numbers to the game

`makeScale(low, high)` in `model.js` maps the likely range linearly onto E2's 0–100 price scale. The user's
walk-away price becomes their private value, clipped to [0.5, 99.5]. Practice prices are whole points on that
scale, shown in the user's units rounded to a power-of-ten step of the range.

## Recommender (`recommend.js`)

`score = w·U + (1 − w)·S_adv` for the chosen group (both roles averaged, as in the research), where the slider
gives w (1 = best price, 0 = hard to take advantage of). The 10% rule (`pick=rule`, the default): a
strategy qualifies when U ≥ 0.9 × the best U and score ≥ 0.9 × the best score; the pick is the lowest-tier
playable qualifying strategy (ties: higher score). Strategies outside the simulator are the yardstick, never the
pick; if no playable strategy qualifies, the rule is applied among the playable ones (`fallback`). `pick=simple`
("easiest to remember") applies the rule among tier-1 strategies; `pick=max` ("maximum performance") takes the
top scorer and, when it is not playable, shows it as the yardstick with the rule's pick to follow by hand
(`hand`). No strategy is named in the code; `hagglelab_selftest.mjs` checks that the default pick equals
`research.findings.rule10.pick` (from `iter2/analysis/final_report.json`).

## Real build (iteration 2)

`PYTHONPATH=src python scripts/site/build_hagglelab.py` writes status `"final"` from `iter2/final2/` (refuses,
exit 2, while `results.json` is missing). Extra fields beyond the table above:

- strategies: `coach` (false = not in the simulator; then `plan_template` and `js_impl` are null and
  `not_in_simulator` says why), `cheat_sheet`, `U_strata` (C_R, L_R, A_R, H_R), `U_R2`, `exploitability`
  (S_adv version (i) with the tie rule, per role, no-tie, with league attackers (ii), white-box, X, the attackers),
  `counters` (the attacker that beats it per role, in plain words), `member` (ranking-set name);
  `weaknesses[]` gain `share`, `stratum`, `best_member`, `best_name` and `best_share` (stage 1's table, never-trade left out). `scores[g].S_adv` is null where stage 3 did not run the target.
- plan templates may carry `offsets` (5 whole-point additions to the basis price) and `final.plus` (whole points
  beyond the walk-away price). The plan page's round table plays the strategy's own `js_impl` against a side that
  never moves, so the table and the coach agree.
- top level: `opponent_glossary` (the 12 common tactics), `research` (verdict, primary contrast, 10% rule, flags,
  stage hashes), `sources`.
- groups: `people` = mean of C_R and H_R (H_R are synthetic human-calibrated models, not people), `pro` = L_R,
  `ai` = A_R, `all` = U(d; R2).
- `research.findings`: the numbers of the home page's "What we found" and of `study.html`, copied (rounded)
  from `iter2/final2/results.json` and the exploratory analyses `iter2/analysis/final_report.json` and
  `league_report.json`: `primary`, `without_H`, `rule10` (EXPLORATORY), `hardest`, `league` (with
  `heldout_leaders`, stage 4's island leaders on R2), `design`; from the stage files `family1` (pre-specified, Holm),
  `prespec_rule10` (the 10% rule for A\*), `whitebox` (stage 3's code-reading attacker, descriptive) and
  `population` (`final_report.json` population + stage 6's method-level contrast); and from
  `iter2/analysis/sense_check.json` `fair_shot` (EXPLORATORY: budgets, candidates, generation minutes, A\*'s
  selection-time S_adv). The static HTML holds no result numbers (`tests/test_hagglelab_data.py`).
- `strategies[].after_test` (A\* and C\* only, EXPLORATORY): why the AI pick lost, in plain words, from
  `sense_check.json` A7, stage 1's seller deal rates and the lenient-ending variant in `final_report.json`.

Names, descriptions and cheat sheets of every ranking-set member: `app/data/strategy_names_v2.json` (source) and
`report/strategies_v2.md` (generated by `--guide`).

## Bot port notes (for the cross-language equivalence test)

**Status (iteration 2):** every family now mirrors its canonical Python class line by line, and
`tests/test_hagglelab_js.py` checks identical actions on 2,000 random E2 games per role per port
(`scripts/site/hagglelab_equivalence.py` + `.mjs`; ports: A*, distilled A*, island-I champion, pocket rule,
holdout(20), tft_dev2, D_E2, PP_E2, the practice bots, the 24 development variants of the 12 tactics, commit(f)).
Where the notes below disagree with the Python, the Python wins and the JS follows it (e.g. holdout accepts an
offer at least as good as its ultimatum; anchor is a share of the own room; nibbler accepts only its own last
price; fair holds its last scheduled price at the final response). Off the E2 grid (a user's own value) the
posted price uses the conditional prior where the Python falls back to the marginal.


The JS families in `bots.js` follow `research/iteration2_design.md` §2.1 and the conventions of
`src/negotiation/baselines.py`. The canonical Python tactics (`src/negotiation/tactics/`) were written in
parallel. Where the spec leaves a choice open, the JS does the following; the equivalence test should pin each
item to the Python, and either side changes to match.

- **Interface:** `fn(state, history) -> {kind: offer|accept|walk, price}`, where `state = {t, T, role, value,
  finalResponse, standing, ownLast, priceMin, priceMax}`, as in `ScalarObs`, and `history` holds the prices at
  turns 0..t−1.
- **Common rules:**
  - reservation r = ceil(c) or floor(v); rounding goes in the own favor, with no epsilon;
  - a tactic walks only when no individually rational price exists (A1);
  - the final response accepts any individually rational offer, except `hardliner` and `commit` (own demand).
- **Clock:** the own offer number k = floor(t/2), and τ = k/4, so the fifth offer (turn 8 seller, turn 9
  buyer) reaches the target. Baselines use t/(T−1).
- **"Room" fraction:** `r + s·f·|E − r|`, where E is the own extreme price (used for `open_frac` and `hold_frac`).
- **`holdout`:** exactly iteration 1's fixed-arm X_200 learner (`oracle.ThompsonTIOLI`):
  - it asks E until its last offer;
  - it then offers `clip(their last ± delta)`, plus for the seller, minus for the buyer;
  - it never accepts before the final response.
- **`anchor_split`:**
  - it opens at `E − s·anchor·100`;
  - it then offers the midpoint of its own last offer and the standing offer;
  - it accepts when the standing offer is within `accept_gap` of its counter.
- **`split`:** like `anchor_split`, but it opens at the room fraction `open_frac`.
- **`steady`:** a linear move (ψ = 1) from the room fraction `open_frac` to `r ± margin`.
- **`boulware`, `conceder`:** Faratin's rule `a0 + (target − a0)·τ^(1/ψ)`, with a0 = E and target = r ± margin.
  They accept on AC_next.
- **`pushover`:** the same curve with margin 0. It accepts any individually rational standing offer.
- **`tft`:** `baselines.TitForTat`, but before the opponent's second offer the first step is
  `initial_frac × the current gap`, in both modes.
- **`nibbler`:**
  - it opens at the room fraction `open_frac`, then offers the midpoint;
  - it accepts only when the standing offer is at least as good as its counter;
  - when the standing offer is within `accept_gap`, it counters at `standing ± nibble`, never worse for itself than
    its own last offer.
- **`hardliner`:** `baselines.Hardliner` (demand `r ± margin`).
- **`fair`:**
  - its fair price is the midpoint of its own value and the mean of the grid points above its cost (seller) or below
    its value (buyer);
  - it concedes `step` points per own offer.
- **`rusher`:**
  - it holds at the room fraction `hold_frac` for offers k ≤ 2;
  - at k = 3 it concedes `final_frac/2` of the distance from the hold price to r, and at k = 4 it concedes
    `final_frac` of it.
- **`commit(f)`** (A2): it uses its value, not r: `c + f·(100 − c)` or `v − f·v`, rounded in its own favor. It
  accepts only prices at least that good, including at the final response.
- **`mimic_holdout`:** it plays the named tactic for its first `k` own turns, then the holdout.
