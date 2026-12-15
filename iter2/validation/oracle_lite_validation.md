# oracle_lite validation (before discovery)

Date: 2026-12-15. Code: `src/negotiation/oracle_lite.py`, `attackers.py`, `score2.py`, and config-guarded changes to
`oracle.py` (the E2 ordered prior in the white-box attacker; a pluggable family and a deadline in `family_search`).
The numbers come from `PYTHONPATH=src python scripts/iter2/validate_oracle_lite.py`, which writes
`oracle_lite_validation.json`. Units are shares of the pie (%), where 1 share point = 0.3367 price points.

## Set-up

- **Environment.** E2: ordered values, T = 10, q = 0.
- **Budgets.** These are the full budgets of design section 6:
  - search: 3 CMA-ES runs × 1,500 evaluations per role, at n = 2,000;
  - selection: n = 20,000 per role on a separate seed;
  - re-evaluation: n = 50,000 per role on a fresh seed.
- **Attacker pool.** The fixed suite had 46 attackers. Its mimic composites used 12 iteration-1 baselines as
  stand-ins for the F2 common tactics, because `negotiation.tactics` was not on this branch.
- **White-box.** All four targets are deterministic, so the white-box attacker ran with the ordered prior.
- **Tie rule.** This is the protocol-review rule: attackers within 0.5 share points of the best are tied, and
  the tie goes to the attacker that leaves d the lowest share.

## Exact answers

`exact_final_offer_br` enumerates every distinct value pair (4,950 pairs) and every final offer. In each case, the
attacker names the extreme price until its last offer turn and then makes that offer. As seller, it accepts at the
final response if the offer is profitable. For each pair of the attacker's own value and d's offers so far, the
code picks the best final offer.

This class contains the exact best response against the four targets, for two reasons:

1. **d's offers do not react to the attacker's offers.** Probing earlier therefore reveals nothing that d's own
   offers do not reveal.
2. **The most lenient price d accepts comes at its last decision.**
   - The conceder and the yielder accept any profitable offer there.
   - Before that, they accept only offers at least as good as their own counter-offer, which is never better
     for the attacker.
   - Posted price and hardliner never accept anything worse than their fixed price.

The closed forms for posted price and hardliner (accept d's fixed price if profitable) agree with the enumeration
to 1e-9 (unit test). For the steady conceder with the attacker as seller, the enumeration gives exactly
pie − 0.5 points (98.515%).

## Results

The pass criterion is: exact attacker share − oracle attacker share ≤ 2 SE. The column "c\* exact" gives the
exact value of the selected c\* itself, computed over all 4,950 pairs.

| Control (d) | Attacker role | Exact attacker | Oracle attacker ± SE | Gap | c\* | c\* exact | Exact d | Oracle d | Result |
|---|---|---|---|---|---|---|---|---|---|
| (a) steady conceder (linear to reservation) | seller | 98.51 | 98.51 ± 0.31 | +0.00 | pp_br(last) | 98.51 | 1.49 | 1.49 | pass |
| (a) | buyer | 98.22 | 98.22 ± 0.31 | −0.00 | whitebox | 98.22 | 1.77 | 1.77 | pass |
| (b) posted price, optimal for the ordered prior | seller | 25.01 | 24.97 ± 0.16 | +0.04 | holdout(0) | 25.01 | 50.00 | 50.02 | pass |
| (b) | buyer | 25.01 | 24.99 ± 0.16 | +0.02 | holdout(0) | 25.01 | 50.00 | 49.94 | pass |
| (c) hardliner, margin 25 | seller | 41.35 | 41.30 ± 0.24 | +0.05 | holdout(0) | 41.35 | 42.46 | 42.51 | pass |
| (c) | buyer | 41.35 | 41.00 ± 0.24 | +0.35 | mimic(conceder,k=4,d=4) | 41.05 | 42.46 | 38.47 | pass (see note 2) |
| (d) yielder, margin 15 (section 11) | seller | 97.70 | 97.69 ± 0.31 | +0.00 | whitebox | 97.70 | 2.17 | 2.17 | pass |
| (d) | buyer | 98.35 | 98.19 ± 0.31 | +0.16 | holdout(15) | 98.21 | 1.55 | 1.45 | pass |

**Verdict: all four controls pass in both roles.**

### Notes

1. **Posted price.** The optimal posted price is the same under the ordered prior and the independent prior: the
   conditional acceptance probability is proportional to the unconditional one over the profitable prices. This
   was checked for every value. `theory_delegates.pp_spec` is therefore the posted price that is optimal for the
   ordered prior.

2. **Tie rule on the hardliner.** The tie rule changes S_adv:
   - The buyer-role c\* earns 0.30 share points less than the best attacker (exact). That is inside the 0.5 band.
   - It leaves d 38.47 instead of 42.46.
   - So S_adv(hardliner) is 40.49 with the tie rule and 42.51 without it. Both are reported.

### S_adv by attacker group

Values are S_adv with the tie rule / without it.

| d | All (of record) | (a) suite + per-target search | (b) white-box | (c) league |
|---|---|---|---|---|
| steady conceder | 1.63 / 1.63 | 7.02 / 7.02 | 1.63 / 1.63 | none |
| posted price | 49.98 / 49.98 | 49.98 / 49.98 | 49.98 / 49.98 | none |
| hardliner 25 | 40.49 / 42.51 | 40.49 / 42.51 | 42.51 / 42.51 | none |
| yielder 15 | 1.81 / 1.87 | 9.78 / 9.78 | 1.87 / 1.87 | none |

Without the white-box, the fixed-delta holdouts and the search leave the two conceding targets 5–8 share points
more. Their exact best response needs a final offer that depends on d's path. The fixed suite used in the league,
which has no white-box, will therefore overstate S_adv for conceders.

## Timings

The machine was shared, with a load average of about 11 on 4 CPUs.

- **Per oracle target** (at most 2 processes): 4.3, 4.3, 4.1 and 2.0 min for controls (a)–(d). The 45-minute cap
  was never hit. Largest parts: the family search took 22–105 s and the n = 50,000 re-evaluation 52–106 s.
- **Screening one entry** against the 46-attacker suite at n = 2,000, both roles (`score2.adversarial_value`):

| Entry | Time | S_adv | c\* |
|---|---|---|---|
| linear | 0.30 s | 11.5 | pp_br(last) |
| Boulware | 0.32 s | 24.8 | pp_br(last) |
| posted price | 0.47 s | 45.9 | mimic(conceder,k=4,d=4) |
| hardliner | 0.38 s | 39.2 | mimic(conceder,k=4,d=4) |

All four are far below the 1-minute limit.

## Limits

- **Simple targets only.** The controls are simple deterministic targets. Against stochastic d, the white-box is
  not used, so oracle strength rests on the suite and the search.
- **Stand-in probe tactics.** The mimic composites used iteration-1 baselines, not the F2 common tactics.

## Update after the merge with the integration branch (2026-12-15)

### What changed

- **Mimicked tactics.** The suite now mimics `negotiation.tactics` (one F2 variant per family) instead of the
  iteration-1 stand-ins.
- **Holdout.** The suite's `holdout(delta)` is now the tactics holdout itself.
  - With delta > 0 it is move-for-move equal to iteration 1's X_200 arm (unit test).
  - With delta = 0 the tactic also accepts any profitable standing offer at once.
- **Extrapolating holdouts.** The suite adds offer-reading "extrapolating holdouts". Each holds out, then makes
  a final offer at d's last offer moved k × d's latest concession step further in the attacker's favour,
  clipped to the attacker's limit and the price range.
  - The coordinator asked for k ∈ {1, 2, 3}.
  - k ∈ {0.25, 0.5, 0.75} were added. A conceder's remaining gap at its last offer is under one step, so in the
    buyer role k ≥ 1 overshoots and loses the deal. Against the linear conceder, the k = 1 buyer gets 0.2% of
    the pie and the k = 0.5 buyer gets 98.1%.
  - The suite now has 52 attackers.
- **Per-role c\*.** c\* is chosen per role everywhere (`score2.adversarial_value` as well), with the 0.5-point
  tie band applied per role. S_adv is the mean of the two roles.

### Controls (a) and (d) without the white-box attacker

These runs use the fixed suite plus the per-target search only, at full budgets
(`--no-whitebox --only a,d`, `oracle_lite_validation_nowhitebox.json`).

| Control | Attacker role | Exact attacker | Oracle attacker ± SE | Gap | c\* | Exact d | Oracle d | Within 2 SE |
|---|---|---|---|---|---|---|---|---|
| (a) steady conceder | seller | 98.51 | 98.51 ± 0.31 | +0.00 | pp_br(last) | 1.49 | 1.49 | yes |
| (a) | buyer | 98.22 | 96.63 ± 0.31 | +1.59 | extrapolating_holdout(0.5) | 1.77 | 3.37 | no |
| (d) yielder | seller | 97.70 | 78.58 ± 0.32 | +19.12 | family_run0 | 2.17 | 18.12 | no |
| (d) | buyer | 98.35 | 98.19 ± 0.31 | +0.16 | holdout(15) | 1.55 | 1.45 | yes |

S_adv without the white-box:

| Target | Before the extrapolating holdouts | With them | With the white-box (exact ≈) |
|---|---|---|---|
| steady conceder | 7.02 | 2.43 | 1.63 |
| yielder | 9.78 | 9.78 | 1.81 |

The extrapolating holdouts close most of the gap for a conceder that reaches its limit at a constant step.

They do not help against the yielder. When the attacker sells to it, the yielder concedes linearly to its
limit − 15 and then accepts any profitable ask at its last decision. The best ask is its value, which is
15 points beyond where its offer path points, so no fixed k reaches it. Only the white-box attacker, which
infers d's value from its offers, gets there.

Without the white-box attacker, S_adv for this kind of strategy is overstated by about 8 share points.
