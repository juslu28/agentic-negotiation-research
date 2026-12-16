# Derived versions of A* (iteration 2, pre-reveal auditor)

A* = league entry `g02/a5/main1`: `OpenFloor` in
`iter2/league/gen_02/entries/a5/main1/open_floor.py`, default parameters (source sha256 `1c5b9df2…`).
Written before the reveal under protocol v2 section 6.5. Nothing here was tuned on any outcome; the only
simulations were the small checks below (no payoffs computed). `derived.json` is the `--derived` file of
`scripts/coordinator/iter2_selection.py ranking-set`.

A* in one paragraph: fully open-loop and deterministic. Seller: floor = c + .37 (100 − c) rounded up; it asks
floor + 30 (at most 100) at every turn, accepts a bid at or above that ask, and at the final response accepts
a bid at or above the floor, else walks. Buyer: bids .25 v (rounded down) at turns 1, 3, 5, 7 and .60 v at
turn 9; it accepts an ask at or below the bid it is about to make.

## Files

| File | Role | What changed against A* |
|---|---|---|
| `a_star_h1.py` (`OpenFloorH1`) | H1, truthful reservation on the offer path | Seller asks its true reservation (c rounded up) + 30 instead of the shaded floor + 30, and accepts in-game against that ask; the final-response commitment (floor .37) is kept. Buyer's last bid is v (rounded down) instead of .60 v; the .25 v anchor bids are kept. |
| `a_star_h2.py` (`OpenFloorH2`) | H2, baseline end-game in the last round | Rounds 1–4 unchanged. Turn 8: seller asks its reservation; final response: accepts any IR bid. Turn 9: buyer bids its reservation (v rounded down) and accepts an ask at or below it. (The buyer side equals H1's.) |
| `a_star_htheory.py` (`OpenFloorHtheory`) | theory check | Only the seller's final response changes: accept any IR bid (≥ c) instead of only bids ≥ the floor. Buyer side identical to A*. |
| `a_star_distilled.py` (`OpenFloorDistilled`) | distilled A* (tier 2) | The seller floor is rounded to 40% of the gap from cost to 100 (A*: 37%). All other numbers (+30, a quarter, 60%) are already round and kept. |
| `a_star_instrumented.py` (`OpenFloorInstrumented`) | rule-firing log (not a ranking-set member, not in `derived.json`) | Identical actions; records in `self.fired` which of 9 named rules (`RULES`) produced each action. |
| `check_derived.py` | the checks below | `PYTHONPATH=src python iter2/freeze/derived/check_derived.py` |

**Not applicable**
- H3 (adaptive components frozen at their F2 average): A* has no adaptive component; its offers and
  thresholds depend only on its own value and the turn.
- H4 (detection rules of named published agents disabled): the code audit
  (`research/audits/iter2_code_audit.md`) lists no such rule for g02/a5/main1.

## Checks

All five files pass the static scan and `python -m negotiation.firewall_e2 <file> --level full` (PASS), load
through the selection tool's loader (`iter2_selection._derived` + `build_spec`, sha256 checked), and play 200
games per role against each of 5 tactics (Slow Conceder ψ .2, Quick Conceder ψ 5, Tit-for-Tat relative,
Hardliner margin 30, Nibbler) plus Steady with 0 invalid and 0 IR-violating actions.

Action comparisons (2,000 games per role against each of the same 5 tactics, i.e. 10,000 games per role; each
derived copy is evaluated on A*'s own path, decision by decision):

| Version | Role | Decisions | Identical to A* | Games with every action identical |
|---|---|---|---|---|
| instrumented | seller | 59,269 | 59,269 (100%) | 10,000 (100%) |
| instrumented | buyer | 49,306 | 49,306 (100%) | 10,000 (100%) |
| distilled | seller | 59,269 | 20,580 (34.7%) | 2,222 (22.2%) |
| distilled | buyer | 49,306 | 49,306 (100%) | 10,000 (100%) |

The distilled seller's floor and ask are 0–3 points higher than A*'s (mean +1.8 points on the ask and +2.0 on
the floor, weighted by the E2 cost distribution); identical asks occur where both hit the 100 cap or round alike.

Rule firing in the instrumented check (counts of actions): seller: "ask the floor plus 30 points" 38,928;
"ask 100 (floor plus 30 is above the top price)" 10,850; "final answer: accept a bid at or above my floor"
3,136; "final answer: bid below my floor, walk away" 6,355 (the "accept a bid at or above my ask" and "ask0"
rules never fired against these 5 opponents). Buyer: "bid a quarter of my value" 39,887; "last bid at 60% of my
value" 6,530; "accept an ask at or below the bid I was about to make" 2,889.

## Cheat sheet of A* (for the website)

As a seller (your cost is c):
1. Set your floor: c plus 37% of the gap between c and 100 (round up). Never sell below it.
2. In every round, ask your floor plus 30 points (at most 100). Don't move.
3. If the buyer ever bids at least your ask, accept.
4. After the buyer's last bid: accept if it is at or above your floor; otherwise walk away.

As a buyer (your value is v):
5. Rounds 1 to 4: bid a quarter of v (round down). Don't move.
6. Round 5 (your last bid): bid 60% of v (round down). Never pay more.
7. If the seller ever asks no more than the bid you are about to make, accept.
